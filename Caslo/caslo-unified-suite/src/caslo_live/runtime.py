from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Callable

from .audit import AuditWriter
from .events import TraceEvent
from .protocol import FrameParser, TYPE_TRACE, decode_trace
from .transport import InjectionCommand


@dataclass
class RuntimeStats:
    frames: int = 0
    events: int = 0
    crc_errors: int = 0
    seq_gaps: int = 0
    last_event_seq: int | None = None


class HarnessRuntime:
    def __init__(self, device, audit_path=None):
        self.device = device
        self.parser = FrameParser()
        self.stats = RuntimeStats()
        self.audit = AuditWriter(audit_path) if audit_path else None
        self.listeners: list[Callable[[TraceEvent], None]] = []
        self.running = False

    def add_listener(self, fn: Callable[[TraceEvent], None]):
        self.listeners.append(fn)

    def inject_token(self, token_id: int, temporal_base: int = 32, schedule: str = "simultaneous"):
        self.device.send(InjectionCommand(token_id, temporal_base=temporal_base, schedule=schedule))

    def poll_once(self, timeout=0.1) -> list[TraceEvent]:
        data = self.device.read(timeout=timeout)
        events: list[TraceEvent] = []
        for frame in self.parser.feed(data):
            self.stats.frames += 1
            if frame.frame_type != TYPE_TRACE:
                continue
            ev = decode_trace(frame)
            if self.stats.last_event_seq is not None and ev.seq != self.stats.last_event_seq + 1:
                self.stats.seq_gaps += max(1, ev.seq - self.stats.last_event_seq - 1)
            self.stats.last_event_seq = ev.seq
            self.stats.events += 1
            if self.audit:
                self.audit.write(ev)
            for fn in self.listeners:
                fn(ev)
            events.append(ev)
        self.stats.crc_errors = self.parser.crc_errors
        return events

    async def pump(self):
        self.running = True
        while self.running:
            self.poll_once(0.02)
            await asyncio.sleep(0.005)

    def close(self):
        self.running = False
        if self.audit:
            self.audit.close()
        self.device.close()
