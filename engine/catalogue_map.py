"""M8 reviewed executable mappings for staged catalogue entries.

Authored content rows are never rewritten. Each mapping is pinned to the SHA-256 of the exact authored
row it implements, so a revised source row stops executing until its mapping is reviewed again. The
module is part of the fingerprinted runtime. Programs use only the closed vocabulary in spells.py;
nothing here evaluates prose.

Each entry records its family (shared handler), the rule IDs it relies on, what it covers and what it
does not (``blocked``), so the readiness ledger can report partial coverage precisely.
"""
import hashlib
from .resolution import require

MAP_VERSION = 1


def _dmg(count, sides, channel, flat=0, spi=True):
    return dict(op="damage", count=count, sides=sides, flat=flat, spi=spi, seconds=0, channel=channel)


BASE = ["somatic", "mental", "authored target and limitations satisfied"]

# Batch S1 · single-target instantaneous spell-attack damage (VII.3 attack, VII.5 potency, D01, D08).
SPELLS = {
    "arcane.force_lance": dict(
        digest="4b26e6c491bef55763d3442bccd7ec1a1c762e5fba7951fbbb6516293c71c1ca",
        family="S1.single-target-damage", rules=("VII.3", "VII.5", "D01", "D08"),
        covers="creature targets: 2d6+SPI force; refined range 50 m; mastered 3d6+SPI",
        blocked={"object targets": "B-NONLIVING"},
        program=dict(resolve="physical", range_m=35, requirements=BASE, effect=_dmg(2, 6, "force"),
                     stages={"refined": {"range_m": 50}, "mastered": {"effect": _dmg(3, 6, "force")}})),
    "flame.fire_lash": dict(
        digest="de881c46320d4627e19cc6424fdd0c10b4d52babf47463909bcf360ce7e25638", family="S1.single-target-damage", rules=("VII.3", "VII.5", "D01", "D08"),
        covers="2d6+SPI fire; line of effect required; refined range 15 m; mastered may bend around one partial cover obstacle",
        blocked={},
        program=dict(resolve="physical", range_m=10, requirements=BASE + ["line of effect"],
                     effect=_dmg(2, 6, "fire"),
                     stages={"refined": {"range_m": 15},
                             "mastered": {"requirements": BASE + ["line of effect or one partial cover obstacle bypassed with clear endpoint"]}})),
    "radiance.radiant_lance": dict(
        digest="3b24ccb81a354fdae2941e099d8f90843fa572a9a47e1741b2dc814fab1e6685", family="S1.single-target-damage", rules=("VII.3", "VII.5", "D01", "D08"),
        covers="max(0,3d6+SPI) radiant against physical defense; refined range 50 m; mastered 3d8",
        blocked={},
        program=dict(resolve="physical", range_m=30, requirements=BASE, effect=_dmg(3, 6, "radiant"),
                     stages={"refined": {"range_m": 50}, "mastered": {"effect": _dmg(3, 8, "radiant")}})),
    "stone.stone_fist": dict(
        digest="69fb47f7b5cf10536f39219b9acfd8613e41bc90295534eca68c9de70cfc6451", family="S1.single-target-damage", rules=("VII.3", "VII.5", "D01", "D08"),
        covers="2d6+SPI bludgeoning with available stone; refined range 25 m; mastered penetration 1",
        blocked={},
        program=dict(resolve="physical", range_m=15, requirements=BASE + ["available stone"],
                     effect=_dmg(2, 6, "bludgeoning"),
                     stages={"refined": {"range_m": 25}, "mastered": {"penetration": 1}})),
}


def row_digest(authored):
    from .kernel import encode
    return hashlib.sha256(encode(authored).encode()).hexdigest()


def spell_program(ref, entry):
    """The reviewed program for this exact authored row, or None if it is unmapped."""
    if "program" in entry:
        return entry["program"]
    m = SPELLS.get(ref["id"])
    if not m or ref["version"] != 1:
        return None
    require(row_digest(entry["authored"]) == m["digest"], "source revision needs mapping review")
    return m["program"]
