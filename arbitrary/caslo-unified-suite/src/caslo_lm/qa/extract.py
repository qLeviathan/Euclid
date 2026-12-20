from __future__ import annotations

from dataclasses import dataclass
import re

from caslo_lm.memory.semantic_retrieve import _features
from .intent import QuestionIntent

_SENT = re.compile(r"[^.!?\n]+(?:[.!?]+(?:[\"'”’\)\]]*)|$)", re.S)
_CAP = re.compile(r"\b(?:[A-Z][A-Za-z’'-]*)(?:\s+[A-Z][A-Za-z’'-]*)*\b")
_DATE = re.compile(r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|January|February|March|April|May|June|July|August|September|October|November|December)\b(?:\s+\d{1,2}(?:st|nd|rd|th)?)?(?:,?\s+\d{4})?|\b\d{1,2}(?::\d{2})?\s*(?:a\.m\.|p\.m\.|am|pm|ET)?\b|\b(?:19|20)\d{2}\b", re.I)
_NUMBER = re.compile(r"\b\d+(?:-\d+)(?:\s*(?:sessions?|nations?|tokens?|nodes?|roots?|years?|days?|hours?|minutes?))?\b|\b\d{1,3}(?:,\d{3})*(?:\.\d+)?(?:\s*(?:million|billion|trillion|%|percent|tokens?|nodes?|roots?|sessions?|nations?|years?|days?|hours?|minutes?|MiB|GiB|ms|µs))?\b|\b\d+(?:\.\d+)?(?:\s*(?:million|billion|trillion|%|percent|tokens?|nodes?|roots?|sessions?|nations?|years?|days?|hours?|minutes?|MiB|GiB|ms|µs))?\b", re.I)
_REASON = re.compile(r"\b(?:because|due to|owing to)\b\s+([^.;!?]+)", re.I)
_SCHEDULE = re.compile(r"\b(?:low[_→-]?to[_→-]?high|high[_→-]?to[_→-]?low|simultaneous)\b", re.I)
_EVENT_HELD = re.compile(r"\b(?:a|an|the)?\s*([A-Z][A-Za-z'’\-]*(?:\s+[A-Z][A-Za-z'’\-]*){0,4})\s+(?:will\s+be|was|is)\s+(?:held|organized|arranged|scheduled)\b", re.I)
_PROJECT = re.compile(r"([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*(?:\s+for\s+\.?(?:NET|Net|net))?)\s+came\s+out\s+of", re.I)
_LOCATION = re.compile(r"\b(?:in|at|near|from|to|into)\s+([A-Z][A-Za-z’'\-]*(?:\s+[A-Z][A-Za-z’'\-]*){0,4})")


def _sentences(text: str) -> list[str]:
    return [m.group(0).strip() for m in _SENT.finditer(text) if m.group(0).strip()]


def _score_sentence(question: QuestionIntent, sent: str) -> tuple[int, int]:
    sf = _features(sent)
    qterms = set(question.content_terms)
    overlap = qterms & set(sf["content_set"])
    entity_overlap = set(question.entities) & set(sf["entities"])
    score = 10 * len(overlap) + 20 * len(entity_overlap)
    if question.kind == "when" and _DATE.search(sent): score += 30
    if question.kind == "quantity" and _NUMBER.search(sent): score += 25
    if question.kind == "who" and _CAP.search(sent): score += 20
    if question.kind == "why" and _REASON.search(sent): score += 20
    if question.kind == "where" and _LOCATION.search(sent): score += 20
    if question.kind == "schedule" and _SCHEDULE.search(sent): score += 80
    if question.kind == "event" and ("will be held" in sent.lower() or "organized" in sent.lower() or "arranged" in sent.lower()): score += 70
    # Prefer shorter evidence sentences when semantic evidence is tied.
    return score, -len(sent)


def best_sentence(question: QuestionIntent, text: str) -> str:
    ss = _sentences(text)
    if not ss:
        return text.strip()
    return max(ss, key=lambda s: _score_sentence(question, s))


def _question_entity_terms(question: QuestionIntent) -> set[str]:
    out=set()
    for e in question.entities:
        out.update(_features(e)["content"])
    return out


