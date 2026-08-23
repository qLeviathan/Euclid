import random
from euclid.memory.store import Memory
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state

DOC1 = [5, 7, 9, 5, 7, 11, 5, 7, 9]
DOC2 = [9, 5, 7, 9, 2, 2, 3]

def test_observe_and_retrieve():
    M = Memory(K=4).observe(DOC1)
    s = seed_state([5, 7])
    r = retrieve(s, M)
    assert r["order"] == 2 and set(r["candidates"]) == {9, 11}
    assert r["candidates"][9] == 2 and r["candidates"][11] == 1

def test_confluence_document_batches():
    """THEOREM (memory law): batch construction == sequential when batches
    respect document boundaries."""
    A = Memory(K=4).observe(DOC1).observe(DOC2)
    B1 = Memory(K=4).observe(DOC1)
    B2 = Memory(K=4).observe(DOC2)
    assert B1.merge(B2).snapshot_eq(A)

def test_counterexample_mid_document_split():
    """COUNTEREXAMPLE (recorded per Book XXIV): splitting inside a document
    loses cross-cut windows — the law predicts confluence only for legal
    (document-respecting) batches."""
    A = Memory(K=4).observe(DOC1)
    B1 = Memory(K=4).observe(DOC1[:5])
    B2 = Memory(K=4).observe(DOC1[5:])
    assert not B1.merge(B2).snapshot_eq(A)
