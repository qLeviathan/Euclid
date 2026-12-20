from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Iterable

from caslo_live.canonicalizer import Canonicalizer
from caslo_live.zeckendorf import encode, decode, bitstring
from caslo_lm.algebra.state import LanguageObject, Coordinates
from caslo_lm.algebra.fold import fold_ordered
from caslo_lm.generation.interact import interact_candidate

from .model import CASLOQuestionAnswerer, Evidence

_NUM = re.compile(r"\d{1,3}(?:,\d{3})*(?:\.\d+)?")
_COMPARE = re.compile(
    r"^\s*which\s+(?:number|quantity|figure)\s+is\s+larger\s*:\s*(.+?)\s+or\s+(.+?)\s*,?\s+and\s+by\s+how\s+many\??\s*$",
    re.I,
)


def _parse_int(text: str) -> int:
    m = _NUM.search(text.replace("$", ""))
    if not m:
        raise ValueError(f"no integer quantity in {text!r}")
    return int(float(m.group(0).replace(",", "")))


def _quantity_object(value: int, structural_id: int, order: int) -> LanguageObject:
    return LanguageObject(
        kind="quantity",
        symbol_id=int(value),
        coordinates=Coordinates(address=encode(int(value)), n=0, d=1, order=order, level=0, cycle=0),
        structural_id=int(structural_id),
        metadata={"value": int(value)},
    )


def _clean_subject(x: str) -> str:
    s=x.strip().strip("?.!,")
    s=re.sub(r"^(?:the\s+)?(?:number\s+of\s+)?", "", s, flags=re.I)
    return s


@dataclass(frozen=True)
class RecursiveQuantityLeaf:
    subject: str
    subquestion: str
    answer_span: str
    value: int
    state_bits: str
    evidence: tuple[dict, ...]

    def to_dict(self) -> dict:
        return {
            "subject": self.subject,
            "subquestion": self.subquestion,
            "answer_span": self.answer_span,
            "value": self.value,
            "state_bits": self.state_bits,
            "evidence": list(self.evidence),
        }


@dataclass(frozen=True)
class RecursiveWalkStep:
    depth: int
    before_value: int
    after_value: int
    before_bits: str
    after_bits: str
    difference_before_value: int
    difference_after_value: int
    difference_before_bits: str
    difference_after_bits: str
    cycles: int
    rules: int
    touched: int
    difference_cycles: int
    difference_rules: int
    difference_touched: int

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class RecursiveQAResult:
    question: str
    supported: bool
    answer: str
    operation: str
    leaves: list[RecursiveQuantityLeaf] = field(default_factory=list)
    ordered_fold: dict = field(default_factory=dict)
    difference_walk: list[RecursiveWalkStep] = field(default_factory=list)
    difference_summary: dict = field(default_factory=dict)
    answer_recursion: list[dict] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "supported": self.supported,
            "answer": self.answer,
            "operation": self.operation,
            "reason": self.reason,
            "leaves": [x.to_dict() for x in self.leaves],
            "ordered_fold": dict(self.ordered_fold),
            "difference_walk": [x.to_dict() for x in self.difference_walk],
            "difference_summary": dict(self.difference_summary),
            "answer_recursion": list(self.answer_recursion),
        }


