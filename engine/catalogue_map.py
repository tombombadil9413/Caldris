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
        "reaction: +3 defense against one incoming material, deflectable projectile (ranged weapon or propelled material spell); refined +4; mastered may protect a willing ally within 5 m",
        "material_projectile", _eff("defense", flat=3), {"effect": _eff("defense", flat=4)}, ALLY5),
    "flame.fire_ward": _ward("b08d52593e30d40ddf80a0a1d9ef9338d4e9f5535e2d02188d4b8bb3468addeb", "fire"),
    "frost.frost_ward": _ward("1eb98c6ca2aae92345c929171b9a3f1e6a537ca9f21bed31d60c17001be1fc37", "cold"),
    "stone.stone_ward": _ward("abf0de7388ce3f541d6802fd5ace8a0e3da9bdaccfb035f1521728caca34c3f3", "physical",
                              ["suitable nearby loose mineral"], "physical (bludgeoning, piercing, slashing)"),
    "verdance.bark_guard": _ward("b87b227bbb30594489bb6f38482dee6021c4c92afa5559f920e76c34ce8d8c8c", "physical",
                                 ["available plant matter"], "physical (bludgeoning, piercing, slashing)"),
    "radiance.radiant_ward": _reaction(
        "e7cdd1d51e46d31441fb5abb0e69e19225274c8d6691e6c15eaebbfd77224184",
        "reaction: absorb max(0,1d4+SPI) of the supernatural damage of one incoming damaging supernatural attack (a spell or a declared supernatural ability; never a mixed hit's mundane part); refined 1d6; mastered may protect a willing creature within 5 m",
        "supernatural_damage", _eff("absorb", 1, 4, spi=True, channel="supernatural"),
        {"effect": _eff("absorb", 1, 6, spi=True, channel="supernatural")}, ALLY5),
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
S1G = S1 + ("R-M8-02",)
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
        digest="ccd1ff8daf4e3933c436e41411d8efe911e86474293bb7467daaefd325cb8724", family="S1.single-target-damage", rules=S1G,
        covers="creature targets: 3d6+SPI cold only; the conditional penetration has no defined physical component, so it never applies (R-M8-02); refined +1 accuracy; mastered range 60 m",
        blocked={"object targets": "B-NONLIVING"},
        program=dict(resolve="physical", range_m=40, requirements=BASE, effect=_dmg(3, 6, "cold"),
                     stages={"refined": {"accuracy": 1}, "mastered": {"range_m": 60}})),
})


# Batch S3 · typed check modifiers and movement enhancement (VII.2 checks, D01, D07). The engine verifies the
# effect, skill, check context and non-stacking; the authored circumstance stays the adjudicator's declaration.
S3 = ("VII.2", "D01", "D07")


def _scope(skills, condition, contexts=("active",), use="duration", grant="bonus", exclusive=None):
    out = dict(skills=list(skills), contexts=list(contexts), condition=condition, use=use, grant=grant)
    if exclusive:
        out["exclusive"] = exclusive
    return out


def _buff(digest, covers, requirements, range_m, effect, scopes, stages, targets="self_or_willing", blocked=None):
    program = dict(resolve="automatic", range_m=range_m, requirements=requirements + ["authored target and limitations satisfied"],
                   effect=effect, stages=stages, targets=targets)
    if scopes:
        program["scopes"] = scopes
    return dict(digest=digest, family="S3.check-modifier" if scopes else "S3.movement", rules=S3, covers=covers,
                blocked=blocked or {}, program=program)


