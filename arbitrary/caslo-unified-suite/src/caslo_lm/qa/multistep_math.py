from __future__ import annotations

from dataclasses import dataclass, field
import re

from caslo_lm.reasoning import RecursiveMathEngine, MathValue
from .typed_relations import recursive_relation_state
from .typed_reasoner import RecursiveTypedRelationAnswerer

_NUM = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")


def parse_int_quantity(text: str) -> int:
    m = _NUM.search(str(text).replace("$", ""))
    if not m:
        raise ValueError(f"no integer quantity in {text!r}")
    raw = m.group(0).replace(",", "")
    if "." in raw:
        # Decision paths stay integral. Decimal leaves must be exact integral decimals.
        x = float(raw)
        if int(x) != x:
            raise ValueError(f"non-integral quantity {text!r} not admitted by integer math engine")
        return int(x)
    return int(raw)


@dataclass
class MultiStepMathResult:
    program_id: str
    question: str
    supported: bool
    answer: str
    leaves: list[dict] = field(default_factory=list)
    proof_state: dict = field(default_factory=dict)
    math: dict = field(default_factory=dict)
    answer_recursion: list[dict] = field(default_factory=list)
    reason: str = ""

    def to_dict(self): return self.__dict__.copy()


class MultiStepMathReasoner:
    def __init__(self, graph, tokenizer, *, width: int = 256, temporal_base: int = 8,
                 max_steps: int = 4096, transition_mode: str = "zeck_chunk"):
        self.graph = graph
        self.tokenizer = tokenizer
        self.width = int(width)
        self.temporal_base = int(temporal_base)
        self.engine = RecursiveMathEngine(width=max(128, self.width), max_steps=max_steps, transition_mode=transition_mode)
        self._committer = RecursiveTypedRelationAnswerer([], width=max(128, self.width), temporal_base=self.temporal_base,
                                                         graph=graph, tokenizer=tokenizer)

    def _leaf(self, spec: dict):
        if "value" in spec:
            val=int(spec["value"]); z=__import__('caslo_live.zeckendorf', fromlist=['bitstring','encode'])
            leaf=MathValue(str(spec["id"]),val,z.bitstring(z.encode(val)),str(spec.get("unit","scalar")),
                           {"literal":True,"source":"program"})
            return [], leaf
        rows = self.graph.find(subject=spec["subject"], predicate=spec["predicate"])
        if not rows:
            raise LookupError(f"missing quantity relation {spec['subject']} --{spec['predicate']}--> ?")
        aggregate = spec.get("aggregate")
        if aggregate == "count_unique_objects":
            val = len({r.object for r in rows})
            used = rows
            provenance = {"aggregate":"count_unique_objects", "subject":spec["subject"], "predicate":spec["predicate"],
                          "objects":sorted({r.object for r in rows}), "relation_ids":[int(r.relation_id) for r in rows]}
        elif aggregate == "count_relations":
            val = len(rows); used = rows
            provenance = {"aggregate":"count_relations", "subject":spec["subject"], "predicate":spec["predicate"],
                          "relation_ids":[int(r.relation_id) for r in rows]}
        else:
            rel = rows[0]; val = parse_int_quantity(rel.object); used = [rel]
            provenance = {"relation_id": int(rel.relation_id), "subject": rel.subject, "predicate": rel.predicate,
                          "object": rel.object, "record_id": rel.record_id, "shard_id": rel.shard_id, "evidence": rel.evidence}
        z = __import__('caslo_live.zeckendorf', fromlist=['bitstring','encode'])
        leaf = MathValue(str(spec["id"]), val, z.bitstring(z.encode(val)), str(spec.get("unit", "count")), provenance)
        return used, leaf

    def run(self, program: dict, *, physicalize: bool=True) -> MultiStepMathResult:
        try:
            rels=[]; leaves={}
            for spec in program.get("leaves", []):
                leaf_rels, leaf = self._leaf(spec); rels.extend(leaf_rels); leaves[leaf.name] = leaf
            proof, _ = recursive_relation_state(rels, width=max(128, self.width), temporal_base=max(8, self.temporal_base))
            math = self.engine.run(program, leaves)
            vals = {k: int(v.value) for k, v in math.values.items()}
            vals["result"] = int(math.output.value)
            answer = str(program.get("answer_template", "{result}")).format(**vals)
            rec = self._committer._answer_commit(answer) if physicalize else []
            return MultiStepMathResult(str(program.get("id", "math-program")), str(program.get("question", "")), True, answer,
                                       [r.to_dict() for r in rels], proof, math.to_dict(), rec,
                                       "typed quantity leaves -> recursive integer state program -> recursively committed answer")
        except (LookupError, ValueError, RuntimeError, OverflowError) as exc:
            return MultiStepMathResult(str(program.get("id", "math-program")), str(program.get("question", "")), False,
                                       "Not supported by indexed data.", reason=str(exc))
