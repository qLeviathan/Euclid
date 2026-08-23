from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

from .audit import AuditWriter, verify_audit
from .canonicalizer import Canonicalizer
from .protocol import FrameParser, TYPE_TRACE, decode_trace
from .replay import summarize
from .trace_replay import verify_audit_replay
from .transport import SimulatedDevice, SerialDevice, InjectionCommand
from .zeckendorf import decode, encode, is_canonical


def cmd_selftest(_args):
    rng = random.Random(20260823)
    for n in range(1000):
        z = encode(n)
        assert is_canonical(z) and decode(z) == n
    c = Canonicalizer(2048)
    for _ in range(1000):
        p = rng.randrange(0, 256)
        m = rng.randrange(1, 5)
        before = decode(c.snapshot())
        out = c.inject(p, m)
        assert decode(out.state) == before + m * (1 if p == 0 else decode(tuple([0]*p+[1])))
        assert is_canonical(out.state)
    print(json.dumps({"ok": True, "zeck_roundtrips": 1000, "canonicalizer_events": 1000}))


def cmd_simulate(args):
    dev = SimulatedDevice()
    dev.start()
    parser = FrameParser()
    writer = AuditWriter(args.out)
    rng = random.Random(args.seed)
    try:
        for i in range(args.events):
            dev.send(InjectionCommand(rng.randrange(0, args.vocab), temporal_base=args.base + (i % 8) * args.temporal_stride))
            committed = False
            deadline = time.monotonic() + 2
            while not committed and time.monotonic() < deadline:
                for frame in parser.feed(dev.read(0.05)):
                    if frame.frame_type == TYPE_TRACE:
                        ev = decode_trace(frame)
                        writer.write(ev)
                        committed |= ev.rule.name == "COMMIT"
            if not committed:
                raise RuntimeError("simulated device did not commit")
    finally:
        writer.close(); dev.close()
    ok, count, err = verify_audit(args.out)
    print(json.dumps({"audit_ok": ok, "records": count, "error": err, "summary": summarize(args.out)}, indent=2))


def cmd_verify(args):
    ok, count, err = verify_audit(args.path)
    print(json.dumps({"ok": ok, "records": count, "error": err, "summary": summarize(args.path) if ok else None, "replay": verify_audit_replay(args.path) if ok else None}, indent=2, default=list))
    return 0 if ok else 2


def cmd_serve(args):
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit("uvicorn required: pip install -e '.[live]'") from exc
    from .server import create_app
    if args.mode == "uart" and not args.device:
        raise SystemExit("--device is required in UART mode")
    app = create_app(args.mode, args.device, args.baud, args.audit)
    uvicorn.run(app, host=args.host, port=args.port)


def main(argv=None):
    p = argparse.ArgumentParser(prog="caslo-live")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("selftest"); s.set_defaults(fn=cmd_selftest)
    s = sub.add_parser("simulate")
    s.add_argument("--events", type=int, default=32); s.add_argument("--vocab", type=int, default=256)
    s.add_argument("--seed", type=int, default=20260823); s.add_argument("--base", type=int, default=32)
    s.add_argument("--temporal-stride", type=int, default=24); s.add_argument("--out", default="artifacts/demo_trace.ndjson")
    s.set_defaults(fn=cmd_simulate)
    s = sub.add_parser("verify"); s.add_argument("path"); s.set_defaults(fn=cmd_verify)
    s = sub.add_parser("serve")
    s.add_argument("--mode", choices=["sim","uart"], default="sim"); s.add_argument("--device")
    s.add_argument("--baud", type=int, default=3_000_000); s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765); s.add_argument("--audit", default="artifacts/live.ndjson")
    s.set_defaults(fn=cmd_serve)
    args = p.parse_args(argv)
    rc = args.fn(args)
    raise SystemExit(rc or 0)


if __name__ == "__main__": main()
