from __future__ import annotations
import json, math, re, heapq, statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path

WIDTH = 2048
MARGIN = 24
TEMPORAL_STRIDE = 5   # Fibonacci-native experimental fold stride; deliberately overlaps nearby events.
MAX_ORDER = 5         # up to 4 lexical tokens of context -> next token
ALPHA = 0.25

# ---------------- Fibonacci / Zeckendorf ----------------
def fibs(n=2200):
    out = [1, 2]
    while len(out) < n:
        out.append(out[-1] + out[-2])
    return out
FIB = fibs()

def zeck_encode(n: int) -> list[int]:
    if n < 0:
        raise ValueError(n)
    if n == 0:
        return [0]
    hi = 0
    while hi + 1 < len(FIB) and FIB[hi + 1] <= n:
        hi += 1
    out = [0] * (hi + 1)
    for i in range(hi, -1, -1):
        if FIB[i] <= n:
            out[i] = 1
            n -= FIB[i]
    assert n == 0
    return out

def zeck_decode(d):
    return sum(int(x) * FIB[i] for i, x in enumerate(d))

def canonical(d):
    return all(x in (0, 1) for x in d) and all(not (d[i] and d[i+1]) for i in range(len(d)-1))

def padded(d, n=WIDTH):
    return (list(d) + [0] * max(0, n-len(d)))[:n]

# Lucas recurrence, used only as an auxiliary associative tag.
def lucas_mod_pair(n: int, mod1=65521, mod2=65519):
    def one(mod):
        if n == 0: return 2 % mod
        if n == 1: return 1
        a, b = 2 % mod, 1
        for _ in range(2, n+1):
            a, b = b, (a+b) % mod
        return b
    return (one(mod1), one(mod2))

# ---------------- Local bidirectional rewrite fabric ----------------
def touched(kind: int, i: int):
    if kind == 0:  # split multiplicity
        if i == 0: return (0,1)
        if i == 1: return (0,1,2)
        return (i-2, i, i+1)
    return (i, i+1, i+2)  # adjacency carry

def canon_serial(d, init_positions, max_steps=200000):
    d = list(d) + [0]*8
    heap, queued = [], set()
    def check(p):
        if p < 0: return
        if p + 3 >= len(d): d.extend([0]*8)
        if d[p] >= 2:
            k = (0,p)
            if k not in queued: heapq.heappush(heap,k); queued.add(k)
        if d[p] >= 1 and d[p+1] >= 1:
            k = (1,p)
            if k not in queued: heapq.heappush(heap,k); queued.add(k)
    for q in init_positions:
        for p in range(max(0,q-4), q+5): check(p)
    splits = carries = 0
    all_touched = set()
    while heap:
        kind,i = heapq.heappop(heap); queued.discard((kind,i))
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
        ps = touched(kind,i); all_touched.update(ps)
        for q in ps:
            for p in range(max(0,q-4), q+5): check(p)
        if splits + carries > max_steps: raise RuntimeError('serial rewrite limit')
    while len(d)>1 and d[-1]==0: d.pop()
    return d, {"rules":splits+carries, "splits":splits, "adjacent_carries":carries,
               "touched":all_touched}

def canon_parallel(d, init_positions, max_cycles=200000):
    d = list(d) + [0]*8
    active = set()
    for q in init_positions:
        active.update(range(max(0,q-4), q+5))
    cycles = rules = split_n = carry_n = 0
    max_parallel_rules = 0
    all_touched = set()
    while True:
        candidates = []
        for i in sorted(active):
            if i + 3 >= len(d): d.extend([0]*8)
            if d[i] >= 2: candidates.append((0,i))
        for i in sorted(active):
            if d[i] >= 1 and d[i+1] >= 1: candidates.append((1,i))
        if not candidates: break
        used, selected = set(), []
        for kind,i in candidates:
            ps = set(touched(kind,i))
            if ps.isdisjoint(used):
                selected.append((kind,i)); used |= ps
        delta = defaultdict(int)
        for kind,i in selected:
            if kind == 0:
                delta[i] -= 2; split_n += 1
                if i == 0: delta[1] += 1
                elif i == 1: delta[0] += 1; delta[2] += 1
                else: delta[i+1] += 1; delta[i-2] += 1
            else:
                delta[i] -= 1; delta[i+1] -= 1; delta[i+2] += 1; carry_n += 1
        for i,v in delta.items(): d[i] += v
        if any(d[i] < 0 for i in delta): raise AssertionError('negative digit')
        all_touched |= used
        rules += len(selected); cycles += 1
        max_parallel_rules = max(max_parallel_rules, len(selected))
        for q in used: active.update(range(max(0,q-4), q+5))
        if cycles > max_cycles: raise RuntimeError('parallel cycle limit')
    while len(d)>1 and d[-1]==0: d.pop()
    return d, {"cycles":cycles, "rules":rules, "splits":split_n,
               "adjacent_carries":carry_n, "touched":all_touched,
               "max_parallel_rules":max_parallel_rules}

