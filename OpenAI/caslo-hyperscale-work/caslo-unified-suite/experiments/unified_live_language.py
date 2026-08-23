from __future__ import annotations
import argparse,json,time
from pathlib import Path

from caslo_lm.corpus import ByteTokenizer,iter_documents
from caslo_lm.memory import LanguageMemory
from caslo_lm.generation import CASLOModel
from caslo_live.transport import SimulatedDevice,InjectionCommand
from caslo_live.protocol import FrameParser,TYPE_TRACE,decode_trace
from caslo_live.audit import AuditWriter,verify_audit
from caslo_live.zeckendorf import encode


def build_memory(path,max_context):
    tok=ByteTokenizer(); mem=LanguageMemory(max_context)
    for text in iter_documents(path): mem.observe(tok.encode(text,True,True))
    return tok,mem


def expected_commits(token_id,schedule):
    active=sum(encode(token_id+1))
    return 1 if schedule=='simultaneous' else active


def send_and_collect(dev,parser,writer,cmd,deadline_s=3.0):
    dev.send(cmd); commits=[]; events=[]; deadline=time.monotonic()+deadline_s
    need=expected_commits(cmd.token_id,cmd.schedule)
    while len(commits)<need and time.monotonic()<deadline:
        for frame in parser.feed(dev.read(0.05)):
            if frame.frame_type!=TYPE_TRACE: continue
            ev=decode_trace(frame); writer.write(ev); events.append(ev.to_dict())
            if ev.rule.name=='COMMIT': commits.append(ev)
    if len(commits)!=need: raise RuntimeError(f'device timeout: expected {need} commits got {len(commits)}')
    return events,commits[-1]


def run(corpus,prompt,max_new=32,max_context=8,width=2048,base=32,audit='results/unified_device_trace.ndjson'):
    tok,mem=build_memory(corpus,max_context)
    model=CASLOModel(mem,width,base)
    dev=SimulatedDevice(width); dev.start(); parser=FrameParser(); writer=AuditWriter(audit)
    parity=[]
    try:
        prompt_ids=tok.encode(prompt,True,False)
        for token_id in prompt_ids:
            rec=model.commit_token(token_id,'simultaneous')
            _,commit=send_and_collect(dev,parser,writer,InjectionCommand(token_id,temporal_base=base,schedule='simultaneous'))
            parity.append(commit.state_hash32==rec['state_hash32'])
        generated=[]
        for _ in range(max_new):
            token_id,rec=model.generate_step(); generated.append(token_id)
            sched=rec['winner']['best_schedule']
            _,commit=send_and_collect(dev,parser,writer,InjectionCommand(token_id,temporal_base=base,schedule=sched))
            parity.append(commit.state_hash32==rec['commit']['state_hash32'])
            if token_id==tok.EOS: break
    finally:
        writer.close(); dev.close()
    audit_ok,records,audit_error=verify_audit(audit)
    return {
        'ok':all(parity) and audit_ok,
        'prompt':prompt,
        'generated':tok.decode(generated,True,errors='replace'),
        'generated_token_ids':generated,
        'parity_steps':len(parity),
        'parity_failures':sum(not x for x in parity),
        'device_audit_ok':audit_ok,
        'device_trace_records':records,
        'audit_error':audit_error,
        'memory_nodes':len(mem.nodes),
        'note':'Device is SimulatedDevice in this runtime. Replace with SerialDevice for physical FPGA parity.'
    }

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--corpus',default='data/alice_sample.txt'); ap.add_argument('--prompt',default='Alice '); ap.add_argument('--max-new',type=int,default=32); ap.add_argument('--max-context',type=int,default=8); ap.add_argument('--out',default='results/unified_live_language.json'); ap.add_argument('--audit',default='results/unified_device_trace.ndjson')
    a=ap.parse_args(); out=run(a.corpus,a.prompt,a.max_new,a.max_context,audit=a.audit); Path(a.out).write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
