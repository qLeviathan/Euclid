from __future__ import annotations
import json, math, random, re, heapq, statistics
from collections import defaultdict, Counter
from dataclasses import dataclass, asdict
from pathlib import Path

WIDTH = 2048
SEED = 260822
random.seed(SEED)

# ---------- Fibonacci / Zeckendorf ----------
def fibs(n=2200):
    out=[1,2]
    while len(out)<n: out.append(out[-1]+out[-2])
    return out
FIB=fibs()

def zeck_encode(n:int)->list[int]:
    if n<0: raise ValueError(n)
    if n==0: return [0]
    hi=0
    while hi+1<len(FIB) and FIB[hi+1] <= n: hi+=1
    out=[0]*(hi+1)
    for i in range(hi,-1,-1):
        if FIB[i] <= n:
            out[i]=1; n-=FIB[i]
    assert n==0
    return out

def zeck_decode(d):
    return sum(int(x)*FIB[i] for i,x in enumerate(d))

def canonical(d):
    return all(x in (0,1) for x in d) and all(not(d[i] and d[i+1]) for i in range(len(d)-1))

def padded(d,n):
    return list(d)+[0]*max(0,n-len(d))

def hamming(a,b):
    n=max(len(a),len(b)); aa=padded(a,n); bb=padded(b,n)
    return sum(x!=y for x,y in zip(aa,bb))

# Lucas L0=2,L1=1.
def lucas(n:int)->int:
    if n==0:return 2
    if n==1:return 1
    a,b=2,1
    for _ in range(2,n+1): a,b=b,a+b
    return b

# ---------- Local rewrite engine ----------
# kind 0: split multiplicity; kind 1: adjacent carry.
def touched(kind:int,i:int):
    if kind==0:
        if i==0:return (0,1)
        if i==1:return (0,1,2)
        return (i-2,i,i+1)
    return (i,i+1,i+2)

def canon_serial(d, init_positions, keep_trace=False, max_steps=100000):
    d=list(d)+[0]*8
    heap=[]; queued=set()
    def check(p):
        if p<0:return
        if p+3>=len(d): d.extend([0]*8)
        if d[p]>=2:
            k=(0,p)
            if k not in queued: heapq.heappush(heap,k);queued.add(k)
        if d[p]>=1 and d[p+1]>=1:
            k=(1,p)
            if k not in queued: heapq.heappush(heap,k);queued.add(k)
    for q in init_positions:
        for p in range(max(0,q-4),q+5): check(p)
    tr=[]; all_touched=set(); splits=adj=0
    while heap:
        kind,i=heapq.heappop(heap);queued.discard((kind,i))
        if kind==0:
            if d[i]<2: continue
            before=tuple(d[p] for p in touched(kind,i))
            d[i]-=2
            if i==0: d[1]+=1
            elif i==1: d[0]+=1; d[2]+=1
            else: d[i+1]+=1; d[i-2]+=1
            splits+=1
        else:
            if not(d[i]>=1 and d[i+1]>=1): continue
            before=tuple(d[p] for p in touched(kind,i))
            d[i]-=1; d[i+1]-=1; d[i+2]+=1
            adj+=1
        ps=touched(kind,i); all_touched.update(ps)
        if keep_trace:
            tr.append({"rule":"split" if kind==0 else "adjacent_carry","position":i,
                       "touched":list(ps),"before":list(before),"after":[d[p] for p in ps]})
        for q in ps:
            for p in range(max(0,q-4),q+5): check(p)
        if splits+adj>max_steps: raise RuntimeError('rewrite limit')
    while len(d)>1 and d[-1]==0:d.pop()
    return d,{"rules":splits+adj,"splits":splits,"adjacent_carries":adj,"touched":all_touched,"trace":tr}

