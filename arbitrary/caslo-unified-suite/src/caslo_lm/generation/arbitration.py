from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .resolve import resolve


@dataclass
class DomainInteraction:
    interaction: object
    domains: tuple[str, ...]
    domain_support: dict[str, int] = field(default_factory=dict)
    domain_depth: dict[str, int] = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)

    @property
    def token_id(self): return int(self.interaction.token_id)

    def to_dict(self):
        d = self.interaction.to_dict()
        d.update({"domains": list(self.domains), "domain_support": dict(self.domain_support),
                  "domain_depth": dict(self.domain_depth), "provenance": self.provenance})
        return d


@dataclass(frozen=True)
class ArbitrationDecision:
    winner_token_id: int
    policy: str
    reason: str
    winning_domains: tuple[str, ...]
    considered: tuple[dict, ...]

    def to_dict(self):
        return {"winner_token_id": self.winner_token_id, "policy": self.policy,
                "reason": self.reason, "winning_domains": list(self.winning_domains),
                "considered": list(self.considered)}


def _pick(rows: Iterable[DomainInteraction]) -> DomainInteraction:
    x = list(rows)
    if not x: raise ValueError("cannot arbitrate empty candidate set")
    win = resolve([r.interaction for r in x])
    return next(r for r in x if r.token_id == int(win.token_id))


def frozen_m2_arbitrate(rows: Iterable[DomainInteraction]) -> ArbitrationDecision:
    """Frozen M-2 control: LIVE first, exact CORPUS second, POOL only on empty.

    Reasoning is intentionally ignored: this policy exists only as the immutable baseline.
    """
    rows = list(rows)
    for domain, phrase in (("live", "frozen live overlay served before all long-term memory"),
                           ("corpus", "live empty; exact corpus substrate served"),
                           ("pool", "live and exact corpus empty; root pool fallback served")):
        eligible = [r for r in rows if domain in r.domains]
        if eligible:
            w = _pick(eligible)
            return ArbitrationDecision(w.token_id, "frozen_m2_live_first", phrase, w.domains,
                                       tuple(r.to_dict() for r in rows))
    raise ValueError("frozen M-2 has no candidate")


def tri_domain_arbitrate(rows: Iterable[DomainInteraction], *, orbit_repeated: bool) -> ArbitrationDecision:
    """CASLO M-2C+ law v3: proof-gated reasoning, exact memory union, orbit escape.

    1. A supported reasoning cursor is a proof obligation and therefore serves first.
    2. Otherwise LIVE and exact CORPUS are one candidate union; no unconditional live tier.
    3. On a repeated prompt-state, corpus-backed candidates are preferred over live-only
       candidates when such an escape exists.
    4. POOL is allowed only if all three primary domains are empty.
    5. Within an admitted set the existing deterministic structural/support/physical resolver
       is unchanged.
    """
    rows = list(rows)
    reason = [r for r in rows if "reasoning" in r.domains]
    if reason:
        w = _pick(reason)
        return ArbitrationDecision(w.token_id, "tri_domain_v1",
            "supported recursive proof cursor active; reasoning domain is the current semantic obligation",
            w.domains, tuple(r.to_dict() for r in rows))

    primary = [r for r in rows if ("live" in r.domains or "corpus" in r.domains) and "pool" not in r.domains]
    if primary:
        if orbit_repeated:
            escape = [r for r in primary if "corpus" in r.domains and not (r.domains == ("live",))]
            if escape:
                w = _pick(escape)
                return ArbitrationDecision(w.token_id, "tri_domain_v1",
                    "orbit state repeated; exact corpus-backed candidate admitted as deterministic escape from live-only closed graph",
                    w.domains, tuple(r.to_dict() for r in rows))
        w = _pick(primary)
        return ArbitrationDecision(w.token_id, "tri_domain_v1",
            "no proof obligation; live and exact corpus candidates resolved as one union by depth, support, then physical work",
            w.domains, tuple(r.to_dict() for r in rows))

    pool = [r for r in rows if "pool" in r.domains]
    if pool:
        w = _pick(pool)
        return ArbitrationDecision(w.token_id, "tri_domain_v1",
            "reasoning/live/exact-corpus empty; root pool fallback admitted", w.domains,
            tuple(r.to_dict() for r in rows))
    raise ValueError("tri-domain resolver has no candidate")


def tri_domain_v2_arbitrate(rows: Iterable[DomainInteraction], *, orbit_repeated: bool) -> ArbitrationDecision:
    """v2 experiment: explicit proof first, orbit-triggered structural bridge second."""
    rows=list(rows)
    reason=[r for r in rows if 'reasoning' in r.domains]
    if reason:
        w=_pick(reason)
        return ArbitrationDecision(w.token_id,'tri_domain_v2_structure_escape',
            'supported recursive proof cursor active; typed/proof domain is the current semantic obligation',w.domains,tuple(r.to_dict() for r in rows))
    structural=[r for r in rows if 'structure' in r.domains]
    if structural and orbit_repeated:
        w=_pick(structural)
        return ArbitrationDecision(w.token_id,'tri_domain_v2_structure_escape',
            'resolver state repeated; a new provenance-backed hierarchy node is admitted as the structural escape path',w.domains,tuple(r.to_dict() for r in rows))
    # Before an orbit is measured, use the v1 union law.
    d=tri_domain_arbitrate(rows,orbit_repeated=orbit_repeated)
    return ArbitrationDecision(d.winner_token_id,'tri_domain_v2_structure_escape',d.reason,d.winning_domains,d.considered)