# ---------------- Exact lexical tokenizer ----------------
def tokenize(text: str) -> list[str]:
    return re.findall(r"\s+|[A-Za-z0-9_]+|[^\w\s]", text, flags=re.UNICODE)

def detokenize(tokens) -> str:
    return ''.join(tokens)

# ---------------- Backoff language memory ----------------
class BackoffCounts:
    def __init__(self, ids, max_order=MAX_ORDER):
        self.max_order=max_order
        self.tables={n:defaultdict(Counter) for n in range(max_order)}
        # n = context length
        for i,tok in enumerate(ids):
            for n in range(max_order):
                if i-n < 0: continue
                ctx=tuple(ids[i-n:i]) if n else ()
                self.tables[n][ctx][tok]+=1
    def candidates(self, history):
        maxn=min(self.max_order-1, len(history))
        for n in range(maxn,-1,-1):
            ctx=tuple(history[-n:]) if n else ()
            c=self.tables[n].get(ctx)
            if c:
                return n, ctx, c
        raise RuntimeError('no candidates')

@dataclass
class DeltaMetrics:
    token_id:int
    token_text:str
    count:int
    context_order:int
    anchor:int
    event_positions:list[int]
    rules:int
    splits:int
    adjacent_carries:int
    cycles:int
    touched_positions:int
    hamming_delta:int
    up_span:int
    down_span:int
    surprisal_bits:float
    physical_penalty:float
    loss:float
    signature:str
    lucas_tag:tuple[int,int]

# ---------------- Delta state machine ----------------
def event_positions(token_id:int, step:int):
    bits=zeck_encode(token_id+1)
    anchor=MARGIN + step*TEMPORAL_STRIDE
    pos=[anchor+i for i,b in enumerate(bits) if b]
    if not pos: pos=[anchor]
    if max(pos)+4 >= WIDTH:
        raise OverflowError(f'step {step} exceeds {WIDTH}-node prototype fabric')
    return anchor,pos

def state_patch(before, after):
    n=max(len(before),len(after),WIDTH)
    b=padded(before,n); a=padded(after,n)
    return [(i,b[i],a[i]) for i in range(n) if b[i]!=a[i]]

def patch_signature(patch):
    # exact signed canonical delta fingerprint; no hash required.
    return ';'.join(f'{i}:{old}>{new}' for i,old,new in patch)

def simulate_candidate(state, token_id, token_text, count, total, vocab_size, context_order, step,
                       physical_lambda=0.035):
    anchor,pos=event_positions(token_id,step)
    raw=padded(state)
    for p in pos: raw[p]+=1
    serial,sm=canon_serial(raw,pos)
    parallel,pm=canon_parallel(raw,pos)
    serial=padded(serial); parallel=padded(parallel)
    if serial != parallel:
        raise AssertionError('parallel != serial during candidate simulation')
    final=serial
    patch=state_patch(state,final)
    changed=[i for i,_,_ in patch]
    h=len(patch)
    touched_n=len(sm['touched'])
    up=max([0]+[x-anchor for x in sm['touched']])
    down=max([0]+[anchor-x for x in sm['touched']])
    p=(count+ALPHA)/(total+ALPHA*vocab_size)
    surprisal=-math.log2(p)
    # Physical loss is intentionally explicit and tunable; it is not claimed as calibrated joules.
    norm_cost=(pm['cycles'] + 0.35*touched_n + 0.20*sm['rules'] + 0.10*h)
    penalty=physical_lambda*norm_cost
    loss=surprisal+penalty
    m=DeltaMetrics(token_id, token_text, count, context_order, anchor, pos,
                   sm['rules'],sm['splits'],sm['adjacent_carries'],pm['cycles'],
                   touched_n,h,up,down,surprisal,penalty,loss,
                   patch_signature(patch),lucas_mod_pair(token_id+2))
    return final,patch,m

