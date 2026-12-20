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


def _eff(op, count=0, sides=6, flat=0, spi=False, seconds=0, channel="ordinary"):
    return dict(op=op, count=count, sides=sides, flat=flat, spi=spi, seconds=seconds, channel=channel)


MENTAL = ["mental", "authored target and limitations satisfied"]
ALLY5 = {"range_m": 5, "targets": "self_or_willing"}
S2 = ("VII.3", "D02", "D07", "D08")


def _reaction(digest, covers, trigger, effect, refined, mastered, requirements=MENTAL, blocked=None):
    return dict(digest=digest, family="S2.reaction-protection", rules=S2, covers=covers, blocked=blocked or {},
                program=dict(resolve="automatic", range_m=0, requirements=requirements, effect=effect,
                             reaction={"trigger": trigger}, targets="self",
                             stages={"refined": refined, "mastered": mastered}))


def _ward(digest, channel, extra=(), name=None):
    covers = f"reaction: absorb max(0,1d6+SPI) of one incoming {name or channel} damage event; refined 1d8; mastered may ward a willing ally within 5 m"
    return _reaction(digest, covers, "damage", _eff("absorb", 1, 6, spi=True, channel=channel),
                     {"effect": _eff("absorb", 1, 8, spi=True, channel=channel)}, ALLY5,
                     requirements=MENTAL + list(extra))


# Batch S2 · protective reactions, absorption pools and restoration (VII.3, D02, D07 declared before
# incoming RNG, D08 mitigation before absorption).
SPELLS.update({
    "arcane.shield": _reaction(
        "02d1b4a582f225f62b23c03793762e8b50f711ff63e73c4ec64c625c2b1605f7",
        "reaction: +2+floor(max(0,SPI)/2) defense against one aware incoming attack roll against physical defense; refined may protect a willing ally within 5 m; mastered +1",
        "physical_attack", _eff("defense", flat=2, spi="half"), ALLY5, {"effect": _eff("defense", flat=3, spi="half")}),
    "storm.wind_ward": _reaction(
        "384dc59b466bba53049c0ef46c51987461829cf5a748d0e58677b972156c6524",
        "reaction: +3 defense against one incoming ranged weapon (projectile) attack; refined +4; mastered may protect a willing ally within 5 m",
        "ranged_weapon_attack", _eff("defense", flat=3), {"effect": _eff("defense", flat=4)}, ALLY5,
        blocked={"spell projectiles": "R-M8-04"}),
    "flame.fire_ward": _ward("b08d52593e30d40ddf80a0a1d9ef9338d4e9f5535e2d02188d4b8bb3468addeb", "fire"),
    "frost.frost_ward": _ward("1eb98c6ca2aae92345c929171b9a3f1e6a537ca9f21bed31d60c17001be1fc37", "cold"),
    "stone.stone_ward": _ward("abf0de7388ce3f541d6802fd5ace8a0e3da9bdaccfb035f1521728caca34c3f3", "physical",
                              ["suitable nearby loose mineral"], "physical (bludgeoning, piercing, slashing)"),
    "verdance.bark_guard": _ward("b87b227bbb30594489bb6f38482dee6021c4c92afa5559f920e76c34ce8d8c8c", "physical",
                                 ["available plant matter"], "physical (bludgeoning, piercing, slashing)"),
    "radiance.radiant_ward": _reaction(
        "e7cdd1d51e46d31441fb5abb0e69e19225274c8d6691e6c15eaebbfd77224184",
        "reaction: absorb max(0,1d4+SPI) of one incoming spell's damage; refined 1d6; mastered may protect a willing creature within 5 m",
        "spell_damage", _eff("absorb", 1, 4, spi=True, channel="spell"),
        {"effect": _eff("absorb", 1, 6, spi=True, channel="spell")}, ALLY5,
        blocked={"nonspell supernatural attacks": "R-M8-04"}),
    "stone.stoneskin": dict(
        digest="f44289d843dc23ce00f6db446cbad1fc15d3b33c78c3285a11856b6c7ec61763", family="S2.absorption-pool", rules=S2,
        covers="touch: pool absorbs max(0,1d6+SPI) physical HP loss after mitigation over 10 min until discharged; refined 1d8; mastered 1 h; recast replaces",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=BASE,
                     effect=_eff("absorb", 1, 6, spi=True, seconds=600, channel="physical"),
                     stages={"refined": {"effect": _eff("absorb", 1, 8, spi=True, seconds=600, channel="physical")},
                             "mastered": {"effect": _eff("absorb", 1, 8, spi=True, seconds=3600, channel="physical")}})),
    "verdance.barkskin": dict(
        digest="a157c55352a0ff993859c3148c1469ffb3bcdc01dd39f10aec6171ca2cd4f4f6", family="S2.ward-dr", rules=S2,
        covers="touch: 2 DR against physical damage for 10 min; refined 1 h; mastered DR 3; identical sheaths do not stack",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=BASE + ["available plant material"],
                     effect=_eff("ward", flat=2, seconds=600, channel="physical"),
                     stages={"refined": {"effect": _eff("ward", flat=2, seconds=3600, channel="physical")},
                             "mastered": {"effect": _eff("ward", flat=3, seconds=3600, channel="physical")}})),
    "radiance.greater_mend": dict(
        digest="b0b8b3b158b41ac867b8e79bfa0c40a6198420caf52499ecd3bc9b2679c5d128", family="S2.restoration", rules=S2,
        covers="touch: Mend stabilization and acute treatment, heal max(0,3d6+SPI) within the recoverable ceiling and repair one identified structural injury; refined 5 m; mastered 3d8",
        blocked={"catastrophic injury": "D02"},
        program=dict(resolve="automatic", range_m=0, requirements=BASE,
                     effect=_eff("mend", 3, 6, spi=True, channel="structural"),
                     stages={"refined": {"range_m": 5}, "mastered": {"effect": _eff("mend", 3, 8, spi=True, channel="structural")}})),
})

