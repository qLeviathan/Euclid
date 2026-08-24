"""euclid.bench.charts — SVG emitters shared by every report this lab makes.

Colours are passed as CSS custom-property names so a page can define one
palette and every chart inherits it in both themes. No chart owns a colour.
"""
import math
from .harness import fmt_count
from ..algebra.fibonacci import F


def _axis_ticks(lo, hi, n=4):
    step = (hi - lo) / n
    return [lo + step * i for i in range(n + 1)]


def line(series, ylab, xlab="training tokens", ylog=False, W=470, H=250,
         fmt=None):
    """series: [(name, css_var, [(x, y), ...])] with x on a log axis."""
    fmt = fmt or (lambda v: f"{v:,.0f}")
    pl, pr, pt, pb = 52, 16, 14, 30
    xs = [p[0] for _, _, pts in series for p in pts]
    ys = [p[1] for _, _, pts in series for p in pts]
    if not xs:
        return ""
    lx0, lx1 = math.log10(min(xs)), math.log10(max(xs))
    if lx1 - lx0 < .3:
        lx1 = lx0 + .3
    if ylog:
        ly0, ly1 = math.log10(max(min(ys), 1e-9)), math.log10(max(ys))
        if ly1 - ly0 < .3:
            ly1 = ly0 + .3
        span = ly1 - ly0
        ly0 -= .06 * span; ly1 += .10 * span
    else:
        ly0, ly1 = 0, max(ys) * 1.13

    def X(v): return pl + (math.log10(v) - lx0) / (lx1 - lx0) * (W - pl - pr)

    def Y(v):
        t = ((math.log10(max(v, 1e-9)) - ly0) / (ly1 - ly0)) if ylog \
            else ((v - ly0) / (ly1 - ly0))
        return H - pb - t * (H - pt - pb)

    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{ylab}">']
    ticks = ([10 ** i for i in range(int(math.floor(ly0)), int(math.ceil(ly1)) + 1)
              if ly0 <= i <= ly1] if ylog else _axis_ticks(ly0, ly1))
    for t in ticks:
        y = Y(t)
        o.append(f'<line class="gl" x1="{pl}" x2="{W-pr}" y1="{y:.1f}" y2="{y:.1f}"/>')
        o.append(f'<text class="ax" x="{pl-7}" y="{y+3.2:.1f}" text-anchor="end">{fmt(t)}</text>')
    for i in range(int(math.floor(lx0)), int(math.ceil(lx1)) + 1):
        if not (lx0 - .02 <= i <= lx1 + .02):
            continue
        x = X(10 ** i)
        o.append(f'<line class="gl" y1="{pt}" y2="{H-pb}" x1="{x:.1f}" x2="{x:.1f}"/>')
        o.append(f'<text class="ax" x="{x:.1f}" y="{H-pb+14}" text-anchor="middle">{fmt_count(10**i)}</text>')
    o.append(f'<text class="ax" x="{(W-pl)/2+pl:.0f}" y="{H-2}" text-anchor="middle">{xlab}</text>')
    o.append(f'<text class="ax" x="0" y="{pt-4}" text-anchor="start">{ylab}</text>')
    for name, col, pts in series:
        pts = sorted(pts)
        d = " ".join(("M" if i == 0 else "L") + f"{X(x):.1f},{Y(y):.1f}"
                     for i, (x, y) in enumerate(pts))
        o.append(f'<path d="{d}" fill="none" stroke="var(--{col})" stroke-width="2" '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')
        for x, y in pts:
            o.append(f'<circle class="pt hot" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4" '
                     f'fill="var(--panel)" stroke="var(--{col})" stroke-width="2" '
                     f'data-t="{name}&#10;{fmt_count(x)} tokens&#10;{fmt(y)}"/>')
        # Label the series at its last point, on whichever side has room.
        lx, ly = pts[-1]
        px = X(lx)
        near_right = px > pl + .72 * (W - pl - pr)
        ax = px - 7 if near_right else px + 8
        o.append(f'<text class="dl" x="{ax:.1f}" y="{Y(ly)-9:.1f}" '
                 f'text-anchor="{"end" if near_right else "start"}" '
                 f'fill="var(--{col})">{name}</text>')
    o.append("</svg>")
    return "".join(o)


def bars(cats, color="s1", W=470, H=225, fmt=None, mark=()):
    fmt = fmt or (lambda v: f"{v:g}")
    pl, pr, pt, pb = 46, 12, 16, 34
    mx = max(v for _, v in cats) * 1.14
    n = len(cats)
    bw = (W - pl - pr) / n
    o = [f'<svg viewBox="0 0 {W} {H}" role="img">']
    for i in range(5):
        v = mx / 4 * i
        y = H - pb - (v / mx) * (H - pt - pb)
        o.append(f'<line class="gl" x1="{pl}" x2="{W-pr}" y1="{y:.1f}" y2="{y:.1f}"/>')
        o.append(f'<text class="ax" x="{pl-6}" y="{y+3.2:.1f}" text-anchor="end">{fmt(v)}</text>')
    for i, (lab, v) in enumerate(cats):
        h = (v / mx) * (H - pt - pb)
        x = pl + i * bw + bw * .16
        w = bw * .68
        c = "s2" if lab in mark else color
        o.append(f'<rect class="hot" x="{x:.1f}" y="{H-pb-h:.1f}" width="{w:.1f}" '
                 f'height="{h:.1f}" rx="1.5" fill="var(--{c})" data-t="{lab}&#10;{fmt(v)}"/>')
        if n <= 16 or i % 2 == 0:
            o.append(f'<text class="ax" x="{x+w/2:.1f}" y="{H-pb+13}" text-anchor="middle">{lab}</text>')
    o.append("</svg>")
    return "".join(o)


def shell_ruler(marks, W=980, H=250, k0=14, k1=50):
    """Magnitudes placed on the Fibonacci shell axis.

    marks: [(label, shell_index, css_var, 'up'|'down')]. The axis is the
    sequence itself, so the horizontal distance between two labels IS the
    shell gap between the quantities they name."""
    pl, pr, top, base = 30, 30, 58, 150

    def X(k): return pl + (k - k0) / (k1 - k0) * (W - pl - pr)

    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Fibonacci shell axis">']
    o.append(f'<line x1="{pl}" x2="{W-pr}" y1="{base}" y2="{base}" '
             f'stroke="var(--rule)" stroke-width="1.5"/>')
    for k in range(k0, k1 + 1):
        x = X(k); tall = (k % 5 == 0)
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{base}" y2="{base+(9 if tall else 5)}" '
                 f'stroke="var(--{"shellmark" if tall else "rule"})" stroke-width="1"/>')
        if tall:
            o.append(f'<text class="ax" x="{x:.1f}" y="{base+22}" text-anchor="middle">F({k})</text>')
            o.append(f'<text class="ax" x="{x:.1f}" y="{base+33}" text-anchor="middle" '
                     f'opacity=".72">{fmt_count(F(k))}</text>')
    lanes = {}
    for lab, k, col, side in marks:
        x = X(k)
        row = 0
        while lanes.get((row, round(x / 92))) and row < 4:
            row += 1
        lanes[(row, round(x / 92))] = True
        y = top + row * 21 if side == "up" else base + 46 + row * 20
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y+3:.1f}" y2="{base}" '
                 f'stroke="var(--{col})" stroke-width="1.4" opacity=".55"/>')
        o.append(f'<circle cx="{x:.1f}" cy="{base}" r="4" fill="var(--{col})"/>')
        o.append(f'<text class="dl" x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
                 f'fill="var(--{col})" font-size="10.5">{lab}</text>')
    o.append("</svg>")
    return "".join(o)


