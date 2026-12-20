from caslo_lm.corpus.shards import load_manifest
from caslo_lm.memory.fm_pack import CorpusPack
from caslo_lm.generation.m2cplus import M2CPlusModel
from caslo_lm.qa.typed_relations import build_typed_relation_graph


def _records():
    return load_manifest('data/fineweb_runtime84_manifest.json')


def test_new_typed_relation_ids_are_compact_interned_not_hash_addresses():
    g=build_typed_relation_graph(_records())
    assert [r.relation_id for r in g.relations] == list(range(1,len(g.relations)+1))
    assert max(r.relation_id for r in g.relations) == len(g.relations)


def test_three_domain_reasoning_constructs_answer_and_traces_why():
    recs=_records(); pack=CorpusPack.build(recs)
    q='What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?'
    m=M2CPlusModel(recs,pack=pack,width=64,temporal_base=8)
    run=m.run(q,max_new=80,policy='tri_domain_v1',reasoning_question=q)
    assert run.generated_text.startswith('Knox College hosted the fifth Lincoln-Douglas debate')
    assert 'Rodney Davis' in run.generated_text and 'Douglas Wilson' in run.generated_text
    assert run.trace
    assert run.trace[0]['arbitration']['winning_domains'] == ['reasoning']
    assert 'recursive proof cursor' in run.trace[0]['arbitration']['reason']
    assert run.trace[0]['domains']['reasoning']['relations']
    assert run.trace[0]['physical']['after']
    assert run.novelty['relation'] == 1


def test_frozen_m2_attractor_is_control_not_canonical_failure():
    recs=_records(); pack=CorpusPack.build(recs)
    seq=pack.tokenizer.encode(recs[0].text)
    prompt=pack.tokenizer.decode(seq[:50])
    frozen=M2CPlusModel(recs,pack=pack,width=64,temporal_base=8).run(prompt,max_new=128,policy='frozen_m2_live_first')
    tri=M2CPlusModel(recs,pack=pack,width=64,temporal_base=8).run(prompt,max_new=128,policy='tri_domain_v1')
    v2=M2CPlusModel(recs,pack=pack,width=64,temporal_base=8).run(prompt,max_new=128,policy='tri_domain_v2_structure_escape')
    assert frozen.orbit['first_repeat_step'] is not None
    # New policies are experiments, not declared solved; on this calibration prompt they must enlarge the explored state set.
    assert tri.orbit['states_seen'] > frozen.orbit['states_seen']
    assert v2.orbit['states_seen'] >= tri.orbit['states_seen']
    assert v2.novelty['relation'] >= 1
    assert all(row['physical']['after'] for row in frozen.trace)
