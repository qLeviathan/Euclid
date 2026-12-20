from __future__ import annotations

"""Exact DOCSEP-aware corpus substrate for CASLO M-2C+.

The pack is deliberately not a language model.  It is an exact compressed-ish full-text
substrate with a bidirectional FM-index interface, source locators, and deterministic
continuation histograms.  The implementation here favors clarity/differential testing;
large estate builds may replace the suffix-array construction with an external-memory
builder while preserving this API.
"""

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from caslo_lm.corpus.natural import ExactLexicalTokenizer
from caslo_lm.corpus.tokenizer import make_tokenizer, tokenizer_method
from caslo_lm.corpus.shards import CorpusRecord


_U16_DOCSEP = (1 << 16) - 1
_U32_DOCSEP = (1 << 32) - 1


def suffix_array_prefix_doubling(values: np.ndarray) -> np.ndarray:
    """Exact integer suffix array by prefix doubling.

    This is an in-runtime calibration/oracle builder.  It is O(n log n) work and O(n)
    resident arrays.  Production 10BT/full-FineWeb builds should use an external-memory
    SA/BWT builder but must emit the same pack contract.
    """
    a = np.asarray(values, dtype=np.int64)
    n = int(a.size)
    if n == 0:
        return np.empty(0, dtype=np.int64)
    # Compress arbitrary symbols to dense initial ranks without hashing.
    _, rank = np.unique(a, return_inverse=True)
    rank = rank.astype(np.int64, copy=False)
    sa = np.arange(n, dtype=np.int64)
    tmp = np.empty(n, dtype=np.int64)
    k = 1
    while k < n:
        first = rank[sa]
        second_pos = sa + k
        second = np.full(n, -1, dtype=np.int64)
        valid = second_pos < n
        second[valid] = rank[second_pos[valid]]
        order = np.lexsort((second, first))
        sa = sa[order]
        sf = first[order]
        ss = second[order]
        changes = np.empty(n, dtype=np.int64)
        changes[0] = 0
        if n > 1:
            changes[1:] = ((sf[1:] != sf[:-1]) | (ss[1:] != ss[:-1])).astype(np.int64)
        cls = np.cumsum(changes)
        tmp[sa] = cls
        rank, tmp = tmp, rank
        if int(cls[-1]) == n - 1:
            break
        k <<= 1
    return sa


@dataclass(frozen=True)
class FMInterval:
    left: int
    right: int

    @property
    def count(self) -> int:
        return max(0, int(self.right) - int(self.left))

    def to_dict(self) -> dict:
        return {"left": int(self.left), "right": int(self.right), "count": self.count}


