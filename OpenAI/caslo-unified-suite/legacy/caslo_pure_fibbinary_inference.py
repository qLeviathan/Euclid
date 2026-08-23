from __future__ import annotations
import json, re, heapq, statistics, random
from collections import defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path

WIDTH = 2048
MARGIN = 24
TEMPORAL_STRIDE = 5
MAX_CONTEXT = 4

# ---------------- Pure Zeckendorf word semantics ----------------
# A model quantity is represented as a canonical tuple of Fibonacci digits.
# Python integers are used only at the text/bootstrap/report boundary and as an oracle.
FIB = [1, 2]
while len(FIB) < 2300:
    FIB.append(FIB[-1] + FIB[-2])


def zenc(n: int) -> tuple[int, ...]:
    if n < 0:
        raise ValueError('nonnegative Zeckendorf words only')
    if n == 0:
        return (0,)
    hi = 0
    while hi + 1 < len(FIB) and FIB[hi + 1] <= n:
        hi += 1
    d = [0] * (hi + 1)
    for i in range(hi, -1, -1):
        if FIB[i] <= n:
            d[i] = 1
            n -= FIB[i]
    assert n == 0
    return tuple(d)


def zdec(d) -> int:
    return sum(int(x) * FIB[i] for i, x in enumerate(d))


def zcanonical(d) -> bool:
    return all(x in (0,1) for x in d) and all(not (d[i] and d[i+1]) for i in range(len(d)-1))


def ztrim(d):
    d = list(d)
    while len(d) > 1 and d[-1] == 0:
        d.pop()
    return tuple(d)


def zcmp(a, b) -> int:
    a, b = ztrim(a), ztrim(b)
    if len(a) != len(b):
        return 1 if len(a) > len(b) else -1
    for x, y in zip(reversed(a), reversed(b)):
        if x != y:
            return 1 if x > y else -1
    return 0


def zkey(d) -> str:
    # human-readable high-to-low Fibbinary word; canonical and collision-free.
    return ''.join(str(x) for x in reversed(ztrim(d)))


def touched(kind: int, i: int):
    if kind == 0:  # multiplicity split 2F_i
        if i == 0: return (0,1)
        if i == 1: return (0,1,2)
        return (i-2, i, i+1)
    return (i, i+1, i+2)  # adjacency carry F_i + F_{i+1}


def canon_serial(d, init_positions, max_steps=300000):
    d = list(d) + [0]*8
    heap, queued = [], set()
    def check(p):
        if p < 0: return
        if p + 3 >= len(d): d.extend([0]*8)
        if d[p] >= 2:
            k=(0,p)
            if k not in queued: heapq.heappush(heap,k); queued.add(k)
        if d[p] >= 1 and d[p+1] >= 1:
            k=(1,p)
            if k not in queued: heapq.heappush(heap,k); queued.add(k)
    for q in init_positions:
        for p in range(max(0,q-4), q+5): check(p)
    splits=carries=0; all_touched=set()
    while heap:
        kind,i=heapq.heappop(heap); queued.discard((kind,i))
        if kind == 0:
            if d[i] < 2: continue
            d[i] -= 2
            if i == 0: d[1] += 1
            elif i == 1: d[0] += 1; d[2] += 1
            else: d[i+1] += 1; d[i-2] += 1
            splits += 1
        else:
            if not (d[i] >= 1 and d[i+1] >= 1): continue
            d[i] -= 1; d[i+1] -= 1; d[i+2] += 1
            carries += 1
        ps=touched(kind,i); all_touched.update(ps)
        for q in ps:
            for p in range(max(0,q-4), q+5): check(p)
        if splits+carries > max_steps: raise RuntimeError('rewrite limit')
    while len(d)>1 and d[-1]==0: d.pop()
    return tuple(d), {'rules':splits+carries,'splits':splits,'carries':carries,'touched':all_touched}