class RecursiveStateAnswerer:
    """Construct new answers from multiple evidence leaves using recursive bit-state dynamics.

    This is deliberately small and inspectable.  Current proven operation:
      compare(A,B) -> identify larger quantity -> recursively walk the smaller Zeckendorf
      state by F2 unit perturbations until it reaches the larger state -> use the number of
      recursive state transitions as the exact difference -> render a novel grounded answer.

    The answer text itself is then committed recursively token-by-token into a fresh
    Fibonacci fabric.  The resulting recursive commit is differential-checked against the
    same schedule-aware candidate transition primitive used elsewhere in CASLO.
    """

    def __init__(self, qa: CASLOQuestionAnswerer, *, width: int = 2048, temporal_base: int = 32):
        self.qa=qa
        self.width=int(width)
        self.temporal_base=int(temporal_base)

    def _quantity_leaf(self, subject: str) -> RecursiveQuantityLeaf:
        subq=f"How many {subject.strip().rstrip('?')}?"
        r=self.qa.ask(subq,top_k=6,physicalize=False)
        if not r.supported:
            raise LookupError(f"unsupported subquestion: {subq}: {r.reason}")
        val=_parse_int(r.answer)
        return RecursiveQuantityLeaf(
            subject=_clean_subject(subject),
            subquestion=subq,
            answer_span=r.answer,
            value=val,
            state_bits=bitstring(encode(val)),
            evidence=tuple(e.to_dict() for e in r.evidence[:3]),
        )

    def _ordered_relation_fold(self, a: RecursiveQuantityLeaf, b: RecursiveQuantityLeaf) -> dict:
        # Structural IDs include the branch/order role so equal numeric values remain distinct leaves.
        left=_quantity_object(a.value, 2*a.value+1, 0)
        right=_quantity_object(b.value, 2*b.value+2, 1)
        fr=fold_ordered(left,right,n=0,d=1,order=0,width=min(self.width,256))
        return {
            "law":"FoldOrdered(quantity_A, quantity_B)",
            "left_bits":a.state_bits,
            "right_bits":b.state_bits,
            "semantic_structural_id":fr.object.structural_id,
            "semantic_address_bits":bitstring(fr.object.address),
            "physical_fold_bits":bitstring(fr.physical_state),
            "cycles":fr.cycles,"rules":fr.rules,"touched":fr.touched,
            "trace_events":len(fr.trace),
        }

    def _recursive_unit_walk(self, small: int, large: int) -> list[RecursiveWalkStep]:
        if small < 0 or large < small:
            raise ValueError("walk requires 0 <= small <= large")
        c=Canonicalizer(max(64,min(self.width,512)))
        c.load(encode(small))
        diff=Canonicalizer(max(64,min(self.width,512)))
        diff.load(encode(0))
        out: list[RecursiveWalkStep]=[]
        target=int(large)

        def rec(depth: int) -> None:
            now=decode(c.snapshot())
            if now == target:
                return
            if now > target:
                raise AssertionError("recursive walk overshot target")
            before=c.snapshot(); dbefore=diff.snapshot()
            r=c.inject(0,1)  # one F2 = one integer unit in comparison state
            dr=diff.inject(0,1)  # same recursive event accumulates the explicit difference state
            after=c.snapshot(); dafter=diff.snapshot()
            out.append(RecursiveWalkStep(
                depth=depth,
                before_value=now,
                after_value=decode(after),
                before_bits=bitstring(before),
                after_bits=bitstring(after),
                difference_before_value=decode(dbefore),
                difference_after_value=decode(dafter),
                difference_before_bits=bitstring(dbefore),
                difference_after_bits=bitstring(dafter),
                cycles=r.cycles,
                rules=r.rules,
                touched=len(r.touched),
                difference_cycles=dr.cycles,
                difference_rules=dr.rules,
                difference_touched=len(dr.touched),
            ))
            rec(depth+1)

        rec(0)
        if decode(c.snapshot()) != target:
            raise AssertionError("recursive bit walk failed to reach target")
        if decode(diff.snapshot()) != target-small:
            raise AssertionError("recursive difference accumulator is incorrect")
        return out

    def _recursive_commit_answer(self, text: str) -> list[dict]:
        ids=self.qa.tokenizer.encode(text,add_new=True)
        c=Canonicalizer(self.width)
        out=[]

        def commit_group(tok: int, schedule: str):
            positions=[self.temporal_base+i for i,b in enumerate(encode(tok+1)) if b]
            groups=[positions] if schedule=="simultaneous" else [[p] for p in sorted(positions,reverse=(schedule=="high_to_low"))]
            rules=cycles=0; touched=set()
            for g in groups:
                r=c.inject_positions(g) if len(g)>1 else c.inject(g[0],1)
                rules += r.rules; cycles += r.cycles; touched.update(r.touched)
            return rules,cycles,len(touched)

        def rec(i: int) -> None:
            if i >= len(ids): return
            tok=int(ids[i]); before=c.snapshot()
            interaction=interact_candidate(before,tok,1,i+1,self.width,self.temporal_base)
            rules,cycles,touched=commit_group(tok,interaction.best_schedule)
            out.append({
                "depth":i,
                "token_id":tok,
                "token_text":self.qa.tokenizer.piece(tok),
                "schedule":interaction.best_schedule,
                "before_bits":bitstring(before),
                "after_bits":bitstring(c.snapshot()),
                "activity_proxy":interaction.activity_proxy,
                "cycles":cycles,"rules":rules,"touched":touched,
            })
            rec(i+1)

        rec(0)
        return out

    def ask(self, question: str) -> RecursiveQAResult:
        m=_COMPARE.match(question)
        if not m:
            return RecursiveQAResult(question,False,"Not supported by recursive QA grammar.","unsupported",reason="current recursive theorem accepts 'Which quantity is larger: A or B, and by how many?'")
        try:
            a=self._quantity_leaf(m.group(1))
            b=self._quantity_leaf(m.group(2))
        except (LookupError,ValueError) as e:
            return RecursiveQAResult(question,False,"Not supported by indexed data.","compare_quantities",reason=str(e))
        fold=self._ordered_relation_fold(a,b)
        if a.value >= b.value:
            large,small=a,b
        else:
            large,small=b,a
        walk=self._recursive_unit_walk(small.value,large.value)
        diff_value=walk[-1].difference_after_value if walk else 0
        if diff_value != large.value-small.value or len(walk) != diff_value:
            raise AssertionError("recursive difference state disagrees with arithmetic relation")

        # Independent confluence control: inject the whole difference as one transient F2 multiplicity.
        batch=Canonicalizer(max(64,min(self.width,512)))
        batch.load(encode(small.value))
        batch_result=batch.inject(0,diff_value) if diff_value else None
        batch_bits=bitstring(batch.snapshot())
        if batch.snapshot() != encode(large.value):
            raise AssertionError("batched delta and recursive unit walk disagree on semantic landing")
        difference_summary={
            "small":small.value,"large":large.value,"difference":diff_value,
            "small_bits":small.state_bits,"large_bits":large.state_bits,
            "difference_bits":bitstring(encode(diff_value)),
            "recursive_steps":len(walk),
            "recursive_compare_cycles":sum(x.cycles for x in walk),
            "recursive_compare_rules":sum(x.rules for x in walk),
            "recursive_compare_touched":sum(x.touched for x in walk),
            "recursive_accumulator_cycles":sum(x.difference_cycles for x in walk),
            "recursive_accumulator_rules":sum(x.difference_rules for x in walk),
            "recursive_accumulator_touched":sum(x.difference_touched for x in walk),
            "batch_final_bits":batch_bits,
            "batch_cycles":batch_result.cycles if batch_result else 0,
            "batch_rules":batch_result.rules if batch_result else 0,
            "batch_touched":len(batch_result.touched) if batch_result else 0,
            "semantic_landing_equal":batch.snapshot()==encode(large.value),
        }
        # Novel answer: this sentence does not need to occur in any evidence record.
        answer=f"{large.subject.capitalize()} is larger: {large.value:,} versus {small.value:,}, a difference of {diff_value:,}."
        answer_rec=self._recursive_commit_answer(answer)
        return RecursiveQAResult(question,True,answer,"compare_quantities",[a,b],fold,walk,difference_summary,answer_rec,
                                 reason="constructed from two independently retrieved quantities; difference is an explicit recursive F2 accumulator and equals the batch-delta landing")
