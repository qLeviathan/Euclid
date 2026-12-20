"""build_three_answers — render the 100-prompt x 3-basis reader + dataset.

Inputs (all already-committed ledgers):
  cowork/results/free_run_1m/{summary.json, trace.ndjson.gz}   euclid basis
  suite results/free_run_m2.json + free_run_m2.ndjson.gz       suite frozen
  suite results/free_run_m2x.json + free_run_m2x.ndjson.gz     suite expanded
Outputs:
  /tmp/mw/out/three_answers.html   (published artifact page)
  /tmp/mw/out/three_answers.json   (text + metrics dataset; token ids live
                                    in the committed traces)
"""
import gzip, html, json, os, sys

sys.path.insert(0, "/tmp/mw")
from euclid.corpus import tokenizer as tok

CW = "/tmp/mw/cowork/results"
SU = "/tmp/suite2/caslo-unified-suite/results"
OUT = "/tmp/mw/out"
N = 100


def load_gens(trace_path):
    runs = {}
    for line in gzip.open(trace_path, "rt"):
        r = json.loads(line)
        if "prompt" in r:
            runs[r["run"]] = dict(prompt=r["prompt"], gen=[])
        elif "y" in r:
            runs[r["run"]]["gen"].append(r["y"])
    return runs


e_sum = json.load(open(os.path.join(CW, "free_run_1m", "summary.json")))
s_sum = json.load(open(os.path.join(SU, "free_run_m2.json")))
x_sum = json.load(open(os.path.join(SU, "free_run_m2x.json")))
e_gen = load_gens(os.path.join(CW, "free_run_1m", "trace.ndjson.gz"))
s_gen = load_gens(os.path.join(SU, "free_run_m2.ndjson.gz"))
x_gen = load_gens(os.path.join(SU, "free_run_m2x.ndjson.gz"))

ARMS = [
    dict(key="euclid", name="Live-first (euclid)", cls="a-e",
         note="live overlay consulted first; count desc, smallest id; "
              "reference 1M frozen",
         summ=e_sum, gens=e_gen),
    dict(key="frozen", name="Suite · frozen ladder", cls="a-s",
         note="no live tier; physical-activity tie-break; reference 1M "
              "frozen (dict ladder)",
         summ=s_sum, gens=s_gen),
    dict(key="expanded", name="Suite · expanded pack", cls="a-x",
         note="no live tier; physical-activity tie-break; reference 32M "
              "frozen (FM corpus pack, disjoint tape)",
         summ=x_sum, gens=x_gen),
]


def row_metrics(summ, p):
    r = summ["runs"][p]
    m = dict(loop=r.get("loop_period", 0), onset=r.get("onset"),
             distinct=r.get("distinct_ratio"))
    m["nov_t"] = r.get("novelty_training", r.get("novel8"))
    m["nov_p"] = r.get("novelty_prompt")
    m["phys"] = r.get("phys_decided")
    return m


def agg_card(a):
    s = a["summ"]
    loops = s.get("looping_runs", 0)
    nov_t = s.get("novelty_training_mean", s.get("novel8_mean"))
    nov_p = s.get("novelty_prompt_mean")
    return dict(
        loops=loops, n=s.get("prompts", 100),
        nov_t=nov_t, nov_p=nov_p,
        distinct=s.get("distinct_ratio_mean"),
        ref=s.get("train_tokens", s.get("reference_tokens")),
        phys=s.get("phys_decided_total"))


def clean(t):
    """gpt2 byte-BPE can cut a multibyte character at a slice boundary,
    decoding to U+FFFD; publish rejects it. Mark the cut visibly."""
    t = t.replace("�", "□")
    return "".join(c for c in t if c == "\n" or c == "\t" or ord(c) >= 32)


def esc(t):
    return html.escape(clean(t), quote=False)


