"""Build only the reviewed E09 report. No raw fields are copied from the study."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZipInfo, ZIP_STORED

ROOT = Path(__file__).resolve().parent
APPROVED = {
    "README.md": "70eef605eeaab29ad0c896ec6b3679569ad994ed1a9b730b2e0f8ab725bae055",
    "NOTICE.txt": "0d3d07699c3b4cb3257986ad114c25291875c259a8b07f2ed3f30cfb143ed77c",
}
ARCHIVE = "Euclid-E09-results.zip"


def require(test, message):
    if not test:
        raise ValueError(message)


def reviewed_files():
    folder = ROOT / "publication"
    require(folder.resolve() == folder and {p.name for p in folder.iterdir()} == set(APPROVED),
            "Unexpected item in publication folder")
    files = {}
    for name, digest in APPROVED.items():
        path = folder / name
        require(path.is_file() and path.resolve() == path, name)
        data = path.read_bytes().replace(b"\r\n", b"\n")
        require(sha256(data).hexdigest() == digest, f"Unreviewed change in {name}")
        files[name] = data
    return files


def aggregate():
    # Require exact replay against the private oracle, then count the measured frames.
    subprocess.run([sys.executable, "-B", "-S", "hardware/check.py", "replay",
                    "hardware/captures"], cwd=ROOT, check=True)
    rows = ["board,operation,cases,distinct_inputs,matched,mismatches"]
    labels = {67: "canonicalization", 70: "ordered_append", 82: "candidate_selection"}
    reference = None
    for board in "ABCD":
        base = ROOT / "hardware" / "captures" / board
        tx, rx = base.with_suffix(".tx").read_bytes(), base.with_suffix(".rx").read_bytes()
        require(len(tx) == 260*47 and len(rx) == 260*81, "Incomplete capture")
        frames = []
        for i in range(260):
            request = tx[i*47:(i+1)*47]
            reply = rx[i*81:(i+1)*81]
            require(request[:2] == b"EQ" and reply[:47] == b"ER" + request[2:], "Echo mismatch")
            frames.append((request[2], request[5:], reply[47:]))
        if reference is None:
            reference = frames
        require(frames == reference, "Cross-board disagreement")
        counts = Counter(tag for tag, _, _ in frames)
        unique = Counter(tag for tag, _ in {(tag, data) for tag, data, _ in frames})
        require(counts == {67:120, 70:60, 82:80} and unique == {67:117, 70:60, 82:80},
                "Counts changed. Review the study again.")
        for tag, label in labels.items():
            rows.append(f"{board},{label},{counts[tag]},{unique[tag]},{counts[tag]},0")
    return ("\n".join(rows) + "\n").encode("ascii")


def render():
    files = reviewed_files()
    files["results.csv"] = aggregate()
    files["SHA256SUMS"] = "".join(
        f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode("ascii")
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, data in files.items():
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, ZIP_STORED)
    return buf.getvalue()


def public_package(verify_only=False):
    folder = ROOT / "dist" / "public"
    require(folder.resolve() == folder, "Refusing redirected output")
    raw = render()
    digest = sha256(raw).hexdigest()
    outputs = {ARCHIVE:raw, ARCHIVE + ".sha256":f"{digest}  {ARCHIVE}\n".encode("ascii")}
    if not verify_only:
        folder.mkdir(parents=True, exist_ok=True)
    require({p.name for p in folder.iterdir()} <= set(outputs), "Unexpected public output file")
    for name, expected in outputs.items():
        path = folder / name
        require(path.resolve() == path and not path.is_symlink(), "Refusing output link")
        if not verify_only:
            with NamedTemporaryFile(dir=folder, delete=False) as tmp:
                tmp.write(expected)
            Path(tmp.name).replace(path)
        require(path.read_bytes() == expected, f"Archive or checksum differs: {name}")
    print(f"Verified results only: {folder / ARCHIVE}\nSHA-256 {digest}")


if __name__ == "__main__":
    public_package(verify_only=True)
