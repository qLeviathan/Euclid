from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.qa import CASLOQuestionAnswerer, RecursiveStateAnswerer


def _rqa():
    rows=[
        CorpusRecord('summit','Summit','World leaders from 47 nations convened for the Nuclear Security Summit.','fixture','s0',{}),
        CorpusRecord('kit','Science kit','The Magic School Bus polymer science kit includes 20 experiments.','fixture','s1',{}),
    ]
    qa=CASLOQuestionAnswerer(rows,anchor_len=8)
    return RecursiveStateAnswerer(qa)


def test_recursive_comparison_constructs_new_answer():
    r=_rqa().ask('Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?')
    assert r.supported
    assert '47' in r.answer and '20' in r.answer and '27' in r.answer
    assert len(r.leaves)==2
    assert len(r.difference_walk)==27
    assert r.difference_walk[-1].after_value==47


def test_recursive_answer_commit_is_bit_state_recursion():
    r=_rqa().ask('Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?')
    assert r.answer_recursion
    assert all(x['before_bits'] and x['after_bits'] for x in r.answer_recursion)
    assert [x['depth'] for x in r.answer_recursion] == list(range(len(r.answer_recursion)))
    assert r.ordered_fold['semantic_structural_id'] > 0


def test_recursive_difference_accumulator_and_batch_confluence():
    r=_rqa().ask('Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?')
    s=r.difference_summary
    assert s['difference']==27
    assert s['difference_bits']
    assert s['semantic_landing_equal'] is True
    assert r.difference_walk[-1].difference_after_value==27


def test_recursive_answer_commit_equals_iterative_commit():
    from caslo_live.canonicalizer import Canonicalizer
    from caslo_live.zeckendorf import encode, bitstring
    from caslo_lm.generation.interact import interact_candidate

    rqa=_rqa()
    r=rqa.ask('Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?')
    ids=rqa.qa.tokenizer.encode(r.answer, add_new=True)
    c=Canonicalizer(rqa.width)
    iterative=[]
    for i,tok in enumerate(ids):
        before=c.snapshot()
        interaction=interact_candidate(before,int(tok),1,i+1,rqa.width,rqa.temporal_base)
        positions=[rqa.temporal_base+j for j,b in enumerate(encode(int(tok)+1)) if b]
        schedule=interaction.best_schedule
        groups=[positions] if schedule=='simultaneous' else [[p] for p in sorted(positions, reverse=(schedule=='high_to_low'))]
        for g in groups:
            if len(g)>1: c.inject_positions(g)
            else: c.inject(g[0],1)
        iterative.append(bitstring(c.snapshot()))
    assert iterative == [x['after_bits'] for x in r.answer_recursion]
