from __future__ import annotations
import json, random, statistics, heapq
from collections import defaultdict, Counter
from pathlib import Path

WIDTH = 2048
SAFE_TOP = 1984
SEED = 20260823
TRIALS = 20000
SCHEDULE_TRIALS = 6000
CONFLUENCE_TRIALS = 4000

FIB=[1,2]
while len(FIB)<2400:
    FIB.append(FIB[-1]+FIB[-2])

def zenc(n:int):
    if n<0: raise ValueError
    if n==0: return (0,)
    hi=0
    while hi+1<len(FIB) and FIB[hi+1]<=n: hi+=1
    d=[0]*(hi+1)
    for i in range(hi,-1,-1):
        if FIB[i]<=n:
            d[i]=1; n-=FIB[i]
    assert n==0
    return tuple(d)

def zdec(d):
    return sum(int(x)*FIB[i] for i,x in enumerate(d))

def trim(d):
    d=list(d)
    while len(d)>1 and d[-1]==0: d.pop()
    return tuple(d)

def iscanon(d):
    return all(x in (0,1) for x in d) and all(not(d[i] and d[i+1]) for i in range(len(d)-1))

def touched(kind,i):
    if kind==0:
        if i==0: return (0,1)
        if i==1: return (0,1,2)
        return (i-2,i,i+1)
    return (i,i+1,i+2)

def local_neighborhood(ps):
    out=set()
    for q in ps:
        out.update(range(max(0,q-4),q+5))
    return out

def canon_parallel_metrics(raw, init_positions, max_cycles=200000):
    d=list(raw)+[0]*16
    active=local_neighborhood(init_positions)
    cycles=rules=splits=carries=0
    all_touched=set()
    state_write_events=0
    digit_change_mass=0
    rule_read_events=0
    max_parallel=0
    cycle_widths=[]
    trace=[]
    while True:
        candidates=[]
        for i in sorted(active):
            if i+4>=len(d): d.extend([0]*16)
            if d[i]>=2: candidates.append((0,i))
        for i in sorted(active):
            if d[i]>=1 and d[i+1]>=1: candidates.append((1,i))
        if not candidates: break
        used=set(); selected=[]
        for kind,i in candidates:
            ps=set(touched(kind,i))
            if ps.isdisjoint(used):
                selected.append((kind,i)); used |= ps
        delta=defaultdict(int)
        for kind,i in selected:
            if kind==0:
                delta[i]-=2; splits+=1; rule_read_events+=1
                if i==0: delta[1]+=1
                elif i==1: delta[0]+=1; delta[2]+=1
                else: delta[i+1]+=1; delta[i-2]+=1
            else:
                delta[i]-=1; delta[i+1]-=1; delta[i+2]+=1; carries+=1; rule_read_events+=2
        changed=[]
        for p,v in delta.items():
            if v:
                before=d[p]; after=before+v
                if after<0: raise AssertionError('negative')
                d[p]=after
                changed.append((p,before,after))
                state_write_events+=1
                digit_change_mass += abs(after-before)
        cycles += 1; rules += len(selected); max_parallel=max(max_parallel,len(selected))
        all_touched |= {p for p,_,_ in changed}
        cycle_widths.append(len(changed))
        if len(trace)<64:
            trace.append({'cycle':cycles,'rules':[('split' if k==0 else 'carry',i) for k,i in selected],
                          'changed':changed[:24]})
        active |= local_neighborhood([p for p,_,_ in changed])
        if cycles>max_cycles: raise RuntimeError('cycle limit')
    d=trim(d)
    return d, {
        'cycles':cycles,'rules':rules,'splits':splits,'carries':carries,
        'unique_touched':len(all_touched),'touched_positions':sorted(all_touched),
        'state_write_events':state_write_events,'digit_change_mass':digit_change_mass,
        'rule_read_events':rule_read_events,'max_parallel':max_parallel,
        'mean_cycle_width':statistics.mean(cycle_widths) if cycle_widths else 0.0,
        'trace':trace,
    }