SHADOW = "Stealth relying on visual concealment in dim light or shadow"
SM = ["somatic", "mental"]
SPELLS.update({
    "umbra.veil": _buff(
        "7b7ecedfc164e9200dffe9300d20bea5d0ef1a1ab223cff9154071184735cfa0",
        "self: +2 Stealth relying on visual concealment in dim light or shadow, 10 min; refined also ordinary light while partially concealed; mastered 1 h; not with Mask Presence on the same check",
        ["mental"], 0, _eff("check", flat=2, seconds=600, channel="shadow"),
        {"shadow": _scope(["Stealth"], SHADOW, exclusive="veil-mask"),
         "partial": _scope(["Stealth"], SHADOW + ", or in ordinary light while partially concealed", exclusive="veil-mask")},
        {"refined": {"effect": _eff("check", flat=2, seconds=600, channel="partial")},
         "mastered": {"effect": _eff("check", flat=2, seconds=3600, channel="partial")}}, targets="self"),
    "umbra.mask_presence": _buff(
        "79f2b93e99287705db48fb803ad6f0610276cfa8fddf539e433ed38f74837db7",
        "concentration, self: +2 to pass unnoticed among observers with no specific reason to watch, 10 min; refined willing touched creature; mastered 1 h; not with Veil on the same check",
        ["mental"], 0, _eff("check", flat=2, seconds=600, channel="unnoticed"),
        {"unnoticed": _scope(["Stealth", "Deception"], "passing unnoticed among observers with no specific reason to watch", exclusive="veil-mask")},
        {"refined": {"targets": "self_or_willing"}, "mastered": {"effect": _eff("check", flat=2, seconds=3600, channel="unnoticed")}},
        targets="self"),
    "storm.sound_mask": _buff(
        "1a307998f1aef22bf5dac3694d86f2f436f6e000322fe98a5579dc70cc81d834",
        "self: +2 sound-based Stealth for ordinary movement, 10 min; refined willing touched creature; mastered 1 h",
        SM, 0, _eff("check", flat=2, seconds=600, channel="sound"),
        {"sound": _scope(["Stealth"], "sound-based concealment of ordinary movement; loud impacts remain audible")},
        {"refined": {"targets": "self_or_willing"}, "mastered": {"effect": _eff("check", flat=2, seconds=3600, channel="sound")}},
        targets="self"),
    "hybrid.wild_camouflage": _buff(
        "9a2038960448c7e9e9a9c2da77dc94fedeb92e22abe871188d23177f5cd41461",
        "willing touched creature: +3 concealment checks matching local vegetation, 1 h; refined ally within 5 m; mastered 8 h",
        SM, 0, _eff("check", flat=3, seconds=3600, channel="vegetation"),
        {"vegetation": _scope(["Stealth"], "concealment matched to the local vegetation by colour and muted scent; a change of habitat may negate")},
        {"refined": {"range_m": 5}, "mastered": {"effect": _eff("check", flat=3, seconds=28800, channel="vegetation")}}),
    "hybrid.scentless_passage": _buff(
        "b51e744800688899b8bcba5f0dd454094e4799c7505dcd9156e67c78bce181a1",
        "willing touched creature: +3 to checks against ordinary scent tracking, 1 h; refined range 5 m; mastered 8 h",
        SM, 0, _eff("check", flat=3, seconds=3600, channel="scent"),
        {"scent": _scope(["Stealth", "Survival"], "against ordinary scent tracking; powerful trackers may oppose")},
        {"refined": {"range_m": 5}, "mastered": {"effect": _eff("check", flat=3, seconds=28800, channel="scent")}}),
    "radiance.bless": _buff(
        "ca966476b42a588709b7ecc7ade69022ee23bf52b73476180c54f73d3e543255",
        "willing creature within 10 m: +1 to the next consequential resistance check within 10 min, expended on use; refined 20 m; mastered +2; never stacks",
        ["verbal", "mental"], 10, _eff("check", flat=1, seconds=600, channel="resistance"),
        {"resistance": _scope(["any"], "a consequential resistance check", contexts=("resistance",), use="once")},
        {"refined": {"range_m": 20}, "mastered": {"effect": _eff("check", flat=2, seconds=600, channel="resistance")}}),
    "radiance.clear_mind": _buff(
        "288faee83f53a063edb90f53191ff4ce389da8be8e33fd3b916589c3b9fe6c96",
        "willing touched creature: +2 to the next resistance check against fear within 10 min, expended on use; refined 10 m; mastered 1 h",
        ["mental"], 0, _eff("check", flat=2, seconds=600, channel="fear"),
        {"fear": _scope(["any"], "a resistance check specifically against fear", contexts=("resistance",), use="once")},
        {"refined": {"range_m": 10}, "mastered": {"effect": _eff("check", flat=2, seconds=3600, channel="fear")}}),
    "radiance.luminous_shroud": _buff(
        "9fabd10cdfcfe57c09ae8e3a1ba427cd561ae31e048efd0937dee082824cc821",
        "willing creature within 10 m: +2 resistance checks against hostile supernatural concealment of its surroundings, 10 min; refined glow may be dimmed (no mechanical change); mastered 1 h",
        ["mental"], 10, _eff("check", flat=2, seconds=600, channel="concealment"),
        {"concealment": _scope(["any"], "resisting hostile supernatural concealment of the target's immediate surroundings", contexts=("resistance",))},
        {"mastered": {"effect": _eff("check", flat=2, seconds=3600, channel="concealment")}}),
    "radiance.courage": _buff(
        "6a1757816f4717b7ddcbad1dce0d5038b39be5646dc8453a05258ee3628e56ce",
        "willing creature within 10 m: advantage on resistance checks against ordinary fear effects, 10 min; refined 20 m",
        ["verbal", "mental"], 10, _eff("check", seconds=600, channel="fear"),
        {"fear": _scope(["any"], "resisting an ordinary fear effect", contexts=("resistance",), grant="advantage")},
        {"refined": {"range_m": 20}}, blocked={"mastered additional willing creature": "R-M8-01"}),
    "storm.wind_step": _buff(
        "e940ef4c093c2e80587e118caa58dee744a4dad45117919beaa901b1d19f33e8",
        "self: movement +3 m for 10 min, not stacking; refined willing touched creature; mastered 1 h",
        SM, 0, _eff("stride", flat=3, seconds=600), None,
        {"refined": {"targets": "self_or_willing"}, "mastered": {"effect": _eff("stride", flat=3, seconds=3600)}}, targets="self"),
})


