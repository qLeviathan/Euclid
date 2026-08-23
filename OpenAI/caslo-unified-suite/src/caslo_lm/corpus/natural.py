from __future__ import annotations

from dataclasses import dataclass
import bisect
import re
from typing import Iterable

_TOKEN_RE = re.compile(r"\s+|[\w]+|[^\w\s]", re.UNICODE)
_PARA_RE = re.compile(r"(?:^|\n\s*\n)(.*?)(?=\n\s*\n|\Z)", re.S)
_SENT_RE = re.compile(r"[^.!?\n]+(?:[.!?]+(?:[\"'”’\)\]]*)|$)", re.S)


@dataclass(frozen=True)
class TokenSpan:
    token_id: int
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class PreparedSpan:
    kind: str
    ordinal: int
    start_token: int
    end_token: int
    start_char: int
    end_char: int
    parent_ordinal: int | None


@dataclass(frozen=True)
class PreparedDocument:
    template_id: str
    title: str
    text: str
    token_ids: tuple[int, ...]
    token_texts: tuple[str, ...]
    spans: tuple[PreparedSpan, ...]

    @property
    def token_count(self) -> int:
        return len(self.token_ids)

    def spans_of(self, kind: str) -> tuple[PreparedSpan, ...]:
        return tuple(s for s in self.spans if s.kind == kind)


class ExactLexicalTokenizer:
    """Exact reversible regex tokenizer with deterministic first-seen vocabulary.

    The tokenizer retains whitespace as tokens, which makes concatenating decoded token
    pieces reproduce the source text byte-for-byte at the Unicode string level.  The
    vocabulary is corpus-derived and token IDs are stable after fitting.
    """

    def __init__(self) -> None:
        self.token_to_id: dict[str, int] = {}
        self.id_to_token: list[str] = []
        self.frozen = False

    def _id(self, piece: str, *, add: bool) -> int:
        tid = self.token_to_id.get(piece)
        if tid is not None:
            return tid
        if not add or self.frozen:
            raise KeyError(f"unknown lexical token: {piece!r}")
        tid = len(self.id_to_token)
        self.token_to_id[piece] = tid
        self.id_to_token.append(piece)
        return tid

    def fit(self, texts: Iterable[str]) -> "ExactLexicalTokenizer":
        for text in texts:
            for m in _TOKEN_RE.finditer(text):
                self._id(m.group(0), add=True)
        return self

    def freeze(self) -> "ExactLexicalTokenizer":
        self.frozen = True
        return self

    def encode(self, text: str, *, add_new: bool = False) -> list[int]:
        return [self._id(m.group(0), add=add_new) for m in _TOKEN_RE.finditer(text)]

    def token_spans(self, text: str, *, add_new: bool = False) -> list[TokenSpan]:
        return [TokenSpan(self._id(m.group(0), add=add_new), m.group(0), m.start(), m.end())
                for m in _TOKEN_RE.finditer(text)]

    def decode(self, ids: Iterable[int]) -> str:
        return "".join(self.id_to_token[int(i)] for i in ids)

    def piece(self, token_id: int) -> str:
        return self.id_to_token[int(token_id)]

    def is_space(self, token_id: int) -> bool:
        return self.piece(token_id).isspace()

    @property
    def vocab_size(self) -> int:
        return len(self.id_to_token)


def _token_range(spans: list[TokenSpan], start_char: int, end_char: int) -> tuple[int, int]:
    starts = [t.start for t in spans]
    ends = [t.end for t in spans]
    # first token whose end is after the requested start
    a = bisect.bisect_right(ends, start_char)
    # first token whose start is at/after requested end
    b = bisect.bisect_left(starts, end_char)
    return max(0, a), max(a, b)


def prepare_document(template_id: str, title: str, text: str, tokenizer: ExactLexicalTokenizer) -> PreparedDocument:
    toks = tokenizer.token_spans(text)
    spans: list[PreparedSpan] = []
    para_char_spans: list[tuple[int, int, int]] = []
    for pi, pm in enumerate(_PARA_RE.finditer(text)):
        a, b = pm.span(1)
        if not text[a:b].strip():
            continue
        ta, tb = _token_range(toks, a, b)
        para_ord = len(para_char_spans)
        para_char_spans.append((a, b, para_ord))
        spans.append(PreparedSpan("paragraph", para_ord, ta, tb, a, b, None))
        local = text[a:b]
        for sm in _SENT_RE.finditer(local):
            sa, sb = a + sm.start(), a + sm.end()
            if not text[sa:sb].strip():
                continue
            sta, stb = _token_range(toks, sa, sb)
            spans.append(PreparedSpan("sentence", sum(1 for x in spans if x.kind == "sentence"),
                                      sta, stb, sa, sb, para_ord))
    spans.append(PreparedSpan("document", 0, 0, len(toks), 0, len(text), None))
    return PreparedDocument(template_id, title, text,
                            tuple(t.token_id for t in toks),
                            tuple(t.text for t in toks), tuple(spans))
