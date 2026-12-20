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


class ByteExactTokenizer:
    """Corpus-pack compatible UTF-8 byte tokenizer.

    Unlike ByteTokenizer, this variant does not inject BOS/EOS. It implements the same
    small interface as ExactLexicalTokenizer so the monolithic controller can swap
    tokenization without changing the corpus-pack or generation contracts.
    """
    name = "utf8-byte-exact-v1"

    def __init__(self) -> None:
        self.id_to_token = [bytes([i]).decode("latin1") for i in range(256)]
        self.token_to_id = {x: i for i, x in enumerate(self.id_to_token)}
        self.frozen = True

    def fit(self, texts):
        # Fixed vocabulary.
        for _ in texts:
            pass
        return self

    def freeze(self):
        return self

    def encode(self, text: str, *, add_new: bool = False) -> list[int]:
        del add_new
        return list(text.encode("utf-8"))

    def decode(self, ids) -> str:
        return bytes(int(i) for i in ids).decode("utf-8", errors="replace")

    def piece(self, token_id: int) -> str:
        return bytes([int(token_id)]).decode("latin1")

    def is_space(self, token_id: int) -> bool:
        return int(token_id) in (9, 10, 11, 12, 13, 32)

    @property
    def vocab_size(self) -> int:
        return 256


def make_tokenizer(method: str = "lexical"):
    method = str(method).strip().lower()
    if method == "lexical":
        from .natural import ExactLexicalTokenizer
        return ExactLexicalTokenizer()
    if method == "byte":
        return ByteExactTokenizer()
    raise ValueError(f"unknown tokenizer method {method!r}")


def tokenizer_method(tokenizer) -> str:
    from .natural import ExactLexicalTokenizer
    if isinstance(tokenizer, ExactLexicalTokenizer):
        return "lexical"
    if isinstance(tokenizer, ByteExactTokenizer):
        return "byte"
    return getattr(tokenizer, "name", tokenizer.__class__.__name__)
