from __future__ import annotations

from dataclasses import dataclass
import re

from caslo_lm.memory.semantic_retrieve import _features


@dataclass(frozen=True)
class QuestionIntent:
    kind: str
    content_terms: tuple[str, ...]
    entities: tuple[str, ...]
    numbers: tuple[str, ...]
    question_text: str

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "content_terms": list(self.content_terms),
            "entities": list(self.entities),
            "numbers": list(self.numbers),
            "question_text": self.question_text,
        }


def classify_question(text: str) -> QuestionIntent:
    q = text.strip()
    low = q.lower().lstrip()
    if re.match(r"^(who|whom|whose)\b", low):
        kind = "who"
    elif re.match(r"^what\s+(?:fundraiser|event|activity|program|project)\b", low):
        kind = "event"
    elif re.match(r"^which\s+schedule\b", low) or "schedule was selected" in low or "schedule was chosen" in low:
        kind = "schedule"
    elif re.match(r"^what\s+(?:programming\s+)?project\b", low):
        kind = "project"
    elif re.match(r"^(when|what\s+(?:date|year|time))\b", low):
        kind = "when"
    elif re.match(r"^(where)\b", low):
        kind = "where"
    elif re.match(r"^(why)\b", low):
        kind = "why"
    elif re.match(r"^(how\s+(?:many|much|long|old))\b", low):
        kind = "quantity"
    elif re.match(r"^(which)\b", low):
        kind = "which"
    else:
        kind = "what"
    f = _features(q)
    return QuestionIntent(kind, tuple(f["content"]), tuple(sorted(f["entities"])),
                          tuple(sorted(f["numbers"])), q)
