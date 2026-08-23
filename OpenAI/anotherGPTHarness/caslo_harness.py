from __future__ import annotations
import json, math, random, re, time, hashlib, statistics
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
from pathlib import Path
from typing import Dict, List, Tuple, Iterable, Optional

try:
    import torch
except Exception:
    torch = None

# ---------- Fibonacci / Zeckendorf ----------

def fibs(n: int) -> List[int]:
    if n <= 0:
        return []
    f = [1, 2]
    while len(f) < n:
        f.append(f[-1] + f[-2])
    return f[:n]


def zeck_value(d: List[int]) -> int:
    fs = fibs(len(d))
    return sum(a*b for a,b in zip(d, fs))


def zeck_encode(v: int) -> List[int]:
    if v < 0:
        raise ValueError('Zeckendorf oracle is non-negative')
    if v == 0:
        return [0]
    fs = [1, 2]
    while fs[-1] <= v:
        fs.append(fs[-1] + fs[-2])
    if fs[-1] > v:
        fs.pop()
    out = [0] * len(fs)
    r = v
    for i in range(len(fs)-1, -1, -1):
        if fs[i] <= r:
            out[i] = 1
            r -= fs[i]
    assert r == 0
    return trim(out)


def trim(d: List[int]) -> List[int]:
    d = list(d)
    while len(d) > 1 and d[-1] == 0:
        d.pop()
    return d


def zeck_valid(d: List[int]) -> bool:
    return all(x in (0,1) for x in d) and all(not(d[i] and d[i+1]) for i in range(len(d)-1))


@dataclass
class CanonMetrics:
    events: int = 0
    duplicate_events: int = 0
    adjacency_events: int = 0
    changed_cells: int = 0
    occupancy_toggles: int = 0
    max_nonzero: int = 0


def _occ(x: int) -> int:
    return int(x != 0)


def local_canonicalize(digits: List[int], max_steps: int = 1_000_000) -> Tuple[List[int], CanonMetrics]:
    """Value-preserving local Fibonacci rewrite engine.

    LSB-first coefficients for F2,F3,... . This is a recurrence-derived
    reference transducer, independent of greedy zeck_encode().
    """
    d = list(digits) + [0] * 8
    m = CanonMetrics(max_nonzero=sum(x != 0 for x in d))
    steps = 0

    def touch(before: Dict[int,int], after: Dict[int,int]):
        idxs = set(before) | set(after)
        m.changed_cells += sum(before.get(i, d[i]) != after.get(i, d[i]) for i in idxs)
        m.occupancy_toggles += sum(_occ(before.get(i, d[i])) != _occ(after.get(i, d[i])) for i in idxs)

    while True:
        changed = False
        # First remove multiplicities, lowest Fibonacci shell first.
        for i, x in enumerate(d):
            if x >= 2:
                if i + 2 >= len(d):
                    d.extend([0] * 8)
                if i == 0:              # 2F2 = F3
                    before = {0:d[0],1:d[1]}
                    d[0] -= 2; d[1] += 1
                    after = {0:d[0],1:d[1]}
                elif i == 1:            # 2F3 = F4 + F2
                    before = {0:d[0],1:d[1],2:d[2]}
                    d[1] -= 2; d[0] += 1; d[2] += 1
                    after = {0:d[0],1:d[1],2:d[2]}
                else:                   # 2Fk = F{k+1} + F{k-2}
                    before = {i-2:d[i-2],i:d[i],i+1:d[i+1]}
                    d[i] -= 2; d[i+1] += 1; d[i-2] += 1
                    after = {i-2:d[i-2],i:d[i],i+1:d[i+1]}
                touch(before, after)
                m.events += 1; m.duplicate_events += 1
                steps += 1; changed = True
                break
        if changed:
            m.max_nonzero = max(m.max_nonzero, sum(x != 0 for x in d))
            if steps >= max_steps: raise RuntimeError('local canonicalizer did not terminate')
            continue

        # Then remove adjacent 1s: Fk + F{k+1} = F{k+2}.
        for i in range(len(d)-1):
            if d[i] and d[i+1]:
                if i+2 >= len(d): d.extend([0]*8)
                before = {i:d[i],i+1:d[i+1],i+2:d[i+2]}
                d[i] -= 1; d[i+1] -= 1; d[i+2] += 1
                after = {i:d[i],i+1:d[i+1],i+2:d[i+2]}
                touch(before, after)
                m.events += 1; m.adjacency_events += 1
                steps += 1; changed = True
                break
        if changed:
            m.max_nonzero = max(m.max_nonzero, sum(x != 0 for x in d))
            if steps >= max_steps: raise RuntimeError('local canonicalizer did not terminate')
            continue
        break

    return trim(d), m