# Batch S4 · attack-side conditions (VI attacks, D01 advantage/disadvantage, D05 concentration, D07 reactions).
# "hostile" resolution is an INT spell attack against magical resistance (player ruling R-M8-05). Sight
# dependence is the attack's declared property.
S4 = ("VI", "D01", "D05", "D07", "R-M8-05")


def _cond(channel, flat=0, seconds=60):
    return _eff("condition", flat=flat, seconds=seconds, channel=channel)


SPELLS.update({
    "umbra.dread": dict(
        digest="d9ea3c3e3329b8f9f4c85cb5e7ec3063d3e06aac6398b15cad0ba61d8f07e94c", family="S4.attack-condition", rules=S4,
        covers="15 m, against magical resistance: disadvantage on the target's next attack roll within one round, then expended; refined 30 m; mastered also the next intimidation-resistance check, expended separately",
        blocked={},
        program=dict(resolve="magical", range_m=15, requirements=["mental", "target aware and not fear-immune", "authored target and limitations satisfied"],
                     effect=_cond("dread", 1, seconds=6),
                     stages={"refined": {"range_m": 30}, "mastered": {"effect": _cond("dread", 3, seconds=6)}})),
    "umbra.phantom_pain": dict(
        digest="f1ea90b79cff8f32ed674a00bfaf6bd05dac6d426ee6c144340000e4b9b067f2", family="S4.attack-condition", rules=S4,
        covers="concentration, 15 m, against magical resistance: -2 to the target's attack rolls and physically demanding checks for 1 min; refined 30 m; mastered -3",
        blocked={},
        program=dict(resolve="magical", range_m=15, requirements=["mental", "target can experience pain", "authored target and limitations satisfied"],
                     effect=_cond("pain", 2), stages={"refined": {"range_m": 30}, "mastered": {"effect": _cond("pain", 3)}})),
    "umbra.blur": dict(
        digest="c6e61bd50428c178cfa5320e80b1c312d18b32f62acbb6e1d4defbe72df379e0", family="S4.sight-defense", rules=S4,
        covers="concentration, self: the first declared sight-dependent attack against the target each round has disadvantage, 1 min; refined willing touched creature; mastered first two",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=MENTAL, targets="self", effect=_cond("blur", 1),
                     stages={"refined": {"targets": "self_or_willing"}, "mastered": {"effect": _cond("blur", 2)}})),
    "umbra.mirror_double": dict(
        digest="a8e8dcbb54aa8ccaea11bde5edcb9537e38087fa3a0255f854687fc37df137c3", family="S4.sight-defense", rules=S4,
        covers="concentration, self: the next declared sight-dependent attack against the caster has disadvantage, then the duplicate vanishes, 1 min; refined placement up to 5 m (no mechanical change); mastered withstands two; never stacks with Blur",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["mental", "somatic", "authored target and limitations satisfied"],
                     targets="self", effect=_cond("double", 1), stages={"mastered": {"effect": _cond("double", 2)}})),
    "umbra.afterimage": _reaction(
        "1595462d379478fb5906f94576a81303f6c6b521c83c8610e79c6db73fe9a376",
        "reaction, declared before the roll: disadvantage on one aware incoming sight-dependent attack; refined willing creature within 3 m; mastered within 10 m",
        "sight_attack", _cond("afterimage", seconds=0), {"range_m": 3, "targets": "self_or_willing"}, {"range_m": 10}),
})