TIP_SCRIPT = """
(function(){
  var tip=document.getElementById('tip'); if(!tip)return;
  document.addEventListener('mouseover',function(e){
    var t=e.target.closest('[data-t]'); if(!t)return;
    tip.innerHTML=t.getAttribute('data-t').split('\\n').join('<br>');
    tip.style.opacity=1;
  });
  document.addEventListener('mousemove',function(e){
    if(tip.style.opacity!=='1')return;
    var x=e.clientX+14,y=e.clientY+14,r=tip.getBoundingClientRect();
    if(x+r.width>innerWidth-8)x=e.clientX-r.width-14;
    if(y+r.height>innerHeight-8)y=e.clientY-r.height-14;
    tip.style.left=x+'px';tip.style.top=y+'px';
  });
  document.addEventListener('mouseout',function(e){
    if(e.target.closest('[data-t]'))tip.style.opacity=0;
  });
})();
"""


def spark(values, W=120, H=26, color="s1", fill=True, last_dot=True):
    """A trend, small enough to sit inside a table cell. No axes: a sparkline
    answers 'which way and how sharply', and a reader who needs the number
    reads the number beside it."""
    if not values or len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    n = len(values)
    pts = [(2 + i * (W - 4) / (n - 1), H - 3 - (v - lo) / span * (H - 6))
           for i, v in enumerate(values)]
    d = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}"
                 for i, (x, y) in enumerate(pts))
    o = [f'<svg class="spark" viewBox="0 0 {W} {H}" preserveAspectRatio="none" role="img">']
    if fill:
        o.append(f'<path d="{d} L{pts[-1][0]:.1f},{H} L{pts[0][0]:.1f},{H} Z" '
                 f'fill="var(--{color})" opacity=".13"/>')
    o.append(f'<path d="{d}" fill="none" stroke="var(--{color})" stroke-width="1.5" '
             f'stroke-linejoin="round" stroke-linecap="round"/>')
    if last_dot:
        o.append(f'<circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="2.2" '
                 f'fill="var(--{color})"/>')
    o.append("</svg>")
    return "".join(o)


def meter(frac, label="", W=150, H=9, color="s1", marks=()):
    """A filled proportion with optional threshold ticks. Used where a number
    is a fraction of a stated capacity and the reader's question is 'how much
    room is left'."""
    frac = max(0.0, min(1.0, float(frac)))
    o = [f'<svg class="meter" viewBox="0 0 {W} {H}" preserveAspectRatio="none" '
         f'role="img" aria-label="{label}">']
    o.append(f'<rect x="0" y="{H/2-3:.1f}" width="{W}" height="6" rx="3" fill="var(--rule)"/>')
    o.append(f'<rect x="0" y="{H/2-3:.1f}" width="{max(2, frac*W):.1f}" height="6" '
             f'rx="3" fill="var(--{color})"/>')
    for m in marks:
        x = max(1, min(W - 1, m * W))
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{H}" '
                 f'stroke="var(--ink-3)" stroke-width="1"/>')
    o.append("</svg>")
    return "".join(o)
