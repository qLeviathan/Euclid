from pathlib import Path
import re, json, statistics
from collections import Counter, defaultdict

src = Path('/mnt/data/caslo_current_session_uart_capture.txt')
text = src.read_text(encoding='utf-8', errors='replace')
lines = text.splitlines()

header = {}
seed = b''
for line in lines[:30]:
    m = re.search(r'corpus_bytes=(\d+) seed_len=(\d+) encoded_steps=(\d+) roundtrip=(True|False)', line)
    if m:
        header.update(corpus_bytes=int(m.group(1)), seed_len=int(m.group(2)), encoded_steps=int(m.group(3)), roundtrip_claim=m.group(4)=='True')
    m = re.search(r'hits=(\d+) misses=(\d+) hit_rate=([0-9/]+) unit_ratio=([0-9/]+)', line)
    if m:
        header.update(hits_claim=int(m.group(1)), misses_claim=int(m.group(2)), hit_rate_claim=m.group(3), unit_ratio_claim=m.group(4))
    m = re.search(r'BOOT seed_len=(\d+) seed_hex=(.*)$', line)
    if m:
        seed = bytes(int(x,16) for x in m.group(2).split())

F={0:0,1:1}; L={0:2,1:1}
for k in range(2,64):
    F[k]=F[k-1]+F[k-2]; L[k]=L[k-1]+L[k-2]

pat = re.compile(
    r'^UART_RX\s+(?P<frame>(?:[0-9A-F]{2}\s+){11}[0-9A-F]{2})\s+\|\s+'
    r'tick=(?P<tick>\d+)\s+(?P<status>HIT|MISS)\s+ord=(?P<ord>\d+)\s+'
    r'true=(?P<true>\d{3})/.*?pred=(?P<pred>\d{3})/.*?out=(?P<out>\d{3})/.*?res=.*?\s+'
    r'Nq=(?P<nq>\d+)\s+Z=(?P<z>[01]+)\s+shells=(?P<shells>[0-9.]+)\s+'
    r'Lq=(?P<lq>\d+)\s+ch=(?P<channel>[A-Z_]+)\s+inv=(?P<inv>[01])\s+clock=(?P<clock>\d+)\*ln_phi$'
)

records=[]; parse_fail=[]
for ln,line in enumerate(lines,1):
    if not line.startswith('UART_RX'):
        continue
    m=pat.match(line)
    if not m:
        parse_fail.append((ln,line[:240])); continue
    d=m.groupdict(); fr=[int(x,16) for x in d['frame'].split()]
    records.append({
        'line':ln,'frame':fr,'tick':int(d['tick']),'status':d['status'],'order':int(d['ord']),
        'true':int(d['true']),'pred':int(d['pred']),'out':int(d['out']),'nq':int(d['nq']),
        'z':d['z'],'shells':tuple(int(x) for x in d['shells'].split('.') if x),'lq':int(d['lq']),
        'channel':d['channel'],'inv':int(d['inv']),'clock':int(d['clock'])
    })

errors=Counter(); examples=defaultdict(list)
channel_ids={0:'EMPTY',1:'POINT',2:'CASCADE',3:'CTX_CASCADE',4:'LUCAS',5:'CTX_LUCAS',6:'HARMONIC'}
prev_tick=None
for r in records:
    fr=r['frame']
    def err(kind, info):
        errors[kind]+=1
        if len(examples[kind])<3: examples[kind].append([r['tick'],str(info)])
    if len(fr)!=12 or fr[0]!=0xA5 or fr[-1]!=0x5A:
        err('frame_envelope',fr); continue
    tick_frame=fr[1]|(fr[2]<<8); flags=fr[3]; order=fr[4]; pred=fr[5]; out=fr[6]; residual=fr[7]; nqf=fr[8]|(fr[9]<<8); chid=fr[10]
    if tick_frame!=(r['tick']&0xFFFF): err('tick_frame_mismatch',(tick_frame,r['tick']))
    if order!=r['order']: err('order_frame_mismatch',(order,r['order']))
    if pred!=r['pred'] or out!=r['out']: err('token_frame_mismatch',(pred,out,r['pred'],r['out']))
    if nqf!=r['nq']: err('nq_frame_mismatch',(nqf,r['nq']))
    if channel_ids.get(chid)!=r['channel']: err('channel_frame_mismatch',(chid,r['channel']))
    if bool(flags&1)!=(r['status']=='HIT'): err('hit_flag_mismatch',flags)
    if bool(flags&2)!=bool(r['inv']): err('invariant_flag_mismatch',flags)
    if r['out']!=r['true']: err('output_not_true',(r['out'],r['true']))
    if r['status']=='HIT':
        if r['pred']!=r['true']: err('hit_pred_wrong',(r['pred'],r['true']))
        if residual!=0: err('hit_residual_nonzero',residual)
    else:
        if residual!=r['true']: err('miss_residual_not_true',(residual,r['true']))
        if r['pred']==r['true']: err('miss_pred_equal_true',r['true'])
    if sum(F[k] for k in r['shells'])!=r['nq']: err('nq_shell_sum_mismatch',r['shells'])
    if sum(L[k] for k in r['shells'])!=r['lq']: err('lq_shell_sum_mismatch',r['shells'])
    if r['shells']:
        hi=max(r['shells']); zexp=''.join('1' if k in r['shells'] else '0' for k in range(hi,1,-1))
        if zexp!=r['z']: err('z_shell_mismatch',(zexp,r['z']))
    sh=sorted(r['shells'])
    if len(sh)!=len(set(sh)) or any(b-a==1 for a,b in zip(sh,sh[1:])): err('noncanonical_shell_state',r['shells'])
    if r['clock']!=r['tick']: err('clock_tick_mismatch',(r['clock'],r['tick']))
    if prev_tick is not None and r['tick']!=prev_tick+1: err('noncontiguous_tick',(prev_tick,r['tick']))
    prev_tick=r['tick']

