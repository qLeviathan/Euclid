from __future__ import annotations

class ByteTokenizer:
    """Deterministic, exactly reversible UTF-8 byte tokenizer."""
    BOS=256
    EOS=257
    vocab_size=258
    name="utf8-byte-v1"

    def encode(self, text: str, add_bos: bool=True, add_eos: bool=True) -> list[int]:
        out=list(text.encode("utf-8"))
        if add_bos: out.insert(0,self.BOS)
        if add_eos: out.append(self.EOS)
        return out

    def decode(self, ids, skip_special: bool=True, errors: str="strict") -> str:
        b=[]
        for t in ids:
            t=int(t)
            if t in (self.BOS,self.EOS):
                if skip_special: continue
                raise ValueError("special token cannot be decoded as a byte")
            if not 0 <= t <= 255:
                raise ValueError(f"invalid byte token {t}")
            b.append(t)
        return bytes(b).decode("utf-8",errors=errors)
