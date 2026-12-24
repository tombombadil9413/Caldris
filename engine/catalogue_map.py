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
        covers="creature targets: 2d6+SPI force; refined range 50 m; mastered 3d6+SPI; M8.3: strikes on a feature with authored HP (strike_feature)",
        blocked={"objects without authored durability, and material consequences": "R-M8-03"},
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
        covers="creature targets: 3d6+SPI cold only; the conditional penetration has no defined physical component, so it never applies (R-M8-02); refined +1 accuracy; mastered range 60 m; M8.3: strikes on a feature with authored HP (strike_feature), still without the conditional penetration",
        blocked={"objects without authored durability, and material consequences": "R-M8-03"},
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


def _area(digest, covers, rng, dice, channel, shapes, size, stages, req=(), blocked=None, area_extra=None, penalty=None):
    area = dict(shapes=list(shapes), size_m=size, **(area_extra or {}))
    program = dict(resolve="physical", range_m=rng, requirements=BASE + list(req), effect=_dmg(dice[0], dice[1], channel),
                   area=area, stages=stages)
    if penalty: program["penalty"] = penalty
    return dict(digest=digest, family="A1.area-damage", rules=A1, covers=covers, blocked=blocked or {}, program=program)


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

# M8.3 shared primitives · S3 check modifiers on new consumers and the R-M8-03 container seal.
SPELLS.update({
    "flame.warmth": _buff(
        "649f0878d998e615211c35d8ed50db2f1b8dfcbb0b71390e2b286e16ffe2d804",
        "willing creature within 5 m: +2 to checks against ordinary cold exposure, 1 h; refined 10 m; mastered 8 h",
        SM, 5, _eff("check", flat=2, seconds=3600, channel="cold"),
        {"cold": _scope(["any"], "a check against ordinary cold exposure (never frost damage or extreme environments)",
                        contexts=("active", "resistance"))},
        {"refined": {"range_m": 10}, "mastered": {"effect": _eff("check", flat=2, seconds=28800, channel="cold")}},
        blocked={"objects as targets": "R-M8-03"}),
    "verdance.animal_vigor": _buff(   # round two A6: reviewed pinned animal eligibility (creatures.ANIMAL_ELIGIBILITY)
        "91eaf0143af74b7989b6f72829aefd3bb944bc593178ec8aff86b91e920c19fa",
        "one willing touched animal (a reviewed animal creature sheet, its willingness declared): +2 on ordinary Endurance checks, 1 h; refined 5 m; mastered 8 h",
        SM, 0, _eff("check", flat=2, seconds=3600, channel="endurance"),
        {"endurance": _scope(["Endurance"], "an ordinary endurance check (never removing exhaustion or guarding against forced travel injury)",
                             contexts=("active", "resistance"))},
        {"refined": {"range_m": 5}, "mastered": {"effect": _eff("check", flat=2, seconds=28800, channel="endurance")}},
        targets="willing_animal",
        blocked={"magical beasts and monstrosities": "A6 per-row review (refused as ambiguous)"}),
    "verdance.natural_splint": dict(   # round two A7: a linked-check benefit on the named patient
        digest="bb7ce2b70c59590cacaf62e0636a4f4c0fc98918b15b120d8d01238faabf18bc", family="S3.linked-check", rules=S3,
        covers="one willing touched living creature with available plant material: +2 to linked Medicine immobilization or first aid checks made on that patient by any present practitioner, 10 min; refined 1 h; mastered +3; no healing or automatic stabilization",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=SM + ["available plant material", "authored target and limitations satisfied"],
                     targets="willing_living", effect=_eff("linked", flat=2, seconds=600, channel="splint"),
                     scopes={"splint": _scope(["Medicine"], "an immobilization or first aid check on the splinted patient (never healing HP or stabilizing by itself)")},
                     stages={"refined": {"effect": _eff("linked", flat=2, seconds=3600, channel="splint")},
                             "mastered": {"effect": _eff("linked", flat=3, seconds=3600, channel="splint")}})),
    "radiance.comfort": dict(
        digest="dd5018160d63e9897162dd012f3c61e368dceb41d224fb1d60f8d73f03c57643", family="S3.relief", rules=S3,
        covers="willing touched living creature: the pain-condition penalty on its checks is reduced by 1 (never below 0), 1 h; refined by 2; mastered 8 h; strongest relief only",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=MENTAL, targets="willing_living",
                     effect=_eff("relief", flat=1, seconds=3600, channel="pain"),
                     stages={"refined": {"effect": _eff("relief", flat=2, seconds=3600, channel="pain")},
                             "mastered": {"effect": _eff("relief", flat=2, seconds=28800, channel="pain")}})),
    "radiance.shared_mend": dict(
        digest="fcede5fa36f1917c6a54e4daec4491bb33a2933d935004a6cf6032b51ac98654", family="S5.group-restoration", rules=S5,
        covers="up to 2 distinct declared willing living creatures within 5 m: each Mend-stabilised and restored max(0,1d6+SPI), rolled and SPI-scaled per creature, within the recoverable ceiling; refined 10 m; mastered 1d8",
        blocked={},
        program=dict(resolve="automatic", range_m=5, requirements=BASE,
                     effect=_eff("mend", 1, 6, spi=True, channel="acute"), group={"max": 2},
                     stages={"refined": {"range_m": 10}, "mastered": {"effect": _eff("mend", 1, 8, spi=True, channel="acute")}})),
    "arcane.arcane_seal": dict(
        digest="657b7534e1a2d912dc56d7206d4ad22b0547ce903e1fc8c634f6551efaf853c1", family="F1.container-seal",
        rules=("D01", "R-M8-03", "R-M8-07"),
        covers="one closed container feature touched (R-M8-03 DM object): +3 DC to open it by force or lockpicking, 8 h; refined 24 h; mastered +5; ends with expiry, dispelling or the container; strongest seal only; never makes it indestructible",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=BASE, targets="feature",
                     effect=_eff("seal", flat=3, seconds=28800, channel="container"),
                     stages={"refined": {"effect": _eff("seal", flat=3, seconds=86400, channel="container")},
                             "mastered": {"effect": _eff("seal", flat=5, seconds=86400, channel="container")}})),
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