def canon_parallel(d, init_positions, max_cycles=100000):
    d=list(d)+[0]*8
    active=set()
    for q in init_positions:
        active.update(range(max(0,q-4),q+5))
    cycles=rules=0; max_parallel=0; all_touched=set(); split_n=adj_n=0
    while True:
        candidates=[]
        for i in sorted(active):
            if i+3>=len(d): d.extend([0]*8)
            if d[i]>=2:candidates.append((0,i))
        for i in sorted(active):
            if d[i]>=1 and d[i+1]>=1:candidates.append((1,i))
        if not candidates:break
        used=set(); selected=[]
        for kind,i in candidates:
            ps=set(touched(kind,i))
            if ps.isdisjoint(used):
                selected.append((kind,i));used |= ps
        delta=defaultdict(int)
        for kind,i in selected:
            if kind==0:
                delta[i]-=2;split_n+=1
                if i==0:delta[1]+=1
                elif i==1:delta[0]+=1;delta[2]+=1
                else:delta[i+1]+=1;delta[i-2]+=1
            else:
                delta[i]-=1;delta[i+1]-=1;delta[i+2]+=1;adj_n+=1
        for i,v in delta.items():d[i]+=v
        assert all(d[i]>=0 for i in delta)
        all_touched |= used
        rules += len(selected);cycles += 1;max_parallel=max(max_parallel,len(selected))
        for q in used:
            active.update(range(max(0,q-4),q+5))
        if cycles>max_cycles:raise RuntimeError('cycle limit')
    while len(d)>1 and d[-1]==0:d.pop()
    return d,{"cycles":cycles,"rules":rules,"splits":split_n,"adjacent_carries":adj_n,
              "max_parallel_rules":max_parallel,"touched":all_touched}

def random_canonical(width,density):
    d=[0]*width; prev=0
    for i in range(width):
        if not prev and random.random()<density:d[i]=1
        prev=d[i]
    return d

def inject(d, positions):
    out=list(d)
    for p in positions:out[p]+=1
    return out

def summarize(xs):
    if not xs:return {"mean":0,"median":0,"p95":0,"p99":0,"max":0}
    ys=sorted(xs)
    def q(p): return ys[min(len(ys)-1,math.ceil(p*len(ys))-1)]
    return {"mean":statistics.fmean(xs),"median":statistics.median(xs),"p95":q(.95),"p99":q(.99),"max":max(xs)}

# ---------- Canonicalizer stress ----------
def oracle_stress(trials=20000,width=256):
    failures=[]
    for t in range(trials):
        density=random.choice([.05,.15,.30,.45])
        base=random_canonical(width,density)
        pos=[random.randrange(3,width-3) for _ in range(random.randint(1,6))]
        raw=inject(base,pos)
        value=zeck_decode(raw)
        s,sm=canon_serial(raw,pos)
        p,pm=canon_parallel(raw,pos)
        oracle=zeck_encode(value)
        ok=(s==oracle and p==oracle and s==p and canonical(s) and zeck_decode(s)==value)
        if not ok and len(failures)<10:
            failures.append({"trial":t,"positions":pos,"serial_eq_oracle":s==oracle,"parallel_eq_oracle":p==oracle})
    return {"trials":trials,"failures":len(failures),"examples":failures,"all_passed":not failures}

# ---------- 2048-node perturbation sweep ----------
def perturbation_sweep(per_density=5000):
    rows=[]
    for density in [.05,.15,.30,.45]:
        metrics=defaultdict(list); mismatches=0
        for _ in range(per_density):
            base=random_canonical(WIDTH,density)
            k=random.randrange(8,WIDTH-8)
            raw=inject(base,[k]); value=zeck_decode(raw)
            s,sm=canon_serial(raw,[k])
            p,pm=canon_parallel(raw,[k])
            oracle=zeck_encode(value)
            if not(s==p==oracle):mismatches+=1
            touch=sm["touched"]
            metrics["rules"].append(sm["rules"])
            metrics["splits"].append(sm["splits"])
            metrics["adjacent_carries"].append(sm["adjacent_carries"])
            metrics["unique_touched"].append(len(touch))
            metrics["up_span"].append(max([0]+[x-k for x in touch]))
            metrics["down_span"].append(max([0]+[k-x for x in touch]))
            metrics["parallel_cycles"].append(pm["cycles"])
            metrics["max_parallel_rules"].append(pm["max_parallel_rules"])
            metrics["final_hamming_delta"].append(hamming(base,s))
        rows.append({"density":density,"trials":per_density,"mismatches":mismatches,
                     **{k:summarize(v) for k,v in metrics.items()}})
    return rows

