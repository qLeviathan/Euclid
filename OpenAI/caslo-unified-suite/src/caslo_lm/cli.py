from __future__ import annotations
import argparse,json,time,subprocess,shutil,sys
from pathlib import Path
from caslo_lm.corpus import ByteTokenizer,iter_documents,corpus_manifest
from caslo_lm.memory import LanguageMemory
from caslo_lm.generation import CASLOModel
from caslo_lm.trace import GenerationLedger,replay_generation_trace


def build_memory(corpus,max_context=8):
    tok=ByteTokenizer(); m=LanguageMemory(max_context); docs=total=0
    for text in iter_documents(corpus):
        seq=tok.encode(text,True,True); m.observe(seq); docs+=1; total+=len(seq)
    return tok,m,docs,total

def cmd_demo(a):
    tok,m,docs,total=build_memory(a.corpus,a.max_context)
    model=CASLOModel(m,a.width,a.temporal_base)
    prompt=tok.encode(a.prompt,True,False); model.prime(prompt)
    generation_initial_state=model.fabric.snapshot()
    out=model.generate(a.max_new,tok.EOS)
    text=tok.decode(out,True,errors="replace")
    replay=replay_generation_trace(model.trace,a.width,a.temporal_base,generation_initial_state)
    result={"prompt":a.prompt,"generated":text,"generated_token_ids":out,"corpus_tokens":total,"memory_nodes":len(m.nodes),"trace_steps":len(model.trace),"replay":replay}
    Path(a.out).parent.mkdir(parents=True,exist_ok=True); Path(a.out).write_text(json.dumps({"summary":result,"trace":model.trace},indent=2),encoding="utf-8")
    ledger=GenerationLedger(a.ledger)
    for r in model.trace: ledger.write(r)
    ledger.close()
    print(json.dumps(result,indent=2))

def cmd_ingest(a):
    tok,m,docs,total=build_memory(a.corpus,a.max_context)
    out={"memory":m.to_dict(),"manifest":corpus_manifest(a.corpus,tok,total,docs,a.width)}
    Path(a.out).parent.mkdir(parents=True,exist_ok=True); Path(a.out).write_text(json.dumps(out),encoding="utf-8")
    print(json.dumps({"ok":True,"documents":docs,"tokens":total,"nodes":len(m.nodes),"out":a.out},indent=2))

def cmd_tensor(a):
    import torch,random
    from caslo_lm.tensor import encode_values_tensor,decode_tensor,canonicalize_tensor
    from caslo_live.zeckendorf import encode,decode
    rng=random.Random(20260823); vals=[rng.randrange(0,1000000) for _ in range(a.batch)]
    t0=time.perf_counter(); z=encode_values_tensor(vals,a.width); back=decode_tensor(z); dt=time.perf_counter()-t0
    ok=all(int(x)==v for x,v in zip(back,vals))
    print(json.dumps({"ok":ok,"torch":torch.__version__,"device":str(z.device),"batch":a.batch,"width":a.width,"seconds":dt,"values_per_sec":a.batch/max(dt,1e-12)},indent=2))

def cmd_long(a):
    tok=ByteTokenizer(); sizes=[int(x) for x in a.sizes.split(',')]; rows=[]
    for n in sizes:
        seq=[tok.BOS]+[(i*73+19)%256 for i in range(n)]+[tok.EOS]
        m=LanguageMemory(a.max_context); t0=time.perf_counter(); m.observe(seq); dt=time.perf_counter()-t0
        rows.append({"tokens":len(seq),"memory_nodes":len(m.nodes),"seconds":dt,"nodes_per_token":len(m.nodes)/len(seq)})
    print(json.dumps({"rows":rows,"note":"Synthetic structural-scaling benchmark; not FineWeb language quality."},indent=2))

