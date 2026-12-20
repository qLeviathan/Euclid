"""Simulation fixtures, live UART captures and offline replay. Never writes flash."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

from vectors import cases, check, GOLDEN


def digest(data):
    return hashlib.sha256(data).hexdigest()


def golden_digest():
    return digest(GOLDEN.read_text(encoding="ascii").encode("ascii"))


def simulate(out):
    rows = cases("A")
    for col, name in [(1, "requests"), (2, "responses")]:
        text = "".join(row[col][::-1].hex() + "\n" for row in rows)
        (out / (name + ".mem")).write_text(text, encoding="ascii")


def capture(out, board, port, bitstream, probe=None):
    import serial
    from serial.tools.list_ports import comports
    rows = cases(board)
    if board == "D-HC":
        out = out / "hc"
        out.mkdir(exist_ok=True)
        board = "D"
    check(out.is_dir(), "supply an existing capture directory")
    target = out / (board + ".json")
    check(not target.exists(), "choose a fresh output directory")
    devices = [p for p in comports() if p.device == port]
    check(len(devices) == 1, "port not enumerated")
    dev = devices[0]
    if board == "D":
        check((dev.vid, dev.pid) == (0x0403, 0x6014), "expected FT232H")
    else:
        check((dev.vid, dev.pid) == (0x0d28, 0x0204) and probe
              and dev.serial_number == probe, "DAPLink identity mismatch")
    tx = b"".join(row[1] for row in rows)
    rx = bytearray()
    stamp = datetime.now(timezone.utc).isoformat()
    with serial.Serial(port, 115200, timeout=1, write_timeout=1) as link:
        time.sleep(.12)
        check(not link.in_waiting, "unexpected bytes before request")
        start = time.monotonic_ns()
        for i, (_, request, expected) in enumerate(rows):
            check(link.write(request) == len(request), f"short write {i}")
            got = link.read(len(expected))
            rx.extend(got)
            check(got == expected, f"{board} row {i} got {got.hex()} expected {expected.hex()}")
        elapsed = time.monotonic_ns() - start
        time.sleep(.05)
        check(not link.in_waiting, "trailing bytes")
    meta = dict(board=board, utc=stamp, baud=115200, bitstream_sha256=digest(bitstream.read_bytes()),
                golden_sha256=golden_digest(), counts=dict(Counter(r[0] for r in rows)),
                tx_sha256=digest(tx), rx_sha256=digest(rx), uart_loop_ns=elapsed)
    for suffix, data in [("tx", tx), ("rx", rx)]:
        with (out / f"{board}.{suffix}").open("xb") as f:
            f.write(data)
    with target.open("x", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    print(meta)


def replay(folder):
    reference = None
    report = Path(__file__).with_name("results.json")
    published = folder.resolve() == report.parent / "captures"
    if published:
        summary = json.loads(report.read_bytes())
        check(summary["dataset_sha256_lf"] == golden_digest(), "published vector identity")
        flash = summary["flash_D"]
        check(flash["restored_sha256"] == flash["original_sha256"], "restore digest")
    for board in ("A", "B", "C", "D", "D-HC"):
        # The earlier HC session was captured with the physical label D.
        label = "D" if board == "D-HC" else board
        directory = folder / "hc" if board == "D-HC" else folder
        rows = cases(board)
        meta = json.loads((directory / (label + ".json")).read_bytes())
        check(meta["board"] == label and meta["counts"] == Counter(r[0] for r in rows)
              and meta["baud"] == 115200, f"metadata {board}")
        check(golden_digest() == meta["golden_sha256"], "golden digest")
        if published:
            image = summary["boards"][board]["image"]
            check(meta["bitstream_sha256"] == summary["builds"][image]["sha256"],
                  f"image identity {board}")
            if board == "D-HC":
                restored = json.loads((directory / "restored.json").read_bytes())
                for key in ("board", "baud", "bitstream_sha256", "golden_sha256",
                            "counts", "tx_sha256", "rx_sha256"):
                    check(restored[key] == meta[key], f"post-restore comparison {key}")
        for col, suffix in [(1, "tx"), (2, "rx")]:
            raw = (directory / f"{label}.{suffix}").read_bytes()
            check(raw == b"".join(r[col] for r in rows), f"byte mismatch {board}.{suffix}")
            check(digest(raw) == meta[suffix + "_sha256"], f"digest {board}.{suffix}")
        if board != "D-HC":
            # Compare measured results directly after stripping echo and sequence.
            outputs = [raw[i+47:i+81] for i in range(0, len(raw), 81)]
            if reference is None:
                reference = outputs
            check(outputs == reference, f"cross-board result mismatch {board}")
        print(f"{board}: {len(rows)} transactions match {meta['counts']}")
    print(f"Direct A/B/C/D comparison: {len(reference)} identical result payloads")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("sim", "replay", "capture"):
        cmd = commands.add_parser(name)
        cmd.add_argument("folder", type=Path)
    cmd.add_argument("board", choices=["A", "B", "C", "D", "D-HC"])
    cmd.add_argument("port")
    cmd.add_argument("bitstream", type=Path)
    cmd.add_argument("--probe")
    args = parser.parse_args()
    if args.action == "capture":
        capture(args.folder, args.board, args.port, args.bitstream, args.probe)
    elif args.action == "sim":
        simulate(args.folder)
    else:
        replay(args.folder)
