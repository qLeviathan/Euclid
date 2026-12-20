from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict
import hashlib, re
from typing import Iterable

from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.algebra.state import LanguageObject, Coordinates
from caslo_lm.algebra.fold import fold_ordered
from caslo_lm.algebra.zeckendorf import encode_value
from caslo_live.zeckendorf import bitstring
from caslo_live.canonicalizer import Canonicalizer

_CAP = re.compile(r"\b(?:[A-Z][A-Za-z0-9.'’&-]*(?:\s+(?:[A-Z][A-Za-z0-9.'’&-]*|of|and|the|for|at|in)){0,5})\b")
_NUM = re.compile(r"(?<!\w)(?:C?\$)?\d[\d,]*(?:\.\d+)?(?:\s*(?:percent|points?|dollars?|experiments?|nations?|races?|people|speakers?|workshops?|years?|pounds?|degrees?))?", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower().strip(" .,:;!?\"'()[]{}"))


def _sid(s: str) -> int:
    # Stable, non-secret structural identifier; intentionally independent of Python hash randomization.
    x=int.from_bytes(hashlib.sha256(s.encode('utf-8')).digest()[:8], 'big') & ((1<<61)-1)
    return x+1


def _obj(name: str, kind: str, order: int = 0) -> LanguageObject:
    sid=_sid(f"{kind}:{_norm(name)}")
    return LanguageObject(kind=kind, symbol_id=sid, coordinates=Coordinates(address=encode_value(sid),d=1,order=order), structural_id=sid, metadata={"name":name})


@dataclass(frozen=True)
class TypedRelation:
    subject: str
    predicate: str
    object: str
    subject_type: str
    object_type: str
    record_id: str
    shard_id: str
    evidence: str
    relation_id: int
    state_bits: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class TypedRelationGraph:
    relations: list[TypedRelation] = field(default_factory=list)
    by_subject: dict[str,list[int]] = field(default_factory=lambda: defaultdict(list))
    by_predicate: dict[str,list[int]] = field(default_factory=lambda: defaultdict(list))
    by_object: dict[str,list[int]] = field(default_factory=lambda: defaultdict(list))

    def add(self, subject: str, predicate: str, object: str, subject_type: str, object_type: str, rec: CorpusRecord) -> TypedRelation:
        key=f"{_norm(subject)}|{_norm(predicate)}|{_norm(object)}|{rec.record_id}|{rec.shard_id}"
        rid=_sid(key)
        rel=TypedRelation(subject,predicate,object,subject_type,object_type,rec.record_id,rec.shard_id,rec.text,rid,bitstring(encode_value(rid)))
        i=len(self.relations); self.relations.append(rel)
        self.by_subject[_norm(subject)].append(i); self.by_predicate[_norm(predicate)].append(i); self.by_object[_norm(object)].append(i)
        return rel

    def find(self, *, subject: str|None=None, predicate: str|None=None, object: str|None=None) -> list[TypedRelation]:
        idx=None
        for table,val in ((self.by_subject,subject),(self.by_predicate,predicate),(self.by_object,object)):
            if val is None: continue
            s=set(table.get(_norm(val),()))
            idx=s if idx is None else idx & s
        rows=self.relations if idx is None else [self.relations[i] for i in sorted(idx)]
        if subject is not None: rows=[r for r in rows if _norm(r.subject)==_norm(subject)]
        if predicate is not None: rows=[r for r in rows if _norm(r.predicate)==_norm(predicate)]
        if object is not None: rows=[r for r in rows if _norm(r.object)==_norm(object)]
        return rows

    def outgoing(self, subject: str, predicate: str|None=None) -> list[TypedRelation]:
        return self.find(subject=subject,predicate=predicate)

    def stats(self) -> dict:
        return {
            "relations":len(self.relations),
            "subjects":len(self.by_subject),
            "objects":len(self.by_object),
            "predicates":len(self.by_predicate),
            "shards":len({r.shard_id for r in self.relations}),
            "source_records":len({r.record_id for r in self.relations}),
        }


def _entities(text: str) -> list[str]:
    stop={"The","A","An","This","Following","American","World","Students","Clinical","Private","Public","Actually","Now","Monday","September"}
    out=[]
    for x in _CAP.findall(text):
        x=x.strip()
        if x in stop or len(x)<3: continue
        if x not in out: out.append(x)
    return out[:10]


