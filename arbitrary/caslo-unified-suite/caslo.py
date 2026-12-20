#!/usr/bin/env python3
from __future__ import annotations

"""CASLO monolithic control plane.

This is the one file intended to control research and deployment runs.  It does not contain
alternative model semantics; it wires corpus ingestion, tokenization, compiled persistence,
three-domain generation, recursive math reasoning, serving, and FPGA handoff around the
same CASLO primitives.
"""

import argparse
import json
import os
from pathlib import Path
import socket
import sys
import time

ROOT=Path(__file__).resolve().parent
SRC=ROOT/"src"
if str(SRC) not in sys.path: sys.path.insert(0,str(SRC))

from caslo_lm.runtime.config import load_config
from caslo_lm.runtime.bundle import compile_bundle, load_bundle
from caslo_lm.runtime.service import MonolithicRuntime, serve_http, serve_unix
from caslo_lm.corpus.omni import load_sources
from caslo_lm.corpus.tokenizer import make_tokenizer


def jprint(x): print(json.dumps(x,indent=2,ensure_ascii=False))


def cmd_build(a):
    cfg=load_config(a.config,overrides=a.set)
    out=a.output or cfg["storage"]["bundle_dir"]
    jprint(compile_bundle(cfg,root=ROOT,output=out))


def cmd_ingest(a):
    cfg=load_config(a.config,overrides=a.set)
    t0=time.perf_counter(); recs=load_sources(cfg["corpus"]["sources"],root=ROOT,max_records=cfg["corpus"].get("max_records"))
    tok=make_tokenizer(cfg["tokenizer"]["method"]); tok.fit([r.text for r in recs]+[r.title for r in recs])
    n=sum(len(tok.encode(r.text)) for r in recs)
    jprint({"records":len(recs),"shards":len({r.shard_id for r in recs}),"tokens":n,"tokenizer":cfg["tokenizer"]["method"],"seconds":time.perf_counter()-t0})


def runtime_from(a):
    b=load_bundle(a.model,load_source_records=not getattr(a,"no_source_records",False),prewarm=getattr(a,"prewarm",None))
    return MonolithicRuntime(b)


def cmd_inspect(a):
    r=runtime_from(a); jprint(r.health())


def cmd_ask(a):
    r=runtime_from(a); jprint(r.ask(a.question))


def cmd_math(a):
    r=runtime_from(a)
    if a.all:
        out=[]
        for pid in r.programs:
            out.append(r.math_program(pid,physicalize=a.physicalize))
        jprint({"programs":out,"passed":sum(bool(x["result"]["supported"]) for x in out),"total":len(out)})
    else: jprint(r.math_program(a.program,physicalize=a.physicalize))


def cmd_generate(a):
    r=runtime_from(a); jprint(r.generate(a.prompt,question=a.question,max_new=a.max_new,policy=a.policy))


def cmd_bench(a):
    t0=time.perf_counter(); b=load_bundle(a.model,load_source_records=False,prewarm=a.prewarm); load_ms=(time.perf_counter()-t0)*1000
    r=MonolithicRuntime(b); rows=[]
    for pid in list(r.programs)[:a.math_programs]:
        rows.append({"program":pid,**r.math_program(pid,physicalize=False)})
    # Repeat one typed question after warm load to expose response-only latency.
    q="What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?"
    warm=[r.ask(q)["latency_ms"] for _ in range(a.repeats)]
    jprint({"bundle_load_ms":load_ms,"prewarm":a.prewarm,"math":rows,
            "typed_warm_ms":{"samples":warm,"min":min(warm),"mean":sum(warm)/len(warm),"max":max(warm)}})


def cmd_serve(a):
    r=runtime_from(a); cfg=r.bundle.config["serving"]
    transport=a.transport or cfg["transport"]
    if transport=="unix":
        path=a.socket or cfg["unix_socket"]
        print(json.dumps({"serving":"unix","socket":path,"bundle":str(r.bundle.root)}),flush=True)
        serve_unix(r,path)
    elif transport=="http":
        host=a.host or cfg["http_host"]; port=a.port or cfg["http_port"]
        print(json.dumps({"serving":"http","host":host,"port":port,"bundle":str(r.bundle.root)}),flush=True)
        serve_http(r,host,port)
    else: raise ValueError("transport must be unix or http")