def cmd_hyperscale(a):
    script=Path(__file__).resolve().parents[2]/"experiments"/"hyperscale_context.py"
    cmd=[sys.executable,str(script),"--sizes",a.sizes,"--block-size",str(a.block_size),"--fanout",str(a.fanout),
         "--facts",str(a.facts),"--physical-sample",str(a.physical_sample),"--paper-sample",str(a.paper_sample),"--out",a.out]
    env=dict(__import__("os").environ); root=Path(__file__).resolve().parents[2]; env["PYTHONPATH"]=f"{root/'src'}:{root}"
    raise SystemExit(subprocess.call(cmd,cwd=root,env=env))

def cmd_natural_demo(a):
    script=Path(__file__).resolve().parents[2]/"experiments"/"natural_long_context_demo.py"
    cmd=[sys.executable,str(script),"--target-tokens",str(a.target_tokens),"--max-new-tokens",str(a.max_new),
         "--anchor-len",str(a.anchor_len),"--out",a.out]
    env=dict(__import__("os").environ); root=Path(__file__).resolve().parents[2]; env["PYTHONPATH"]=f"{root/'src'}:{root}"
    raise SystemExit(subprocess.call(cmd,cwd=root,env=env))


def cmd_semantic_demo(a):
    script=Path(__file__).resolve().parents[2]/"experiments"/"semantic_fineweb_long_context.py"
    cmd=[sys.executable,str(script),"--target-tokens",str(a.target_tokens),"--max-new-tokens",str(a.max_new),"--out",a.out]
    env=dict(__import__("os").environ); root=Path(__file__).resolve().parents[2]; env["PYTHONPATH"]=f"{root/'src'}:{root}"
    raise SystemExit(subprocess.call(cmd,cwd=root,env=env))


def cmd_qa(a):
    from caslo_lm.corpus.shards import load_manifest
    from caslo_lm.qa import CASLOQuestionAnswerer
    root=Path(__file__).resolve().parents[2]
    manifest=Path(a.manifest)
    if not manifest.is_absolute(): manifest=root/manifest
    records=load_manifest(manifest)
    qa=CASLOQuestionAnswerer(records,anchor_len=a.anchor_len,width=a.width,temporal_base=a.temporal_base)
    r=qa.ask(a.question,top_k=a.top_k,physicalize=not a.no_physical)
    out={"corpus":qa.stats(),"result":r.to_dict()}
    if a.out:
        op=Path(a.out); op = op if op.is_absolute() else root/op; op.parent.mkdir(parents=True,exist_ok=True); op.write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(out,indent=2,ensure_ascii=False))

def cmd_qa_bench(a):
    script=Path(__file__).resolve().parents[2]/"experiments"/"qa_available_data.py"
    cmd=[sys.executable,str(script),"--manifest",a.manifest,"--out",a.out]
    if a.no_physical: cmd.append("--no-physical")
    env=dict(__import__("os").environ); root=Path(__file__).resolve().parents[2]; env["PYTHONPATH"]=f"{root/'src'}:{root}"
    raise SystemExit(subprocess.call(cmd,cwd=root,env=env))


def cmd_recursive_qa(a):
    from caslo_lm.corpus.shards import load_manifest
    from caslo_lm.qa import CASLOQuestionAnswerer, RecursiveStateAnswerer
    root=Path(__file__).resolve().parents[2]
    manifest=Path(a.manifest); manifest=manifest if manifest.is_absolute() else root/manifest
    qa=CASLOQuestionAnswerer(load_manifest(manifest),anchor_len=a.anchor_len,width=a.width,temporal_base=a.temporal_base)
    result=RecursiveStateAnswerer(qa,width=a.width,temporal_base=a.temporal_base).ask(a.question)
    out={"corpus":qa.stats(),"result":result.to_dict()}
    if a.out:
        op=Path(a.out); op=op if op.is_absolute() else root/op; op.parent.mkdir(parents=True,exist_ok=True); op.write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(out,indent=2,ensure_ascii=False))