# Batch S5 · fall reactions, named-group restoration and mana transfer (D02, D03, D07).
S5 = ("D02", "D03", "D07", "D08")


def _fall(digest, covers, requirements):
    absorb = lambda n: _eff("absorb", n, 6, spi=True, channel="event")
    return dict(digest=digest, family="S2.reaction-protection", rules=S5, covers=covers, blocked={},
                program=dict(resolve="automatic", range_m=10, requirements=requirements, effect=absorb(2),
                             reaction={"trigger": "fall"}, targets="self_or_willing",
                             stages={"refined": {"range_m": 20}, "mastered": {"effect": absorb(3)}}))


SPELLS.update({
    "storm.featherfall": _fall(
        "bc8b53987855ee7d8f88bac081d778697d3c4cc2780522e86c8e64159fb11574",
        "reaction to a declared fall: absorb max(0,2d6+SPI) of that fall's damage for a willing creature within 10 m; refined 20 m; mastered 3d6",
        MENTAL),
    "frost.water_cushion": _fall(
        "e094f64e67fe69ed59394d4e44f5db24181ce861c65533562db39d7ab01a93ae",
        "reaction to a declared fall: available water absorbs max(0,2d6+SPI) of that impact for a willing creature within 10 m; refined 20 m; mastered 3d6",
        MENTAL + ["available water positioned plausibly"]),
    "radiance.dawn_chorus": dict(
        digest="1f2335b2481924c2297153c5330874f853123f0d94d58c4cb802acd4f1078166", family="S5.group-restoration", rules=S5,
        covers="up to 4 distinct declared willing living creatures within 15 m: each Mend-stabilised and restored max(0,2d6+SPI), rolled and SPI-scaled per creature, within the recoverable ceiling; refined 25 m; mastered 6 creatures",
        blocked={},
        program=dict(resolve="automatic", range_m=15, requirements=["verbal", "somatic", "authored target and limitations satisfied"],
                     effect=_eff("mend", 2, 6, spi=True, channel="acute"), group={"max": 4},
                     stages={"refined": {"range_m": 25}, "mastered": {"group": {"max": 6}}})),
    "arcane.mana_transfer": dict(
        digest="7a3d305be3732875b53ed31b1ad1660b496bec27beb2f514e9fd6fca2781a59e", family="S5.mana-transfer", rules=S5,
        covers="touch: move a chosen 1..max(1,4+SPI) personal MP, beyond the casting cost, to another willing Kindled creature without exceeding its maximum; refined 5 m; mastered limit +4",
        blocked={"reservoir recipients": "B-NONLIVING"},
        program=dict(resolve="automatic", range_m=0, requirements=BASE, effect=_eff("transfer", flat=4, spi=True),
                     stages={"refined": {"range_m": 5}, "mastered": {"effect": _eff("transfer", flat=8, spi=True)}})),
})