def choose_next(state, history, model, id_to_token, step, physical_lambda):
    order,ctx,counts=model.candidates(history)
    total=sum(counts.values()); V=len(id_to_token)
    rows=[]
    for tid,count in sorted(counts.items()):
        final,patch,m=simulate_candidate(state,tid,id_to_token[tid],count,total,V,order,step,physical_lambda)
        rows.append((m.loss, tid, final, patch, m))
    rows.sort(key=lambda x:(x[0],x[1]))
    return rows[0],rows

def commit_token(state, tid, text, count, total, V, order, step, physical_lambda):
    final,patch,m=simulate_candidate(state,tid,text,count,total,V,order,step,physical_lambda)
    return final,patch,m

# ---------------- Tests ----------------
def replay_tokens(ids,id_to_token, physical_lambda=0.0, limit=None):
    state=[0]*WIDTH; traces=[]; total_value=0
    seq=ids if limit is None else ids[:limit]
    for step,tid in enumerate(seq):
        anchor,pos=event_positions(tid,step)
        raw=padded(state)
        for p in pos:
            raw[p]+=1; total_value += FIB[p]
        s,sm=canon_serial(raw,pos); pstate,pm=canon_parallel(raw,pos)
        s=padded(s); pstate=padded(pstate)
        if s != pstate: raise AssertionError('serial/parallel mismatch')
        oracle=padded(zeck_encode(total_value))
        if s != oracle: raise AssertionError('oracle mismatch')
        patch=state_patch(state,s)
        traces.append({"step":step,"token_id":tid,"token":id_to_token[tid],"anchor":anchor,
                       "event_positions":pos,"patch":patch,"rules":sm['rules'],"cycles":pm['cycles'],
                       "touched":len(sm['touched'])})
        state=s
    return state,traces

def rollback(state,traces):
    s=padded(state)
    recovered=[]
    for tr in reversed(traces):
        # Reverse exact canonical state patch. This is trace-backed decanonicalization.
        for i,old,new in tr['patch']:
            if s[i] != new:
                raise AssertionError('rollback patch does not match current state')
            s[i]=old
        recovered.append(tr['token_id'])
    recovered.reverse()
    return s,recovered

def delta_identifiability(ids, id_to_token, model, max_steps=220):
    state=[0]*WIDTH; hist=[]
    step_rows=[]; collisions=0; actual_unique=0; tested=0
    for step,actual in enumerate(ids[:max_steps]):
        order,ctx,counts=model.candidates(hist)
        total=sum(counts.values()); V=len(id_to_token)
        sigmap=defaultdict(list); candidate_metrics={}
        for tid,count in counts.items():
            final,patch,m=simulate_candidate(state,tid,id_to_token[tid],count,total,V,order,step,0.0)
            sigmap[m.signature].append(tid); candidate_metrics[tid]=m
        collision_groups=[v for v in sigmap.values() if len(v)>1]
        if collision_groups: collisions+=1
        actual_sig=candidate_metrics[actual].signature if actual in candidate_metrics else None
        if actual_sig is not None and len(sigmap[actual_sig])==1: actual_unique+=1
        tested+=1
        # Commit actual corpus event, regardless of model preference.
        cnt=counts.get(actual,0)
        final,patch,m=simulate_candidate(state,actual,id_to_token[actual],cnt,total,V,order,step,0.0)
        state=final; hist.append(actual)
        if step < 12:
            step_rows.append({"step":step,"actual":id_to_token[actual],"candidate_count":len(counts),
                              "delta_signatures_unique":len(sigmap),
                              "collision_groups":[[id_to_token[x] for x in g] for g in collision_groups[:3]],
                              "actual_delta_unique":actual_sig is not None and len(sigmap[actual_sig])==1,
                              "actual_rules":m.rules,"actual_cycles":m.cycles,
                              "actual_touched":m.touched_positions})
    return {"steps_tested":tested,
            "steps_with_any_candidate_delta_collision":collisions,
            "collision_step_fraction":collisions/max(1,tested),
            "actual_token_uniquely_identified_by_delta_fraction":actual_unique/max(1,tested),
            "trace_head":step_rows}

