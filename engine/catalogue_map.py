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


# Batch P1 · manufacturing plans (master spec IX, D11). Each reviewed recipe is pinned by the sha256 of its stored
# authored row; the plan is derived from that row's own fields when the recipe is used, never by scanning the
# catalogue. Global rules supply the outcome policy: severe failure loses inputs, exceptional and extraordinary
# success improve quality within material limits; the crafter chooses target quality at the authored DC offsets.
# Generated by review/m8/gen_production.py; an unknown skill or any nonstandard term is left out (fails closed).
EXACT_BATCH = "listed inputs and work apply to exactly the listed output quantity; no general additional 60% discount for nonalchemy"
CRAFT = {}  # recipe id -> sha256 of catalogue_source; filled below


# BEGIN GENERATED CRAFT PINS
CRAFT.update({
    "recipe.armor.boiled_leather_cuirass": "5c89d1cf09a95bce8eab751b0f9ae3b8e8df684bd0d50547adf47192ff7df68f",
    "recipe.armor.brigandine": "946ebcaf72a14b9df563d3a95a6e0830f13f76b5c2aa57e5a83f2c4f2b9fcf1c",
    "recipe.armor.chainmail": "8028f1f282d75db4e9750111efd4edd25143d3097d445441590d44672d1d2104",
    "recipe.armor.clothing": "8bcd6be4c9dc20e558c3438ef18eebac3ac1cef71e56f11a21352e1c9451ffaf",
    "recipe.armor.coat_of_plates": "a8c6ad2510c42009ee0bcf9e976462367f5b9a625f6849d436854460ffadd772",
    "recipe.armor.full_plate": "1012a007e8597e1f77bee0e41c4dcbfd467951277330e04ada9204829e856b39",
    "recipe.armor.gambeson": "e0bd90fc950ef0019a91a37ab1fd35d6a53f8a254f11c2351dde5348f6ca9e7a",
    "recipe.armor.half_harness": "6eb427ba0744d867dda5dc7fc07dcb3f35419416c966097f0acfce18847504ad",
    "recipe.armor.hide_jerkin": "34effcc17676b98a6e597d85cf1013b22ad295e2531bdb79eff518efe144e645",
    "recipe.armor.lamellar_cuirass": "c37cd9f084c165b6a733eba41093d92f248365ce97bf279ec2156fa016a28b96",
    "recipe.armor.layered_felt_armor": "1061c8458ed1b4d05ee3848cb36da90e7171735e78cae3f97eaf572b85e793a1",
    "recipe.armor.leather": "af6ffb5d26d45c9bbcd0768ad5f2b0a21b564bbec6a9f5cfdafbbebc2ef23c6b",
    "recipe.armor.mail_hauberk": "30ecceb6837413f9e832f84716e4353c58bbfe6fc8606b595ead39f86ed107cb",
    "recipe.armor.mail_shirt": "bd99d6fea1f910b360cca32772b122c626b1410a6cbd004e5bd22c85559efd58",
    "recipe.armor.padded_coat": "5eb9f701a6cefca21124b61e115875c6420f3f4e68ce96737a4d0884e8d08452",
    "recipe.armor.partial_plate": "16c3830266afb98d95c57f683c0de3158fe73aaa130d43801b3fb997aad75b03",
    "recipe.armor.quilted_vest": "dcd76b992a048277af0e6f3b5a7017914fa88b94448fd9db50b8c87862e3269d",
    "recipe.armor.reinforced_leather": "ca90cd2ad776544648cf02fd4c05e5eacbce33cd4b99f00e1fba2b3b62dbde7c",
    "recipe.armor.scale_vest": "c708695899a3be0815129d5cd342e4092e75497da6e2f712b3cbc973724ab6f5",
    "recipe.armor.segmented_harness": "6e0b9183f454c63a8b30d45db7ee7ba7c03fa63759fa2b9a4a8e5233dac82154",
    "recipe.armor.studded_leather_coat": "b3a4f578bb23d348062388ce6c715a358a53692d1cf55cade730048d95209c55",
    "recipe.armor.tournament_harness": "1dff8c6300bafede928abfb083b0e3544092965ec43735eade5142bda3c0293b",
    "recipe.focus.aquamarine_sphere": "e09ac9731569e66a77d8811ff9d8902a71a10300d236acdf6fd14a743680e4c2",
    "recipe.focus.arcane_lens_sphere": "bab580e806ea102ad02c563b619bc762656c30008fb3d335846bcfbabf2169e1",
    "recipe.focus.ash_channeling_staff": "9430d9f40cc54b866da3e76d3a9e2a3e52138ed8dc3e68a6258d0fea5f096461",
    "recipe.focus.basalt_rod": "172a2fcebfc5f9f6e9d3c934e43a5571c02555d93af2b5f8c7e061150098810c",
    "recipe.focus.blackwood_shadow_staff": "533462cce2d71b64d4c83909c648376aeb0281f70d127bffb2d40b25f1f21670",
    "recipe.focus.blank_practitioner_grimoire": "67828f670184eff354045b1afd6c2b07b28036195545ae6cd24a43eb8a4834a9",
    "recipe.focus.botanical_folio": "d6adf5d191f89fff08e871e54b6b02670380c1e9c51cd0bbb965d8482681d35a",
    "recipe.focus.bronze_ritual_bell": "da7d3ba62df7151c123ef84e2456df4b23da17c63ea1f141c4ba9a4531176cbe",
    "recipe.focus.clear_quartz_sphere": "e0ba6bb720ac581f4af21d2662941f1801da113a01f3fb18e76fbe8997c8bef9",
    "recipe.focus.copper_ritual_bowl": "1ae65823b9d0d572c1e1314a2bc32988c80b34334374ee8529fd34a363eebb7c",
    "recipe.focus.copper_storm_wand": "b45838ab8f831622e482444fb99235d310c9ba3c8c89c6bc9c319b900cb76029",
    "recipe.focus.crystal_binding_lattice": "b2bffac6e11ca02ec46d0404b8cbf8439127c2f43e0c70912d4f9ac527636e79",
    "recipe.focus.emberglass_rod": "e69083c81a6965ac3353d44f146b0f3cb74f954548767fe9bdb87435e07f190d",
    "recipe.focus.ice_quartz_wand": "1034e0606c7f8c5249ebb76a3ace0cc39a63280a0d11badd183c6e1d3e6d5c90",
    "recipe.focus.iron_geomantic_scepter": "c41f42ef726dc91165a8267c96037b137f9fa9d6c49a5200110497b8f4d501ae",
    "recipe.focus.ivory_control_scepter": "3a071886e9d6cb91352f215dca48c2db66a620b6856de1771a8b781618f530a8",
    "recipe.focus.livingwood_wand": "e87efbcea5312b4d48b6bb7086ae1b890ef50fb09a2626e0f924366c6d0dacdd",
    "recipe.focus.obsidian_meditation_talisman": "2720d2c17ac165ef3b22927a82154ab8e7a69b5145e8f2631f0472e8dfbe5300",
    "recipe.focus.obsidian_scepter": "d856b898f96ef6dc236dab875ed0c4dc851edc1e6c4bd22637c537a40c2ca4ba",
    "recipe.focus.prismatic_wand": "8503505cdac233b887e8af1ae9803168c836dda10743e1a1a81d14b7efa9ef73",
    "recipe.focus.quartz_mnemonic_talisman": "db2bfb7f53de891cd1c802dcc70585d6dfbe7c7226dca9739d6cbabcccb3ba65",
    "recipe.focus.research_folio": "c41780b27939f0b02e0815162472813527f23eee72dd935aa7979438f914c55b",
    "recipe.focus.resonant_sphere": "5ba3f696ea88915e194064bbb159b94b21b3ed8b4896bbc85b6005fa61257a97",
    "recipe.focus.silver_prayer_talisman": "5f9a4aa3517230b4940e409e17160267174e529e51c79cd96e8df7befe53856f",
    "recipe.focus.silver_purification_scepter": "16af7e33d285746d2b566448d835ca768292d59bfcf7146d0ceb686f45aea946",
    "recipe.focus.smokestone_sphere": "80ea3dd0f1acf650ad8d202c1e8fe8f6e93d8943857aed16e17b2f147e5eb245",
    "recipe.focus.stone_binding_tablet": "3e06a6c7bea9dd5ae3a213b55f6f92f9973813cb5058e5b98c4f11bb464de21e",
    "recipe.focus.sunwood_healing_staff": "b6caf9bef3bdacb83c47fe79a40c0ed03a3a249214b1de392d0359d9e542d5a0",
    "recipe.focus.willow_precision_wand": "cb160bf16651333b417d2ff9672f4f02c8e3b8cc91d06affdb63e63b501859f8",
    "recipe.focus.yew_ritual_staff": "d88b0cc1a0037d1f957b1da7c67a21496aee40bd2e13d28974a14700db600e7c",
    "recipe.item.arrow": "ff13152ceeb12a3333569f7b90a115a53ecd680e0eec0786de55be82cf8b6c00",
    "recipe.item.backpack": "9d1e5dc9fcd581bc1caf75902264e48ee4c7caf86758231d5e5302b7d69dfbf2",
    "recipe.item.barrel": "dab64c204143932c04363bc131fbccbfe7020eb39a4b4fdf3f950db93a8979e1",
    "recipe.item.bedroll": "0a64cfd16b2e405aa137c159b9c223f03c3334b6d71614cf633723aeb94d42cc",
    "recipe.item.belt_pouch": "ef1d21e163fa7cf3b9b4b2b6c9e20b65369372ddbd95ac09cb5ffdd6132011d3",
    "recipe.item.blank_ledger": "da0aab7e3d7427a6c91b7311f224f58c2ac71f8deae7a567ba06d63137a2f397",
    "recipe.item.blank_notebook": "f4617fb3dcb603cdc265afa38800f07bb520fb8e326b0f9f87d838679340adc9",
    "recipe.item.blanket": "84a6038bf9ede4b807653a3cf75e2f9348caabcadbe75c3a5669c2b6bc4141bd",
    "recipe.item.bowstring": "7d78158b4ce505a0742dd539cf776ddecd8e61e2a86346593ef399f6f42eb157",
    "recipe.item.canvas_sack": "c2e1c1f46fc45277908a6cc1ebaa286930d3ef698775cde1dcd57d8cdd6fef7c",
    "recipe.item.clay_jug": "dd8c023b0fe04285018197a4dab49cd671e93d5d5afe9189d6150d8874564413",
    "recipe.item.clean_dressing_bundle": "aecb7369d9c79e0585de42b615c7987b77881cc2545b5bb8d12396bf02ed0622",
    "recipe.item.crossbow_bolt": "9a2562ffd891cc28f1de70e9fa8e3280212d775d1622ee8b3ecb02d521c400d1",
    "recipe.item.formal_robe": "a52907188c59675e3f151f93aecda6b19be5b1e1aa7cc9d3e02a4fd72a86e608",
    "recipe.item.fur_lined_coat": "afaf358006df609615dd775d2ac01ffecdfffce993a9e979478facf4a9d752a1",
    "recipe.item.glass_bottle": "67d7246cb2b1f9739cfbd4599fa55c1cd70721401d98fd43ea456ccbe227c930",
    "recipe.item.glass_vial": "32665ceafbedd137843e3b35729575bfad46279fb22501e6a59d470945040133",
    "recipe.item.grappling_hook": "7ec0c9ca65e822af777c801c8fb623eba09f5727e86690714dd14e05e31891b7",
    "recipe.item.hand_crossbow_bolt": "01a3195f2ad161bde6c4c56a6b44f37c0e0773c5a5decd3e7ec647e8b120b46f",
    "recipe.item.hemp_rope_10_m": "a42965a6d5d6b8e511b656bc8788c6f491c7e8e87d8ffb7750992910f48656d0",
    "recipe.item.hemp_rope_30_m": "33cfab3c4ce3c1f32ce3588ad2bbf19a2bb190ac32025192d14117d87742b530",
    "recipe.item.hooded_mantle": "19d1226b09777ccf6deb8a11dc25c7a773ad5ede85e35e21a8546296dab495a1",
    "recipe.item.leather_belt": "1a7712495e5ef8639b89532539514a7654e1825fa8e0a67de1b7315c6ffbb2a2",
    "recipe.item.leather_boots": "dc93296fad8d11401440cce6361427d1aa66abf5938669355465bdbd5bbdcca5",
    "recipe.item.linen_bandage_roll": "6ed3105ff33217327c2218e042b39150e5da17841738199ffeac4752b90b9bba",
    "recipe.item.linen_shirt": "7639f7453c1643d99e6ab3d4f3e083f2637ec0fddd7acd098edda2d88c8989a0",
    "recipe.item.lockbox": "436453daa9815e2068e29c73a2acf1b4e575a9a4d55463bacbe53739429fc1e1",
    "recipe.item.mortar_and_pestle": "bef84dd1e72548b7b6b266c4dc80d57a1a6642468d84920318167dcdd06167ab",
    "recipe.item.one_person_tent": "80314ca968c9074b6700082d94734c3d7048a21a4705dd335a67416626f3f77d",
    "recipe.item.scroll_case": "fe1a6e6b8adf281ff91b752f2d22b811148c7f8a9cda79bbc6007bb77414894f",
    "recipe.item.silk_scarf": "205bd949788759b2c0ef626bcc01c75e9aebea5e02aca3c0c5e8b12b56a296da",
    "recipe.item.sling_stone": "014fc6f260aeb94d23e1d2039c4c55368d00d4dc0ba530ea5c17aff97666b043",
    "recipe.item.small_chest": "107512fdddb0f1e79a27696bc1d2daf4e10497807504936668e49414f170ae61",
    "recipe.item.smith_hammer": "0eb5c50b37817e936daff20d1be5db7b59fabb92b20a23459aa91116e8c0a8b2",
    "recipe.item.soft_shoes": "3d8f91ce2b8a65fd12544d6814d90a92c2922d8e164af657c96abb392113e302",
    "recipe.item.splint_set": "a3827f4c578de6b6f6009345168a189d7882bc620b1f3ae71838a15c6f367d6c",
    "recipe.item.tarp": "371eaf6cdc065154c84590ace360e20152eb2242854563e64a0a7830ed4a59ab",
    "recipe.item.tent_peg_set": "3867dd8ce85b4b5e80a686e78c12741fb6db74991a2ae8db3d640dac4e6620e9",
    "recipe.item.torch": "50621e240bc11b6035b9b8c00adfd0f77d4ece5775fa63dae389b6a22adb6149",
    "recipe.item.travel_cloak": "8f50a19d35fa6c55f3bf65ef84f92accbfdc75b4533269fb0e6e56254689776e",
    "recipe.item.travel_trunk": "b7e5cf2238efde17751ea60a2f39df090edcf68ac9264354fecd21652cce65fe",
    "recipe.item.two_person_tent": "56122a660ee7669fbebecc06a9324c3dfd812ebaab9ec5944b5d5f5ada47f50c",
    "recipe.item.walking_pole": "8f4e3d21bda5d388c041f3fcccadc9412ccf6c6240f937610af24bc331ac2a4b",
    "recipe.item.waterskin_empty": "9933c17bfa121c7d63d8768201b47d8a8241cb86bffb4e19f15fc8507d99fd07",
    "recipe.item.wicker_basket": "d005f79d9be7ff145b7545ee5f656ae28a949a8926e5cc203d10ff6ff45266ec",
    "recipe.item.winter_mittens": "315ca5d3d5de2227ccd6e0898f34a7662b338d2a312bfaa047331e06d603f56c",
    "recipe.item.wool_cap": "9f2424ecf9065ac63c342fcbf5bf713e6c82fe58bb0f4538fd28f8447ca02b36",
    "recipe.item.wool_trousers": "d69dd67e851d0a01e62b3342699d5e1d4827468cd889c83d0e886914f6caec02",
    "recipe.item.work_gloves": "dde8bcf27268aa245e086a950ccd6e39ed295a1773ee3429bd9ed22f7f8e4396",
    "recipe.item.work_tunic": "d1d107c32e82bc0129425fafce49cdc2c3e12fc0ac0a5e266559d826c2708de0",
    "recipe.shield.buckler": "680177261d11485552ef886f14009a6510db0821afdd6001ead9c6b7c02ee475",
    "recipe.shield.heater": "7e25a87d5554507131ad4ea74af147e1b3c624af8bb88f768dbaaf279e63ccdd",
    "recipe.shield.hide_shield": "c631c1d1751a097e9b2bd5bca2d3eb23b45861b8f808da6ec249dbd4f5c4cf23",
    "recipe.shield.kite_shield": "6bdb248b278937d13c8fd9ab343d2250ce50ea764678220b612f39abefb272fb",
    "recipe.shield.pavise": "b3ed6abfe48efc82e7bc06331e7dfb349e93b1d01991d0e119f5d76c3ddb568c",
    "recipe.shield.round": "c67ffe08f50b334d60db49a615f79474bc6c0663eb061aa869cb8edbf8199375",
    "recipe.shield.tower": "e0302708b0ee972c2b26ea71e0e2b6c02644e24d220627cf695acfc66bb2387e",
    "recipe.shield.wicker_shield": "10dd01ca1ce9e58989c1a4ea313c16163672efcbe470ee155833e6d0b01e6df7",
    "recipe.weapon.bardiche": "bcb6810b3ab6acd85286fabc235e83d7dc5331775166121fea4c9e5d9713b900",
    "recipe.weapon.battleaxe": "81786074e35933a7d04a55126a218557d715d7d13fefe3cece1c36ede4664bc5",
    "recipe.weapon.boar_spear": "5c5bebf65465ec43a954d34561e563d167e883cb2303ecf3bba1989d1de78554",
    "recipe.weapon.club": "206ef5777314fa9c9d9b68465404d4220d086f030a275178b0257d04c154e9c5",
    "recipe.weapon.composite_bow": "f10d9874746c8b5d9d8724f33626ab78f8cdd8f2a60fdc169f53854d5d5dd16e",
    "recipe.weapon.cudgel": "aea3236e1d6a078e998cff13ac00cef71444a9515a4d1a0094000d48beae1ad3",
    "recipe.weapon.cutlass": "f6cc960f3774e6dfd18d9cf4611402f8a8cbd7bc30033117be964bd3bcbe8299",
    "recipe.weapon.dagger": "d57137d714e3ea63d29c68f4bdc7111eb14a791011e1c658a6ad290adaaf4082",
    "recipe.weapon.estoc": "71ec0c0955b29844b0e0d8712aa7ba69849cbe3fafe2fa2e315f22e3d05fca6d",
    "recipe.weapon.falchion": "e1aa3e07f60a28305904d43f3045878e86487af31d164e996c6689b551975b12",
    "recipe.weapon.glaive": "f81f71bccfdd938f274b9fe5de16c3190656699d6a85bffd71b6ec41e0e967f3",
    "recipe.weapon.greataxe": "f913e9ccdf804f1536311f511c7f9e262aa344e90b90ffe14944251dbc5e8178",
    "recipe.weapon.greatsword": "a4e66493e25deb6f6a6bb35044402ba45ac0024b4f95bc81890db7c02c15bfdf",
    "recipe.weapon.halberd": "95b23592d0065093598ab93d538ad722c0b83276f9694cb040dc0a8ce33224b9",
    "recipe.weapon.hand_crossbow": "93056fb3c72857aa2b6d6d2393a10324739abd228cc98aa210fa5d8bd65e8b72",
    "recipe.weapon.handaxe": "81b687e5348547c7d44d64ef5c0112260f654c1c93d18bf85bd4fedf563ad8bb",
    "recipe.weapon.heavy_crossbow": "08d2536d80da8d014c14f3d14244cebe242468f2b82d637b1aebfb5e71ee3707",
    "recipe.weapon.javelin": "89acb78fbfff91df54ce4530a8584b0a09ce1612f64ac270cd65fb71e1967422",
    "recipe.weapon.knife": "27f7d8252d9134c95edb63f25ebeec31b7ff0ee33011698138ebb0aff080df73",
    "recipe.weapon.knuckle_guards": "9d6cb76655f5f6cc747e13ce43c0695549e76f902f893e9c8b8f303035fce7a6",
    "recipe.weapon.light_crossbow": "803e5aa7f6f79c06b335ef2a464df3844dd13a97dc37eed69cab2f1074c3fef5",
    "recipe.weapon.longbow": "a0f09b07820540b350a2a3f6fe8758e88d9c518ed5a78a567859ca6b470853c9",
    "recipe.weapon.longsword": "6d3495e4596b7db7a11b380ed80d53deb8058c26299870cfd5e0dcc0bc448f29",
    "recipe.weapon.mace": "31cede2d5e1763cf7cab2ac0267f3d97330d95847e6f0f6dc4a295d3eb954e06",
    "recipe.weapon.maul": "3563b7eadb08c504e9710d39456648f61a88d5b1fd2e4b46e00dc69a595fec9e",
    "recipe.weapon.military_fork": "e211333a9800a6fe810d03ba5562a8a213213a140928ab690f206c25f10255a5",
    "recipe.weapon.morningstar": "fdf730854c01497b219fe2df2dabd714b9318e8df1eda157fd010df5f95e370c",
    "recipe.weapon.parrying_dagger": "533475126868e2cc10b3a686c1e72b85c6bb50b2c6dad01be2f420054bdd4313",
    "recipe.weapon.pick_hammer": "509ba2f4ec6f49c4bc0204692539ac89f2bb4ddb9b0b9ccf81267dbdb388b989",
    "recipe.weapon.pike": "f78120bde69cf831904723e4e2c39ccc47dd9544ae9dbf3222a20a8a2b032dd3",
    "recipe.weapon.quarterstaff": "d9c60f549da2bd116ba07823cf8f28bbd29a99d1505af48756d37e79ec885ffb",
    "recipe.weapon.rapier": "731f8c0c68a908bb0654f9b1e7f97c5defac2b241d87f11596e721798873028f",
    "recipe.weapon.shortbow": "385af866998018f2c6c9da45ba86f912a136ac329ed40a8dde0382a8a0c75570",
    "recipe.weapon.shortsword": "b14b5fc90c0dcc8c7888dc3198525f4cc7d755a1a48dc8b88da21dc5f8a697c6",
    "recipe.weapon.sickle": "515ecc26d155e8f738757f628fb3dc327054664b2ce9ff437f99cd56ec46efca",
    "recipe.weapon.sling": "80f352b53ca4d4eb06f115e826c4274a584cbe02410c603266f6008fd66e2fc3",
    "recipe.weapon.spear": "74ff7304ccfac22080a641ada6d9ac9940026e0c3200c504233b73709b5eaf03",
    "recipe.weapon.throwing_knife": "ce7f3da9ad212b5fbaddb12f1de9b04e516053f63a426537765c282817380fc6",
    "recipe.weapon.trident": "ccfe3b80e2b29ed32a258c2aefeb52f40ea42cdc9fecae1602e3cd091ac6112e",
    "recipe.weapon.warhammer": "17caff57f2ddbdefc614537a908e3e4a1bb1514df3312d0cee9e5a6ba18ebdff",
})
# END GENERATED CRAFT PINS