# M8.3: destroying the restraint by damage is the hold feature's strike_feature (authored HP, unauthored DR 0).
DESTROY = {}
SPELLS.update({
    "arcane.arcane_snare": _restraint("4b3ca6b770adabe262a56364dc28c1052ba5c891ac477b39c8399e12f9b76b8f",
        "concentration, 20 m, against magical resistance: force restraint, the target is restrained for 1 min; escape STR+Athletics or a feasible AGI+Acrobatics against the caster's INT+current+affinity; restraint HP max(4,12+SPI) as a persistent feature destroyed at 0 HP (M8.3); refined 30 m; mastered HP +5",
        20, 30, "restrained", {"base": 12, "min": 4, "spi": True}, _more_hp(5), ["target is not an enormous being"], DESTROY),
    "frost.ice_prison": _restraint("dd67add6205b1e78993487fe42b1ada632e74077a92d8fe7281e628f3ae7e010",
        "concentration, 20 m on a suitable surface, against magical resistance: encasing ice restrains for 1 min; escape as ruled; ice HP max(4,12+SPI) as a persistent feature destroyed at 0 HP (M8.3); refined 30 m; mastered HP +5",
        20, 30, "restrained", {"base": 12, "min": 4, "spi": True}, _more_hp(5), ["target on a suitable surface"], DESTROY),
    "stone.stone_snare": _restraint("737aa5d09ecbc8d69a22056cbac5ef9583a88159cdcce1a5f897457211f06755",
        "concentration, 15 m on mineral ground, against magical resistance: mineral restraints restrain for 1 min; escape as ruled; barrier HP max(3,8+SPI) as a persistent feature destroyed at 0 HP (M8.3); refined 25 m; mastered HP +4",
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
    "alchemy.scroll_alarm": "c71e609192c25ce80bed5f664a79cbe5c984e6888f0eddfddaca3faac3ea7bfb",
    "alchemy.scroll_gust": "799ce28a6d426af4e0f14175506e39068d180fa246675c6ac90d09f9c07e4fbf",
    "alchemy.scroll_light": "d65e7ce10f0a41d6761efcdb579fbe7faaaa38bc35a3f64e5321485f82dcd911",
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


# Bound-energy formulas have a separate gate until the shared MP ceiling accounts for escrow.
CAPTURE_FORMULAS = {
    "alchemy.mana_crystal": ("d2ac9fb35a10ca89198681d8871e7cf8ae0ab62befdcef790006eb7b3107aec2", 2),
    "alchemy.mana_elixir": ("333d5c62201136ac07cb6af93a3f731b8307029b052a3d4b35024cfb5501fa52", 4),
}


def capture_terms(ref, data):
    """Return authored d6 count for a stored MP dose whose exact source is pinned."""
    identity = ref.get("id", "")
    if not isinstance(identity, str) or not identity.startswith("consumable."):
        return None
    spec = CAPTURE_FORMULAS.get(identity.replace("consumable.", "alchemy.", 1))
    if spec is None:
        return None
    from .resolution import require
    source = data.get("catalogue_source")
    require(type(ref["version"]) is int and ref["version"] == 1 and isinstance(source, str)
            and data["uses"] == 1 and hashlib.sha256(source.encode()).hexdigest() == spec[0],
            "unreviewed captured-energy source")
    return spec[1]


def alchemy_plan(ref, data, formula):
    """The reviewed plan for a pinned alchemical formula, given the consumable it produces."""
    import json as _json
    from decimal import Decimal
    from .catalogue_integration import material_lines, ref as cref
    from .resolution import require
    capture = CAPTURE_FORMULAS.get(ref["id"])
    pin = ALCHEMY.get(ref["id"]) or (capture[0] if capture else None)
    text = formula.get("catalogue_source") if formula else None
    if not pin or not isinstance(text, str) or type(ref["version"]) is not int or ref["version"] != 1:
        return None
    require(hashlib.sha256(text.encode()).hexdigest() == pin, "source revision needs production mapping review")
    src = _json.loads(text, parse_float=Decimal)
    p = src["production"]
    inputs = material_lines(p["ingredients"]) + ([dict(entry=cref(p["packaging_item_id"]), count=1)] if p["package_consumed"] else [])
    scroll = CONSUMABLE_PROGRAMS.get(src["id"], {}).get("scroll")
    # A scroll's mana is its spell's normal cost for the maker, quoted when the work starts (player ruling, DECISIONS.md).
    mp = 0 if scroll and p["production_mana_cost_draft"] is None and p["requires_qualified_magical_source"] is True else p["production_mana_cost_draft"]
    require(p["recipe_id"] == ref["id"] and p["skill"] == "Alchemy" and p["attribute"] == "INT"
            and p["batch_additional_work_fraction"] == Decimal("0.6")
            and (p["energy_reservation"] is None if capture is None
                 else p["energy_reservation"] == f"ceil({capture[1] * 6} * quality multiplier) actual MP")
            and isinstance(mp, int) and (scroll or p["requires_qualified_magical_source"] == (mp > 0))
            and src["quality"] == "standard" and src["quantity_per_batch_unit"] == 1 and src["scroll_spell_id"] == p["pinned_spell_id"] == scroll
            and data["inputs"] == inputs and data["outputs"] == [dict(entry=cref(src["id"]), count=1)]
            and data["work_seconds"] == p["work_minutes"] * 60 and data["facility"] == p["facility"]
            and data["skill"] == p["skill"], "unreviewed production terms")
    result = dict(type="alchemy", attribute="INT", base_dc=p["base_dc"], quality_limit="masterwork", mp=mp, tier=src["tier"],
                  severe="lose_inputs", exceptional="improve", extraordinary="improve")
    if capture:
        result["capture"] = capture[1]
    if scroll: result["inscribe"] = scroll
    return result


def production_plan(ref, data, formula=None):
    """The reviewed plan for a pinned catalogue recipe, else None. A changed source row is refused, not guessed."""
    import json as _json
    from .equipment import QUALITIES
    from .catalogue_integration import material_lines, ref as cref
    from decimal import Decimal
    from .characters import SKILLS
    from .resolution import ATTRIBUTES, require
    if ref["id"] in ALCHEMY or ref["id"] in CAPTURE_FORMULAS:
        return alchemy_plan(ref, data, formula)
    pin = CRAFT.get(ref["id"])
    text = data.get("catalogue_source")
    if not pin or not isinstance(text, str) or type(ref["version"]) is not int or ref["version"] != 1:
        return None
    require(hashlib.sha256(text.encode()).hexdigest() == pin, "source revision needs production mapping review")
    src = _json.loads(text, parse_float=Decimal)
    require(src["id"] == ref["id"] and src["revision"] == ref["version"]
            and data["inputs"] == material_lines(src["inputs"])
            and data["outputs"] == [dict(entry=cref(row["item_id"]), count=row["quantity"]) for row in src["outputs"]]
            and data["work_seconds"] == src["base_work_minutes"] * 60
            and data["skill"] == src["skill"] and data["facility"] == src["facility"]
            and src["skill"] in SKILLS and src["attribute"] in ATTRIBUTES and src["batch_rule"] == EXACT_BATCH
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


def _state(name, seconds, power=0):
    return _eff("state", flat=power, seconds=seconds, channel=name)


def _scene(kind, seconds, scaled, needs, application=0, **terms):
    return dict(scene=dict(terms, kind=kind, seconds=seconds, scaled=scaled, needs=list(needs)), blocked={}, application=application)


CONSUMABLE_PROGRAMS = {
    "consumable.leather_wax": dict(wear_treatment="leather_wax", application=600, blocked={}),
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
    # M8 section 3. States on the user: a `state:` channel the named consumer reads; the rest is the DM's to judge.
    "consumable.antivenom_basic": _checks(_bonus("antivenom", ["any"], "resisting the venom family recorded on the dose", 2, 7200,
                                                 contexts=("resistance",))),
    # Authored as instant with a one-minute limit: read as a bonus to the next Medicine check within that minute.
    "consumable.cleanser": dict(_checks(_bonus("clean_treatment", ["Medicine"], "contamination matters to the cleaned wound or tool",
                                               1, 60)), interval=0),
    "consumable.dusk_eye": _apply([_state("dim_sight", 1800)], application=60),
    "consumable.night_salve": _apply([_state("dark_sight", 3600, 15)], application=60),
    "consumable.verdant_adapt": dict(_apply([_state("water_breathing", 3600), _state("dark_sight", 3600, 30)]),
                                     variants={"respiration": "water_breathing", "sight": "dark_sight"}),
    "consumable.lung_tonic": _apply([_state("breath", 600, 300)]),
    "consumable.river_breath": _apply([_state("water_breathing", 600)]),
    "consumable.beast_speech": _apply([_state("beast_speech", 600)]),
    "consumable.insect_balm": _apply([_state("insects_repelled", 14400)]),
    "consumable.heat_stone": _apply([_state("heat_source", 7200)]),
    "consumable.shadow_body": _apply([_state("invisible", 60)]),
    "consumable.shadow_pass": _apply([_state("invisible_lasting", 60)]),
    "consumable.mirror_skin": _apply([_state("visual_double", 60)]),
    "consumable.sky_current": _apply([_state("flight", 600, 10)]),
    "consumable.windlift": _apply([_state("fall_guard", 600, 2)]),
    # Uses that depend on the scene. `needs` are the authored conditions, which the DM confirms word for word.
    "consumable.force_cell": _scene("placed", 60, "barrier HP", ["the volume is unoccupied"], range_m=10, hp=12, place=dict(width_m=1)),
    "consumable.frost_patch": _scene("placed", 60, "duration", ["the ground is wet"], range_m=10, place=dict(radius_m=2, dc=14)),
    "consumable.root_tangle": _scene("placed", 60, "duration", ["living rooted plants cover the ground"], range_m=10,
                                     place=dict(radius_m=2, half_movement=True)),
    "consumable.smoke_veil": _scene("placed", 60, "duration", [], range_m=10, place=dict(radius_m=2)),
    "consumable.winter_seed": _scene("placed", 600, "duration", ["water is present and can freeze here"], range_m=15,
                                     place=dict(radius_m=5, depth_cm=30)),
    "consumable.firebreak": _scene("placed", 60, "duration", ["the flames are ordinary"], place=dict(length_m=3)),
    "consumable.ice_bridge": _scene("placed", 600, "duration", ["surface water is present"],
                                    place=dict(length_m=3, width_m=1, capacity_kg=100)),
    "consumable.still_dust": _scene("placed", 600, "duration", [], place=dict(radius_m=1)),
    "consumable.worldshade": _scene("placed", 3600, "duration", [], place=dict(radius_m=15)),
    "consumable.resin_patch": _scene("placed", 7200, "duration", ["the crack is small, unpressurized and in an inorganic container"], place={}),
    "consumable.verdant_refuge": _scene("placed", 86400, "duration", ["fertile soil, water and sufficient suitable plants are present"],
                                        setup=600, place=dict(shelters=4)),
    "consumable.sanctuary_incense": dict(_scene("placed", 600, "duration", [], channel="check:sanctuary", power=2, place=dict(radius_m=3)),
                                         scopes={"sanctuary": _scope(["any"], "a willing creature within 3 m of the source resisting fear "
                                                                     "or a coercive spiritual effect", ("resistance",))}),
    "consumable.monolith_seal": _scene("placed", 86400, "duration", ["the section is existing stone of at most 1 cubic metre"],
                                       application=600, subject=True, place=dict(structural_dr=5)),
    "consumable.track_chalk": _scene("mark", None, "none", [], marks=10),
    "consumable.flash_bead": _scene("signal", 6, "none", [], place=dict(visible_m=100)),
    "consumable.sound_bead": _scene("signal", 6, "none", [], place=dict(audible_m=20)),
    "consumable.storm_beacon": _scene("signal", 6, "none", [], place=dict(audible_m=1000)),
    "consumable.clear_ink": _scene("signal", 0, "none", ["the page holds ordinary concealed magical ink of a compatible technique"], place={}),
    "consumable.seed_surge": _scene("signal", 0, "none", ["the plants are healthy, watered and untreated today"], place=dict(radius_m=2, growth_days=1)),
    "consumable.water_clear": _scene("signal", 0, "volume", ["the contamination is ordinary and biological"], place=dict(volume_ml=2000)),
    "consumable.arcane_step": _scene("step", 0, "none", ["the point is visible and unoccupied", "no anti-teleport ward bars it"], range_m=10),
    "consumable.farstep": _scene("anchor", 0, "none", ["the prepared anchor exists and is accessible", "no anti-teleport ward bars it"], range_m=1000),
    "consumable.field_clot": _scene("clot", 0, "none", ["the bleeding is external and accessible"], application=60),
    "consumable.renewal_salve": _scene("mend", None, "healing", ["Medicine diagnosed an uncomplicated fracture or torn tissue"],
                                       application=3600, heal=(1, 0)),
    "consumable.regrowth_elixir": _scene("regrow", 86400, "healing", ["the patient is living and the treatment is supervised"], heal=(6, 6)),
    "consumable.cleansing_draught": _scene("toxin", 0, "none", ["the toxin is identified and mundane"]),
    "consumable.ward_break": _scene("dispel", 0, "none", ["the spell is identified and within reach"], max_tier=2),
    "consumable.venom_veil": _scene("coat", None, "none", [], dc=14, lasts=600),
}
CONSUMABLE_PROGRAMS.update({"consumable.scroll_" + n: dict(scroll=spell, blocked={}) for n, spell in (
    ("light", "radiance.light"), ("gust", "storm.gust"), ("alarm", "arcane.alarm"))})
# What the maker fixes at manufacture and the finished dose carries: a choice, or the maker's own INT + Alchemy.
IMPRINTS = {
    "consumable.antivenom_basic": "text", "consumable.sound_bead": "text", "consumable.farstep": "anchor",
    "consumable.verdant_adapt": ("respiration", "sight"),
    "consumable.cleansing_draught": "check", "consumable.ward_break": "check",
    "consumable.scroll_light": "potency", "consumable.scroll_gust": "potency", "consumable.scroll_alarm": "potency",
}
CONSUMABLE_PINS = {}  # consumable id -> sha256 of catalogue_source; filled below

# BEGIN GENERATED CONSUMABLE PINS
CONSUMABLE_PINS.update({
    "consumable.antivenom_basic": "f4b66e05703c39bf4f614477f4fa09544cfa4915e8a14783369fc5309ded82a6",
    "consumable.arcane_lens": "1a04049010fc0d2f5af37161ab1f8d37e1a99459e19646bcbaffadf36e4a8509",
    "consumable.arcane_step": "ef972abf14920944647e5fb2d0de17f48e577f101e07df824d943c8e9ecb761d",
    "consumable.beast_speech": "97d2ac327a43cbcd4adaedd26d5d949ec7f441bba4aeb77b7d4a5c0c475c9eea",
    "consumable.cleanser": "2b902e0d8fc34a5b24a2e6f8e57c08cc44ac85fdb7cbf6f1271a7fcc2adb7d6f",
    "consumable.cleansing_draught": "cbf594a8368da8309db5e6086a7c6edb873441bf87bdd001d9fb3422ba47323a",
    "consumable.clear_ink": "8db9393ee0ebabc8d46c1814f535358b9c6a54a9e3f1696441a8ac9ddac2db5e",
    "consumable.cold_resist": "247dbf87c2f78386630d2bc63c5abd225b262b4991d9cf6c04a0e221486adefe",
    "consumable.cooling_salve": "668f582cedde7903a8e550023ba0fb8e4a28b5ffcfaaaba6be663daff80542e5",
    "consumable.dusk_eye": "bce9d175d3f8530480ca1740cf69dd6573ae94f02fe2584890136ca660914469",
    "consumable.farstep": "d7d2958dc20313dc8a4d965e27172698ce4331eee9173015985ec9e8910d4d38",
    "consumable.field_clot": "7d07f87dfec25f4734fa9f1e3553fcbeb931aba82c2fff463809087155d62af7",
    "consumable.fire_ward": "4ef9bf73f1752d53fc83eef4ff2ab10ae16f32ca30e0752efbb3c6dcd483afce",
    "consumable.firebreak": "8684307b865cf6c6f237c13ed17dd74128285caaddf0b38bb21ea89c9b6e71e6",
    "consumable.flash_bead": "3d10a54807dad61824833045b9b281d4c4fd1a7120fb8948aaead8f843bab804",
    "consumable.force_cell": "a01f6d132a81df1ec75a737e33c7ef95e19a23153cf5de00d694f8b12fe5c302",
    "consumable.frost_patch": "082fa8eafc237143ac26d1b4f29bcd8d6d5bd94143b98707590328991959d9a0",
    "consumable.frost_ward": "982d68e5f48a1023fa0e42b7da35dc86bc700df1637e6b9a081da0187cec1823",
    "consumable.healing_elixir": "903f0f22fefd79d46df22b0c451ee15cc12a7729032094ab4dc1adb163729ba2",
    "consumable.healing_major": "76a84b86deced3f8c6bcc6017fd5947f54567e2dbb9ba5842d25312892323a53",
    "consumable.heat_resist": "4de473e2da28195f6848ddb838151119d241e08a2ab1a9112f9eb603b7e2cf1b",
    "consumable.heat_stone": "5ee50421345f086b80a965b8eb61882e5ea349eb6943b5b4d9dd98ec9b9d1119",
    "consumable.herbal_poultice": "ea461ed5e0de7514e3d665af497283a382831bbc9efd98dd0e0250ebed0f80af",
    "consumable.ice_bridge": "a17baad563f48a0548b6d7f599d6263cf67927b17518ce70dd8c0297f90e3c99",
    "consumable.insect_balm": "cf6e2d33679a10241cfaec8db3907a98340bfa44e52d8e4d35ba1b23418a3ab4",
    "consumable.leather_wax": "de18754455e2d3b46bab79fe9488c93f0bceb8797e9f5355ec7189bea59bb2c6",
    "consumable.lock_trace": "c29095723ee5451a30483e715781a515f06e3ec9fc8bb75b139e4be2173e02c5",
    "consumable.lung_tonic": "bbe9f53acfa226b8997b5b74b1a81e479edd598d6ba6152f37451b5432fe6e58",
    "consumable.mirror_skin": "3b8b9b366c25008ff229d2f184e7925c2563fd33f5bd05c7edaa42ab40253af6",
    "consumable.monolith_seal": "cfd4e9115f5465cc3d05ba20b0dabf32674b4e8a6dd558d95d60ceb0a23faa5d",
    "consumable.night_salve": "0c2682e56be70b3d9bee2b50358d09efd2f143b8539289dc3bc7c2259d5a8f0a",
    "consumable.quiet_mind": "fc02cbbf38c4c12b894fe6e3458af6cedf72f306835b9dd737ca20178f5d84c8",
    "consumable.regrowth_elixir": "36d16f1817b048b787ed5e51f732f341e9b304b7601a163311b2ec9d307eb5b0",
    "consumable.renewal_salve": "6c9195e7386129f4119b1beaabf53f85e9e2339fdada5ef655a3a76a135fe108",
    "consumable.resin_patch": "b00620ad493e80fa644fd38939a4acbeecaf8da7f1705b7bdcf8c34a68b60246",
    "consumable.restoration_elixir": "c08224d08d75441c8908c215c96e1566d3635b10708d2aa2840653216b8adde5",
    "consumable.restorative": "bd325e2448d6f13149eb851d48decc2cbb23505b73ad389fab926868849aa3f7",
    "consumable.river_breath": "7605b19124270447d85e4b8796cd58d4dcd3fafc6ffb1ba43692d0ad94ec45c3",
    "consumable.root_tangle": "8e7337c729220fad40afe0a7663684ed8c3c899786d58f880fab77c2f374e05b",
    "consumable.sanctuary_incense": "6c72ace661b2efa8686c06e5a7368f2252f5b9dcf618d4d92e9c50f459662519",
    "consumable.scroll_alarm": "c71e609192c25ce80bed5f664a79cbe5c984e6888f0eddfddaca3faac3ea7bfb",
    "consumable.scroll_gust": "799ce28a6d426af4e0f14175506e39068d180fa246675c6ac90d09f9c07e4fbf",
    "consumable.scroll_light": "d65e7ce10f0a41d6761efcdb579fbe7faaaa38bc35a3f64e5321485f82dcd911",
    "consumable.seed_surge": "ea54f2d016867454c89be2e0500dd892bbb845cb67368bbabeeeb27daaa64967",
    "consumable.settling_tea": "682beada5506375b34614d6f1ebcb35932f1f7ef0a798587f8a2ef34e561d3e6",
    "consumable.shadow_body": "1c74cc46d37060e924e4f58f76aee8e4706173027f6bc94b7c26758e3cb61675",
    "consumable.shadow_pass": "f85c0f481ded4cc406a8128bb0ae8b600e538ccf207f815b2fcd46347c055d29",
    "consumable.sky_current": "d7e69a5ce706080f5a8d6c146b90b6334dc89bb1614bcbd87e79b7870bde217a",
    "consumable.smoke_veil": "abc29239d8ae378d0bc1c2fbd820984a3beaea87707455eb34e7941f078cefce",
    "consumable.soft_step": "d4fe7289494639ec23eb87a57696119f159bc4cd9ee4dd08ff68cbe34d0fed36",
    "consumable.sound_bead": "dbad5f31dd6cbf41adb8d16aff4797d011f729403d94f6f998a341f8c1d03f5f",
    "consumable.stamina_tonic": "03e130d578da64c6ffa9b048bdc8318038487af77be8b5cb36ce23ad35973842",
    "consumable.steadfast": "2b198f0deb1c00b098e8aa796877bd05b51ea636606ea28274446dc07196e599",
    "consumable.steady_hand": "d86d394e65bb6c492e564f332825e07912c4a25783030d085420bf20cfeabf59",
    "consumable.still_dust": "6317c3a5072a8eef5abedd85462a23b21028670edd757803048166dae0a44ffd",
    "consumable.stone_grip": "fa33b480854a9cf8477de99ee3a41453ea6c34235ba673256906391f80f1d2a3",
    "consumable.stone_guard": "781902d5b3c36d7a798a0ccb44ea418d3d4fbaa9dd1181d08bb72de1c5709086",
    "consumable.stone_skin": "a0817e383d85f5bce76c4fc37ae10d254fcc918c990d071cb0bc0e1a027beae5",
    "consumable.storm_beacon": "0f3bcbaec4b6cd762c926bfd92ce51ec8c56cd1a1acde8022dc01904318e0352",
    "consumable.storm_dash": "dfdb18bd47617a7d8fe2fb193f5c65c2608806f1457f9f998b68d44bd79d6405",
    "consumable.track_chalk": "461a770a0d0262bc35638a608f67dc1bb27b3835d4814f97f5211cbcfb12e231",
    "consumable.trail_eyes": "3d2918c5ee3254631132f3ea15c8bbccc945a12dfc53f8a6e647935775448901",
    "consumable.venom_veil": "e010f3ca2f75f6485ef72a19388eb2b683277aba4c45f97d15356f31e817226e",
    "consumable.verdant_adapt": "646c1027ed22dc2bc1954f79f61713c43558aeaa0232ac6bbd3899524bc0df19",
    "consumable.verdant_refuge": "0c1347cc25c936f0b1bee06ad79a0b234a8216e5edf90ae843fb4fb3cb061311",
    "consumable.ward_break": "c54be0317282fa2418fd8133b6de2ce6c67e89c39de6e4028e75503ddc66b310",
    "consumable.warming_balm": "340f7a24da1844d94f9299dfc722c94c2c3c688dda1a1104b94c9312c1fe3219",
    "consumable.water_clear": "df829c1fdea5c746ec59023d3f0e36078acb0cbd1e77fc447a78be7a7fe3aba3",
    "consumable.willow_draught": "a8c8d5d29b3b68072943b40e44ee567ba814cb2ff93978bee4a3464d46722d15",
    "consumable.windlift": "e05f25b084dfd83d5a0c395109ac2c1a61d70694a8e6a6f74974bbaa97318a03",
    "consumable.windstride": "7f1db10d93b07a1af1921b298efedfe542d4129d85fa702bd033d0838463ed15",
    "consumable.winter_seed": "7ad64a1055e3d5e9ea28d0d450cc61ce944e515cea3fcc2f22389d737cd8a97a",
    "consumable.worldshade": "c0ab4ff339ce1abac6b15550502eca1fa9dc5ae098399a3add3c8ed742261a05",
})
# END GENERATED CONSUMABLE PINS


def consumable_program(ref, data):
    """The reviewed use program for a pinned catalogue consumable, else None. A changed row is refused."""
    import json as _json
    from .resolution import require
    pin = CONSUMABLE_PINS.get(ref["id"])
    text = data.get("catalogue_source")
    if not pin or not isinstance(text, str) or type(ref["version"]) is not int or ref["version"] != 1:
        return None
    require(hashlib.sha256(text.encode()).hexdigest() == pin, "source revision needs consumable mapping review")
    src = _json.loads(text)
    prog = CONSUMABLE_PROGRAMS[ref["id"]]
    effect, act = src["effect"], src["activation"]
    scaled = effect["quality_scaled_field"]
    require(src["scroll_spell_id"] == prog.get("scroll") and (src["form"] == "scroll") == ("scroll" in prog) and (src["form"] != "throw" or "scene" in prog) and act["consumes_unit"] is True
            and effect["personal_arcane_load"] == 0 and data["uses"] == 1
            and (act["seconds_override"] or 0) == (0 if "wear_treatment" in prog else prog.get("application", 0)),
            "unreviewed consumable terms")
    if "scroll" in prog:
        require(scaled == "none" and effect["creator_potency_snapshot"] is True and effect["duration_seconds"] is None, "unreviewed scroll terms")
    elif "wear_treatment" in prog:
        from .equipment import LEATHER_WAX_SECONDS
        require(src["form"] == "oil" and scaled == "none" and effect["duration_seconds"] == LEATHER_WAX_SECONDS,
                "unreviewed wear treatment")
    elif "scene" in prog:
        require(scaled == prog["scene"]["scaled"] and effect["duration_seconds"] == prog["scene"]["seconds"], "unreviewed consumable terms")
    elif "use" in prog:
        require(RESTORE_POOLS.get(scaled) == prog["use"]["pool"] and effect["duration_seconds"] == 0, "unreviewed consumable terms")
    else:
        require(scaled in ("duration", "none") and (effect["duration_seconds"] == prog["interval"] if "interval" in prog else
                all(e["seconds"] == effect["duration_seconds"] for e in prog["effects"])),
                "unreviewed consumable terms")
    return dict(prog, scaled=scaled == "duration")


REPAIR_RESIN_PIN = "f708a3c4ded43f0da0ef679f96eca8f38e7f9bb1708e5e5ec93ffc7bdcfae2dc"


def repair_resin(ref, data):
    from .resolution import require
    source = data.get("catalogue_source")
    require(ref["id"] == "consumable.repair_resin" and type(ref["version"]) is int and ref["version"] == 1
            and isinstance(source, str) and hashlib.sha256(source.encode()).hexdigest() == REPAIR_RESIN_PIN
            and data.get("uses") == 1, "unreviewed repair treatment")


# These terms are separate from the live map until the kernel forwards authenticated DM authority.
# Field order is damage type, dice, resistance attribute/DC, radius and maximum throw distance.
AREA_DOSES = {
    "consumable.fire_burst": ("bf1ee6c96a5081d2c2d8ee34158c22bea92b01c20ff4e2a2d0ee00b031b6fc74",
                              ("fire", 2, "AGI", 15, 2, 10)),
    "consumable.freeze_burst": ("2637dad8eca3000e149843224b7f21aa64897dc417a2137e22997c426898b5f7",
                                ("cold", 2, "VIT", 15, 2, 10)),
    "consumable.starfire_ampoule": ("48759f8f6bc5eae2cfe73654cf4869f9a76b4725a5c62f52d77bdf0187286544",
                                    ("fire", 5, "AGI", 22, 4, 15)),
}


def area_dose(ref, data):
    from .resolution import require
    terms = AREA_DOSES.get(ref["id"])
    source = data.get("catalogue_source")
    require(terms and type(ref["version"]) is int and ref["version"] == 1
            and isinstance(source, str) and hashlib.sha256(source.encode()).hexdigest() == terms[0]
            and data.get("uses") == 1, "unreviewed area consumable")
    channel, count, stat, dc, radius, distance = terms[1]
    return dict(channel=channel, count=count, stat=stat, dc=dc, radius=radius, distance=distance)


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


# Batch W1 · persistent wards with an authored movement burden, and a scoped check modifier (Stream A). Wards use
# the S2 ward channel (one identical group, strongest counts); a burden is the authored movement penalty of the same
# effect, removed with it.
W1 = ("VII.3", "D07", "D08")
SPELLS.update({
    "stone.bulwark": dict(
        digest="112841f8ad8be75e07ecb55e0c0acd6098bef20a565f7153bf35d9b385f03906", family="W1.ward-burden", rules=W1,
        covers="willing creature within 15 m: 3 DR against physical damage for 10 min with -2 m movement while it lasts; refined 1 h; mastered movement penalty 1 m; the same shell does not stack",
        blocked={"objects as targets": "R-M8-03"},
        program=dict(resolve="automatic", range_m=15, requirements=BASE, effect=_eff("ward", flat=3, seconds=600, channel="physical"),
                     burden={"meters": 2},
                     stages={"refined": {"effect": _eff("ward", flat=3, seconds=3600, channel="physical")},
                             "mastered": {"burden": {"meters": 1}}})),
    "flame.fire_shield": dict(
        digest="1c990068d009ffe1babf5cb71fe0cabce68e0bc6eef674eddfeb6f1610ad109a", family="W1.ward", rules=W1,
        covers="self: 3 DR against fire damage for 10 min; mastered 30 min; no duplicate stacking; round two A5: the first adjacent melee hit each battle round takes 1d4 fire automatically (refined 1d6), the attacker's harm terms declared before the attack's RNG",
        blocked={"reach-weapon contact (adjacency needs DM geometry) and retaliation outside battle rounds": "A5"},
        program=dict(resolve="automatic", range_m=0, requirements=BASE, targets="self",
                     effect=_eff("ward", flat=3, seconds=600, channel="fire"),
                     retaliation={"count": 1, "sides": 4, "channel": "fire"},
                     stages={"refined": {"retaliation": {"count": 1, "sides": 6, "channel": "fire"}},
                             "mastered": {"effect": _eff("ward", flat=3, seconds=1800, channel="fire")}})),
    "verdance.natural_adaptation": _buff(
        "67ebf904aa2e12bd01864610d7b5288d477dd2c13ff7ecee23b6c184d062e9e3",
        "willing touched creature: +3 to checks relying on one chosen existing sense or ordinary environmental tolerance, 1 h; refined 5 m; mastered 8 h; no new organ, magical sense or immunity",
        SM, 0, _eff("check", flat=3, seconds=3600, channel="adaptation"),
        {"adaptation": _scope(["any"], "a check relying on the existing sense or ordinary environmental tolerance chosen at casting",
                              contexts=("active", "resistance"))},
        {"refined": {"range_m": 5}, "mastered": {"effect": _eff("check", flat=3, seconds=28800, channel="adaptation")}}),
    "storm.thunderclap": _area("fe15e3dce3b65994d92c73bc18bb46749fc9c01a080432922f06c0ca85c7ec89",
        "15 m, 3 m radius: 2d6+SPI thunder per exposed creature; refined 4 m radius; mastered 3d6+SPI; round two A5: each hit target takes -2 on checks relying on hearing for one battle round (until the caster's next turn)",
        15, (2, 6), "thunder", ["radius"], 3, {"refined": _radius(4), "mastered": {"effect": _dmg(3, 6, "thunder")}},
        blocked={"the hearing penalty outside a managed battle (no round identity)": "A5"},
        area_extra=None, penalty={"sense": "hearing", "power": 2, "duration": "round"}),
})



# Round two A2 · persistent area zones (engine/zones.py): concentration-maintained, fixed at the caster's place;
# per-target attack and damage on the casting's declared exposures and on each later battle round's DM-declared
# exposure, once per target per round. Movement of the centre, exclusion zones, obscured sight, movement
# hindrance and object consequences have no consumer and stay blocked.
def _zone(digest, covers, rng, dice, channel, size, spi, stages, req=(), later=None, blocked=None):
    row = _area(digest, covers, rng, dice, channel, ["radius"], size, stages, req=req, blocked=blocked)
    row["family"] = "A2.persistent-zone"
    row["program"]["zone"] = dict(spi=spi, seconds=60, **({"later": later} if later else {}))
    return row


SPELLS.update({
    "flame.firestorm": _zone("249affca21796543ac65ecc7d6c34f8833b1539c7278b25f2fe6eda956cb1bfc",
        "40 m, 10 m radius zone, 1 min (concentration): 3d6 fire per round exposure, SPI only on each target's first hit; once per round per target; refined 12 m",
        40, (3, 6), "fire", 10, "target", {"refined": _radius(12)},
        blocked={"mastered exclusion of two stationary 2 m zones": "A2 geometry"}),
    "flame.solar_furnace": _zone("76939ec30bf47324a87c4bb4880b890f432898f39dec24dddb46e2e293c94649",
        "60 m, 4 m radius zone, 1 min (concentration): 5d6+SPI fire on a target's first hit, 3d6 on its later round exposures; refined range 90 m",
        60, (5, 6), "fire", 4, "target", {"refined": {"range_m": 90}}, later={"count": 3, "sides": 6},
        blocked={"mastered moving the point 5 m per action": "A2 geometry", "collateral ignition": "R-M8-03"}),
    "hybrid.fire_vortex": _zone("09c722318f53336f317147917b78286fe6ffeda410bd7fabfb1aa61c7ba1a81e",
        "25 m, 4 m radius zone, 1 min (concentration): first hit per target per round 2d6 fire, SPI once on the cast's first hit; allies affected; refined 6 m",
        25, (2, 6), "fire", 4, "cast", {"refined": _radius(6)},
        blocked={"mastered shifting the centre 3 m per action": "A2 geometry", "displacing weak loose debris": "R-M8-03"}),
    "hybrid.sandstorm": _zone("a08e62a7b21f06680841124808db9e48ee587fd713eb937dd99d0c10d23c7c1d",
        "25 m, 5 m radius zone with loose grit, 1 min (concentration): first hit per target per round 2d6 bludgeoning, SPI once on the cast's first hit; allies affected; refined 7 m",
        25, (2, 6), "bludgeoning", 5, "cast", {"refined": _radius(7)}, req=["loose grit present"],
        blocked={"obscured sight": "no zone sight consumer", "mastered fixed 2 m clear zone": "A2 geometry"}),
    "hybrid.northern_gale": _zone("50b485d23a5ca4c0b09817946d81a8a8abe967240eaf3d1f2fc977a7cd605285",
        "40 m, 8 m radius zone with moisture, 1 min (concentration): 3d6 cold per hit per round, SPI once on the cast's first hit; allies affected; refined 10 m",
        40, (3, 6), "cold", 8, "cast", {"refined": _radius(10)}, req=["available moisture"],
        blocked={"difficult movement": "no zone movement consumer", "mastered shifting the centre 5 m per action": "A2 geometry"}),
})

# Batch S7 · active senses (Stream A). The engine records that a sense is active: its authored kind, range,
# concentration and expiry, and the detail a mastery stage lets the adjudicator report. What is perceived,
# identification and barriers stay the adjudicator's (each row: "no automatic identification"). Ranges follow the
# authored spi_scaling exactly: max(min, base + k*SPI) + stage additions.
S7 = ("VII.3-4", "VII.8", "D05")


def _sense(kind, base_m, min_m, spi_mult=0, positive_only=False, plus_m=0, detail=None):
    out = dict(kind=kind, base_m=base_m, min_m=min_m, spi_mult=spi_mult, positive_only=positive_only, plus_m=plus_m)
    if detail:
        out["detail"] = detail
    return out


SPELLS.update({
    "arcane.detect_magic": dict(
        digest="7e5908d53142342afcd18ae6fe81b8e934d414c6eec1ebb68962b4b2a73a2e4a", family="S7.sense", rules=S7,
        covers="self: active active magic sense (fixed, base 10 m), 10m, concentration; refined: Range 20 m; mastered: Distinguish broad current where signature accessible; limits: No automatic identification, hidden lore or sight through substantial barriers",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="active_magic"), sense=_sense("active_magic", 10, 10),
                     stages={"refined": {"sense": _sense("active_magic", 20, 20)}, "mastered": {"sense": _sense("active_magic", 20, 20, detail="broad current where the signature is accessible")}})),
    "arcane.spatial_sense": dict(
        digest="61f9bd17325e077da4d2f4f66e098dab432a1fe3d70e390cd911121ce9f3c150", family="S7.sense", rules=S7,
        covers="self: active spatial distortion sense (fixed, base 20 m), 10m, concentration; refined: Range 40 m; mastered: Distinguish stable anchor from transient distortion; limits: No mapping concealed mundane spaces or reading future destinations",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="spatial_distortion"), sense=_sense("spatial_distortion", 20, 20),
                     stages={"refined": {"sense": _sense("spatial_distortion", 40, 40)}, "mastered": {"sense": _sense("spatial_distortion", 40, 40, detail="stable anchor or transient distortion")}})),
    "flame.heat_sense": dict(
        digest="170b91ce34304bc37e209c5ef4980d1c9a2b251318749a5df7ee243044018f79", family="S7.sense", rules=S7,
        covers="self: active thermal sense (range max(3,10+SPI) m), 10m, concentration; refined: Range +5 m; mastered: Distinguish stationary from moving heat sources; limits: Solid barriers block sensing; no identity or exact diagnosis",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="thermal"), sense=_sense("thermal", 10, 3, spi_mult=1),
                     stages={"refined": {"sense": _sense("thermal", 10, 3, spi_mult=1, plus_m=5)}, "mastered": {"sense": _sense("thermal", 10, 3, spi_mult=1, plus_m=5, detail="stationary or moving heat source")}})),
    "frost.cold_trace": dict(
        digest="ed63770957dc8be24016b8f8d1f4f7f36cf1f0fc4c9a50bbee13979daced3d08", family="S7.sense", rules=S7,
        covers="self: active ice and standing water sense (range max(3,10+SPI) m), 10m, concentration; refined: Range +5 m; mastered: Distinguish flowing from standing water; limits: No sensing blood or water inside creatures; solid barriers block",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="ice_and_standing_water"), sense=_sense("ice_and_standing_water", 10, 3, spi_mult=1),
                     stages={"refined": {"sense": _sense("ice_and_standing_water", 10, 3, spi_mult=1, plus_m=5)}, "mastered": {"sense": _sense("ice_and_standing_water", 10, 3, spi_mult=1, plus_m=5, detail="flowing or standing water")}})),
    "stone.seismic_listen": dict(
        digest="4bb7af877c4a2b9223f6158c2b2772f68047ed7e39afd9bf2c66878b178ce02a", family="S7.sense", rules=S7,
        covers="self touching solid ground: active ground vibration sense (range max(5,15+2*SPI) m), 10m, concentration; refined: Range +10 m; mastered: Distinguish approximate direction and number of large sources; limits: No visual image or identification; airborne targets invisible",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "caster touching solid ground", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="ground_vibration"), sense=_sense("ground_vibration", 15, 5, spi_mult=2),
                     stages={"refined": {"sense": _sense("ground_vibration", 15, 5, spi_mult=2, plus_m=10)}, "mastered": {"sense": _sense("ground_vibration", 15, 5, spi_mult=2, plus_m=10, detail="approximate direction and number of large sources")}})),
    "stone.stone_sense": dict(
        digest="d3b4da2cc71abf2d0e1191dae9f8a1a54fa4261a6819c6daaf3bb8debecc9257", family="S7.sense", rules=S7,
        covers="self touching ground: active mineral change and void sense (range max(2,5+SPI) m), 10m, concentration; refined: Range +5 m; mastered: Distinguish broad material classes; limits: No creature tracking or exact composition without examination",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "caster touching ground", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="mineral_change_and_void"), sense=_sense("mineral_change_and_void", 5, 2, spi_mult=1),
                     stages={"refined": {"sense": _sense("mineral_change_and_void", 5, 2, spi_mult=1, plus_m=5)}, "mastered": {"sense": _sense("mineral_change_and_void", 5, 2, spi_mult=1, plus_m=5, detail="broad material class")}})),
    "storm.echo_locate": dict(
        digest="66030679ee54fe56401952c4da71aea0b68fc842467d0a02510f81491bf2067d", family="S7.sense", rules=S7,
        covers="self: active solid boundaries sense (range max(3,10+SPI) m), 1m, concentration; refined: Range +5 m; mastered: Distinguish moving solid objects; limits: No visual detail; sound may be noticed; noise interferes",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=60, channel="solid_boundaries"), sense=_sense("solid_boundaries", 10, 3, spi_mult=1),
                     stages={"refined": {"sense": _sense("solid_boundaries", 10, 3, spi_mult=1, plus_m=5)}, "mastered": {"sense": _sense("solid_boundaries", 10, 3, spi_mult=1, plus_m=5, detail="moving solid object")}})),
    "verdance.plant_sense": dict(
        digest="b421b5678b5ae364fd8bfdd8b9a1c39b4a162e3aa4b5a2ebbc21c29fa8e5a6f1", family="S7.sense", rules=S7,
        covers="self: active vegetation sense (range max(3,10+SPI) m), 10m, concentration; refined: Range +5 m; mastered: Recognize recently disturbed plants; limits: No creature thoughts or exact disease diagnosis",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="vegetation"), sense=_sense("vegetation", 10, 3, spi_mult=1),
                     stages={"refined": {"sense": _sense("vegetation", 10, 3, spi_mult=1, plus_m=5)}, "mastered": {"sense": _sense("vegetation", 10, 3, spi_mult=1, plus_m=5, detail="recently disturbed plants")}})),
    "verdance.scent_trail": dict(
        digest="d7af3a2bc668ec666e73146a1e5ba19892f73223e345899f703d56c646073cf0", family="S7.sense", rules=S7,
        covers="self: active biological scent sense (range max(3,10+SPI) m), 10m, concentration; refined: Duration 30m; mastered: Range +10 m; limits: No automatic identification, wind or contamination may hinder",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["somatic", "mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=600, channel="biological_scent"), sense=_sense("biological_scent", 10, 3, spi_mult=1),
                     stages={"refined": {"effect": _eff("sense", seconds=1800, channel="biological_scent")}, "mastered": {"sense": _sense("biological_scent", 10, 3, spi_mult=1, plus_m=10)}})),
    "umbra.shadow_sight": dict(
        digest="68072ebfccdbb20d9d0bfa5df07bf623b00abe961e56411a4c642ff231a91cb2", family="S7.sense", rules=S7,
        covers="self: active darkness vision sense (range + 2\u00d7max(0,SPI) m), 1 hour; refined: Perception in darkness retains ordinary visual detail; mastered: Duration 8 hours; limits: Does not penetrate solid barriers, fog, magical concealment or invisibility",
        blocked={},
        program=dict(resolve="automatic", range_m=0, requirements=["mental", "authored target and limitations satisfied"], targets="self",
                     effect=_eff("sense", seconds=3600, channel="darkness_vision"), sense=_sense("darkness_vision", 15, 15, spi_mult=2, positive_only=True),
                     stages={"refined": {"sense": _sense("darkness_vision", 15, 15, spi_mult=2, positive_only=True, detail="ordinary visual detail retained in darkness")}, "mastered": {"effect": _eff("sense", seconds=28800, channel="darkness_vision")}})),
})