def canon_serial(raw, init_positions, max_steps=400000):
    d=list(raw)+[0]*16
    heap=[]; qset=set()
    def check(p):
        if p<0: return
        if p+4>=len(d): d.extend([0]*16)
        if d[p]>=2 and (0,p) not in qset:
            heapq.heappush(heap,(0,p)); qset.add((0,p))
        if d[p]>=1 and d[p+1]>=1 and (1,p) not in qset:
            heapq.heappush(heap,(1,p)); qset.add((1,p))
    for p in local_neighborhood(init_positions): check(p)
    steps=0
    while heap:
        kind,i=heapq.heappop(heap); qset.discard((kind,i))
        if kind==0:
            if d[i]<2: continue
            d[i]-=2
            if i==0: d[1]+=1
            elif i==1: d[0]+=1; d[2]+=1
            else: d[i+1]+=1; d[i-2]+=1
        else:
            if not(d[i]>=1 and d[i+1]>=1): continue
            d[i]-=1; d[i+1]-=1; d[i+2]+=1
        steps+=1
        ps=touched(kind,i)
        for p in local_neighborhood(ps): check(p)
        if steps>max_steps: raise RuntimeError('serial limit')
    return trim(d)

def random_canonical(rng, density):
    d=[0]*WIDTH
    prev=0
    for i in range(SAFE_TOP):
        if not prev and rng.random()<density:
            d[i]=1; prev=1
        else:
            prev=0 if d[i]==0 else 1
    return tuple(d)

def inject_and_settle(state,k,m):
    raw=list(state)
    if len(raw)<WIDTH: raw += [0]*(WIDTH-len(raw))
    raw[k]+=m
    out,met=canon_parallel_metrics(raw,[k])
    met['injection_write_events']=1 if m else 0
    met['injection_mass']=m
    met['activity_proxy']=met['state_write_events']+met['rule_read_events']+met['cycles']+m
    if met['touched_positions']:
        met['down_radius']=max(0,k-min(met['touched_positions']))
        met['up_radius']=max(0,max(met['touched_positions'])-k)
    else:
        met['down_radius']=met['up_radius']=0
    return out,met

def run_schedule(state,k,parts):
    cur=state
    agg=Counter()
    union=set(); phases=[]
    for m in parts:
        cur,met=inject_and_settle(cur,k,m)
        phases.append({q:met[q] for q in ['cycles','rules','splits','carries','unique_touched','state_write_events','digit_change_mass','rule_read_events','activity_proxy','down_radius','up_radius']})
        for q in ['cycles','rules','splits','carries','state_write_events','digit_change_mass','rule_read_events','activity_proxy','injection_mass','injection_write_events']:
            agg[q]+=met[q]
        union.update(met['touched_positions'])
    agg['unique_touched']=len(union)
    agg['down_radius']=max(0,k-min(union)) if union else 0
    agg['up_radius']=max(0,max(union)-k) if union else 0
    return cur,dict(agg),phases