class SparseFMIndex:
    """FM-index with sparse per-symbol rank positions.

    The BWT is exact. Rank(sym, i) is searchsorted over the sorted BWT positions of sym.
    This avoids alphabet-sized checkpoint matrices for large token vocabularies.
    """

    def __init__(self, tokens: Sequence[int] | np.ndarray, *, build_sa: bool = True,
                 suffix_array: np.ndarray | None = None):
        raw = np.asarray(tokens)
        if raw.ndim != 1:
            raise ValueError("FM input must be one-dimensional")
        self.tokens = raw.astype(np.uint32, copy=False)
        # Internal 0 is a unique sentinel; token symbols shift by +1.
        text = np.empty(len(self.tokens) + 1, dtype=np.int64)
        text[:-1] = self.tokens.astype(np.int64) + 1
        text[-1] = 0
        self._text = text
        if suffix_array is not None:
            sa = np.asarray(suffix_array, dtype=np.int64)
            if len(sa) != len(text):
                raise ValueError("suffix array length mismatch")
        elif build_sa:
            sa = suffix_array_prefix_doubling(text)
        else:
            raise ValueError("suffix_array required when build_sa=False")
        self.sa = sa
        prev = (sa - 1) % len(text)
        self.bwt = text[prev]
        syms, counts = np.unique(self.bwt, return_counts=True)
        self.symbols = syms.astype(np.int64)
        self.counts = counts.astype(np.int64)
        running = 0
        self.C: dict[int, int] = {}
        self.positions: dict[int, np.ndarray] = {}
        for sym, cnt in zip(self.symbols.tolist(), self.counts.tolist()):
            self.C[int(sym)] = running
            running += int(cnt)
            self.positions[int(sym)] = np.flatnonzero(self.bwt == sym).astype(np.int64)

    @classmethod
    def from_compiled(cls, tokens, *, sa, bwt, symbols, counts, position_offsets, position_values):
        """Zero-rebuild constructor for a sealed memory-mappable model bundle."""
        obj = cls.__new__(cls)
        raw = np.asarray(tokens)
        obj.tokens = raw.astype(np.uint32, copy=False)
        obj._text = None
        obj.sa = np.asarray(sa)
        obj.bwt = np.asarray(bwt)
        obj.symbols = np.asarray(symbols)
        obj.counts = np.asarray(counts)
        obj.C = {}
        obj.positions = {}
        running = 0
        offs = np.asarray(position_offsets)
        vals = np.asarray(position_values)
        for i, (sym, cnt) in enumerate(zip(obj.symbols.tolist(), obj.counts.tolist())):
            obj.C[int(sym)] = running
            running += int(cnt)
            a, b = int(offs[i]), int(offs[i+1])
            obj.positions[int(sym)] = vals[a:b]
        return obj

    def compiled_rank_arrays(self):
        """Return flat arrays suitable for mmap startup without rebuilding rank postings."""
        symbols = np.asarray(self.symbols, dtype=np.int64)
        counts = np.asarray(self.counts, dtype=np.int64)
        offsets = np.zeros(len(symbols)+1, dtype=np.int64)
        chunks=[]
        cur=0
        for i,sym in enumerate(symbols.tolist()):
            p=np.asarray(self.positions[int(sym)], dtype=np.int64)
            chunks.append(p); cur += len(p); offsets[i+1]=cur
        values=np.concatenate(chunks) if chunks else np.empty(0,dtype=np.int64)
        return symbols, counts, offsets, values

    def rank(self, internal_symbol: int, end: int) -> int:
        p = self.positions.get(int(internal_symbol))
        if p is None:
            return 0
        return int(np.searchsorted(p, int(end), side="left"))

    def interval(self, pattern: Sequence[int]) -> FMInterval:
        l, r = 0, len(self.bwt)
        for tok in reversed(tuple(int(x) for x in pattern)):
            sym = tok + 1
            base = self.C.get(sym)
            if base is None:
                return FMInterval(0, 0)
            l = base + self.rank(sym, l)
            r = base + self.rank(sym, r)
            if l >= r:
                return FMInterval(0, 0)
        return FMInterval(l, r)

    def count(self, pattern: Sequence[int]) -> int:
        return self.interval(pattern).count

    def locate_positions(self, pattern: Sequence[int], *, limit: int | None = None) -> np.ndarray:
        iv = self.interval(pattern)
        if iv.count == 0:
            return np.empty(0, dtype=np.int64)
        rows = self.sa[iv.left:iv.right]
        # Exclude the sentinel suffix.
        rows = rows[rows < len(self.tokens)]
        rows.sort()
        if limit is not None:
            rows = rows[: int(limit)]
        return rows

    def continuation_histogram(self, pattern: Sequence[int], *, docsep: int,
                               top_k: int | None = None) -> Counter[int]:
        p = tuple(int(x) for x in pattern)
        pos = self.locate_positions(p)
        if len(pos) == 0:
            return Counter()
        nxt = pos + len(p)
        valid = nxt < len(self.tokens)
        nxt = nxt[valid]
        if len(nxt) == 0:
            return Counter()
        vals = self.tokens[nxt]
        vals = vals[vals != int(docsep)]
        c = Counter(int(x) for x in vals.tolist())
        if top_k is None:
            return c
        return Counter(dict(c.most_common(int(top_k))))

    def byte_metrics(self) -> dict:
        pos_bytes = sum(x.nbytes for x in self.positions.values())
        return {
            "tokens_bytes": int(self.tokens.nbytes),
            "sa_bytes": int(self.sa.nbytes),
            "bwt_bytes": int(self.bwt.nbytes),
            "rank_position_bytes": int(pos_bytes),
            "total_runtime_bytes": int(self.tokens.nbytes + self.sa.nbytes + self.bwt.nbytes + pos_bytes),
        }