def cmd_recursive_qa_bench(a):
    script=Path(__file__).resolve().parents[2]/"experiments"/"recursive_qa_fineweb64.py"
    cmd=[sys.executable,str(script),"--manifest",a.manifest,"--out",a.out]
    env=dict(__import__("os").environ); root=Path(__file__).resolve().parents[2]; env["PYTHONPATH"]=f"{root/'src'}:{root}"
    raise SystemExit(subprocess.call(cmd,cwd=root,env=env))


def cmd_typed_qa(a):
    from caslo_lm.corpus.shards import load_manifest
    from caslo_lm.qa import RecursiveTypedRelationAnswerer
    root=Path(__file__).resolve().parents[2]; manifest=Path(a.manifest); manifest=manifest if manifest.is_absolute() else root/manifest
    reasoner=RecursiveTypedRelationAnswerer(load_manifest(manifest),width=a.width,temporal_base=a.temporal_base)
    result=reasoner.ask(a.question); out={"graph":reasoner.graph.stats(),"result":result.to_dict()}
    if a.out:
        op=Path(a.out); op=op if op.is_absolute() else root/op; op.parent.mkdir(parents=True,exist_ok=True); op.write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(out,indent=2,ensure_ascii=False))

def cmd_typed_qa_bench(a):
    script=Path(__file__).resolve().parents[2]/"experiments"/"typed_relation_fineweb84.py"
    cmd=[sys.executable,str(script),"--manifest",a.manifest,"--out",a.out]
    env=dict(__import__("os").environ); root=Path(__file__).resolve().parents[2]; env["PYTHONPATH"]=f"{root/'src'}:{root}"
    raise SystemExit(subprocess.call(cmd,cwd=root,env=env))

def cmd_env(_a):
    import importlib.util
    tools={x:shutil.which(x) for x in ('iverilog','verilator','yosys','nvidia-smi')}
    mods={x:bool(importlib.util.find_spec(x)) for x in ('torch','fastapi','uvicorn','serial','datasets')}
    print(json.dumps({"tools":tools,"modules":mods},indent=2))

def cmd_test(a):
    cmd=[sys.executable,'-m','pytest','-q']+(a.pytest_args or [])
    raise SystemExit(subprocess.call(cmd))

def cmd_live_language(a):
    import importlib.util
    script=Path(__file__).resolve().parents[2]/"experiments"/"unified_live_language.py"
    spec=importlib.util.spec_from_file_location("caslo_unified_live",script); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    out=mod.run(a.corpus,a.prompt,a.max_new,a.max_context,a.width,a.temporal_base,a.audit)
    Path(a.out).parent.mkdir(parents=True,exist_ok=True); Path(a.out).write_text(json.dumps(out,indent=2),encoding="utf-8")
    print(json.dumps(out,indent=2))