# Batch A1 · instantaneous area damage under player ruling R-M8-01: declared exposure, independent dice per
# target, SPI once per target, a separate attack roll per target, D08 per target.
A1 = ("VII.3", "VII.5", "D01", "D08", "R-M8-01")


def _area(digest, covers, rng, dice, channel, shapes, size, stages, req=(), blocked=None, area_extra=None):
    area = dict(shapes=list(shapes), size_m=size, **(area_extra or {}))
    return dict(digest=digest, family="A1.area-damage", rules=A1, covers=covers, blocked=blocked or {},
                program=dict(resolve="physical", range_m=rng, requirements=BASE + list(req), effect=_dmg(dice[0], dice[1], channel),
                             area=area, stages=stages))


def _radius(n):
    return {"area": {"shapes": ["radius"], "size_m": n}}


OBJECTS = {"object targets and material consequences": "R-M8-03"}
SPELLS.update({
    "flame.fireball": _area("c5e4fcf13d8593814a4be5538246d8b640feb3f1efd5b4135b99c29eca8284ca",
        "40 m, 5 m radius: each exposed creature, own attack and 3d6+SPI fire; cover and friendly fire apply; refined 7 m; mastered 4d6",
        40, (3, 6), "fire", ["radius"], 5, {"refined": _radius(7), "mastered": {"effect": _dmg(4, 6, "fire")}}, blocked=OBJECTS),
    "flame.inferno": _area("50f0bc72c62f2652ec1317288983ac65f3cbbb3879f9a164cbd2dbd1f34c88e4",
        "50 m, 8 m radius: 5d6+SPI fire per exposed creature; refined 10 m; mastered 6d6",
        50, (5, 6), "fire", ["radius"], 8, {"refined": _radius(10), "mastered": {"effect": _dmg(6, 6, "fire")}},
        blocked={"ordinary ignition": "R-M8-03"}),
    "arcane.force_cataclysm": _area("03480f6d072afed0788b7a3d486a92650348aa11a2600449731aa7edbe309419",
        "60 m, 10 m radius: 8d6+SPI force per exposed creature; refined 13 m; mastered 9d6",
        60, (8, 6), "force", ["radius"], 10, {"refined": _radius(13), "mastered": {"effect": _dmg(9, 6, "force")}},
        blocked={"structural consequences": "R-M8-03"}),
    "frost.glacial_silence": _area("6a532c124304220a2e4ef88d4f06abd153520009eaf7aad4d50fd57aa03a4ee2",
        "60 m, 12 m radius: 8d6+SPI cold per exposed creature; refined 15 m; mastered 9d6",
        60, (8, 6), "cold", ["radius"], 12, {"refined": _radius(15), "mastered": {"effect": _dmg(9, 6, "cold")}},
        blocked={"freezing exposed water": "R-M8-03"}),
    "hybrid.hail_squall": _area("7bf1d86d4cbd258ccec4e58cb0b5be47a1a1ebb53ffaa71a918a9c7d72763996",
        "30 m, 5 m radius with moisture: 3d6+SPI cold per exposed creature; refined 7 m; mastered cone or circle",
        30, (3, 6), "cold", ["radius"], 5, {"refined": _radius(7), "mastered": {"area": {"shapes": ["radius", "cone"], "size_m": 7}}},
        req=["moisture available"]),
    "frost.avalanche": _area("8388bdf46784e09ad5bc5d91e76efb06ad639f39b862062dd31021103ee54a29",
        "40 m, 8 m radius with sufficient snow or ice and slope: 5d6+SPI cold per exposed creature; refined 10 m; mastered narrower downslope path",
        40, (5, 6), "cold", ["radius"], 8, {"refined": _radius(10), "mastered": {"area": {"shapes": ["radius", "line"], "size_m": 10}}},
        req=["sufficient snow or ice with slope or elevation"]),
    "storm.skybreaker": _area("069c602fd1175a73f96c12ac72fa3286047e906620cd5da7eb1ac9d647050d54",
        "80 m, 12 m radius: 8d6+SPI lightning per exposed creature; refined 15 m; mastered 9d6",
        80, (8, 6), "lightning", ["radius"], 12, {"refined": _radius(15), "mastered": {"effect": _dmg(9, 6, "lightning")}},
        blocked={"ordinary ignition": "R-M8-03"}),
    "storm.tempest": _area("31441265ab4b40ea3ecc0853f53a5059a94a7eb82d99069da24e5dc203d73bd9",
        "50 m, 8 m radius: 5d6+SPI lightning per exposed creature; refined 10 m; mastered 6d6",
        50, (5, 6), "lightning", ["radius"], 8, {"refined": _radius(10), "mastered": {"effect": _dmg(6, 6, "lightning")}},
        blocked={"debris displacement": "R-M8-03"}),
    "storm.lightning_bolt": _area("29c5be465232a209f9c1a04c61cddaaf3f682bfac282ccf0bcbb3bfc07ecc76a",
        "40 m, line 20 m with line of effect: 3d6+SPI lightning per exposed creature, never twice; refined 30 m line; mastered 4d6",
        40, (3, 6), "lightning", ["line"], 20, {"refined": {"area": {"shapes": ["line"], "size_m": 30}}, "mastered": {"effect": _dmg(4, 6, "lightning")}},
        req=["line of effect"]),
    "stone.fault_strike": _area("847dbb425d0c52eef18b4bef78f19b3f6d1fdc4d9ff6cf9a50e536d2c8ff6e18",
        "30 m, line 15 m along ground: 5d6+SPI bludgeoning per exposed ground-connected creature; refined 20 m; mastered 6d6",
        30, (5, 6), "bludgeoning", ["line"], 15, {"refined": {"area": {"shapes": ["line"], "size_m": 20}}, "mastered": {"effect": _dmg(6, 6, "bludgeoning")}},
        req=["exposed creatures are ground-connected"], blocked={"collateral structural hazards": "R-M8-03"}),
    "stone.earthshatter": _area("6f9b451e5fb7d88eec9af24380ab66085924655d09b6a049a516b5dccadf454e",
        "60 m, 12 m radius of ground: 8d6+SPI bludgeoning per exposed ground-connected creature; refined 15 m; mastered 9d6",
        60, (8, 6), "bludgeoning", ["radius"], 12, {"refined": _radius(15), "mastered": {"effect": _dmg(9, 6, "bludgeoning")}},
        req=["exposed creatures are ground-connected"], blocked={"structural consequences": "R-M8-03"}),
    "storm.lightning_chain": _area("b6c337a56f60fef94d4818284efc82d83ff81e451184a7d82d6d215d8c347de9",
        "25 m: up to two creatures within 5 m of each other, separate attacks, 2d4+SPI lightning each, never the same target twice; refined 35 m; mastered separation 10 m",
        25, (2, 4), "lightning", ["chain"], 5, {"refined": {"range_m": 35}, "mastered": {"area": {"shapes": ["chain"], "size_m": 10, "max": 2, "separation_m": 10}}},
        area_extra={"max": 2, "separation_m": 5}),
    "flame.combustion_pulse": _area("3162d7d2a30c428ce3bd08105ae61d62b0138bb7cded293cac56f1e31c6fd325",
        "20 m, 3 m radius, not through walls: 3d6+SPI fire per exposed creature; refined 30 m; mastered narrower cone",
        20, (3, 6), "fire", ["radius"], 3, {"refined": {"range_m": 30}, "mastered": {"area": {"shapes": ["radius", "cone"], "size_m": 3}}},
        blocked={"ignition of unattended material": "R-M8-03"}),
})

