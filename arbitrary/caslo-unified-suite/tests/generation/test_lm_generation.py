from caslo_lm.corpus import ByteTokenizer
from caslo_lm.memory import LanguageMemory
from caslo_lm.generation import CASLOModel
from caslo_lm.trace import replay_generation_trace


def make_model():
    t=ByteTokenizer(); m=LanguageMemory(8)
    m.observe(t.encode("Alice was beginning to get very tired. Alice was considering the book.",True,True))
    return t,CASLOModel(m,width=256,temporal_base=24)


def test_theorem_e_deterministic_generation():
    t,m1=make_model(); p=t.encode("Alice was ",True,False); m1.prime(p); init=m1.fabric.snapshot(); out1=m1.generate(16,t.EOS)
    _,m2=make_model(); m2.prime(p); out2=m2.generate(16,t.EOS)
    assert out1==out2
    assert m1.fabric.snapshot()==m2.fabric.snapshot()


def test_theorem_k_replay_identity():
    t,m=make_model(); m.prime(t.encode("Alice ",True,False)); init=m.fabric.snapshot(); m.generate(12,t.EOS)
    r=replay_generation_trace(m.trace,m.width,m.temporal_base,init)
    assert r["ok"]
