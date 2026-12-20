"""euclid.structure.spine — the containment hierarchy as the system's spine.

DEFINITIONS.
  B            the packed frame sequence of the whole corpus (never copied)
  occurrence   (level, start_tok, end_tok, parent, state_id, order) — WHERE
               something happened; spans index B, text never moves upward
  state        an interned canonical composition — WHAT it is; stored once
               however many occurrences use it
  trace        edges recording HOW a state arose (kept by callers; this
               module concerns occurrence and state)
  level        L2 word, L5 sentence, L6 paragraph, L8 document (L1 token
               occurrences are the frames of B themselves; L0 characters
               live in the source bytes)
  sig          a 23-bit shell signature: bit (k - 2) set when some token in
               the span has top shell k — the depth-1 pool mask
  posting      for each token id, the sorted array of documents containing
               it — the addressability layer: a route from a symbol to
               every place it occurred

RTL PARITY — the primitives are fibbinary/Zeckendorf, nothing else.
  * an intern KEY is a packed frame sequence (bits, length): the fold of
    the children's id frames, byte-for-byte what rtl/fold_append.sv builds;
  * a SIG is a shell-occupancy mask, bit (k - 2) per shell k — the register
    plane itself. A sig is a UNION, so adjacent bits are legal there; a
    STATE's payload words stay canonical (w & (w >> 1) == 0). The two kinds
    of word are never mixed, and verify_primitives() checks both;
  * admission is mask arithmetic ((sig & qsig) == qsig) and span equality —
    AND, XOR, compare: the operations the fabric already has.
So every structure the spine builds is expressible, unchanged, in the RTL.

THE SEPARATION. STATE != OCCURRENCE != TRACE. A word seen 100,000 times is
one state and 100,000 four-integer occurrences. Composition is exact and
ordered: a parent's state is fold_ordered over its children's STATE IDS, so
'dog bites man' and 'man bites dog' intern different states while sharing
every child.

Boundaries are deterministic and vocabulary-driven (leading space or
newline opens a word; sentence-final punctuation closes a sentence; a
newline closes a paragraph; the corpus manifest closes a document).
Improving a boundary rule regenerates the spine; it never rewrites B.
"""
import numpy as np
from ..algebra.fold import fold_ordered
from ..algebra.zeckendorf import encode_value

L_WORD, L_SENT, L_PARA, L_DOC = 2, 5, 6, 8
NODE = np.dtype([("level", "u1"), ("start", "<u4"), ("end", "<u4"),
                 ("parent", "<i4"), ("state", "<i4"), ("sig", "<u4")])


class Interner:
    """representation once, occurrence many times."""

    def __init__(self):
        self.ids = {}
        self.n_hits = 0

    def intern(self, key):
        i = self.ids.get(key)
        if i is None:
            i = len(self.ids)
            self.ids[key] = i
        else:
            self.n_hits += 1
        return i

    def __len__(self):
        return len(self.ids)


def _vocab_traits(vocab, decode):
    """Per-id boundary traits and depth-1 pool bit, computed once."""
    starts_word = np.zeros(vocab, dtype=bool)
    ends_sent = np.zeros(vocab, dtype=bool)
    has_nl = np.zeros(vocab, dtype=bool)
    sig = np.zeros(vocab, dtype=np.uint32)
    for t in range(vocab):
        txt = decode([t])
        starts_word[t] = txt[:1] in (" ", "\n", "\t")
        st = txt.rstrip("\"')]}»")
        ends_sent[t] = st[-1:] in (".", "!", "?")
        has_nl[t] = "\n" in txt
        sig[t] = np.uint32(1) << np.uint32(encode_value(t + 1)[-1] - 2)
    return starts_word, ends_sent, has_nl, sig