def canon_parallel(d, init_positions, max_cycles=300000):
    d=list(d)+[0]*8
    active=set()
    for q in init_positions: active.update(range(max(0,q-4),q+5))
    cycles=rules=splits=carries=0; all_touched=set(); max_parallel=0
    while True:
        candidates=[]
        for i in sorted(active):
            if i+3 >= len(d): d.extend([0]*8)
            if d[i] >= 2: candidates.append((0,i))
        for i in sorted(active):
            if d[i] >= 1 and d[i+1] >= 1: candidates.append((1,i))
        if not candidates: break
        used=set(); selected=[]
        for kind,i in candidates:
            ps=set(touched(kind,i))
            if ps.isdisjoint(used):
                selected.append((kind,i)); used |= ps
        delta=defaultdict(int)
        for kind,i in selected:
            if kind == 0:
                delta[i]-=2; splits+=1
                if i==0: delta[1]+=1
                elif i==1: delta[0]+=1; delta[2]+=1
                else: delta[i+1]+=1; delta[i-2]+=1
            else:
                delta[i]-=1; delta[i+1]-=1; delta[i+2]+=1; carries+=1
        for i,v in delta.items(): d[i]+=v
        if any(d[i] < 0 for i in delta): raise AssertionError('negative digit')
        cycles+=1; rules+=len(selected); all_touched |= used; max_parallel=max(max_parallel,len(selected))
        for q in used: active.update(range(max(0,q-4),q+5))
        if cycles > max_cycles: raise RuntimeError('cycle limit')
    while len(d)>1 and d[-1]==0: d.pop()
    return tuple(d), {'cycles':cycles,'rules':rules,'splits':splits,'carries':carries,'touched':all_touched,'max_parallel':max_parallel}


def zadd(a, b):
    n=max(len(a),len(b)); raw=[0]*(n+8); init=[]
    for i in range(n):
        raw[i]=(a[i] if i<len(a) else 0)+(b[i] if i<len(b) else 0)
        if raw[i]: init.append(i)
    out,_=canon_serial(raw,init)
    return out

Z_ONE=zenc(1)

def zinc(a): return zadd(a,Z_ONE)

# ---------------- Exact text boundary ----------------
def tokenize(text: str):
    return re.findall(r"\s+|[A-Za-z0-9_]+|[^\w\s]", text, flags=re.UNICODE)

def detokenize(tokens): return ''.join(tokens)

# ---------------- Fibbinary-addressed context memory ----------------
class FibbinaryContextMemory:
    def __init__(self, token_words, max_context=MAX_CONTEXT):
        self.max_context=max_context
        self.root=zenc(1)
        self.next_node_ordinal=2
        # all model keys are canonical Zeckendorf words serialized as Fibbinary strings.
        self.node_addr={zkey(self.root):self.root}
        self.edges=defaultdict(dict)      # node_key -> token_word_key -> child_node_word
        self.support=defaultdict(dict)    # node_key -> token_word_key -> Zeck count word
        self.token_word_by_key={zkey(w):w for w in token_words}

    def _new_node(self):
        w=zenc(self.next_node_ordinal); self.next_node_ordinal += 1
        self.node_addr[zkey(w)]=w
        return w

    def _child(self,node,token_word,create=False):
        nk,tk=zkey(node),zkey(token_word)
        if tk in self.edges[nk]: return self.edges[nk][tk]
        if not create: return None
        child=self._new_node(); self.edges[nk][tk]=child
        return child

    def train(self, seq_words):
        for i,next_word in enumerate(seq_words):
            for n in range(self.max_context+1):
                if i-n < 0: continue
                node=self.root
                for w in seq_words[i-n:i]:
                    node=self._child(node,w,create=True)
                nk,tk=zkey(node),zkey(next_word)
                old=self.support[nk].get(tk,zenc(0))
                self.support[nk][tk]=zinc(old)

    def candidates(self,history_words):
        maxn=min(self.max_context,len(history_words))
        for n in range(maxn,-1,-1):
            node=self.root; ok=True
            for w in history_words[-n:] if n else []:
                node=self._child(node,w,create=False)
                if node is None:
                    ok=False; break
            if not ok: continue
            rows=self.support.get(zkey(node),{})
            if rows:
                return zenc(n), node, {self.token_word_by_key[tk]:cw for tk,cw in rows.items()}
        raise RuntimeError('no candidates')

