"""hw_fabric — the fabric path measured on real ECP5 silicon (Board A).

math_probe_v0.py's software fabric path deposits two shell bits into a
DualRailBatch mask and reads back the settled register after one cascade
carry. This module replays the *same* operation on Board A, which is
currently running `caslo_seed` (CTX_WIDTH=256) and speaks its own
RESET/ABSORB/STEP protocol — confirmed live on /dev/ttyACM2:

    tx: A0 A1 02 A1 03 A2
    rx: F3 F1 02 04 <seq>  F3 FE <seq>      (FIRE 2+3->4, then HALT)

ABSORB sets an individual shell bit into ctx_reg (no cascade yet); STEP
runs the cascade to its terminus. This is a literal hardware replay of the
mask-injection operation, not a value-decompose workaround, so the
software and hardware fabric rows are directly comparable.

Self-contained: no imports from or dependency on _master_workflow_.
"""
import time

PORT = "/dev/ttyACM2"
BAUD = 921600

RESET = 0xA0
ABSORB = 0xA1
STEP = 0xA2

SYNC = 0xF3
FIRE = 0xF1
HALT = 0xFE
RESET_ACK = 0xA0
TOKEN = 0xF2

# Confirmed by reading rtl/caslo_seed.v (read-only, in _master_workflow_):
# `localparam ZECK_LO = 5'd2; localparam ZECK_HI = 5'd28;` gates the ABSORB
# opcode's single-byte shell index. This is a hardcoded 5-bit range that was
# never widened when CTX_WIDTH grew to 256 for the ROM/TOKEN side of the
# design -- ABSORB silently drops any k outside [2, 28] (no bit set, no
# error). Real, current hardware limit on THIS bitstream, not a stale doc.
ZECK_LO = 2
ZECK_HI = 28


def open_port(port=PORT, baud=BAUD):
    import serial
    ser = serial.Serial(port=port, baudrate=baud, timeout=0.3)
    ser.reset_input_buffer()
    ser.reset_output_buffer()
    return ser


def _read_available(ser, first_timeout=0.3, quiet_gap=0.05):
    """Read a burst of bytes until a quiet gap (no new byte within quiet_gap)."""
    buf = bytearray()
    ser.timeout = first_timeout
    while True:
        b = ser.read(1)
        if not b:
            break
        buf += b
        ser.timeout = quiet_gap
    return bytes(buf)


def _parse_frames(buf):
    """Scan a raw byte burst for 0xF3-framed packets."""
    frames = []
    i, n = 0, len(buf)
    while i < n:
        if buf[i] != SYNC:
            i += 1
            continue
        if i + 1 >= n:
            break
        t = buf[i + 1]
        if t == RESET_ACK and i + 1 < n:
            frames.append({"type": "RESET_ACK"})
            i += 2
        elif t == FIRE and i + 4 < n:
            frames.append({"type": "FIRE", "k_lo": buf[i + 2], "k_hi": buf[i + 3],
                            "seq": buf[i + 4]})
            i += 5
        elif t == HALT and i + 2 < n:
            frames.append({"type": "HALT", "seq": buf[i + 2]})
            i += 3
        elif t == TOKEN:
            # CTX_WIDTH=256 TOKEN payload framing isn't confirmed on this
            # build (PROTOCOL.md's 11-byte layout is stale, written for an
            # earlier 27-bit ctx) -- record its presence, don't guess fields.
            frames.append({"type": "TOKEN", "unparsed": True,
                            "remaining_bytes": n - i})
            break
        else:
            i += 1
    return frames


def in_range(k):
    return ZECK_LO <= k <= ZECK_HI


def fabric_answer_hw(a, b, ser):
    """Replay the mask injection {shell a, shell b} on real hardware.

    Returns (fires, frames, ok) where `fires` is the list of FIRE events
    and `ok` is:
      - True  if exactly one FIRE occurred landing at shell a+2 (the
        expected R1 carry for consecutive a, b=a+1)
      - False if the hardware ran but didn't produce that FIRE
      - None  if `a` or `b` falls outside ABSORB's valid range [2, 28] on
        this bitstream -- the command is still sent (so the ledger carries
        real hardware behavior, typically an immediate HALT), but this is
        "hardware couldn't accept the input", not "identity disproven".
    """
    ser.write(bytes([RESET]))
    ser.flush()
    _read_available(ser)  # drain RESET_ACK

    ser.write(bytes([ABSORB, a, ABSORB, b, STEP]))
    ser.flush()
    raw = _read_available(ser)
    frames = _parse_frames(raw)

    fires = [f for f in frames if f["type"] == "FIRE"]
    if not (in_range(a) and in_range(b)):
        ok = None
    else:
        ok = len(fires) == 1 and fires[0]["k_lo"] == a and fires[0]["k_hi"] == a + 2
    return fires, frames, ok


if __name__ == "__main__":
    ser = open_port()
    for a, b in [(2, 3), (17, 18), (23, 24), (31, 32)]:
        fires, frames, ok = fabric_answer_hw(a, b, ser)
        print(f"a={a} b={b}: fires={fires} ok={ok}"
              + ("" if (in_range(a) and in_range(b)) else "  (OUT OF ABSORB RANGE [2,28])"))
    ser.close()
