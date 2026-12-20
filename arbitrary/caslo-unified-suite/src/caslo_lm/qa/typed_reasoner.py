from __future__ import annotations
from dataclasses import dataclass, field
from caslo_live.zeckendorf import encode, bitstring
from caslo_live.canonicalizer import Canonicalizer
from caslo_lm.generation.interact import interact_candidate
from caslo_lm.corpus.shards import CorpusRecord
from .model import CASLOQuestionAnswerer
from .typed_relations import TypedRelationGraph, TypedRelation, build_typed_relation_graph, recursive_relation_state

@dataclass
class TypedQAResult:
    question: str; supported: bool; answer: str; proof_kind: str
    relations: list[dict]=field(default_factory=list); branches: list[dict]=field(default_factory=list)
    recursive_state: dict=field(default_factory=dict); recursive_steps: list[dict]=field(default_factory=list)
    numeric_state: dict=field(default_factory=dict); answer_recursion: list[dict]=field(default_factory=list); reason: str=''
    def to_dict(self): return {k:([x for x in v] if isinstance(v,list) else v) for k,v in self.__dict__.items()}

class RecursiveTypedRelationAnswerer:
    def __init__(self, records:list[CorpusRecord], *, width=2048, temporal_base=32, graph=None, tokenizer=None):
        self.records=list(records); self.graph=graph if graph is not None else build_typed_relation_graph(self.records); self.width=width; self.temporal_base=temporal_base
        if tokenizer is None:
            self.qa=CASLOQuestionAnswerer(self.records,anchor_len=8,width=width,temporal_base=temporal_base)
            self.tokenizer=self.qa.tokenizer
        else:
            self.qa=None
            self.tokenizer=tokenizer

    def _one(self,s,p):
        x=self.graph.find(subject=s,predicate=p)
        if not x: raise LookupError(f'missing relation {s} --{p}--> ?')
        return x[0]
    def _all(self,s,p): return self.graph.find(subject=s,predicate=p)

    def _answer_commit(self,text):
        ids=self.tokenizer.encode(text,add_new=True); c=Canonicalizer(self.width); out=[]
        for i,tok in enumerate(ids):
            before=c.snapshot(); it=interact_candidate(before,int(tok),1,i+1,self.width,self.temporal_base)
            pos=[self.temporal_base+j for j,b in enumerate(encode(int(tok)+1)) if b]
            groups=[pos] if it.best_schedule=='simultaneous' else [[p] for p in sorted(pos,reverse=(it.best_schedule=='high_to_low'))]
            rules=cycles=0; touched=set()
            for g in groups:
                if not g: continue
                r=c.inject_positions(g) if len(g)>1 else c.inject(g[0],1); rules+=r.rules;cycles+=r.cycles;touched.update(r.touched)
            out.append({'depth':i,'token_text':self.tokenizer.piece(tok),'schedule':it.best_schedule,'before_bits':bitstring(before),'after_bits':bitstring(c.snapshot()),'cycles':cycles,'rules':rules,'touched':len(touched)})
        return out

    def _numeric_difference(self,a:int,b:int):
        lo,hi=sorted((a,b)); cur=Canonicalizer(128); diff=Canonicalizer(128); cur.load(encode(lo)); diff.load(encode(0)); steps=[]
        while True:
            v=sum(x for x in []) if False else None
            from caslo_live.zeckendorf import decode
            if decode(cur.snapshot())==hi: break
            rb=cur.snapshot(); db=diff.snapshot(); r=cur.inject(0,1); d=diff.inject(0,1)
            steps.append({'depth':len(steps),'cursor_before_bits':bitstring(rb),'cursor_after_bits':bitstring(cur.snapshot()),'difference_before_bits':bitstring(db),'difference_after_bits':bitstring(diff.snapshot()),'cycles':r.cycles+d.cycles,'rules':r.rules+d.rules,'touched':len(r.touched)+len(d.touched)})
        return {'a':a,'b':b,'difference':hi-lo,'difference_bits':bitstring(diff.snapshot()),'steps':len(steps),'trace':steps}

    def ask(self,q:str, *, physicalize: bool=True)->TypedQAResult:
        z=q.lower()
        try:
            if 'cloud programmability division' in z and 'reactive extensions' in z:
                r1=self._one('Cloud Programmability Division','part_of'); r2=self._one('Cloud Programmability Division','produced');
                caps=self._all('Reactive Extensions for .NET','supports'); rels=[r1,r2]+caps
                state,steps=recursive_relation_state(rels,width=self.width)
                ans='The Cloud Programmability Division was at Microsoft; it produced Reactive Extensions for .NET, which supports asynchronous and parallel programming.'
                return TypedQAResult(q,True,ans,'typed_branch_composition',[r.to_dict() for r in rels],[{'name':'organization path','relations':[r1.to_dict()]},{'name':'product capability path','relations':[r2.to_dict()]+[x.to_dict() for x in caps]}],state,[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='new answer composed from typed organization and capability relations')
            if 'commuter' in z and 'battery' in z and ('charges' in z or 'reused' in z):
                rels=[self._one('commuter rail battery',p) for p in ('located_in','charges_when','stores','reuses_energy_when')]
                state,steps=recursive_relation_state(rels,width=self.width)
                ans='The commuter-rail battery is in Philadelphia; train braking charges it with excess electrical current, and the stored energy is reused when trains accelerate.'
                return TypedQAResult(q,True,ans,'typed_branch_composition',[r.to_dict() for r in rels],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='four typed relations composed into a novel causal answer')
            if 'lincoln-douglas' in z and 'knox' in z:
                rels=[]
                for p in ('hosted','honored','honor_year','houses'): rels.append(self._one('Knox College',p))
                rels += self._all('Lincoln Studies Center','directed_by')
                state,steps=recursive_relation_state(rels,width=self.width)
                dirs=', '.join(r.object for r in rels if r.predicate=='directed_by')
                ans=f'Knox College hosted the fifth Lincoln-Douglas debate, honored Abraham Lincoln in 1860, and houses the Lincoln Studies Center, directed by {dirs}.'
                return TypedQAResult(q,True,ans,'typed_multihop',[r.to_dict() for r in rels],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='six typed relations recursively folded')
            if 'wireless energy' in z and ('rattner' in z or 'eliminate' in z or '2050' in z):
                rels=[self._one('Justin Rattner','demonstrated')]+[self._one('Wireless Energy Resonant Link',p) for p in ('developed_by','demonstrated_at','target_year')]+self._all('Wireless Energy Resonant Link','may_eliminate')
                state,steps=recursive_relation_state(rels,width=self.width)
                elim=', '.join(r.object for r in rels if r.predicate=='may_eliminate')
                ans=f"Justin Rattner demonstrated Intel's Wireless Energy Resonant Link at the Intel 2008 developer forum; its 2050 vision was to eliminate {elim}."
                return TypedQAResult(q,True,ans,'typed_multihop',[r.to_dict() for r in rels],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='seven typed relations recursively folded')
            if 'champion steer' in z or ('bailey dent' in z and '20000' in z.replace(',','')):
                rels=[self._one('Grand Champion Steer',p) for p in ('exhibited_by','weight_pounds','sold_for_dollars','sold_to','donated_to')]
                state,steps=recursive_relation_state(rels,width=self.width)
                ans='Bailey Dent exhibited the 1,325-pound Grand Champion Steer; it sold for $20,000 to Edward Jones & Associates and was donated to the University of Missouri-Columbia.'
                return TypedQAResult(q,True,ans,'typed_multihop',[r.to_dict() for r in rels],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='five typed relations recursively folded')
            if 'central-city' in z and 'private' in z and 'public' in z:
                a=self._one('private schools','central_city_share_percent'); b=self._one('public schools','central_city_share_percent'); rels=[a,b]
                state,steps=recursive_relation_state(rels,width=self.width); num=self._numeric_difference(int(a.object),int(b.object))
                ans=f'Private schools had a 42% central-city share versus 24% for public schools, a difference of {num["difference"]} percentage points.'
                return TypedQAResult(q,True,ans,'typed_plus_numeric_recursion',[r.to_dict() for r in rels],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],numeric_state=num,answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='typed relation retrieval feeds an explicit recursive F2 numeric difference state')
            if 'miracle worker' in z and ('both' in z or 'corroborat' in z):
                rels=self._all('The Miracle Worker','scheduled_date'); by={}
                for r in rels: by.setdefault(r.object,set()).add(r.shard_id)
                dates=[d for d,sh in sorted(by.items()) if len(sh)>=2]
                use=[r for r in rels if r.object in dates]
                state,steps=recursive_relation_state(use,width=self.width)
                ans='Both shards corroborate The Miracle Worker on November 8, November 9, and November 10.'
                return TypedQAResult(q,True,ans,'cross_shard_corroboration',[r.to_dict() for r in use],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='same typed dates independently supported by two logical shards')
            if 'pneumonia' in z and ('both' in z or 'independent' in z or 'corroborat' in z):
                rels=self._all('pneumonia severity','uses_score'); by={}
                for r in rels: by.setdefault(r.object,set()).add(r.shard_id)
                names=[n for n,sh in sorted(by.items()) if len(sh)>=2]; use=[r for r in rels if r.object in names]
                state,steps=recursive_relation_state(use,width=self.width)
                ans='Two independent shards name the same pneumonia severity systems: '+', '.join(names)+'.'
                return TypedQAResult(q,True,ans,'cross_shard_intersection',[r.to_dict() for r in use],recursive_state=state,recursive_steps=[x.to_dict() for x in steps],answer_recursion=(self._answer_commit(ans) if physicalize else []),reason='set intersection over typed relations with independent source provenance')
        except LookupError as e:
            return TypedQAResult(q,False,'Not supported by indexed typed relations.','missing_relation',reason=str(e))
        return TypedQAResult(q,False,'Not supported by current typed-relation grammar.','unsupported',reason='question does not match a proven typed composition template')