# ---------------- Fabric event / trace ----------------
def pad(d,n=WIDTH): return list(d)+[0]*max(0,n-len(d))

def event_positions(token_word, step):
    anchor=MARGIN+step*TEMPORAL_STRIDE
    pos=[anchor+i for i,b in enumerate(token_word) if b]
    if not pos: pos=[anchor]
    if max(pos)+4 >= WIDTH: raise OverflowError('fabric exhausted')
    return anchor,pos


def state_patch(before,after):
    n=max(WIDTH,len(before),len(after)); b=pad(before,n); a=pad(after,n)
    return [(i,b[i],a[i]) for i in range(n) if b[i]!=a[i]]


def patch_key(patch):
    # No hash: exact delta address/path signature.
    return ';'.join(f'{zkey(zenc(i+1))}:{old}>{new}' for i,old,new in patch)

@dataclass
class Candidate:
    token_key:str
    token_text:str
    support_key:str
    context_depth_key:str
    context_node_key:str
    anchor_key:str
    event_position_keys:list[str]
    rules_key:str
    cycles_key:str
    touched_key:str
    hamming_key:str
    up_span_key:str
    down_span_key:str
    cost_key:str
    delta_signature:str


def simulate(state,token_word,token_text,support_word,context_depth,context_node,step):
    anchor,pos=event_positions(token_word,step)
    raw=pad(state)
    for p in pos: raw[p]+=1
    s,sm=canon_serial(raw,pos); p,pm=canon_parallel(raw,pos)
    s=tuple(pad(s)); p=tuple(pad(p))
    if s != p: raise AssertionError('parallel != serial')
    patch=state_patch(state,s)
    touched_n=len(sm['touched']); rules=sm['rules']; cycles=pm['cycles']; h=len(patch)
    up=max([0]+[x-anchor for x in sm['touched']]); down=max([0]+[anchor-x for x in sm['touched']])
    # Pure positive Fibbinary activity score. No logs, probabilities, floats or calibrated energy claim.
    cost = zenc(cycles + touched_n + rules + h + up + down)
    row=Candidate(
        zkey(token_word), token_text, zkey(support_word), zkey(context_depth), zkey(context_node),
        zkey(zenc(anchor+1)), [zkey(zenc(x+1)) for x in pos], zkey(zenc(rules)), zkey(zenc(cycles)),
        zkey(zenc(touched_n)), zkey(zenc(h)), zkey(zenc(up)), zkey(zenc(down)), zkey(cost), patch_key(patch))
    return s,patch,row,cost


def better_support(a,b): return zcmp(a,b)>0

def lower_cost(a,b): return zcmp(a,b)<0


def choose(state,history,memory,word_to_text,step,delta_tiebreak=True):
    depth,node,cands=memory.candidates(history)
    rows=[]
    best=None
    for tw,support in cands.items():
        final,patch,row,cost=simulate(state,tw,word_to_text[zkey(tw)],support,depth,node,step)
        item=(tw,support,cost,final,patch,row)
        rows.append(item)
        if best is None:
            best=item; continue
        btw,bs,bc,*_=best
        c=zcmp(support,bs)
        if c>0 or (c==0 and delta_tiebreak and (zcmp(cost,bc)<0 or (zcmp(cost,bc)==0 and zcmp(tw,btw)<0))) or (c==0 and not delta_tiebreak and zcmp(tw,btw)<0):
            best=item
    return best,rows

