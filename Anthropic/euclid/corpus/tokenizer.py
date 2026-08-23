"""euclid.corpus.tokenizer — deterministic token I/O.

The corpus of record (caslo_bits/store10bt) is already gpt2 token ids, verified
byte-exact over 9,667,613 documents. So the authoritative tokenizer is gpt2 via
tiktoken; a byte-level fallback exists so the algebra tests never depend on a
network download.
"""
try:
    import tiktoken
    _ENC = tiktoken.get_encoding("gpt2")
    NAME, VOCAB = "gpt2", _ENC.n_vocab
    def encode(text): return _ENC.encode_ordinary(text)
    def decode(ids):  return _ENC.decode(list(ids))
except Exception:                                    # offline fallback
    NAME, VOCAB = "byte", 256
    def encode(text): return list(text.encode("utf-8"))
    def decode(ids):
        """Bytes for ids < 256; ids beyond the byte range (a gpt2-id corpus
        read without tiktoken) render as <id> markers instead of crashing —
        the semantic pipeline never depends on decode."""
        out = []
        run = []
        for t in ids:
            if 0 <= t < 256:
                run.append(t)
            else:
                if run:
                    out.append(bytes(run).decode("utf-8", "replace")); run = []
                out.append("<%d>" % t)
        if run:
            out.append(bytes(run).decode("utf-8", "replace"))
        return "".join(out)