dataset = []
entries_html = []
chips_html = []
for p in range(N):
    prompt_ids = e_gen[p]["prompt"]
    assert prompt_ids == s_gen[p]["prompt"] == x_gen[p]["prompt"], p
    ptxt = tok.decode(prompt_ids)
    row = dict(p=p, prompt=clean(ptxt), answers={})
    blocks = []
    loop_flags = []
    for a in ARMS:
        gen = a["gens"][p]["gen"]
        m = row_metrics(a["summ"], p)
        txt = tok.decode(gen)
        row["answers"][a["key"]] = dict(text=clean(txt), **m)
        loop_flags.append(m["loop"] > 0)
        stats = [f"loop <b>{m['loop'] or '–'}</b>",
                 f"onset <b>{m['onset'] if m['onset'] is not None else '–'}</b>",
                 f"nov·train <b>{m['nov_t']:.2f}</b>"]
        if m["nov_p"] is not None:
            stats.append(f"nov·prompt <b>{m['nov_p']:.2f}</b>")
        stats.append(f"distinct <b>{m['distinct']:.2f}</b>")
        if m["phys"] is not None:
            stats.append(f"phys-decided <b>{m['phys']}</b>")
        loopcls = " looped" if m["loop"] > 0 else ""
        blocks.append(
            f'<div class="ans {a["cls"]}{loopcls}">'
            f'<div class="ans-head"><span class="dot"></span>'
            f'<span class="ans-name">{a["name"]}</span>'
            f'<span class="chips">{" · ".join(stats)}</span></div>'
            f'<div class="text">{esc(txt)}</div></div>')
    entries_html.append(
        f'<article class="entry" id="p{p}">'
        f'<div class="entry-head"><span class="pnum">{p:03d}</span>'
        f'<span class="src">corpus offset {5_000_000 + p * 256:,} · 64 tokens</span></div>'
        f'<div class="prompt"><div class="plabel">prompt</div>'
        f'<div class="text">{esc(ptxt)}</div></div>'
        + "".join(blocks) + "</article>")
    cls = "chip" + ("".join(
        f" l{i}" for i, f in enumerate(loop_flags) if f) or " clean")
    chips_html.append(f'<a class="{cls}" href="#p{p}">{p}</a>')
    dataset.append(row)

cards = []
for a in ARMS:
    c = agg_card(a)
    nov_p = f"{c['nov_p']:.3f}" if c["nov_p"] is not None else "—"
    phys = (f'<div class="kv"><span>ties phys-decided</span>'
            f'<b>{c["phys"]}</b></div>') if c["phys"] is not None else ""
    cards.append(f"""
<div class="card {a['cls']}">
 <div class="card-name"><span class="dot"></span>{a['name']}</div>
 <div class="card-note">{a['note']}</div>
 <div class="kv"><span>looping runs</span><b>{c['loops']} / {c['n']}</b></div>
 <div class="kv"><span>novelty vs reference</span><b>{c['nov_t']:.3f}</b></div>
 <div class="kv"><span>novelty vs prompt</span><b>{nov_p}</b></div>
 <div class="kv"><span>distinct ratio</span><b>{c['distinct']:.3f}</b></div>
 <div class="kv"><span>reference tokens</span><b>{c['ref']:,}</b></div>{phys}
</div>""")