stream=seed+bytes(r['out'] for r in records)
true_stream=seed+bytes(r['true'] for r in records)
hits=sum(r['status']=='HIT' for r in records); misses=len(records)-hits
order_hist=Counter(r['order'] for r in records); channel_hist=Counter(r['channel'] for r in records); shell_hist=Counter(len(r['shells']) for r in records)

# Read full stream into exact context memory (no decompression): context -> next-byte counts.
context_counts=defaultdict(Counter)
for ri,r in enumerate(records):
    i=len(seed)+ri; o=r['order']
    if o>0 and i>=o:
        context_counts[(o,stream[i-o:i])][stream[i]]+=1
ctx_records=pred_supported=unique_ctx=ambig_ctx=0
for ri,r in enumerate(records):
    i=len(seed)+ri; o=r['order']
    if o<=0 or i<o: continue
    c=context_counts.get((o,stream[i-o:i]),Counter())
    if not c: continue
    ctx_records+=1
    if r['pred'] in c: pred_supported+=1
    if len(c)==1: unique_ctx+=1
    else: ambig_ctx+=1

# Canonical state -> observed next output relation.
state_next=defaultdict(Counter)
for a,b in zip(records,records[1:]):
    state_next[(a['nq'],a['z'])][b['out']]+=1
state_unique=len(state_next); state_coll=sum(1 for c in state_next.values() if len(c)>1)

toggles=[len(set(a['shells'])^set(b['shells'])) for a,b in zip(records,records[1:])]
nqd=[b['nq']-a['nq'] for a,b in zip(records,records[1:])]

# Cross-check the byte stream implied by the first frame's seed+records against all claimed lengths/counts.
contract={
    'parse_fail_lines':len(parse_fail),
    'error_counts':dict(errors),
    'error_examples':dict(examples),
    'stream_out_equals_true':stream==true_stream,
    'length_matches_header':len(stream)==header.get('corpus_bytes'),
    'record_count_matches_header':len(records)==header.get('encoded_steps'),
    'hit_count_matches_header':hits==header.get('hits_claim'),
    'miss_count_matches_header':misses==header.get('misses_claim'),
    'tick_start':records[0]['tick'] if records else None,
    'tick_end':records[-1]['tick'] if records else None,
}

report={
    'source':src.name,'header':header,'records':len(records),'seed_hex':seed.hex(),'stream_bytes':len(stream),
    'hits':hits,'misses':misses,'hit_rate':hits/len(records) if records else 0,
    'contract':contract,
    'order_histogram':dict(sorted(order_hist.items())),
    'channel_histogram':dict(channel_hist),
    'shell_count_histogram':dict(sorted(shell_hist.items())),
    'physical_trace':{
        'mean_shell_toggles':statistics.fmean(toggles) if toggles else 0,
        'p50_shell_toggles':statistics.median(toggles) if toggles else 0,
        'p99_shell_toggles':sorted(toggles)[max(0,int(.99*len(toggles))-1)] if toggles else 0,
        'max_shell_toggles':max(toggles) if toggles else 0,
        'mean_abs_nq_delta':statistics.fmean(abs(x) for x in nqd) if nqd else 0,
        'max_abs_nq_delta':max((abs(x) for x in nqd),default=0),
    },
    'context_memory':{
        'distinct_context_keys':len(context_counts),
        'context_bearing_records':ctx_records,
        'trace_pred_supported_by_full_stream_context_memory':pred_supported,
        'trace_pred_support_rate':pred_supported/ctx_records if ctx_records else 0,
        'unique_continuation_records':unique_ctx,
        'ambiguous_continuation_records':ambig_ctx,
    },
    'canonical_state_memory':{
        'unique_states':state_unique,
        'states_with_single_observed_next':state_unique-state_coll,
        'states_with_multiple_observed_next':state_coll,
    },
    'stream_preview_utf8':stream[:1200].decode('utf-8',errors='replace'),
    'stream_tail_utf8':stream[-1200:].decode('utf-8',errors='replace'),
}

outdir=Path('/mnt/data/caslo_full_shard_trace_run'); outdir.mkdir(exist_ok=True)
(outdir/'full_shard_trace_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
(outdir/'reconstructed_stream.bin').write_bytes(stream)

# Compact append-only memory index from trace fields only.
mem={
 'schema':'caslo-trace-memory-index/v1',
 'source':src.name,
 'seed_hex':seed.hex(),
 'stream_bytes':len(stream),
 'orders':dict(sorted(order_hist.items())),
 'channels':dict(channel_hist),
 'canonical_state_memory':report['canonical_state_memory'],
 'context_memory':report['context_memory'],
 'validation':contract,
}
(outdir/'trace_memory_index.json').write_text(json.dumps(mem,indent=2),encoding='utf-8')

# Trace sample for inspection.
with (outdir/'trace_head_256.csv').open('w',encoding='utf-8') as f:
    f.write('tick,status,order,true,pred,out,nq,z,shells,lq,channel,inv\n')
    for r in records[:256]:
        f.write(f"{r['tick']},{r['status']},{r['order']},{r['true']},{r['pred']},{r['out']},{r['nq']},{r['z']},\"{'.'.join(map(str,r['shells']))}\",{r['lq']},{r['channel']},{r['inv']}\n")

print(json.dumps(report,indent=2))