# Batch P2 · alchemical formulas (master spec IX). Each formula is pinned by the sha256 of its consumable's
# catalogue_source; the plan uses the approved tier DC and work time, the authored per-unit draft MP (charged per
# unit, R-M8-07(a)) and crafting's target-quality DC offsets with a one-grade improvement on exceptional or
# extraordinary success (R-M8-07(b)). A magic-dependent formula is exactly one that needs mana, funded by personal
# MP or a declared precharged reservoir (R-M8-07(c)); without either an Unkindled brewer cannot pay it.
# Scrolls (no mana terms) and energy-reserving items are excluded. Generated by review/m8/gen_production.py.
ALCHEMY = {}  # formula recipe id -> sha256 of the consumable's catalogue_source; filled below
ALCHEMY_BATCH = 0.6


# BEGIN GENERATED ALCHEMY PINS
ALCHEMY.update({
    "alchemy.antivenom_basic": "f4b66e05703c39bf4f614477f4fa09544cfa4915e8a14783369fc5309ded82a6",
    "alchemy.arcane_lens": "1a04049010fc0d2f5af37161ab1f8d37e1a99459e19646bcbaffadf36e4a8509",
    "alchemy.arcane_step": "ef972abf14920944647e5fb2d0de17f48e577f101e07df824d943c8e9ecb761d",
    "alchemy.beast_speech": "97d2ac327a43cbcd4adaedd26d5d949ec7f441bba4aeb77b7d4a5c0c475c9eea",
    "alchemy.cleanser": "2b902e0d8fc34a5b24a2e6f8e57c08cc44ac85fdb7cbf6f1271a7fcc2adb7d6f",
    "alchemy.cleansing_draught": "cbf594a8368da8309db5e6086a7c6edb873441bf87bdd001d9fb3422ba47323a",
    "alchemy.clear_ink": "8db9393ee0ebabc8d46c1814f535358b9c6a54a9e3f1696441a8ac9ddac2db5e",
    "alchemy.cold_resist": "247dbf87c2f78386630d2bc63c5abd225b262b4991d9cf6c04a0e221486adefe",
    "alchemy.cooling_salve": "668f582cedde7903a8e550023ba0fb8e4a28b5ffcfaaaba6be663daff80542e5",
    "alchemy.dusk_eye": "bce9d175d3f8530480ca1740cf69dd6573ae94f02fe2584890136ca660914469",
    "alchemy.endurance_elixir": "720bb5f108be1660bba87f38a4350b202fafcb260ee8eadb4396540ba35b25a6",
    "alchemy.farstep": "d7d2958dc20313dc8a4d965e27172698ce4331eee9173015985ec9e8910d4d38",
    "alchemy.field_clot": "7d07f87dfec25f4734fa9f1e3553fcbeb931aba82c2fff463809087155d62af7",
    "alchemy.fire_burst": "bf1ee6c96a5081d2c2d8ee34158c22bea92b01c20ff4e2a2d0ee00b031b6fc74",
    "alchemy.fire_ward": "4ef9bf73f1752d53fc83eef4ff2ab10ae16f32ca30e0752efbb3c6dcd483afce",
    "alchemy.firebreak": "8684307b865cf6c6f237c13ed17dd74128285caaddf0b38bb21ea89c9b6e71e6",
    "alchemy.flash_bead": "3d10a54807dad61824833045b9b281d4c4fd1a7120fb8948aaead8f843bab804",
    "alchemy.force_cell": "a01f6d132a81df1ec75a737e33c7ef95e19a23153cf5de00d694f8b12fe5c302",
    "alchemy.freeze_burst": "2637dad8eca3000e149843224b7f21aa64897dc417a2137e22997c426898b5f7",
    "alchemy.frost_patch": "082fa8eafc237143ac26d1b4f29bcd8d6d5bd94143b98707590328991959d9a0",
    "alchemy.frost_ward": "982d68e5f48a1023fa0e42b7da35dc86bc700df1637e6b9a081da0187cec1823",
    "alchemy.healing_elixir": "903f0f22fefd79d46df22b0c451ee15cc12a7729032094ab4dc1adb163729ba2",
    "alchemy.healing_major": "76a84b86deced3f8c6bcc6017fd5947f54567e2dbb9ba5842d25312892323a53",
    "alchemy.heat_resist": "4de473e2da28195f6848ddb838151119d241e08a2ab1a9112f9eb603b7e2cf1b",
    "alchemy.heat_stone": "5ee50421345f086b80a965b8eb61882e5ea349eb6943b5b4d9dd98ec9b9d1119",
    "alchemy.herbal_poultice": "ea461ed5e0de7514e3d665af497283a382831bbc9efd98dd0e0250ebed0f80af",
    "alchemy.ice_bridge": "a17baad563f48a0548b6d7f599d6263cf67927b17518ce70dd8c0297f90e3c99",
    "alchemy.insect_balm": "cf6e2d33679a10241cfaec8db3907a98340bfa44e52d8e4d35ba1b23418a3ab4",
    "alchemy.leather_wax": "de18754455e2d3b46bab79fe9488c93f0bceb8797e9f5355ec7189bea59bb2c6",
    "alchemy.lock_trace": "c29095723ee5451a30483e715781a515f06e3ec9fc8bb75b139e4be2173e02c5",
    "alchemy.lung_tonic": "bbe9f53acfa226b8997b5b74b1a81e479edd598d6ba6152f37451b5432fe6e58",
    "alchemy.mirror_skin": "3b8b9b366c25008ff229d2f184e7925c2563fd33f5bd05c7edaa42ab40253af6",
    "alchemy.monolith_seal": "cfd4e9115f5465cc3d05ba20b0dabf32674b4e8a6dd558d95d60ceb0a23faa5d",
    "alchemy.night_salve": "0c2682e56be70b3d9bee2b50358d09efd2f143b8539289dc3bc7c2259d5a8f0a",
    "alchemy.quiet_mind": "fc02cbbf38c4c12b894fe6e3458af6cedf72f306835b9dd737ca20178f5d84c8",
    "alchemy.regrowth_elixir": "36d16f1817b048b787ed5e51f732f341e9b304b7601a163311b2ec9d307eb5b0",
    "alchemy.renewal_salve": "6c9195e7386129f4119b1beaabf53f85e9e2339fdada5ef655a3a76a135fe108",
    "alchemy.repair_resin": "f708a3c4ded43f0da0ef679f96eca8f38e7f9bb1708e5e5ec93ffc7bdcfae2dc",
    "alchemy.resin_patch": "b00620ad493e80fa644fd38939a4acbeecaf8da7f1705b7bdcf8c34a68b60246",
    "alchemy.restoration_elixir": "c08224d08d75441c8908c215c96e1566d3635b10708d2aa2840653216b8adde5",
    "alchemy.restorative": "bd325e2448d6f13149eb851d48decc2cbb23505b73ad389fab926868849aa3f7",
    "alchemy.river_breath": "7605b19124270447d85e4b8796cd58d4dcd3fafc6ffb1ba43692d0ad94ec45c3",
    "alchemy.root_tangle": "8e7337c729220fad40afe0a7663684ed8c3c899786d58f880fab77c2f374e05b",
    "alchemy.sanctuary_incense": "6c72ace661b2efa8686c06e5a7368f2252f5b9dcf618d4d92e9c50f459662519",
    "alchemy.seed_surge": "ea54f2d016867454c89be2e0500dd892bbb845cb67368bbabeeeb27daaa64967",
    "alchemy.settling_tea": "682beada5506375b34614d6f1ebcb35932f1f7ef0a798587f8a2ef34e561d3e6",
    "alchemy.shadow_body": "1c74cc46d37060e924e4f58f76aee8e4706173027f6bc94b7c26758e3cb61675",
    "alchemy.shadow_pass": "f85c0f481ded4cc406a8128bb0ae8b600e538ccf207f815b2fcd46347c055d29",
    "alchemy.sky_current": "d7e69a5ce706080f5a8d6c146b90b6334dc89bb1614bcbd87e79b7870bde217a",
    "alchemy.smoke_veil": "abc29239d8ae378d0bc1c2fbd820984a3beaea87707455eb34e7941f078cefce",
    "alchemy.soft_step": "d4fe7289494639ec23eb87a57696119f159bc4cd9ee4dd08ff68cbe34d0fed36",
    "alchemy.sound_bead": "dbad5f31dd6cbf41adb8d16aff4797d011f729403d94f6f998a341f8c1d03f5f",
    "alchemy.stamina_tonic": "03e130d578da64c6ffa9b048bdc8318038487af77be8b5cb36ce23ad35973842",
    "alchemy.starfire_ampoule": "48759f8f6bc5eae2cfe73654cf4869f9a76b4725a5c62f52d77bdf0187286544",
    "alchemy.steadfast": "2b198f0deb1c00b098e8aa796877bd05b51ea636606ea28274446dc07196e599",
    "alchemy.steady_hand": "d86d394e65bb6c492e564f332825e07912c4a25783030d085420bf20cfeabf59",
    "alchemy.still_dust": "6317c3a5072a8eef5abedd85462a23b21028670edd757803048166dae0a44ffd",
    "alchemy.stone_grip": "fa33b480854a9cf8477de99ee3a41453ea6c34235ba673256906391f80f1d2a3",
    "alchemy.stone_guard": "781902d5b3c36d7a798a0ccb44ea418d3d4fbaa9dd1181d08bb72de1c5709086",
    "alchemy.stone_skin": "a0817e383d85f5bce76c4fc37ae10d254fcc918c990d071cb0bc0e1a027beae5",
    "alchemy.storm_beacon": "0f3bcbaec4b6cd762c926bfd92ce51ec8c56cd1a1acde8022dc01904318e0352",
    "alchemy.storm_dash": "dfdb18bd47617a7d8fe2fb193f5c65c2608806f1457f9f998b68d44bd79d6405",
    "alchemy.track_chalk": "461a770a0d0262bc35638a608f67dc1bb27b3835d4814f97f5211cbcfb12e231",
    "alchemy.trail_eyes": "3d2918c5ee3254631132f3ea15c8bbccc945a12dfc53f8a6e647935775448901",
    "alchemy.venom_veil": "e010f3ca2f75f6485ef72a19388eb2b683277aba4c45f97d15356f31e817226e",
    "alchemy.verdant_adapt": "646c1027ed22dc2bc1954f79f61713c43558aeaa0232ac6bbd3899524bc0df19",
    "alchemy.verdant_refuge": "0c1347cc25c936f0b1bee06ad79a0b234a8216e5edf90ae843fb4fb3cb061311",
    "alchemy.ward_break": "c54be0317282fa2418fd8133b6de2ce6c67e89c39de6e4028e75503ddc66b310",
    "alchemy.warming_balm": "340f7a24da1844d94f9299dfc722c94c2c3c688dda1a1104b94c9312c1fe3219",
    "alchemy.water_clear": "df829c1fdea5c746ec59023d3f0e36078acb0cbd1e77fc447a78be7a7fe3aba3",
    "alchemy.willow_draught": "a8c8d5d29b3b68072943b40e44ee567ba814cb2ff93978bee4a3464d46722d15",
    "alchemy.windlift": "e05f25b084dfd83d5a0c395109ac2c1a61d70694a8e6a6f74974bbaa97318a03",
    "alchemy.windstride": "7f1db10d93b07a1af1921b298efedfe542d4129d85fa702bd033d0838463ed15",
    "alchemy.winter_seed": "7ad64a1055e3d5e9ea28d0d450cc61ce944e515cea3fcc2f22389d737cd8a97a",
    "alchemy.worldshade": "c0ab4ff339ce1abac6b15550502eca1fa9dc5ae098399a3add3c8ed742261a05",
})
# END GENERATED ALCHEMY PINS