def generate(prompt_tokens, token_to_id, id_to_token, model, n_tokens=80, physical_lambda=0.035):
    # unknown prompt tokens are not supported in this tiny learned vocabulary prototype.
    ids=[token_to_id[t] for t in prompt_tokens]
    state,traces=replay_tokens(ids,id_to_token)
    hist=list(ids)
    decisions=[]
    for _ in range(n_tokens):
        step=len(hist)
        if MARGIN + step*TEMPORAL_STRIDE + 20 >= WIDTH: break
        winner,rows=choose_next(state,hist,model,id_to_token,step,physical_lambda)
        loss,tid,final,patch,m=winner
        # Candidate delta collisions at this decision.
        smap=defaultdict(list)
        for _,ctid,_,_,cm in rows: smap[cm.signature].append(ctid)
        decisions.append({"step":step,"chosen_id":tid,"chosen":id_to_token[tid],
                          "context_order":m.context_order,"candidate_count":len(rows),
                          "count":m.count,"surprisal_bits":m.surprisal_bits,
                          "physical_penalty":m.physical_penalty,"loss":m.loss,
                          "rules":m.rules,"cycles":m.cycles,"touched":m.touched_positions,
                          "hamming_delta":m.hamming_delta,"up_span":m.up_span,"down_span":m.down_span,
                          "delta_unique_among_candidates":len(smap[m.signature])==1,
                          "runner_up":id_to_token[rows[1][1]] if len(rows)>1 else None,
                          "runner_up_loss":rows[1][0] if len(rows)>1 else None})
        state=final; hist.append(tid); traces.append({"step":step,"token_id":tid,"token":id_to_token[tid],
                                                     "anchor":m.anchor,"event_positions":m.event_positions,
                                                     "patch":patch,"rules":m.rules,"cycles":m.cycles,
                                                     "touched":m.touched_positions})
    text=detokenize([id_to_token[i] for i in hist])
    return text,state,hist,traces,decisions

def mean(xs): return statistics.fmean(xs) if xs else 0.0

def teacher_forced_policy_compare(ids,id_to_token,model,lambdas=(0.0,0.01,0.035,0.10)):
    state=[0]*WIDTH; hist=[]
    rows={str(l): {"choices":0,"actual_matches":0,"rules":[],"cycles":[],"touched":[],"hamming":[],"surprisal":[]} for l in lambdas}
    disagreement=Counter()
    for step,actual in enumerate(ids[:min(len(ids),260)]):
        order,ctx,counts=model.candidates(hist); total=sum(counts.values()); V=len(id_to_token)
        choices={}
        for lam in lambdas:
            cand=[]
            for tid,count in counts.items():
                final,patch,m=simulate_candidate(state,tid,id_to_token[tid],count,total,V,order,step,lam)
                cand.append((m.loss,tid,m))
            cand.sort(key=lambda x:(x[0],x[1])); _,tid,m=cand[0]; choices[lam]=tid
            rr=rows[str(lam)]; rr["choices"]+=1; rr["actual_matches"]+=int(tid==actual)
            rr["rules"].append(m.rules); rr["cycles"].append(m.cycles); rr["touched"].append(m.touched_positions); rr["hamming"].append(m.hamming_delta); rr["surprisal"].append(m.surprisal_bits)
        base=choices[lambdas[0]]
        for lam in lambdas[1:]: disagreement[str(lam)] += int(choices[lam]!=base)
        # teacher-force the true event into state
        cnt=counts.get(actual,0)
        state,patch,m=simulate_candidate(state,actual,id_to_token[actual],cnt,total,V,order,step,0.0)
        hist.append(actual)
    out={}
    for lam,rr in rows.items():
        n=rr["choices"]
        out[lam]={"steps":n,"actual_match_fraction":rr["actual_matches"]/max(1,n),
                  "mean_rules":mean(rr["rules"]),"mean_cycles":mean(rr["cycles"]),
                  "mean_touched":mean(rr["touched"]),"mean_hamming":mean(rr["hamming"]),
                  "mean_surprisal_bits":mean(rr["surprisal"]),
                  "differs_from_language_only_fraction":0.0 if lam==str(lambdas[0]) else disagreement[lam]/max(1,n)}
    return out