def partitions_for(m):
    rows=[[m],[1]*m]
    if m>=2: rows += [[1,m-1],[m-1,1]]
    if m>=4: rows += [[2,m-2],[m-2,2]]
    if m%2==0 and m>=4: rows += [[2]*(m//2)]
    out=[]; seen=set()
    for r in rows:
        t=tuple(r)
        if t not in seen:
            seen.add(t); out.append(r)
    return out

def qstats(xs):
    xs=sorted(xs)
    if not xs: return {}
    def q(p): return xs[min(len(xs)-1,int(p*(len(xs)-1)))]
    return {'mean':statistics.mean(xs),'median':statistics.median(xs),'p95':q(.95),'p99':q(.99),'max':xs[-1]}

def main():
    rng=random.Random(SEED)
    eq_fail=oracle_fail=canon_fail=0
    rows=[]
    examples=[]
    both_dir=0
    batch_cheaper_cycles=batch_cheaper_activity=seq_cheaper_cycles=seq_cheaper_activity=ties_cycles=ties_activity=0

    for t in range(TRIALS):
        density=rng.choice([0.05,0.10,0.20,0.30,0.40,0.45])
        state=random_canonical(rng,density)
        k=rng.randrange(0,SAFE_TOP-16)
        m=rng.randint(2,8)
        batch,bm=run_schedule(state,k,[m])[:2]
        seq,sm=run_schedule(state,k,[1]*m)[:2]
        if batch!=seq: eq_fail+=1
        target=zenc(zdec(state)+m*FIB[k])
        if trim(batch)!=trim(target) or trim(seq)!=trim(target): oracle_fail+=1
        if not iscanon(batch): canon_fail+=1
        if bm['down_radius']>0 and bm['up_radius']>0: both_dir+=1
        dc=bm['cycles']-sm['cycles']; da=bm['activity_proxy']-sm['activity_proxy']
        if dc<0: batch_cheaper_cycles+=1
        elif dc>0: seq_cheaper_cycles+=1
        else: ties_cycles+=1
        if da<0: batch_cheaper_activity+=1
        elif da>0: seq_cheaper_activity+=1
        else: ties_activity+=1
        rows.append({'density':density,'k':k,'m':m,
                     'batch_cycles':bm['cycles'],'seq_cycles':sm['cycles'],
                     'batch_rules':bm['rules'],'seq_rules':sm['rules'],
                     'batch_touched':bm['unique_touched'],'seq_touched':sm['unique_touched'],
                     'batch_writes':bm['state_write_events'],'seq_writes':sm['state_write_events'],
                     'batch_activity':bm['activity_proxy'],'seq_activity':sm['activity_proxy'],
                     'batch_down':bm['down_radius'],'batch_up':bm['up_radius']})
        if len(examples)<8 and (bm['down_radius']>0 and bm['up_radius']>0) and bm['cycles']!=sm['cycles']:
            examples.append({'k':k,'m':m,'density':density,'batch':bm,'sequential':sm})

    # scheduling/phase partitions: same total delta, multiple arrival schedules
    schedule_eq_fail=0
    schedule_winner=Counter(); schedule_spreads=[]; sched_examples=[]
    for t in range(SCHEDULE_TRIALS):
        state=random_canonical(rng,rng.choice([0.1,0.2,0.3,0.4]))
        k=rng.randrange(2,SAFE_TOP-16)
        m=rng.randint(3,8)
        scheds=partitions_for(m)
        outs=[]; mets=[]
        for parts in scheds:
            out,met,ph=run_schedule(state,k,parts)
            outs.append(out); mets.append((parts,met,ph))
        if any(o!=outs[0] for o in outs[1:]): schedule_eq_fail+=1
        best=min(mets,key=lambda x:(x[1]['activity_proxy'],x[1]['cycles'],len(x[0])))
        schedule_winner[str(best[0])]+=1
        acts=[x[1]['activity_proxy'] for x in mets]
        cyc=[x[1]['cycles'] for x in mets]
        schedule_spreads.append({'activity_spread':max(acts)-min(acts),'cycle_spread':max(cyc)-min(cyc)})
        if len(sched_examples)<5 and max(acts)>min(acts):
            sched_examples.append({'k':k,'m':m,'schedules':[{'parts':p,'metrics':me} for p,me,_ in mets]})

    # serial/parallel confluence
    confluence_fail=0
    for t in range(CONFLUENCE_TRIALS):
        state=random_canonical(rng,rng.choice([0.1,0.2,0.3,0.4,0.45]))
        k=rng.randrange(0,SAFE_TOP-16); m=rng.randint(1,8)
        raw=list(state); raw[k]+=m
        po,_=canon_parallel_metrics(raw,[k]); so=canon_serial(raw,[k])
        if po!=so: confluence_fail+=1

    # exact low-edge demonstrations for N=0, repeated F2 injection and batch equivalents
    low=[]
    state=tuple([0]*WIDTH)
    for step in range(1,9):
        before=state
        state,met=inject_and_settle(state,0,1)
        low.append({'step':step,'value':zdec(state),'word_high_to_low':''.join(map(str,reversed(trim(state)))),
                    'rules':met['rules'],'cycles':met['cycles'],'down_radius':met['down_radius'],'up_radius':met['up_radius']})

    # boundary behavior by injection position, starting from zero with D=2 and D=3
    boundary=[]
    zero=tuple([0]*WIDTH)
    for k in range(0,10):
        for m in (2,3):
            out,met=inject_and_settle(zero,k,m)
            boundary.append({'k_index':k,'fib_value':str(FIB[k]),'D':m,'result_value':str(zdec(out)),
                             'result_nonzero':[i for i,b in enumerate(out) if b],
                             'splits':met['splits'],'carries':met['carries'],'cycles':met['cycles'],
                             'down_radius':met['down_radius'],'up_radius':met['up_radius']})

    per_m={}
    for mval in range(2,9):
        rr=[r for r in rows if r['m']==mval]
        per_m[str(mval)]={
            'n':len(rr),
            'batch_cycles_mean':statistics.mean(r['batch_cycles'] for r in rr),
            'sequential_cycles_mean':statistics.mean(r['seq_cycles'] for r in rr),
            'batch_rules_mean':statistics.mean(r['batch_rules'] for r in rr),
            'sequential_rules_mean':statistics.mean(r['seq_rules'] for r in rr),
            'batch_touched_mean':statistics.mean(r['batch_touched'] for r in rr),
            'sequential_touched_mean':statistics.mean(r['seq_touched'] for r in rr),
            'batch_activity_mean':statistics.mean(r['batch_activity'] for r in rr),
            'sequential_activity_mean':statistics.mean(r['seq_activity'] for r in rr),
            'batch_lower_activity_fraction':sum(r['batch_activity']<r['seq_activity'] for r in rr)/len(rr),
            'sequential_lower_activity_fraction':sum(r['seq_activity']<r['batch_activity'] for r in rr)/len(rr),
            'activity_tie_fraction':sum(r['seq_activity']==r['batch_activity'] for r in rr)/len(rr),
        }

    report={
        'config':{'width':WIDTH,'trials':TRIALS,'schedule_trials':SCHEDULE_TRIALS,'confluence_trials':CONFLUENCE_TRIALS,'seed':SEED},
        'correctness':{'batch_vs_sequential_final_state_failures':eq_fail,'oracle_failures':oracle_fail,
                       'noncanonical_outputs':canon_fail,'phase_schedule_final_state_failures':schedule_eq_fail,
                       'serial_parallel_confluence_failures':confluence_fail},
        'equivalence_summary':{
            'both_direction_fraction':both_dir/TRIALS,
            'batch_lower_cycles_fraction':batch_cheaper_cycles/TRIALS,
            'sequential_lower_cycles_fraction':seq_cheaper_cycles/TRIALS,
            'cycle_tie_fraction':ties_cycles/TRIALS,
            'batch_lower_activity_fraction':batch_cheaper_activity/TRIALS,
            'sequential_lower_activity_fraction':seq_cheaper_activity/TRIALS,
            'activity_tie_fraction':ties_activity/TRIALS,
            'batch_cycles':qstats([r['batch_cycles'] for r in rows]),
            'sequential_cycles':qstats([r['seq_cycles'] for r in rows]),
            'batch_rules':qstats([r['batch_rules'] for r in rows]),
            'sequential_rules':qstats([r['seq_rules'] for r in rows]),
            'batch_unique_touched':qstats([r['batch_touched'] for r in rows]),
            'sequential_unique_touched':qstats([r['seq_touched'] for r in rows]),
            'batch_activity_proxy':qstats([r['batch_activity'] for r in rows]),
            'sequential_activity_proxy':qstats([r['seq_activity'] for r in rows]),
            'batch_down_radius':qstats([r['batch_down'] for r in rows]),
            'batch_up_radius':qstats([r['batch_up'] for r in rows]),
        },
        'per_delta_magnitude':per_m,
        'phase_schedule':{
            'winning_schedule_counts':dict(schedule_winner),
            'activity_spread':qstats([x['activity_spread'] for x in schedule_spreads]),
            'cycle_spread':qstats([x['cycle_spread'] for x in schedule_spreads]),
        },
        'low_edge_repeated_F2':low,
        'boundary_cases':boundary,
        'bidirectional_examples':examples,
        'phase_examples':sched_examples,
    }
    Path('/mnt/data/caslo_delta_mechanics_results.json').write_text(json.dumps(report,indent=2))

    lines=[]
    lines.append('# CASLO Delta Mechanics Test')
    lines.append('')
    lines.append('## Hypothesis')
    lines.append('Compare one simultaneous perturbation `D=m` with `m` sequential `D=1` perturbations from the same canonical state. Arithmetic destination should match; causal path and physical scheduling cost may differ.')
    lines.append('')
    c=report['correctness']; e=report['equivalence_summary']; p=report['phase_schedule']
    lines.append('## Correctness')
    for k,v in c.items(): lines.append(f'- {k}: **{v}**')
    lines.append('')
    lines.append('## Main result')
    lines.append(f'- Both upward and downward propagation occurred in **{e["both_direction_fraction"]*100:.2f}%** of randomized simultaneous perturbations.')
    lines.append(f'- Batch D had fewer stabilization cycles in **{e["batch_lower_cycles_fraction"]*100:.2f}%** of cases; sequential D=1 had fewer in **{e["sequential_lower_cycles_fraction"]*100:.2f}%**; ties **{e["cycle_tie_fraction"]*100:.2f}%**.')
    lines.append(f'- Batch D had lower activity proxy in **{e["batch_lower_activity_fraction"]*100:.2f}%**; sequential had lower in **{e["sequential_lower_activity_fraction"]*100:.2f}%**; ties **{e["activity_tie_fraction"]*100:.2f}%**.')
    lines.append(f'- Batch cycles mean/p99/max: **{e["batch_cycles"]["mean"]:.3f} / {e["batch_cycles"]["p99"]} / {e["batch_cycles"]["max"]}**.')
    lines.append(f'- Sequential total cycles mean/p99/max: **{e["sequential_cycles"]["mean"]:.3f} / {e["sequential_cycles"]["p99"]} / {e["sequential_cycles"]["max"]}**.')
    lines.append(f'- Batch touched positions mean/p99/max: **{e["batch_unique_touched"]["mean"]:.3f} / {e["batch_unique_touched"]["p99"]} / {e["batch_unique_touched"]["max"]}**.')
    lines.append(f'- Sequential union touched mean/p99/max: **{e["sequential_unique_touched"]["mean"]:.3f} / {e["sequential_unique_touched"]["p99"]} / {e["sequential_unique_touched"]["max"]}**.')
    lines.append('')
    lines.append('## Phase/schedule result')
    lines.append(f'- Same total D under different arrival partitions had zero final-state failures: **{c["phase_schedule_final_state_failures"]}**.')
    lines.append(f'- Activity spread across legal schedules mean/p99/max: **{p["activity_spread"]["mean"]:.3f} / {p["activity_spread"]["p99"]} / {p["activity_spread"]["max"]}** proxy units.')
    lines.append(f'- Cycle spread across legal schedules mean/p99/max: **{p["cycle_spread"]["mean"]:.3f} / {p["cycle_spread"]["p99"]} / {p["cycle_spread"]["max"]}** cycles.')
    lines.append('')
    lines.append('## Interpretation')
    lines.append('The tests distinguish **semantic destination** from **physical realization path**. For ordinary Fibonacci addition, arrival schedule does not change the final canonical value, but it can change rewrite concurrency, dependency depth, touched positions, and switching/read/write activity. Therefore `(N, D, schedule)` is needed to predict physical cost even when `N\'` is fixed by arithmetic.')
    lines.append('')
    lines.append('`activity_proxy` is deliberately not called joules: it is an experimental count combining rewrite-state writes, rule reads, stabilization cycles, and injected multiplicity. RTL/power measurement is required to convert this into physical energy.')
    Path('/mnt/data/CASLO_delta_mechanics_report.md').write_text('\n'.join(lines))
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    main()