def alchemy_plan(ref, data, formula):
    """The reviewed plan for a pinned alchemical formula, given the consumable it produces."""
    import json as _json
    from decimal import Decimal
    from .catalogue_integration import material_lines, ref as cref
    from .resolution import require
    pin = ALCHEMY.get(ref["id"])
    text = formula.get("catalogue_source") if formula else None
    if not pin or not text or ref["version"] != 1:
        return None
    require(hashlib.sha256(text.encode()).hexdigest() == pin, "source revision needs production mapping review")
    src = _json.loads(text, parse_float=Decimal)
    p = src["production"]
    inputs = material_lines(p["ingredients"]) + ([dict(entry=cref(p["packaging_item_id"]), count=1)] if p["package_consumed"] else [])
    mp = p["production_mana_cost_draft"]
    require(p["recipe_id"] == ref["id"] and p["skill"] == "Alchemy" and p["attribute"] == "INT"
            and p["batch_additional_work_fraction"] == Decimal("0.6") and p["energy_reservation"] is None
            and isinstance(mp, int) and p["requires_qualified_magical_source"] == (mp > 0)
            and src["quality"] == "standard" and src["quantity_per_batch_unit"] == 1 and src["scroll_spell_id"] is None
            and data["inputs"] == inputs and data["outputs"] == [dict(entry=cref(src["id"]), count=1)]
            and data["work_seconds"] == p["work_minutes"] * 60 and data["facility"] == p["facility"], "unreviewed production terms")
    return dict(type="alchemy", attribute="INT", base_dc=p["base_dc"], quality_limit="masterwork", mp=mp, tier=src["tier"],
                severe="lose_inputs", exceptional="improve", extraordinary="improve")


