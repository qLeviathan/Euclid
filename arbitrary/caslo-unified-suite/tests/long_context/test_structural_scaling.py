from caslo_lm.memory import LanguageMemory,retrieve

def test_long_context_retrieval_does_not_scan_full_history():
    # This tests the implemented bounded suffix memory, not the still-open 128K hierarchical theorem.
    seq=[(i*17+3)%251 for i in range(10000)]
    m=LanguageMemory(max_context=16); m.observe(seq)
    r=retrieve(seq[:-1],m)
    assert r.depth<=16
    assert len(r.touched_nodes)<=1