def extract_answer(question: QuestionIntent, evidence_text: str) -> tuple[str, str, int]:
    """Return (answer, mode, type_score) from one retrieved evidence record.

    This is intentionally extractive/deterministic.  It does not synthesize unsupported
    facts; it chooses spans already present in the evidence record.
    """
    sent = best_sentence(question, evidence_text)
    qterms=set(question.content_terms)
    qents=_question_entity_terms(question)

    if question.kind == "schedule":
        # Markdown/bullet evidence may not split cleanly into prose sentences; schedule labels
        # are explicit enough to extract from the whole retrieved record.
        m=_SCHEDULE.search(evidence_text)
        if m:
            return m.group(0).strip(), "schedule-span", 130
    if question.kind == "event":
        m=_EVENT_HELD.search(sent)
        if m:
            return m.group(1).strip(), "event-span", 120
        # fallback: a short noun phrase ending immediately before "will be held"
        m=re.search(r"([^.;!?]{1,80}?)\s+will\s+be\s+held\b",sent,re.I)
        if m:
            phrase=m.group(1).strip(" ,")
            # keep the last few words to avoid dragging sentence context into the answer
            words=phrase.split(); phrase=" ".join(words[-5:])
            return phrase, "event-span", 100
    if question.kind == "when":
        # Search the whole evidence record; abbreviations such as D.C. or Dr. can split
        # simplistic sentence boundaries before the date.
        matches=list(_DATE.finditer(evidence_text))
        if matches:
            # Prefer month/day or year forms over bare one/two-digit numbers.
            def rank(m):
                v=m.group(0); has_month=bool(re.search(r"January|February|March|April|May|June|July|August|September|October|November|December",v,re.I)); has_year=bool(re.search(r"(?:19|20)\d{2}",v)); return (has_month,has_year,len(v),-m.start())
            m=max(matches,key=rank)
            return m.group(0).strip(), "date-span", 100
    if question.kind == "quantity":
        target=evidence_text
        matches=list(_NUMBER.finditer(target))
        if matches:
            qterms=list(question.content_terms)
            qset=set(qterms)
            low=target.lower()
            measurement_vocab={"node","token","root","cycle","rule","position","record","document","sentence","paragraph","nation","session","year","day","hour","minute"}
            primary_target=next((t for t in qterms if t in measurement_vocab),None)
            primary_i=qterms.index(primary_target) if primary_target in qterms else -1
            modifiers=[t for t in qterms[:primary_i] if t not in {"many","much","how"}] if primary_i>=0 else []
            scored=[]
            for m in matches:
                val=m.group(0).strip()
                center=(m.start()+m.end())//2
                proximity=0
                if primary_target:
                    ds=[abs(center-((tm.start()+tm.end())//2)) for tm in re.finditer(re.escape(primary_target),low)]
                    if ds: proximity=max(0,240-min(ds))
                modifier_prox=0
                for mod in modifiers[-2:]:
                    ds=[abs(center-((tm.start()+tm.end())//2)) for tm in re.finditer(re.escape(mod),low)]
                    if ds: modifier_prox += max(0,120-min(ds))
                a=max(0,m.start()-55); b=min(len(target),m.end()+55)
                window=low[a:b]
                label_bonus=0
                direct_bonus=0
                if primary_target:
                    # Direct labels such as "Hierarchy nodes: 279,620" or
                    # "67,108,864 context tokens" are much stronger than a table-wide header.
                    if primary_target in window: label_bonus += 50
                    for mod in modifiers[-2:]:
                        if mod in window: label_bonus += 35
                    before=low[max(0,m.start()-45):m.start()]
                    after=low[m.end():min(len(low),m.end()+45)]
                    phrase_terms=modifiers[-2:]+[primary_target]
                    phrase=r"\s+".join(re.escape(t)+r"s?" for t in phrase_terms if t)
                    if phrase and re.search(r"^\s*"+phrase,after): direct_bonus += 180
                    if phrase and re.search(phrase+r"\s*[:=]?\s*$",before): direct_bonus += 180
                    # Target alone immediately adjacent is still strong.
                    if re.search(r"^\s*"+re.escape(primary_target)+r"s?\b",after): direct_bonus += 90
                    if re.search(re.escape(primary_target)+r"s?\s*[:=]?\s*$",before): direct_bonus += 90
                local=sum(1 for t in qset if t and t in window)
                score=10*proximity+5*modifier_prox+20*label_bonus+20*direct_bonus+local
                scored.append((score,-m.start(),val,label_bonus,direct_bonus,proximity,modifier_prox))
            scored.sort(reverse=True)
            best=scored[0]
            type_score=40 + min(300, best[3]*2 + best[4] + best[5]//3 + best[6]//4)
            # If the requested measurement noun does not occur anywhere in this evidence,
            # keep the candidate weak even when the document is otherwise semantically related.
            if primary_target and primary_target not in low:
                type_score=10
            return best[2], "quantity-span", type_score
    if question.kind == "where":
        m=_LOCATION.search(evidence_text)
        if m:
            return m.group(1).strip(), "location-span", 100
    if question.kind == "project":
        m=_PROJECT.search(evidence_text)
        if m:
            return m.group(1).strip(), "project-span", 120
    if question.kind == "why":
        m=_REASON.search(sent)
        if m:
            phrase=m.group(1).strip(" ,")
            return phrase, "reason-clause", 70
        return sent, "evidence-sentence", 35
    if question.kind == "who":
        entities=[]
        for m in _CAP.finditer(sent):
            e=m.group(0).strip()
            ef=set(_features(e)["content"])
            if not ef:
                continue
            # Names mentioned in the question are still valid answers to questions such as
            # "Who will miss the rest of the season?", but prefer a new named span if one exists.
            entities.append((0 if ef & qents else 1, len(ef), -m.start(), e))
        if entities:
            entities.sort(reverse=True)
            return entities[0][3], "entity-span", 55

    # General what/which questions: return the best supporting sentence.  It is extractive,
    # auditable, and avoids pretending we have a free-form abstractive theorem already.
    return sent, "evidence-sentence", 25