def production_plan(ref, data, formula=None):
    """The reviewed plan for a pinned catalogue recipe, else None. A changed source row is refused, not guessed."""
    import json as _json
    from .equipment import QUALITIES
    from .characters import SKILLS
    from .resolution import ATTRIBUTES, require
    if ref["id"] in ALCHEMY:
        return alchemy_plan(ref, data, formula)
    pin = CRAFT.get(ref["id"])
    text = data.get("catalogue_source")
    if not pin or not text or ref["version"] != 1:
        return None
    require(hashlib.sha256(text.encode()).hexdigest() == pin, "source revision needs production mapping review")
    src = _json.loads(text)
    require(src["skill"] in SKILLS and src["attribute"] in ATTRIBUTES and src["batch_rule"] == EXACT_BATCH
            and src["byproducts"] == [] and len(src["outputs"]) == 1 and src["base_quality"] == "standard"
            and src["quality_dc_modifiers"] == dict(zip(QUALITIES, (-4, -2, 0, 3, 6, 9))), "unreviewed production terms")
    return dict(type="craft", attribute=src["attribute"], base_dc=src["base_dc"], quality_limit="masterwork", mp=0, tier=0,
                severe="lose_inputs", exceptional="improve", extraordinary="improve")


# Batch P3 · consumable use programs (master spec IX, D10). Each entry is reviewed by hand and pinned by the sha256
# of its catalogue_source (generated block below). A program either restores a pool through the M4 `use` primitive
# (dice + flat, times the quality multiplier, rounded down, within the recoverable maximum) or places the spell
# effect machinery's typed effects on the user: DR wards, movement, damage-type resistance and scoped check modifiers.
# Duration scales by quality only where the source declares it. Identical enhancements do not stack: a consumable
# effect replaces an earlier consumable effect in the same channel on the same creature. Self only: administering
# to another creature is not mapped yet. Facets the engine has no state for are listed as blocked, never implied.
RESTORE_POOLS = {"healing": "hp", "stamina": "sp"}
_ANY_CHECK = ("active", "resistance")


