from __future__ import annotations

"""Small host<->FPGA workset protocol for CASLO serving.

The long-term model stays on host memory/NVMe. The FPGA receives only the current W-bit
state and a bounded candidate batch. This keeps wire cost proportional to active inference
work, not corpus size.
"""

from dataclasses import dataclass
import socket
import struct
from typing import Iterable

MAGIC_REQ=b"CSL1"
MAGIC_RES=b"CSR1"
VERSION=1

@dataclass(frozen=True)
class CandidateWork:
    token_id: int
    support: int
    depth: int
    delta_mask: int

@dataclass(frozen=True)
class FPGAResult:
    request_id: int
    winner_token_id: int
    schedule_code: int
    next_state_mask: int
    rules: int
    cycles: int
    touched: int
    crc32: int


def encode_request(request_id: int, state_mask: int, candidates: Iterable[CandidateWork], *, width: int=64) -> bytes:
    rows=list(candidates)
    if width > 64:
        raise ValueError("v1 work packet supports W<=64; use multiword protocol for wider fabrics")
    if len(rows)>255:
        raise ValueError("candidate batch >255")
    head=struct.pack("!4sBBHIQ",MAGIC_REQ,VERSION,int(width),len(rows),int(request_id)&0xffffffff,int(state_mask)&0xffffffffffffffff)
    body=b"".join(struct.pack("!IHHQ",int(r.token_id)&0xffffffff,min(65535,int(r.support)),min(65535,int(r.depth)),int(r.delta_mask)&0xffffffffffffffff) for r in rows)
    return head+body


def decode_response(data: bytes) -> FPGAResult:
    fmt="!4sBIBQHHHI"
    if len(data)!=struct.calcsize(fmt):
        raise ValueError(f"bad FPGA response length {len(data)}")
    magic,ver,rid,winner,sched,state,rules,cycles,touched,crc=struct.unpack(fmt,data)
    if magic!=MAGIC_RES or ver!=VERSION: raise ValueError("bad FPGA response header")
    return FPGAResult(rid,winner,sched,state,rules,cycles,touched,crc)


class UDPFPGAClient:
    def __init__(self, host: str, port: int, *, timeout: float=0.02):
        self.address=(host,int(port)); self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); self.sock.settimeout(float(timeout))
    def transact(self, packet: bytes) -> FPGAResult:
        self.sock.sendto(packet,self.address); data,_=self.sock.recvfrom(2048); return decode_response(data)
    def close(self): self.sock.close()