# Batch M0 · minor techniques (VII.3-4 "Minor magic is free, harmless, generally no roll, not a workaround for paid
# spell capabilities"; VII.8 minor casting is immediate; DECISIONS: base minor techniques remain free). Each is a
# cosmetic program: no roll, no MP, no state, no mechanical stage. The authored subject and limitations stay the
# adjudicator's declaration; refined and mastered changes are descriptive only, except Candlelight's 1 m range.
# Round-two ruling A4: in battle an immediate minor technique uses no action; it stays cosmetic and stateless.
M0 = ("VII.3-4", "VII.8")


def _minor(digest, range_m, covers, targets="self", stages=None):
    program = dict(resolve="automatic", range_m=range_m, requirements=list(MENTAL), effect=_eff("cosmetic"), targets=targets)
    if stages:
        program["stages"] = stages
    return dict(digest=digest, family="M0.minor-technique", rules=M0, covers=covers, blocked={}, program=program)


SPELLS.update({
    "minor.arcane.arcane_glimmer": _minor("cc9e0ea08caf32a64937baf7bb737d56610d80a77b01ef87c30e2a0b24efbab6", 0,
        "cosmetic, free, no roll: produce a harmless visible shimmer around fingertips; refined/mastered descriptive"),
    "minor.arcane.feather_lift": _minor("691a51008869f3ee5714c9451afd78e5b7ecc2fbfddc4d9c9e749213700ac535", 1,
        "cosmetic, free, no roll: suspend a feather or similarly negligible object; refined/mastered descriptive"),
    "minor.arcane.force_tap": _minor("89f5719d371abf6ce9269ca0d62edb15bd7f91e0e98bacae596f98705a99a1f8", 0,
        "cosmetic, free, no roll: create a barely perceptible tap on an unattended decorative surface; refined/mastered descriptive"),
    "minor.arcane.static_align": _minor("385d9118b4ecb2cccf3032c191b469efe64e3ba1961c34a117aa72b7aa363311", 0,
        "cosmetic, free, no roll: align a few loose lightweight decorative pieces on a flat surface; refined/mastered descriptive"),
    "minor.arcane.tiny_orbit": _minor("67cbfd69590b1aa1391771703690046a637848c75d8202b00ce634282ca14185", 1,
        "cosmetic, free, no roll: move a grain-sized harmless object in a small decorative circle; refined/mastered descriptive"),
    "minor.flame.candlelight": _minor("36fabd7d1660cabdcb71ede668b36f7e586b8bb8361f5258015f8003028c14a2", 0,
        "cosmetic, free, no roll: ignite a prepared candle wick or tiny tinder fragment; refined range 1 m; mastered descriptive", stages={"refined": {"range_m": 1}}),
    "minor.flame.cool_trinket": _minor("451eec0c94b94c4ea06b769798b666da9dfdf53d8e2c4f57f765f31261842e4e", 0,
        "cosmetic, free, no roll: reduce a small inanimate object's uncomfortable surface heat; refined/mastered descriptive"),
    "minor.flame.ember_color": _minor("b51fb1ee11e666916c5dd2a7fa2801c804a705cf34d95f016915850373196785", 0,
        "cosmetic, free, no roll: adjust hue of a tiny existing flame; refined/mastered descriptive"),
    "minor.flame.warm_sip": _minor("048521d37167d0fff64db60a478f6fd869d25f0adc21d55fe24b2b0e574a9697", 0,
        "cosmetic, free, no roll: warm a cup of drink to comfortable temperature; refined/mastered descriptive"),
    "minor.flame.wax_softener": _minor("c78c0b5ca0cd14be24c59d5cab967f63d5a6e2a54a37987bf0ffdb40310431f8", 0,
        "cosmetic, free, no roll: soften a small quantity of wax for decorative use; refined/mastered descriptive"),
    "minor.frost.cool_sip": _minor("9d595071c31e20b14127c5ce6f20b4895ad954cae8c2333a607616c46ba91247", 0,
        "cosmetic, free, no roll: chill a cup of beverage; refined/mastered descriptive"),
    "minor.frost.dew_drop": _minor("2074de3ac7ddea05e67530d79cc5e5c3dd75e722aed588e26d6c84fcc060f816", 0,
        "cosmetic, free, no roll: gather a few drops of existing moisture onto a fingertip; refined/mastered descriptive"),
    "minor.frost.frost_pattern": _minor("35615f0fe81a80487636fd76aa42b23f2772ad680d553e8e42cc895a7ca84b18", 0,
        "cosmetic, free, no roll: make a thin decorative frost pattern on suitable glass; refined/mastered descriptive"),
    "minor.frost.ice_bead": _minor("f2097077daddf8e534b4994266df2079c0073f3c4e13dba698db9a0a130c2f09", 0,
        "cosmetic, free, no roll: freeze a teaspoon of available water into a decorative bead; refined/mastered descriptive"),
    "minor.frost.mist_puff": _minor("81715c45b27c708cce0c4e34f02d18a717da6ab8a176d0c9f088eb649b8c844e", 1,
        "cosmetic, free, no roll: create a tiny harmless puff of condensed moisture; refined/mastered descriptive"),
    "minor.radiance.clear_speck": _minor("edb9b540c5fdbab7f7bb81aec73694913f62e211a8bc6ef00cd15f1cb272953e", 0,
        "cosmetic, free, no roll: remove a trivial amount of ordinary grime from a small inanimate surface; refined/mastered descriptive"),
    "minor.radiance.glow": _minor("4d76404d9bee9b5bc735fcfc8deb18152392053ab62dad4356f32ad0d79b2eea", 1,
        "cosmetic, free, no roll: emit a soft thumb-sized visible glow; refined/mastered descriptive"),
    "minor.radiance.greeting_spark": _minor("b8fab32bb96d7761377518f83cffc3c7cd73fd01bdf074e403ded8cd6a8208dc", 1,
        "cosmetic, free, no roll: produce a momentary harmless luminous greeting; refined/mastered descriptive"),
    "minor.radiance.soothe": _minor("b80722d48c1c68d7635b8f9b9cfb299a7d5d59ae4d4eee46620c7a50de0c4d0a", 0,
        "cosmetic, free, no roll: relieve minor ordinary discomfort for 1 minute; refined/mastered descriptive; willing touched target", targets="self_or_willing"),
    "minor.radiance.sun_dot": _minor("4e57bc4d67bf39896e0fec61e63d2169ce6ce529b7c9a719decb84a34b46e5d8", 1,
        "cosmetic, free, no roll: place a tiny decorative luminous point on an object; refined/mastered descriptive"),
    "minor.stone.clay_pinch": _minor("afaa222cd1d09f90bf232e345ecc6a6b0117fe444ce4743a13443bc4281ea757", 0,
        "cosmetic, free, no roll: shape thumb-sized moist clay into a simple decorative form; refined/mastered descriptive"),
    "minor.stone.dust_sweep": _minor("a4a9a1891114bfdc16b1627268f4009e1a6d196cb5cf84c1f87927cbe109427a", 0,
        "cosmetic, free, no roll: gather a pinch of loose mineral dust into a small pile; refined/mastered descriptive"),
    "minor.stone.mineral_glint": _minor("4ac112bfd49e99b4617a2eea47f3a46d204d11123051830249089d96159c4b3a", 0,
        "cosmetic, free, no roll: orient a tiny reflective mineral surface to catch existing light; refined/mastered descriptive"),
    "minor.stone.pebble_polish": _minor("211a8c2d434e589da6b28f60e034b83380f74f63aa197371d2a901a0eae8115c", 0,
        "cosmetic, free, no roll: smooth a tiny ordinary pebble's exterior; refined/mastered descriptive"),
    "minor.stone.sand_script": _minor("2b4ed176bc76369b6bc8809276a17f4cdd9a50372f4b3c4a9f0ab38e41d6ec62", 0,
        "cosmetic, free, no roll: trace decorative lines in loose sand; refined/mastered descriptive"),
    "minor.storm.air_ribbon": _minor("c9840380859a90222b5e5e412e1424b5aee0ce4c6e754b13dafad1bb56149bc2", 0,
        "cosmetic, free, no roll: make a tiny visible existing ribbon flutter decoratively; refined/mastered descriptive"),
    "minor.storm.dry_fingertips": _minor("3a03b78b054d32dee0d440a44c0af55d8c6de87e3656edee8e000d526955007f", 0,
        "cosmetic, free, no roll: remove ordinary surface moisture from fingertips; refined/mastered descriptive"),
    "minor.storm.gentle_breeze": _minor("531a15e4df528248b0c17447d2cc096224bcd2c2be0c23895fda038d84de0872", 1,
        "cosmetic, free, no roll: create a small comfortable breeze for a minute; refined/mastered descriptive"),
    "minor.storm.paper_flutter": _minor("97fc96383e22156ba863f6883aeda915d4c331f149028bb2119b4624d2535696", 1,
        "cosmetic, free, no roll: move a loose scrap of paper through nearby air; refined/mastered descriptive"),
    "minor.storm.soft_chime": _minor("48f36257bf0c6950244e3c96aef2cd440280093d7ccd3dd8827aa197820e5b47", 1,
        "cosmetic, free, no roll: produce a faint musical tone; refined/mastered descriptive"),
    "minor.umbra.dimwick": _minor("90012b4eee9f57a5dee50f703eaca620e854a93e8cd2ca8ec4a7688bf47420ce", 0,
        "cosmetic, free, no roll: dim a candle's apparent glow for 1 minute without altering actual heat; refined/mastered descriptive"),
    "minor.umbra.dusk_tint": _minor("16e18f2d4e9d1165db5015e9deb0f3deecb88b114d5cd70cbc02d76d80d861e4", 1,
        "cosmetic, free, no roll: alter the apparent shade of a small nonliving surface; refined/mastered descriptive"),
    "minor.umbra.paper_silhouette": _minor("021fe6c32a459545d35339f1ff8cfda27f8b1337236a8437f3c12b3198217af6", 1,
        "cosmetic, free, no roll: project a palm-sized stationary silhouette on a nearby surface; refined/mastered descriptive"),
    "minor.umbra.shadow_doodle": _minor("5b1f2e311142f1c137884d1025419c1a6481d5b232cfacccf2c19f52bfef407d", 1,
        "cosmetic, free, no roll: draw a tiny temporary image in existing shadow; refined/mastered descriptive"),
    "minor.umbra.soft_outline": _minor("9150847d70dc2eb4a65e63397131784078dba5db26f64a4fd0a8dab8742bbe65", 0,
        "cosmetic, free, no roll: soften the apparent edge of an unattended small decorative object; refined/mastered descriptive"),
    "minor.verdance.bud_opening": _minor("483f852e8eb09c956e3f0f7f582377336174bb870aec70222d39443130954d44", 0,
        "cosmetic, free, no roll: encourage a nearly ready flower bud to open naturally; refined/mastered descriptive"),
    "minor.verdance.freshen_leaf": _minor("b509678faf3f01adbd20a43e56698f01329e91961469dffd51e57c2dc92a90d4", 0,
        "cosmetic, free, no roll: revive the appearance of a slightly wilted viable leaf with available water; refined/mastered descriptive"),
    "minor.verdance.garden_scent": _minor("ec1797e080e1b3306b8a1823d587e8d89246464cd508b65ff2d1914e5d21e42d", 0,
        "cosmetic, free, no roll: encourage a natural scent from a suitable existing flower; refined/mastered descriptive"),
    "minor.verdance.leaf_curl": _minor("89bf9dd34ecddd82f5cd823f1d12104710097f1288d85de2e17047fbcf4a3fbc", 0,
        "cosmetic, free, no roll: gently curl a small living leaf without injury; refined/mastered descriptive"),
    "minor.verdance.seed_turn": _minor("279bf61cf6e7991b01186229b0ce181cde8b2e9d29f6eeb4d9c2f1026ad3cc7a", 0,
        "cosmetic, free, no roll: orient one loose viable seed for ordinary planting; refined/mastered descriptive"),
})