def _restore(pool, count, sides, flat, blocked=None, lockout=0):
    return dict(use=dict(pool=pool, count=count, sides=sides, flat=flat, rounding="down"), lockout=lockout, blocked=blocked or {})


def _apply(effects, scopes=None, blocked=None, application=0):
    return dict(effects=effects, scopes=scopes or {}, blocked=blocked or {}, application=application)


def _bonus(name, skills, condition, flat, seconds, use="once", contexts=("active",), grant="bonus"):
    return _eff("check", flat=flat, seconds=seconds, channel=name), {name: _scope(skills, condition, contexts, use, grant)}


def _checks(*pairs, blocked=None, application=0, extra=()):
    effects = list(extra) + [e for e, _ in pairs]
    scopes = {}
    for _, sc in pairs:
        scopes.update(sc)
    return _apply(effects, scopes, blocked, application)


CONSUMABLE_PROGRAMS = {
    "consumable.restorative": _restore("hp", 1, 6, 2),
    "consumable.healing_major": _restore("hp", 2, 6, 3, {"acute minor bleeding treatment": "B-INJURY"}),
    "consumable.healing_elixir": _restore("hp", 3, 6, 4, {"stabilize and treat acute injuries": "B-INJURY"}),
    "consumable.restoration_elixir": _restore("hp", 5, 6, 5, {"repair one diagnosed organ dysfunction": "B-INJURY"}),
    "consumable.stamina_tonic": _restore("sp", 2, 4, 0, lockout=600),
    "consumable.stone_skin": _apply([_eff("ward", flat=1, seconds=60, channel="physical")], application=60),
    "consumable.stone_guard": _apply([_eff("ward", flat=2, seconds=600, channel="physical")], application=60),
    "consumable.windstride": _apply([_eff("stride", flat=2, seconds=60)]),
    "consumable.storm_dash": _apply([_eff("stride", flat=5, seconds=60)], blocked={"ignore wind movement penalties": "B-WEATHER"}),
    "consumable.heat_resist": _apply([_eff("resist", flat=1, seconds=60, channel="fire")]),
    "consumable.cold_resist": _apply([_eff("resist", flat=1, seconds=60, channel="cold")]),
    "consumable.fire_ward": _checks(_bonus("extreme_heat", ["any"], "ordinary extreme heat exposure", 2, 600, contexts=_ANY_CHECK),
                                    extra=[_eff("resist", flat=1, seconds=600, channel="fire")]),
    "consumable.frost_ward": _checks(_bonus("extreme_cold", ["any"], "ordinary extreme cold exposure", 2, 600, contexts=_ANY_CHECK),
                                     extra=[_eff("resist", flat=1, seconds=600, channel="cold")]),
    "consumable.trail_eyes": _checks(_bonus("fresh_tracks", ["Survival"], "identify fresh animal tracks", 2, 7200)),
    "consumable.stone_grip": _checks(_bonus("mineral_grip", ["Athletics"], "hold a rough mineral surface", 2, 3600)),
    "consumable.herbal_poultice": _checks(_bonus("soft_tissue", ["Medicine"], "accessible soft-tissue care", 2, 3600), application=600),
    "consumable.arcane_lens": _checks(_bonus("residue_exam", ["Spellcraft"], "examine exposed magical residue", 2, 600),
                                      blocked={"expose residue on an object": "R-M8-03"}),
    "consumable.lock_trace": _checks(_bonus("traced_lock", ["Lockpicking"], "accessible traced metal lock", 2, 600),
                                     blocked={"reveal internal lock shape": "R-M8-03"}),
    "consumable.soft_step": _checks(_bonus("treated_footwear", ["Stealth"], "visual concealment of treated footwear", 2, 1800, use="duration")),
    "consumable.quiet_mind": _checks(_bonus("magical_fear", ["any"], "resisting magical fear", 2, 600, use="duration", contexts=("resistance",))),
    "consumable.steadfast": _checks(_bonus("hold_ground", ["any"], "resisting forced displacement with feet on solid ground", 0, 600,
                                           use="duration", contexts=_ANY_CHECK, grant="advantage")),
    "consumable.steady_hand": _checks(_bonus("fine_motor", ["any"], "deliberate fine-motor check impaired by ordinary tremor", 2, 3600)),
    "consumable.willow_draught": _checks(_bonus("eased_pain", ["any"], "check specifically impaired by ordinary pain", 1, 7200, contexts=_ANY_CHECK)),
    "consumable.settling_tea": _checks(_bonus("motion_sickness", ["any"], "resisting motion sickness", 1, 7200, contexts=("resistance",))),
    "consumable.warming_balm": _checks(_bonus("cold_exposure", ["any"], "ordinary cold exposure", 2, 7200, contexts=_ANY_CHECK)),
    "consumable.cooling_salve": _checks(_bonus("heat_exposure", ["any"], "ordinary heat exposure", 2, 7200, contexts=_ANY_CHECK)),
}
CONSUMABLE_PINS = {}  # consumable id -> sha256 of catalogue_source; filled below