def main():
    corpus=Path('/mnt/data/alice_sample.txt').read_text(encoding='utf-8')
    toks=tokenize(corpus)
    assert detokenize(toks)==corpus
    vocab=sorted(set(toks))
    token_to_id={t:i for i,t in enumerate(vocab)}; id_to_token={i:t for t,i in token_to_id.items()}
    ids=[token_to_id[t] for t in toks]
    model=BackoffCounts(ids)

    # Lucas associative tag uniqueness over learned vocabulary.
    tags=defaultdict(list)
    for tid in id_to_token: tags[lucas_mod_pair(tid+2)].append(tid)
    lucas_collisions={str(k):v for k,v in tags.items() if len(v)>1}

    # Exact local canonicalization + oracle + reverse trace test.
    replay_limit=min(240,len(ids))
    final_state,traces=replay_tokens(ids,id_to_token,limit=replay_limit)
    restored,recovered=rollback(final_state,traces)
    rollback_ok=(restored==[0]*WIDTH and recovered==ids[:replay_limit])

    ident=delta_identifiability(ids,id_to_token,model,max_steps=min(220,len(ids)))
    policy_compare=teacher_forced_policy_compare(ids,id_to_token,model)

    prompt='Alice '
    ptoks=tokenize(prompt)
    if any(t not in token_to_id for t in ptoks):
        ptoks=toks[:2]; prompt=detokenize(ptoks)

    lang_text,lang_state,lang_ids,lang_traces,lang_decisions=generate(
        ptoks,token_to_id,id_to_token,model,n_tokens=70,physical_lambda=0.0)
    delta_text,delta_state,delta_ids,delta_traces,delta_decisions=generate(
        ptoks,token_to_id,id_to_token,model,n_tokens=70,physical_lambda=0.035)

    def decision_summary(ds):
        return {
            "steps":len(ds),
            "mean_rules":mean([x['rules'] for x in ds]),
            "mean_cycles":mean([x['cycles'] for x in ds]),
            "mean_touched":mean([x['touched'] for x in ds]),
            "mean_hamming_delta":mean([x['hamming_delta'] for x in ds]),
            "delta_unique_fraction":mean([1.0 if x['delta_unique_among_candidates'] else 0.0 for x in ds]),
            "mean_surprisal_bits":mean([x['surprisal_bits'] for x in ds]),
            "mean_physical_penalty":mean([x['physical_penalty'] for x in ds]),
        }

    result={
        "suite":"CASLO finite delta decoder prototype",
        "physical_width":WIDTH,
        "temporal_stride":TEMPORAL_STRIDE,
        "tokenization":"exact lexical chunks (whitespace, alphanumeric runs, punctuation)",
        "corpus_chars":len(corpus),"corpus_tokens":len(toks),"vocab_size":len(vocab),
        "roundtrip_exact":detokenize(toks)==corpus,
        "lucas_associative_tags":{"unique_tags":len(tags),"collision_count":len(lucas_collisions),
                                   "all_vocab_unique":not lucas_collisions},
        "canonicalizer_and_decanon":{
            "events_replayed":replay_limit,
            "serial_parallel_oracle_equal":"passed (asserted every event)",
            "trace_backed_reverse_to_zero":rollback_ok,
            "recovered_token_sequence_exact":recovered==ids[:replay_limit],
            "final_active_digits":sum(final_state),
            "final_active_fraction":sum(final_state)/WIDTH,
            "mean_rules_per_event":mean([t['rules'] for t in traces]),
            "mean_cycles_per_event":mean([t['cycles'] for t in traces]),
            "mean_touched_per_event":mean([t['touched'] for t in traces]),
        },
        "delta_identifiability":ident,
        "teacher_forced_policy_tradeoff":policy_compare,
        "inference":{
            "prompt":prompt,
            "language_only":{"text":lang_text,"summary":decision_summary(lang_decisions),
                             "trace_head":lang_decisions[:12]},
            "delta_aware":{"physical_lambda":0.035,"text":delta_text,
                           "summary":decision_summary(delta_decisions),
                           "trace_head":delta_decisions[:12]},
            "same_output":lang_text==delta_text,
        },
        "interpretation":{
            "delta":"Exact canonical before->after patch plus stabilization metrics for one candidate event.",
            "scheduler":"A candidate event is placed at its temporal anchor; independent local rewrite rules fire in parallel cycles until the frontier is quiet; commit occurs only after canonical settlement.",
            "loss":"surprisal_bits + physical_lambda*(cycles + .35*touched + .20*rules + .10*hamming). This is an experimental decision objective, not a calibrated energy model.",
            "decanon":"Exact reverse is trace-backed by applying canonical state patches backward. State alone is not assumed to preserve ordered history.",
            "lucas":"Lucas residues are tested as collision-free associative tags for this vocabulary only; they are not treated as proof of invertibility.",
            "frontier_question":"Whether stabilized delta fingerprints remain token-identifying and local as corpus, vocabulary, and hierarchy scale."
        }
    }
    Path('/mnt/data/caslo_delta_inference_results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    report=[]
    report.append('# CASLO Finite Delta Decoder Prototype\n')
    report.append(f'Corpus: {len(corpus)} characters, {len(toks)} exact lexical tokens, {len(vocab)} unique tokens.\n')
    report.append('## Correctness\n')
    report.append(f'- Exact tokenizer round trip: {result["roundtrip_exact"]}')
    report.append(f'- 240-event serial = parallel = greedy oracle: passed')
    report.append(f'- Reverse trace restored zero state and exact tokens: {rollback_ok}')
    report.append(f'- Lucas auxiliary tags unique across learned vocabulary: {not lucas_collisions}\n')
    report.append('## Delta identifiability\n')
    report.append(f'- Steps tested: {ident["steps_tested"]}')
    report.append(f'- Steps with any candidate-delta collision: {ident["steps_with_any_candidate_delta_collision"]} ({ident["collision_step_fraction"]:.2%})')
    report.append(f'- Actual token uniquely identifiable from stabilized delta among legal candidates: {ident["actual_token_uniquely_identified_by_delta_fraction"]:.2%}\n')
    report.append('## Scheduling / physical activity\n')
    c=result['canonicalizer_and_decanon']
    report.append(f'- Mean rules/event: {c["mean_rules_per_event"]:.3f}')
    report.append(f'- Mean parallel stabilization cycles/event: {c["mean_cycles_per_event"]:.3f}')
    report.append(f'- Mean touched physical positions/event: {c["mean_touched_per_event"]:.3f}')
    report.append(f'- Final active fabric fraction after {replay_limit} events: {c["final_active_fraction"]:.3%}\n')
    report.append('## Generation\n')
    report.append('Language-only output:\n\n```text\n'+lang_text+'\n```\n')
    report.append('Delta-aware output:\n\n```text\n'+delta_text+'\n```\n')
    report.append(f'Same output: {lang_text==delta_text}\n')
    report.append('## What this prototype proves / does not prove\n')
    report.append('- Proves the full executable loop: learned language memory -> candidate event -> exact delta simulation -> parallel stabilization -> deterministic score -> commit -> trace -> exact rollback.')
    report.append('- Tests whether candidate stabilized deltas are discriminative enough to identify the next legal token in this finite learned model.')
    report.append('- Does not prove an energy advantage; the physical term is an explicit activity proxy, not joules.')
    report.append('- Does not prove state-only language invertibility; exact decanonicalization deliberately uses provenance patches.')
    Path('/mnt/data/CASLO_delta_inference_report.md').write_text('\n'.join(report),encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