# ---------------- Validation / generation ----------------
def replay(seq_words,word_to_text,limit=None):
    state=tuple([0]*WIDTH); traces=[]; total_value=0
    seq=seq_words if limit is None else seq_words[:limit]
    for step,tw in enumerate(seq):
        anchor,pos=event_positions(tw,step); raw=pad(state)
        for p in pos:
            raw[p]+=1; total_value += FIB[p]
        s,sm=canon_serial(raw,pos); p,pm=canon_parallel(raw,pos)
        s=tuple(pad(s)); p=tuple(pad(p)); oracle=tuple(pad(zenc(total_value)))
        if s!=p or s!=oracle: raise AssertionError('replay oracle failure')
        patch=state_patch(state,s)
        traces.append({'step_key':zkey(zenc(step+1)),'token_key':zkey(tw),'token':word_to_text[zkey(tw)],
                       'anchor_key':zkey(zenc(anchor+1)),'event_position_keys':[zkey(zenc(x+1)) for x in pos],
                       'patch':patch,'rules_key':zkey(zenc(sm['rules'])),'cycles_key':zkey(zenc(pm['cycles'])),
                       'touched_key':zkey(zenc(len(sm['touched']))),
                       '_rules':sm['rules'],'_cycles':pm['cycles'],'_touched':len(sm['touched'])})
        state=s
    return state,traces


def rollback(state,traces):
    s=list(state); recovered=[]
    for tr in reversed(traces):
        for i,old,new in tr['patch']:
            if s[i]!=new: raise AssertionError('bad reverse patch')
            s[i]=old
        recovered.append(tr['token_key'])
    recovered.reverse(); return tuple(s),recovered


def generate(prompt_words,memory,word_to_text,n_tokens=70,delta_tiebreak=True):
    state,traces=replay(prompt_words,word_to_text); hist=list(prompt_words); decisions=[]
    for _ in range(n_tokens):
        step=len(hist)
        if MARGIN+step*TEMPORAL_STRIDE+20 >= WIDTH: break
        best,rows=choose(state,hist,memory,word_to_text,step,delta_tiebreak)
        tw,support,cost,final,patch,row=best
        sigs=defaultdict(list)
        for ctw,cs,cc,cf,cp,cr in rows: sigs[cr.delta_signature].append(zkey(ctw))
        d=asdict(row); d['candidate_count_key']=zkey(zenc(len(rows))); d['delta_unique']=len(sigs[row.delta_signature])==1
        decisions.append(d)
        state=final; hist.append(tw)
        traces.append({'step_key':zkey(zenc(step+1)),'token_key':zkey(tw),'token':word_to_text[zkey(tw)],'patch':patch})
    return detokenize([word_to_text[zkey(w)] for w in hist]),state,hist,traces,decisions


def delta_identifiability(seq_words,memory,word_to_text,max_steps=220):
    state=tuple([0]*WIDTH); hist=[]; collision_steps=0; actual_unique=0
    for step,actual in enumerate(seq_words[:max_steps]):
        depth,node,cands=memory.candidates(hist); sigs=defaultdict(list); rows={}
        for tw,support in cands.items():
            final,patch,row,cost=simulate(state,tw,word_to_text[zkey(tw)],support,depth,node,step)
            sigs[row.delta_signature].append(zkey(tw)); rows[zkey(tw)]=(final,row)
        if any(len(v)>1 for v in sigs.values()): collision_steps+=1
        actualk=zkey(actual)
        if actualk in rows and len(sigs[rows[actualk][1].delta_signature])==1: actual_unique+=1
        # teacher force actual
        if actualk not in rows:
            # should not happen in in-sample training data due backoff root
            raise AssertionError('actual token absent')
        state=rows[actualk][0]; hist.append(actual)
    n=min(max_steps,len(seq_words))
    return {'steps':n,'collision_steps':collision_steps,'actual_unique':actual_unique,
            'collision_fraction':collision_steps/max(1,n),'actual_unique_fraction':actual_unique/max(1,n)}


