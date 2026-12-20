from __future__ import annotations

import json
from pathlib import Path
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from caslo_lm.qa.typed_reasoner import RecursiveTypedRelationAnswerer
from caslo_lm.qa.model import CASLOQuestionAnswerer
from .bundle import LoadedBundle


class MonolithicRuntime:
    """Persistent loaded CASLO model.

    Compile once, mmap once, then keep this object alive. Request latency excludes corpus
    indexing/relation extraction by construction.
    """
    def __init__(self, bundle: LoadedBundle):
        self.bundle=bundle
        g=bundle.config["generation"]
        self.typed=RecursiveTypedRelationAnswerer([],width=max(128,int(g["fabric_width"])),temporal_base=int(g["temporal_base"]),
                                                  graph=bundle.relations,tokenizer=bundle.pack.tokenizer)
        self.math=bundle.make_math_reasoner()
        self._qa=None
        self._lock=threading.RLock()
        self.programs={}
        pp=bundle.root/"reasoning_programs.json"
        if pp.exists():
            raw=json.loads(pp.read_text(encoding="utf-8")); self.programs={str(x["id"]):x for x in raw.get("programs",[])}

    def health(self):
        return {"ok":True,"bundle":self.bundle.stats(),"programs":len(self.programs)}

    def ask(self, question: str) -> dict:
        t0=time.perf_counter()
        with self._lock:
            r=self.typed.ask(question, physicalize=False)
            if r.supported:
                out={"mode":"typed_recursive","result":r.to_dict()}
            elif self.bundle.records:
                if self._qa is None:
                    g=self.bundle.config["generation"]
                    self._qa=CASLOQuestionAnswerer(self.bundle.records,width=max(128,int(g["fabric_width"])),temporal_base=int(g["temporal_base"]))
                q=self._qa.ask(question)
                out={"mode":"evidence_extract","result":q.to_dict()}
            else:
                out={"mode":"unsupported","result":r.to_dict()}
        out["latency_ms"]=(time.perf_counter()-t0)*1000.0
        return out

    def math_program(self, program_id: str, *, physicalize: bool=False) -> dict:
        t0=time.perf_counter()
        spec=self.programs.get(str(program_id))
        if spec is None: raise KeyError(f"unknown program {program_id!r}")
        with self._lock: r=self.math.run(spec, physicalize=physicalize)
        return {"mode":"recursive_math","result":r.to_dict(),"latency_ms":(time.perf_counter()-t0)*1000.0}

    def generate(self, prompt: str, *, question: str|None=None, max_new: int|None=None, policy: str|None=None) -> dict:
        t0=time.perf_counter(); cfg=self.bundle.config
        # Generator state is per request; compiled memory is shared/mmap.
        model=self.bundle.make_generator(load_structure=bool(self.bundle.records))
        run=model.run(prompt,max_new=int(max_new or cfg["generation"]["max_new_tokens"]),
                      policy=policy or cfg["generation"]["policy"],reasoning_question=question)
        return {"mode":"three_domain_generation","result":run.to_dict(),"latency_ms":(time.perf_counter()-t0)*1000.0}

    def dispatch(self, request: dict) -> dict:
        op=request.get("op")
        if op in {"health","stats"}: return self.health()
        if op=="ask": return self.ask(str(request.get("question", "")))
        if op=="math": return self.math_program(str(request["program_id"]), physicalize=bool(request.get("physicalize",False)))
        if op=="generate": return self.generate(str(request.get("prompt","")),question=request.get("question"),
                                                  max_new=request.get("max_new"),policy=request.get("policy"))
        raise ValueError(f"unknown op {op!r}")


class _UnixHandler(socketserver.StreamRequestHandler):
    runtime: MonolithicRuntime
    def handle(self):
        for line in self.rfile:
            try:
                req=json.loads(line); out=self.runtime.dispatch(req); row={"ok":True,"response":out}
            except Exception as exc:
                row={"ok":False,"error":f"{type(exc).__name__}: {exc}"}
            self.wfile.write((json.dumps(row,ensure_ascii=False)+"\n").encode("utf-8")); self.wfile.flush()


def serve_unix(runtime: MonolithicRuntime, path: str):
    p=Path(path)
    if p.exists(): p.unlink()
    handler=type("CASLOUnixHandler",(_UnixHandler,),{"runtime":runtime})
    with socketserver.ThreadingUnixStreamServer(str(p),handler) as srv:
        srv.daemon_threads=True; srv.serve_forever()


def serve_http(runtime: MonolithicRuntime, host: str, port: int):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                n=int(self.headers.get("content-length","0")); req=json.loads(self.rfile.read(n) or b"{}")
                out={"ok":True,"response":runtime.dispatch(req)}; code=200
            except Exception as exc:
                out={"ok":False,"error":f"{type(exc).__name__}: {exc}"}; code=400
            body=json.dumps(out,ensure_ascii=False).encode("utf-8")
            self.send_response(code); self.send_header("content-type","application/json"); self.send_header("content-length",str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            body=json.dumps(runtime.health(),ensure_ascii=False).encode("utf-8"); self.send_response(200); self.send_header("content-type","application/json"); self.send_header("content-length",str(len(body))); self.end_headers(); self.wfile.write(body)
        def log_message(self,*args): pass
    with ThreadingHTTPServer((host,int(port)),Handler) as srv: srv.serve_forever()