# Batch S1b · single-target attack damage with typed on-hit riders (VII.3, VII.5, D01, D07, D08).
S1 = ("VII.3", "VII.5", "D01", "D07", "D08")
SPELLS.update({
    "frost.ice_lance": dict(
        digest="30fd1dbb99634d0bbd990d5818b5ccf6f7a8efac2474ab7b2daa2c2934f7fd6f", family="S1.single-target-damage", rules=S1,
        covers="2d6+SPI cold; on hit movement -2 m until the caster's next turn, not stacking; refined range 50 m; mastered -3 m",
        blocked={},
        program=dict(resolve="physical", range_m=35, requirements=BASE, effect=_dmg(2, 6, "cold"),
                     rider={"kind": "slow", "meters": 2},
                     stages={"refined": {"range_m": 50}, "mastered": {"rider": {"kind": "slow", "meters": 3}}})),
    "frost.water_jet": dict(
        digest="ec183a78d029f8bde28369f331182c389c273919d30ad18dc7ef352901af7a9a", family="S1.single-target-damage", rules=S1,
        covers="creature targets: 2d4+SPI bludgeoning from at least 5 L of nearby water; on hit push 2 m when declared feasible; refined range 25 m; mastered push 3 m",
        blocked={"object targets": "B-NONLIVING"},
        program=dict(resolve="physical", range_m=15, requirements=BASE + ["at least 5 L of water nearby"],
                     effect=_dmg(2, 4, "bludgeoning"), rider={"kind": "push", "meters": 2},
                     stages={"refined": {"range_m": 25}, "mastered": {"rider": {"kind": "push", "meters": 3}}})),
    "verdance.vine_lash": dict(
        digest="9ca3aaf3be35abe0b2286c67c819d873dd9cddf5cd0878c1c4906f02c1dac3f0", family="S1.single-target-damage", rules=S1,
        covers="2d6+SPI bludgeoning with an existing vine near the target; refined range 25 m; mastered alternative 'pull': 2d6 without SPI and pull 2 m when feasible",
        blocked={},
        program=dict(resolve="physical", range_m=15, requirements=BASE + ["existing vine near target"],
                     effect=_dmg(2, 6, "bludgeoning"),
                     stages={"refined": {"range_m": 25},
                             "mastered": {"alternatives": {"pull": {"effect": _dmg(2, 6, "bludgeoning", spi=False),
                                                                    "rider": {"kind": "pull", "meters": 2}}}}})),
    "frost.glacial_spear": dict(
        digest="ccd1ff8daf4e3933c436e41411d8efe911e86474293bb7467daaefd325cb8724", family="S1.single-target-damage", rules=S1,
        covers="creature targets: 3d6+SPI cold; refined +1 accuracy; mastered range 60 m",
        blocked={"penetration 2 against a physical ice component": "R-M8-02", "object targets": "B-NONLIVING"},
        program=dict(resolve="physical", range_m=40, requirements=BASE, effect=_dmg(3, 6, "cold"),
                     stages={"refined": {"accuracy": 1}, "mastered": {"range_m": 60}})),
})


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