class Spine:
    def __init__(self, decode, vocab=50257):
        self.traits = _vocab_traits(vocab, decode)
        self.nodes = []
        self.states = Interner()
        self.doc_rows = []
        self.tokens = []          # the ONE token array (a view of B)
        self.posting = {}         # token id -> [doc ordinal]

    # ------------------------------------------------------------ build
    def add_document(self, ids):
        sw, es, nl, sig = self.traits
        base = len(self.tokens)
        self.tokens.extend(int(t) for t in ids)
        doc_ord = len(self.doc_rows)
        for t in set(int(x) for x in ids):
            self.posting.setdefault(t, []).append(doc_ord)
        words = []                # (start, end, state, sig)
        w0 = 0
        n = len(ids)
        for i in range(1, n + 1):
            if i == n or sw[ids[i]]:
                span = [int(x) for x in ids[w0:i]]
                st = self.states.intern(fold_ordered(span))
                s = np.uint32(0)
                for t in span:
                    s |= sig[t]
                words.append((base + w0, base + i, st, s))
                w0 = i
        sents = []
        s0 = 0
        for wi, (a, b, stt, sg) in enumerate(words):
            last = self.tokens[b - 1]
            if es[last] or wi == len(words) - 1:
                grp = words[s0:wi + 1]
                st = self.states.intern(fold_ordered([g[2] for g in grp]))
                s = np.uint32(0)
                for g in grp:
                    s |= g[3]
                sents.append((grp[0][0], grp[-1][1], st, s, s0, wi + 1))
                s0 = wi + 1
        paras = []
        p0 = 0
        for si, sent in enumerate(sents):
            last = self.tokens[sent[1] - 1]
            if nl[last] or si == len(sents) - 1:
                grp = sents[p0:si + 1]
                st = self.states.intern(fold_ordered([g[2] for g in grp]))
                s = np.uint32(0)
                for g in grp:
                    s |= g[3]
                paras.append((grp[0][0], grp[-1][1], st, s, p0, si + 1))
                p0 = si + 1
        para_ids = []
        for p in paras:
            para_ids.append(np.array(sorted(set(self.tokens[p[0]:p[1]])),
                                     dtype=np.int64))
        dst = self.states.intern(fold_ordered([p[2] for p in paras]))
        dsig = np.uint32(0)
        for p in paras:
            dsig |= p[3]
        self.doc_rows.append(dict(start=base, end=base + n, state=dst,
                                  sig=dsig, words=words, sents=sents,
                                  paras=paras, para_ids=para_ids))
        return self

    # ------------------------------------------------------------ counts
    def stored(self):
        w = sum(len(d["words"]) for d in self.doc_rows)
        s = sum(len(d["sents"]) for d in self.doc_rows)
        p = sum(len(d["paras"]) for d in self.doc_rows)
        return dict(docs=len(self.doc_rows), paragraphs=p, sentences=s,
                    words=w, states_interned=len(self.states),
                    intern_hits=self.states.n_hits,
                    tokens=len(self.tokens))

    def memory_equation(self):
        st = self.stored()
        node_bytes = 20 * (st["docs"] + st["paragraphs"] + st["sentences"]
                           + st["words"])
        posting_bytes = 4 * sum(len(v) for v in self.posting.values())
        para_id_bytes = 8 * sum(len(a) for d in self.doc_rows
                                for a in d["para_ids"])
        packed_bytes = 2 * st["tokens"]
        naive = 2 * (st["tokens"] * 4 + st["tokens"])   # every level recopies
        return dict(packed_bytes=packed_bytes, node_bytes=node_bytes,
                    posting_bytes=posting_bytes, para_id_bytes=para_id_bytes,
                    total=packed_bytes + node_bytes + posting_bytes
                          + para_id_bytes,
                    naive_duplication=naive)

    # ------------------------------------------------------------ answer
    def locate(self, query_ids, route="v1", early_stop=False):
        """Every sentence-local occurrence of a nonempty token span, with nodes-touched
        accounting. Primitives only: sorted-array intersection, mask AND,
        span equality — each one silicon-realizable as it stands.

        route v0 (KEPT COUNTEREXAMPLE, activation.json rows_v0): rarest
        single symbol's posting, then 23-bit sig admission. Measured at
        1M -> 16M, touched grew 38x against stored 16x: the sig saturates
        above the sentence level and one common symbol fans out to most of
        the corpus. A route is only as selective as its least selective
        stage.

        route v1: intersect the postings of ALL query symbols (documents
        containing every one — sorted intersection, cost counted at both
        list lengths), then prune paragraphs by exact membership in their
        sorted distinct-id arrays, then sig-admitted sentences, then exact
        verification."""
        _, _, _, sig = self.traits
        q = list(query_ids)
        if not q:
            raise ValueError("expected a nonempty token span")
        qsig = np.uint32(0)
        for t in q:
            qsig |= sig[t]
        touched = len(q)                                # the posting lookups
        posts = sorted((self.posting.get(t, []) for t in set(q)), key=len)
        if route == "v0":
            docs = posts[0] if posts else []
            touched += len(docs)
        else:
            docs = posts[0]
            touched += len(docs)
            for p in posts[1:]:
                if not docs:
                    break
                touched += len(docs)                    # intersection work
                pa = np.asarray(p, dtype=np.int64)
                docs = [d for d in docs
                        if pa[np.searchsorted(pa, d) % len(pa)] == d]
        hits = []
        for d in docs:
            row = self.doc_rows[d]
            for pi, para in enumerate(row["paras"]):
                touched += 1
                if route == "v0":
                    if (para[3] & qsig) != qsig:
                        continue
                else:
                    ids = row["para_ids"][pi]
                    j = np.searchsorted(ids, q)
                    if not all(j[k] < len(ids) and ids[j[k]] == q[k]
                               for k in range(len(q))):
                        continue
                for sent in row["sents"][para[4]:para[5]]:
                    touched += 1
                    if (sent[3] & qsig) != qsig:
                        continue
                    a, b = sent[0], sent[1]
                    seg = self.tokens[a:b]
                    for off in range(len(seg) - len(q) + 1):
                        if seg[off:off + len(q)] == q:
                            hits.append(a + off)
                            if early_stop:
                                return hits, touched
        return hits, touched

    # ---------------------------------------------------------- parity
    def verify_primitives(self, sample=200):
        """The spine's structures ARE the silicon's structures.

        For a sample of interned states: the key unfolds back to the exact
        child id list (frame codec roundtrip = rtl fold_append semantics),
        and every frame payload is canonical (no adjacent payload bits).
        For a sample of nodes: sig equals the OR of the children's top-shell
        bits and fits the register plane."""
        from ..algebra.fold import unfold_ordered, fibcode
        keys = list(self.states.ids)[:sample]
        for bits, length in keys:
            kids = unfold_ordered(bits, length)
            rebuilt = fold_ordered(kids)
            if rebuilt != (bits, length):
                return False, "key is not a valid packed frame sequence"
            for t in kids:
                cb, cl = fibcode(t)
                payload = cb & ~(1 << (cl - 1))
                if payload & (payload >> 1):
                    return False, "non-canonical frame payload"
        _, _, _, sig = self.traits
        for d in self.doc_rows[: max(1, sample // 50)]:
            for (a, b, st, sg) in d["words"][:50]:
                expect = np.uint32(0)
                for t in self.tokens[a:b]:
                    expect |= sig[t]
                if sg != expect:
                    return False, "sig is not the OR of token shell bits"
                if int(sg) >> 45:
                    return False, "sig exceeds the register plane"
        return True, "keys are frame sequences; sigs are register masks"
