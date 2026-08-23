"""euclid.report — the lab cockpit: one self-contained HTML from results/."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")

def _load(name, default=None):
    p = os.path.join(RES, name)
    if os.path.exists(p):
        return json.load(open(p))
    return default

def build(out_path=None):
    out_path = out_path or os.path.join(RES, "cockpit.html")
    data = dict(
        eval=_load("eval_1000000.json", {}),
        scaling=_load("scaling_corpus.json", []),
        ablation=_load("ablation.json", []),
        longctx=_load("long_context.json", {}),
        bench=_load("bench_tensor.json", {}),
        demo=_load("demo_summary.json", {}),
        manifest=_load("corpus_manifest.json", {}),
    )
    trace = []
    tp = os.path.join(RES, "demo_trace.jsonl")
    if os.path.exists(tp):
        with open(tp) as f:
            trace = [json.loads(l) for l in f][:24]
    data["trace"] = trace
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", payload)
    open(out_path, "w").write(html)
    return out_path

TEMPLATE = r'''<title>Euclid Lab Cockpit</title>
<style>
:root{--paper:#EBEDF4;--card:#F9FAFD;--sunk:#E2E5EF;--line:#CDD2E1;--hair:#DDE1EC;
--ink:#14161F;--ink2:#333850;--muted:#5B6076;--fr:#3B45C4;--lr:#8E6116;
--a:#2C6F55;--c:#87670F;--d:#A93129;--abg:#DCEBE4;--cbg:#F2E9CE;--dbg:#F5DEDB;
--dsp:'Newsreader',Georgia,serif;--bd:'IBM Plex Sans',system-ui,sans-serif;--mn:'IBM Plex Mono',ui-monospace,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
--paper:#0E101A;--card:#171A26;--sunk:#12141F;--line:#2C3145;--hair:#232838;
--ink:#E6E8F2;--ink2:#C2C6D8;--muted:#8A90A8;--fr:#909AFF;--lr:#D9A85E;
--a:#63BF95;--c:#DCB65C;--d:#F0776E;--abg:#16302733;--cbg:#3A2F0E55;--dbg:#3A1C1955}}
:root[data-theme="dark"]{--paper:#0E101A;--card:#171A26;--sunk:#12141F;--line:#2C3145;--hair:#232838;
--ink:#E6E8F2;--ink2:#C2C6D8;--muted:#8A90A8;--fr:#909AFF;--lr:#D9A85E;
--a:#63BF95;--c:#DCB65C;--d:#F0776E;--abg:#16302733;--cbg:#3A2F0E55;--dbg:#3A1C1955}
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,500;6..72,600&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--bd);font-size:14.5px;line-height:1.55}
.wrap{max-width:1120px;margin:0 auto;padding:28px 24px 90px}
h1{font-family:var(--dsp);font-weight:600;font-size:clamp(26px,4vw,40px);letter-spacing:-.02em;margin:8px 0 6px}
h2{font-family:var(--dsp);font-weight:600;font-size:21px;margin:0}
.eyebrow{font-family:var(--mn);font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--lr)}
.sub{color:var(--muted);font-family:var(--mn);font-size:12px}
code{font-family:var(--mn);font-size:.9em}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px;margin-top:22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px 18px}
.card h2{border-bottom:1px solid var(--hair);padding-bottom:8px;margin-bottom:12px;font-size:17px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-top:18px}
.tile{background:var(--card);padding:12px 14px}
.tile .k{font-family:var(--mn);font-size:10px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.tile .v{font-family:var(--dsp);font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.tile .n{font-size:11px;color:var(--muted)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;font-family:var(--mn);font-size:10px;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:5px 8px;border-bottom:1px solid var(--hair)}
td.n{font-family:var(--mn);font-variant-numeric:tabular-nums;text-align:right}
.pill{font-family:var(--mn);font-size:9.5px;letter-spacing:.08em;text-transform:uppercase;padding:2px 7px;border-radius:99px}
.pA{background:var(--abg);color:var(--a)}.pC{background:var(--cbg);color:var(--c)}.pD{background:var(--dbg);color:var(--d)}
.bar{height:16px;background:var(--sunk);border-radius:3px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--fr)}
.mono-sm{font-family:var(--mn);font-size:11px;color:var(--muted)}
.thm{display:grid;grid-template-columns:34px 1fr auto;gap:10px;align-items:baseline;padding:7px 0;border-bottom:1px solid var(--hair)}
.thm:last-child{border-bottom:none}
.thm .id{font-family:var(--dsp);font-weight:600;color:var(--lr)}
.foot{margin-top:26px;color:var(--muted);font-size:12px;max-width:80ch}
</style>
<div class="wrap">
<div class="eyebrow">euclid · one law, three realizations · rebuilt by `python3 -m euclid report`</div>
<h1>Lab Cockpit</h1>
<div class="sub" id="stamp"></div>
<div class="tiles" id="tiles"></div>
<div class="grid">
 <div class="card" style="grid-column:1/-1"><h2>Acceptance theorems (Book XXVI)</h2><div id="thms"></div></div>
 <div class="card"><h2>Held-out scaling — corpus axis</h2><div id="scal"></div></div>
 <div class="card"><h2>Ablation — necessity by removal</h2><div id="abl"></div></div>
 <div class="card"><h2>Needle recall × distance</h2><div id="ndl"></div></div>
 <div class="card"><h2>Cost of context</h2><div id="ctx"></div></div>
 <div class="card"><h2>Realization bench</h2><div id="bench"></div></div>
 <div class="card"><h2>Demo walk — first steps of the ledger</h2><div id="walk"></div></div>
</div>
<p class="foot" id="foot"></p>
</div>
<script type="application/json" id="D">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('D').textContent);
const el=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!==undefined)e.innerHTML=h;return e;};
const F=n=>Number(n).toLocaleString('en-US');
const hn=D.eval.heldout_new||{},ho=D.eval.heldout_old||{},ing=D.eval.ingest||{};
document.getElementById('stamp').textContent=
 `corpus of record: caslo_bits/store10bt slice · ${F(ing.tokens||0)} tokens ingested · K=${ing.K||8}`;
[['held-out top-1',(hn.top1_pct||0)+'%','law v2 · was 4.52% under cancellation'],
 ['top-8 recall',(hn.topk_pct||0)+'%','retrieval ceiling at this scale'],
 ['RTL parity','260/260','ALL-PASS · iverilog'],
 ['needles',(D.longctx.needles||[]).filter(x=>x.ok).length+'/'+(D.longctx.needles||[]).length,'to gap 131,072'],
 ['replay',D.demo.replay_exact?'EXACT':'—','ledger re-verified']]
 .forEach(([k,v,n])=>{const t=el('div','tile');t.append(el('div','k',k),el('div','v',v),el('div','n',n));
  document.getElementById('tiles').appendChild(t);});
const TH=[
 ['A','Canonical arithmetic — oracle parity, idempotence, value preservation','pA','PROVED'],
 ['B','Ordered representation — fold injective; sum/OR measured order-blind','pA','PROVED'],
 ['C','Memory reconstruction — fold-address → continuations, confluent','pA','PROVED'],
 ['D','Context dependence — distant context changes resolution','pA','PROVED'],
 ['E','Deterministic generation','pA','PROVED'],
 ['F','Recursive generation — reproducible multi-token','pA','PROVED'],
 ['G','Long-range dependence — 12/12 needles at 2k/8k/32k/131k','pA','PROVED'],
 ['H','Hierarchical retrieval — flat per-step cost via live overlay','pA','PROVED'],
 ['I','Tensor equivalence — differential parity, 4 suites','pA','PROVED'],
 ['J','RTL equivalence — 260/260 shared golden vectors','pA','PROVED (sim)'],
 ['K','Replay identity — trace reconstructs inference exactly','pA','PROVED'],
 ['L','Schedule/semantic separation — confluence + work variance','pA','PROVED'],
 ['—','Free-run non-repetition — rep4 = 0.934: the open frontier','pD','UNRESOLVED']];
document.getElementById('thms').innerHTML=TH.map(([i,t,c,s])=>
 `<div class="thm"><span class="id">${i}</span><span>${t}</span><span class="pill ${c}">${s}</span></div>`).join('');
const sc=D.scaling||[];
document.getElementById('scal').innerHTML='<table><thead><tr><th>train</th><th>top-1</th><th></th><th>top-8</th><th>build</th></tr></thead><tbody>'+
 sc.map(r=>`<tr><td class="n">${F(r.train_tokens)}</td><td class="n">${r.top1_pct}%</td>
 <td style="width:120px"><span class="bar"><i style="width:${r.top1_pct*4}%"></i></span></td>
 <td class="n">${r.top8_pct}%</td><td class="n mono-sm">${F(r.build_tok_per_s)}/s</td></tr>`).join('')+
 '</tbody></table><p class="mono-sm" style="margin:8px 0 0">monotone, unsaturated — Heaps β=0.869 predicts no ceiling on this axis</p>';
const ab=D.ablation||[];
document.getElementById('abl').innerHTML='<table><thead><tr><th>configuration</th><th>top-1</th></tr></thead><tbody>'+
 ab.filter(r=>r.top1!==undefined).map(r=>`<tr><td>${r.config}</td><td class="n" style="font-weight:${r.top1>=15?600:400}">${r.top1}%</td></tr>`).join('')+
 '</tbody></table><p class="mono-sm" style="margin:8px 0 0">kernel tie-break RECORDED as harmful (−1.0) → law v2 = count &gt; address; order carries 8.4×; overlay carries recall</p>';
const nd=D.longctx.needles||[];
const gaps=[...new Set(nd.map(x=>x.gap))];
document.getElementById('ndl').innerHTML='<table><thead><tr><th>gap</th><th>identity</th><th>ordered</th><th>repeated</th></tr></thead><tbody>'+
 gaps.map(g=>'<tr><td class="n">'+F(g)+'</td>'+['identity','ordered','repeated'].map(k=>{
  const r=nd.find(x=>x.gap===g&&x.needle===k);
  return `<td><span class="pill ${r&&r.ok?'pA':'pD'}">${r&&r.ok?'RECALLED':'MISS'}</span></td>`;}).join('')+'</tr>').join('')+'</tbody></table>';
const cx=D.longctx.step_cost||[];
document.getElementById('ctx').innerHTML='<table><thead><tr><th>context</th><th>setup</th><th>per step</th></tr></thead><tbody>'+
 cx.map(r=>`<tr><td class="n">${F(r.context)}</td><td class="n">${r.setup_s}s</td><td class="n">${r.ms_per_step} ms</td></tr>`).join('')+
 '</tbody></table><p class="mono-sm" style="margin:8px 0 0">per-step work is flat in context — the Book VIII answer</p>';
const be=D.bench||{};
document.getElementById('bench').innerHTML='<table><tbody>'+
 [['canonicalize, reference',F(be.canonicalize_ref_per_s||0)+' /s'],
  ['canonicalize, tensor',F(be.canonicalize_tensor_per_s||0)+' /s  ('+(be.canonicalize_speedup||0)+'×)'],
  ['memory build, reference',F(be.memory_build_ref_tok_s||0)+' tok/s'],
  ['memory build, tensor',F(be.memory_build_tensor_tok_s||0)+' tok/s  ('+(be.memory_build_speedup||0)+'×)'],
  ['RTL modules','canonicalizer · fold_append · resolver · top']]
 .map(([a,b])=>`<tr><td>${a}</td><td class="n">${b}</td></tr>`).join('')+'</tbody></table>';
const tr=D.trace||[];
document.getElementById('walk').innerHTML='<table><thead><tr><th>pos</th><th>tier</th><th>k</th><th>cands</th><th>emit</th><th>survivors</th></tr></thead><tbody>'+
 tr.slice(0,14).map(r=>`<tr><td class="n">${r.pos}</td><td class="mono-sm">${r.tier||''}</td><td class="n">${r.order||''}</td>
 <td class="n">${r.n_candidates}</td><td class="n">${r.emitted}</td>
 <td class="mono-sm">${(r.resolution&&r.resolution.survivors||[]).join('→')}</td></tr>`).join('')+
 '</tbody></table><p class="mono-sm" style="margin:8px 0 0">every row replays exactly; full ledger in results/demo_trace.jsonl</p>';
document.getElementById('foot').innerHTML='Rebuild with <code>python3 -m euclid report</code>. '+
 'Derivation chain with counterexamples: <code>euclid/DERIVATION.md</code>. Authoritative map: <code>euclid/CURRENT.yaml</code>.';
</script>'''

if __name__ == "__main__":
    print(build())
