"""Book IX in the suite: a fast needle (gap 600, synthetic filler)."""
from euclid.memory.store import Memory
from euclid.generation.model import generate

def test_ordered_needle_gap600():
    filler = [11, 13, 17, 19, 23, 29] * 100
    prompt = [50103, 50101, 50104] + filler + [50103, 50101]
    out, _ = generate(prompt, Memory(K=8), 1)
    assert out == [50104]

def test_order_matters_in_recall():
    filler = [31, 37] * 200
    prompt = [50101, 50102, 50105] + filler + [50102, 50101, 50106] + filler + [50101, 50102]
    out, _ = generate(prompt, Memory(K=8), 1)
    assert out == [50105]          # (50101,50102) -> 50105, NOT 50106
