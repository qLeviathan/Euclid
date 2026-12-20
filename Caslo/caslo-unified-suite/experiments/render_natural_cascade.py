from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def timeline_events(cascade: dict) -> list[dict]:
    events = cascade.get('events', [])
    if cascade.get('schedule') == 'simultaneous':
        return [dict(e, display_cycle=e['cycle']) for e in events]
    by_event: dict[int, list[dict]] = {}
    order: list[int] = []
    for e in events:
        eid = int(e['event_id'])
        if eid not in by_event:
            by_event[eid] = []
            order.append(eid)
        by_event[eid].append(e)
    offset = 0
    out: list[dict] = []
    for eid in order:
        group = by_event[eid]
        mx = max(int(e['cycle']) for e in group)
        for e in group:
            out.append(dict(e, display_cycle=offset + int(e['cycle'])))
        offset += mx
    return out


def svg_escape(s: object) -> str:
    return html.escape(str(s), quote=True)


def render_svg(data: dict, out: Path) -> None:
    first = data['generation']['first_step']
    cascades = first['cascade_candidates'][:3]
    lookup = data['target']['lookup']
    context = data['corpus']['context_tokens_before_query']
    prompt = data['target']['prompt_text']
    width, height = 1500, 700
    panel_w, gap, x0, top = 450, 30, 30, 130
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<style>text{font-family:Arial,sans-serif;fill:#222}.title{font-size:27px;font-weight:700}.sub{font-size:15px}.head{font-size:24px;font-weight:700}.small{font-size:14px}.bold{font-weight:700}.grid{stroke:#ccc;stroke-width:1}.edge{stroke:#555;stroke-width:2}.pt{fill:#777;stroke:#333;stroke-width:1}.inj{fill:#222}.win{fill:none;stroke:#222;stroke-width:3}.panel{fill:#fafafa;stroke:#aaa;stroke-width:1.5}</style>']
    parts.append(f'<text x="30" y="38" class="title">CASLO State Cascade — measured first token after {context:,}-token natural-language recall</text>')
    parts.append(f'<text x="30" y="68" class="sub">Prompt: {svg_escape(prompt)}</text>')
    parts.append(f'<text x="30" y="94" class="sub">Source begins at token 0 · recall distance {int(lookup["distance"]):,} lexical tokens · exact 80-token continuation</text>')

    for idx,c in enumerate(cascades):
        x = x0 + idx*(panel_w+gap)
        y = top
        winner = idx == 0
        parts.append(f'<rect x="{x}" y="{y}" width="{panel_w}" height="520" rx="14" class="panel"/>')
        if winner:
            parts.append(f'<rect x="{x}" y="{y}" width="{panel_w}" height="520" rx="14" class="win"/>')
        token = c['token_text']
        parts.append(f'<text x="{x+18}" y="{y+38}" class="head">{svg_escape(repr(token))}</text>')
        parts.append(f'<text x="{x+18}" y="{y+65}" class="small">{svg_escape(c["source"])} · depth {c["context_depth"]} · support {c["support"]}</text>')
        parts.append(f'<text x="{x+18}" y="{y+89}" class="small">schedule {c["schedule"]} · activity {c["activity_proxy"]} · cycles {c["cycles"]} · rules {c["rules"]} · touched {len(c["touched_positions"])}</text>')
        tev = [e for e in timeline_events(c) if e['rule'] != 'COMMIT']
        positions = sorted(set(c['touched_positions']) | set(c['positions']))
        pmin, pmax = min(positions)-1, max(positions)+1
        maxcy = max([e['display_cycle'] for e in tev] + [max(1,c['cycles'])])
        gx0, gx1 = x+30, x+panel_w-30
        gy0, gy1 = y+125, y+405
        def px(p):
            return gx0 + (p-pmin)/(pmax-pmin)*(gx1-gx0)
        def py(cy):
            return gy0 + cy/maxcy*(gy1-gy0)
        # Grid and labels
        for p in range(pmin,pmax+1):
            xx=px(p); parts.append(f'<line x1="{xx:.1f}" y1="{gy0}" x2="{xx:.1f}" y2="{gy1}" class="grid"/>')
            if (p-pmin)%max(1,(pmax-pmin)//8)==0 or p in c['positions']:
                parts.append(f'<text x="{xx:.1f}" y="{gy1+22}" class="small" text-anchor="middle">F{p+2}</text>')
        for cy in range(maxcy+1):
            yy=py(cy); parts.append(f'<line x1="{gx0}" y1="{yy:.1f}" x2="{gx1}" y2="{yy:.1f}" class="grid"/>')
            parts.append(f'<text x="{gx0-8}" y="{yy+5:.1f}" class="small" text-anchor="end">c{cy}</text>')
        for e in tev:
            xx,yy=px(e['position']),py(e['display_cycle'])
            klass='inj' if e['rule']=='INJECT' else 'pt'
            r=7 if e['rule']=='INJECT' else 10
            parts.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="{r}" class="{klass}"/>')
            parts.append(f'<text x="{xx+10:.1f}" y="{yy-9:.1f}" class="small">{e["rule"]}</text>')
            if e['rule'] in ('SPLIT','CARRY'):
                for k in (e.get('aux_a'),e.get('aux_b')):
                    if isinstance(k,int) and pmin <= k <= pmax:
                        kx=px(k); ky=py(min(maxcy,e['display_cycle']+1))
                        parts.append(f'<line x1="{xx:.1f}" y1="{yy+7:.1f}" x2="{kx:.1f}" y2="{ky-7:.1f}" class="edge"/>')
        parts.append(f'<text x="{x+18}" y="{y+470}" class="small">Zeck physical positions: {svg_escape(c["positions"])}</text>')
        if winner:
            parts.append(f'<text x="{x+18}" y="{y+502}" class="bold">WINNER — distant hierarchy continuation</text>')
    parts.append('</svg>')
    out.write_text('\n'.join(parts), encoding='utf-8')


def render_html(data: dict, out: Path) -> None:
    first=data['generation']['first_step']
    D={
      'context': data['corpus']['context_tokens_before_query'],
      'distance': first['retrieval']['hierarchy']['source_distance_at_generation'],
      'prompt': data['target']['prompt_text'],
      'generated': data['generation']['generated_text'],
      'exact': data['generation']['exact_source_continuation'],
      'replay': data['generation']['physical_replay_exact'],
      'hierarchy': data['hierarchy'],
      'path': data['target']['provenance_path'],
      'candidates': first['candidates'],
      'cascades': [dict(c, events=timeline_events(c)) for c in first['cascade_candidates']],
    }
    blob=json.dumps(D,ensure_ascii=False).replace('</','<\\/')
    content=f'''<!doctype html><meta charset="utf-8"><title>CASLO Natural Long-Context Demo</title>
<style>body{{font-family:Inter,system-ui,Arial,sans-serif;margin:0;background:#111;color:#eee}}main{{max-width:1400px;margin:auto;padding:28px}}h1{{font-size:30px}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px}}.metric,.card{{background:#1b1b1b;border:1px solid #333;border-radius:12px;padding:16px}}.value{{font-size:25px;font-weight:700}}.muted{{color:#aaa}}.text{{font-size:18px;line-height:1.55;background:#171717;padding:18px;border-radius:10px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}}button{{background:#eee;color:#111;border:0;border-radius:8px;padding:10px 14px;font-weight:700;cursor:pointer}}svg{{width:100%;height:auto;background:#151515;border-radius:10px}}.winner{{border:2px solid #eee}}code{{color:#ddd}}table{{border-collapse:collapse;width:100%}}td,th{{padding:8px;border-bottom:1px solid #333;text-align:left}}</style><main>
<h1>CASLO Natural Long-Context State Cascade</h1><p class="muted">Measured artifact: automatic document/paragraph/sentence hierarchy + local control candidates + schedule-aware Fibbinary commit.</p>
<div class="metrics" id="metrics"></div><h2>Prompt</h2><div class="text" id="prompt"></div><h2>Generated continuation</h2><div class="text" id="generated"></div>
<h2>Hierarchy provenance</h2><div class="card" id="path"></div><h2>First-token candidate futures</h2><div class="grid" id="candidates"></div>
<h2>Measured cascade</h2><div class="card"><div id="cascadeTitle"></div><svg id="cascade" viewBox="0 0 1200 430" aria-label="Fibonacci cascade"></svg></div>
<script>const D={blob};
const metrics=[['Context',D.context.toLocaleString()+' tokens'],['Recall distance',D.distance.toLocaleString()+' tokens'],['Hierarchy',D.hierarchy.total_nodes.toLocaleString()+' nodes'],['Exact continuation',String(D.exact)],['Physical replay',String(D.replay)]];
document.getElementById('metrics').innerHTML=metrics.map(x=>`<div class="metric"><div class="muted">${{x[0]}}</div><div class="value">${{x[1]}}</div></div>`).join('');
document.getElementById('prompt').textContent=D.prompt;document.getElementById('generated').textContent=D.generated;
document.getElementById('path').innerHTML=D.path.map((n,i)=>`<div>${{i?'↓ ':''}}<b>${{n.kind}}</b> node ${{n.node_id}} · Zeck <code>${{n.address}}</code> · tokens ${{n.start_token}}–${{n.end_token}}</div>`).join('');
const cards=document.getElementById('candidates');D.candidates.forEach((c,i)=>{{const el=document.createElement('div');el.className='card '+(i===0?'winner':'');el.innerHTML=`<div class="value">${{JSON.stringify(c.token_text)}}</div><div>${{c.source}} · depth ${{c.context_depth}} · support ${{c.support}}</div><table><tr><td>activity</td><td>${{c.activity_proxy}}</td></tr><tr><td>cycles</td><td>${{c.cycles}}</td></tr><tr><td>rules</td><td>${{c.rules}}</td></tr><tr><td>touched</td><td>${{c.touched}}</td></tr><tr><td>schedule</td><td>${{c.best_schedule}}</td></tr></table><button type="button">Show cascade</button>`;el.querySelector('button').addEventListener('click',()=>draw(i));cards.appendChild(el)}});
function draw(i){{const c=D.cascades[i];document.getElementById('cascadeTitle').innerHTML=`<h3>${{JSON.stringify(c.token_text)}} — ${{c.source}}</h3><p>${{c.schedule}} · activity ${{c.activity_proxy}} · ${{c.cycles}} cycles · ${{c.rules}} rules · ${{c.touched_positions.length}} touched</p>`;const svg=document.getElementById('cascade');svg.innerHTML='';const NS='http://www.w3.org/2000/svg';const poss=[...new Set([...c.touched_positions,...c.positions])].sort((a,b)=>a-b),pmin=Math.min(...poss)-1,pmax=Math.max(...poss)+1,events=c.events.filter(e=>e.rule!=='COMMIT'),cycles=Math.max(1,...events.map(e=>e.display_cycle)),L=80,R=1140,T=45,B=360;function xy(p,cy){{return [L+(p-pmin)/(pmax-pmin)*(R-L),T+cy/cycles*(B-T)]}}function line(x1,y1,x2,y2,stroke='#333',w=1){{let e=document.createElementNS(NS,'line');Object.entries({{x1,y1,x2,y2,stroke,'stroke-width':w}}).forEach(([k,v])=>e.setAttribute(k,v));svg.appendChild(e)}}function text(x,y,s,anchor='middle'){{let e=document.createElementNS(NS,'text');e.setAttribute('x',x);e.setAttribute('y',y);e.setAttribute('fill','#ddd');e.setAttribute('font-size','14');e.setAttribute('text-anchor',anchor);e.textContent=s;svg.appendChild(e)}}for(let p=pmin;p<=pmax;p++){{let [x]=xy(p,0);line(x,T,x,B);if((p-pmin)%Math.max(1,Math.floor((pmax-pmin)/10))===0||c.positions.includes(p))text(x,B+24,'F'+(p+2))}}for(let cy=0;cy<=cycles;cy++){{let [,y]=xy(pmin,cy);line(L,y,R,y);text(L-14,y+4,'c'+cy,'end')}}events.forEach(e=>{{let [x,y]=xy(e.position,e.display_cycle),circle=document.createElementNS(NS,'circle');circle.setAttribute('cx',x);circle.setAttribute('cy',y);circle.setAttribute('r',e.rule==='INJECT'?7:10);circle.setAttribute('fill',e.rule==='INJECT'?'#eee':'#888');svg.appendChild(circle);text(x+12,y-9,e.rule,'start');if(e.rule==='SPLIT'||e.rule==='CARRY'){{[e.aux_a,e.aux_b].forEach(k=>{{if(Number.isInteger(k)&&k>=pmin&&k<=pmax){{let [kx,ky]=xy(k,Math.min(cycles,e.display_cycle+1));line(x,y+8,kx,ky-8,'#aaa',2)}}}})}}}})}}draw(0);
</script></main>'''
    out.write_text(content,encoding='utf-8')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('result_json')
    ap.add_argument('--svg',default='docs/CASLO_STATE_CASCADE.svg')
    ap.add_argument('--html',default='artifacts/CASLO_NATURAL_DEMO.html')
    args=ap.parse_args()
    data=json.loads(Path(args.result_json).read_text(encoding='utf-8'))
    svg=Path(args.svg); svg.parent.mkdir(parents=True,exist_ok=True); render_svg(data,svg)
    ht=Path(args.html); ht.parent.mkdir(parents=True,exist_ok=True); render_html(data,ht)
    print(json.dumps({'svg':str(svg),'html':str(ht),'context':data['corpus']['context_tokens_before_query']},indent=2))

if __name__=='__main__': main()
