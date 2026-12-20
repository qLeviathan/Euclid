from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.qa import CASLOQuestionAnswerer


def _qa():
    rows=[
        CorpusRecord('clara','Clara','Two year old Clara Woodward has cancer. A Car Wash will be held Saturday July 23 at Java Jet in Kennewick.','fixture','s0',{}),
        CorpusRecord('spencer','Spencer','San Francisco 49ers cornerback Shawntae Spencer will miss the rest of the season with a torn ligament in his left knee. Spencer will be placed on injured reserve after surgery.','fixture','s1',{}),
        CorpusRecord('system','Run result','The largest integrated run used 67,108,864 tokens and 279,620 hierarchy nodes. Schedule selected: low_to_high.','fixture','s2',{}),
    ]
    return CASLOQuestionAnswerer(rows,anchor_len=8)


def test_qa_extracts_grounded_event_and_quantity():
    qa=_qa()
    r=qa.ask('What fundraiser was arranged to help Clara Woodward?',physicalize=False)
    assert r.supported and r.answer.lower() == 'car wash'
    r=qa.ask('How many hierarchy nodes were used in the largest integrated run?',physicalize=False)
    assert r.supported and '279,620' in r.answer


def test_qa_extracts_schedule_and_refuses_unsupported():
    qa=_qa()
    r=qa.ask('Which schedule was selected in the largest integrated run?',physicalize=False)
    assert r.supported and r.answer.lower() == 'low_to_high'
    r=qa.ask('What is the capital of Mars?',physicalize=False)
    assert not r.supported
    assert 'Not supported' in r.answer


def test_question_and_answer_are_physically_committed():
    qa=_qa()
    before=qa.model.fabric.snapshot()
    r=qa.ask('What fundraiser was arranged to help Clara Woodward?',physicalize=True)
    assert r.supported
    assert any(x['role']=='question' for x in r.physical_trace)
    assert any(x['role']=='answer' for x in r.physical_trace)
    assert qa.model.fabric.snapshot() != before
    for x in r.physical_trace:
        if 'schedule_cascades' in x:
            finals={z['final_state'] for z in x['schedule_cascades']}
            assert len(finals)==1