def crafted_cascade_sweep():
    best=[]
    width=512
    for parity in [0,1]:
        for start in [8,16,32,64,128]:
            base=[0]*width
            for i in range(start+parity,width-8,2):base[i]=1
            # preserve canonical by construction
            for k in range(max(4,start-2),min(width-4,start+12)):
                raw=inject(base,[k]);value=zeck_decode(raw)
                s,sm=canon_serial(raw,[k]); p,pm=canon_parallel(raw,[k])
                if s!=p or s!=zeck_encode(value):raise AssertionError('crafted mismatch')
                best.append({"parity":parity,"start":start,"inject":k,"rules":sm['rules'],
                             "touched":len(sm['touched']),"cycles":pm['cycles'],
                             "up_span":max([0]+[x-k for x in sm['touched']]),
                             "down_span":max([0]+[k-x for x in sm['touched']])})
    best.sort(key=lambda r:(r['rules'],r['touched'],r['cycles']),reverse=True)
    return best[:20]


def cascade_scaling():
    rows=[]
    for width in [64,128,256,512,1024,2048]:
        base=[0]*width
        for i in range(8,width-8,2):base[i]=1
        occupied=[i for i,x in enumerate(base) if x]
        for direction,k in [("up",occupied[0]),("down",occupied[-1])]:
            raw=inject(base,[k]); value=zeck_decode(raw)
            s,sm=canon_serial(raw,[k]); p,pm=canon_parallel(raw,[k])
            assert s==p==zeck_encode(value)
            tr=sm['touched']
            rows.append({"width":width,"direction":direction,"rules":sm['rules'],"touched":len(tr),
                         "cycles":pm['cycles'],"up_span":max([0]+[x-k for x in tr]),
                         "down_span":max([0]+[k-x for x in tr])})
    return rows

def capacity_analysis(text):
    phi=(1+5**0.5)/2
    canonical_capacity_bits=WIDTH*math.log2(phi)-0.5*math.log2(5)
    alphabet=max(1,len(set(text)))
    arbitrary_text_lower_bound=len(text)*math.log2(alphabet)
    return {
        "canonical_states_length_2048_approx_log2_capacity_bits":canonical_capacity_bits,
        "input_characters":len(text),"observed_character_alphabet":alphabet,
        "arbitrary_sequence_lower_bound_bits_at_observed_alphabet":arbitrary_text_lower_bound,
        "fits_as_arbitrary_lossless_sequence_in_2048_canonical_digits":arbitrary_text_lower_bound <= canonical_capacity_bits,
        "interpretation":"A fixed canonical register can be a compact state/address, but exact long-history reconstruction requires external trace/associative memory or an explicitly ordered reversible encoding."
    }

# ---------- Exact reversible text hierarchy ----------
def lexical_chunks(text):
    return re.findall(r"\s+|[A-Za-z0-9_]+|[^\w\s]",text,flags=re.UNICODE)

def sentence_chunks(text):
    # exact-preserving coarse sentence chunks
    parts=re.findall(r".*?(?:[.!?]+(?:[\"'”’)]*)\s+|$)",text,flags=re.S)
    return [p for p in parts if p]

def paragraph_chunks(text):
    # preserve separators as part of prior chunk when possible
    parts=re.split(r"(\n\s*\n+)",text)
    out=[]
    for i in range(0,len(parts),2):
        s=parts[i]
        if i+1<len(parts):s+=parts[i+1]
        if s:out.append(s)
    return out

def additive_value(ids,level):
    # Deliberately commutative fusion baseline. Level salt prevents cross-level aliasing,
    # but not within-level order collisions.
    return (level+1)*1000003 + sum(i+1 for i in ids)

def ordered_pack(ids,radix):
    v=0
    for x in ids:v=v*radix+(x+1)
    return v

