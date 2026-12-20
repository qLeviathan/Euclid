import json
from pathlib import Path

from caslo_lm.runtime.config import load_config
from caslo_lm.runtime.bundle import compile_bundle, load_bundle
from caslo_lm.runtime.service import MonolithicRuntime
from caslo_lm.reasoning import RecursiveMathEngine
from caslo_lm.qa.multistep_math import MultiStepMathReasoner
from caslo_lm.runtime.fpga_transport import CandidateWork, encode_request


def test_monolith_bundle_is_compiled_mmap_and_relation_snapshot(tmp_path):
    cfg=load_config('configs/monolith.json')
    out=tmp_path/'model'; meta=compile_bundle(cfg,root='.',output=out)
    assert meta['records']==84
    assert (out/'corpus_pack'/'forward_bwt.npy').exists()
    assert (out/'relations'/'subject.npy').exists()
    b=load_bundle(out,load_source_records=False,prewarm='metadata')
    assert b.pack.count(b.pack.tokenizer.encode('Knox College')) >= 1
    assert b.relations.find(subject='Knox College',predicate='hosted')


def test_all_multistep_programs_resolve_from_compiled_model(tmp_path):
    cfg=load_config('configs/monolith.json'); out=tmp_path/'model'; compile_bundle(cfg,root='.',output=out)
    r=MonolithicRuntime(load_bundle(out,load_source_records=False))
    assert len(r.programs)==8
    for pid in r.programs:
        x=r.math_program(pid,physicalize=False)
        assert x['result']['supported'], (pid,x['result']['reason'])
        assert x['result']['math']['steps']


def test_unit_and_chunk_math_realizations_have_same_landing(tmp_path):
    cfg=load_config('configs/monolith.json'); out=tmp_path/'model'; compile_bundle(cfg,root='.',output=out)
    b=load_bundle(out,load_source_records=False)
    spec=json.loads((out/'reasoning_programs.json').read_text())['programs'][-1]
    a=MultiStepMathReasoner(b.relations,b.pack.tokenizer,max_steps=4096,transition_mode='unit').run(spec,physicalize=False)
    c=MultiStepMathReasoner(b.relations,b.pack.tokenizer,max_steps=4096,transition_mode='zeck_chunk').run(spec,physicalize=False)
    assert a.supported and c.supported
    assert a.math['output']==c.math['output']
    assert sum(len(s['transitions']) for s in c.math['steps']) < sum(len(s['transitions']) for s in a.math['steps'])


def test_config_can_switch_byte_tokenization(tmp_path):
    cfg=load_config('configs/monolith.json',overrides=['tokenizer.method=byte','corpus.max_records=4'])
    out=tmp_path/'byte'; compile_bundle(cfg,root='.',output=out); b=load_bundle(out,load_source_records=False)
    assert b.pack.tokenizer.vocab_size==256
    assert b.pack.tokenizer.decode(b.pack.tokenizer.encode('hello'))=='hello'


def test_fpga_work_packet_is_bounded_by_candidate_batch():
    rows=[CandidateWork(7,3,8,0b10101),CandidateWork(9,1,2,0b1001)]
    pkt=encode_request(123,0b1010,rows,width=64)
    assert pkt.startswith(b'CSL1') and len(pkt) < 128