# Batch R1 · spell restraints under ruling R-M8-05: hostile attack against magical resistance, a linked
# restraint condition ended by concentration, expiry or an opposed escape. Destroying a restraint by damage
# needs the R-M8-03 object adapter and stays blocked until it exists.
R1 = ("D01", "D05", "D07", "R-M8-05")
BREAK = {"attribute": "STR", "skill": "Athletics", "feasibility": False}
SLIP = {"attribute": "AGI", "skill": "Acrobatics", "feasibility": True}


def _restraint(digest, covers, rng, refined_rng, condition, hp, mastered, req, blocked):
    r = dict(condition=condition, escapes=[BREAK, SLIP], **({"hp": hp} if hp else {}))
    return dict(digest=digest, family="R1.spell-restraint", rules=R1, covers=covers, blocked=blocked,
                program=dict(resolve="magical", range_m=rng, requirements=BASE + list(req),
                             effect=_cond("restraint", seconds=60), restraint=r,
                             stages={"refined": {"range_m": refined_rng}, "mastered": mastered(r)}))


def _more_hp(n):
    return lambda r: {"restraint": dict(r, hp=dict(r["hp"], base=r["hp"]["base"] + n))}


DESTROY = {"destroying the restraint by damage": "R-M8-03"}
SPELLS.update({
    "arcane.arcane_snare": _restraint("4b3ca6b770adabe262a56364dc28c1052ba5c891ac477b39c8399e12f9b76b8f",
        "concentration, 20 m, against magical resistance: force restraint, the target is restrained for 1 min; escape STR+Athletics or a feasible AGI+Acrobatics against the caster's INT+current+affinity; restraint HP max(4,12+SPI) recorded; refined 30 m; mastered HP +5",
        20, 30, "restrained", {"base": 12, "min": 4, "spi": True}, _more_hp(5), ["target is not an enormous being"], DESTROY),
    "frost.ice_prison": _restraint("dd67add6205b1e78993487fe42b1ada632e74077a92d8fe7281e628f3ae7e010",
        "concentration, 20 m on a suitable surface, against magical resistance: encasing ice restrains for 1 min; escape as ruled; ice HP max(4,12+SPI) recorded; refined 30 m; mastered HP +5",
        20, 30, "restrained", {"base": 12, "min": 4, "spi": True}, _more_hp(5), ["target on a suitable surface"], DESTROY),
    "stone.stone_snare": _restraint("737aa5d09ecbc8d69a22056cbac5ef9583a88159cdcce1a5f897457211f06755",
        "concentration, 15 m on mineral ground, against magical resistance: mineral restraints restrain for 1 min; escape as ruled; barrier HP max(3,8+SPI) recorded; refined 25 m; mastered HP +4",
        15, 25, "restrained", {"base": 8, "min": 3, "spi": True}, _more_hp(4), ["target on mineral ground"], DESTROY),
    "verdance.root_grip": _restraint("b214bbb2ecc3214159521bc326ead1c5fe8604f19411bd6731387c25b194a38d",
        "concentration, 10 m near living roots, against magical resistance: movement halved until escape, 1 min; refined 20 m; mastered restrained instead where the DM declares roots sufficient to restrain, otherwise halved",
        10, 20, "hampered", None, lambda r: {"restraint": dict(r, condition="restrained", when="roots sufficient to restrain")},
        ["target near viable living roots"], {}),
})

