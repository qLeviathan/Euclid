from __future__ import annotations

"""Replayable multi-step integer reasoning through CASLO state transitions.

The engine intentionally separates planning from realization.  A program is a DAG of typed
quantity leaves and integer operations.  Every intermediate value has a canonical
Zeckendorf state, and addition/difference/multiplication are realized as explicit sequences
of legal positive Fibonacci perturbations.  No floating point is used.
"""

from dataclasses import dataclass, field
from typing import Any, Iterable

from caslo_live.canonicalizer import Canonicalizer
from caslo_live.zeckendorf import encode, decode, bitstring


@dataclass(frozen=True)
class MathValue:
    name: str
    value: int
    bits: str
    unit: str = "scalar"
    provenance: dict = field(default_factory=dict)

    def to_dict(self):
        return {"name": self.name, "value": int(self.value), "bits": self.bits, "unit": self.unit, "provenance": dict(self.provenance)}


@dataclass
class MathStep:
    step_id: str
    op: str
    inputs: list[MathValue]
    output: MathValue
    transitions: list[dict] = field(default_factory=list)
    note: str = ""

    def to_dict(self):
        return {
            "step_id": self.step_id,
            "op": self.op,
            "inputs": [x.to_dict() for x in self.inputs],
            "output": self.output.to_dict(),
            "transitions": list(self.transitions),
            "note": self.note,
        }


@dataclass
class MathProgramResult:
    program_id: str
    values: dict[str, MathValue]
    steps: list[MathStep]
    output_name: str

    @property
    def output(self) -> MathValue:
        return self.values[self.output_name]

    def to_dict(self):
        return {
            "program_id": self.program_id,
            "output_name": self.output_name,
            "output": self.output.to_dict(),
            "steps": [s.to_dict() for s in self.steps],
        }