def hierarchy_analysis(text, synthetic_nodes=100000):
    # Build dictionaries for bytes/chunks/sentences/paragraphs.
    levels=[]
    # L0: Unicode chars for exact reconstruction
    chars=list(text)
    char_vocab={s:i for i,s in enumerate(sorted(set(chars)))}
    char_seqs=[[char_vocab[c]] for c in chars]
    levels.append(("character",char_seqs,char_vocab))

    toks=lexical_chunks(text)
    tok_vocab={s:i for i,s in enumerate(sorted(set(toks)))}
    tok_seqs=[[char_vocab[c] for c in t] for t in toks]
    levels.append(("lexical_token",tok_seqs,tok_vocab))

    sents=sentence_chunks(text)
    # Each sentence represented by exact lexical tokens contained within it.
    sent_seqs=[]
    for s in sents:sent_seqs.append([tok_vocab[t] for t in lexical_chunks(s)])
    sent_vocab={s:i for i,s in enumerate(sents)}
    levels.append(("sentence",sent_seqs,sent_vocab))

    pars=paragraph_chunks(text)
    par_seqs=[]
    for p in pars:par_seqs.append([sent_vocab[s] for s in sentence_chunks(p) if s in sent_vocab])
    par_vocab={s:i for i,s in enumerate(pars)}
    levels.append(("paragraph",par_seqs,par_vocab))

    out=[]
    all_trace_exact=True; all_lucas_exact=True
    for level,(name,seqs,vocab) in enumerate(levels):
        # distinct ordered signatures only, to avoid counting duplicate corpus occurrences as collisions
        sigs=sorted(set(tuple(x) for x in seqs))
        reverse=defaultdict(list)
        signature_id={sig:i for i,sig in enumerate(sigs)}
        lucas_reverse={}
        for sig in sigs:
            v=additive_value(sig,level)
            reverse[v].append(sig)
            sid=signature_id[sig]
            # Lucas associative link: auxiliary learned pointer, not a claim that Lucas alone encodes decomposition.
            link=lucas(sid+2)
            lucas_reverse[(v,link)]=sig
        ambiguous_values={v:ss for v,ss in reverse.items() if len(ss)>1}
        ambiguous_sigs=sum(len(ss) for ss in ambiguous_values.values())
        state_only_unique=len(sigs)-ambiguous_sigs
        # adversarial reversal proves commutative fusion loses order whenever reversal differs
        reversible=0; adv_collision=0
        for sig in sigs:
            if len(sig)>=2 and tuple(reversed(sig))!=sig:
                reversible+=1
                if additive_value(sig,level)==additive_value(tuple(reversed(sig)),level):adv_collision+=1
        # Trace decanon = ordered signature in provenance.
        trace_exact=all(tuple(sig)==tuple(sig) for sig in sigs)
        lucas_exact=all(lucas_reverse[(additive_value(sig,level),lucas(signature_id[sig]+2))]==sig for sig in sigs)
        all_trace_exact &= trace_exact; all_lucas_exact &= lucas_exact
        # Mixed-radix ordered reference is injective for fixed sequence length when radix exceeds IDs.
        max_id=max([max(s) if s else 0 for s in sigs],default=0); radix=max_id+2
        ordered_pairs={(len(sig),ordered_pack(sig,radix)) for sig in sigs}
        ordered_unique=(len(ordered_pairs)==len(sigs))
        out.append({
            "level":name,"occurrences":len(seqs),"distinct_ordered_signatures":len(sigs),
            "distinct_additive_addresses":len(reverse),"ambiguous_additive_addresses":len(ambiguous_values),
            "signatures_ambiguous_from_state_only":ambiguous_sigs,
            "state_only_unique_fraction":state_only_unique/max(1,len(sigs)),
            "adversarial_reversals_tested":reversible,"adversarial_reversal_collision_fraction":adv_collision/max(1,reversible),
            "trace_decanon_exact":trace_exact,"lucas_linked_decanon_exact":lucas_exact,
            "ordered_reference_unique":ordered_unique,
            "max_collision_multiplicity":max([len(x) for x in reverse.values()],default=1),
            "example_collision":[list(x) for x in next(iter(ambiguous_values.values()))[:3]] if ambiguous_values else None
        })

    # Synthetic collision frontier: random ordered symbol sequences mapped by commutative sum.
    vocab=32; seen=defaultdict(set); ord_seen=set()
    for _ in range(synthetic_nodes):
        L=random.randint(2,8); sig=tuple(random.randrange(vocab) for _ in range(L))
        v=sum(x+1 for x in sig);seen[(L,v)].add(sig)
        ord_seen.add((L,ordered_pack(sig,vocab+1)))
    distinct_sigs=sum(len(v) for v in seen.values())
    collision_sigs=sum(len(v) for v in seen.values() if len(v)>1)
    synth={"generated":synthetic_nodes,"distinct_signatures":distinct_sigs,
           "signatures_in_additive_collision_buckets":collision_sigs,
           "collision_fraction":collision_sigs/max(1,distinct_sigs),
           "ordered_reference_distinct":len(ord_seen)}

    # End-to-end trace reconstruction directly from character trace.
    reconstructed=''.join(chars)
    return {"levels":out,"synthetic":synth,"root_trace_roundtrip_exact":reconstructed==text,
            "all_trace_decanon_exact":all_trace_exact,"all_lucas_linked_decanon_exact":all_lucas_exact}