# Batch R1 · rituals of restoration and rest recovery (round two A1, A8, A9). A ritual is one timed interruptible
# activity (encounter.ritual) of the exact authored duration; the unquantified site, material and focus
# requirements are DM-attested at commencement. Rest benefits resolve once at the completion of the next
# uninterrupted eight-hour block that starts while they last, inside injury-limited recovery and the D02 ceiling.
R1 = ("VII.3", "D02", "A1", "A8", "A9")
SITE = ["prepared site", "appropriate materials"]
RITE_TARGET = dict(targets="willing_living", range_m=0, resolve="automatic")


def _ritual(seconds, attested=SITE):
    return {"seconds": seconds, "attested": list(attested)}


SPELLS.update({
    "verdance.accelerate_recovery": dict(
        digest="f802d230bfe5d3380f398db5d3d2fac9f7a84bd6c59aae4d12d31b729c41af9f", family="R1.rest-recovery", rules=R1,
        covers="30 min ritual (refined 15 min), willing living creature touched: +1d6+SPI HP at the next qualifying rest block within 8 h (mastered 1d8); recast replaces",
        blocked={},
        program=dict(RITE_TARGET, requirements=BASE, ritual=_ritual(1800),
                     effect=_eff("recovery", 1, 6, spi=True, seconds=28800, channel="rest"),
                     stages={"refined": {"ritual": _ritual(900)},
                             "mastered": {"effect": _eff("recovery", 1, 8, spi=True, seconds=28800, channel="rest")}})),
    "verdance.tissue_renewal": dict(
        digest="071a0acbb98a8bda9edacfea9a50c056fdf43063906a0fae70a0beaae0b610cb", family="R1.rest-recovery", rules=R1,
        covers="1 h ritual (refined 30 min), willing living creature touched: +2d6+SPI HP at the next qualifying rest block within 24 h (mastered 2d8); recast replaces",
        blocked={},
        program=dict(RITE_TARGET, requirements=BASE, ritual=_ritual(3600),
                     effect=_eff("recovery", 2, 6, spi=True, seconds=86400, channel="rest"),
                     stages={"refined": {"ritual": _ritual(1800)},
                             "mastered": {"effect": _eff("recovery", 2, 8, spi=True, seconds=86400, channel="rest")}})),
    "hybrid.accelerated_regeneration": dict(
        digest="5719ab06f63aff95993f69fa449f2e95300da2becf0fb2e4d7489e2c40698875", family="R1.heal-and-recovery", rules=R1,
        covers="1 h ritual (refined 30 min), willing living creature touched: heal max(0,2d6+SPI) within the recoverable ceiling (mastered 3d6+SPI) and +1d6 HP (no SPI) at the next qualifying rest block within 8 h",
        blocked={},
        program=dict(RITE_TARGET, requirements=BASE, ritual=_ritual(3600),
                     effect=_eff("heal", 2, 6, spi=True, channel="acute"),
                     recovery={"count": 1, "sides": 6, "spi": False, "seconds": 28800},
                     stages={"refined": {"ritual": _ritual(1800)},
                             "mastered": {"effect": _eff("heal", 3, 6, spi=True, channel="acute")}})),
    "radiance.restoration": dict(
        digest="5bf2d3879274b13d52cbabc44668d2338a6da0c653270e238feafb3708f956cd", family="R1.reconstruction", rules=R1,
        covers="1 h ritual (refined 30 min), willing living creature touched: heal max(0,5d6+SPI) within the recoverable ceiling and repair one identified structural or catastrophic injury the DM attests reconstructible; never regrows absent anatomy",
        blocked={"mastered: a second related functional impairment of the same injury": "no functional-impairment record (A9)"},
        program=dict(RITE_TARGET, requirements=["verbal", "somatic", "authored target and limitations satisfied"],
                     ritual=_ritual(3600, ["appropriate restorative focus"]),
                     effect=_eff("heal", 5, 6, spi=True, channel="reconstruct"),
                     stages={"refined": {"ritual": _ritual(1800, ["appropriate restorative focus"])}})),
})


