from __future__ import annotations
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Span:
    kind: str
    start: int
    end: int
    ordinal: int


def build_hierarchy(text: str) -> dict[str,list[Span]]:
    """Deterministic character-span hierarchy used for corpus provenance.

    This is deliberately tokenizer-independent. Sentence segmentation is a minimal deterministic rule, not a linguistic claim.
    """
    paras=[]; sents=[]
    for pi,m in enumerate(re.finditer(r"(?:^|\n\s*\n)(.*?)(?=\n\s*\n|\Z)",text,re.S)):
        a,b=m.span(1)
        if a==b: continue
        paras.append(Span("paragraph",a,b,pi))
        local=text[a:b]
        for sm in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)",local):
            sa,sb=a+sm.start(),a+sm.end()
            if text[sa:sb].strip(): sents.append(Span("sentence",sa,sb,len(sents)))
    return {"sentence":sents,"paragraph":paras,"document":[Span("document",0,len(text),0)]}