# BEGIN GENERATED CONSUMABLE PINS
CONSUMABLE_PINS.update({
    "consumable.arcane_lens": "1a04049010fc0d2f5af37161ab1f8d37e1a99459e19646bcbaffadf36e4a8509",
    "consumable.cold_resist": "247dbf87c2f78386630d2bc63c5abd225b262b4991d9cf6c04a0e221486adefe",
    "consumable.cooling_salve": "668f582cedde7903a8e550023ba0fb8e4a28b5ffcfaaaba6be663daff80542e5",
    "consumable.fire_ward": "4ef9bf73f1752d53fc83eef4ff2ab10ae16f32ca30e0752efbb3c6dcd483afce",
    "consumable.frost_ward": "982d68e5f48a1023fa0e42b7da35dc86bc700df1637e6b9a081da0187cec1823",
    "consumable.healing_elixir": "903f0f22fefd79d46df22b0c451ee15cc12a7729032094ab4dc1adb163729ba2",
    "consumable.healing_major": "76a84b86deced3f8c6bcc6017fd5947f54567e2dbb9ba5842d25312892323a53",
    "consumable.heat_resist": "4de473e2da28195f6848ddb838151119d241e08a2ab1a9112f9eb603b7e2cf1b",
    "consumable.herbal_poultice": "ea461ed5e0de7514e3d665af497283a382831bbc9efd98dd0e0250ebed0f80af",
    "consumable.lock_trace": "c29095723ee5451a30483e715781a515f06e3ec9fc8bb75b139e4be2173e02c5",
    "consumable.quiet_mind": "fc02cbbf38c4c12b894fe6e3458af6cedf72f306835b9dd737ca20178f5d84c8",
    "consumable.restoration_elixir": "c08224d08d75441c8908c215c96e1566d3635b10708d2aa2840653216b8adde5",
    "consumable.restorative": "bd325e2448d6f13149eb851d48decc2cbb23505b73ad389fab926868849aa3f7",
    "consumable.settling_tea": "682beada5506375b34614d6f1ebcb35932f1f7ef0a798587f8a2ef34e561d3e6",
    "consumable.soft_step": "d4fe7289494639ec23eb87a57696119f159bc4cd9ee4dd08ff68cbe34d0fed36",
    "consumable.stamina_tonic": "03e130d578da64c6ffa9b048bdc8318038487af77be8b5cb36ce23ad35973842",
    "consumable.steadfast": "2b198f0deb1c00b098e8aa796877bd05b51ea636606ea28274446dc07196e599",
    "consumable.steady_hand": "d86d394e65bb6c492e564f332825e07912c4a25783030d085420bf20cfeabf59",
    "consumable.stone_grip": "fa33b480854a9cf8477de99ee3a41453ea6c34235ba673256906391f80f1d2a3",
    "consumable.stone_guard": "781902d5b3c36d7a798a0ccb44ea418d3d4fbaa9dd1181d08bb72de1c5709086",
    "consumable.stone_skin": "a0817e383d85f5bce76c4fc37ae10d254fcc918c990d071cb0bc0e1a027beae5",
    "consumable.storm_dash": "dfdb18bd47617a7d8fe2fb193f5c65c2608806f1457f9f998b68d44bd79d6405",
    "consumable.trail_eyes": "3d2918c5ee3254631132f3ea15c8bbccc945a12dfc53f8a6e647935775448901",
    "consumable.warming_balm": "340f7a24da1844d94f9299dfc722c94c2c3c688dda1a1104b94c9312c1fe3219",
    "consumable.willow_draught": "a8c8d5d29b3b68072943b40e44ee567ba814cb2ff93978bee4a3464d46722d15",
    "consumable.windstride": "7f1db10d93b07a1af1921b298efedfe542d4129d85fa702bd033d0838463ed15",
})
# END GENERATED CONSUMABLE PINS