def main(argv=None):
    p=argparse.ArgumentParser(prog='caslo-lm'); sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('demo'); s.add_argument('--corpus',default='data/alice_sample.txt'); s.add_argument('--prompt',default='Alice '); s.add_argument('--max-new',type=int,default=64); s.add_argument('--max-context',type=int,default=8); s.add_argument('--width',type=int,default=2048); s.add_argument('--temporal-base',type=int,default=32); s.add_argument('--out',default='results/demo.json'); s.add_argument('--ledger',default='results/demo_ledger.ndjson'); s.set_defaults(fn=cmd_demo)
    s=sub.add_parser('ingest'); s.add_argument('corpus'); s.add_argument('--max-context',type=int,default=8); s.add_argument('--width',type=int,default=2048); s.add_argument('--out',default='results/memory.json'); s.set_defaults(fn=cmd_ingest)
    s=sub.add_parser('tensor-bench'); s.add_argument('--batch',type=int,default=10000); s.add_argument('--width',type=int,default=32); s.set_defaults(fn=cmd_tensor)
    s=sub.add_parser('long-context'); s.add_argument('--sizes',default='32,128,512,2048,8192'); s.add_argument('--max-context',type=int,default=8); s.set_defaults(fn=cmd_long)
    s=sub.add_parser('live-language-demo'); s.add_argument('--corpus',default='data/alice_sample.txt'); s.add_argument('--prompt',default='Alice '); s.add_argument('--max-new',type=int,default=32); s.add_argument('--max-context',type=int,default=8); s.add_argument('--width',type=int,default=2048); s.add_argument('--temporal-base',type=int,default=32); s.add_argument('--out',default='results/unified_live_language.json'); s.add_argument('--audit',default='results/unified_device_trace.ndjson'); s.set_defaults(fn=cmd_live_language)
    s=sub.add_parser('hyperscale'); s.add_argument('--sizes',default='2048,8192,32768,131072,1048576,16777216,67108864'); s.add_argument('--block-size',type=int,default=256); s.add_argument('--fanout',type=int,default=16); s.add_argument('--facts',type=int,default=64); s.add_argument('--physical-sample',type=int,default=512); s.add_argument('--paper-sample',type=int,default=64); s.add_argument('--out',default='results/hyperscale_context.json'); s.set_defaults(fn=cmd_hyperscale)
    s=sub.add_parser('natural-demo'); s.add_argument('--target-tokens',type=int,default=1000000); s.add_argument('--max-new',type=int,default=80); s.add_argument('--anchor-len',type=int,default=31); s.add_argument('--out',default='results/natural_long_context_demo.json'); s.set_defaults(fn=cmd_natural_demo)
    s=sub.add_parser('semantic-demo'); s.add_argument('--target-tokens',type=int,default=1000000); s.add_argument('--max-new',type=int,default=72); s.add_argument('--out',default='results/semantic_fineweb_long_context.json'); s.set_defaults(fn=cmd_semantic_demo)
    s=sub.add_parser('qa'); s.add_argument('--manifest',default='data/qa_available_manifest.json'); s.add_argument('--question',required=True); s.add_argument('--top-k',type=int,default=5); s.add_argument('--anchor-len',type=int,default=12); s.add_argument('--width',type=int,default=2048); s.add_argument('--temporal-base',type=int,default=32); s.add_argument('--no-physical',action='store_true'); s.add_argument('--out',default=''); s.set_defaults(fn=cmd_qa)
    s=sub.add_parser('qa-bench'); s.add_argument('--manifest',default='data/qa_available_manifest.json'); s.add_argument('--out',default='results/qa/available_data_qa.json'); s.add_argument('--no-physical',action='store_true'); s.set_defaults(fn=cmd_qa_bench)
    s=sub.add_parser('recursive-qa'); s.add_argument('--manifest',default='data/fineweb_runtime64_manifest.json'); s.add_argument('--question',required=True); s.add_argument('--anchor-len',type=int,default=8); s.add_argument('--width',type=int,default=2048); s.add_argument('--temporal-base',type=int,default=32); s.add_argument('--out',default=''); s.set_defaults(fn=cmd_recursive_qa)
    s=sub.add_parser('recursive-qa-bench'); s.add_argument('--manifest',default='data/fineweb_runtime64_manifest.json'); s.add_argument('--out',default='results/recursive_qa_fineweb64.json'); s.set_defaults(fn=cmd_recursive_qa_bench)
    s=sub.add_parser('typed-qa'); s.add_argument('--manifest',default='data/fineweb_runtime84_manifest.json'); s.add_argument('--question',required=True); s.add_argument('--width',type=int,default=2048); s.add_argument('--temporal-base',type=int,default=32); s.add_argument('--out',default=''); s.set_defaults(fn=cmd_typed_qa)
    s=sub.add_parser('typed-qa-bench'); s.add_argument('--manifest',default='data/fineweb_runtime84_manifest.json'); s.add_argument('--out',default='results/typed_relation_fineweb84.json'); s.set_defaults(fn=cmd_typed_qa_bench)
    s=sub.add_parser('env'); s.set_defaults(fn=cmd_env)
    s=sub.add_parser('test'); s.add_argument('pytest_args',nargs='*'); s.set_defaults(fn=cmd_test)
    a=p.parse_args(argv); return a.fn(a) or 0

if __name__=='__main__': raise SystemExit(main())