@dataclass(frozen=True)
class CorpusSourceSpan:
    record_index: int
    record_id: str
    shard_id: str
    source: str
    tape_start: int
    tape_end: int
    match_start: int
    match_end: int

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass(frozen=True)
class CorpusCandidates:
    order: int
    candidates: tuple[tuple[int, int], ...]
    interval: FMInterval
    source_spans: tuple[CorpusSourceSpan, ...]
    orders_touched: int
    fallback: str = "exact"

    def to_dict(self) -> dict:
        return {
            "order": self.order,
            "candidates": [{"token_id": t, "support": c} for t, c in self.candidates],
            "interval": self.interval.to_dict(),
            "source_spans": [x.to_dict() for x in self.source_spans],
            "orders_touched": self.orders_touched,
            "fallback": self.fallback,
        }


class CorpusPack:
    """DOCSEP-aware bidirectional exact corpus pack.

    Forward/reverse FM indexes are the exact long-term substrate.  Hierarchy, typed
    relations, and proof DAGs are intentionally separate layers built from the same source
    manifest rather than encoded into the FM structure itself.
    """

    def __init__(self, tokenizer: ExactLexicalTokenizer, records: list[CorpusRecord],
                 tape: np.ndarray, doc_starts: np.ndarray, doc_ends: np.ndarray,
                 docsep: int, forward: SparseFMIndex, reverse: SparseFMIndex):
        self.tokenizer = tokenizer
        self.records = records
        self.tape = tape
        self.doc_starts = np.asarray(doc_starts, dtype=np.int64)
        self.doc_ends = np.asarray(doc_ends, dtype=np.int64)
        self.docsep = int(docsep)
        self.forward = forward
        self.reverse = reverse
        self._root = Counter(int(x) for x in tape.tolist() if int(x) != self.docsep)

    @classmethod
    def build(cls, records: Iterable[CorpusRecord], *, tokenizer: ExactLexicalTokenizer | None = None,
              include_titles_in_vocab: bool = True) -> "CorpusPack":
        recs = list(records)
        if not recs:
            raise ValueError("cannot build corpus pack from empty records")
        tok = tokenizer or ExactLexicalTokenizer()
        if tokenizer is None:
            texts = [r.text for r in recs]
            if include_titles_in_vocab:
                texts += [r.title for r in recs]
            tok.fit(texts)
        # Reserve the maximum value as DOCSEP so answer/query vocabulary may still grow below it.
        if tok.vocab_size < _U16_DOCSEP:
            dtype = np.uint16
            docsep = _U16_DOCSEP
        else:
            dtype = np.uint32
            docsep = _U32_DOCSEP
        parts: list[np.ndarray] = []
        starts, ends = [], []
        cursor = 0
        for r in recs:
            ids = np.asarray(tok.encode(r.text), dtype=dtype)
            starts.append(cursor)
            ends.append(cursor + len(ids))
            parts.append(ids)
            parts.append(np.asarray([docsep], dtype=dtype))
            cursor += len(ids) + 1
        tape = np.concatenate(parts) if parts else np.empty(0, dtype=dtype)
        fwd = SparseFMIndex(tape)
        rev = SparseFMIndex(tape[::-1])
        return cls(tok, recs, tape, np.asarray(starts), np.asarray(ends), docsep, fwd, rev)

    def _span_for_position(self, pos: int, length: int) -> CorpusSourceSpan | None:
        i = int(np.searchsorted(self.doc_starts, int(pos), side="right") - 1)
        if i < 0 or i >= len(self.records):
            return None
        if int(pos) < int(self.doc_starts[i]) or int(pos) + int(length) > int(self.doc_ends[i]):
            return None
        r = self.records[i]
        return CorpusSourceSpan(i, r.record_id, r.shard_id, r.source,
                                int(self.doc_starts[i]), int(self.doc_ends[i]),
                                int(pos), int(pos) + int(length))

    def locate_sources(self, pattern: Sequence[int], *, limit: int = 4) -> tuple[CorpusSourceSpan, ...]:
        out: list[CorpusSourceSpan] = []
        for p in self.forward.locate_positions(pattern, limit=max(limit * 4, limit)):
            s = self._span_for_position(int(p), len(pattern))
            if s is not None:
                out.append(s)
                if len(out) >= limit:
                    break
        return tuple(out)

    def exact_candidates(self, history: Sequence[int], *, max_order: int = 8,
                         top_k: int | None = None, source_limit: int = 3,
                         allow_root: bool = False) -> CorpusCandidates:
        h = tuple(int(x) for x in history)
        touched = 0
        for d in range(min(int(max_order), len(h)), 0, -1):
            touched += 1
            pat = h[-d:]
            iv = self.forward.interval(pat)
            if iv.count == 0:
                continue
            hist = self.forward.continuation_histogram(pat, docsep=self.docsep)
            if hist:
                rows = hist.most_common(top_k) if top_k is not None else sorted(hist.items(), key=lambda x: (-x[1], x[0]))
                return CorpusCandidates(d, tuple((int(t), int(c)) for t, c in rows), iv,
                                        self.locate_sources(pat, limit=source_limit), touched, "exact")
        if allow_root:
            rows = self._root.most_common(top_k)
            return CorpusCandidates(0, tuple((int(t), int(c)) for t, c in rows),
                                    FMInterval(0, len(self.forward.bwt)), tuple(), touched + 1, "root_pool")
        return CorpusCandidates(0, tuple(), FMInterval(0, 0), tuple(), touched, "empty")

    def count(self, window: Sequence[int]) -> int:
        return self.forward.count(window)

    def left_candidates(self, future: Sequence[int], *, top_k: int | None = None) -> tuple[tuple[int, int], ...]:
        revpat = tuple(reversed(tuple(int(x) for x in future)))
        c = self.reverse.continuation_histogram(revpat, docsep=self.docsep)
        rows = c.most_common(top_k) if top_k is not None else sorted(c.items(), key=lambda x: (-x[1], x[0]))
        return tuple((int(t), int(n)) for t, n in rows)

    def novel(self, window: Sequence[int]) -> bool:
        return self.count(window) == 0

    def stats(self) -> dict:
        f = self.forward.byte_metrics()
        r = self.reverse.byte_metrics()
        source_chars = sum(len(x.text.encode("utf-8")) for x in self.records)
        return {
            "records": len(self.records),
            "shards": len({x.shard_id for x in self.records}),
            "tokens_including_docsep": int(len(self.tape)),
            "lexical_tokens": int(len(self.tape) - len(self.records)),
            "vocab_size": self.tokenizer.vocab_size,
            "docsep": self.docsep,
            "tape_dtype": str(self.tape.dtype),
            "source_utf8_bytes": int(source_chars),
            "forward": f,
            "reverse": r,
            "runtime_index_bytes": int(f["total_runtime_bytes"] + r["total_runtime_bytes"] - self.tape.nbytes),
            "runtime_bytes_per_lexical_token": float((f["total_runtime_bytes"] + r["total_runtime_bytes"] - self.tape.nbytes) / max(1, len(self.tape)-len(self.records))),
        }

    def save(self, directory: str | Path) -> None:
        d = Path(directory)
        d.mkdir(parents=True, exist_ok=True)
        np.save(d / "tape.npy", self.tape, allow_pickle=False)
        np.save(d / "doc_starts.npy", self.doc_starts, allow_pickle=False)
        np.save(d / "doc_ends.npy", self.doc_ends, allow_pickle=False)
        np.save(d / "forward_sa.npy", self.forward.sa, allow_pickle=False)
        np.save(d / "reverse_sa.npy", self.reverse.sa, allow_pickle=False)
        np.save(d / "forward_bwt.npy", self.forward.bwt, allow_pickle=False)
        np.save(d / "reverse_bwt.npy", self.reverse.bwt, allow_pickle=False)
        for prefix, idx in (("forward", self.forward), ("reverse", self.reverse)):
            syms, counts, offs, vals = idx.compiled_rank_arrays()
            np.save(d / f"{prefix}_symbols.npy", syms, allow_pickle=False)
            np.save(d / f"{prefix}_counts.npy", counts, allow_pickle=False)
            np.save(d / f"{prefix}_rank_offsets.npy", offs, allow_pickle=False)
            np.save(d / f"{prefix}_rank_positions.npy", vals, allow_pickle=False)
        (d / "vocab.json").write_text(json.dumps(self.tokenizer.id_to_token, ensure_ascii=False), encoding="utf-8")
        (d / "tokenizer.json").write_text(json.dumps({"method": tokenizer_method(self.tokenizer)}, indent=2), encoding="utf-8")
        # Never duplicate source text into the compiled pack. FineWeb/shard storage remains
        # authoritative; the pack keeps only source locators and compact metadata.
        record_index = []
        for r in self.records:
            meta = {}
            for k,v in dict(r.metadata).items():
                if isinstance(v,(str,int,float,bool)) or v is None:
                    if not isinstance(v,str) or len(v) <= 1024:
                        meta[k]=v
            record_index.append({"record_id":r.record_id,"title":r.title,"source":r.source,
                                 "shard_id":r.shard_id,"metadata":meta})
        meta = {
            "format": "caslo-monolith-pack-v2",
            "tokenizer_method": tokenizer_method(self.tokenizer),
            "fast_mmap_rank": True,
            "docsep": self.docsep,
            "records": record_index,
            "stats": self.stats(),
            "source_text_embedded": False,
        }
        (d / "manifest.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, directory: str | Path) -> "CorpusPack":
        d = Path(directory)
        meta = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        vocab = json.loads((d / "vocab.json").read_text(encoding="utf-8"))
        method = meta.get("tokenizer_method")
        tp = d / "tokenizer.json"
        if tp.exists():
            method = json.loads(tp.read_text(encoding="utf-8")).get("method", method)
        tok = make_tokenizer(method or "lexical")
        if method != "byte":
            tok.id_to_token = list(vocab)
            tok.token_to_id = {x: i for i, x in enumerate(vocab)}
        recs = [CorpusRecord(x["record_id"], x["title"], "", x["source"], x["shard_id"], x.get("metadata", {})) for x in meta["records"]]
        tape = np.load(d / "tape.npy", mmap_mode="r")
        starts = np.load(d / "doc_starts.npy", mmap_mode="r")
        ends = np.load(d / "doc_ends.npy", mmap_mode="r")
        fsa = np.load(d / "forward_sa.npy", mmap_mode="r")
        rsa = np.load(d / "reverse_sa.npy", mmap_mode="r")
        fast = all((d / x).exists() for x in (
            "forward_bwt.npy","reverse_bwt.npy","forward_symbols.npy","reverse_symbols.npy",
            "forward_counts.npy","reverse_counts.npy","forward_rank_offsets.npy","reverse_rank_offsets.npy",
            "forward_rank_positions.npy","reverse_rank_positions.npy"))
        if fast:
            def load_idx(prefix, tokens, sa):
                return SparseFMIndex.from_compiled(tokens, sa=sa,
                    bwt=np.load(d / f"{prefix}_bwt.npy", mmap_mode="r"),
                    symbols=np.load(d / f"{prefix}_symbols.npy", mmap_mode="r"),
                    counts=np.load(d / f"{prefix}_counts.npy", mmap_mode="r"),
                    position_offsets=np.load(d / f"{prefix}_rank_offsets.npy", mmap_mode="r"),
                    position_values=np.load(d / f"{prefix}_rank_positions.npy", mmap_mode="r"))
            fwd = load_idx("forward", tape, fsa)
            rev = load_idx("reverse", tape[::-1], rsa)
        else:
            fwd = SparseFMIndex(tape, build_sa=False, suffix_array=fsa)
            rev = SparseFMIndex(tape[::-1], build_sa=False, suffix_array=rsa)
        return cls(tok, recs, tape, starts, ends, int(meta["docsep"]), fwd, rev)