def consumable_program(ref, data):
    """The reviewed use program for a pinned catalogue consumable, else None. A changed row is refused."""
    import json as _json
    from .resolution import require
    pin = CONSUMABLE_PINS.get(ref["id"])
    text = data.get("catalogue_source")
    if not pin or not text or ref["version"] != 1:
        return None
    require(hashlib.sha256(text.encode()).hexdigest() == pin, "source revision needs consumable mapping review")
    src = _json.loads(text)
    prog = CONSUMABLE_PROGRAMS[ref["id"]]
    effect, act = src["effect"], src["activation"]
    scaled = effect["quality_scaled_field"]
    require(src["scroll_spell_id"] is None and src["form"] not in ("throw", "scroll") and act["consumes_unit"] is True
            and effect["personal_arcane_load"] == 0 and data["uses"] == 1
            and (act["seconds_override"] or 0) == prog.get("application", 0), "unreviewed consumable terms")
    if "use" in prog:
        require(RESTORE_POOLS.get(scaled) == prog["use"]["pool"] and effect["duration_seconds"] == 0, "unreviewed consumable terms")
    else:
        require(scaled in ("duration", "none") and all(e["seconds"] == effect["duration_seconds"] for e in prog["effects"]),
                "unreviewed consumable terms")
    return dict(prog, scaled=scaled == "duration")


