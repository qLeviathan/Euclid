"""euclid.corpus.hierarchy — language objects above the token (Books III, V).

Sentence and paragraph boundaries are detected on the DECODED token surface
(deterministic string tests), so hierarchy is a pure function of the id
sequence. Each object carries its fold address; Proposition 5 (composition of
levels) is tested by refolding.
"""
from ..corpus import tokenizer as tok
from ..algebra.fold import fold_ordered

_SENT_CACHE = {}
def _ends_sentence(t: int) -> bool:
    v = _SENT_CACHE.get(t)
    if v is None:
        s = tok.decode([t])
        v = any(c in s for c in ".!?")
        _SENT_CACHE[t] = v
    return v

_PARA_CACHE = {}
def _ends_paragraph(t: int) -> bool:
    v = _PARA_CACHE.get(t)
    if v is None:
        v = "\n\n" in tok.decode([t])
        _PARA_CACHE[t] = v
    return v

def segment(ids):
    """ids -> list of paragraphs, each a list of sentences, each a list of ids."""
    paras, sents, cur = [], [], []
    for t in ids:
        cur.append(t)
        if _ends_sentence(t):
            sents.append(cur); cur = []
        if _ends_paragraph(t):
            if cur:
                sents.append(cur); cur = []
            if sents:
                paras.append(sents); sents = []
    if cur:
        sents.append(cur)
    if sents:
        paras.append(sents)
    return paras

def object_addresses(ids):
    """Fold address per level. The document address is the fold of the whole
    id sequence; sentence/paragraph addresses fold their own spans."""
    tree = segment(ids)
    out = dict(document=fold_ordered(ids), paragraphs=[], sentences=[])
    for p in tree:
        ptoks = [t for s in p for t in s]
        out["paragraphs"].append(fold_ordered(ptoks))
        for s in p:
            out["sentences"].append(fold_ordered(s))
    return out
