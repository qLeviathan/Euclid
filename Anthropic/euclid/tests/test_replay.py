from euclid.memory.store import Memory
from euclid.trace.replay import replay, verify

TOY = [1, 2, 3, 4, 1, 2, 3, 5, 1, 2, 3, 4]

def test_theorem_k_replay_identity():
    M = Memory(K=4).observe(TOY)
    out1, tr1 = replay([1, 2], M, 6)
    assert verify([1, 2], M, out1, [dict(r) for r in tr1])