# Batch E1 · equipment profiles (master spec VIII). The importer already maps each profile's mechanical fields;
# this classifies, per entry, which facets the engine executes and which have no engine state yet (never implied).
WEAPON_PROPERTIES = {"finesse", "light", "heavy", "two-handed", "versatile", "cleaving", "penetration-1", "penetration-2",
                     "defensive", "thrown", "concealable", "reload", "reach", "extended-reach"}
FOCUS_FUNCTIONS = {"spell_attack", "concentration", "spell_learning", "spell_research", "spell_modification", "enchanting"}


def equipment_facets(kind, data):
    """(covers, blocked) for one imported equipment record; an unknown property or function fails closed."""
    from .resolution import require
    p = data.get("profile", {})
    covers, blocked = ["mass", "price"], {}
    if kind == "weapon":
        props = set(data["properties"])
        require(props <= WEAPON_PROPERTIES, "unreviewed weapon property")
        covers += ["damage", "proficiency"] + sorted(props - {"reach", "extended-reach"})
        if p.get("effective_range_m"):
            covers.append("range")
        if p.get("ammunition_id"):
            covers.append("ammunition")
        for prop in props & {"reach", "extended-reach"}:
            blocked[prop + " (3 m / 5 m)"] = "B-GEOMETRY"
    elif kind == "armor":
        covers += ["dr", "armor class", "min_str"]
    elif kind == "shield":
        covers += ["defense", "shield block", "interception", "min_str"] + (["movement penalty"] if p.get("movement_penalty_m") else [])
        blocked["bash, brace, shield wall, take cover"] = "B-SHIELD-ACTIONS"
    elif kind == "focus":
        fn = p["quality_check_function"]
        require(not p["innate_enchantment_ids"] and not p["contains_spell_knowledge"] and p["reservoir_capacity"] == 0,
                "unreviewed focus terms")
        if fn in FOCUS_FUNCTIONS:
            covers.append("focus:" + fn)
        else:
            blocked["focus:" + fn] = {"magical_detection": "B-DETECT", "ritual_control": "S-RITUAL"}[fn]
    elif kind == "equipment":
        require(p["effects"] == [] and p["requires_contextual_adjudication"] is True, "unreviewed item effects")
        covers.append("inventory unit")
        blocked["contextual use"] = "DM-CONTEXT"
    elif kind == "material":
        covers.append("sale unit")
        if p.get("item_capacity_adjustment") or p.get("relative_durability_multiplier") not in (None, 1):
            blocked["material vessel and durability adjustments (draft)"] = "B-COMPOSITE"
    return covers, blocked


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
