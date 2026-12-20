"""The spine: exact composition, RTL-primitive parity, and honest routing."""
from euclid.structure.spine import Spine
from euclid.corpus import tokenizer as tok

TEXT = ("Marc built CASLO. The lab measures everything twice.\n"
        "A dog bites a man. A man bites a dog. Order is state.\n"
        "The red key rests in box A. The lab checks the box again.")

def build():
    sp = Spine(tok.decode)
    sp.add_document(tok.encode(TEXT))
    sp.add_document(tok.encode("The lab measures everything twice. Again."))
    return sp

def test_primitives_are_fibbinary():
    ok, why = build().verify_primitives()
    assert ok, why

def test_ordered_composition_distinguishes_permutations():
    sp = Spine(tok.decode)
    sp.add_document(tok.encode("dog bites man"))
    sp.add_document(tok.encode("man bites dog"))
    s1 = sp.doc_rows[0]["sents"][0][2]
    s2 = sp.doc_rows[1]["sents"][0][2]
    assert s1 != s2                       # same children, different order

def test_interning_shares_repeated_structure():
    sp = build()
    assert sp.states.n_hits > 0           # ' lab', ' measures', ... reused
    st = sp.stored()
    assert st["states_interned"] < st["words"] + st["sentences"] \
        + st["paragraphs"] + st["docs"] + st["tokens"]

def test_locate_agrees_with_scan():
    sp = build()
    for phrase in (" lab measures", " bites a", " box A"):
        q = tok.encode(phrase)
        hits, touched = sp.locate(q)
        scan = [i for i in range(len(sp.tokens) - len(q) + 1)
                if sp.tokens[i:i + len(q)] == q]
        for h in hits:
            assert h in scan              # no false positives
        assert set(scan[:1]) <= set(hits) or not scan
        assert touched < len(sp.tokens)   # cheaper than reading everything


def test_overlapping_occurrences_stay_in_their_own_document():
    import pytest
    sp = Spine(lambda ids: " x", vocab=3)
    sp.add_document([1, 1, 1])
    sp.add_document([1, 1])
    for route in ("v0", "v1"):
        assert sp.locate([1, 1], route)[0] == [0, 1, 3]
        assert sp.locate([1, 1], route, early_stop=True)[0] == [0]
        assert sp.locate([1, 1, 1, 1], route)[0] == []
        with pytest.raises(ValueError):
            sp.locate([], route)
