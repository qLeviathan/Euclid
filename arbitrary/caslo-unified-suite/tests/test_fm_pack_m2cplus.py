from collections import Counter, defaultdict
from pathlib import Path

from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.memory.fm_pack import CorpusPack


def _records():
    return [
        CorpusRecord('r1','r1','alpha beta alpha gamma','mem','s1',{}),
        CorpusRecord('r2','r2','alpha beta delta','mem','s2',{}),
    ]


def test_fm_exact_counts_and_docsep_boundary():
    p=CorpusPack.build(_records()); t=p.tokenizer
    assert p.count(t.encode('alpha beta')) == 2
    hist=p.forward.continuation_histogram(t.encode('alpha beta'),docsep=p.docsep)
    assert hist == Counter({t.token_to_id[' ']:2})  # lexical tokenizer retains whitespace
    # No exact pattern may cross the inserted document separator.
    cross=t.encode('gammaalpha') if 'gammaalpha' in t.token_to_id else None
    assert cross is None
    # Explicit token sequence gamma + alpha is absent because DOCSEP separates documents.
    assert p.count([t.token_to_id['gamma'],t.token_to_id['alpha']]) == 0


def test_fm_candidate_histogram_matches_explicit_context_oracle():
    recs=_records(); p=CorpusPack.build(recs); t=p.tokenizer
    oracle=[defaultdict(Counter) for _ in range(5)]
    contexts=set()
    for r in recs:
        seq=t.encode(r.text)
        for i,tok in enumerate(seq):
            for d in range(1,min(4,i)+1):
                ctx=tuple(seq[i-d:i]); oracle[d][ctx][tok]+=1; contexts.add((d,ctx))
    for d,ctx in contexts:
        got=p.forward.continuation_histogram(ctx,docsep=p.docsep)
        assert got == oracle[d][ctx]


def test_pack_save_load_roundtrip(tmp_path: Path):
    p=CorpusPack.build(_records()); p.save(tmp_path/'pack')
    q=CorpusPack.load(tmp_path/'pack'); t=q.tokenizer
    pat=t.encode('alpha beta')
    assert q.count(pat)==p.count(pat)
    assert q.forward.continuation_histogram(pat,docsep=q.docsep)==p.forward.continuation_histogram(pat,docsep=p.docsep)
    assert [x.record_id for x in q.locate_sources(pat)] == [x.record_id for x in p.locate_sources(pat)]