# Batch O1 · sight holds with spirit escapes, round durations, displacement (R-M8-05 hostile vs magical resistance).
O1 = ("D01", "D05", "D07", "R-M8-05")
WILL = dict(attribute="SPI", skill="Spiritual Attunement", feasibility=False)   # "SPI + relevant resistance skill"


def _hold(digest, covers, rng, refined_rng, req, condition, escapes, effect, mastered, blocked):
    return dict(digest=digest, family="O1.sight-hold", rules=O1, covers=covers, blocked=blocked,
                program=dict(resolve="magical", range_m=rng, requirements=req, effect=effect,
                             restraint=dict(condition=condition, escapes=escapes),
                             stages={"refined": {"range_m": refined_rng}, "mastered": mastered}))


def _rounds(n):
    return dict(_cond("restraint", seconds=6 * n), rounds=n)


def _displace(digest, covers, channel, flat, blocked):
    return dict(digest=digest, family="O1.displacement", rules=("D01", "D07", "R-M8-05"), covers=covers, blocked=blocked,
                program=dict(resolve="magical", range_m=10, requirements=BASE + ["target is not of huge size or mass",
                                                                               "displacement stays within the current place"],
                             effect=_eff("displace", flat=flat, spi=True, channel=channel), stages={"refined": {"range_m": 20}}))