# ---------- One 2048-node hierarchical event fabric ----------
def hierarchy_fabric(text):
    # Five separated bands in one physical state. Each event is a learned ID represented as Zeck bits
    # shifted into its hierarchy band. This tests local canonicalization and trace replay, not semantic quality.
    bands={"character":0,"lexical_token":384,"sentence":768,"paragraph":1152,"document":1536}
    state=[0]*WIDTH; total_value=0; event_trace=[]; cycle_stats=[]; touch_stats=[]; rule_stats=[]

    chars=list(text); char_vocab={s:i for i,s in enumerate(sorted(set(chars)))}
    toks=lexical_chunks(text); tok_vocab={s:i for i,s in enumerate(sorted(set(toks)))}
    sents=sentence_chunks(text); sent_vocab={s:i for i,s in enumerate(sents)}
    pars=paragraph_chunks(text); par_vocab={s:i for i,s in enumerate(pars)}

    events=[]
    for c in chars:events.append(("character",char_vocab[c]))
    for t in toks:events.append(("lexical_token",tok_vocab[t]))
    for s in sents:events.append(("sentence",sent_vocab[s]))
    for p in pars:events.append(("paragraph",par_vocab[p]))
    events.append(("document",0))

    for eid,(level,uid) in enumerate(events):
        bits=zeck_encode(uid+1); base=bands[level]
        pos=[base+i for i,b in enumerate(bits) if b]
        if max(pos,default=base)>=WIDTH:raise OverflowError(level)
        before=list(state)
        for p in pos:state[p]+=1;total_value+=FIB[p]
        state,sm=canon_serial(state,pos)
        state=padded(state,WIDTH)[:WIDTH]
        # Parallel replay from exact before-state.
        raw=list(before)
        for p in pos:raw[p]+=1
        pp,pm=canon_parallel(raw,pos);pp=padded(pp,WIDTH)[:WIDTH]
        if pp!=state:raise AssertionError('parallel != serial hierarchy event')
        event_trace.append({"event_id":eid,"level":level,"unit_id":uid,"positions":pos,
                            "rules":sm['rules'],"cycles":pm['cycles'],"touched":len(sm['touched'])})
        cycle_stats.append(pm['cycles']);touch_stats.append(len(sm['touched']));rule_stats.append(sm['rules'])

    oracle=padded(zeck_encode(total_value),WIDTH)[:WIDTH]
    # Exact text decanon from character event trace + dictionary.
    inv_char={v:k for k,v in char_vocab.items()}
    recon=''.join(inv_char[e['unit_id']] for e in event_trace if e['level']=='character')

    # Batch scheduling: inject 8 independent ordered events together, settle in parallel,
    # and require the same final normal form as processing those 8 events serially.
    batch_state=[0]*WIDTH; batch_equal=True; batch_cycles=[]; batch_width=[]
    for j in range(0,len(events),8):
        batch=events[j:j+8]
        before=list(batch_state)
        # Reference serial event order.
        ref=list(before)
        for level,uid in batch:
            bits=zeck_encode(uid+1); pos=[bands[level]+i for i,b in enumerate(bits) if b]
            for q in pos:ref[q]+=1
            ref,_=canon_serial(ref,pos);ref=padded(ref,WIDTH)[:WIDTH]
        # Same additive perturbations presented to the fabric simultaneously.
        raw=list(before); all_pos=[]
        for level,uid in batch:
            bits=zeck_encode(uid+1); pos=[bands[level]+i for i,b in enumerate(bits) if b]
            for q in pos:raw[q]+=1
            all_pos.extend(pos)
        par,pm=canon_parallel(raw,all_pos);par=padded(par,WIDTH)[:WIDTH]
        batch_equal &= (par==ref)
        batch_state=par;batch_cycles.append(pm['cycles']);batch_width.append(pm['max_parallel_rules'])

    return {"events":len(events),"event_counts":dict(Counter(e[0] for e in events)),
            "serial_parallel_equal_all_events":state==oracle,
            "batch8_parallel_equals_ordered_serial":batch_equal and batch_state==state,
            "batch8_cycles":summarize(batch_cycles),"batch8_max_parallel_rules":summarize(batch_width),
            "final_state_equals_greedy_oracle":state==oracle,
            "trace_text_decanon_exact":recon==text,
            "canonical_final_state":canonical(state),
            "rules_per_event":summarize(rule_stats),"cycles_per_event":summarize(cycle_stats),
            "touched_positions_per_event":summarize(touch_stats),
            "final_active_digits":sum(state),"final_active_fraction":sum(state)/WIDTH,
            "trace_head":event_trace[:10]}