# Batch X1 · anti-magic (round two A3, R-M8-05/06). A genuine opposed contest: challenger d20 + INT + current
# proficiency + affinity + the authored mastery modifier against the originating magic's pinned terms (dispel) or its
# caster's live terms (counterspell); ties favor the existing magic. Dispel reaches tier 0-III, Greater Dispel
# through V; effects without a pinned basis (legacy, creature, item, dose) are refused. Observation is an active
# magical sense in range, a manifest cast, or DM attestation. One dispel attempt per dispeller and effect until the
# DM records changed circumstances.
X1 = ("VII.3", "D01", "D05", "R-M8-05", "R-M8-06")
SPELLS.update({
    "arcane.counterspell": dict(
        digest="0c458074b5254765399c3980268058c5fb8434b46c46b7350536cd08ae7bd030", family="X1.counterspell", rules=X1,
        covers="reaction to one observed live cast within 20 m (refined 30 m): both sides spend; INT+Arcane+affinity against the caster's live terms; success leaves the cast without effect or rolls; mastered +1",
        blocked={"group and area casts": "single-target cast path only (A3)"},
        program=dict(resolve="automatic", range_m=20, requirements=MENTAL, effect=_eff("counter", channel="antimagic"),
                     antimagic={"mode": "counter", "modifier": 0},
                     stages={"refined": {"range_m": 30}, "mastered": {"antimagic": {"mode": "counter", "modifier": 1}}})),
    "arcane.dispel": dict(
        digest="0690d1d7e224616908ec89e12cd8b248d78c3d3db9d93a54ddd907c075cf89ec", family="X1.dispel", rules=X1,
        covers="action against one observed ongoing spell effect of tier 0-III within 15 m (refined 25 m) with a pinned basis: ends it on a won contest; mastered +1; one attempt per effect until circumstances change",
        blocked={"permanent physical consequences and unpinned magic": "R-M8-06 (b)-(c)"},
        program=dict(resolve="automatic", range_m=15, requirements=BASE, effect=_eff("dispel", channel="antimagic"),
                     antimagic={"mode": "dispel", "modifier": 0, "max_tier": 3},
                     stages={"refined": {"range_m": 25}, "mastered": {"antimagic": {"mode": "dispel", "modifier": 1, "max_tier": 3}}})),
    "arcane.greater_dispel": dict(
        digest="82dce15776a49942a5e511bd100ddc751cc5677a5b81d0cdefc9a6f5afd1e5d6", family="X1.dispel", rules=X1,
        covers="action against one observed ongoing spell effect through tier V within 25 m (refined 40 m) with a pinned basis; mastered +2; one attempt per effect until circumstances change",
        blocked={"artifacts, permanent matter change and unpinned magic": "R-M8-06 (b)-(c)"},
        program=dict(resolve="automatic", range_m=25, requirements=BASE, effect=_eff("dispel", channel="antimagic"),
                     antimagic={"mode": "dispel", "modifier": 0, "max_tier": 5},
                     stages={"refined": {"range_m": 40}, "mastered": {"antimagic": {"mode": "dispel", "modifier": 2, "max_tier": 5}}})),
})


# Section 7 · the last damaging areas. A line is a declared shape like any other; a zone's authored exceptions are typed:
# `first_only` (only the cast's first hit deals damage), `push_m`, `split` (even shares of one roll) and
# `automatic_later` (later contact needs no attack roll).
S7D = ("VII.3-4", "R-M8-01", "D08", "A2")


def _ground(digest, covers, rng, dice, channel, shape, size, stages, zone=None, req=(), blocked=None, **extra):
    row = _area(digest, covers, rng, dice, channel, [shape], size, stages, req=req, blocked=blocked)
    row["family"], row["rules"] = "S7.ground", S7D
    if zone is not None: row["program"]["zone"] = dict({"spi": "cast", "seconds": 60}, **zone)
    row["program"].update(extra)
    return row


def _line(n):
    return {"area": {"shapes": ["line"], "size_m": n}}


SPELLS.update({
    "flame.wall_of_flame": _ground("ea49561ef544602126dfaf930629e1f86a383830878a52aed22e82ce638e7282",
        "25 m, line up to 12 m, 1 min (concentration): 2d6 fire on each creature's first exposure in a round, SPI once per cast; refined 18 m; mastered 10 min",
        25, (2, 6), "fire", "line", 12, {"refined": _line(18), "mastered": {"zone": {"spi": "cast", "seconds": 600}}}, zone={}),
    "flame.heat_metal": _ground("005f0d4934921693bc6e507f9368b263523372c648a15854717639946c1e2ca6",
        "15 m, one exposed metal object, 1 min (concentration): 1d6+SPI fire to an unwilling holder on the first hit, then 1d6 without a roll at each turn start while contact continues; refined 25 m; mastered 10 kg",
        15, (1, 6), "fire", "radius", 1, {"refined": {"range_m": 25}, "mastered": {}}, zone={"automatic_later": True},
        req=["one exposed metal object within the authored mass"], area=dict(shapes=["radius"], size_m=1, max=1)),
    "hybrid.crown_of_tempests": _ground("cf1b3ad70df65cba5556a2a92e975ea59969d97814143803f26fdd7da956f60e",
        "60 m, 10 m radius, 1 min (concentration): first hit per creature per round 4d6 split evenly between fire and lightning, SPI once per cast; allies affected; refined 13 m",
        60, (4, 6), "fire", "radius", 10, {"refined": _radius(13), "mastered": {}}, zone={"split": ["fire", "lightning"]},
        blocked={"mastered: two clear 2 m zones": "the DM leaves those creatures out of the exposure"}),
    "stone.earth_tremor": _ground("fa45e52d3d217ddb62bff55986963921d02087ad4c8f5a66c3b46043631106dd",
        "20 m, 5 m radius: 2d6+SPI bludgeoning and prone for each creature hit; refined 7 m; mastered 3d6; flying creatures are not exposed",
        20, (2, 6), "bludgeoning", "radius", 5, {"refined": _radius(7), "mastered": {"effect": _dmg(3, 6, "bludgeoning")}}, topple=True),
    "storm.cyclone": _ground("6f2d54848f762d06f3f5b8a6c02668c94a6729e3f2b5de79f66900909f6ca4ec",
        "25 m, 5 m radius, 1 min (concentration): each creature's first hit in a round pushes it 3 m and knocks it prone; 2d6+SPI thunder on the cast's first hit only; allies affected; refined 7 m; mastered the DM may shift the centre 3 m per action",
        25, (2, 6), "thunder", "radius", 5, {"refined": _radius(7), "mastered": {}}, zone={"first_only": True, "push_m": 3}, topple=True),
    "storm.thunder_barrier": _ground("30697832a62f8d0c8b48bca5d37311acd225329c4c04c0641ae897ff3ce050d6",
        "30 m, line 12 m, 1 min (concentration): 3d6 thunder on each creature's first crossing in a round, SPI on the cast's first hit; refined 18 m; mastered 10 min",
        30, (3, 6), "thunder", "line", 12, {"refined": _line(18), "mastered": {"zone": {"spi": "cast", "seconds": 600}}}, zone={}),
})


def row_digest(authored):
    from .kernel import encode
    return hashlib.sha256(encode(authored).encode()).hexdigest()


def spell_program(ref, entry):
    """The reviewed program for this exact authored row, or None if it is unmapped."""
    if "program" in entry:
        return entry["program"]
    m = SPELLS.get(ref["id"])
    if not m:   # M8 section 7: a spell the DM frames
        from .workings import program
        return program(ref, entry)
    if ref["version"] != 1:
        return None
    require(row_digest(entry["authored"]) == m["digest"], "source revision needs mapping review")
    return m["program"]


# ---- M8C perks: the 150 entries of review/Caldris-Perks-v0.1.zip (catalogue sha256 d42238b4...) ----------------
# Each program lists the executable facets of one pinned row and names every facet not yet executable:
#   pending  - the native consumer exists but is not wired yet (a later tranche of this batch);
#   blocked  - no native primitive exists for the facet (named dependency).
# A perk is purchasable only when nothing is pending or blocked: no point buys a partial or placeholder effect.
# Facets:
#   maxima   - additions to derived quantities: hp, sp, mp, carry_kg, capacity, movement_m, extra_concentration,
#              mp_regen (MP per eligible hour), rest_hp_pct (extra % of maximum HP per safe 8-hour block),
#              injury (VIT injury-resistance roll), concentration (D05 maintenance roll).
#   checks   - scopes a DM adjudication may claim for a check (characters.trait_checks): skills, attributes,
#              contexts, grant (bonus/advantage), amount, against; excludes names perks that do not stack with it
#              on the same check (highest applies); cap bounds the sum of a named group.
#   effects  - M8.1 perk tranche: native consumers keyed by PERK_EFFECTS; the engine applies them only where its own
#              state establishes the trigger (attack profile, maneuver, rest, payment, journey), never from prose.
PERK_EFFECTS = {
    "heavy_melee_damage": "flat damage on a hit with a heavy melee weapon (encounter.physical)",
    "heavy_melee_armor_penetration": "penetration against worn physical armor, heavy melee weapon hit",
    "brutal_critical_dice": "extra base die after natural-20 doubling, STR melee weapon hit",
    "structure_damage_multiplier": "M8.3: final damage after DR of a melee weapon strike on a DM door or surface feature (strike_feature)",
    "called_strike_dc_reduction": "Called Strike DC reduction with a finesse melee or ranged weapon",
    "ranged_cover_reduction": "partial/substantial cover bonus reduction on ranged weapon attacks",
    "stationary_ranged_accuracy": "ranged weapon attack beyond engaged range (2 m) without having moved this turn",
    "bow_effective_range_pct": "bow and crossbow effective range percentage (round down)",
    "heavy_armor_surcharge_reduction": "heavy armor strenuous surcharge reduction when meeting its Strength",
    "cleave_sp_reduction": "Cleave maneuver SP reduction",
    "offhand_sp_reduction": "light off-hand attack SP reduction",
    "grapple_sp_reduction": "grapple initiation SP reduction",
    "grapple_initiate": "opposed grapple initiation bonus",
    "shove_attack": "opposed shove bonus",
    "shove_extra_displacement_m": "extra displacement allowance on a won displacing shove",
    "resist_disarm": "opposed resistance to disarm",
    "maintain_grapple": "grappler's opposed total against an escape",
    "resist_grapple_shove": "opposed resistance to grapples and shoves",
    "resist_prone": "opposed resistance to a shove that knocks prone",
    "escape_mundane": "escape a grapple or a mundane (current-less) creature hold",
    "sprint_sp_reduction": "Sprint SP reduction",
    "sp_rest_seconds": "safe rest duration that restores full SP",
    "vitality_rule": "vitality-casting HP per missing MP: channel (1 then 2) or mastery (1 each)",
    "walk_speed_pct": "solo overland walking speed percentage before terrain and weather",
    "treatment_near_success": "a near success on native nonmagical stabilization counts as success",
    "routine_stabilization_time": "halved stabilization time; native stabilization already takes the one-action minimum",
    "mundane_craft_check": "completion check bonus: craft recipe, no mana, every output a non-consumable object",
    "mundane_craft_quality_dc_reduction": "superior and masterwork quality DC reduction on that same check",
    "foot_terrain_bonus": "solo on-foot terrain multiplier bonus in forest, hills or swamp (cap 100)",
    # Stream A · magic study, research and modification (existing study_spell, research and spell_plan consumers).
    "research_theory_check": "bonus on the theory-stage check of original magical research",
    "research_progress_pct": "original magical research time credited toward the baseline at this percentage (round down)",
    "modification_dc_reduction": "creative modification control DC reduction (authored or improvised; never cosmetic)",
    "modification_surcharge_reduction": "minor/moderate/major extra MP and a positive fundamental surcharge, each minimum 1",
    "hybrid_learning_check": "bonus on hybrid-spell learning checks and on hybrid research experiment-stage checks",
    "reservoir_transfer_pct": "personal mana transfer into a compatible reservoir: progress per hour at this percentage, MP conserved",
    "spell_study_pct": "independent or incomplete spell study speed, at this percentage, after method and INT multipliers (ruling A10)",
    "learning_failure_work_pct": "additional study work after a failed or near-success spell learning check, at this percentage, rounded up to whole minutes",
    # M8.2 limited-use lifecycle (engine/limited.py): a key listed in USE_SCOPES spends one perk_use per scope.
    "second_wind_sp": "use_perk action in an encounter: recover SP up to maximum",
    "relentless_sp": "SP recovered when a DM-claimed melee attack reduces a hostile threat to 0 HP",
    "opportunist_d6": "d6 precision damage on a finesse or ranged weapon hit with net advantage",
    "refuse_death_seconds": "seconds added to the initial dying window from lethal damage",
    "indomitable": "declared reroll of a failed injury resistance check",
    "quick_draw": "free hand/carried weapon or focus move once the round's native free draw is spent",
    "unflagging_sp": "SP off one paid physical maneuver of at least 2 SP",
    "mana_nexus_mp": "MP restored by ten uninterrupted minutes of meditation",
    "hold_the_line_sp": "reaction SP for advantage against a shove or a pulling grapple",
    "hold_the_line_free": "Hold the Line costs 0 SP",
    # Section 5 (engine/techniques.py and the consumers it names).
    "free_stand": "standing from prone on one's own turn without the action (release_condition recover)",
    "extra_defense_reaction": "a further reaction each round for Dodge or Parry only, used first",
    "normal_pace_stealth": "removes the DM's stated Stealth penalty for an ordinary walking pace",
    "peerless_dr": "2 SP on a finesse or ranged Called Strike: ignore this much worn DR and +2 to hit",
    "perfect_evasion": "3 SP: defense against one attack that hit despite a Dodge, compared with the same dice",
    "phantom_step_m": "extra metres after a successful Vanishing Act",
    "riposte_sp": "SP for one melee counterattack when the Parry bonus itself caused the miss",
    "vanish_sp": "SP for a Stealth check within movement on one's own turn",
    "precise_near_success_pct": "share of a precise procedure's near-success extra work (undertake)",
    "precise_binary": "bonus on native stabilization by precise instruments",
    "dodge_mana": "personal MP that pays for a Dodge against a physical-defense spell attack",
    "spellstep_m": "metres moved after such a Dodge makes the spell miss",
    "labor_pct": "strength-limited digging, hauling and demolition rate (undertake)",
    "records_pct": "organized record search rate (undertake)", "rumors_pct": "rumor gathering rate (undertake)",
    "planning_pct": "personal business planning rate (undertake)", "reform_pct": "institutional planning rate (undertake)",
    "camp_pct": "field camp work rate (undertake)",
    "command_bonus": "action, 2 SP: an ally's next weapon attack or physical check", "command_allies": "allies commanded at once, to 20 m",
    "rally_sp": "action: up to three allies repeat a resistance check against an ongoing fear",
    "mundane_craft_pct": "mundane non-consumable crafting rate", "device_craft_pct": "mechanical device construction rate",
    "device_craft_check": "mechanical device completion check", "device_quality_dc_reduction": "device quality DC from fine upward (not with Master Artisan)",
    "method_check": "a project's first completion check; or a quarter less work, chosen at the start",
    "skill_study_pct": "deliberate skill study rate (train: study)", "theory_study_pct": "further rate for a nonmagical skill",
    "research_retry_pct": "one failed theory check in a project costs this share of a stage's work instead",
    "ritual_work_pct": "the caster's own ritual work rate", "ritual_coordination": "a participant's next ritual check",
    "overcast_halves": "an Overcast intensity in halves: 3, 4 or 6", "relic_load": "load removed from one chosen worn enchantment",
    "spiritual_ward": "reaction, 2 SP: magical resistance against one effect", "spiritual_ward_sp_reduction": "Spiritual Ward SP reduction",
    "crush_dice": "2 SP action on a grappled creature: d6 + STR after a won opposed grapple check",
    "clinch": "a grapple check won by five also holds a limb or moves the target 3 m",
    "driving_charge_damage": "2 SP after a 5 m run: damage and a shove that costs nothing more",
    "charge_follow_m": "metres a won charge shove may be followed", "charge_targets": "further creatures shoved by the charge",
    "shield_bash_sp_reduction": "shield bash SP reduction", "brace_shield": "opposed resistance to displacement with a wielded shield",
    "shield_ram": "a shield bash that hits also shoves", "block_dr": "physical damage removed after DR by a shield Block",
    "titans_grip": "one two-handed heavy melee weapon held in one hand",
    "weaponmaster": "versatile weapon: attack in two hands, Parry in one", "regrip_parry": "grip change on a hit; SP off the next Parry",
    "warlord_bonus": "1 SP after a won shove: an ally's next melee attack on that target", "warlord_allies": "allies Warlord may name",
    "spellblade_dice": "2 personal MP: d6 force on one melee weapon hit", "conduit_concentration": "next concentration check after a Spellblade hit",
    "iron_advance_sp": "movement that ignores loose debris and mud, and +2 against displacement for the turn",
    "braced_dr": "physical damage removed after DR while conscious and free to brace", "free_sprint": "the turn's first Sprint costs nothing",
    "injury_pain_reduction": "reduces a stated penalty for pain from physical injuries",
    "loaded_march": "no movement penalty at 75-100% load, except a Sprint",
    "guardian_defense": "reaction, 2 SP: an adjacent ally's physical defense", "last_bastion": "Guardian may take the attack instead",
    "trauma_advantage": "1 SP: advantage on stabilization, once for each dying episode",
    "sanctified_sp": "SP and a reaction to repeat a failed resistance check against an ongoing supernatural effect",
}
# The authored scope of each limited-use key (one per perk).
USE_SCOPES = {"second_wind_sp": "encounter", "relentless_sp": "round", "opportunist_d6": "round",
              "refuse_death_seconds": "encounter", "indomitable": "encounter", "quick_draw": "turn",
              "unflagging_sp": "turn", "mana_nexus_mp": "rest",
              "free_stand": "turn", "extra_defense_reaction": "round", "peerless_dr": "turn", "perfect_evasion": "round", "riposte_sp": "round",
              "vanish_sp": "turn", "dodge_mana": "round", "spellstep_m": "round", "rally_sp": "encounter", "driving_charge_damage": "turn",
              "regrip_parry": "round", "warlord_bonus": "round", "spellblade_dice": "turn", "conduit_concentration": "round",
              "iron_advance_sp": "turn", "free_sprint": "turn", "sanctified_sp": "encounter"}