def cmd_request(a):
    req=json.loads(a.json)
    if a.transport=="unix":
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); s.connect(a.socket); s.sendall((json.dumps(req)+"\n").encode());
        data=b""
        while not data.endswith(b"\n"): data+=s.recv(65536)
        s.close(); print(data.decode().rstrip())
    else:
        import urllib.request
        body=json.dumps(req).encode(); resp=urllib.request.urlopen(urllib.request.Request(a.url,data=body,headers={"content-type":"application/json"}),timeout=30)
        print(resp.read().decode())


def cmd_fpga_plan(a):
    cfg=load_config(a.config,overrides=a.set); f=cfg["fpga"]; g=cfg["generation"]
    jprint({
      "principle":"keep corpus/hierarchy/proof memory on host; FPGA receives only active state + bounded candidate workset",
      "host_hot_path":["mmap FM/corpus pack","retrieve candidate IDs/support/depth","retrieve proof/hierarchy metadata","batch candidate work"],
      "fpga_hot_path":["W-bit canonical state","candidate delta derivation","three schedule trials","R1/R3 canonicalization","winner metrics/CRC"],
      "configured":{"fabric_width":g["fabric_width"],"candidate_batch":f["candidate_batch"],"transport":f["transport"],"trace_mode":f["trace_mode"]},
      "recommended_buffers":{"rx_candidate_fifo":64,"tx_result_fifo":64,"live_overlay":"BRAM if bounded","long_term_FM":"host RAM/NVMe, never FPGA BRAM"},
      "latency_rule":"persistent host process + mmap bundle + packetize only active candidates; no model reload per request",
      "energy_gate":"semantic parity first; then synchronized ECP5/iCE40 board-power comparison"
    })


def add_model_args(s):
    s.add_argument("--model",default="models/caslo_default"); s.add_argument("--prewarm",choices=["none","metadata","hot"],default=None); s.add_argument("--no-source-records",action="store_true")


def main(argv=None):
    p=argparse.ArgumentParser(prog="caslo.py",description="CASLO monolithic build / reason / serve control plane")
    sub=p.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("build"); s.add_argument("--config",default="configs/monolith.json"); s.add_argument("--set",action="append",default=[]); s.add_argument("--output",default=""); s.set_defaults(fn=cmd_build)
    s=sub.add_parser("ingest"); s.add_argument("--config",default="configs/monolith.json"); s.add_argument("--set",action="append",default=[]); s.set_defaults(fn=cmd_ingest)
    s=sub.add_parser("inspect"); add_model_args(s); s.set_defaults(fn=cmd_inspect)
    s=sub.add_parser("ask"); add_model_args(s); s.add_argument("--question",required=True); s.set_defaults(fn=cmd_ask)
    s=sub.add_parser("math"); add_model_args(s); s.add_argument("--program",default="ticket_bundle_coupon_four_cases"); s.add_argument("--all",action="store_true"); s.add_argument("--physicalize",action="store_true",help="also execute every answer token through the CASLO fabric"); s.set_defaults(fn=cmd_math)
    s=sub.add_parser("generate"); add_model_args(s); s.add_argument("--prompt",required=True); s.add_argument("--question",default=None); s.add_argument("--max-new",type=int,default=None); s.add_argument("--policy",default=None); s.set_defaults(fn=cmd_generate)
    s=sub.add_parser("bench"); add_model_args(s); s.add_argument("--repeats",type=int,default=5); s.add_argument("--math-programs",type=int,default=4); s.set_defaults(fn=cmd_bench)
    s=sub.add_parser("serve"); add_model_args(s); s.add_argument("--transport",choices=["unix","http"],default=None); s.add_argument("--socket",default=None); s.add_argument("--host",default=None); s.add_argument("--port",type=int,default=None); s.set_defaults(fn=cmd_serve)
    s=sub.add_parser("request"); s.add_argument("--transport",choices=["unix","http"],default="unix"); s.add_argument("--socket",default="/tmp/caslo.sock"); s.add_argument("--url",default="http://127.0.0.1:8765"); s.add_argument("--json",required=True); s.set_defaults(fn=cmd_request)
    s=sub.add_parser("fpga-plan"); s.add_argument("--config",default="configs/monolith.json"); s.add_argument("--set",action="append",default=[]); s.set_defaults(fn=cmd_fpga_plan)
    a=p.parse_args(argv); return a.fn(a) or 0

if __name__=="__main__": raise SystemExit(main())
