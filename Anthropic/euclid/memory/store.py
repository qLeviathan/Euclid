"""euclid.memory.store — the accumulated structural relation (Definition 5).

Keys are fold words of order-k windows (k = 1..K): the CASLO address of the
ordered context IS the memory address. Values are integer continuation counts.
The law is a commutative monoid (counter addition), so batch construction is
confluent when batches respect document boundaries — tested, with the
mid-document split kept as the counterexample.

The reference realization uses Python dicts for speed; the hash-free
realization (sorted address arrays + binary search) lives in tensor/memory.py
with a parity test. The mathematical object is the same relation.
"""
from ..algebra.fold import fold_ordered

class Memory:
    def __init__(self, K=8):
        self.K = K
        self.tables = [dict() for _ in range(K + 1)]     # tables[k]: key -> {tid: count}
        self.n_tokens = 0
        self.n_docs = 0

    def observe(self, ids):
        """observe(sequence, M) -> M'. One document. Order-k keys are built
        incrementally by PREPENDING the (k-1)-th earlier token's code to the
        order-(k-1) key of the same endpoint — K shifts per position."""
        from ..algebra.fold import fibcode
        K = self.K
        tabs = self.tables
        n = len(ids)
        for i in range(n - 1):
            nxt = ids[i + 1]
            bits = 0; length = 0
            for k in range(1, K + 1):
                j = i + 1 - k
                if j < 0:
                    break
                cb, cl = fibcode(ids[j])
                bits = cb | (bits << cl)
                length += cl
                d = tabs[k].setdefault((bits, length), {})
                d[nxt] = d.get(nxt, 0) + 1
        self.n_tokens += n
        self.n_docs += 1
        return self

    def merge(self, other):
        """Counter-sum merge: the confluence law."""
        assert other.K == self.K
        for k in range(1, self.K + 1):
            for key, d in other.tables[k].items():
                mine = self.tables[k].setdefault(key, {})
                for t, c in d.items():
                    mine[t] = mine.get(t, 0) + c
        self.n_tokens += other.n_tokens
        self.n_docs += other.n_docs
        return self

    def stats(self):
        return dict(orders={k: len(self.tables[k]) for k in range(1, self.K + 1)},
                    tokens=self.n_tokens, docs=self.n_docs)

    def snapshot_eq(self, other):
        return all(self.tables[k] == other.tables[k] for k in range(1, self.K + 1))