# Bows and crossbows by pinned catalogue id (a sling is an Archery weapon but neither).
BOWS = frozenset({"weapon.shortbow", "weapon.longbow", "weapon.composite_bow", "weapon.light_crossbow",
                  "weapon.heavy_crossbow", "weapon.hand_crossbow"})
PERK_PENDING = {
    "P-COMBAT": "attack, maneuver or reaction consumer exists; wiring is a later tranche",
    "P-MAGIC": "casting, vitality, Overcast, modification or learning consumer exists; wiring is a later tranche",
    "P-PROGRESS": "progress multiplier on an existing timed activity; wiring is a later tranche",
    "P-ONCE": "needs the durable once-per-encounter/scene/round use record (R-M8-09b identity)",
    "P-REST": "rest or SP-recovery consumer exists; wiring is a later tranche",
    "P-TRAVEL": "travel pace or encumbrance consumer exists; wiring is a later tranche",
    "P-MEDICINE": "stabilization or treatment-degree consumer exists; wiring is a later tranche",
    "P-CRAFT": "production check or quality consumer exists; wiring is a later tranche",
}
PERK_BLOCKED = {
    "C-ACTIVITY": "no native timed activity of this kind (digging, rumour gathering, record search, planning, camp work)",
    "C-RESEARCH": "no native original-research system",
    "C-RITUAL": "no native ritual system",
    "C-STATE": "needs tracked prior preparation or observation state the engine does not record",
    "C-MANEUVER": "no native maneuver of this kind (shield bash, charge, charge follow-through)",
    "C-OBJECT": "object and structure damage state (R-M8-03)",
    "C-STEALTH": "no native stealth pace penalty to remove",
    "C-GRIP": "no native weapon-grip state (one/two hands) beyond the held profile",
    "C-LOAD": "no per-item wearer-load selection",
    "C-NEGOTIATION": "no native negotiation or social-encounter identity to scope a use (M8.2 source question)",
    "C-FEAR": "no native ongoing fear effect that permits a new resistance check (M8.2 source question)",
    "C-ONGOING": "the trigger 'resistance check to an ongoing supernatural effect' is not established natively (M8.2 source question)",
    "C-PRONE": "native standing from prone costs the action (release route recover), not movement (M8.2 source question)",
}


def _sc(purpose, skills=("any",), contexts=("active",), attributes=None, grant="bonus", amount=2, against=None,
        excludes=(), group=None, prepared=None, once=False, person=False):
    """prepared: {seconds, lasts} of earlier work on a subject the claim names (seconds None: earned another way);
    once: one accepted claim for each subject; person: once for each person within it."""
    return dict(purpose=purpose, skills=tuple(skills), contexts=tuple(contexts),
                attributes=None if attributes is None else tuple(attributes), grant=grant,
                amount=amount if grant == "bonus" else 0, against=against, excludes=tuple(excludes), group=group,
                **({"prepared": prepared} if prepared else {}), **({"once": True} if once else {}), **({"person": True} if person else {}))


RES = ("resistance",)
PERK_GROUP_CAPS = {"vit_ambient": 3}   # Weathered: "compatible with Resilient but total perk bonus ... capped at +3"


def _p(maxima=None, checks=(), pending=None, blocked=None, effects=None):
    assert set(effects or {}) <= set(PERK_EFFECTS)
    scopes = {USE_SCOPES[key] for key in effects or {} if key in USE_SCOPES}
    assert len([key for key in effects or {} if key in USE_SCOPES]) <= 1
    return dict(maxima=dict(maxima or {}), checks={c["purpose"]: c for c in checks},
                pending=dict(pending or {}), blocked=dict(blocked or {}), effects=dict(effects or {}),
                uses=scopes.pop() if scopes else None)


# Legendary Presence replaces every other flat CHA-tree bonus on its check; their advantage still counts.
CHA_FLAT = ("perk.cha.silver_tongue", "perk.cha.intimidating_bearing", "perk.cha.renowned_performer")

