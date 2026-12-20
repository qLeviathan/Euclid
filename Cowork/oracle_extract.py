"""oracle_extract — pull the numbers out of any lab report, for the oracle.

DEFINITIONS.
  report      an HTML file: a published artifact's page, a saved artifact
              export, or any results page this lab emits.
  tile        a stat block: a label (k), a value (v), an optional note (n).
  table       any <table>: header row + body rows, extracted as lists.
  claim       a sentence in the report containing at least one number and
              one unit-bearing word (%, MHz, tok/s, bits, bytes, cycles,
              top-1, top-8, and the like).
  definition  a <pre> block or a definitions panel — the formal statements.
  ledger      the JSON this tool writes: every tile, table, claim, and
              definition, tagged with the source file and its title.

USAGE
  python3 oracle_extract.py FILE [FILE...] [--out ledger.json] [--grep RX]
  python3 oracle_extract.py DIR            # every *.html under DIR

CROSS-VALIDATION NOTE (the triad discipline, extended to reporting): a
claim in an artifact is testimony, not proof. Where a claim names a board
result, cross-validate it against the board-side ledgers before relying on
it: the ECP5 path (board C — ecpdap-flashed bitstreams, uartcap NDJSON
captures, PnR logs in fpga/colorlight/build*/) and the iCE40 Lattice path
(board D — the frozen byte-LM baseline, Gate 3 evidence in t_time/runs/hw/).
Both parts are on the bench and both keep machine-readable ledgers; --grep
the same quantity in the artifact and in the ledger and require the numbers
to agree. A claim only the page asserts stays labelled testimony.

The extractor is deliberately tolerant: it uses no HTML parser dependency,
treats markup as text with tags stripped, and never invents a value — every
extracted string is a verbatim substring of the source. --grep filters
claims by a regular expression (case-insensitive) so a question like
"what did we measure about Fmax" is one command:
  python3 oracle_extract.py reports/ --grep "fmax|mhz"
"""
import argparse, glob, html, json, os, re, sys

TAG = re.compile(r"<[^>]+>")
WS = re.compile(r"\s+")
UNIT = re.compile(
    r"\d[\d,]*\.?\d*\s*(?:%|MHz|kHz|GHz|tok/s|tokens?/s(?:econd)?|B/tok|"
    r"bytes?|bits?|cycles?|µs|us|ms|ns|s\b|LUT4?s?|shells?|lanes?|"
    r"top-?[18]|hits?|misses?|steps?|prompts?|×|x\b)", re.I)
NUMWORD = re.compile(r"\d")

def txt(s):
    return WS.sub(" ", html.unescape(TAG.sub(" ", s))).strip()

def title_of(doc):
    m = re.search(r"<title[^>]*>(.*?)</title>", doc, re.S | re.I)
    return txt(m.group(1)) if m else ""

def tiles_of(doc):
    out = []
    # label/value/note triads under common class names used across the lab's pages
    pat = re.compile(
        r'class="(?:k|lab|lbl)"[^>]*>(.*?)</div>\s*'
        r'<div class="(?:v|val)"[^>]*>(.*?)</div>\s*'
        r'(?:<div class="(?:n|sh|note|s)"[^>]*>(.*?)</div>)?', re.S)
    for k, v, n in pat.findall(doc):
        out.append(dict(label=txt(k), value=txt(v), note=txt(n or "")))
    return out

def tables_of(doc):
    out = []
    for tb in re.findall(r"<table[^>]*>(.*?)</table>", doc, re.S | re.I):
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S | re.I):
            cells = [txt(c) for c in
                     re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)]
            if any(cells):
                rows.append(cells)
        if len(rows) >= 2:
            out.append(dict(header=rows[0], rows=rows[1:]))
    return out

def pres_of(doc):
    return [txt(p) for p in re.findall(r"<pre[^>]*>(.*?)</pre>", doc, re.S | re.I)
            if txt(p)]

def claims_of(doc):
    body = txt(doc)
    out = []
    for sent in re.split(r"(?<=[.;])\s+", body):
        if 30 <= len(sent) <= 400 and NUMWORD.search(sent) and UNIT.search(sent):
            out.append(sent)
    seen = set(); uniq = []
    for s in out:
        if s not in seen:
            seen.add(s); uniq.append(s)
    return uniq

def extract(path):
    doc = open(path, encoding="utf-8", errors="replace").read()
    # a saved artifact export wraps the page in a frame preamble; the page
    # content begins at its own <title>
    j = doc.rfind("<title>")
    if j > 1000:
        doc = doc[j:]
    return dict(file=os.path.basename(path), title=title_of(doc),
                tiles=tiles_of(doc), tables=tables_of(doc),
                definitions=pres_of(doc), claims=claims_of(doc))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", default=None)
    ap.add_argument("--grep", default=None)
    a = ap.parse_args()
    files = []
    for p in a.paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "**", "*.html"),
                                      recursive=True))
        else:
            files.append(p)
    rx = re.compile(a.grep, re.I) if a.grep else None
    ledger = []
    for f in files:
        try:
            e = extract(f)
        except Exception as ex:
            e = dict(file=os.path.basename(f), error=f"{type(ex).__name__}: {ex}")
        if rx:
            e["claims"] = [c for c in e.get("claims", []) if rx.search(c)]
            e["tables"] = [t for t in e.get("tables", [])
                           if rx.search(json.dumps(t))]
            e["tiles"] = [t for t in e.get("tiles", [])
                          if rx.search(json.dumps(t))]
        ledger.append(e)
        print(f"{e.get('title') or e['file']}: "
              f"{len(e.get('tiles', []))} tiles, {len(e.get('tables', []))} tables, "
              f"{len(e.get('claims', []))} claims, "
              f"{len(e.get('definitions', []))} definition blocks")
        for c in e.get("claims", [])[:1000 if rx else 0]:
            print("   *", c[:180])
    if a.out:
        json.dump(ledger, open(a.out, "w"), indent=1)
        print("wrote", a.out)

if __name__ == "__main__":
    main()
