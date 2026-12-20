from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass

from .canonicalizer import Canonicalizer
from .protocol import encode_trace
from .zeckendorf import encode


@dataclass
class InjectionCommand:
    token_id: int
    temporal_base: int = 32
    stride: int = 16
    schedule: str = "simultaneous"

    def positions(self) -> list[int]:
        # Token digits are placed relative to a caller-selected temporal anchor.
        d = encode(self.token_id + 1)
        return [self.temporal_base + i for i, x in enumerate(d) if x]


class SimulatedDevice:
    def __init__(self, width: int = 2048):
        self.core = Canonicalizer(width=width)
        self.rx = queue.Queue()
        self.tx = queue.Queue()
        self.running = False
        self._thread: threading.Thread | None = None

    def start(self):
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def close(self):
        self.running = False
        if self._thread:
            self._thread.join(timeout=1)

    def send(self, cmd: InjectionCommand):
        self.rx.put(cmd)

    def read(self, timeout: float = 0.1) -> bytes:
        try:
            return self.tx.get(timeout=timeout)
        except queue.Empty:
            return b""

    def _loop(self):
        while self.running:
            try:
                cmd = self.rx.get(timeout=0.05)
            except queue.Empty:
                continue
            positions = cmd.positions()
            if cmd.schedule == "simultaneous":
                groups = [positions]
            elif cmd.schedule == "low_to_high":
                groups = [[p] for p in sorted(positions)]
            elif cmd.schedule == "high_to_low":
                groups = [[p] for p in sorted(positions, reverse=True)]
            else:
                raise ValueError(f"unknown schedule {cmd.schedule}")
            events=[]
            for g in groups:
                result = self.core.inject_positions(g) if len(g)>1 else self.core.inject(g[0],1)
                events.extend(result.events)
            # Chunk frames to exercise the streaming parser like a UART would.
            stream = b"".join(encode_trace(ev) for ev in events)
            for i in range(0, len(stream), 17):
                self.tx.put(stream[i:i+17])


class SerialDevice:
    """Thin optional pyserial adapter. The board command format is deliberately simple ASCII
    until the RX command parser is moved fully into RTL: `I token base stride\\n`.
    """
    def __init__(self, device: str, baud: int = 3_000_000):
        try:
            import serial
        except ImportError as exc:
            raise RuntimeError("pyserial is required for UART mode: pip install -e '.[live]'") from exc
        self.serial = serial.Serial(device, baudrate=baud, timeout=0.05)

    def start(self):
        return None

    def close(self):
        self.serial.close()

    def send(self, cmd: InjectionCommand):
        line = f"I {cmd.token_id} {cmd.temporal_base} {cmd.stride} {cmd.schedule}\n".encode()
        self.serial.write(line)
        self.serial.flush()

    def read(self, timeout: float = 0.1) -> bytes:
        deadline = time.monotonic() + timeout
        out = bytearray()
        while time.monotonic() < deadline:
            n = self.serial.in_waiting
            if n:
                out.extend(self.serial.read(n))
                break
            time.sleep(0.002)
        return bytes(out)
