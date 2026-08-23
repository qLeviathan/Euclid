from caslo_lm.memory.hierarchical import HierarchicalContext


def test_hierarchy_retrieves_distant_ordered_fact_without_history_scan():
    h = HierarchicalContext(block_size=16, fanout=4, local_tail=8)
    h.observe(range(4))
    h.add_fact((91, 17), 233, position=h.total_tokens)
    h.observe(range(4, 10000))
    r = h.lookup((91, 17))
    assert r.found and r.value == 233
    assert r.distance > 9900
    assert len(r.touched_nodes) <= h.active_summary_count()
    assert len(r.touched_nodes) < 32
    assert not h.lookup((17, 91)).found


def test_hierarchy_active_state_grows_logarithmically():
    h = HierarchicalContext(block_size=32, fanout=8, local_tail=8)
    h.observe(range(100000))
    assert h.active_summary_count() < 64
    assert len(h.nodes) < 4000
