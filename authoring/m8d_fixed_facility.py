"""Detached fixed-workshop interface proposal for native integration review.

Pure validation and access arithmetic only. The shared production transaction owns
presence, grants, reservations, clock events, payments and persistent layout.
"""
from dataclasses import dataclass

from engine.professions import WORKSHOP
from engine.resolution import boolean, identifier, integer, require


CAPABILITIES = frozenset((
    "forge", "woodshop", "sewing_bench", "leather_shop", "jewel_bench", "artifice_shop",
    "bindery", "glassworks", "kiln", "alchemy_bench", "alchemy_lab",
))


@dataclass(frozen=True)
class Facility:
    id: str
    type_ref: tuple[str, int]
    place: tuple[str, int]
    owner: str
    operator: str
    capability: str
    grade: str
    batch_limit: int
    active_slots: int
    operational: bool


@dataclass(frozen=True)
class Grant:
    facility: str
    principal: str
    grantor: str
    start: int
    end: int | None
    revoked: bool


@dataclass(frozen=True)
class Claim:
    facility: str
    principal: str
    project: str


def validate(facility, *, fixture_capabilities=()):
    """Validate explicit instance terms. The owning importer resolves both pinned refs."""
    for value in (facility.id, facility.owner, facility.operator):
        identifier(value)
    for key, version in (facility.type_ref, facility.place):
        identifier(key)
        integer(version, 1)
    require(facility.capability in CAPABILITIES or facility.capability in fixture_capabilities,
            "unknown fixed workshop capability")
    require(facility.grade in WORKSHOP, "unknown workshop grade")
    integer(facility.batch_limit, 1, 10000)
    integer(facility.active_slots, 1)
    boolean(facility.operational)
    return facility


def authorize(facility, *, principal, place, accessible, grant, now, capability, batch):
    """Require positive, current grant and exact authoritative place before any debit."""
    identifier(principal)
    integer(now)
    require(facility.operational and accessible and place == facility.place, "fixed workshop unavailable")
    require(facility.capability == capability and integer(batch, 1, 10000) <= facility.batch_limit,
            "facility or batch capacity mismatch")
    if grant is not None:
        integer(grant.start)
        if grant.end is not None:
            integer(grant.end, grant.start + 1)
        boolean(grant.revoked)
    require(grant is not None and (grant.facility, grant.principal) == (facility.id, principal)
            and grant.grantor in (facility.owner, facility.operator) and not grant.revoked
            and grant.start <= now and (grant.end is None or now < grant.end), "no current workshop access")
    return facility.grade, grant.end


def check_slot(facility, candidate, claims):
    """Check a facility-local indexed snapshot. The owning transaction inserts the claim."""
    require(candidate.facility == facility.id and all(claim.facility == facility.id for claim in claims),
            "wrong facility claims")
    identifier(candidate.principal)
    identifier(candidate.project)
    require(all(claim.principal != candidate.principal for claim in claims), "principal already assigned")
    require(len(claims) < facility.active_slots, "fixed workshop has no available slot")


def eligible_seconds(since, now, interrupted_at=None):
    """Credit only the eligible prefix when the native scheduler provides a loss time."""
    integer(since)
    integer(now, since)
    if interrupted_at is not None:
        integer(interrupted_at, since)
        now = min(now, interrupted_at)
    return now - since