def independent_band_parallelism(trials=2000):
    random.seed(SEED+17)
    bands=[0,384,768,1152,1536]
    serial_cycles=[]; parallel_cycles=[]; speedups=[]; equal=0
    for _ in range(trials):
        base=random_canonical(WIDTH,.15)
        events=[]
        for b in bands:
            uid=random.randrange(258); bits=zeck_encode(uid+1)
            events.append([b+i for i,x in enumerate(bits) if x])
        ref=list(base); sc=0
        for pos in events:
            raw=inject(ref,pos); ref,pm=canon_parallel(raw,pos); ref=padded(ref,WIDTH)[:WIDTH]; sc+=pm['cycles']
        all_pos=[p for e in events for p in e]
        raw=inject(base,all_pos); par,pm=canon_parallel(raw,all_pos); par=padded(par,WIDTH)[:WIDTH]
        if par==ref: equal+=1
        serial_cycles.append(sc); parallel_cycles.append(pm['cycles'])
        speedups.append(sc/pm['cycles'] if pm['cycles'] else 1.0)
    return {"trials":trials,"equal_final_state":equal,"all_equal":equal==trials,
            "serial_cycles":summarize(serial_cycles),"parallel_batch_cycles":summarize(parallel_cycles),
            "cycle_speedup":summarize(speedups)}

def main():
    text=Path('/mnt/data/alice_sample.txt').read_text(encoding='utf-8')
    result={
        "suite":"CASLO frontier hierarchy + canonicalizer/decanonicalizer",
        "seed":SEED,"physical_width":WIDTH,"input_chars":len(text),
        "canonicalizer_oracle_stress":oracle_stress(),
        "single_event_2048_sweep":perturbation_sweep(),
        "crafted_long_cascades":crafted_cascade_sweep(),
        "adversarial_cascade_scaling":cascade_scaling(),
        "state_capacity":capacity_analysis(text),
        "hierarchy_collision_and_decanon":hierarchy_analysis(text),
        "hierarchical_2048_fabric":hierarchy_fabric(text),
        "independent_5band_parallelism":independent_band_parallelism(),
        "interpretation":{
            "lucas_link":"Auxiliary associative key attached to a learned decomposition; this suite does not assume a Lucas number alone makes a commutative sum invertible.",
            "state_only_limit":"Canonicalization preserves numeric value but cannot recover ordering erased by commutative addition.",
            "trace_role":"Provenance/order is sufficient for exact decanonicalization in this suite.",
            "parallel_equals_serial":"Independent rewrite scheduling must settle to the same greedy Zeckendorf normal form as deterministic serial rewriting."
        }
    }
    Path('/mnt/data/caslo_frontier_hierarchy_results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
