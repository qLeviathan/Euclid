from caslo_lm.corpus import ByteTokenizer
from caslo_lm.memory import LanguageMemory,retrieve


def test_theorem_c_memory_reconstruction_and_order():
    t=ByteTokenizer(); m=LanguageMemory(max_context=6)
    seq=t.encode("ABC ABC ABD",True,True); m.observe(seq)
    r=retrieve(t.encode("ABC ",True,False),m)
    assert r.candidates
    assert m.reconstruct_node_sequence(r.node_id)==tuple(t.encode("ABC ",True,False)[-r.depth:])


def test_theorem_d_context_changes_retrieval():
    t=ByteTokenizer(); m=LanguageMemory(max_context=8)
    m.observe(t.encode("the cat sat. the dog ran.",True,True))
    a=retrieve(t.encode("the cat ",True,False),m)
    b=retrieve(t.encode("the dog ",True,False),m)
    assert {c.token_id for c in a.candidates}!={c.token_id for c in b.candidates} or a.node_id!=b.node_id
