from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

from .events import TraceEvent, Rule

MAGIC = b"\xCA\x51"
VERSION = 1
TYPE_TRACE = 1
TYPE_COMMAND = 2
TYPE_HELLO = 3
TYPE_ERROR = 255
HEADER = struct.Struct("<2sBBHI")  # magic, version, type, payload_len, frame_seq
CRC = struct.Struct("<I")
TRACE = struct.Struct("<IIHBBHBBHHHI")
# event_id, event_seq, cycle, rule, reserved, position, before, after,
# aux_a, aux_b, frontier_size, state_hash32


@dataclass(frozen=True)
class Frame:
    frame_type: int
    seq: int
    payload: bytes


def encode_frame(frame_type: int, seq: int, payload: bytes) -> bytes:
    if len(payload) > 65535:
        raise ValueError("payload too large")
    head = HEADER.pack(MAGIC, VERSION, frame_type, len(payload), seq)
    body = head + payload
    return body + CRC.pack(zlib.crc32(body) & 0xFFFFFFFF)


def encode_trace(event: TraceEvent, frame_seq: int | None = None) -> bytes:
    payload = TRACE.pack(event.event_id, event.seq, event.cycle, int(event.rule), 0,
                         event.position, event.before, event.after,
                         event.aux_a, event.aux_b, event.frontier_size, event.state_hash32)
    return encode_frame(TYPE_TRACE, event.seq if frame_seq is None else frame_seq, payload)


def decode_trace(frame: Frame) -> TraceEvent:
    if frame.frame_type != TYPE_TRACE or len(frame.payload) != TRACE.size:
        raise ValueError("not a trace frame")
    event_id, event_seq, cycle, rule, _r, position, before, after, aux_a, aux_b, frontier, h = TRACE.unpack(frame.payload)
    return TraceEvent(seq=event_seq, event_id=event_id, cycle=cycle, rule=Rule(rule),
                      position=position, before=before, after=after,
                      aux_a=aux_a, aux_b=aux_b, frontier_size=frontier, state_hash32=h)


class FrameParser:
    """Incremental parser that can resynchronize after garbage or corruption."""
    def __init__(self):
        self.buf = bytearray()
        self.crc_errors = 0
        self.version_errors = 0

    def feed(self, data: bytes) -> list[Frame]:
        self.buf.extend(data)
        out: list[Frame] = []
        while True:
            idx = self.buf.find(MAGIC)
            if idx < 0:
                if len(self.buf) > 1:
                    del self.buf[:-1]
                break
            if idx:
                del self.buf[:idx]
            if len(self.buf) < HEADER.size:
                break
            magic, ver, typ, n, seq = HEADER.unpack(self.buf[:HEADER.size])
            if ver != VERSION:
                self.version_errors += 1
                del self.buf[0]
                continue
            total = HEADER.size + n + CRC.size
            if len(self.buf) < total:
                break
            body = bytes(self.buf[:HEADER.size+n])
            expected, = CRC.unpack(self.buf[HEADER.size+n:total])
            if (zlib.crc32(body) & 0xFFFFFFFF) != expected:
                self.crc_errors += 1
                del self.buf[0]
                continue
            out.append(Frame(typ, seq, bytes(self.buf[HEADER.size:HEADER.size+n])))
            del self.buf[:total]
        return out