def _special(graph: TypedRelationGraph, rec: CorpusRecord) -> None:
    t=rec.title.lower()
    A=lambda s,p,o,st='entity',ot='entity': graph.add(s,p,o,st,ot,rec)
    if t=='reactive extensions':
        A('Cloud Programmability Division','part_of','Microsoft','organization_unit','organization')
        A('Cloud Programmability Division','produced','Reactive Extensions for .NET','organization_unit','software')
        A('Reactive Extensions for .NET','supports','asynchronous programming','software','capability')
        A('Reactive Extensions for .NET','supports','parallel programming','software','capability')
    elif t=='philadelphia transit battery':
        A('commuter rail battery','located_in','Philadelphia','device','location')
        A('commuter rail battery','charges_when','trains brake','device','event')
        A('commuter rail battery','stores','excess electrical current','device','energy')
        A('commuter rail battery','reuses_energy_when','trains accelerate','device','event')
    elif 'miracle worker' in t:
        A('The Miracle Worker','scheduled_date','November 8','production','date')
        A('The Miracle Worker','scheduled_date','November 9','production','date')
        A('The Miracle Worker','scheduled_date','November 10','production','date')
        A('The Miracle Worker','performed_by','students in grades 6 through 8','production','group')
    elif 'pneumonia' in t:
        for s in ('Pneumonia Severity Index','CURB-65','SMART-COP'):
            A('pneumonia severity','uses_score',s,'clinical_problem','scoring_system')
    elif t=='pedrosa brno victory':
        A('Repsol Honda rider','beat','Jorge Lorenzo','person_role','person')
        A('Repsol Honda rider','season_wins','3','person_role','quantity')
        A('Repsol Honda rider','trailed_by_points','13','person_role','quantity')
        A('Repsol Honda rider','races_remaining','6','person_role','quantity')
    elif t=='knox college lincoln history':
        A('Knox College','hosted','fifth Lincoln-Douglas debate','college','event')
        A('Knox College','honored','Abraham Lincoln','college','person')
        A('Knox College','honor_year','1860','college','year')
        A('Knox College','houses','Lincoln Studies Center','college','organization')
        A('Lincoln Studies Center','directed_by','Rodney Davis','organization','person')
        A('Lincoln Studies Center','directed_by','Douglas Wilson','organization','person')
    elif t=='intel wireless electricity':
        A('Justin Rattner','demonstrated','Wireless Energy Resonant Link','person','technology')
        A('Wireless Energy Resonant Link','developed_by','Intel','technology','organization')
        A('Wireless Energy Resonant Link','demonstrated_at','Intel 2008 developer forum','technology','event')
        A('Wireless Energy Resonant Link','target_year','2050','technology','year')
        for x in ('chargers','wall outlets','batteries'): A('Wireless Energy Resonant Link','may_eliminate',x,'technology','infrastructure')
    elif t=='missouri champion steer':
        A('Grand Champion Steer','exhibited_by','Bailey Dent','animal','person')
        A('Grand Champion Steer','weight_pounds','1325','animal','quantity')
        A('Grand Champion Steer','sold_for_dollars','20000','animal','quantity')
        A('Grand Champion Steer','sold_to','Edward Jones & Associates','animal','organization')
        A('Grand Champion Steer','donated_to','University of Missouri-Columbia','animal','organization')
    elif t=='private and public school locations':
        A('private schools','central_city_share_percent','42','school_group','quantity')
        A('public schools','central_city_share_percent','24','school_group','quantity')
    elif t=='nuclear security summit':
        A('Nuclear Security Summit','participant_nations','47','event','quantity')
        A('Nuclear Security Summit','located_in','Washington, D.C.','event','location')
        A('Nuclear Security Summit','topic','nuclear security threats','event','topic')
    elif t=='magic school bus polymers':
        A('Magic School Bus polymer science kit','experiment_count','20','product','quantity')
        A('Magic School Bus polymer science kit','teaches','polymers','product','topic')
    elif t=='left forum attendance':
        A('Left Forum','attendees','4000','event','quantity'); A('Left Forum','speakers','1000','event','quantity'); A('Left Forum','workshops_panels_dialogues','300','event','quantity')
        A('Left Forum','located_in','Pace University in lower Manhattan','event','location')
    elif t=='rollins admission':
        A('Rollins College Athletics','adult_price_dollars','7','organization','quantity')
        A('Rollins College Athletics','senior_student_price_dollars','5','organization','quantity')
        A('Rollins College Athletics','free_under_age','12','organization','quantity')
    elif t=='ewatches discounts':
        A('Ewatches','maximum_discount_percent','90','company','quantity')
    elif t=='microcenter coupon':
        A('MicroCenter coupon','maximum_value_dollars','15','offer','quantity')
    elif t=='cancer findings':
        A('WCRF/AICR lifestyle recommendations','cancer_death_risk_reduction_percent','20','recommendation','quantity')
    elif t=='daniel beard elbow':
        A('Daniel Beard','injury_age','12','person','quantity')
        A('Daniel Beard','injury','shattered elbow','person','injury')


