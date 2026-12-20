from caslo_lm.corpus.shards import load_manifest
from caslo_lm.qa import build_typed_relation_graph, RecursiveTypedRelationAnswerer
from caslo_lm.qa.typed_relations import recursive_relation_state


def _rows84(): return load_manifest('data/fineweb_runtime84_manifest.json')


def test_relation_graph_scales_with_added_fineweb_viewer_records():
    g64=build_typed_relation_graph(load_manifest('data/fineweb_runtime64_manifest.json'))
    g84=build_typed_relation_graph(_rows84())
    assert len(g84.relations) > len(g64.relations)
    assert g84.stats()['source_records']==84
    assert g84.stats()['predicates'] > g64.stats()['predicates']


def test_typed_multihop_answers_are_constructed():
    r=RecursiveTypedRelationAnswerer(_rows84())
    cases={
      'Which company was the Cloud Programmability Division part of, what did it produce, and what programming did Reactive Extensions support?':'Microsoft',
      'Where is the commuter rail battery, what charges it, and when is the stored energy reused?':'Philadelphia',
      'What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?':'Douglas Wilson',
      'Who demonstrated the Wireless Energy Resonant Link, where, and what might it eliminate by 2050?':'Justin Rattner',
      'Who exhibited the champion steer, how much did it weigh and sell for, who bought it, and where was it donated?':'20,000',
    }
    for q,needle in cases.items():
        x=r.ask(q); assert x.supported and needle in x.answer and x.recursive_steps


def test_cross_shard_corroboration_and_intersection():
    r=RecursiveTypedRelationAnswerer(_rows84())
    a=r.ask('Which Miracle Worker dates are corroborated by both shards?')
    b=r.ask('Which pneumonia severity scoring systems are independently named in both shards?')
    assert a.supported and 'November 10' in a.answer
    assert b.supported and 'CURB-65' in b.answer and 'SMART-COP' in b.answer


def test_typed_numeric_reasoning_is_recursive_bit_state():
    r=RecursiveTypedRelationAnswerer(_rows84()).ask('How many percentage points higher was the central-city share of private schools than public schools?')
    assert r.supported and '18 percentage points' in r.answer
    assert r.numeric_state['difference']==18
    assert r.numeric_state['steps']==18
    assert r.numeric_state['difference_bits']


def test_compact_parent_pointer_proof_survives_all_real_relation_leaves():
    g=build_typed_relation_graph(_rows84())
    state,steps=recursive_relation_state(g.relations,width=2048)
    assert len(steps)==len(g.relations)
    assert len(state['semantic_state_bits']) < 32
    assert len(state['proof_nodes'])==len(g.relations)
    assert state['proof_nodes'][-1]['parent_node_id']==len(g.relations)-1