OBJECT_PAIR = {"mastered: moving two loose objects": "R-M8-03", "objects as targets (willing objects automatic)": "R-M8-03"}
SPELLS.update({
    "umbra.blindfold": _hold("6b5e324be90f7fdbd62af343f3aa53709e7cb373eb7c226bfad80ccee6e279d8",
        "15 m against magical resistance: the sighted target cannot see for 1 round (its sight-dependent attacks at disadvantage, sight-reliant checks impossible); no escape authored; refined 30 m; mastered 2 rounds",
        15, 30, BASE + ["target is a sighted creature"], "unseeing", [], _rounds(1), {"effect": _rounds(2)}, {}),
    "umbra.misdirection": _hold("db318052d72c15f2ef8f543de22e9321978805fe54ed61afcc80af0c90d8fccd",
        "concentration, 30 m against magical resistance: disadvantage on sight-dependent attacks, navigation and locating creatures, 1 min; escape (action) SPI+Spiritual Attunement against INT+Umbra+affinity; refined 60 m",
        30, 60, MENTAL, "misdirected", [WILL], _cond("restraint"), {},
        {"mastered: a second creature resolved separately": "ENG-MULTIHOLD"}),
    "umbra.nightmare_prison": _hold("904eb8fbe88870b92a83a1a2ee4303c1285d26c006bb3f1abacf5fcb20cdd0fa",
        "concentration, 15 m against magical resistance, not fear-immune: cannot see real surroundings, disadvantage on all attacks, 1 min; escape (action) SPI+Spiritual Attunement against INT+Umbra+affinity; refined 30 m; mastered alternative 'visual_prison' ignores fear immunity and only blinds",
        15, 30, BASE + ["target is not immune to fear"], "nightmare", [WILL], _cond("restraint"),
        {"alternatives": {"visual_prison": {"effect": _cond("restraint"), "requirements": BASE,
                                            "restraint": {"condition": "unseeing", "escapes": [WILL]}}}}, {}),
    "arcane.force_push": _displace("3ae346b6c86d6c64d8206ee2f28879156154b75ac644d2d512e4b0b40733dfc5",
        "10 m against magical resistance: push a feasible creature exactly max(1,2+SPI) m, no damage; refined 20 m",
        "exact", 2, OBJECT_PAIR),
    "storm.gust": _displace("cdc4f0b53f7b562f760138fe1908fa23ee678a5203039c952bb9131482c968a2",
        "10 m against magical resistance: push a feasible creature up to max(1,3+SPI) m, no damage; refined 20 m",
        "up_to", 3, {"mastered: moving two lightweight objects": "R-M8-03", "objects as targets (willing objects automatic)": "R-M8-03",
                     "environmental damage from the displacement": "R-M8-03"}),
})


# R-M8-04: spells whose authored delivery is an explicitly material, deflectable projectile.
MATERIAL_PROJECTILES = frozenset({"stone.stone_dart",     # "Propel available pebble"
                                  "verdance.thorn_dart"})  # "Propel existing thorn or seed"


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