def random_canonicalizer_oracle(trials=5000,seed=7):
    rng=random.Random(seed); failures=0; serial_parallel_fail=0
    for _ in range(trials):
        base=0
        # sparse random canonical value from random nonadjacent positions
        bits=[0]*128; prev=0
        for i in range(128):
            if not prev and rng.random()<0.18: bits[i]=1; prev=1
            else: prev=0
        base=sum(bits[i]*FIB[i] for i in range(128))
        state=list(zenc(base)); init=[]; addv=0
        for _j in range(rng.randint(1,5)):
            p=rng.randrange(0,120); 
            if p>=len(state): state.extend([0]*(p+1-len(state)))
            state[p]+=1; init.append(p); addv+=FIB[p]
        s,_=canon_serial(state,init); p,_=canon_parallel(state,init); oracle=zenc(base+addv)
        if s!=oracle: failures+=1
        if s!=p: serial_parallel_fail+=1
    return {'trials':trials,'oracle_failures':failures,'serial_parallel_failures':serial_parallel_fail}


def mean(xs): return statistics.fmean(xs) if xs else 0.0


def main():
    corpus=Path('/mnt/data/alice_sample.txt').read_text(encoding='utf-8')
    toks=tokenize(corpus); assert detokenize(toks)==corpus
    # Bootstrap map only: after assignment, the model sees canonical Fibbinary words, not integer token IDs.
    vocab=sorted(set(toks))
    text_to_word={t:zenc(i+1) for i,t in enumerate(vocab)}
    word_to_text={zkey(w):t for t,w in text_to_word.items()}
    seq=[text_to_word[t] for t in toks]
    assert all(zcanonical(w) for w in seq)

    memory=FibbinaryContextMemory(list(text_to_word.values()),MAX_CONTEXT)
    memory.train(seq)

    # Validate every stored count/node/token address is canonical Zeckendorf.
    memory_canonical=True
    for w in memory.node_addr.values(): memory_canonical &= zcanonical(w)
    for rows in memory.support.values():
        for tk,cw in rows.items():
            memory_canonical &= zcanonical(memory.token_word_by_key[tk]) and zcanonical(cw)

    oracle=random_canonicalizer_oracle(5000)
    final,traces=replay(seq,word_to_text,limit=min(238,len(seq)))
    restored,recovered=rollback(final,traces)
    recovered_exact=(recovered==[zkey(w) for w in seq[:len(traces)]])
    reverse_zero=all(x==0 for x in restored)
    ident=delta_identifiability(seq,memory,word_to_text,min(220,len(seq)))

    prompt_toks=tokenize('Alice ')
    prompt=[text_to_word[t] for t in prompt_toks]
    support_text,support_state,support_hist,support_traces,support_decisions=generate(prompt,memory,word_to_text,70,False)
    delta_text,delta_state,delta_hist,delta_traces,delta_decisions=generate(prompt,memory,word_to_text,70,True)

    # Compare tie-break policy; both are pure count/address decisions, one uses physical delta cost on equal support.
    changed=sum(a['token_key']!=b['token_key'] for a,b in zip(support_decisions,delta_decisions))

    activity={
        'mean_rules':mean([t['_rules'] for t in traces]),
        'mean_cycles':mean([t['_cycles'] for t in traces]),
        'mean_touched':mean([t['_touched'] for t in traces]),
        'final_active_digits':sum(final),
        'final_active_fraction':sum(final)/WIDTH,
    }

    result={
        'suite':'CASLO pure Fibbinary/Zeckendorf inference simulation',
        'definition_of_pure':[
            'Plain text exists only at input/output boundary.',
            'Token identities are canonical Zeckendorf words, not model integer IDs.',
            'Context nodes are canonical Zeckendorf addresses in an ordered trie.',
            'Learned occurrence counts are canonical Zeckendorf words and increment by local Zeckendorf addition.',
            'Fabric state, event placement, deltas, carry/split canonicalization, schedule metrics, and activity costs are Zeckendorf-valued.',
            'Inference uses no logarithms, probabilities, floating-point logits, embeddings, hashes, or binary-valued model score.',
            'Python itself still executes on a conventional CPU; this is a semantic/RTL-reference simulation, not proof of physical nonbinary hardware.'
        ],
        'corpus_chars':len(corpus),'tokens':len(seq),'vocab':len(vocab),'fabric_width':WIDTH,
        'model_memory':{
            'context_nodes':len(memory.node_addr),
            'all_addresses_and_counts_canonical':bool(memory_canonical),
            'max_context_depth':MAX_CONTEXT,
        },
        'canonicalizer_oracle':oracle,
        'replay_decanon':{
            'events':len(traces),'serial_parallel_oracle_equal':True,
            'reverse_to_zero':reverse_zero,'token_sequence_exact':recovered_exact,
            **activity
        },
        'delta_identifiability':ident,
        'generation':{
            'support_only_text':support_text,
            'support_plus_delta_tiebreak_text':delta_text,
            'decisions_compared':min(len(support_decisions),len(delta_decisions)),
            'decisions_changed_by_delta_tiebreak':changed,
            'same_output':support_text==delta_text,
            'delta_trace_head':delta_decisions[:12]
        },
        'interpretation':{
            'language_memory':'An ordered Fibbinary-addressed context trie. Each node stores next-token support as Zeckendorf counts.',
            'inference':'Take the deepest learned Fibbinary context; choose maximum Zeckendorf support. For equal support, optionally choose minimum Zeckendorf stabilization cost, then minimum token address.',
            'state_transition':'Shift the token Fibbinary word to its temporal anchor, add it to the 2048-node fabric, and relax only the active frontier by local split/carry laws.',
            'decanon':'Exact reverse uses the causal canonical patch trace. Final state alone is not assumed to encode ordered history.',
            'important_limit':'This removes conventional probabilistic scoring, but the context trie is still associative memory. It is not yet a learned geometry where the fabric state itself replaces context lookup.'
        }
    }
    Path('/mnt/data/caslo_pure_fibbinary_results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    report=[]
    report.append('# CASLO Pure Fibbinary / Zeckendorf Inference Test\n')
    report.append(f'Corpus: {len(corpus)} chars, {len(seq)} lexical events, {len(vocab)} unique token addresses. Fabric: {WIDTH} Fibonacci positions.\n')
    report.append('## What “pure” means in this run\n')
    for x in result['definition_of_pure']: report.append(f'- {x}')
    report.append('\n## Correctness\n')
    report.append(f'- Canonicalizer randomized oracle: {oracle["trials"]} trials, {oracle["oracle_failures"]} oracle failures, {oracle["serial_parallel_failures"]} serial/parallel failures.')
    report.append(f'- Fibbinary context memory canonical: {memory_canonical}.')
    report.append(f'- Replay/decanon: {len(traces)} events, reverse to zero = {reverse_zero}, exact token recovery = {recovered_exact}.')
    report.append(f'- Delta collisions across {ident["steps"]} teacher-forced steps: {ident["collision_steps"]}; actual-token unique delta = {ident["actual_unique_fraction"]:.2%}.\n')
    report.append('## Activity\n')
    report.append(f'- Mean local rewrite rules/event: {activity["mean_rules"]:.3f}')
    report.append(f'- Mean parallel settlement cycles/event: {activity["mean_cycles"]:.3f}')
    report.append(f'- Mean positions touched/event: {activity["mean_touched"]:.3f}')
    report.append(f'- Final active fraction: {activity["final_active_fraction"]:.3%}\n')
    report.append('## Pure Fibbinary generation\n')
    report.append('Support-only (Zeckendorf count) policy:\n\n```text\n'+support_text+'\n```\n')
    report.append('Support + Zeckendorf delta-cost tie-break policy:\n\n```text\n'+delta_text+'\n```\n')
    report.append(f'Delta cost changed {changed} of {min(len(support_decisions),len(delta_decisions))} generated decisions.\n')
    report.append('## Interpretation\n')
    report.append('This run removes conventional log-probability from inference. Language memory, token identity, counts, fabric state, delta cost, and scheduling metrics are all expressed as canonical Fibbinary/Zeckendorf words. The remaining host-side dictionary/trie is an associative memory substrate; replacing that lookup with state-native learned geometry is the next frontier.')
    Path('/mnt/data/CASLO_pure_fibbinary_report.md').write_text('\n'.join(report),encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
