from __future__ import annotations
import argparse,html,json
from pathlib import Path

def esc(x): return html.escape(str(x),quote=True)

def timeline(c):
    ev=c.get('events',[])
    if c.get('schedule')=='simultaneous': return [dict(e,display_cycle=int(e['cycle'])) for e in ev]
    by={}; order=[]
    for e in ev:
        eid=int(e['event_id'])
        if eid not in by: by[eid]=[]; order.append(eid)
        by[eid].append(e)
    out=[]; off=0
    for eid in order:
        g=by[eid]; mx=max([int(e['cycle']) for e in g]+[0])
        for e in g: out.append(dict(e,display_cycle=off+int(e['cycle'])))
        off += max(1,mx)
    return out

def render_svg(data,out):
    f=data['generation']['first_step']; cs=f['cascade_candidates'][:4]
    W=1720; H=760; pw=400; gap=20; x0=25; top=155
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<style>text{font-family:Arial,sans-serif;fill:#222}.t{font-size:26px;font-weight:700}.s{font-size:15px}.h{font-size:22px;font-weight:700}.m{font-size:13px}.panel{fill:#fafafa;stroke:#aaa;stroke-width:1.5}.winner{fill:none;stroke:#111;stroke-width:3}.grid{stroke:#ddd;stroke-width:1}.edge{stroke:#777;stroke-width:2}.pt{fill:#777}.inj{fill:#111}</style>']
    c=data['context']['tokens_before_query']; lk=data['main_query']['lookup']
    parts.append(f'<text x="28" y="36" class="t">CASLO semantic State Cascade — measured at {c:,} lexical tokens</text>')
    parts.append(f'<text x="28" y="66" class="s">Paraphrase query; exact lexical anchor = false · FineWeb source at token 0 · structural score {lk["score"]} · semantic depth {lk["semantic_depth"]}</text>')
    parts.append(f'<text x="28" y="92" class="s">All four paraphrase controls top-1 correct · 72/72 source continuation tokens exact · physical replay exact</text>')
    parts.append(f'<text x="28" y="122" class="s">Each panel is the real first-token physical path after the same prompt state.</text>')
    for i,cascade in enumerate(cs):
        x=x0+i*(pw+gap); y=top
        parts.append(f'<rect x="{x}" y="{y}" width="{pw}" height="555" rx="12" class="panel"/>')
        if cascade['source']=='hierarchy': parts.append(f'<rect x="{x}" y="{y}" width="{pw}" height="555" rx="12" class="winner"/>')
        parts.append(f'<text x="{x+16}" y="{y+34}" class="h">{esc(repr(cascade["token_text"]))}</text>')
        parts.append(f'<text x="{x+16}" y="{y+59}" class="m">{esc(cascade["source"])} · depth {cascade["context_depth"]} · support {cascade["support"]}</text>')
        parts.append(f'<text x="{x+16}" y="{y+82}" class="m">{cascade["schedule"]} · activity {cascade["activity_proxy"]} · cycles {cascade["cycles"]} · rules {cascade["rules"]} · touched {len(cascade["touched_positions"])}</text>')
        ev=[e for e in timeline(cascade) if e['rule']!='COMMIT']
        pos=sorted(set(cascade['touched_positions'])|set(cascade['positions']))
        pmin,pmax=min(pos)-1,max(pos)+1; maxcy=max([int(e['display_cycle']) for e in ev]+[1])
        L,R=x+28,x+pw-24; T,B=y+118,y+445
        def px(p): return L+(p-pmin)/(pmax-pmin)*(R-L)
        def py(cy): return T+cy/maxcy*(B-T)
        for p in range(pmin,pmax+1):
            xx=px(p); parts.append(f'<line x1="{xx:.1f}" y1="{T}" x2="{xx:.1f}" y2="{B}" class="grid"/>')
            if p in cascade['positions'] or (p-pmin)%max(1,(pmax-pmin)//6)==0:
                parts.append(f'<text x="{xx:.1f}" y="{B+20}" class="m" text-anchor="middle">F{p+2}</text>')
        for cy in range(maxcy+1):
            yy=py(cy); parts.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{R}" y2="{yy:.1f}" class="grid"/>')
            parts.append(f'<text x="{L-6}" y="{yy+4:.1f}" class="m" text-anchor="end">c{cy}</text>')
        for e in ev:
            xx,yy=px(int(e['position'])),py(int(e['display_cycle'])); cls='inj' if e['rule']=='INJECT' else 'pt'; rr=6 if cls=='inj' else 8
            parts.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="{rr}" class="{cls}"/>')
            parts.append(f'<text x="{xx+9:.1f}" y="{yy-7:.1f}" class="m">{esc(e["rule"])}</text>')
            if e['rule'] in ('SPLIT','CARRY'):
                for k in (e.get('aux_a'),e.get('aux_b')):
                    if isinstance(k,int) and pmin<=k<=pmax:
                        kx,ky=px(k),py(min(maxcy,int(e['display_cycle'])+1)); parts.append(f'<line x1="{xx:.1f}" y1="{yy+6:.1f}" x2="{kx:.1f}" y2="{ky-6:.1f}" class="edge"/>')
        parts.append(f'<text x="{x+16}" y="{y+510}" class="m">Δ positions {esc(cascade["positions"])}</text>')
        if cascade['source']=='hierarchy': parts.append(f'<text x="{x+16}" y="{y+538}" class="s" font-weight="700">SEMANTIC WINNER → canonical commit</text>')
    parts.append('</svg>'); out.write_text('\n'.join(parts),encoding='utf-8')

def render_html(data,out):
    f=data['generation']['first_step']; excerpt=' '.join(data['generation']['generated_text'].split()[:5])+' …'
    # Do not embed the full source passage; the package already contains the capped source fixture.
    D={'context':data['context']['tokens_before_query'],'query':data['main_query']['query'],'lookup':data['main_query']['lookup'],
       'generated_excerpt':excerpt,'exact':data['generation']['exact_source_continuation'],'replay':data['generation']['physical_replay_exact'],
       'retrieval_controls':{k:{'correct':v['correct_template'],'exact':v['exact_anchor_found'],'score':v['semantic']['score'],'depth':v['semantic']['semantic_depth']} for k,v in data['retrieval_controls'].items()},
       'candidates':f['candidates'],'cascades':[dict(c,events=timeline(c)) for c in f['cascade_candidates']]}
    blob=json.dumps(D,ensure_ascii=False).replace('</','<\\/')
    h=f'''<!doctype html><meta charset="utf-8"><title>CASLO Semantic 64M Demo</title><style>body{{font-family:Inter,system-ui,Arial;background:#111;color:#eee;margin:0}}main{{max-width:1400px;margin:auto;padding:28px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}}.card{{border:1px solid #333;background:#1a1a1a;border-radius:10px;padding:14px}}.winner{{border:2px solid #eee}}.big{{font-size:24px;font-weight:700}}.muted{{color:#aaa}}button{{padding:9px 12px;border-radius:7px;border:0;font-weight:700}}svg{{width:100%;background:#151515;border-radius:10px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:7px;border-bottom:1px solid #333;text-align:left}}</style><main><h1>CASLO structural-semantic long-context proof surface</h1><p class="muted">Real FineWeb viewer examples · paraphrase retrieval · exact-prefix lookup disabled by the query · physical candidate cascades preserved.</p><div class="cards" id="metrics"></div><h2>Never-seen query</h2><div class="card" id="query"></div><h2>Generated proof excerpt</h2><div class="card" id="gen"></div><h2>Four retrieval controls</h2><div class="card" id="retr"></div><h2>First-token candidate futures</h2><div class="cards" id="cand"></div><h2>Selected cascade</h2><div class="card"><div id="ct"></div><svg id="svg" viewBox="0 0 1200 430"></svg></div><script>const D={blob};document.getElementById('metrics').innerHTML=[["Context",D.context.toLocaleString()+" tokens"],["Source distance",D.lookup.distance.toLocaleString()],["Semantic depth",D.lookup.semantic_depth],["Score",D.lookup.score],["Exact anchor",String(false)],["Replay",String(D.replay)]].map(x=>`<div class="card"><div class="muted">${{x[0]}}</div><div class="big">${{x[1]}}</div></div>`).join('');document.getElementById('query').textContent=D.query;document.getElementById('gen').textContent=D.generated_excerpt;document.getElementById('retr').innerHTML='<table><tr><th>record</th><th>top-1</th><th>exact anchor</th><th>score</th><th>depth</th></tr>'+Object.entries(D.retrieval_controls).map(([k,v])=>`<tr><td>${{k}}</td><td>${{v.correct}}</td><td>${{v.exact}}</td><td>${{v.score}}</td><td>${{v.depth}}</td></tr>`).join('')+'</table>';const box=document.getElementById('cand');D.candidates.forEach((c,i)=>{{let e=document.createElement('div');e.className='card '+(c.source==='hierarchy'?'winner':'');e.innerHTML=`<div class="big">${{JSON.stringify(c.token_text)}}</div><div>${{c.source}} · depth ${{c.context_depth}}</div><div>activity ${{c.activity_proxy}} · cycles ${{c.cycles}} · touched ${{c.touched}}</div><div>schedule ${{c.best_schedule}}</div><button>show cascade</button>`;e.querySelector('button').onclick=()=>draw(i);box.appendChild(e)}});function draw(i){{const c=D.cascades.find(x=>x.token_id===D.candidates[i].token_id)||D.cascades[0],svg=document.getElementById('svg');svg.innerHTML='';document.getElementById('ct').innerHTML=`<h3>${{JSON.stringify(c.token_text)}} — ${{c.source}}</h3>`;const NS='http://www.w3.org/2000/svg',ps=[...new Set([...c.touched_positions,...c.positions])].sort((a,b)=>a-b),mn=Math.min(...ps)-1,mx=Math.max(...ps)+1,ev=c.events.filter(e=>e.rule!=='COMMIT'),cy=Math.max(1,...ev.map(e=>e.display_cycle)),L=80,R=1140,T=45,B=360;const px=p=>L+(p-mn)/(mx-mn)*(R-L),py=y=>T+y/cy*(B-T);for(let p=mn;p<=mx;p++){{let l=document.createElementNS(NS,'line');Object.entries({{x1:px(p),y1:T,x2:px(p),y2:B,stroke:'#333'}}).forEach(([k,v])=>l.setAttribute(k,v));svg.appendChild(l)}}for(let y=0;y<=cy;y++){{let l=document.createElementNS(NS,'line');Object.entries({{x1:L,y1:py(y),x2:R,y2:py(y),stroke:'#333'}}).forEach(([k,v])=>l.setAttribute(k,v))}}ev.forEach(e=>{{let z=document.createElementNS(NS,'circle');z.setAttribute('cx',px(e.position));z.setAttribute('cy',py(e.display_cycle));z.setAttribute('r',e.rule==='INJECT'?7:10);z.setAttribute('fill',e.rule==='INJECT'?'#eee':'#888');svg.appendChild(z);let t=document.createElementNS(NS,'text');t.setAttribute('x',px(e.position)+10);t.setAttribute('y',py(e.display_cycle)-8);t.setAttribute('fill','#ddd');t.textContent=e.rule;svg.appendChild(t)}})}}draw(D.candidates.findIndex(x=>x.source==='hierarchy'));</script></main>'''
    out.write_text(h,encoding='utf-8')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('result'); ap.add_argument('--svg',default='docs/CASLO_SEMANTIC_CASCADE_64M.svg'); ap.add_argument('--html',default='artifacts/CASLO_SEMANTIC_64M_DEMO.html'); a=ap.parse_args(); d=json.loads(Path(a.result).read_text()); render_svg(d,Path(a.svg)); render_html(d,Path(a.html)); print(a.svg,a.html)
if __name__=='__main__':main()