PERKS = {
    # STR
    "perk.str.powerful_build": _p({"carry_kg": 20}),
    "perk.str.heavy_hitter": _p(effects={"heavy_melee_damage": 2}),
    "perk.str.iron_grip": _p(effects={"resist_disarm": 2, "maintain_grapple": 2}),
    "perk.str.forceful_blow": _p(effects={"shove_attack": 2, "shove_extra_displacement_m": 1}),
    "perk.str.shield_arm": _p(effects={"shield_bash_sp_reduction": 1, "brace_shield": 2}),
    "perk.str.laborers_strength": _p(effects={"labor_pct": 125}),
    "perk.str.armor_breaker": _p(effects={"heavy_melee_armor_penetration": 2}),
    "perk.str.sweeping_strike": _p(effects={"cleave_sp_reduction": 2}),
    "perk.str.wrestling_expert": _p(effects={"grapple_initiate": 2, "grapple_sp_reduction": 1}),
    "perk.str.driving_charge": _p(effects={"driving_charge_damage": 2}),
    "perk.str.shield_ram": _p(effects={"shield_ram": 1}),
    "perk.str.siegebreaker": _p(effects={"structure_damage_multiplier": 2}),   # M8.3: doors and surfaces only
    "perk.str.brutal_critical": _p(effects={"brutal_critical_dice": 1}),
    "perk.str.relentless_assault": _p(effects={"relentless_sp": 3}),
    "perk.str.crushing_hold": _p(effects={"crush_dice": 1}),
    "perk.str.linebreaker": _p(effects={"charge_follow_m": 3}),
    "perk.str.shield_fortress": _p(effects={"block_dr": 2}),
    "perk.str.titans_grip": _p(effects={"titans_grip": 1}),
    "perk.str.unstoppable_force": _p(effects={"charge_targets": 2}),
    "perk.str.master_of_the_clinch": _p(effects={"clinch": 1}),
    # AGI
    "perk.agi.fleetfoot": _p({"movement_m": 3}),
    "perk.agi.light_fingers": _p(checks=[_sc("discreet manipulation or theft", ("Sleight of Hand",))]),
    "perk.agi.quick_draw": _p(effects={"quick_draw": 1}),
    "perk.agi.surefooted": _p(checks=[_sc("balance, land safely or traverse unstable footing", ("Acrobatics",),
                                          ("active", "resistance"))]),
    "perk.agi.marksmans_eye": _p(effects={"stationary_ranged_accuracy": 1}),
    "perk.agi.silent_step": _p(checks=[_sc("move quietly", ("Stealth",))]),
    "perk.agi.dual_weapon_expert": _p(effects={"offhand_sp_reduction": 1}),
    "perk.agi.evasive_reflexes": _p(effects={"extra_defense_reaction": 1}),
    "perk.agi.deadeye": _p(effects={"ranged_cover_reduction": 2}),
    "perk.agi.ghostwalk": _p(effects={"normal_pace_stealth": 1}),
    "perk.agi.escape_artist": _p(effects={"escape_mundane": 3}),
    "perk.agi.precision_strike": _p(effects={"called_strike_dc_reduction": 2}),
    "perk.agi.riposte": _p(effects={"riposte_sp": 2}),
    "perk.agi.longshot": _p(effects={"bow_effective_range_pct": 150}),
    "perk.agi.opportunist": _p(effects={"opportunist_d6": 1}),
    "perk.agi.vanishing_act": _p(effects={"vanish_sp": 2}),
    "perk.agi.acrobatic_recovery": _p(effects={"resist_prone": 2, "free_stand": 1}),
    "perk.agi.perfect_evasion": _p(effects={"perfect_evasion": 4}),
    "perk.agi.phantom_step": _p(effects={"phantom_step_m": 5}),
    "perk.agi.peerless_precision": _p(effects={"peerless_dr": 3}),
    # VIT
    "perk.vit.hardy": _p({"hp": 6}),
    "perk.vit.deep_reserves": _p({"sp": 4}),
    "perk.vit.resilient": _p({"injury": 2}, [_sc("environmental hazard", contexts=RES, attributes=("VIT",),
                                                 group="vit_ambient")]),
    "perk.vit.long_haul": _p(effects={"walk_speed_pct": 120}),
    "perk.vit.second_wind": _p(effects={"second_wind_sp": 4}),
    "perk.vit.weathered": _p(checks=[_sc("harmful ambient heat or cold", contexts=RES, attributes=("VIT",),
                                         group="vit_ambient")]),
    "perk.vit.rapid_recovery": _p({"rest_hp_pct": 15}),
    "perk.vit.pain_tolerance": _p(effects={"injury_pain_reduction": 2}),
    "perk.vit.efficient_exertion": _p(effects={"sprint_sp_reduction": 1, "sp_rest_seconds": 300}),
    "perk.vit.iron_constitution": _p(checks=[_sc("disease, infection or poison", contexts=RES, attributes=("VIT",),
                                                 amount=3, excludes=("perk.vit.resilient",))]),
    "perk.vit.steady_march": _p(checks=[_sc("extended travel", ("Endurance",), ("active", "resistance"))], effects={"loaded_march": 1}),
    "perk.vit.hold_the_line": _p(effects={"hold_the_line_sp": 1}),
    "perk.vit.refuse_death": _p(effects={"refuse_death_seconds": 12}),
    "perk.vit.immovable": _p(effects={"resist_grapple_shove": 2, "hold_the_line_free": 1}),
    "perk.vit.seasoned_body": _p({"rest_hp_pct": 10}),
    "perk.vit.unflagging": _p(effects={"unflagging_sp": 1}),
    "perk.vit.survivors_instinct": _p(checks=[_sc("noncombat hazard with severe injury or death at stake",
                                                  contexts=RES, attributes=("VIT",), grant="advantage")]),
    "perk.vit.indomitable": _p(effects={"indomitable": 1}),
    "perk.vit.marathoner": _p(effects={"free_sprint": 1, "sp_rest_seconds": 60}),
    "perk.vit.living_fortress": _p(effects={"braced_dr": 3}),
    # INT
    "perk.int.well_read": _p(effects={"spell_study_pct": 125, "skill_study_pct": 125}),
    "perk.int.analyze": _p(checks=[_sc("reconstruct physical evidence or find document inconsistencies",
                                       ("Investigation",))]),
    "perk.int.clinical_eye": _p(checks=[_sc("diagnosis and course of treatment", ("Medicine",))]),
    "perk.int.methodical_craftsman": _p(effects={"mundane_craft_check": 2}),
    "perk.int.experimental_mind": _p(effects={"research_theory_check": 2}),
    "perk.int.field_scholar": _p(checks=[_sc("directly examined remains, inscriptions or records", ("Lore",))]),
    "perk.int.polymath": _p(effects={"theory_study_pct": 120}),
    "perk.int.forensic_reconstruction": _p(checks=[_sc("reconstruct a specific sequence of past events from an examined scene", ("Investigation",), grant="advantage",
                                                       prepared={"seconds": 600, "lasts": None}, once=True)]),
    "perk.int.steady_hands": _p(checks=[_sc("nonmagical treatment", ("Medicine",))],
                                effects={"routine_stabilization_time": 50}),
    "perk.int.efficient_craftsman": _p(effects={"mundane_craft_pct": 125}),
    "perk.int.spell_architect": _p(effects={"modification_dc_reduction": 2}),
    "perk.int.archivist": _p(checks=[_sc("locate a relevant accessible source", ("Investigation", "Lore"))], effects={"records_pct": 150}),
    "perk.int.master_researcher": _p(effects={"research_progress_pct": 150}),
    "perk.int.arcane_innovator": _p(effects={"modification_surcharge_reduction": 1}),
    "perk.int.master_artisan": _p(effects={"mundane_craft_quality_dc_reduction": 2}),
    "perk.int.clinical_authority": _p(effects={"treatment_near_success": 1}),
    "perk.int.living_index": _p(checks=[_sc("recall previously studied or documented information", ("Lore",),
                                            grant="advantage")]),
    "perk.int.revolutionary_mind": _p(effects={"research_retry_pct": 10}),
    "perk.int.perfect_understanding": _p(effects={"learning_failure_work_pct": 50}),
    "perk.int.master_of_methods": _p(effects={"method_check": 3}),
    # SPI
    "perk.spi.mana_well": _p({"mp": 6}),
    "perk.spi.steady_mind": _p({"concentration": 2}, [_sc("maintain an ongoing effect through disruption",
                                                           ("Concentration",), ("active", "resistance"))]),
    "perk.spi.arcane_vessel": _p({"capacity": 4}),
    "perk.spi.inner_resolve": _p(checks=[_sc("fear, compulsion or mental intrusion", contexts=RES,
                                             attributes=("SPI",))]),
    "perk.spi.attuned_sense": _p(checks=[_sc("interpret a perceptible spiritual or magical phenomenon",
                                             ("Spiritual Attunement",))]),
    "perk.spi.reservoir_keeper": _p(effects={"reservoir_transfer_pct": 150}),
    "perk.spi.mana_recovery": _p({"mp_regen": 2}),
    "perk.spi.overcast": _p(effects={"overcast_halves": 3}),
    "perk.spi.dual_focus": _p({"extra_concentration": 1}),
    "perk.spi.deep_capacity": _p({"capacity": 6}),
    "perk.spi.blood_channel": _p(effects={"vitality_rule": "channel"}),
    "perk.spi.spiritual_ward": _p(effects={"spiritual_ward": 3}),
    "perk.spi.font_of_power": _p({"mp": 8, "mp_regen": 1}),
    "perk.spi.greater_overcast": _p(effects={"overcast_halves": 4}),
    "perk.spi.triple_focus": _p({"extra_concentration": 1}),
    "perk.spi.blood_mastery": _p(effects={"vitality_rule": "mastery"}),
    "perk.spi.spiritual_anchor": _p(checks=[_sc("forced possession or involuntary spiritual displacement",
                                                contexts=RES, attributes=("SPI",), grant="advantage")],
                                    effects={"spiritual_ward_sp_reduction": 1}),
    "perk.spi.extreme_overcast": _p(effects={"overcast_halves": 6}),
    "perk.spi.mana_nexus": _p({"mp": 12}, effects={"mana_nexus_mp": 8}),
    "perk.spi.living_relic": _p({"capacity": 10}, effects={"relic_load": 2}),
    # CHA
    "perk.cha.silver_tongue": _p(checks=[_sc("genuine conversation", ("Persuasion",))]),
    "perk.cha.liars_face": _p(checks=[_sc("communicate a deliberate falsehood", ("Deception",))]),
    "perk.cha.merchants_eye": _p(checks=[_sc("appraise goods, evaluate offers or spot an anomalous price",
                                             ("Commerce",))]),
    "perk.cha.inspiring_presence": _p(checks=[_sc("organize willing participants in a shared task",
                                                  ("Leadership",))]),
    "perk.cha.stagecraft": _p(checks=[_sc("intentional performance for an audience", ("Performance",))]),
    "perk.cha.intimidating_bearing": _p(checks=[_sc("credible threat", ("Intimidation",))]),
    "perk.cha.negotiator": _p(checks=[_sc("negotiated agreement with a declared real concession", ("Persuasion",),
                                          grant="advantage")]),
    "perk.cha.whisper_network": _p(checks=[_sc("identify which existing contact may know a subject")], effects={"rumors_pct": 150}),
    "perk.cha.bargain_broker": _p(checks=[_sc("negotiate actual transaction terms", ("Commerce",),
                                              excludes=("perk.cha.merchants_eye",))]),
    "perk.cha.commanding_voice": _p(effects={"command_bonus": 2}),
    "perk.cha.captive_audience": _p(checks=[_sc("an ongoing act before a willing audience", ("Performance",), grant="advantage",
                                                prepared={"seconds": 60, "lasts": 86400}, once=True)]),
    "perk.cha.measured_threat": _p(checks=[_sc("surrender or withdrawal under an immediate credible threat",
                                               ("Intimidation",), grant="advantage")]),
    "perk.cha.master_manipulator": _p(checks=[_sc("detect inconsistencies in stated motives"),
                                              _sc("deception exploiting a genuinely established motive",
                                                  ("Deception",), grant="advantage")]),
    "perk.cha.second_offer": _p(checks=[_sc("one new check after a failed non-hostile one, with a new genuine concession", ("Persuasion",), amount=0, once=True)]),
    "perk.cha.trade_strategist": _p(checks=[_sc("plan procurement, distribution or inventory", ("Commerce",))], effects={"planning_pct": 125}),
    "perk.cha.rally": _p(effects={"rally_sp": 3}),
    "perk.cha.renowned_performer": _p(checks=[_sc("persuade someone who witnessed the performance", ("Persuasion",),
                                                  prepared={"seconds": None, "lasts": 86400}, once=True, person=True)]),
    "perk.cha.born_leader": _p(effects={"command_allies": 3}),
    "perk.cha.legendary_presence": _p(checks=[_sc("a consequential social encounter", ("Persuasion", "Intimidation"), amount=4, once=True,
                                                  excludes=CHA_FLAT)]),
    "perk.cha.master_of_masks": _p(checks=[_sc("maintain the prepared cover identity", ("Deception",), grant="advantage",
                                               prepared={"seconds": 3600, "lasts": None})]),
    # Hybrids
    "perk.str_agi.weaponmaster": _p(effects={"weaponmaster": 1}),
    "perk.str_agi.adaptive_blade": _p(effects={"regrip_parry": 1}),
    "perk.str_vit.juggernaut": _p(effects={"heavy_armor_surcharge_reduction": 1}),
    "perk.str_vit.iron_advance": _p(effects={"iron_advance_sp": 2}),
    "perk.str_int.master_artificer": _p(checks=[_sc("design a nonmagical mechanical device", ("Artifice",))],
                                        effects={"device_craft_check": 2, "device_craft_pct": 125}),
    "perk.str_int.enginewright": _p(effects={"device_quality_dc_reduction": 2}),
    "perk.str_spi.spellblade": _p(effects={"spellblade_dice": 1}),
    "perk.str_spi.battle_conduit": _p(effects={"conduit_concentration": 2}),
    "perk.str_cha.warlord": _p(effects={"warlord_bonus": 2}),
    "perk.str_cha.vanguard_captain": _p(checks=[_sc("organize combatants for a breach or defensive formation",
                                                    ("Leadership",))], effects={"warlord_allies": 2}),
    "perk.agi_vit.survivalist": _p(checks=[_sc("traverse hazardous natural terrain or locate a campsite",
                                               ("Survival",))], effects={"camp_pct": 125}),
    "perk.agi_vit.trailblazer": _p(effects={"foot_terrain_bonus": 10}),
    "perk.agi_int.surgical_precision": _p(checks=[_sc("nonmagical procedure needing precise instruments",
                                                      ("Medicine",), excludes=("perk.int.steady_hands",))]),
    "perk.agi_int.fine_surgery": _p(effects={"precise_near_success_pct": 50, "precise_binary": 1}),
    "perk.agi_spi.arcane_duelist": _p(effects={"dodge_mana": 1}),
    "perk.agi_spi.spellstep": _p(effects={"spellstep_m": 3}),
    "perk.agi_cha.infiltrator": _p(checks=[_sc("explain presence while trespassing with a plausible cover story",
                                               ("Deception",)),
                                           _sc("avoid visual detection while covertly navigating the same site",
                                               ("Stealth",), amount=1)]),
    "perk.agi_cha.social_chameleon": _p(checks=[_sc("mimic the ordinary mannerisms of an observed group", ("Performance", "Deception"),
                                                    excludes=("perk.cha.liars_face",), prepared={"seconds": 1800, "lasts": 86400})]),
    "perk.vit_int.master_physician": _p(checks=[_sc("assess or treat disease or poison by nonmagical means",
                                                    ("Medicine",), excludes=("perk.int.clinical_eye",
                                                                             "perk.int.steady_hands"))]),
    "perk.vit_int.trauma_specialist": _p(effects={"trauma_advantage": 1}),
    "perk.vit_spi.templar": _p(checks=[_sc("ongoing supernatural effect threatening bodily or spiritual integrity",
                                           contexts=RES, attributes=("VIT", "SPI"),
                                           excludes=("perk.vit.resilient", "perk.spi.inner_resolve"))]),
    "perk.vit_spi.sanctified_endurance": _p(effects={"sanctified_sp": 3}),
    "perk.vit_cha.guardian": _p(effects={"guardian_defense": 2}),
    "perk.vit_cha.last_bastion": _p(effects={"last_bastion": 1}),
    "perk.int_spi.archmage": _p(effects={"hybrid_learning_check": 2}),
    "perk.int_spi.ritual_architect": _p(effects={"ritual_work_pct": 125}),
    "perk.int_cha.statesman": _p(checks=[_sc("interpret actual laws, precedents or institutional documents",
                                             ("Lore", "Investigation")),
                                         _sc("negotiation citing an applicable established precedent",
                                             ("Persuasion",), excludes=("perk.cha.silver_tongue",))]),
    "perk.int_cha.institutional_architect": _p(checks=[_sc("organize willing implementation of a documented reform",
                                                           ("Leadership",))], effects={"reform_pct": 150}),
    "perk.spi_cha.hierophant": _p(checks=[_sc("conduct a willing communal spiritual observance",
                                              ("Performance", "Leadership")),
                                          _sc("interpret an observable communal spiritual phenomenon",
                                              ("Spiritual Attunement",), excludes=("perk.spi.attuned_sense",))]),
    "perk.spi_cha.ritual_convener": _p(checks=[_sc("coordinate the prepared collaborative ritual", ("Leadership",),
                                                 prepared={"seconds": 600, "lasts": 2592000}, once=True)], effects={"ritual_coordination": 1}),
}


def perk_status(prog):
    """complete: every facet executable; partial: some executable facets; pending/blocked: none yet."""
    live = prog["maxima"] or prog["checks"] or prog["effects"]
    if not prog["pending"] and not prog["blocked"]:
        return "complete"
    return "partial" if live else ("blocked" if prog["blocked"] and not prog["pending"] else "pending")


def perk_acquirable(key, prog):
    """Whether a catalogue perk program may be bought or count as an acquirable prerequisite."""
    return perk_status(prog) == "complete"


def perk_program(ref, data):
    """The reviewed program for this exact pinned catalogue row, or None for a native fixture perk."""
    if "review_source" not in data:
        return None
    row = data["review_source"]
    require(ref["version"] == 1 and ref["id"] in PERKS and PERK_PINS.get(ref["id"]) == row_digest(row)
            and row["id"] == ref["id"], "perk source revision needs mapping review")
    return PERKS[ref["id"]]