def add_local(a: List[int], b: List[int]) -> Tuple[List[int], CanonMetrics]:
    L = max(len(a), len(b))
    raw = [(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(L)]
    return local_canonicalize(raw)


def paper_rule_value_tests(max_k: int = 128) -> Dict[str,int]:
    """Exhaustively verify the local identities stated in Ahlbach et al. across offsets."""
    fs = [0,1]  # conventional F0,F1
    for _ in range(max_k+10): fs.append(fs[-1]+fs[-2])
    checks = 0
    # Four-wide rules, weights left->right F{k+3}, F{k+2}, F{k+1}, Fk.
    rules = []
    for x in (0,1,2):
        rules.append(([0,2,0,x],[1,0,0,x+1]))
        rules.append(([0,3,0,x],[1,1,0,x+1]))
        rules.append(([0,2,1,x],[1,1,0,x]))
        rules.append(([0,1,2,x],[1,0,1,x]))
    for k in range(2,max_k):
        w = [fs[k+3],fs[k+2],fs[k+1],fs[k]]
        for lhs,rhs in rules:
            assert sum(a*b for a,b in zip(lhs,w)) == sum(a*b for a,b in zip(rhs,w))
            checks += 1
        w3=[fs[k+2],fs[k+1],fs[k]]
        assert sum(a*b for a,b in zip([0,1,1],w3)) == sum(a*b for a,b in zip([1,0,0],w3))
        checks += 1
    return {'paper_rule_value_checks': checks}


# ---------- CASLO language state ----------

@dataclass(frozen=True)
class TokenState:
    token_id: int
    address: Tuple[int,...]


def token_state(token_id: int) -> TokenState:
    return TokenState(token_id, tuple(zeck_encode(token_id + 1)))


@dataclass
class SequenceState:
    address: Tuple[int,...]
    n: int
    d: int
    order: Tuple[int,...]
    level: int
    cycle: int


ORDER_BASE = 65537

def sequence_state(tokens: List[int]) -> SequenceState:
    """Small-window exact ordered state.

    content address = Zeckendorf of sum(token_id+1)
    order rail      = Zeckendorf of base-B positional sequence code.
    This gives an exact order coordinate for bounded windows and is tested for collisions.
    """
    content_val = sum(t+1 for t in tokens)
    code = 1
    for t in tokens:
        code = code * ORDER_BASE + (t+1)
    d = 0 if len(tokens)<2 else abs(tokens[-1]-tokens[-2])
    return SequenceState(
        tuple(zeck_encode(content_val)), len(tokens), d,
        tuple(zeck_encode(code)), int(math.ceil(math.log2(max(1,len(tokens))))), len(tokens)
    )


def seq_key(tokens: List[int]) -> Tuple[int,Tuple[int,...]]:
    s = sequence_state(tokens)
    return (s.n, s.order)


def fold_ordered(left: List[int], right: List[int], n:int=0, d:int=0, order:int=0):
    out, metrics = add_local(left, right)
    return out, {'n':n,'d':d,'order':order, **asdict(metrics)}


# ---------- Tokenizer / static hierarchical language memory ----------

class SimpleTokenizer:
    def __init__(self):
        self.t2i: Dict[str,int] = {}
        self.i2t: List[str] = []
    def _split(self, text:str)->List[str]:
        return re.findall(r"[A-Za-z0-9_]+|[^\w\s]", text.lower())
    def encode(self,text:str,add=True)->List[int]:
        out=[]
        for tok in self._split(text):
            if tok not in self.t2i:
                if not add: continue
                self.t2i[tok]=len(self.i2t); self.i2t.append(tok)
            out.append(self.t2i[tok])
        return out
    def decode(self,ids:Iterable[int])->str:
        toks=[self.i2t[i] for i in ids]
        s=''
        for t in toks:
            if not s: s=t
            elif re.match(r'^[^\w\s]$',t): s+=t
            else: s+=' '+t
        return s


class StaticMemory:
    def __init__(self, scales=(1,2,4,8,16)):
        self.scales=tuple(scales)
        self.table: Dict[Tuple[int,Tuple[int,...]], Counter] = defaultdict(Counter)
        self.tokens_observed=0
    def observe(self,tokens:List[int]):
        for i in range(1,len(tokens)):
            nxt=tokens[i]
            for s in self.scales:
                if i>=s:
                    self.table[seq_key(tokens[i-s:i])][nxt]+=1
            self.tokens_observed += 1
    def observe_stream(self,chunks:Iterable[List[int]]):
        history=[]
        maxs=max(self.scales) if self.scales else 0
        first=True
        for chunk in chunks:
            for nxt in chunk:
                if not first:
                    for s in self.scales:
                        if len(history)>=s:
                            self.table[seq_key(history[-s:])][nxt]+=1
                    self.tokens_observed += 1
                first=False
                history.append(nxt)
                if len(history)>maxs: history=history[-maxs:]
    def retrieve(self,context:List[int]):
        evidence=defaultdict(lambda:{'max_scale':0,'levels':0,'count':0})
        touched=0
        for s in self.scales:
            if len(context) < s: continue
            key=seq_key(context[-s:]); touched+=1
            cnt=self.table.get(key)
            if cnt:
                for tok,c in cnt.items():
                    e=evidence[tok]
                    e['max_scale']=max(e['max_scale'],s)
                    e['levels']+=1; e['count']+=c
        return evidence, touched


# ---------- Hierarchical episodic memory for long-context ----------

@dataclass
class RelBlock:
    size: int
    # key -> next_token -> [count, last_cycle]
    relations: Dict[Tuple[int,...], Dict[int, List[int]]]

    @staticmethod
    def one(key:Tuple[int,...], nxt:int, cycle:int)->'RelBlock':
        return RelBlock(1,{key:{nxt:[1,cycle]}})

    @staticmethod
    def merge(a:'RelBlock',b:'RelBlock')->'RelBlock':
        assert a.size==b.size
        rel={k:{t:list(v) for t,v in c.items()} for k,c in a.relations.items()}
        for k,c in b.relations.items():
            dst=rel.setdefault(k,{})
            for t,(count,last_cycle) in c.items():
                if t not in dst: dst[t]=[count,last_cycle]
                else:
                    dst[t][0]+=count
                    dst[t][1]=max(dst[t][1],last_cycle)
        return RelBlock(a.size+b.size,rel)


class EpisodicHierarchy:
    """Binary-counter hierarchy of prompt-local transitions.
    Query touches at most O(log N) blocks. Each relation retains cycle/recency,
    so merging hierarchy nodes does not erase the order of repeated bindings.
    """
    def __init__(self):
        self.blocks: List[Optional[RelBlock]]=[]
        self.pairs=0
        self.cycle=0
    def add_pair(self,prev:int,nxt:int,cycle:Optional[int]=None):
        if cycle is None:
            cycle=self.cycle
        self.cycle=max(self.cycle,cycle+1)
        key=token_state(prev).address
        carry=RelBlock.one(key,nxt,cycle)
        level=0
        while True:
            if level>=len(self.blocks): self.blocks.append(None)
            if self.blocks[level] is None:
                self.blocks[level]=carry; break
            carry=RelBlock.merge(self.blocks[level],carry)
            self.blocks[level]=None; level+=1
        self.pairs += 1
    def ingest(self,tokens:List[int]):
        for i,(a,b) in enumerate(zip(tokens,tokens[1:])): self.add_pair(a,b,i)
    def retrieve(self,last_token:int):
        key=token_state(last_token).address
        out: Dict[int,List[int]]={}; touches=0
        for b in self.blocks:
            if b is not None:
                touches+=1
                for t,(count,last_cycle) in b.relations.get(key,{}).items():
                    if t not in out: out[t]=[count,last_cycle]
                    else:
                        out[t][0]+=count
                        out[t][1]=max(out[t][1],last_cycle)
        return out,touches


# ---------- Generation ----------

class CasloLM:
    def __init__(self,tok:SimpleTokenizer,static:StaticMemory):
        self.tok=tok; self.static=static
    def generate_step(self,context:List[int],episodic:Optional[EpisodicHierarchy]=None):
        static_ev, static_touches=self.static.retrieve(context)
        epi={}; epi_touches=0
        if episodic is not None and context:
            epi,epi_touches=episodic.retrieve(context[-1])
        candidates=set(static_ev)|set(epi)
        if not candidates:
            return None, {'reason':'no_candidates','static_touches':static_touches,'episodic_touches':epi_touches}
        # current content rail from a bounded active suffix; hierarchy carries distant relation separately.
        active=context[-16:]
        current_addr=zeck_encode(sum(t+1 for t in active))
        traces=[]
        for c in sorted(candidates):
            next_addr,m=fold_ordered(current_addr,zeck_encode(c+1),n=len(context),d=abs(c-context[-1]) if context else 0,order=len(context))
            ev=static_ev.get(c,{'max_scale':0,'levels':0,'count':0})
            epi_count, epi_last = epi.get(c,[0,-1])
            # Semantic resolution is evidence/order based. Physical rewrite cost is measured,
            # not promoted to a language preference without an independent proposition.
            structural=(
                int(epi_count > 0),
                int(epi_last),
                int(epi_count),
                int(ev['max_scale']),
                int(ev['levels']),
                int(ev['count']),
            )
            traces.append({'token_id':c,'token':self.tok.i2t[c], 'episodic_count':int(epi_count),
                           'episodic_last_cycle':int(epi_last), 'static':dict(ev),'interaction':m,
                           'structural_key':structural,'output_address':next_addr})
        # First five dimensions are structural. token-id is only total-order tiebreak.
        traces.sort(key=lambda x:(x['structural_key'], -x['token_id']), reverse=True)
        winner=traces[0]
        top_struct=winner['structural_key']
        equiv=[x for x in traces if x['structural_key']==top_struct]
        return winner['token_id'], {
            'candidates':traces,'winner':winner['token'],'winner_id':winner['token_id'],
            'structural_equivalence_count':len(equiv),
            'tie_break_used':len(equiv)>1,
            'static_touches':static_touches,'episodic_touches':epi_touches
        }
    def generate(self,seed:List[int],n:int=32,use_episodic=True):
        ctx=list(seed)
        epi=EpisodicHierarchy() if use_episodic else None
        if epi is not None: epi.ingest(ctx)
        traces=[]
        for _ in range(n):
            nxt,tr=self.generate_step(ctx,epi)
            traces.append(tr)
            if nxt is None: break
            if epi is not None and ctx: epi.add_pair(ctx[-1],nxt)
            ctx.append(nxt)
        return ctx,traces


# ---------- Tensor realization ----------

def tensor_canonicalize(raw:'torch.Tensor'):
    if torch is None: raise RuntimeError('torch unavailable')
    d=raw.clone().to(torch.int64)
    B,W=d.shape
    events=torch.zeros(B,dtype=torch.int64)
    max_iter=1_000_000
    loops=0
    rows=torch.arange(B)
    while loops < max_iter:
        dup=d>=2
        has_dup=dup.any(dim=1)
        acted=torch.zeros(B,dtype=torch.bool)
        if has_dup.any():
            idx=dup.to(torch.int8).argmax(dim=1)
            r=rows[has_dup]; i=idx[has_dup]
            # i==0
            mask0=i==0
            if mask0.any():
                rr=r[mask0]; d[rr,0]-=2; d[rr,1]+=1
            mask1=i==1
            if mask1.any():
                rr=r[mask1]; d[rr,1]-=2; d[rr,0]+=1; d[rr,2]+=1
            maskn=i>=2
            if maskn.any():
                rr=r[maskn]; ii=i[maskn]
                d[rr,ii]-=2; d[rr,ii+1]+=1; d[rr,ii-2]+=1
            acted[has_dup]=True
        no_dup=~has_dup
        if no_dup.any():
            adj=(d[:,:-1]>0)&(d[:,1:]>0)
            has_adj=adj.any(dim=1)&no_dup
            if has_adj.any():
                idx=adj.to(torch.int8).argmax(dim=1)
                rr=rows[has_adj]; ii=idx[has_adj]
                d[rr,ii]-=1; d[rr,ii+1]-=1; d[rr,ii+2]+=1
                acted[has_adj]=True
        if not acted.any(): break
        events += acted.to(torch.int64)
        loops += 1
    if loops>=max_iter: raise RuntimeError('tensor canonicalizer did not terminate')
    return d,events,loops


# ---------- Benchmarks/tests ----------

def random_canonical(width:int,rng:random.Random,p=.35)->List[int]:
    d=[0]*width
    prev=0
    for i in range(width):
        if not prev and rng.random()<p:
            d[i]=1; prev=1
        else: prev=0
    return trim(d)


def run_all(pdf_text:str, outdir:Path):
    rng=random.Random(1337)
    result={'environment':{},'tests':{},'benchmarks':{},'language':{},'limitations':[]}
    result['environment']['torch']=getattr(torch,'__version__',None)
    result['environment']['cuda']=bool(torch and torch.cuda.is_available())

    # 1 paper rules
    result['tests']['paper_rules']=paper_rule_value_tests(160)

    # 2 exhaustive arithmetic small
    t0=time.perf_counter(); checks=0
    for a in range(128):
        za=zeck_encode(a)
        for b in range(128):
            out,m=add_local(za,zeck_encode(b))
            assert zeck_valid(out) and zeck_value(out)==a+b and out==zeck_encode(a+b)
            checks+=1
    result['tests']['exhaustive_add']={'pairs':checks,'seconds':time.perf_counter()-t0}

    # 3 randomized large-width arithmetic
    t0=time.perf_counter(); N=250; total_events=0; total_toggles=0
    for _ in range(N):
        a=random_canonical(2048,rng,.18); b=random_canonical(2048,rng,.18)
        out,m=add_local(a,b)
        assert zeck_valid(out)
        assert zeck_value(out)==zeck_value(a)+zeck_value(b)
        total_events+=m.events; total_toggles+=m.occupancy_toggles
    result['tests']['random_2048_add']={'cases':N,'seconds':time.perf_counter()-t0,
        'mean_events':total_events/N,'mean_occupancy_toggles':total_toggles/N}

    # 4 schedule confluence: batch D=m vs sequential and random partitions
    confluence=0; schedule_diff=0; activity=[]
    for _ in range(250):
        start=random_canonical(128,rng,.2)
        mtotal=rng.randint(1,128)
        raw=start.copy()+[0]*8; raw[0]+=mtotal
        batch,bm=local_canonicalize(raw)
        seq=start; seq_events=0; seq_tog=0
        for _j in range(mtotal):
            r=seq.copy()+[0]*4; r[0]+=1
            seq,sm=local_canonicalize(r); seq_events+=sm.events; seq_tog+=sm.occupancy_toggles
        assert batch==seq
        # random partition
        rem=mtotal; parts=[]
        while rem:
            x=rng.randint(1,min(rem,9)); parts.append(x); rem-=x
        part=start; pe=0; pt=0
        for x in parts:
            r=part.copy()+[0]*4; r[0]+=x
            part,pm=local_canonicalize(r); pe+=pm.events; pt+=pm.occupancy_toggles
        assert part==batch
        confluence+=1
        if (bm.events,bm.occupancy_toggles)!=(seq_events,seq_tog): schedule_diff+=1
        activity.append({'m':mtotal,'batch_events':bm.events,'seq_events':seq_events,'partition_events':pe,
                         'batch_toggles':bm.occupancy_toggles,'seq_toggles':seq_tog,'partition_toggles':pt})
    result['tests']['schedule_confluence']={'cases':confluence,'semantic_failures':0,
        'physical_path_differences':schedule_diff,
        'mean_batch_events':statistics.mean(x['batch_events'] for x in activity),
        'mean_sequential_events':statistics.mean(x['seq_events'] for x in activity),
        'mean_partition_events':statistics.mean(x['partition_events'] for x in activity)}

    # 5 order state collision test exact bounded coordinate
    seen={}; collisions=0; perms=0
    alphabet=list(range(6))
    import itertools
    for tup in itertools.product(alphabet, repeat=5):
        k=seq_key(list(tup)); perms+=1
        if k in seen and seen[k]!=tup: collisions+=1
        else: seen[k]=tup
    result['tests']['ordered_state']={'sequences':perms,'collisions':collisions,'length':5,'alphabet':6}

    # 6 toy language
    tok=SimpleTokenizer()
    toy='''the cat sat on the mat .\nthe dog sat on the rug .\nthe cat ate the fish .\nthe dog ate the food .'''
    toy_ids=tok.encode(toy)
    mem=StaticMemory((1,2,4,8,16)); mem.observe(toy_ids)
    lm=CasloLM(tok,mem)
    p1=tok.encode('the cat sat on the')
    n1,tr1=lm.generate_step(p1,None)
    p2=tok.encode('the cat')
    n2,tr2=lm.generate_step(p2,None)
    result['language']['toy']={
        'prompt1':'the cat sat on the','prediction1':tok.i2t[n1] if n1 is not None else None,'trace1':tr1,
        'prompt2':'the cat','prediction2':tok.i2t[n2] if n2 is not None else None,'trace2':tr2,
    }

    # 7 PDF natural-language heldout and generation
    corpus_tok=SimpleTokenizer(); ids=corpus_tok.encode(pdf_text)
    split=max(10,int(len(ids)*0.8)); train=ids[:split]; test=ids[split:]
    cmem=StaticMemory((1,2,4,8,16)); cmem.observe(train); clm=CasloLM(corpus_tok,cmem)
    correct=0; covered=0; eval_n=0; no_cand=0
    by_scale=Counter()
    for j in range(16,len(test)):
        ctx=test[max(0,j-16):j]
        true=test[j]
        pred,tr=clm.generate_step(ctx,None)
        eval_n+=1
        if pred is None: no_cand+=1; continue
        cand_ids=[x['token_id'] for x in tr['candidates']]
        if true in cand_ids: covered+=1
        if pred==true: correct+=1
        if tr['candidates']: by_scale[tr['candidates'][0]['static']['max_scale']]+=1
    seed=train[-16:]
    gout,gtrace=clm.generate(seed,32,use_episodic=False)
    result['language']['pdf_corpus']={'tokens':len(ids),'train_tokens':len(train),'test_tokens':len(test),
        'eval_positions':eval_n,'candidate_recall':covered/max(1,eval_n),'next_token_accuracy':correct/max(1,eval_n),
        'no_candidate_rate':no_cand/max(1,eval_n),'generated_32':corpus_tok.decode(gout[-32:]),
        'winner_scale_histogram':dict(by_scale)}

    # 8 long-context episodic recall, dynamic context only
    longres=[]
    # fresh tokenizer with all synthetic symbols fixed before use
    ltok=SimpleTokenizer(); ltok.encode('alpha red filler query')
    alpha=ltok.t2i['alpha']; red=ltok.t2i['red']; filler=ltok.t2i['filler']
    empty=StaticMemory((1,2,4,8,16)); llm=CasloLM(ltok,empty)
    for L in [32,128,512,2048,8192,32768]:
        # alpha->red appears only at the beginning. Last token alpha queries its prior follower.
        ctx=[alpha,red]+[filler]*(L-3)+[alpha]
        epi=EpisodicHierarchy(); epi.ingest(ctx)
        pred,tr=llm.generate_step(ctx,epi)
        longres.append({'context':L,'prediction':ltok.i2t[pred] if pred is not None else None,
                        'correct':pred==red,'hierarchy_blocks':sum(b is not None for b in epi.blocks),
                        'memory_touches':tr.get('episodic_touches'),
                        'structural_equivalence_count':tr.get('structural_equivalence_count')})
    result['language']['long_context']=longres

    # 9 semantic hardening: ambiguity must remain visible; token relabeling must not create fake evidence.
    # Rebuild the same toy corpus under random vocabulary-ID permutations and verify that
    # the structural evidence for {sat,ate} remains tied. Emitted tie-break may differ by ID.
    base_tokens=tok.i2t[:]
    perm_trials=64; ambiguity_preserved=0; emitted=Counter()
    toy_words=tok._split(toy)
    for _ in range(perm_trials):
        perm=list(range(len(base_tokens))); rng.shuffle(perm)
        mapping={word:perm[i] for i,word in enumerate(base_tokens)}
        ptok=SimpleTokenizer()
        # install a permuted fixed vocabulary
        ptok.i2t=['']*len(base_tokens); ptok.t2i={}
        for word,tid in mapping.items(): ptok.i2t[tid]=word; ptok.t2i[word]=tid
        pids=[ptok.t2i[w] for w in toy_words]
        pmem=StaticMemory((1,2,4,8,16)); pmem.observe(pids); plm=CasloLM(ptok,pmem)
        pctx=[ptok.t2i['the'],ptok.t2i['cat']]
        pp,ptr=plm.generate_step(pctx,None)
        cand={x['token']:x for x in ptr['candidates'] if x['token'] in ('sat','ate')}
        if len(cand)==2 and cand['sat']['structural_key']==cand['ate']['structural_key'] and ptr['structural_equivalence_count']>=2:
            ambiguity_preserved+=1
        emitted[ptok.i2t[pp]]+=1
    result['tests']['vocab_relabel_ambiguity']={'trials':perm_trials,'structural_tie_preserved':ambiguity_preserved,
        'emitted_tiebreak_distribution':dict(emitted)}

    # Replay identity: same state+memory must yield byte-for-byte-equivalent JSON trace.
    replay_checks=0
    for j in range(16,min(len(train)-1,216)):
        ctx=train[j-16:j]
        a,ta=clm.generate_step(ctx,None); b,tb=clm.generate_step(ctx,None)
        assert a==b and json.dumps(ta,sort_keys=True)==json.dumps(tb,sort_keys=True)
        replay_checks+=1
    result['tests']['replay_identity']={'cases':replay_checks,'failures':0}

    # Hierarchical recency/order counterexample and repair check.
    # alpha->red occurs early, alpha->blue later; final alpha should recover the later binding.
    ltok2=SimpleTokenizer(); ltok2.encode('alpha red blue filler')
    aa=ltok2.t2i['alpha']; rr=ltok2.t2i['red']; bb=ltok2.t2i['blue']; ff=ltok2.t2i['filler']
    ctx2=[aa,rr]+[ff]*1024+[aa,bb]+[ff]*1024+[aa]
    epi2=EpisodicHierarchy(); epi2.ingest(ctx2)
    llm2=CasloLM(ltok2,StaticMemory((1,2,4,8,16)))
    pp,ptr=llm2.generate_step(ctx2,epi2)
    result['tests']['episodic_cycle_order']={'context':len(ctx2),'prediction':ltok2.i2t[pp] if pp is not None else None,
        'expected':'blue','pass':pp==bb,'memory_touches':ptr.get('episodic_touches'),
        'red_evidence':next((x for x in ptr['candidates'] if x['token']=='red'),None),
        'blue_evidence':next((x for x in ptr['candidates'] if x['token']=='blue'),None)}

    # 9 tensor parity and benchmark
    if torch is not None:
        B=256; W=96; pyouts=[]; raws=[]
        for _ in range(B):
            a=random_canonical(W,rng,.2); b=random_canonical(W,rng,.2)
            raw=[0]*(W+16)
            for i in range(W): raw[i]=(a[i] if i<len(a) else 0)+(b[i] if i<len(b) else 0)
            raws.append(raw)
        t0=time.perf_counter()
        for raw in raws:
            o,_=local_canonicalize(raw); pyouts.append(o)
        pysec=time.perf_counter()-t0
        T=torch.tensor(raws,dtype=torch.int64)
        t0=time.perf_counter(); tout,tevents,loops=tensor_canonicalize(T); tensec=time.perf_counter()-t0
        mism=0
        for i,o in enumerate(pyouts):
            tt=trim(tout[i].tolist())
            if tt!=o: mism+=1
        result['tests']['tensor_parity']={'batch':B,'width':W,'mismatches':mism,'tensor_global_loops':loops,
            'python_seconds':pysec,'tensor_seconds':tensec,'speedup_current_cpu':pysec/tensec if tensec else None,
            'device':str(T.device)}

    # 10 local rule truth table backing for RTL
    # Verify our three recurrence rewrites across many offsets.
    fs=[0,1]
    for _ in range(300): fs.append(fs[-1]+fs[-2])
    rtl_checks=0
    assert 2*fs[2]==fs[3]; rtl_checks+=1
    assert 2*fs[3]==fs[4]+fs[2]; rtl_checks+=1
    for k in range(4,256):
        assert 2*fs[k]==fs[k+1]+fs[k-2]; rtl_checks+=1
        assert fs[k]+fs[k+1]==fs[k+2]; rtl_checks+=1
    result['tests']['rtl_rule_algebra']={'checks':rtl_checks,'failures':0}

    # serialize trace compactly (toy trace can be large-ish but fine)
    outdir.mkdir(parents=True,exist_ok=True)
    with open(outdir/'results.json','w') as f: json.dump(result,f,indent=2)
    return result


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--pdf-text',required=True); ap.add_argument('--outdir',required=True)
    args=ap.parse_args()
    text=Path(args.pdf_text).read_text(errors='ignore')
    r=run_all(text,Path(args.outdir))
    print(json.dumps(r,indent=2))