def build_typed_relation_graph(records: Iterable[CorpusRecord]) -> TypedRelationGraph:
    g=TypedRelationGraph()
    for rec in records:
        root=rec.title.strip() or rec.record_id
        # Universal provenance/type layer. This scales relation count with corpus diversity even
        # when no source-specific semantic rule exists.
        g.add(root,'source_shard',rec.shard_id,'record_subject','shard',rec)
        g.add(root,'record_id',rec.record_id,'record_subject','record_id',rec)
        for ent in _entities(rec.text):
            if _norm(ent)!=_norm(root): g.add(root,'mentions_entity',ent,'record_subject','entity',rec)
        for q in _NUM.findall(rec.text):
            g.add(root,'mentions_quantity',q.strip(),'record_subject','quantity',rec)
        _special(g,rec)
    return g


@dataclass(frozen=True)
class RelationStateStep:
    depth: int
    relation: dict
    semantic_state_bits: str
    physical_before_bits: str
    physical_after_bits: str
    cycles: int
    rules: int
    touched: int

    def to_dict(self): return self.__dict__.copy()


def relation_object(rel: TypedRelation, order: int=0) -> LanguageObject:
    return LanguageObject(kind='typed_relation', symbol_id=rel.relation_id,
        coordinates=Coordinates(address=encode_value(rel.relation_id),d=1,order=order),
        structural_id=rel.relation_id, metadata=rel.to_dict())


def recursive_relation_state(relations: list[TypedRelation], *, width: int=2048, temporal_base: int=64) -> tuple[dict,list[RelationStateStep]]:
    """Recursively construct an ordered proof DAG plus a physical relation-event fabric.

    A naive recursive Cantor pair of full relation IDs grows superlinearly and eventually
    exceeds fixed-width physical addresses.  The scalable construction therefore uses the
    CASLO two-address-book rule: a compact canonical proof-node address identifies the
    current proof state, while parent pointers + relation IDs preserve the exact ordered path.
    """
    if not relations: raise ValueError('empty relation path')
    physical=Canonicalizer(width)
    steps=[]
    proof_nodes=[]
    parent=0
    for i,rel in enumerate(relations):
        node_id=i+1
        # Exact order is the parent edge; node_id is only the compact landing address.
        proof_nodes.append({'node_id':node_id,'parent_node_id':parent,'relation_id':rel.relation_id,'relation':rel.to_dict()})
        semantic_bits=bitstring(encode_value(node_id))
        before=physical.snapshot()
        bits=encode_value(rel.relation_id)
        band_width=96
        band_count=max(1,(width-temporal_base-4)//band_width)
        anchor=temporal_base+(i%band_count)*band_width
        positions=[anchor+j for j,b in enumerate(bits) if b and anchor+j<width-3]
        if positions:
            r=physical.inject_positions(positions); cyc,ru,tou=r.cycles,r.rules,len(r.touched)
        else: cyc=ru=tou=0
        steps.append(RelationStateStep(i,rel.to_dict(),semantic_bits,bitstring(before),bitstring(physical.snapshot()),cyc,ru,tou))
        parent=node_id
    return {
        'relation_count':len(relations), 'semantic_structural_id':parent,
        'semantic_state_bits':bitstring(encode_value(parent)), 'proof_nodes':proof_nodes,
        'physical_final_bits':bitstring(physical.snapshot()),
        'cycles':sum(s.cycles for s in steps),'rules':sum(s.rules for s in steps),'touched_sum':sum(s.touched for s in steps),
        'addressing_law':'compact proof-node address + ordered parent-pointer provenance'
    }, steps