PERK_PINS = {
    'perk.agi.acrobatic_recovery': '34c08ad37e8fa982836a24c3cf6192e9cf721cae4467027e747a9dea51ae0527',
    'perk.agi.deadeye': 'd7a73c37486ce250079f4a459890ff60b157e92842ccfd46e5e3f50a31a4653b',
    'perk.agi.dual_weapon_expert': '8e690eedde6e4aeb136c5140368b616e3aa4c7dc0fa714713a3759af89a25e51',
    'perk.agi.escape_artist': 'ea686a130c531a824c9955d18d9e67a3412664468116d68238e54c0c3ca4cf21',
    'perk.agi.evasive_reflexes': '90f1b23817fac94e547ee717f49334544438f9cef39a9a09bea7abe2271be137',
    'perk.agi.fleetfoot': '0e9186c503035e36eeef57e43e015052175af04d1180842d6a2c4ca552e0b817',
    'perk.agi.ghostwalk': 'caf3d25f0eaeada2b803ad38cb85767029ae6376d45131d2ed794d46b8d329c5',
    'perk.agi.light_fingers': 'bd7b483f1c2e1d33c4afef68c30f77b6edf5703ebbbc381e792eacd7addada83',
    'perk.agi.longshot': 'fed0eef56be2f253a6478e5595f846270c600c85926c07db5914609695d5885a',
    'perk.agi.marksmans_eye': '0b98a7249523faf807c37a45b31516b9c237ad546c513827b6281c8e9677e310',
    'perk.agi.opportunist': 'deef6f2b51b0caf4a9ad4dcca41a42c8f7006856ed2f386358a2690205c707ce',
    'perk.agi.peerless_precision': 'db8e24cf5926c19ce0d2475e20454a8865aa7da16e38eabf7584a6dcaadf83d2',
    'perk.agi.perfect_evasion': '28d91c8a72d9e515e433f7836a9462e10d1220ee02e0423a8f3bba450180768a',
    'perk.agi.phantom_step': 'dd2c93cdab91ed36cbe65b7d1900931a80d2560d5f3471eabfb1c0a838538361',
    'perk.agi.precision_strike': '5885bfd546ff1493a236b11dc578b865cb683a09fe68f47dbc9a664eed6bb300',
    'perk.agi.quick_draw': '5a6c769b19a8f5763135a17017b0af9d20a5749294a64f25f5d7ae73aa978528',
    'perk.agi.riposte': '74c717b4fbb450bd4a1e34a72f134a3265981ddbdfed5c97fbe54918c90bbf2d',
    'perk.agi.silent_step': 'c1dba37b61f6bd6aa1e91216b7f02cc8da76ca91ab8e6c46f4b39e04ac82ef78',
    'perk.agi.surefooted': 'd2b87f46051f7a5dcff497dd547a1e3707376643375c71ac11dd657227a956d2',
    'perk.agi.vanishing_act': 'e29f26626792d2fbea9d5cb01e6a9b6f5d0b36d99d4ee9e7ac3fdbed14860537',
    'perk.agi_cha.infiltrator': '4835699d39b6fa2fcdb43e8b9c5adda3f64b661a8c2c48b7f7cc35d8afcaa729',
    'perk.agi_cha.social_chameleon': 'e6751e3a394201f1d1f6d1d270b0eacd3aa8917b2424988e30c02d036cf94844',
    'perk.agi_int.fine_surgery': '3e33a2a3b871ef3dc214d961a5e98f8455bdadd924a1cce0a44fd2eabacffc98',
    'perk.agi_int.surgical_precision': '19db39114b821a25d96970fc1282a2755c7b676125035a440f1ba072ad1e7054',
    'perk.agi_spi.arcane_duelist': '797f15e0ee15216c434acf42b73c9b31e3e8f625558bce95e20d0cc5d21c9ea4',
    'perk.agi_spi.spellstep': '1305b8f7921e47e2a216be3badbbe2f4d61cc64d38d945931c5d11050a1002ba',
    'perk.agi_vit.survivalist': 'a622e0c01ae394a9b4f2b177a774899e903fe407c4fca0d867f207713ee705d1',
    'perk.agi_vit.trailblazer': '8cae6f6c57e9362299d7c0903f96d5e8b9241c37406fe5e074da79b8e2ae2a55',
    'perk.cha.bargain_broker': '137cebd91a811e9b6add4d0ce872a4161344ed496720c31d3299ee51ea2b8640',
    'perk.cha.born_leader': '63db523539a8a439206ce131d45f7b54354d7db3d1b9ca161828506f227d30fd',
    'perk.cha.captive_audience': 'a3cabb01ed66d22ca044b1c4a8fefae859eb9b4082f34d66af0a1ac1765664e2',
    'perk.cha.commanding_voice': '28ab50504dded7523a7fc80b88b9379c0861c1607945fc0422224ad34ed68f81',
    'perk.cha.inspiring_presence': '0d1b70d29eee45aa79ed558b8f90fa2d59fad495d727a621c6b8325e7142d56b',
    'perk.cha.intimidating_bearing': '78a167986c36c01aecdbaacf9ae437ba05c3c43393336d3464976ba2c787503f',
    'perk.cha.legendary_presence': '4e77aa1b7dfad5fe6778f351f8e4d4abc1b41cf850b6c5f5a0d7e4e7da0758bc',
    'perk.cha.liars_face': '0fae9580611c7ffcfdae3247930d979c8d8286df46c5a9080a85158739bda6e9',
    'perk.cha.master_manipulator': '9008a5444aa84ca0d108fe7fa8dddc1d613f698f491d56a461ce7f9cdd9e49bf',
    'perk.cha.master_of_masks': '3baf3a72177ca2c4ca9afd7b8cfddc7ef72710e7dcd8c97b8ff9482861908e70',
    'perk.cha.measured_threat': 'cfc355bd8ce3bed22f43d8452ef99404bbca555617f34c758fabf2b3e0f00d6e',
    'perk.cha.merchants_eye': '5ed57e1c762b3474ae56bb647ea26a0154f56491445dac35c5778d430c41f799',
    'perk.cha.negotiator': 'c212f2a3b98a925e89bb5df638791263dedaf15e4fa6559992ee86036bb80bf8',
    'perk.cha.rally': '907bece00f13c45e3fba56998b2787c94ddd0763c9e44bd9cbdf87204883b47e',
    'perk.cha.renowned_performer': '885546003627ba6184142b676cc92da6f450548448d9879999636f2f2400a0ad',
    'perk.cha.second_offer': '00d760dc0cd2f4887b40f551e7a349b4de6f9ea66d623c448c8176f76c1e5e7a',
    'perk.cha.silver_tongue': 'c469694b3cfd18f0abbfd674965415fec1f16a3220706f169fa927b24a9e3141',
    'perk.cha.stagecraft': 'be865fea2e8141ea6e8d7352704cfdad4ef86afe7b7c656e8668db727bc1de65',
    'perk.cha.trade_strategist': 'f181150f92301f4639e9a1ef27e1310cbe320b58abb3663a980b7254cb1abce1',
    'perk.cha.whisper_network': 'b41667c5144243969c806cb12b05b25d743dc116d78d2b240eac7a0f32f4ffeb',
    'perk.int.analyze': '256d4e2b899c13bb32dfd7a181bc7e30d4fd3c817b0133a00f17e1eab602b62d',
    'perk.int.arcane_innovator': '691573ae259729128a2f3a2414ed12decff4afde97d85ea3d1c6ec20e0afeceb',
    'perk.int.archivist': '64bd107f04cfb16d8b84ba0837f3060fed250a6783ceed931fc8888223282ad6',
    'perk.int.clinical_authority': '25dcdcc58f7873e52769861c3b96796f53c6be759093eba80deb8a1095ffc7dc',
    'perk.int.clinical_eye': '74b294ec6cd11c9981c87e50d06db9a3b92c65b8973fce432970bf090452e11a',
    'perk.int.efficient_craftsman': '5e6b0e4960bfe6d85b1a67d9412070f141526940a699f229a856ddd8c4849f59',
    'perk.int.experimental_mind': 'd0c1b804a6afb46a863d5f543e67468d08c5b1500fd6b31a19b85898326a3960',
    'perk.int.field_scholar': '6fdc0865cfe1437c90e0e0faca05ad5bc537ae00a9ce80d41e6f157e84ef21ff',
    'perk.int.forensic_reconstruction': '765e5f5a29ace8b6cc0db8744b2d033719c60d2d2b7dd3857077c467ba9d8f5c',
    'perk.int.living_index': '99277a2119e54c1a0030449dd8ef2f9f2cda5eb568393711a3fd839fbb6bc42d',
    'perk.int.master_artisan': '29c09a166d8e56bcd4f7c5cd33fad114afee823cfc674be29d23068f9e4a1ef1',
    'perk.int.master_of_methods': 'b5280ba1934c22f9053d05d09082ef12b4044435b7fea3cc576711b5bd4da625',
    'perk.int.master_researcher': 'a7d38abe2a7e81f1b9c2656d90f8fe4a3c469185628b5a1dffb8160c3a088b8e',
    'perk.int.methodical_craftsman': '71e97703fefe3102eaa3da212e9b2a72650b994f48be20929f358261d5856e48',
    'perk.int.perfect_understanding': '98ffb397d66162858bd6bcd68b7095ba71b25460c382049a0dadef087694dffd',
    'perk.int.polymath': '4b26251f62875e81d70ad0c9251088d54787fb510b9e4c0eadef88980515ebd9',
    'perk.int.revolutionary_mind': '41c402e385a26e9f7abe1391a750c70731ff8a0af847de9f28fe78e90a61d62e',
    'perk.int.spell_architect': 'f9a12000acaa0f6975220919a6dd29671ace00130ebd605cef3389c586dd403a',
    'perk.int.steady_hands': 'b158bef8d5e5471cdba46b78c49a406d5fa23db32e8d2fd04f945f6e65d13105',
    'perk.int.well_read': '40ad1172006050d4a3a5e1c31150e3108d181bf9d60fd8a39bcebd311f66bfa4',
    'perk.int_cha.institutional_architect': 'df4b637a97d1d78f285af4a5b4cbb7d6035707a4ddf63eb4b226d3147a85d181',
    'perk.int_cha.statesman': 'eb1f633ee2c48f4436fd32fb5f94107f9e414f7a4100d2dfbc475d12fc76be47',
    'perk.int_spi.archmage': 'fbf132d75ee235b2a2070f5c74d099c0316ba0078f11af7f8d8dc064ca57e357',
    'perk.int_spi.ritual_architect': '24de688cff5d739cd787201e42c0077eb8b6505bb57dd98c5b3a149da0f977d6',
    'perk.spi.arcane_vessel': 'f482efb34bfd8a9a6e3e20295ac7797c5fbe13a1af02cafa4302978c9b3afdec',
    'perk.spi.attuned_sense': '88832a6e55746c12624b9eb369f00ce27e7137060bca2d5295619c7fa41fdf77',
    'perk.spi.blood_channel': 'd37d75440996a53fc0ed488c104f952b02156c3718bb72cab00db5c6910a7717',
    'perk.spi.blood_mastery': '57c5c83b96351eb2dffa9c339820056a44fbe0fad1ca984c00404b1bc24ba78c',
    'perk.spi.deep_capacity': '82d426a1a12e1c5aef244f38eea6dc899ad8c9de7a37568d5262cfc40ff521f0',
    'perk.spi.dual_focus': '66b3e97e525efbb33d8cce7aea24f3c9ed96a3a3e4c49511a6d86eedd3fcf46b',
    'perk.spi.extreme_overcast': 'a579820e4daff7fbbaa3529a07ac76853f2acb3056ba7901a1392c696179027f',
    'perk.spi.font_of_power': 'a2cbce658999e95c674d974b9779bcd45547e122faa91dc0c271e1dfbcdcb697',
    'perk.spi.greater_overcast': '7e8148ee1e6d8c003dacbc8e00870e50028b827d7c9a9fb72cc5da12192fed1a',
    'perk.spi.inner_resolve': '77493c09fc78c1fb34c6152daccd5350044d01833c0c558ab261e0b6c6b9b2a8',
    'perk.spi.living_relic': '58e9df350f55b4509722352d2f4b813809511a7f56d971fe67c9ef0381585601',
    'perk.spi.mana_nexus': '1c850f4a185c78de43a6e198c008787175096aa5587dc5f5751f02d6b6cd7372',
    'perk.spi.mana_recovery': '140ede223a7952f0a4520593e0327afd1b051b73811446a1cd06519f4f7e2457',
    'perk.spi.mana_well': 'a99e172239c8e2bae69e1b5f69599520f8fcfad2f9deb2702cf6c5cd95d20988',
    'perk.spi.overcast': 'ceee0fdd805a6c7648fe85f08d093e9bb43cab8c699d27ebd6de328a4ffca262',
    'perk.spi.reservoir_keeper': 'de35219131875bf1a35717ec2e64792460075d9e721435082980d69962f350a3',
    'perk.spi.spiritual_anchor': '2ac4c930817ca059f2c69c4e0bc07ca618c04557fea050fa2efac67ba4a7876b',
    'perk.spi.spiritual_ward': '7b2ec30a86c021ca505db4ba228f85bed9b7fdfc38807bd4e7f3d56dc51e16ac',
    'perk.spi.steady_mind': '9ca011588d743e04309174eb7b76f46d7c21c8e62f15c006e45d0411c356e540',
    'perk.spi.triple_focus': 'b4652329c38fbc4e2672b8d4bfc69d97fa8f4e9b127b93361cab19091cc09c5f',
    'perk.spi_cha.hierophant': '1b4ea465badbcd914ff2ac6ca8a4ee67ccc63ac8a510336aa34b9ecf33798e3e',
    'perk.spi_cha.ritual_convener': 'bd9d3cc68938d53b77972bb2c4974b2bc6e1a7b53df79d202ebf868285559104',
    'perk.str.armor_breaker': 'c3d9d6534e32e6d8bb87106f22e885868915c4d993d5ef1b3d41ad6c5128de88',
    'perk.str.brutal_critical': 'a1620a72e211472c353d4be2c37ccc440bc71b8e389b8b6d8fcbb2ca5a45816f',
    'perk.str.crushing_hold': 'b540d871e9e6769450ca51e6770e0a01fdc77e35d7bc96a854b2449afb377ac2',
    'perk.str.driving_charge': 'dacc2f8148850ce786f1274f983f0d748299432e5c32e1bd1cec10588ec0e957',
    'perk.str.forceful_blow': '9f18bdafe0b2e7c5555a8e2d7b81e7498dc0cac98033e54b5d42e8e36fbc5033',
    'perk.str.heavy_hitter': '0acc45e6bfcdff1280951e68f2ede04c7f931b6b4445a32eabbd5c04f76b3df2',
    'perk.str.iron_grip': '488f67c12cd7b726552b50cec808a4e68f0211be3d8215bde9dfefcd24fd3fbe',
    'perk.str.laborers_strength': '646d0c74536c3d31cb9f9ff66ea43d848d743fdaa6738f71fcf5610b9eccc341',
    'perk.str.linebreaker': 'a60ffd1407cf4cd4e81eb1ae4080f504284e5f8530c8447db895888b877a886d',
    'perk.str.master_of_the_clinch': '84f3bd12ffa88ddd8656daff25c089a836fbf0edef50ae80af9dba5551b203b4',
    'perk.str.powerful_build': '85cdfd553e135784a906a4bf6855f0fcbf3c60157571987ee87e1f18e9ca71b4',
    'perk.str.relentless_assault': 'a8c8fdcad6f6f886ae43eef4c5f5ca619d89dca7f0cd1ea934c25009718a8f1a',
    'perk.str.shield_arm': '10322d5e7804c70a84aef7a33de7cfe94da9de376cfe7cce3a10faea5a180998',
    'perk.str.shield_fortress': '2bf82208347ab82b100f853391a95437f415e56115ab15f3abec9853a4e77a1f',
    'perk.str.shield_ram': '43a4ac145b296c8dc91cefc656a5581d42fb062f3609dc2b718e3be781bfc747',
    'perk.str.siegebreaker': 'ba254907673188a06aa3c50a92446988f6ce999fc51f124503d458300c2eec16',
    'perk.str.sweeping_strike': '6e7d0a9146ca7419d946922cd78240526a34a5f0d07dae077022645ba86eb5ed',
    'perk.str.titans_grip': 'fa637a0a96b5da08608c9e94e750a08165e13c0d772c8710c34ee2f806c26c6d',
    'perk.str.unstoppable_force': '170990e5770380c8226d3938144c987b8ac678d281df1d800ddd27f6905cb4b4',
    'perk.str.wrestling_expert': '5a576c7ee4b282d84fd364de4d3a0757648c89d68d96755ade78b6ebdbdeae28',
    'perk.str_agi.adaptive_blade': 'dd711328b699e3d775a7f59f7b393be2e440a573ac0766d1207b0c8236ed34d2',
    'perk.str_agi.weaponmaster': '260002b6482b012b8985283d5aa6b44934e377125d6ef26136529d1893e37736',
    'perk.str_cha.vanguard_captain': 'b64005a1c5d0e0985c1bf1dd7841f154ec3a8f52bd8d2827ae2ad804d7c53e0d',
    'perk.str_cha.warlord': 'b5b01cee2a77ce3811cc4e32d3deb370ab8dc835274ecaf8888b6230f7049386',
    'perk.str_int.enginewright': 'f322a367bf9d9abc896e042f5abbeb239eb841259bc9003a21f519f05fc7a8d8',
    'perk.str_int.master_artificer': '5488995256fbd38223e6aae5c0d1c690989d06c48649f913208a1e786a7d0ac2',
    'perk.str_spi.battle_conduit': '1b63f0506ab69955ef0bbd70f6d085459e14f166021d90fe0501430ef624a793',
    'perk.str_spi.spellblade': '5e694edbeb874000633ad9e9835bea93480b637a20bd9550d4560e998cdfe3fe',
    'perk.str_vit.iron_advance': '8ce7514363ce4d70a6ea46e53abff7672f2bd94d2f8c5e09362b49d356585042',
    'perk.str_vit.juggernaut': 'adc0d886f6c0f5e960e36811f0831bb1d700df18d3760a01f0631f6228a60a00',
    'perk.vit.deep_reserves': '8c0ecfa76fbcc02c8e9974c864b576ddc582d6c4d89203b13528805fb7c94b38',
    'perk.vit.efficient_exertion': '0d11212e06863a83e423fc27cca50bf8c5a52bed7fa236c9cb64b7dbf58d67d8',
    'perk.vit.hardy': '668f387ed53c85a61310f255db727a199ed22b9fa6bde575108e23277569682b',
    'perk.vit.hold_the_line': '34fea50928bbb98806dc736046301e40fd4339503f744d4019563ca6613e8583',
    'perk.vit.immovable': 'ed6855488b5c5fb153aab5c8f9c8457b3a60ff148117b7370e2f981cfbcddee8',
    'perk.vit.indomitable': '630ece22647e8949ec08b1bbc95b1a28967af4de243dff1ba8c4b2a1a21a7ef1',
    'perk.vit.iron_constitution': '54c0bee73ffbafe14fb5d71fa4a47c77559eb9a5c1bf5c83c58b46af79778c8f',
    'perk.vit.living_fortress': '89b6ec276f4a55c92dbafe346871444595c42e1000d170b699622e4b04a16b36',
    'perk.vit.long_haul': '104f75e594506e01e1d60aa81be83769009bd964130b0b85acacacb5eb8e6bdf',
    'perk.vit.marathoner': '7d5fed4657961c124c8df74a90a876d614b8619ee789bf6c406f58d771352a6d',
    'perk.vit.pain_tolerance': 'b7d9fab469f7165514f4a7f8c53d42254608951408fe1f886e11d0e60c0f8ffd',
    'perk.vit.rapid_recovery': '3fc3ca357b068f9dd5aed0b2563ce098eaca8f3121eadc710fadb7e0b1942fd9',
    'perk.vit.refuse_death': 'da8094dfbad274e29bb7cc83960d7d1df743e13734b32607dd1bb425ae2aacbb',
    'perk.vit.resilient': '8037b3d0bc851d5539e065c2bb73a68df1728dac50ddaf2f465dadcb1ecd578a',
    'perk.vit.seasoned_body': 'b5ed13cb9b727467249482530ef6dd8c231340d2e96b7b99259acdd503541e4f',
    'perk.vit.second_wind': 'b483e20af4e01ea4b600efdb30527dd3c39244cf18c7425fecc51ec690339e1c',
    'perk.vit.steady_march': 'a3f2685a55c54f8a43c8886a2d57caf8d2a99f0b5ba412d951192a0d0abd7d08',
    'perk.vit.survivors_instinct': '92cb60d8ac861db6e6c5ec98efcc7d161aa811a4449348799898021d8f5e5b2a',
    'perk.vit.unflagging': 'a8e12f3e9f18cab72fead8cf57bc9954b6e0fabb49775eebda09ab6722fa4969',
    'perk.vit.weathered': '49304ed6434d14fe0f9e03aa29b016dbb9c61339a2e50ea003efe654ae716476',
    'perk.vit_cha.guardian': '368c08d5ffc19361d75d2e3e0e5ead9fa44b14db3a7396dd4c5dfbde5ffd08c1',
    'perk.vit_cha.last_bastion': '2f77cec20b8ae2992800a5836912d9c9cbe9c816adcd3e22558edc9dba867a33',
    'perk.vit_int.master_physician': '46ca2a5418e8ea1d7c3be001004eec851fecc5940bb124aaf219901dc115a1ea',
    'perk.vit_int.trauma_specialist': 'a2f02c383ffd09b952dd72ea5ade56b6f5bcab0c8204f2290c1ac77c2fc5a0a2',
    'perk.vit_spi.sanctified_endurance': '215da22c696ea5fc7354262bbdc81ee5725d0d96824d318244c339bdc98a97e2',
    'perk.vit_spi.templar': '58df907924ae6a4f59bf37861f3c134ea6165be5ec676cd90454539c832f731f',
}