page = """<title>The Three Answers</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:wght@500;600&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Serif:ital@0;1&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root{
 --bg:#F6F7F5; --panel:#FDFDFC; --ink:#1C2422; --mut:#5C6763; --line:#D9DED9;
 --e:#C05B2E; --s:#20756A; --x:#3F62B0; --well:#EFF1EE; --loop:#B23A2A;
}
:root:not([data-theme="light"]){}
@media (prefers-color-scheme: dark){
 :root:not([data-theme="light"]){
  --bg:#151A19; --panel:#1C2221; --ink:#E8ECE9; --mut:#93A09B; --line:#2E3735;
  --e:#E08B5C; --s:#4FB3A5; --x:#7C9BE0; --well:#202725; --loop:#E0705C;
 }
}
:root[data-theme="dark"]{
 --bg:#151A19; --panel:#1C2221; --ink:#E8ECE9; --mut:#93A09B; --line:#2E3735;
 --e:#E08B5C; --s:#4FB3A5; --x:#7C9BE0; --well:#202725; --loop:#E0705C;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
 font:16px/1.55 "IBM Plex Sans",system-ui,sans-serif}
.wrap{max-width:60rem;margin:0 auto;padding:2.5rem 1.25rem 5rem}
header h1{font:600 2.4rem/1.15 Spectral,Georgia,serif;margin:0 0 .4rem;
 text-wrap:balance}
header .sub{color:var(--mut);max-width:44rem}
.mono{font-family:"IBM Plex Mono",monospace}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(16rem,1fr));
 gap:1rem;margin:2rem 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:6px;
 padding:1rem 1.1rem}
.card-name{font:600 1.05rem/1.3 "IBM Plex Sans",sans-serif;
 display:flex;align-items:center;gap:.5rem}
.card-note{color:var(--mut);font-size:.82rem;margin:.3rem 0 .8rem;
 min-height:3.2em}
.kv{display:flex;justify-content:space-between;font-size:.9rem;
 padding:.22rem 0;border-top:1px dashed var(--line)}
.kv b{font-family:"IBM Plex Mono",monospace;font-weight:500;
 font-variant-numeric:tabular-nums}
.dot{width:.65rem;height:.65rem;border-radius:50%;display:inline-block}
.a-e .dot{background:var(--e)} .a-s .dot{background:var(--s)}
.a-x .dot{background:var(--x)}
.legend{color:var(--mut);font-size:.85rem;margin:.4rem 0 1rem}
.grid{display:flex;flex-wrap:wrap;gap:.3rem;margin:0 0 2.5rem}
.chip{font:500 .72rem/1 "IBM Plex Mono",monospace;text-decoration:none;
 color:var(--ink);border:1px solid var(--line);border-radius:3px;
 padding:.32rem .42rem;background:var(--panel);
 font-variant-numeric:tabular-nums}
.chip.l0{border-color:var(--e);box-shadow:inset 0 -3px 0 var(--e)}
.chip.l1{box-shadow:inset 0 -3px 0 var(--s)}
.chip.l2{box-shadow:inset 0 -3px 0 var(--x)}
.chip.l0.l1{box-shadow:inset 0 -3px 0 var(--e),inset 0 -6px 0 var(--s)}
.chip:focus-visible,a:focus-visible{outline:2px solid var(--x);outline-offset:2px}
.entry{background:var(--panel);border:1px solid var(--line);border-radius:6px;
 margin:0 0 1.6rem;padding:1.1rem 1.2rem}
.entry-head{display:flex;justify-content:space-between;align-items:baseline;
 margin-bottom:.7rem}
.pnum{font:600 1.3rem/1 Spectral,Georgia,serif}
.src{color:var(--mut);font-size:.78rem;font-family:"IBM Plex Mono",monospace}
.plabel{font:600 .68rem/1 "IBM Plex Sans",sans-serif;letter-spacing:.09em;
 text-transform:uppercase;color:var(--mut);margin-bottom:.35rem}
.prompt{margin-bottom:1rem}
.text{font-family:"IBM Plex Serif",Georgia,serif;font-size:.92rem;
 line-height:1.6;white-space:pre-wrap;overflow-wrap:anywhere;
 background:var(--well);border-radius:4px;padding:.7rem .85rem;
 max-height:15rem;overflow-y:auto}
.ans{border-left:3px solid var(--line);padding-left:.9rem;margin:.9rem 0}
.a-e{border-left-color:var(--e)} .a-s{border-left-color:var(--s)}
.a-x{border-left-color:var(--x)}
.ans-head{display:flex;flex-wrap:wrap;align-items:baseline;gap:.5rem;
 margin-bottom:.4rem}
.ans-name{font-weight:600;font-size:.9rem;display:flex;align-items:center;
 gap:.45rem}
.ans .dot{width:.5rem;height:.5rem}
.chips{color:var(--mut);font-size:.76rem;font-family:"IBM Plex Mono",monospace;
 font-variant-numeric:tabular-nums}
.chips b{color:var(--ink);font-weight:500}
.looped .chips b:first-child{color:var(--loop)}
footer{color:var(--mut);font-size:.8rem;border-top:1px solid var(--line);
 padding-top:1rem;margin-top:3rem}
@media (prefers-reduced-motion: no-preference){html{scroll-behavior:smooth}}
</style>
<div class="wrap">
<header>
<h1>The Three Answers</h1>
<p class="sub">The same 100 held-out prompts (corpus offsets 5,000,000&thinsp;+&thinsp;256<i>p</i>, 64 tokens), each answered three times for 256 tokens by a different serving basis. Two frozen controls, one expanded reference. Every run is deterministic and fully traced; token ids live in the committed trace ledgers.</p>
</header>
<div class="cards">""" + "".join(cards) + """</div>
<p class="legend">Index — an underline marks a looping run in that basis (amber&nbsp;=&nbsp;live-first, teal&nbsp;=&nbsp;frozen ladder, indigo&nbsp;=&nbsp;expanded pack):</p>
<div class="grid">""" + "".join(chips_html) + """</div>
""" + "".join(entries_html) + """
<footer>□ marks a token slice cutting a multibyte character (gpt2 byte-BPE). Corpus: slice800m.bits, sha256-anchored nested prefix of store10bt/corpus.bits (gpt2&nbsp;u16). References: euclid &amp; ladder arms [0,&thinsp;1M) frozen; expanded arm FM pack over [6M,&thinsp;38M), disjoint from every prompt. Ledgers: Cowork/results/free_run_1m/, suite results/free_run_m2.json, free_run_m2x.json.</footer>
</div>"""

os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, "three_answers.html"), "w").write(page)
json.dump(dict(
    protocol="100 prompts x 3 bases x 256 tokens; deterministic; "
             "token ids in committed traces",
    bases={a["key"]: a["note"] for a in ARMS},
    prompts=dataset),
    open(os.path.join(OUT, "three_answers.json"), "w"), indent=1)
print("html", os.path.getsize(os.path.join(OUT, "three_answers.html")),
      "json", os.path.getsize(os.path.join(OUT, "three_answers.json")))