class RecursiveMathEngine:
    def __init__(self, *, width: int = 256, max_steps: int = 4096, transition_mode: str = "zeck_chunk"):
        self.width = int(width)
        self.max_steps = int(max_steps)
        self.transition_mode = str(transition_mode)
        if self.transition_mode not in {"unit", "zeck_chunk"}:
            raise ValueError("transition_mode must be unit or zeck_chunk")

    @staticmethod
    def value(name: str, value: int, provenance: dict | None = None, unit: str = "scalar") -> MathValue:
        v = int(value)
        if v < 0:
            raise ValueError("canonical quantity leaves are nonnegative")
        return MathValue(name, v, bitstring(encode(v)), unit, provenance or {})

    def _check_width(self, n: int) -> None:
        if len(encode(int(n))) >= self.width - 2:
            raise OverflowError(f"value {n} exceeds reasoning fabric width {self.width}")

    @staticmethod
    def _trace_inject(c: Canonicalizer, pos: int, label: str) -> dict:
        before = c.snapshot()
        r = c.inject(int(pos), 1)
        after = c.snapshot()
        return {
            "label": label,
            "fibonacci_position": int(pos),
            "before_bits": bitstring(before),
            "after_bits": bitstring(after),
            "before_value": decode(before),
            "after_value": decode(after),
            "rules": int(r.rules),
            "cycles": int(r.cycles),
            "touched": int(len(r.touched)),
        }

    def _add_transition(self, a: int, b: int, *, label: str) -> tuple[int, list[dict]]:
        self._check_width(a + b)
        c = Canonicalizer(self.width)
        c.load(encode(a))
        transitions: list[dict] = []
        positions = [i for i, x in enumerate(encode(b)) if x]
        # Largest components first reduces some transient work while retaining a visible
        # recursive path.  Each transition is still one legal Fibonacci perturbation.
        for p in sorted(positions, reverse=True):
            transitions.append(self._trace_inject(c, p, label))
            if len(transitions) > self.max_steps:
                raise RuntimeError("math transition budget exceeded")
        out = decode(c.snapshot())
        if out != a + b:
            raise AssertionError(f"CASLO add landing mismatch: {a}+{b} -> {out}")
        return out, transitions

    @staticmethod
    def _same_unit(a: MathValue, b: MathValue, op: str) -> None:
        if a.unit != b.unit:
            raise ValueError(f"{op} unit mismatch: {a.unit} vs {b.unit}")

    def add(self, step_id: str, a: MathValue, b: MathValue) -> MathStep:
        self._same_unit(a,b,"add")
        out, tr = self._add_transition(a.value, b.value, label=f"{step_id}:add")
        v = self.value(step_id, out, {"op": "add", "parents": [a.name, b.name]}, unit=a.unit)
        return MathStep(step_id, "add", [a, b], v, tr, "recursive Zeckendorf-component addition")

    def difference(self, step_id: str, a: MathValue, b: MathValue) -> MathStep:
        self._same_unit(a,b,"difference")
        lo, hi = sorted((a.value, b.value))
        delta = hi - lo
        self._check_width(hi)
        cursor = Canonicalizer(self.width); cursor.load(encode(lo))
        accum = Canonicalizer(self.width); accum.load(encode(0))
        transitions=[]
        if self.transition_mode == "unit":
            positions = [0] * delta
            note = "unit F2 recursive difference walk"
        else:
            positions = sorted((i for i, x in enumerate(encode(delta)) if x), reverse=True)
            note = "Zeckendorf-chunk recursive difference walk"
        if len(positions) > self.max_steps:
            raise RuntimeError(f"difference requires {len(positions)} transitions > budget {self.max_steps}")
        for depth, pos in enumerate(positions):
            cb = cursor.snapshot(); db = accum.snapshot()
            cr = cursor.inject(pos, 1); dr = accum.inject(pos, 1)
            transitions.append({
                "depth": depth,
                "fibonacci_position": int(pos),
                "cursor_before_bits": bitstring(cb),
                "cursor_after_bits": bitstring(cursor.snapshot()),
                "difference_before_bits": bitstring(db),
                "difference_after_bits": bitstring(accum.snapshot()),
                "cursor_after_value": decode(cursor.snapshot()),
                "difference_after_value": decode(accum.snapshot()),
                "rules": int(cr.rules + dr.rules),
                "cycles": int(cr.cycles + dr.cycles),
                "touched": int(len(cr.touched) + len(dr.touched)),
            })
        if decode(cursor.snapshot()) != hi or decode(accum.snapshot()) != delta:
            raise AssertionError("recursive difference failed to reach semantic landing")
        v = self.value(step_id, delta, {"op": "difference", "parents": [a.name, b.name], "larger": max(a.value, b.value)}, unit=a.unit)
        return MathStep(step_id, "difference", [a, b], v, transitions, note)

    def multiply(self, step_id: str, a: MathValue, b: MathValue) -> MathStep:
        # Transparent repeated-add construction.  Iterate the smaller multiplier to keep
        # the proof bounded; each repeated add is itself decomposed into Fibonacci events.
        if a.value <= b.value:
            count, addend = a.value, b.value
        else:
            count, addend = b.value, a.value
        if count > self.max_steps:
            raise RuntimeError(f"multiply repetition {count} exceeds budget {self.max_steps}")
        acc = 0; transitions=[]
        for rep in range(count):
            out, sub = self._add_transition(acc, addend, label=f"{step_id}:mul[{rep}]")
            for row in sub:
                row = dict(row); row["repeat"] = rep
                transitions.append(row)
            acc = out
            if len(transitions) > self.max_steps:
                raise RuntimeError("multiply physical transition budget exceeded")
        if acc != a.value * b.value:
            raise AssertionError("recursive multiply landing mismatch")
        unit = a.unit if b.unit == "scalar" else (b.unit if a.unit == "scalar" else f"{a.unit}*{b.unit}")
        v = self.value(step_id, acc, {"op": "multiply", "parents": [a.name, b.name], "repetitions": count}, unit=unit)
        return MathStep(step_id, "multiply", [a, b], v, transitions, "repeated CASLO addition; smaller operand is repetition count")

    def sum_values(self, step_id: str, values: list[MathValue]) -> MathStep:
        if not values:
            raise ValueError("sum requires values")
        unit=values[0].unit
        if any(v.unit != unit for v in values): raise ValueError("sum unit mismatch")
        acc = self.value(f"{step_id}:seed", 0, unit=unit)
        transitions=[]
        for i, v in enumerate(values):
            st = self.add(f"{step_id}:fold{i}", acc, v)
            transitions.extend(st.transitions)
            acc = st.output
        out = self.value(step_id, acc.value, {"op": "sum", "parents": [v.name for v in values]}, unit=unit)
        return MathStep(step_id, "sum", values, out, transitions, "left-folded recursive CASLO sum")

    def compare(self, step_id: str, a: MathValue, b: MathValue) -> MathStep:
        self._same_unit(a,b,"compare")
        # Relation result is encoded 0 equal, 1 a>b, 2 a<b to stay nonnegative/canonical.
        code = 0 if a.value == b.value else (1 if a.value > b.value else 2)
        out = self.value(step_id, code, {"op": "compare", "parents": [a.name, b.name], "meaning": {0:"equal",1:"first_greater",2:"second_greater"}[code]}, unit="relation")
        return MathStep(step_id, "compare", [a, b], out, [], "comparison is an integer relation state")

    def run(self, program: dict, leaves: dict[str, MathValue]) -> MathProgramResult:
        values = dict(leaves)
        steps: list[MathStep] = []
        for spec in program.get("steps", []):
            sid = str(spec["id"]); op = str(spec["op"])
            args = [values[x] for x in spec.get("inputs", [])]
            if op == "add": st = self.add(sid, args[0], args[1])
            elif op == "difference": st = self.difference(sid, args[0], args[1])
            elif op == "multiply": st = self.multiply(sid, args[0], args[1])
            elif op == "sum": st = self.sum_values(sid, args)
            elif op == "compare": st = self.compare(sid, args[0], args[1])
            elif op == "max":
                if any(v.unit != args[0].unit for v in args): raise ValueError("max unit mismatch")
                x=max(args,key=lambda v:v.value); st=MathStep(sid,"max",args,self.value(sid,x.value,{"op":"max","parents":[v.name for v in args],"winner":x.name},unit=x.unit),[],"deterministic integer max")
            elif op == "min":
                if any(v.unit != args[0].unit for v in args): raise ValueError("min unit mismatch")
                x=min(args,key=lambda v:v.value); st=MathStep(sid,"min",args,self.value(sid,x.value,{"op":"min","parents":[v.name for v in args],"winner":x.name},unit=x.unit),[],"deterministic integer min")
            else: raise ValueError(f"unsupported math op {op!r}")
            values[sid] = st.output; steps.append(st)
        output = str(program.get("output") or (steps[-1].step_id if steps else ""))
        if output not in values:
            raise ValueError(f"program output {output!r} not defined")
        return MathProgramResult(str(program.get("id", "math-program")), values, steps, output)
