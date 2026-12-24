"""M8 section 7: spells whose result depends on the scene.

Each row of the v0.2 spell catalogue below is pinned to its exact authored text. The engine owns every number, the cost,
the action or ritual, concentration, lifetime and opposition; the DM frames the scene (what is affected, and where) and
confirms the authored requirements before anything is paid or rolled. Acts:

  now      an instantaneous working: the authored text and numbers; nothing persists
  held     carried by the caster or by willing creatures: an effect row on each of them
  fixed    stays at the caster's place: an effect row and one place feature
  wall     a barrier in sections with their own HP and DR; the last one destroyed ends it
  field    ground that affects each creature once per casting, on its own attack roll
  others   one function each, below

A number is an integer, V(base, min, per) = max(min, base + per*SPI), or U(base, per) = base + per*max(0, SPI). Mastery
adjusts it in order: "+n" adds, "*n" multiplies, anything else replaces. Fractions are avoided by the unit (g, L, m2, m).
Damaging zones and area damage live in catalogue_map with the other areas (`DAMAGE` below holds their terms)."""
import json
import re
from types import SimpleNamespace
import uuid

from . import characters as c, encounter as e, equipment as eq, kernel as k, quantities as qty
from .resolution import boolean, fields, identifier, integer, label, require

DM_ACTIONS = {"use_working"}
DAY = 86400
SPELLCRAFT = ("verbal", "somatic", "mental")
SITE = "prepared site and appropriate materials"
CONFIRMED = "authored target and limitations satisfied"


class V(tuple):
    def __new__(cls, base, least, per): return super().__new__(cls, (base, least, per))
    def at(self, spi): return max(self[1], self[0] + self[2] * spi)


class U(tuple):
    def __new__(cls, base, per): return super().__new__(cls, (base, per))
    def at(self, spi): return self[0] + self[1] * max(0, spi)


OWN = ("act", "on", "R", "M", "channel", "scope", "power", "opposed", "count", "pick", "restraint", "extras")


def _w(act, on="object", R=None, M=None, **terms):
    return dict(act=act, on=on, R=R or {}, M=M or {}, **terms)


def now(on="object", **kw): return _w("now", on, **kw)
def held(on="object", **kw): return _w("held", on, **kw)
def fixed(**kw): return _w("fixed", "place", **kw)
def wall(**kw): return _w("wall", "place", **kw)
def field(**kw): return _w("field", "place", **kw)


def _scope(condition, skills=("any",), contexts=("active",), use="duration", **kw):
    return dict(skills=list(skills), contexts=list(contexts), condition=condition, use=use, grant="bonus", **kw)


FEAR = "resisting hostile supernatural fear or possession"
# Longer or shorter ritual work at a mastery stage is `ritual`; a longer life is `seconds`; reach is `range_m`.
WORKS = {
    # --- Arcane
    "arcane.alarm": fixed(radius_m=5, alert_m=100, R=dict(radius_m=10), M=dict(seconds=DAY)),
    "arcane.anchor_point": fixed(count=1, anchor=True, R=dict(seconds=30 * DAY), M=dict(count=3)),
    "arcane.arcane_probe": _w("probe", "magic", R=dict(range_m=25), M=dict(reveals_upkeep=True)),
    "arcane.blink": _w("blink", "self", metres=10, R=dict(metres=15), M=dict(reaction=True)),
    "arcane.comprehend_script": held("self", R=dict(seconds=3600)),
    "arcane.force_barrier": wall(length_m=8, hp=V(20, 5, 1), dr=3, R=dict(length_m=12), M=dict(dr=4)),
    "arcane.force_bastion": wall(radius_m=5, sections=4, hp=V(30, 10, 2), dr=4, R=dict(radius_m=7), M=dict(seconds=3600)),
    "arcane.force_cage": wall(cube_m=2, sections=1, hp=V(12, 4, 1), dr=2, R=dict(cube_m=3), M=dict(hp="+5")),
    "arcane.force_disk": held(capacity_kg=V(50, 10, 20), R=dict(seconds=3 * 3600), M=dict(capacity_kg="+50")),
    "arcane.gateway": _w("gateway", "place", reach_km=100, R=dict(seconds=8 * 3600), M=dict(reach_km=250), extras=("to",)),
    "arcane.identify": now(R=dict(ritual=300)),
    "arcane.ley_survey": now("place", radius_m=V(1000, 250, 200), R=dict(ritual=7200), M=dict(radius_m="*2")),
    "arcane.mage_hand": held(mass_g=V(2000, 500, 1000), count=1, R=dict(range_m=20), M=dict(count=2)),
    "arcane.spatial_satchel": _w("store", "object", mass_g=V(25000, 5000, 5000), R=dict(seconds=DAY), M=dict(mass_g="+25000")),
    "arcane.spell_matrix": _w("matrix", "focus", tier=1, R=dict(seconds=DAY), M=dict(tier=2)),
    "arcane.telekinesis": held(mass_g=V(30000, 5000, 10000), move_m=5, R=dict(range_m=30), M=dict(mass_g="+30000")),
    "arcane.teleport": _w("teleport", "self", reach_km=10, passengers=0, R=dict(reach_km=20), M=dict(passengers=1)),
    # --- Flame
    "flame.ashen_boundary": fixed(length_m=V(500, 100, 50), stops="mundane spreading fire", R=dict(length_m=V(750, 100, 50)), M=dict(seconds=7 * DAY)),
    "flame.cauterizing_spark": now(M=dict(range_m=2)),
    "flame.ember_trail": fixed(length_m=V(10, 2, 1), R=dict(seconds=3600)),
    "flame.firebreak": fixed(length_m=V(10, 3, 1), stops="mundane surface fire", R=dict(length_m="+5"), M=dict(seconds=3600)),
    "flame.flare": field(radius_m=V(3, 1, 1), hit="penalty:sight", power=2, defense="physical", R=dict(range_m=30), M=dict(power=3)),
    "flame.forgehand": held(mass_g=V(2000, 1000, 1000), R=dict(mass_g="+3000"), M=dict(seconds=1800)),
    "flame.furnace_heart": fixed(count=1, R=dict(seconds=12 * 3600), M=dict(count=2)),
    "flame.glassworks": now(mass_g=V(100000, 20000, 20000), R=dict(ritual=7200)),
    "flame.heat_sink": now(mass_g=V(20000, 5000, 5000), count=1, R=dict(range_m=5), M=dict(count=2)),
    "flame.kindle": now(count=1, R=dict(range_m=10), M=dict(count=3)),
    "flame.quench": now(radius_m=V(2, 1, 1), R=dict(range_m=20)),
    "flame.smelt": now(mass_g=V(10000, 2000, 2000), R=dict(mass_g="+10000"), M=dict(ritual=900)),
    "flame.smoke_vent": fixed(R=dict(range_m=10), M=dict(seconds=600)),
    "flame.tempered_steel": _w("aid", "project", skill="Smithing", aid=2, mass_g=V(20000, 5000, 5000), R=dict(ritual=1800), M=dict(aid=3)),
    "flame.thermal_lens": fixed(radius_m=V(2, 1, 1), cover="partial", R=dict(range_m=25), M=dict(move_m=5)),
    "flame.thermal_refuge": fixed(radius_m=V(5, 2, 1), moderates="ordinary extremes of temperature", R=dict(seconds=8 * 3600), M=dict(radius_m="+5")),
    "flame.thermal_sanctuary": fixed(area_m2=V(200, 50, 30), moderates="ordinary extremes of temperature", R=dict(seconds=7 * DAY), M=dict(area_m2="*2")),
    # --- Frost
    "frost.breathe_water": held("willing", channel="state:water_breathing", R=dict(range_m=5), M=dict(seconds=8 * 3600)),
    "frost.chill": held(mass_g=V(5000, 1000, 1000), R=dict(mass_g="+5000"), M=dict(seconds=8 * 3600)),
    "frost.condense": now(volume_ml=V(2000, 500, 1000), R=dict(ritual=300), M=dict(volume_ml="*2")),
    "frost.cryostasis": _w("stasis", "willing", R=dict(seconds=72 * 3600), M=dict(ends_within_m=30)),
    "frost.deep_freeze": now(mass_g=V(100000, 20000, 20000), R=dict(ritual=900), M=dict(mass_g="*2")),
    "frost.fog_veil": fixed(radius_m=V(3, 1, 1), obscures="sight", R=dict(range_m=20), M=dict(seconds=1800)),
    "frost.freeze_lock": fixed(jams="moving parts", R=dict(range_m=20), M=dict(seconds=3600)),
    "frost.glacial_harbor": fixed(area_m2=V(500, 100, 50), R=dict(seconds=7 * DAY), M=dict(area_m2="*2")),
    "frost.ice_bastion": wall(length_m=8, hp=V(15, 5, 1), dr=2, R=dict(length_m="+4"), M=dict(seconds=3600)),
    "frost.ice_bridge": fixed(span_m=V(5, 2, 1), width_m=1, R=dict(width_m=2), M=dict(seconds=3600)),
    "frost.ice_hook": fixed(capacity_kg=V(25, 5, 10), R=dict(capacity_kg="+25"), M=dict(seconds=3600)),
    "frost.mistform_screen": fixed(length_m=V(8, 3, 1), obscures="sight", R=dict(length_m="+5"), M=dict(move_m=3)),
    "frost.preserve": held(mass_g=V(30000, 5000, 5000), R=dict(seconds=3 * DAY), M=dict(mass_g="*2")),
    "frost.rime_slick": fixed(radius_m=V(2, 1, 1), dc="caster", R=dict(range_m=25), M=dict(seconds=600)),
    "frost.shape_water": held(volume_ml=V(10000, 1000, 5000), count=1, R=dict(range_m=20), M=dict(count=3)),
    "frost.thaw": now(mass_g=V(5000, 1000, 2000), R=dict(range_m=10), M=dict(mass_g="*2")),
    "frost.water_dominion": held(volume_m3=V(20, 5, 5), R=dict(range_m=50), M=dict(volume_m3="*2")),
    "frost.waterway": fixed(length_m=20, litres_per_minute=V(100, 20, 20), R=dict(length_m=30), M=dict(litres_per_minute="*2")),
    "frost.whiteout": fixed(radius_m=V(6, 2, 1), obscures="sight", half_movement=True, R=dict(radius_m="+3"), M=dict(clear_zones=1, clear_radius_m=2)),
    "frost.winter_citadel": fixed(volume_m3=V(200, 50, 20), R=dict(volume_m3="+100"), M=dict(seconds=30 * DAY)),
    # --- Hybrid
    "hybrid.bound_furnace": held(settings=1, R=dict(seconds=DAY), M=dict(settings=2)),
    "hybrid.clear_air_ward": fixed(radius_m=V(5, 2, 1), purifies="ordinary airborne contamination", R=dict(seconds=3600), M=dict(radius_m="+5")),
    "hybrid.cold_vault": _w("store", "object", mass_g=V(25000, 5000, 5000), cold=True, R=dict(seconds=72 * 3600), M=dict(mass_g="+25000")),
    "hybrid.controlled_burn": now("place", area_m2=V(25, 5, 5), R=dict(area_m2="*2"), M=dict(ritual=900)),
    "hybrid.false_footsteps": fixed(illusion=True, audible=True, count=1, R=dict(range_m=40), M=dict(count=2)),
    "hybrid.floating_platform": held(capacity_kg=V(300, 100, 50), move_m=5, tether_m=20, height_m=10, R=dict(seconds=3 * 3600), M=dict(capacity_kg="+200")),
    "hybrid.forge_of_embers": fixed(smithing=3, stations=1, R=dict(seconds=30 * DAY), M=dict(stations=2)),
    "hybrid.ghost_mist": fixed(radius_m=V(4, 2, 1), obscures="sight", R=dict(radius_m="+2"), M=dict(directed=True)),
    "hybrid.glacial_bastion": wall(length_m=10, hp=V(22, 8, 1), dr=3, R=dict(length_m=14), M=dict(dr=4)),
    "hybrid.grand_masquerade": fixed(radius_m=V(8, 3, 1), illusion=True, audible=True, R=dict(radius_m="+5"), M=dict(seconds=3 * 3600)),
    "hybrid.hidden_masonry": fixed(area_m2=V(4, 1, 1), illusion=True, R=dict(seconds=DAY), M=dict(area_m2="*2")),
    "hybrid.living_foundations": fixed(area_m2=V(20, 5, 5), structural_dr=2, on_structure=True, R=dict(seconds=90 * DAY), M=dict(area_m2="*2")),
    "hybrid.living_instrument": fixed(motions=1, R=dict(seconds=30 * DAY), M=dict(motions=2)),
    "hybrid.magma_channel": held(volume_l=V(500, 100, 100), batch_seconds=600, R=dict(batch_seconds=300), M=dict(volume_l="*2")),
    "hybrid.mirage_ember": fixed(radius_m=V(3, 1, 1), illusion=True, warm=True, R=dict(range_m=30), M=dict(animated=True)),
    "hybrid.phantom_sentinel": fixed(illusion=True, alert_m=100, R=dict(alert_m=300), M=dict(seconds=7 * DAY)),
    "hybrid.preservation_ward": held("willing", count=1, R=dict(seconds=DAY), M=dict(count=2)),
    "hybrid.restorative_garden": fixed(area_m2=25, rest_count=1, rest_sides=6, R=dict(seconds=30 * DAY), M=dict(rest_sides=8)),
    "hybrid.sanctified_threshold": fixed(entrances=1, opposed="entry", R=dict(seconds=7 * DAY), M=dict(entrances=2)),
    "hybrid.sanctuary_of_renewal": fixed(rest_count=2, rest_sides=6, channel="check:clinical_recovery", power=3,
                                         scope=_scope("a clinical recovery check inside the sanctuary", ("Medicine",), exclusive="clinical recovery"),
                                         R=dict(seconds=30 * DAY), M=dict(rest_sides=8)),
    "hybrid.sealed_memory_theater": fixed(illusion=True, count=1, R=dict(seconds=30 * DAY), M=dict(count=3)),
    "hybrid.signal_of_dawn": fixed(audible=True, patterns=1, R=dict(seconds=3600), M=dict(patterns=3)),
    "hybrid.sterile_hearth": _w("held", "self", channel="check:sterile_preparation", power=2, seconds=DAY, subject=True,
                                scope=_scope("one check that uses the items just sterilized", ("Medicine", "Alchemy", "Cooking"), use="once"),
                                R=dict(ritual=300), M=dict(power=3)),
    "hybrid.suspended_citadel": fixed(volume_m3=V(100, 20, 10), R=dict(seconds=30 * DAY), M=dict(volume_m3="+100")),
    "hybrid.suspended_masonry": held(mass_g=V(100000, 20000, 20000), R=dict(mass_g="+100000"), M=dict(seconds=3600)),
    "hybrid.the_unseen_procession": held("willing", count=6, channel="check:group_concealment", power=4,
                                         scope=_scope("group concealment from ordinary observation, not while openly attacking", ("Stealth",)),
                                         R=dict(seconds=3 * 3600), M=dict(count=10)),
    "hybrid.thermal_exchange": held(mass_g=V(10000, 1000, 2000), count=2, R=dict(range_m=20), M=dict(mass_g="*2")),
    "hybrid.twilight_lantern": held(light_m=V(5, 1, 1), private=True, R=dict(light_m="+3"), M=dict(seconds=8 * 3600)),
    "hybrid.vector_gate": _w("now", "any", reaction=True, turn_degrees=90, R=dict(range_m=20), M=dict(turn_degrees=180)),
    "hybrid.veil_of_mercy": fixed(radius_m=V(5, 2, 1), opposed="notice", R=dict(radius_m="+3"), M=dict(seconds=3600)),
    "hybrid.ward_relay": _w("relay", "focus", tier=2, R=dict(seconds=DAY), M=dict(tier=3)),
    "hybrid.wintering": fixed(area_m2=V(20, 5, 5), R=dict(seconds=7 * DAY), M=dict(area_m2="*2")),
    # --- Radiance
    "radiance.beacon": fixed(R=dict(seconds=600), M=dict(pattern=True)),
    "radiance.circle_of_sanctuary": fixed(radius_m=V(3, 1, 1), channel="check:supernatural_ward", power=2,
                                          scope=_scope(FEAR, contexts=("resistance",), exclusive="supernatural ward"), R=dict(ritual=300), M=dict(seconds=DAY)),
    "radiance.cleanse_object": now(volume_ml=V(10000, 1000, 2000), M=dict(volume_ml="*2")),
    "radiance.consecrated_bastion": fixed(radius_m=V(8, 1, 1), opposed="entry", R=dict(ritual=1800), M=dict(seconds=72 * 3600)),
    "radiance.glimmer_trace": fixed(area_m2=2, R=dict(area_m2=4), M=dict(distinguishes=True)),
    "radiance.guiding_light": held(light_m=V(5, 1, 1), R=dict(range_m=40), M=dict(seconds=8 * 3600)),
    "radiance.hallowed_refuge": fixed(radius_m=V(20, 1, 1), opposed="entry", channel="check:supernatural_ward", power=3,
                                      scope=_scope(FEAR + " or a curse", contexts=("resistance",), exclusive="supernatural ward"),
                                      R=dict(ritual=4 * 3600), M=dict(seconds=30 * DAY)),
    "radiance.light": held(light_m=V(5, 1, 1), R=dict(tinted=True), M=dict(seconds=8 * 3600)),
    "radiance.light_of_witness": fixed(area_m2=20, R=dict(area_m2=40), M=dict(seconds=8 * 3600)),
    "radiance.purify": _w("purify", "willing", count=1, R=dict(count=2), M=dict(range_m=5)),
    "radiance.rebuke": _w("sway", "undead", rounds=1, R=dict(range_m=25), M=dict(rounds=2)),
    "radiance.regenerate": _w("regenerate", "willing", dice=8, sides=6, count=1, R=dict(ritual=7200), M=dict(count=2)),
    "radiance.respite": _w("respite", "willing", R=dict(ritual=300), M=dict(seconds=8 * 3600)),
    "radiance.sanitary_seal": held(count=1, R=dict(count=2), M=dict(seconds=DAY)),
    "radiance.sever_malediction": _w("lift", "any", tier=4, bonus=0, R=dict(ritual=900), M=dict(bonus=2)),
    "radiance.spirit_lantern": held(detects_m=V(5, 1, 1), R=dict(counts=True), M=dict(seconds=8 * 3600)),
    "radiance.unbinding": _w("lift", "willing", tier=3, bonus=0, R=dict(range_m=5), M=dict(bonus=2)),
    # --- Stone
    "stone.citadel_raising": now("place", volume_m3=V(500, 100, 50), R=dict(volume_m3="+250"), M=dict(ritual=8 * 3600)),
    "stone.crystal_prism": _w("aid", "project", skill=None, aid=2, R=dict(ritual=1800), M=dict(aid=3)),
    "stone.dust_screen": fixed(radius_m=V(2, 1, 1), obscures="sight", R=dict(range_m=20), M=dict(seconds=600)),
    "stone.earthen_ramp": now("place", volume_l=V(2000, 500, 1000), R=dict(range_m=20), M=dict(volume_l="*2")),
    "stone.fortify_structure": fixed(area_m2=V(100, 20, 20), structural_dr=3, on_structure=True, R=dict(seconds=30 * DAY), M=dict(structural_dr="+1")),
    "stone.gravel_grip": field(radius_m=V(2, 1, 1), hit="burden", power=2, defense="physical", R=dict(range_m=20), M=dict(power=3)),
    "stone.mason_s_touch": now(area_cm2=V(10000, 2500, 10000), M=dict(area_cm2="*2")),
    "stone.metal_bend": held(mass_g=V(5000, 1000, 1000), R=dict(mass_g="+5000")),
    "stone.metal_weave": now(mass_g=V(30000, 5000, 5000), R=dict(ritual=1800), M=dict(mass_g="*2")),
    "stone.mineral_filter": fixed(litres_per_minute=V(10, 1, 2), R=dict(ritual=300), M=dict(litres_per_minute="*2")),
    "stone.mountain_passage": now("place", volume_m3=V(100, 20, 20), R=dict(ritual=7200), M=dict(volume_m3="*2")),
    "stone.ore_appraisal": now(count=1, M=dict(count=3)),
    "stone.repair_masonry": now(volume_l=V(1000, 100, 250), R=dict(ritual=900), M=dict(volume_l="*2")),
    "stone.shape_earth": held(volume_l=V(100, 20, 50), R=dict(range_m=10), M=dict(volume_l="*2")),
    "stone.sharpen": _w("sharpen", "blade", count=1, R=dict(seconds=8 * 3600), M=dict(count=2)),
    "stone.stone_brace": fixed(structural_dr=2, on_structure=True, count=1, R=dict(seconds=3600), M=dict(count=2)),
    "stone.stone_sentinel": _w("guardian", "place", hp=V(20, 8, 2), dr=3, move_m=5, attack=3, dice=1, sides=6, R=dict(seconds=7 * DAY), M=dict(hp="+10")),
    "stone.stone_wall": _w("raise", "place", length_m=8, hp=V(20, 5, 1), dr=3, R=dict(length_m="+4"), M=dict(dr=4)),
    "stone.tunnel": fixed(volume_m3=V(10, 2, 2), R=dict(volume_m3="+5"), M=dict(braced=True)),
    # --- Storm
    "storm.air_passage": held("willing", count=6, channel="pace:wind", power=50, R=dict(count=10), M=dict(seconds=8 * 3600)),
    "storm.breath_of_air": held("willing", R=dict(range_m=5), M=dict(seconds=600)),
    "storm.dry": held(mass_g=V(10000, 5000, 2000), count=1, R=dict(range_m=5), M=dict(count=2)),
    "storm.flight": held("self", channel="state:flight", power=V(10, 5, 1), R=dict(on="willing"), M=dict(seconds=3600)),
    "storm.great_wind_road": fixed(length_m=V(5000, 1000, 1000), R=dict(seconds=7 * DAY), M=dict(length_m="*2")),
    "storm.leap": now("self", extra_m=V(3, 1, 1), R=dict(on="willing"), M=dict(extra_m="+3")),
    "storm.silence": fixed(radius_m=V(3, 1, 1), silences="ordinary sound", R=dict(range_m=25), M=dict(opening=True)),
    "storm.sonic_probe": now(R=dict(range_m=30)),
    "storm.storm_shelter": fixed(radius_m=V(5, 2, 1), diverts="ordinary wind and wind-driven rain", R=dict(seconds=8 * 3600), M=dict(radius_m="+5")),
    "storm.vacuum_pocket": fixed(volume_l=V(1000, 250, 200), R=dict(range_m=20), M=dict(volume_l="*2")),
    "storm.voice_carry": held("self", reach_m=V(100, 20, 20), R=dict(reach_m="*2"), M=dict(cone_degrees=30)),
    "storm.weather_turn": fixed(radius_m=V(500, 100, 50), R=dict(seconds=12 * 3600), M=dict(radius_m="*2")),
    "storm.whisper": now("any", R=dict(range_m=40), M=dict(reply=True)),
    "storm.wind_compass": now("self"),
    "storm.wind_sail": held(R=dict(seconds=3 * 3600)),
    "storm.wind_wall": fixed(length_m=10, hinders="ranged physical projectiles crossing it: disadvantage", R=dict(length_m=15), M=dict(curved=True)),
    # --- Umbra
    "umbra.borrowed_eyes": held("other", reach_m=U(30, 10), R=dict(alternates=True), M=dict(reach_m=U(100, 10))),
    "umbra.city_of_phantoms": fixed(radius_m=U(50, 10), illusion=True, R=dict(ritual=7200), M=dict(seconds=72 * 3600)),
    "umbra.deep_veil": held("willing", channel="state:invisible_lasting", count=1, R=dict(seconds=7200), M=dict(count=2, together_m=10)),
    "umbra.disguise_self": held("self", channel="state:disguise", power="caster", R=dict(height_cm=15), M=dict(seconds=8 * 3600)),
    "umbra.dreamweave": held("willing", count=1, R=dict(count=2), M=dict(seconds=7200)),
    "umbra.eclipse": fixed(radius_m=U(10, 2), light="magical_darkness", R=dict(clear_zones=1, clear_radius_m=2), M=dict(seconds=3600)),
    "umbra.false_image": fixed(cube_cm=U(100, 25), illusion=True, R=dict(range_m=30), M=dict(animated=True)),
    "umbra.false_trail": fixed(length_m=U(20, 5), illusion=True, R=dict(ritual=300), M=dict(length_m=U(50, 5))),
    "umbra.hall_of_reflections": fixed(radius_m=6, figures=U(6, 1), illusion=True, R=dict(range_m=60), M=dict(free_direction=True)),
    "umbra.invisibility": held("willing", channel="state:invisible", R=dict(seconds=1800), M=dict(seconds=3600)),
    "umbra.moving_mirage": fixed(cube_m=U(3, 1), illusion=True, R=dict(range_m=50), M=dict(free_direction=True)),
    "umbra.night_without_stars": fixed(radius_m=U(100, 20), light="magical_darkness", R=dict(clear_zones=5, clear_radius_m=3), M=dict(seconds=DAY)),
    "umbra.phantom_legion": fixed(radius_m=15, figures=U(20, 5), illusion=True, R=dict(radius_m=25), M=dict(seconds=1800)),
    "umbra.revelation_of_shadows": held("self", radius_m=U(15, 2), R=dict(distinguishes=True), M=dict(sees_through_tier=2)),
    "umbra.shade": fixed(radius_m=U(2, 1), light="ordinary_dim", R=dict(range_m=25), M=dict(seconds=1800)),
    "umbra.shade_mark": fixed(recipients=U(1, 1), words=0, hidden=True, R=dict(seconds=7 * DAY), M=dict(words=30)),
    "umbra.shadow_screen": fixed(width_m=U(4, 1), height_m=3, obscures="sight", R=dict(range_m=50), M=dict(curved=True)),
    "umbra.terror_field": field(radius_m=U(4, 1), hit="condition:terror", power=1, defense="magical", excludes=0, R=dict(excludes=2), M=dict(excludes=U(1, 1))),
    "umbra.unseen_sanctuary": fixed(radius_m=U(5, 1), illusion=True, R=dict(ritual=900), M=dict(seconds=DAY)),
    # --- Verdance
    "verdance.ancient_ent": _w("guardian", "place", hp=V(30, 10, 2), dr=2, move_m=3, attack=5, dice=2, sides=6, R=dict(seconds=7 * DAY), M=dict(hp="+15")),
    "verdance.animal_scout": held("animal", reach_m=V(100, 20, 20), R=dict(reach_m="*2"), M=dict(alternates=True)),
    "verdance.beast_form": _w("beast", "self", returns=0, R=dict(seconds=8 * 3600), M=dict(returns=1)),
    "verdance.beast_rapport": held("animal", R=dict(seconds=3600), M=dict(images=True)),
    "verdance.briar_maze": fixed(radius_m=V(6, 2, 1), half_movement=True, R=dict(radius_m="+3"), M=dict(clear_passages=1)),
    "verdance.calm_animal": _w("sway", "beast", R=dict(range_m=20), M=dict(seconds=3600)),
    "verdance.entangling_grove": field(radius_m=5, hit="condition:restraint", power="hp", hp=V(12, 4, 1), defense="physical", R=dict(radius_m=7), M=dict(hp="+5"),
                                       restraint=dict(condition="restrained", hp=dict(base=12, min=4, spi=True),
                                                      escapes=[dict(attribute="STR", skill="Athletics", feasibility=False), dict(attribute="AGI", skill="Acrobatics", feasibility=True)])),
    "verdance.forest_awakening": fixed(area_m2=V(10000, 2500, 2000), R=dict(seconds=30 * DAY), M=dict(area_m2="*2")),
    "verdance.graft": _w("held", "self", channel="check:graft", power=2, seconds=DAY, subject=True,
                         scope=_scope("the cultivation check for the plants just grafted", use="once", exclusive="cultivation"), R=dict(ritual=900), M=dict(power=3)),
    "verdance.great_metamorphosis": _w("adapt", "willing", count=1, R=dict(seconds=7 * DAY), M=dict(count=2)),
    "verdance.harvest_covenant": fixed(area_m2=V(10000, 2500, 2000), channel="check:cultivation", power=3,
                                       scope=_scope("a cultivation check on this land", exclusive="cultivation"), R=dict(seconds=90 * DAY), M=dict(area_m2="*2")),
    "verdance.herbal_insight": now(count=1, R=dict(count=3), M=dict(diseases=True)),
    "verdance.living_bridge": now("place", span_m=V(20, 5, 2), R=dict(span_m="+10"), M=dict(ritual=7200)),
    "verdance.living_ladder": fixed(height_m=V(5, 2, 1), R=dict(height_m="+5"), M=dict(seconds=3600)),
    "verdance.orchard_bloom": now("place", area_m2=V(100, 20, 20), growth_days=7, R=dict(ritual=1800), M=dict(area_m2="*2")),
    "verdance.pollen_screen": field(radius_m=V(3, 1, 1), hit="penalty:sight", power=2, defense="physical", R=dict(radius_m=5), M=dict(spares_caster=True)),
    "verdance.pollinate": now("place", radius_m=V(2, 1, 1), R=dict(radius_m="*2"), M=dict(ritual=300)),
    "verdance.sprout": now(count=1, growth_days=1, R=dict(count=3), M=dict(growth_days=2)),
}
DAMAGE = ("flame.wall_of_flame", "flame.heat_metal", "hybrid.crown_of_tempests", "stone.earth_tremor", "storm.cyclone", "storm.thunder_barrier")

# The exact authored rows these programs were reviewed against (catalogue_map.row_digest).
PINS = {
    "arcane.alarm": "534ee2cf9018d1f4b973dcf7afc34ae208fa87811600d1a83a6175297a85506c",
    "arcane.anchor_point": "eee1928bd831c289123cf81d63112268878e67e2313c4aa43a591653385344e9",
    "arcane.arcane_probe": "a2c0fe1fcad54cb5c9f89904d1e247cc8351fa02d3a40e93566c2fd1c0df7def",
    "arcane.blink": "c5675ddd53b63b3453e2678b92b2567145fceb205b4b29c452013231d2619868",
    "arcane.comprehend_script": "2d9d6d820e3f1fb23524f8691d43b8514a8777b8d05ce272a0fb5bb696af12aa",
    "arcane.force_barrier": "73dca1754a2625adf35e88b847f6769fdef3082532937cb00a1e6662a1806419",
    "arcane.force_bastion": "480015041e7cdabef8faf5eaf03679dddca9595490f80b4df0c022adf9d727bd",
    "arcane.force_cage": "77739217d3eb08eecc50047a50151c591e1d9353e06a5341b5af37a426a76a5f",
    "arcane.force_disk": "6a109f772d8c67ad5cfebad1fa3039205ca29a87ca5452a5bbaf90719e78e7be",
    "arcane.gateway": "87ea59513b548258ec38c122be8837acf98cd7b618a14ca0fd4018854c263b50",
    "arcane.identify": "020a56ba959739fcf0dba8b52c1019a2d396716fe116e102ba841d4ee6b07121",
    "arcane.ley_survey": "0c871908ee0815edd9966b92701d4fbb37c21b2e96da77fb56f349be1657be91",
    "arcane.mage_hand": "b5f2c5c12d730ab9c3798848db608560928486bbd34b8c8e1c5a72ab28d127b9",
    "arcane.spatial_satchel": "52be4be6405826a8d0c0cfac987a5983edb2fec8f8ef7352152864c0768356ac",
    "arcane.spell_matrix": "fdc2bc4b7a3e50865cc57fbcecce176bead459e4c1def2c87bcfcc60b220cc51",
    "arcane.telekinesis": "f8e5515a462315572ac2dd27f66a8b835d0b1dedd4873aa0a396303e59102f3a",
    "arcane.teleport": "0aff4b13608fba988c91e6743a9dea08e2e97ae1df2c8003bd4090fd6d2868df",
    "flame.ashen_boundary": "0d51dc5504190f1678d69826aa8ba163e3b83b70f66c86907213bfcdb5bf64dd",
    "flame.cauterizing_spark": "aa624deaf9db668290499de827cf0b6b0df713763e74422d0d5d38687c718ddd",
    "flame.ember_trail": "8b48cea8da975686a94d4fd9b7444d407fc0a9acc8f5a95def53a9888545a990",
    "flame.firebreak": "e265d96b06dd1efda0ec989f77d2593eafaa2ce15c377c03dbe8abe1f7e159c4",
    "flame.flare": "d951d0be05cc85982941f17418fe54174bc831686888fb795576af7b10f6483e",
    "flame.forgehand": "5eb6cc7fbbeeb30906f5630cde1af792b573ecc325ac521268538c6e1c8b1c5a",
    "flame.furnace_heart": "f4ee027f1e29902fd354b193ad4f3452b3fd5870cbcde2b55cdabc2e971c2fd5",
    "flame.glassworks": "6170a4e6be0bfdeea46de55b5a5144fb44618815f316e7ffab60099c593ea7ef",
    "flame.heat_sink": "c6fca4c348d09a873b3b6d98bd6623387009e2437a4724bbb217ab83d825aca9",
    "flame.kindle": "2832e1e12c72b7bbcbff46a5f6e950a90e8612229e1cd6209a69e4fc5a074ea0",
    "flame.quench": "0e0d97137f67624de96d37a633676317e27ac7d0c20bdb27ea7703e80201edf0",
    "flame.smelt": "ffc8740e4b2c670f4529784d7f1c8d642c9e891adfa02a38d90b9526d04b87ed",
    "flame.smoke_vent": "dd92eff543bcb4a926a93b55b723d51964a772db71b306e95f8272635efc29e4",
    "flame.tempered_steel": "40cc280d3719d66e8d9b0e8cd53b6c3986dd522506a5e144e03d224e444441ec",
    "flame.thermal_lens": "42c208b71a9a6cb882346cfb7f66ad071ffc18059896275242ab652ac3e246a2",
    "flame.thermal_refuge": "f98bd162b943701856cc7669986dc117608fed785058be214d7a057008a04a0f",
    "flame.thermal_sanctuary": "e4c074a04a69d15c50e0b4274ba83d74a28e1efdbeaae5d9a119861e67d82e01",
    "frost.breathe_water": "ea1932f8dc7f46603348de49ddd5b65b6cab98e132fb8687945e80ce3de8e753",
    "frost.chill": "13923bae62b07f03ebe72abc06a3cd0ba40fcfd653344727b5f4d104210df8d8",
    "frost.condense": "f8600b49ba1cd13f9567e84865cc8f3b304ab7386db6ce4cdc208c3af7267d7d",
    "frost.cryostasis": "4137b003d614fda6c2817db3048107c127bf79aa2fcfbe020aafba08231e3d63",
    "frost.deep_freeze": "e25f7cc04c9e8221612acf2053fe506434715b090d1449a59a4d4f02cabe3993",
    "frost.fog_veil": "f7a0745fdc7823cab5eced9fd645efa4a988607ffc6e4b11266644ea6f29d61b",
    "frost.freeze_lock": "9dec4a7c98b29f75fc484eef1178408407ba3382830df20e19fd861370331056",
    "frost.glacial_harbor": "14e96a06f59b9094990a1fa0827599847fd293d21b9d1106b09e83ea36686eac",
    "frost.ice_bastion": "fb9f991db324e6d4458ab098574224cbb5551d4d68de0c535a78a9655309a996",
    "frost.ice_bridge": "695c9b2e1b91c62b0516a89361307578e834ce0fa28329887dede7c807f82be2",
    "frost.ice_hook": "bdac7fce217f8d1e571a05d7e72c17da4c4fb76fd678622e14f8e75bfea8d372",
    "frost.mistform_screen": "a164d3a3bab2dcd224d54f7f9724328dc5b92b8e8f8df1c53d0ab788835fe1be",
    "frost.preserve": "d0732cecb78d5b7054c671e90872a782224c271ebfb37683bf83c934218b33ec",
    "frost.rime_slick": "e9c1642bcb69dfce8b91fefb4c193556a5c1d7d15a2a54b43b12396a8c4aed11",
    "frost.shape_water": "640a1fec7692f9648b381b44cbf65350944c5d57ca3a1f2f5d367815476cc6df",
    "frost.thaw": "c22d1f76230f90d6b69095749304e5c46efae0b2fc9238801611e7a06ad842fe",
    "frost.water_dominion": "921818ffb6c8d7388397bd8cb7d2677e0dfc8e4b134fccc0f1a53db52b611b24",
    "frost.waterway": "c1297719a2231fdda34a224386d4856c5511f037be880fb42ce4928bf241377c",
    "frost.whiteout": "26a3b12fa98a0da4409da639ca75ba2107c8b6c7ff81e05899b3c73ad38c592d",
    "frost.winter_citadel": "9ef0dee5fd054fbe49d503a4773d8cf7c6a8937d310a0dcb2c98a1bb6539f14c",
    "hybrid.bound_furnace": "853e301ceb00490592228f46aaefb76892514027b1001b44ffc3b1e26ba8b98f",
    "hybrid.clear_air_ward": "8ad0c0a7509bb77b50a50f11d4a14ca2b04f605d6bc08350dae7c25ac3f11696",
    "hybrid.cold_vault": "823b04a1a0f5c1e564b3ed23eaaaf8250beb958657aa225e8255018aac6b0ca9",
    "hybrid.controlled_burn": "a58c3f71f374bbef5bfe9d62577952c3e29c0f404034ff62611a9266bd69b1c2",
    "hybrid.false_footsteps": "32c382c8566b91c4f2fbbb6d3b4a2c78aae37fcc2a3f92632a596077bdeb90a0",
    "hybrid.floating_platform": "b1f0f2a21fa2fde71ffdcff33851dc2614b82d59d8a4cef296aa51a9a4a59b4d",
    "hybrid.forge_of_embers": "526b96268003a79e725ed5969718f56e642841f581a12835991186d3c5bf00b5",
    "hybrid.ghost_mist": "c8996f0f4a7307abe6d883fa12068d8df06fb7a4a0f7ce2b9fe3a221a9870e6b",
    "hybrid.glacial_bastion": "8e19820c23d3a9c4471c95b667ea26388eace64463798e415a3f5c8573c56ff2",
    "hybrid.grand_masquerade": "26118a77a77c318ce9575583411b637e1cfbfc67fbc0410cb27ee99925544fb3",
    "hybrid.hidden_masonry": "39d3bc5901964e1161808b9045f51d9b80e304356b39a184e9b7d455884258a6",
    "hybrid.living_foundations": "e42f51c751a495f5ef5b4c8a89c94d7a10060967792c07a0f9baf18daf5a6531",
    "hybrid.living_instrument": "d43ac80ded924dce244477a469bc557849cae38e5adae1a5fb7566c272c784be",
    "hybrid.magma_channel": "19f83db32b4e270f4a4cc021e0b4879457d54de4de68303953451949570b1799",
    "hybrid.mirage_ember": "8550cb106c54e088f8f1584fb5e80818d6b0cdb04857c867ffabac51c38a2865",
    "hybrid.phantom_sentinel": "6e103cb291f2b0af171a068cb921bdda36dc9e9b969256381cce906e45662999",
    "hybrid.preservation_ward": "f496a7ed9033869015cd2039fd767a4ee8e8dbaa5bfd562e3c732b61b5dd1d86",
    "hybrid.restorative_garden": "40103aaf301328889082488f92593a5ff9aa949703c917f0be910d8d66624a02",
    "hybrid.sanctified_threshold": "82b098212e20fb26ae6b2fcdefb3e889e4cfbf93d4260e74b5dc0a017edc3945",
    "hybrid.sanctuary_of_renewal": "5943a8d4b3d01fb7cdd2827dff6529f543eea0150193a02dc40c8937761586a3",
    "hybrid.sealed_memory_theater": "2a44af689aa9b545c949b27e27a0f7b6a7e9cad98b3695c927521be14ba13215",
    "hybrid.signal_of_dawn": "a5974e8b740af92f2d8aa80ce7615e4a828799f46d1d2122fddbccf25c97246c",
    "hybrid.sterile_hearth": "19688e959fac2c522dcd00a6bd3ba7f5f77c654b435ecbe30f7d0b44a0611ab8",
    "hybrid.suspended_citadel": "8a17b4d327ab518205bc9886cbfd22381dc6f31cd60f9408713437d4ede267ae",
    "hybrid.suspended_masonry": "d910e90cacddee7559173014121e93e66f5919acde4ca9c009b7d65487539073",
    "hybrid.the_unseen_procession": "6feffd0bd3205c18259b9f0105e3281dc82b33ea09760bacc1399af4a3b3f05b",
    "hybrid.thermal_exchange": "a2fa6b2fde3135d2b157af23ac47402e95fc1b42f258fdf2c9eaa7a768feddf2",
    "hybrid.twilight_lantern": "1fcec61bca9ffca596655b8f00aba80dedfb5820653b978ce5e38980cf49be99",
    "hybrid.vector_gate": "b2ddaf62f44397ef6c3d42909767b5268d9d4627c94c5d3310d3d61c1f17f0db",
    "hybrid.veil_of_mercy": "b4e9c3b4d5f93ae517720d6507c1f67c43f3a0fe895398078fd14f787812c39b",
    "hybrid.ward_relay": "abb0c7de0b3e2e717dc39dc3d67e692121ed3a822cd3898cec719ef2c1a0ee27",
    "hybrid.wintering": "727fb29db3be6239cfcf2d30d22ff2a573bd564693571901ff0e083b4bd7adc8",
    "radiance.beacon": "dbc5520568819b0dd71e636b90bd48219237e0cea29775cdd5ba554b144e48c6",
    "radiance.circle_of_sanctuary": "6cb3ffa0e8222db0f6f5df26bc17282ad40ad6eb627bd01868f45e4e5da2c973",
    "radiance.cleanse_object": "f534cb3f96674e34a7136f23d41ddc3c9bec5c53bb274b7b5785661ba0f11a32",
    "radiance.consecrated_bastion": "e5b746ea43cc44ae81e4bbd9400f878898c5d96fc1eaa1170cc8435e4700c892",
    "radiance.glimmer_trace": "3058ebb1a62b4f25ff9004ad0caabaa3a80148139f824bb91703278815a50390",
    "radiance.guiding_light": "5201a570879c2f3fbe106bc104ea830ff96d5de0b9c2da9da8940a46bba45c68",
    "radiance.hallowed_refuge": "df00151967581cbb11cf1442a77b1c22becbd46f388b1f877fb532452455c452",
    "radiance.light": "ab01ba9558293de1d7851fe253e8ff674ae5e30fd9404cf303217abb967d31b9",
    "radiance.light_of_witness": "9850a254d0321a5ed4eee6aa762d9f673af5beeb32662bbaf133cf8032c024a5",
    "radiance.purify": "1ef948c4bec38f85c58102286a430568800679c998d3c6e853020d1118edc6cb",
    "radiance.rebuke": "9dee08359167feb7a49b71fe5abd7b1259aff6348559d2b6111a40f27a85fe8c",
    "radiance.regenerate": "cd8afd4d02c6dfdc069014965675e0bde6722c3c882a4e1014802bf4ac1139b0",
    "radiance.respite": "0ef64909accc6a9f0fc46fba276f7183106491bdf71d28ea99077ecf93112c0d",
    "radiance.sanitary_seal": "4ba1df9f348eedf803facca956763a8594bc0631330fb08b60f339ae75ed1777",
    "radiance.sever_malediction": "4652d3491a5240dc50498afc54d4f0e03a5f848bbb6aef43da21626c6c19ba14",
    "radiance.spirit_lantern": "0944846086ac01635e5d2a404f4c898d6d1a537a1f03831272e8162714af6ce2",
    "radiance.unbinding": "e0e4af219dd80a11e7b48aeef884c59bbcafd3f4d6482c964f54d00a3ba7cb23",
    "stone.citadel_raising": "b4a1b2cc8c5dd43a9c4cd0ea1574d9dccacf87986e83596d9f5d80d4c6aa1496",
    "stone.crystal_prism": "811241ee292322f6e06f79f7c4deec790dac465f00f0c786324ddc00e2634a90",
    "stone.dust_screen": "2c6622fe1326f8b94ea5499ef5dffcefb9a4a035443cb36727c125d9b1ada52a",
    "stone.earthen_ramp": "7735184f8f84513faa7d9563f6b1daa7ef1e19f80d449b15f15c0a1204e76735",
    "stone.fortify_structure": "362a807e9e9ec6dc5c7f934fa8ac4b2c34564fbb5a3ce48370b8cefbacaa0fa9",
    "stone.gravel_grip": "44aaa94a74379cd7040957adec2e749bd5cf22b7b7b7956b40e62c090507ba1b",
    "stone.mason_s_touch": "e97122649edcda57f1d9dd70868014bcf975fbf0cded8273e78ef98bdc3df69c",
    "stone.metal_bend": "255495e6d8a26900e95c9f62d8a18e0fc065f8a488ce40dafdb65ccf25ccf28e",
    "stone.metal_weave": "4aa1d2ce7a26c9bbb642ed41a8c65451d22bcd7a706a28bf7d38ff769413d074",
    "stone.mineral_filter": "a80c6a94baef652608cb8b9815f51e0f0b5c551b14ec1fa886f55a87250e7eac",
    "stone.mountain_passage": "41d1f803388ceafc7f8c4694d097fe524827cc160cdd65a92b71797ad523ab4d",
    "stone.ore_appraisal": "3c27bac76688290e006338a6a6d2f10cf091f562c05737dd301470323e1e242e",
    "stone.repair_masonry": "d1bff4dda511f074eefde9f3245dbff78cad3ca217d9e758236c97a818a6e989",
    "stone.shape_earth": "6ddd2c9de46e49f5a757c631bdae20915b816c003fe8ef38ff93d361596d32bb",
    "stone.sharpen": "cd62bfe7c26fe3e67fa21de74858fdfc56fbffda610e560b772669b22d5d810c",
    "stone.stone_brace": "43b8dc551cab866e4705bd6ca54b5c045e32871c0a69917e5eccb5d155140e98",
    "stone.stone_sentinel": "cce896272deb5850bc1759d0135816525d3e87bc9030ac6ce626cad8e5d1b2cc",
    "stone.stone_wall": "5199b95330653976b14dcecfa3759b68f14d122402b64bdb0f2511b103c6e8aa",
    "stone.tunnel": "6e7f5e62fa77b786ac9e05e42fc26b086459e4cad2a0f66868a23c227643e89d",
    "storm.air_passage": "11f717403c2017d9bd8e7fcb596baa74f99bb1a8399d8cc5b644fde4011be08f",
    "storm.breath_of_air": "c663e39a0d59ea80c9d9f466e3b226c248ce7536ad1ea6e7e8d7356f9aebde84",
    "storm.dry": "d6432f1dbbf74172971f5ffe163c8c65e0410579e8c77517d7ff8aedb2d34543",
    "storm.flight": "65448d20c1591bc41e79a92434021c43784732c9e939a81085f356a1dd641659",
    "storm.great_wind_road": "f7bd72f5bf002eafad66a7d4392b20293421091533fda80d86ff17a12c4b445f",
    "storm.leap": "5e1193aa58c9fc13bbf2361aa5dca94d3627973757714e16f24c74c1e11f4026",
    "storm.silence": "1bd97343068b149b26b4f453a4329751b212d3061bab70cd68edb3dce2b5241d",
    "storm.sonic_probe": "2d45525e6b6b2bc8e715ba6f1e3457cac47a8b69cbe7e16777608140c8218c34",
    "storm.storm_shelter": "221ed5e152157971c0004103bfdf9f43f008e10014b2dbb09ded514a58dde5b0",
    "storm.vacuum_pocket": "745ca8c259dc607cbb6c1fb621ca0f002d61bbeba61324f46af0473f47b12d9c",
    "storm.voice_carry": "4b81afafe113ea59827d17c53c8064456fb059aa77ea338ddeaa8cf034a00de1",
    "storm.weather_turn": "ec85e7482efaf4b396809c048df34430859c55fccd7f547e65971e7d0ca8bf96",
    "storm.whisper": "b884e3bf3d71ab06923ffd8c6a6b813b1180e6062ba0a606d61e5c1b91821d5c",
    "storm.wind_compass": "9884596b5961c785f1daf88f4df0bbacf1de255dd2a35c3449d2cf3297850f06",
    "storm.wind_sail": "b247e5fe9536484f67359fdc8d76b929f3de5e1d84ebcfdfdc3fa833e0dc04fd",
    "storm.wind_wall": "49d9b51cfa8f321a0d250e0d92ae21449dd7f1fdf8680386247af318c057fbd4",
    "umbra.borrowed_eyes": "cc8a823edac10860e85f27c4a337a1c4999ed4484740b228f886455da238ff84",
    "umbra.city_of_phantoms": "14160873873ab316e1eeb42dc0238c050fea92c84d0ef3768c6f51bc1bc2e67e",
    "umbra.deep_veil": "79aab62a7b9ed8ece9f12ca2d8662830219b3694d3637abc1278b09da8e7fab8",
    "umbra.disguise_self": "e6de291cd98231a03604269200fe14047244c3fdd88d2e4e62f8c95b97da50c0",
    "umbra.dreamweave": "9f81a754232f821dc52be39f5e8e988285d3028b29166fd95fc8aa7e9718a886",
    "umbra.eclipse": "8b9559218cba26b3959c6dd24027827b799d39659ceab8aa39714925f7dd272a",
    "umbra.false_image": "9bdc5101e437b758f338db3b69dd5fd49a2b5032a8955309bf1ae21703b147bf",
    "umbra.false_trail": "a86a9244eaa4b9bc9de34be15c532e82ad5f4d7dde966f25a9a966a6175536ab",
    "umbra.hall_of_reflections": "cef80dbc6fa978e2a83dc70b04d57f18d2482bf0941cf216d950d1f66b6cb976",
    "umbra.invisibility": "e06c7e00686c32f7824728b534e21a0071199fc6acdb0fbed227bffaf216475a",
    "umbra.moving_mirage": "1ca199a5736e6e7aaeed84536fc4d26d2ca171f4cce4fab9140a6d8538b989ee",
    "umbra.night_without_stars": "440c073c33f0f6eebc5a8925630175b9d64cb9d0e5f5bd047385551dc4aab09f",
    "umbra.phantom_legion": "747c7f44391d8b099aa33e5b40ef4537bbb62565fa81feb9df5f6c34e0e11ee2",
    "umbra.revelation_of_shadows": "df23e4e5fbe8543764049ed4eb3165a1ff251913c6c388175d082a68b210e720",
    "umbra.shade": "fa3947c6cc543ce04a5aef7a7debcf4fa01593a07061e6455bf8bae36b698acd",
    "umbra.shade_mark": "1091822b129b53c9081d0d8ff76709dc7a27bf8a6a049d0dec082ee41e92ec5e",
    "umbra.shadow_screen": "96cf83e3328d26b18657cddd3ae615c6fbff19e3cf29ff80c490050dfa561a78",
    "umbra.terror_field": "43c3ce2b8f5d4320bf2927396f8a7dca48421e586041cecb3f6213154d42dec8",
    "umbra.unseen_sanctuary": "e7f91063baa5c56d2776fa25a7660f586689a43ad3e3e4d5ada050b944c79572",
    "verdance.ancient_ent": "ee3c94b5613f5729122533e855bf0c81867e1955dcd66720e306013dfda3e9e8",
    "verdance.animal_scout": "9a28ae06e1423f0606c6a278372735b8ddc3ab6eca9a2e3e1efab35c4a5df224",
    "verdance.beast_form": "fb1a633d0ff6704ef7469920c80007eace2eea67bd6e93277b2a083ea8726f42",
    "verdance.beast_rapport": "806c77a01b5a93a5151362c7afc66a5f184c654b83ca2f070e66501596bae613",
    "verdance.briar_maze": "35d3e40144247ed8e1e4b70c7ae18b2107dd4ab96afabb01ffc800639ffc6fb1",
    "verdance.calm_animal": "e4fe7e46fd5f5b22f11651c10debe93c2e43104690eb7f91550209191bd4c951",
    "verdance.entangling_grove": "abc06f40b7ff232326c64ec73e62aa13e507dab683b4a2474639b8b40a143cd9",
    "verdance.forest_awakening": "61be1e47a03a52c23e5d743d001190ffef63d644d80d4277722eade945ce6325",
    "verdance.graft": "e3155d98ba7e74078dd43c997903feba5475ce6a40927c39f7dfc1e099dc69cf",
    "verdance.great_metamorphosis": "07f1f80dea3e6c5284367b3f4cdf846b3f9e35f60a8e925b1c5ca623fd1b5060",
    "verdance.harvest_covenant": "a5493d88a19624cbdaafe07a0b8bb430a15a7f53fae3f749cf0cc79d50bc33b9",
    "verdance.herbal_insight": "d025386ac5d634defff6be23fe7fe989908ac7b3ae8a2aec0298e90c6ea0d2a2",
    "verdance.living_bridge": "e9be4373eb2606a1e7b2aa32f030f7d53dc9fd3f571a718b5e9c5ddbecce107f",
    "verdance.living_ladder": "472244e76eddafce08f022166b83c7f9655d406067317a8d41b7e3031e0173cc",
    "verdance.orchard_bloom": "a04090a0e0b0aa87bede767e88e4a827df27823e6c1a9d8f77681dd8d652291b",
    "verdance.pollen_screen": "6c3da7a4ab7e01748666b72aad18eee501a97fce8484932d080e5ce6ad225fc5",
    "verdance.pollinate": "cc040f5ea231b36cc76fb67198c797a6d7d4ded214d4c3500c3639a44404572c",
    "verdance.sprout": "c7b7088d9b0f952828ad7c3e1a4e48cc47d0ef328bf4fda89ad5288ec54633a1",
}


# --- the pinned program of a row ----------------------------------------------------------------------------------------

UNITS = {"m": 60, "min": 60, "h": 3600, "hour": 3600, "hours": 3600, "d": DAY, "days": DAY}


def span(text):
    """Seconds in an authored time ("10m", "ritual 10 min", "up to 1 hour"); 0 for an instant or a single action."""
    found = re.search(r"(\d+)\s*(min|hours|hour|days|m|h|d)\b", text)
    return int(found[1]) * UNITS[found[2]] if found else 0


def scoped(channel):
    return channel[6:] if channel and channel.startswith("check:") else None


def program(ref, entry):
    """The reviewed program of one scene spell, or None. Everything but its numbers follows from the pinned row."""
    spec = WORKS.get(ref["id"])
    if not spec or ref["version"] != 1:
        return None
    from .catalogue_map import row_digest
    row = entry["authored"]
    require(row_digest(row) == PINS[ref["id"]], "source revision needs mapping review")
    asked = [x.strip() for x in row["requirements"].split(",")]
    ritual = span(row["casting_time"]) if "ritual" in row["casting_time"] else 0
    site = ["prepared site", "appropriate materials"] if SITE in asked else []
    attested = site + [x for x in asked if ritual and x not in SPELLCRAFT + (SITE,)]
    fx = lambda seconds: dict(op="scene", count=0, sides=6, flat=0, spi=False, seconds=seconds, channel=spec["act"])
    lasts = spec.get("seconds", span(row["duration"]) or 6 * spec.get("rounds", 0))
    out = dict(resolve="automatic", range_m=row["range_m"], requirements=[x for x in asked if x not in attested + [SITE]] + [CONFIRMED],
               effect=fx(lasts), level=0, stages={})
    if ritual: out["ritual"] = dict(seconds=ritual, attested=attested)
    if scoped(spec.get("channel")): out["scopes"] = {scoped(spec["channel"]): spec["scope"]}
    if "restraint" in spec: out["restraint"] = spec["restraint"]
    for level, (stage, delta) in enumerate((("refined", spec["R"]), ("mastered", spec["M"])), 1):
        change = dict(level=level)
        if "range_m" in delta: change["range_m"] = delta["range_m"]
        if "ritual" in delta: change["ritual"] = dict(seconds=delta["ritual"], attested=attested)
        if "seconds" in delta: change["effect"] = fx(delta["seconds"])
        out["stages"][stage] = change
    return out


def resolve(spec, level, spi):
    """Every number of the working at this mastery and SPI."""
    skip = {"act", "R", "M", "scope", "restraint", "extras", "seconds", "range_m", "ritual"}
    fix = lambda v: v.at(spi) if isinstance(v, (U, V)) else v
    out = {name: fix(v) for name, v in spec.items() if name not in skip}
    for delta in (spec["R"], spec["M"])[:level]:
        for name, v in delta.items():
            if name in skip: continue
            if isinstance(v, str) and v[0] in "+*" and v[1:].isdigit():
                out[name] = out[name] + int(v[1:]) if v[0] == "+" else out[name] * int(v[1:])
            else: out[name] = fix(v)
    return out


def shown(t):
    """What a place feature or a result carries: the numbers, not the engine's own routing."""
    return {name: v for name, v in t.items() if name not in ("on", "channel", "power", "subject", "hp", "dr", "sections", "hit", "defense", "skill", "aid")}


# --- casting ------------------------------------------------------------------------------------------------------------

WILLING = "targets: [{target, willing: true}], up to %d"
ONE = "target, willing: true"
ASK = {"act_animal": ONE + " (an ordinary animal)", "act_other": ONE, "wall": "at, length_m (up to %s)", "raise": "at, length_m (up to %s), material",
       "blink": "at, metres (up to %s); a master may add reaction: true", "gateway": "at, to (place id), distance_km (up to %s), with an anchor point at both ends",
       "teleport": "destination (place id), distance_km (up to %s), verified: anchor or personal; a master may add passenger: {target, willing: true}",
       "guardian": "at", "probe": "effect (its id), concealed: true or false", "store": "container (lot), lots: [lots carried]",
       "matrix": "focus (lot), spell, requirements (that spell's)", "relay": ONE + ", focus (the bearer's lot), spell, requirements (that ward's)",
       "aid": "project (your working project)", "sharpen": "lots: [blades], up to %s", "stasis": ONE, "beast": "form (an ordinary animal's entry)",
       "adapt": ONE + ", adaptations: [aquatic, winged, night_eyed], up to %s", "purify": ONE + ", conditions: [{name}], up to %s",
       "regenerate": ONE + ", injuries: [ids], up to %s", "respite": ONE + ", injury_id",
       "lift": "at, binding: {effect} or {name, tier, opposition}, and the creature as target, willing: true", "sway": "target, optional cover",
       "field": "at, exposed: [{target, basis, optional cover}]"}


def ask(key, level):
    """The scene terms this spell needs at this mastery, in the words the DM uses to declare them."""
    spec, t = WORKS[key], resolve(WORKS[key], level, 0)
    act, on = spec["act"], t["on"]
    more = f"; also: [up to {t['count'] - 1} more subjects]" if t.get("count", 1) > 1 else ""
    if act == "held" and on == "willing": text = WILLING % t.get("count", 1)
    elif act == "held" and on in ("animal", "other"): text = ASK["act_" + on]
    elif act == "held" and on == "self" and "subject" not in t: text = "nothing: {}"
    elif act in ("now", "held", "fixed"):
        text = "at (what or where)" + more + ("; optional features: [recorded structures]" if t.get("on_structure") else "")
        if act == "now" and on in ("willing", "any"): text += "; optional " + ONE
    else:
        text = ASK[act]
        if act == "wall" and "length_m" not in t: return "scene {at}"
        if "%" in text: text %= t.get("length_m", t.get("metres", t.get("reach_km", t.get("count"))))
        if t.get("excludes"): text += f", optional spared: [up to {t['excludes']} creatures]"
    return "scene {" + text + "}"


class Prepaid(dict):
    """A cast whose mana was paid when it was stored (Spell Matrix)."""


class Scroll(Prepaid):
    """A cast read from a scroll: the Learned spell with the potency its maker had, whoever reads it."""


POTENCY = ("INT", "SPI", "prof", "affinity")


def potency(plan):
    return dict(INT=plan["stat"]["INT"], SPI=plan["stat"]["SPI"], prof=plan["prof"], affinity=int(plan["affinity"]))


def scroll_plan(db, a, reader, ref, entry, ritual):
    from .catalogue_map import spell_program
    p, made = spell_program(ref, entry), a.maker
    require(p and bool(p.get("ritual")) == ritual, "this scroll is not read that way")
    require(set(a["requirements"]) == set(p["requirements"]) and integer(a["distance_m"]) <= p["range_m"], "unconfirmed casting conditions or target out of range")
    if {"somatic", "verbal", "focus"} & set(p["requirements"]): require(not shaped(db, a["actor"]), "this animal form has neither voice nor hands to cast with")
    return dict(p, accuracy=0, penetration=p.get("penetration", 0), cost=0, stored=True, level=p.get("level", 0), prof=made["prof"], affinity=bool(made["affinity"]),
                stat=dict(c.derived(db, reader)["effective"], INT=made["INT"], SPI=made["SPI"]))


def read_scroll(db, ident, imprint, spell, a, rolls):
    """Release a scroll's spell once. A ritual spell still takes its authored time; any other is one action."""
    from . import atlas
    from .catalogue_map import spell_program
    inner = a["cast"]
    require(isinstance(inner, dict) and not {"op", "actor", "spell", "public", "vitality", "overcast", "overcast_control", "modification", "proposal", "reservoirs",
                                             "alternative", "counter"} & set(inner), "a scroll is read as it was written")
    ref = dict(id=spell, version=1)
    ritual = spell_program(ref, c.record(db, ref, {"spell"})).get("ritual")
    if ritual:
        require(sorted(a.get("attested", [])) == sorted(ritual["attested"]), "attest the ritual's site and material prerequisites")
        _, elapsed = e.timed_activity(db, ident, c.load(db, ident), ritual["seconds"], a.get("safe", False))
        require(elapsed == ritual["seconds"], "reading interrupted before completion")
    else: require("attested" not in a and "safe" not in a, "this scroll takes one action")
    action = Scroll(inner, op="cast", actor=ident, spell=ref, public=True, vitality=False)
    action.maker = imprint
    atlas.check_action(db, action)
    return e.cast(db, action, rolls, bool(ritual))


def cast(db, a, rolls, ritual):
    fields(a, ("op", "actor", "spell", "distance_m", "requirements", "vitality", "public", "scene"), ("reservoirs", "dismiss", "counter"))
    ident, ref, scene = a["actor"], a["spell"], a["scene"]
    require(isinstance(scene, dict), "declare the scene")
    caster = c.load(db, ident)
    e.living(caster, True)
    entry = c.record(db, ref, {"spell"})
    plan = e.spell_plan(db, a, caster, ref, entry, ritual)
    require(ref["id"] in WORKS and plan["effect"]["op"] == "scene", "this spell needs no scene")
    spec, spi = WORKS[ref["id"]], plan["stat"]["SPI"]
    x = SimpleNamespace(db=db, a=a, scene=scene, ident=ident, caster=caster, ref=ref, entry=entry, plan=plan, spec=spec, spi=spi,
                        level=plan["level"], t=resolve(spec, plan["level"], spi), secs=plan["effect"]["seconds"], rolls=rolls,
                        name=ref["id"].split(".")[1], people={ident: caster}, after=[], extra=0, conc=bool(entry["concentration"]),
                        standing=plan["stat"]["INT"] + plan["prof"] + 2 * plan["affinity"], reaction=False, action=not ritual)
    countering = None
    if "counter" in a:
        from .antimagic import prepare_counter
        countering = prepare_counter(db, a["counter"], ident, entry, plan)
    if x.conc:
        active = e.maintained(db, ident)
        capacity = 1 + c.perk_bonuses(db, caster["perks"]).get("extra_concentration", 0)
        require(len(active) < min(3, capacity) or a.get("dismiss") in active, "choose concentration to dismiss")
    if "dismiss" in a:
        require(a["dismiss"] in e.maintained(db, ident), "cannot dismiss another caster's effect")
    finish = ACTS[spec["act"]](x)          # everything about the scene is settled before the action, payment or dice
    if x.action: e.consume_turn(db, ident, x.reaction)
    if "dismiss" in a: e.stop_effect(db, a["dismiss"])
    payment = e.pay(db, ident, caster, plan["cost"] + x.extra, boolean(a["vitality"]), a.get("reservoirs", []))
    require(not x.conc or caster["resources"]["hp"] > 0, "a sacrifice this deep cannot be followed by concentration")
    caster["rest_until"] = None
    if countering:
        from .antimagic import resolve_counter
        countered = resolve_counter(db, countering, plan, rolls)
        if countered["succeeded"]:
            e.save(db, ident, caster)
            return {"applied": False, "payment": payment, "countered": countered}
    row = entry["authored"]
    out = dict(applied=True, payment=payment, effect=[row["effect"], row["refined"], row["mastered"]][:x.level + 1], limits=row["limitations"],
               **{n: v for n, v in shown(x.t).items() if v is not None and v is not False})
    if x.secs: out["seconds"] = x.secs
    out.update(finish() or {})
    for who, actor in x.people.items():
        if who == ident:
            actor["carried_g"] = eq.mass(db, actor)
            c.clamp(db, actor, ident)
        e.save(db, who, actor)
    for step in x.after: out.update(step() or {})
    return out


def person(x, who, *, dead=False):
    """Another creature in the scene: really here, and alive unless the working takes the dead."""
    from .atlas import colocated
    who = identifier(who)
    require(colocated(x.db, [x.ident, who]), "that creature is not present")
    if who not in x.people: x.people[who] = c.load(x.db, who)
    if not dead: e.living(x.people[who])
    return who, x.people[who]


def willing(x, listed, most):
    """The named willing creatures, the caster included where they choose."""
    require(isinstance(listed, list) and 1 <= len(listed) <= most, f"name from one to {most} willing creatures")
    out = []
    for t in listed:
        fields(t, ("target", "willing"))
        require(t["willing"] is True, "each creature must be willing")
        out.append(person(x, t["target"])[0])
    require(len(set(out)) == len(out), "name each creature once")
    return out


def put(x, target, channel, power=0, *, key=None, note=None, seconds=None, conc=None, place=False):
    """One effect row with its own expiry and the pinned opposition of this magic."""
    from .antimagic import pin_basis
    key = key or uuid.uuid4().hex
    x.db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",
                 (key, k.state(x.db)["seconds"] + (seconds or x.secs), "Private effect expires" + (": " + note if note else "")))
    x.db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
                 (key, x.ident, target, x.ref["id"], x.ref["version"], channel, power, int(x.conc if conc is None else conc), key))
    if ":" not in key: pin_basis(x.db, key, x.entry, x.plan)
    return key


def enclose(x, key, at, terms, hp=None, dr=0, subject=None, owner=None):
    from .features import PER_PLACE, _insert, where
    place = where(x.db, x.ident)
    require(x.db.execute("select count(*) from feature where place=? and kind='enclosure'", (place,)).fetchone()[0] < PER_PLACE,
            "too many workings at this place")
    ident = key or uuid.uuid4().hex
    _insert(x.db, ident, "enclosure", "spell", x.ref, x.ident, place, at, hp, dr, terms, subject_feature=subject, effect=key)
    return ident


def strength(x):
    p = x.t.get("power", 0)
    return 10 + x.standing if p == "caster" else p


def replace(x, target, note=None):
    """A recast by the same caster on the same subject replaces the earlier working."""
    for key, prompt in x.db.execute("select e.id,s.prompt from effect e join scheduled s on s.id=e.expiry where e.caster=? and e.target=? and e.spell=? "
                                    "and instr(e.id,':')=0", (x.ident, target, x.ref["id"])).fetchall():
        if note is None or prompt.endswith(": " + note): e.stop_effect(x.db, key)


def place_terms(x, **more):
    out = dict(shown(x.t), level=x.level, spi=x.spi, **more)
    if "dc" in out: out["dc"] = 10 + x.standing
    return out


def labels(x):
    """The subject, and any others this mastery allows in the same cast."""
    names = [label(x.scene["at"], 120)] + [label(n, 120) for n in x.scene.get("also", [])]
    require(len(names) <= x.t.get("count", 1) and len(set(names)) == len(names), "more subjects than this mastery allows")
    return names


# --- one function per act: it settles the scene and returns what happens once the cast is paid ----------------------------

def act_now(x):
    on = x.t["on"]
    fields(x.scene, ("at",), ("also",) if "count" in x.t else ("target", "willing") if on in ("willing", "any") else ())
    names = labels(x)
    x.reaction = bool(x.t.get("reaction"))
    if "target" in x.scene:
        require(x.scene.get("willing") is True, "the creature must be willing")
        person(x, x.scene["target"])
    return lambda: dict(affected=names)


def act_held(x):
    on, note = x.t["on"], None
    if on == "willing":
        fields(x.scene, ("targets",))
        people = willing(x, x.scene["targets"], x.t.get("count", 1))
    elif on in ("animal", "other"):
        fields(x.scene, ("target", "willing"))
        require(x.scene["willing"] is True and x.scene["target"] != x.ident, "name another willing creature")
        who, other = person(x, x.scene["target"])
        if on == "animal":
            from .creatures import animal_eligible
            animal_eligible(x.db, other, True)
        note, people = who, [x.ident]
    elif on == "self" and "subject" not in x.t:
        fields(x.scene, ())
        people = [x.ident]
    else:
        fields(x.scene, ("at",), ("also",) if "count" in x.t else ())
        note, people = "; ".join(labels(x)), [x.ident]
    channel = x.t.get("channel") or "work:" + x.name

    def finish():
        for who in people: replace(x, who, note)
        key = put(x, people[0], channel, strength(x), note=note)
        for n, who in enumerate(people[1:], 1): put(x, who, channel, strength(x), key=f"{key}:{n}", conc=False)
        return dict(effect_id=key, on=people, **({"subject": note} if note else {}))
    return finish


def act_fixed(x):
    from .features import structure
    several = "count" in x.t
    fields(x.scene, ("at",), (("also",) if several else ()) + (("features",) if x.t.get("on_structure") else ()))
    names, subjects = labels(x), x.scene.get("features", [])
    require(isinstance(subjects, list) and len(subjects) in (0, len(names)), "one recorded structure for each subject, or none")
    for f in subjects: structure(x.db, x.ident, f)
    channel = x.t.get("channel") or "place:" + x.name

    def finish():
        for name in names:
            from .features import where
            for (old,) in x.db.execute("select effect from feature where place=? and owner=? and source=? and label=? and effect is not null and instr(id,':')=0",
                                       (where(x.db, x.ident), x.ident, x.ref["id"], name)).fetchall(): e.stop_effect(x.db, old)
        main = None
        for n, name in enumerate(names):
            key = put(x, x.ident, channel, strength(x), key=f"{main}:{n}" if main else None, note=name, conc=None if n == 0 else False)
            enclose(x, key, name, place_terms(x), subject=subjects[n] if subjects else None)
            main = main or key
        return dict(effect_id=main, **({"dc": 10 + x.standing} if "dc" in x.t else {}))
    return finish


def act_wall(x):
    t = x.t
    fields(x.scene, ("at",) + (("length_m",) if "length_m" in t else ()), ())
    at = label(x.scene["at"], 120)
    count = t["sections"] if "sections" in t else -(-integer(x.scene["length_m"], 1, t["length_m"]) // 2)

    def finish():
        key = put(x, x.ident, "place:" + x.name, 0, note=at)
        enclose(x, key, at, place_terms(x))
        parts = [enclose(x, None, f"{at} · section {n}", dict(section=n), t["hp"], t["dr"], key) for n in range(1, count + 1)]
        return dict(effect_id=key, sections=parts, section_hp=t["hp"], section_dr=t["dr"])
    return finish


def act_raise(x):
    """Stone Wall: the earth stays where it was raised, as ordinary structures."""
    from .features import introduce, where
    from .atlas import fixed_place
    fields(x.scene, ("at", "length_m", "material"))
    at, material = label(x.scene["at"], 100), label(x.scene["material"], 60)
    count = -(-integer(x.scene["length_m"], 1, x.t["length_m"]) // 2)
    require(fixed_place(x.db, x.ident), "raise the wall at a fixed place")
    place = where(x.db, x.ident)
    return lambda: dict(sections=[introduce(x.db, dict(op="introduce_object", place=place, label=f"{at} · section {n}", object="surface", material=material,
                                                       public=False, hp=x.t["hp"], dr=x.t["dr"]))["feature"] for n in range(1, count + 1)],
                        section_hp=x.t["hp"], section_dr=x.t["dr"])


def act_blink(x):
    fields(x.scene, ("at", "metres"), ("reaction",))
    label(x.scene["at"], 120)
    moved = integer(x.scene["metres"], 1, x.t["metres"])
    x.reaction = boolean(x.scene.get("reaction", False))
    require(not x.reaction or x.t.get("reaction"), "only a master blinks as a reaction")
    return lambda: dict(moved_m=moved, provokes=False)


def act_teleport(x):
    from . import atlas
    fields(x.scene, ("destination", "distance_km", "verified"), ("passenger",))
    to = identifier(x.scene["destination"])
    integer(x.scene["distance_km"], 0, x.t["reach_km"])
    require(x.scene["verified"] in ("anchor", "personal"), "arrive at an anchor or a place personally verified")
    if x.scene["verified"] == "anchor":
        require(x.db.execute("select 1 from feature where place=? and source='arcane.anchor_point'", (to,)).fetchone(), "no spatial anchor stands there")
    else: require(atlas.known(x.db, x.ident, to), "the destination is not known to the caster")
    require(atlas.fixed_place(x.db, x.ident) and to != x.caster["place"]["id"] and atlas.accessible(x.db, to), "that destination is not open")
    people = [x.ident] + (willing(x, [x.scene["passenger"]], x.t["passengers"]) if "passenger" in x.scene else [])
    require(len(set(people)) == len(people), "name another creature")
    for who in people: require(not e.movement_held(x.db, who), "release the hold first")
    x.after.append(lambda: [atlas.locate(x.db, who, to) for who in people] and dict(arrived=people))
    return lambda: {}


def act_gateway(x):
    from . import atlas
    from .features import where
    fields(x.scene, ("at", "to", "distance_km"))
    at, to, here = label(x.scene["at"], 120), identifier(x.scene["to"]), where(x.db, x.ident)
    integer(x.scene["distance_km"], 0, x.t["reach_km"])
    require(to != here and atlas.accessible(x.db, to), "that destination is not open")
    for spot in (here, to):
        require(x.db.execute("select 1 from feature where place=? and source='arcane.anchor_point'", (spot,)).fetchone(), "both ends need a prepared anchor")

    def finish():
        key = put(x, x.ident, "place:gateway", 0, note=at)
        enclose(x, key, at, place_terms(x, to=to))
        return dict(effect_id=key)
    return finish


def act_guardian(x):
    fields(x.scene, ("at",))
    at = label(x.scene["at"], 120)

    def finish():
        replace(x, x.ident)                        # one active guardian for each caster
        key = put(x, x.ident, "place:" + x.name, 0, note=at)
        enclose(x, key, at, place_terms(x), x.t["hp"], x.t["dr"])
        return dict(effect_id=key, hp=x.t["hp"], dr=x.t["dr"])
    return finish


def act_probe(x):
    from . import antimagic
    fields(x.scene, ("effect", "concealed"))
    magic = x.db.execute("select * from effect where id=?", (label(x.scene["effect"]),)).fetchone()
    require(magic, "unknown active effect")
    antimagic.anchored(x.db, x.ident, magic)
    basis = x.db.execute("select * from effect_basis where effect=?", (magic["id"],)).fetchone()
    require(basis, "this magic has no pinned structure to analyze")
    hidden = boolean(x.scene["concealed"])

    def finish():
        key = put(x, x.ident, "work:arcane_probe")
        test = antimagic.contest(x.rolls, "Arcane probe", x.standing, sum(basis[n] for n in ("attribute", "proficiency", "affinity", "modifier"))) if hidden else None
        if test and not test["succeeded"]: return dict(effect_id=key, revealed=False, opposition=test)
        found = dict(tier=basis["tier"], currents=json.loads(basis["currents"]))
        if x.t.get("reveals_upkeep"): found["upkeep"] = "concentration" if magic["concentration"] else "set duration"
        return dict(effect_id=key, revealed=found, **({"opposition": test} if test else {}))
    return finish


def lifted(x, lots, limit):
    """Whole lots that can go into a temporary space: loose, not worn or held in use, holding nothing."""
    require(isinstance(lots, list) and lots and len(set(lots)) == len(lots), "name whole lots")
    out, grams = [], 0
    for name in lots:
        line = eq.lot(x.caster, identifier(name))
        require(eq.where(line) in eq.ON_BODY and eq.where(line) not in eq.WORN, "that lot is not at hand")
        require(not any(eq.where(g) == "inside/" + name for g in x.caster["gear"]) and "energy" not in line, "no container with contents and no other magical storage")
        out.append(line)
        grams += c.record(x.db, line["entry"], c.GEAR)["mass_g"] * qty.amount(line)
    require(grams <= limit * qty.SCALE, "more than the space can hold")
    return out


def act_store(x):
    fields(x.scene, ("container", "lots"))
    box = eq.lot(x.caster, identifier(x.scene["container"]))
    require(eq.where(box) in eq.ON_BODY and x.scene["container"] not in x.scene["lots"], "touch the prepared container")
    lines = lifted(x, x.scene["lots"], x.t["mass_g"]) if x.scene["lots"] else []

    def finish():
        key = put(x, x.ident, "store:" + x.scene["container"], x.t["mass_g"], note=x.scene["container"])
        for line in lines: line["location"] = "ground/" + key
        return dict(effect_id=key, stored=x.scene["lots"])
    return finish


def act_matrix(x):
    """One known Tier I spell (Tier II when mastered), paid for now and released once."""
    fields(x.scene, ("focus", "spell", "requirements"))
    lot, ref = identifier(x.scene["focus"]), x.scene["spell"]
    line = eq.lot(x.caster, lot)
    require(eq.where(line) in eq.ON_BODY and k.lookup(x.db, line["entry"]["id"], line["entry"]["version"])["kind"] == "focus", "touch a prepared focus")
    entry = c.record(x.db, ref, {"spell"})
    plan = e.spell_plan(x.db, dict(requirements=x.scene["requirements"], distance_m=0), x.caster, ref, entry)
    require(1 <= entry["tier"] <= x.t["tier"] and not plan.get("reaction") and ref["id"] != x.ref["id"], "that spell cannot be stored")
    x.extra = plan["cost"]
    require(not x.db.execute("select 1 from effect where target=? and channel like 'matrix:%' and substr(channel,?)=?", (x.ident, -len(lot) - 1, ":" + lot)).fetchone(),
            "this focus already holds a spell")
    return lambda: dict(effect_id=put(x, x.ident, f"matrix:{ref['id']}:{lot}", plan["cost"], note=entry["authored"]["name"] if "authored" in entry else ref["id"]),
                        stored=ref, stored_mp=plan["cost"])


def act_relay(x):
    """A Radiance ward paid for now, waiting on a willing creature's focus for one reaction."""
    fields(x.scene, ("target", "willing", "focus", "spell", "requirements"))
    require(x.scene["willing"] is True, "the bearer must be willing")
    who, other = person(x, x.scene["target"])
    lot, ref = identifier(x.scene["focus"]), x.scene["spell"]
    line = eq.lot(other, lot)
    require(eq.where(line) in eq.ON_BODY and k.lookup(x.db, line["entry"]["id"], line["entry"]["version"])["kind"] == "focus", "the bearer must carry the prepared focus")
    entry = c.record(x.db, ref, {"spell"})
    plan = e.spell_plan(x.db, dict(requirements=x.scene["requirements"], distance_m=0), x.caster, ref, entry)
    require(entry["currents"] == ["Radiance"] and 1 <= entry["tier"] <= x.t["tier"] and plan.get("reaction") and plan["effect"]["op"] in ("absorb", "defense"),
            "store one Radiance ward")
    require(not x.db.execute("select 1 from effect where target=? and channel like 'relay:%'", (who,)).fetchone(), "this bearer already holds a ward")
    x.extra = plan["cost"]
    return lambda: dict(effect_id=put(x, who, f"relay:{ref['id']}:{lot}", plan["cost"]), stored=ref, stored_mp=plan["cost"])


def act_aid(x):
    """Heat treatment or a cut crystal: the linked bonus goes to one working project's completion check."""
    from .professions import recipe
    fields(x.scene, ("project",))
    project = x.caster.get("projects", {}).get(identifier(x.scene["project"]))
    require(project and project["status"] == "working" and "tempered" not in project, "name one working project")
    data = recipe(x.db, project["recipe"])
    require(data["production"]["type"] == "craft" and project["batch"] == 1 and x.t["skill"] in (None, data["skill"]), "this working does not aid that craft")
    if "mass_g" in x.t:
        require(sum(c.record(x.db, o["entry"], c.GEAR)["mass_g"] for o in data["outputs"]) <= x.t["mass_g"], "the workpiece is too heavy")

    def finish():
        project["tempered"] = x.t["aid"]
        return dict(linked_bonus=x.t["aid"])
    return finish


def act_sharpen(x):
    fields(x.scene, ("lots",))
    lots = x.scene["lots"]
    require(isinstance(lots, list) and 1 <= len(lots) <= x.t["count"] and len(set(lots)) == len(lots), "more blades than this mastery allows")
    for name in lots:
        line = eq.lot(x.caster, identifier(name))
        data = k.lookup(x.db, line["entry"]["id"], line["entry"]["version"])
        require(data["kind"] == "weapon" and data["data"]["damage_type"] == "slashing" and eq.where(line) in eq.ON_BODY and qty.amount(line) == qty.SCALE
                and not line.get("enchants"), "touch one ordinary blade")

    def finish():
        for name in lots:
            for (old,) in x.db.execute("select id from effect where target=? and channel=?", (x.ident, "edge:" + name)).fetchall(): e.stop_effect(x.db, old)
        return dict(effects=[put(x, x.ident, "edge:" + name, 1, note=name) for name in lots])
    return finish


def act_stasis(x):
    from .enchanting import stasis_ready
    fields(x.scene, ("target", "willing"))
    require(x.scene["willing"] is True and x.scene["target"] != x.ident, "name another willing creature")
    who, other = person(x, x.scene["target"])
    from .creatures import biological
    biological(x.db, other, "this spell")
    stasis_ready(x.db, who, other)
    return lambda: dict(effect_id=put(x, who, "state:stasis", 1))


def act_beast(x):
    """The movement and senses of a known ordinary animal; mind, HP and attributes stay the caster's own."""
    from . import creatures
    fields(x.scene, ("form",))
    ref = x.scene["form"]
    review = creatures.ANIMAL_ELIGIBILITY.get(ref.get("id")) if isinstance(ref, dict) else None
    require(review and review[0] == "ordinary", "choose a known ordinary animal")
    prog = creatures.program(ref, creatures.source(x.db, ref))
    require("creature" not in x.caster, "a creature keeps its own body")

    def finish():
        for (old,) in x.db.execute("select id from effect where target=? and (channel like 'form:%' or channel like 'form_paused:%')", (x.ident,)).fetchall(): e.stop_effect(x.db, old)
        key = put(x, x.ident, "form:" + ref["id"], x.t["returns"])
        shape(x.db, key)
        return dict(effect_id=key, modes={m: v["speed"] for m, v in prog["modes"].items()})
    return finish


def timer(db, key, due):
    """The expiry of one part of a working; a part that ended and returns takes its old timer up again."""
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,'Private effect expires',0,0) "
               "on conflict(id) do update set due=excluded.due,resolved=0", (key, due))


def shape(db, key):
    """The animal's speeds, as the movement bonus, burden or flight the engine already understands."""
    from . import creatures
    row = db.execute("select e.*,s.due from effect e join scheduled s on s.id=e.expiry where e.id=?", (key,)).fetchone()
    ref = dict(id=row["channel"].split(":", 1)[1], version=1)
    modes = creatures.program(ref, creatures.source(db, ref))["modes"]
    on_foot = max([v["speed"] for m, v in modes.items() if m not in ("flight", "swim")], default=1)
    gains = [("stride", "stride:ordinary", on_foot - 10), ("burden", "burden", 10 - on_foot), ("flight", "state:flight", modes.get("flight", {}).get("speed", 0))]
    for tail, channel, power in gains:
        if power > 0:
            timer(db, f"{key}:{tail}", row["due"])
            db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)", (f"{key}:{tail}", row["caster"], row["target"], row["spell"], row["version"], channel, power, 0, f"{key}:{tail}"))


ADAPTATIONS = {"aquatic": ("state:water_breathing", 1), "winged": ("state:flight", 10), "night_eyed": ("state:dark_sight", 30)}


def act_adapt(x):
    fields(x.scene, ("target", "willing", "adaptations"))
    require(x.scene["willing"] is True, "the creature must be willing")
    who, other = person(x, x.scene["target"])
    from .creatures import biological
    biological(x.db, other, "this spell")
    chosen = x.scene["adaptations"]
    require(isinstance(chosen, list) and 1 <= len(chosen) <= x.t["count"] and len(set(chosen)) == len(chosen) and set(chosen) <= ADAPTATIONS.keys(),
            "choose from: " + ", ".join(ADAPTATIONS))

    def finish():
        replace(x, who)
        key = put(x, who, "work:great_metamorphosis")
        for name in chosen: put(x, who, *ADAPTATIONS[name], key=f"{key}:{name}", conc=False)
        return dict(effect_id=key, adaptations=chosen)
    return finish


def act_purify(x):
    fields(x.scene, ("target", "willing", "conditions"))
    require(x.scene["willing"] is True, "the patient must be willing")
    who, other = person(x, x.scene["target"])
    from .creatures import biological
    biological(x.db, other, "this spell")
    listed = x.scene["conditions"]
    require(isinstance(listed, list) and 1 <= len(listed) <= x.t["count"], "more conditions than this mastery allows")
    for d in listed:
        fields(d, ("name",), ("venom", "effect"))
        label(d["name"], 120)
        require(not {"venom", "effect"} <= d.keys(), "one record for each condition")
        require("venom" not in d or any(v["id"] == d["venom"] for v in other.get("delayed", [])), "that venom is not in this body")
        require("effect" not in d or x.db.execute("select 1 from effect where id=? and target=? and spell like 'creature.%'", (label(d["effect"]), who)).fetchone(),
                "that toxin is not on this body")

    def finish():
        for d in listed:
            if "venom" in d:
                other["delayed"] = [v for v in other["delayed"] if v["id"] != d["venom"]]
                if not other["delayed"]: del other["delayed"]
                x.db.execute("update scheduled set resolved=1 where id=?", ("venom/" + d["venom"],))
            if "effect" in d: e.stop_effect(x.db, d["effect"])
        return dict(removed=[d["name"] for d in listed])
    return finish


def act_regenerate(x):
    from .creatures import biological
    from .professions import mended
    fields(x.scene, ("target", "willing", "injuries"))
    require(x.scene["willing"] is True, "the patient must be willing")
    who, other = person(x, x.scene["target"])
    biological(x.db, other, "this spell")
    names = x.scene["injuries"]
    have = {i["id"] for i in other.get("injuries", []) if i["type"] == "catastrophic"}
    require(isinstance(names, list) and 1 <= len(names) <= x.t["count"] and len(set(names)) == len(names) and set(names) <= have, "name the lost or destroyed structure")

    def finish():
        for name in names: mended(other, name)
        raw = max(0, x.rolls.dice("Regeneration", x.t["dice"], x.t["sides"], x.spi))
        return dict(reconstructed=names, healed=e.restore(x.db, who, other, {"op": "heal"}, raw, False))
    return finish


def act_respite(x):
    fields(x.scene, ("target", "willing", "injury_id"))
    require(x.scene["willing"] is True, "the patient must be willing")
    who, other = person(x, x.scene["target"])
    require(any(i["id"] == x.scene["injury_id"] and i["type"] != "catastrophic" for i in other.get("injuries", [])), "name one injury that is not catastrophic")

    def finish():
        replace(x, who, x.scene["injury_id"])
        return dict(effect_id=put(x, who, "work:respite", note=x.scene["injury_id"]), penalties_suppressed_for=x.scene["injury_id"])
    return finish


def act_lift(x):
    """Unbinding and Sever Malediction: this caster's magic against one identified binding, once until something changes."""
    from . import antimagic
    fields(x.scene, ("at", "binding"), ("target", "willing", "circumstance"))
    label(x.scene["at"], 120)
    if x.t["on"] == "willing" or "target" in x.scene:
        require(x.scene.get("willing") is True, "the creature must be willing")
        who, _ = person(x, x.scene.get("target"))
    else: who = None
    b, tried = x.scene["binding"], 0
    if "effect" in b:                                 # magic the engine holds: its own pinned terms
        fields(b, ("effect",))
        row = x.db.execute("select * from effect where id=?", (label(b["effect"]),)).fetchone()
        basis = x.db.execute("select * from effect_basis where effect=?", (b["effect"].partition(":")[0],)).fetchone()
        require(row and basis and row["target"] == who and row["caster"] != who and row["channel"].startswith("condition:"), "that is no hostile binding or fear on this creature")
        tier, against = basis["tier"], sum(basis[n] for n in ("attribute", "proficiency", "affinity", "modifier"))
        tried = x.db.execute("select count(*) from dispel_attempt where dispeller=? and effect=?", (x.ident, row["id"])).fetchone()[0]
    else:                                             # a curse of the fiction: the DM states its tier and strength
        fields(b, ("name", "tier", "opposition"))
        label(b["name"], 120)
        tier, against, row = integer(b["tier"], 0, 5), integer(b["opposition"], 0, 30), None
    require(tier <= x.t["tier"], "beyond this spell's reach")
    require(integer(x.scene.get("circumstance", 0), 0, 1000) == tried, "already attempted: a new attempt needs a DM-recorded change of circumstances")

    def finish():
        test = antimagic.contest(x.rolls, "Lift the binding", x.standing + x.t["bonus"], against)
        if row:
            if test["succeeded"]: e.stop_effect(x.db, row["id"])
            x.db.execute("insert into dispel_attempt values(?,?,?,?)", (x.ident, row["id"], tried, "removed" if test["succeeded"] else "resisted"))
        return dict(applied=test["succeeded"], opposition=test)
    return finish


def act_sway(x):
    """Rebuke and Calm Animal: one spell attack against magical resistance."""
    fields(x.scene, ("target",), ("cover",))
    who, other = person(x, x.scene["target"])
    require(who != x.ident, "name another creature")
    if x.t["on"] == "undead": require(eq.weapon_target_family(x.db, other) == "undead", "only the supernatural undead are rebuked")
    else:
        from .creatures import animal_eligible
        animal_eligible(x.db, other, True)
    z = dict(standing=x.standing + eq.focus_bonus(x.db, x.caster, "spell_attack", x.entry["currents"]), defense="magical")

    def finish():
        e.reveal(x.db, x.ident)
        roll = attack(x.db, x.ident, x.caster, z, who, other, x.scene.get("cover", "none"), x.rolls)
        if not roll["hit"]: return dict(applied=False)
        replace(x, who)
        rounds, battle = x.t.get("rounds"), x.db.execute("select 1 from battle").fetchone()
        return dict(effect_id=put(x, who, "work:" + x.name + (":round" if rounds else ""), seconds=6 * (rounds + 1) if rounds and battle else x.secs))
    return finish


# --- fields: ground that affects each creature once per casting ------------------------------------------------------------

def attack(db, ident, caster, z, who, other, cover, rolls):
    physical = z["defense"] == "physical"
    dc = c.derived(db, other)["physical_defense" if physical else "magical_resistance"] + e.protection(db, who, "defense" if physical else "resistance") + e.COVER[cover]
    if z.get("hit") == "condition:terror":
        from .creatures import fear_guard
        dc += fear_guard(other)
    pain, dreaded = e.afflictions(db, ident)
    return rolls.check("Spell attack", "INT", 0, 0, z["standing"] - pain, dc, "attack", dis=dreaded or e.impaired(db, ident, False), who=caster)


def exposures(db, ident, listed, load):
    require(isinstance(listed, list) and len(listed) <= 64, "declare the exposed creatures")
    for t in listed:
        fields(t, ("target", "basis"), ("cover",))
        label(t["basis"])
        require(t.get("cover", "none") in e.COVER, "a totally covered creature cannot be exposed")
        load(t["target"])
    require(len({t["target"] for t in listed}) == len(listed), "a creature is exposed only once")


def act_field(x):
    from .atlas import fixed_place
    t = x.t
    fields(x.scene, ("at", "exposed"), ("spared",) if t.get("excludes") else ())
    at, spared = label(x.scene["at"], 120), x.scene.get("spared", [])
    require(isinstance(spared, list) and len(spared) <= t.get("excludes", 0) and len(set(spared)) == len(spared), "more creatures spared than this mastery allows")
    for who in spared: person(x, who)
    exposures(x.db, x.ident, x.scene["exposed"], lambda who: person(x, who))
    require(not {y["target"] for y in x.scene["exposed"]} & set(spared), "a creature cannot be both exposed and spared")
    require(not t.get("spares_caster") or x.ident not in {y["target"] for y in x.scene["exposed"]}, "the pollen leaves its caster's own square clear")
    require(t["hit"] != "condition:restraint" or x.ident not in {y["target"] for y in x.scene["exposed"]}, "a caster cannot restrain themselves")
    lasting = x.name != "flare"
    require(not lasting or fixed_place(x.db, x.ident) == x.caster.get("place"), "this ground needs a fixed place")
    z = dict(field=x.name, level=x.level, spi=x.spi, standing=x.standing + eq.focus_bonus(x.db, x.caster, "spell_attack", x.entry["currents"]),
             hit=t["hit"], defense=t["defense"], power=t["hp"] if t["power"] == "hp" else t["power"], spared=sorted(spared))

    def finish():
        key = None
        if lasting:
            key = put(x, x.ident, "zone:" + x.name, 0, note=at)
            x.db.execute("insert into zone values(?,?,?,?,?)", (key, k.encode(x.caster["place"]), "radius", t["radius_m"], k.encode(z)))
        if x.scene["exposed"]: e.reveal(x.db, x.ident)
        out = {}
        for y in x.scene["exposed"]:
            who = y["target"]
            hit = attack(x.db, x.ident, x.caster, z, who, x.people[who], y.get("cover", "none"), x.rolls)["hit"]
            if key: x.db.execute("insert into zone_hit values(?,?,0,?)", (key, who, int(hit)))
            if hit: strike_ground(x.db, key, x.ident, x.ref, who, z)
            out[who] = {"hit": hit}
        return dict(targets=out, **({"effect_id": key} if key else {}))
    return finish


def strike_ground(db, key, caster, ref, who, z):
    """The authored effect of affected ground on one creature: it lasts as long as the ground, or the creature stays."""
    child = f"{key}:hit:{who}" if key else uuid.uuid4().hex
    due = db.execute("select due from scheduled where id=?", (key,)).fetchone()[0] if key else k.state(db)["seconds"] + 12
    timer(db, child, due)
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)", (child, caster, who, ref["id"], ref["version"], z["hit"], z["power"], 0, child))
    if z["hit"] == "condition:restraint":
        from .features import create_hold
        db.execute("insert into condition_instance values(?,?,?,?,?,null)", (child, who, caster, "restrained", "spell"))
        create_hold(db, child, "spell", ref, caster, who, z["power"], 0, "restrained")
        e.hold_journey(db, who)


ACTS = {name[4:]: fn for name, fn in list(globals().items()) if name.startswith("act_")}


# --- later moments of a working, framed by the DM ----------------------------------------------------------------------------

STEP = {"enter": ("effect", "exposed"), "leave": ("effect", "targets"), "cross": ("effect", "travellers"), "stow": ("actor", "effect", "lots"),
        "take": ("actor", "effect", "lots"), "strike": ("effect", "target", "harm"), "oppose": ("actor", "effect"), "release": ("actor", "effect", "cast"),
        "suspend": ("actor", "effect"), "resume": ("actor", "effect"), "end": ("effect",)}


def use(db, a, rolls):
    from . import atlas
    from .features import where
    require(a.get("action") in STEP, "unknown step")
    fields(a, ("op", "action", "reason", "public") + STEP[a["action"]], {"strike": ("cover",), "oppose": ("circumstance",)}.get(a["action"], ()))
    label(a["reason"], 2000)
    step = a["action"]
    row = db.execute("select * from effect where id=?", (label(a["effect"]),)).fetchone()
    if step != "take":
        require(row and row["spell"] in WORKS, "no such working")
    f = db.execute("select * from feature where effect=?", (a["effect"],)).fetchone()
    actor = c.load(db, a["actor"]) if "actor" in a else None
    if actor: e.living(actor, True)
    if step == "end":
        e.stop_effect(db, row["id"])
        return {"ended": row["id"]}
    if step in ("enter", "leave"):
        zone = db.execute("select * from zone where effect=?", (row["id"],)).fetchone()
        z = json.loads(zone["terms"]) if zone else {}
        require("field" in z, "this working is no affected ground")
        if step == "leave":
            for who in a["targets"]:
                child = f"{row['id']}:hit:{who}"
                require(z["hit"] != "condition:restraint", "roots hold until escaped or destroyed")
                require(db.execute("select 1 from effect where id=?", (child,)).fetchone(), "that creature is not affected")
                e.stop_effect(db, child)
            return {"left": a["targets"]}
        caster, people = c.load(db, row["caster"]), {}

        def load(who):
            people[who] = c.load(db, who); e.living(people[who])
            require(k.encode(atlas.fixed_place(db, who)) == zone["place"], "the creature is not at the affected ground")
            require(who not in z["spared"], "that creature was spared at the casting")
            require(not db.execute("select 1 from effect where id=?", (f"{row['id']}:hit:{who}",)).fetchone(), "that creature is already affected")
        exposures(db, row["caster"], a["exposed"], load)
        out = {}
        for y in a["exposed"]:
            who = y["target"]
            before = db.execute("select hit from zone_hit where zone=? and target=?", (row["id"], who)).fetchone()
            if before is None:
                hit = attack(db, row["caster"], caster, z, who, people[who], y.get("cover", "none"), rolls)["hit"]
                db.execute("insert into zone_hit values(?,?,0,?)", (row["id"], who, int(hit)))
            else: hit = bool(before[0]) and z["hit"] != "condition:restraint"      # one roll for each casting; roots strike once
            if hit: strike_ground(db, row["id"], row["caster"], {"id": row["spell"], "version": row["version"]}, who, z)
            out[who] = {"hit": hit, "rolled": before is None}
        return {"targets": out}
    if step == "cross":
        terms = json.loads(f["terms"]) if f else {}
        require(row["spell"] == "arcane.gateway", "this working joins no places")
        people = a["travellers"]
        require(isinstance(people, list) and 1 <= len(people) <= 64 and len(set(people)) == len(people), "name the willing travellers")
        for who in people:
            e.living(c.load(db, who)); require(not e.movement_held(db, who), "release the hold first")
        spots = {where(db, who) for who in people}
        require(len(spots) == 1 and spots <= {f["place"], terms["to"]}, "the travellers are not at the gateway")
        to = terms["to"] if spots == {f["place"]} else f["place"]
        require(atlas.accessible(db, to), "the far side is closed")
        for who in people: atlas.locate(db, who, to)
        return {"arrived": people, "at": to}
    if step in ("stow", "take"):
        spot = "ground/" + a["effect"]
        if step == "stow":
            require(row["channel"].startswith("store:") and row["target"] == a["actor"], "this working stores nothing here")
            held_ = [g for g in actor["gear"] if eq.where(g) == spot]
            grams = sum(c.record(db, g["entry"], c.GEAR)["mass_g"] * qty.amount(g) for g in held_)
            lines = lifted(SimpleNamespace(db=db, caster=actor), a["lots"], row["power"] - -(-grams // qty.SCALE))
            require(row["channel"][6:] not in a["lots"], "the container cannot hold itself")
        else:                                                     # the space gives everything back, even after it has closed
            lines = [eq.lot(actor, identifier(n)) for n in a["lots"]]
            require(lines and all(eq.where(g) == spot for g in lines), "that is not stored there")
        e.consume_turn(db, a["actor"])
        for g in lines: g["location"] = spot if step == "stow" else "carried"
        actor["carried_g"] = eq.mass(db, actor); c.clamp(db, actor, a["actor"]); e.save(db, a["actor"], actor)
        return {step: a["lots"]}
    if step == "strike":
        t = json.loads(f["terms"]) if f else {}
        require("attack" in t, "this working has no guardian")
        other = c.load(db, a["target"]); e.living(other)
        require(where(db, a["target"]) == f["place"], "the guardian cannot reach that creature")
        require(a.get("cover", "none") in e.COVER, "a totally covered creature cannot be struck")
        e.harm_terms(a["harm"]); e.harm_for(db, other, a["harm"])
        now_ = e.round_key(db)
        require(not now_ or row["power"] != now_, "the guardian has acted this round")
        db.execute("update effect set power=? where id=?", (now_, row["id"]))
        dc = c.derived(db, other)["physical_defense"] + e.protection(db, a["target"], "defense") + e.COVER[a.get("cover", "none")]
        roll = rolls.check("Guardian attack", "STR", 0, 0, t["attack"], dc, "attack")
        if not roll["hit"]: return {"hit": False}
        raw = rolls.dice("Guardian blow", t["dice"] * (1 + roll["double_base_dice"]), t["sides"], 0)
        dealt = e.damage(db, a["target"], other, raw, "bludgeoning", a["harm"], rolls)
        e.save(db, a["target"], other)
        return {"hit": True, "damage": dealt}
    if step == "oppose":
        from . import antimagic
        t = json.loads(f["terms"]) if f else {}
        require(t.get("opposed") and where(db, a["actor"]) == f["place"], "no opposed threshold or veil here")
        tried = db.execute("select count(*) from dispel_attempt where dispeller=? and effect=?", (a["actor"], row["id"])).fetchone()[0]
        require(integer(a.get("circumstance", 0), 0, 1000) == tried, "already attempted: a new attempt needs a DM-recorded change of circumstances")
        stat, skill = ("SPI", "Spiritual Attunement") if t["opposed"] == "entry" else ("INT", "Investigation")
        basis = db.execute("select * from effect_basis where effect=?", (row["id"],)).fetchone()
        test = antimagic.contest(rolls, "Overcome the ward", c.derived(db, actor)["effective"][stat] + e.rank(actor, skill),
                                 sum(basis[n] for n in ("attribute", "proficiency", "affinity", "modifier")))
        db.execute("insert into dispel_attempt values(?,?,?,?)", (a["actor"], row["id"], tried, "removed" if test["succeeded"] else "resisted"))
        return {("entered" if t["opposed"] == "entry" else "noticed"): test["succeeded"], "opposition": test}
    require(row["target"] == a["actor"], "that working is not this creature's")
    if step == "release":
        require(row["channel"].startswith("matrix:"), "nothing is stored to release")
        _, spell, lot = row["channel"].split(":", 2)
        line = eq.lot(actor, lot)
        require(eq.where(line) in eq.ON_BODY and line.get("condition", 1) > 0, "the prepared focus is not at hand")
        inner = a["cast"]
        require(isinstance(inner, dict) and not {"op", "actor", "spell", "public", "overcast", "modification", "proposal", "reservoirs", "vitality", "alternative"} & set(inner),
                "the stored spell is released as it was set")
        ref = next((r for r in actor["spells"] if r["id"] == spell), None)
        require(ref, "the stored spell is no longer known")
        e.stop_effect(db, row["id"])
        action = Prepaid(inner, op="cast", actor=a["actor"], spell=ref, public=True, vitality=False)
        atlas.check_action(db, action)
        return {"released": ref, "cast": e.cast(db, action, rolls)}
    kind, animal = row["channel"].split(":", 1)
    require(row["spell"] == "verdance.beast_form" and kind == ("form" if step == "suspend" else "form_paused"), "no such form to " + step)
    if step == "suspend":
        require(row["power"] == 1, "this form does not return")
        for (tail,) in db.execute("select id from effect where substr(id,1,?)=?", (len(row["id"]) + 1, row["id"] + ":")).fetchall(): e.stop_effect(db, tail)
        db.execute("update effect set channel=?,power=0 where id=?", ("form_paused:" + animal, row["id"]))
    else:
        db.execute("update effect set channel=? where id=?", ("form:" + animal, row["id"]))
        shape(db, row["id"])
    return {step: animal}


def dispatch(db, a, aid, slot, rolls):
    boolean(a.get("public"))
    out = use(db, a, rolls)
    if rolls.records:
        from .adjudication import projection
        db.execute("insert into dice values(?,?,?,?)", (aid, slot, k.encode(a), k.encode(rolls.records)))
        if a["public"]: out["rolls"] = projection(rolls.records, {})
    return out if a["public"] else {"concealed": True}


# --- what other parts of the engine ask ------------------------------------------------------------------------------------

def shaped(db, ident):
    """Beast Form: no weapons, and no spell that needs a voice or hands."""
    return bool(db.execute("select 1 from effect where target=? and channel like 'form:%'", (ident,)).fetchone())


def edge(db, ident, line, channel):
    """Sharpen: +1 slashing damage, never beside another keen edge."""
    if channel != "slashing" or any(r["id"] == "enchant.keen_edge" for r in line.get("enchants", ())): return 0
    return e.protection(db, ident, "edge:" + eq.identity(line))


def place_best(db, ident, name):
    """The strongest benefit of one kind from the workings at this creature's place."""
    from .features import where
    best = None
    for f in db.execute("select id,effect,source,terms from feature where place=? and origin='spell' and kind='enclosure' order by id", (where(db, ident),)):
        t = json.loads(f["terms"])
        if name in t and (best is None or t[name] > best[1][name]): best = (f["effect"], t, f["source"])
    return best


def rest_benefit(db, ident):
    """Restorative Garden, Sanctuary of Renewal: the better one, for a qualifying rest inside it."""
    found = [(json.loads(f["terms"]), f["effect"], f["source"]) for f in db.execute(
        "select * from feature where origin='spell' and source in ('hybrid.restorative_garden','hybrid.sanctuary_of_renewal') and place=?", (_where(db, ident),))]
    if not found: return []
    t, key, spell = max(found, key=lambda x: (x[0]["rest_count"] * (x[0]["rest_sides"] + 1), x[1]))
    return [dict(id=key, spell=spell, channel=f"recovery:{t['rest_count']}d{t['rest_sides']}", power=0)]


def _where(db, ident):
    from .features import where
    return where(db, ident)


def wind(db, ident):
    """Air Passage: seconds of wind-assisted land travel still ahead of this traveller."""
    due = db.execute("select max(s.due) from effect x join scheduled s on s.id=x.expiry where x.target=? and x.channel='pace:wind'", (ident,)).fetchone()[0]
    return max(0, (due or 0) - k.state(db)["seconds"])


def active(db, viewer):
    """The workings a player can see on themselves or keeps going, with their ends."""
    out = []
    for r in db.execute("select x.*,s.due,s.prompt from effect x join scheduled s on s.id=x.expiry where (x.target=? or x.caster=?) and instr(x.id,':')=0 order by s.due,x.id", (viewer, viewer)):
        if r["spell"] not in WORKS or r["caster"] != viewer and r["channel"].startswith(("condition:", "penalty:", "burden", "work:")): continue
        f = db.execute("select label,terms from feature where effect=?", (r["id"],)).fetchone()
        _, _, note = r["prompt"].partition(": ")
        out.append(dict(effect=r["id"], spell=r["spell"], effect_on="you" if r["target"] == viewer and not f and not r["channel"].startswith("zone:") else "a place" if f or r["target"] == viewer else r["target"],
                        kind=r["channel"].split(":", 1)[-1], power=r["power"], ends=r["due"], **({"subject": note} if note else {})))
    return out


# --- audit -----------------------------------------------------------------------------------------------------------------

REACH = [(level, spi) for level in range(3) for spi in range(-6, 21)]


def audit_effect(db, row):
    spec = WORKS[row["spell"]]
    ref = {"id": row["spell"], "version": row["version"]}
    entry = c.record(db, ref, {"spell"})
    require(program(ref, entry), "effect without its reviewed spell")
    name, act, channel, power = row["spell"].split(".")[1], spec["act"], row["channel"], row["power"]
    main, _, tail = row["id"].partition(":")
    f = db.execute("select kind from feature where effect=?", (row["id"],)).fetchone()
    if tail:
        parent = db.execute("select * from effect where id=?", (main,)).fetchone()
        require(parent and (parent["spell"], parent["caster"]) == (row["spell"], row["caster"]) and row["concentration"] == 0, "orphan part of a working")
    else: require(row["concentration"] == int(bool(entry["concentration"])) or act == "field" and channel == spec["hit"], "a working's concentration does not match its spell")
    all_t = [resolve(spec, level, spi) for level, spi in REACH]
    powers = {10 + n for n in range(-10, 41)} if spec.get("power") == "caster" else {t.get("power", 0) for t in all_t}
    mine = row["caster"] == row["target"]
    own = spec.get("channel")
    good = {"held": lambda: channel == (own or "work:" + name) and power in powers,
            "fixed": lambda: mine and f and channel == (own or "place:" + name) and power in powers,
            "wall": lambda: mine and f and (channel, power) == ("place:" + name, 0),
            "gateway": lambda: mine and f and (channel, power) == ("place:gateway", 0),
            "guardian": lambda: mine and f and channel == "place:" + name,
            "probe": lambda: mine and (channel, power) == ("work:arcane_probe", 0),
            "store": lambda: mine and channel.startswith("store:") and power in {t["mass_g"] for t in all_t},
            "matrix": lambda: mine and channel.startswith("matrix:"),
            "relay": lambda: channel.startswith("relay:"),
            "sharpen": lambda: mine and channel.startswith("edge:") and power == 1,
            "stasis": lambda: not mine and (channel, power) == ("state:stasis", 1),
            "beast": lambda: mine and (channel.startswith(("form:creature.", "form_paused:creature.")) and power in (0, 1) if not tail
                                       else tail in ("stride", "burden", "flight") and channel in ("stride:ordinary", "burden", "state:flight")),
            "adapt": lambda: (channel, power) == (ADAPTATIONS.get(tail) if tail else ("work:great_metamorphosis", 0)),
            "respite": lambda: (channel, power) == ("work:respite", 0),
            "sway": lambda: not mine and channel == "work:" + name + (":round" if "rounds" in spec else "") and power == 0,
            "field": lambda: (tail.startswith("hit:") or name == "flare") and channel == spec["hit"] and power in ({t["hp"] for t in all_t} if spec["power"] == "hp" else powers)
                             if tail or name == "flare" else mine and (channel, power) == ("zone:" + name, 0)
                             and db.execute("select 1 from zone where effect=?", (row["id"],)).fetchone()}.get(act)
    require(good and good(), "effect does not match its spell")


def audit_feature(db, f, terms, effect):
    spec = WORKS.get(f["source"])
    require(spec and spec["act"] in ("fixed", "wall", "gateway", "guardian") and f["owner"] and f["hold"] is None and f["subject_actor"] is None, "invalid working at a place")
    require(f["place"].startswith("journey:") or db.execute("select 1 from identity_ref where id=? and kind='place'", (f["place"],)).fetchone(), "working outside an authored place")
    if effect is None:                                        # one section of a barrier
        main = db.execute("select * from feature where id=?", (f["subject_feature"],)).fetchone()
        require(spec["act"] == "wall" and main and main["effect"] and (main["source"], main["owner"], main["place"]) == (f["source"], f["owner"], f["place"])
                and set(terms) == {"section"} and integer(terms["section"], 1, 32), "invalid barrier section")
        base = json.loads(main["terms"])
        t = resolve(spec, base["level"], base["spi"])
        require((f["hp_max"], f["dr"]) == (t["hp"], t["dr"]), "a barrier section does not match its spell")
        return
    require(f["effect"] == f["id"] and (effect["spell"], effect["version"], effect["caster"]) == (f["source"], f["source_version"], f["owner"]), "invalid working at a place")
    level, spi = integer(terms.get("level"), 0, 2), integer(terms.get("spi"), -20, 40)
    t = resolve(spec, level, spi)
    expected = dict(shown(t), level=level, spi=spi, **{n: terms.get(n) for n in spec.get("extras", ())})
    if "dc" in expected:
        basis = db.execute("select * from effect_basis where effect=?", (f["effect"].partition(":")[0],)).fetchone()
        require(basis, "a working without its opposition")
        expected["dc"] = 10 + sum(basis[n] for n in ("attribute", "proficiency", "affinity"))
    guard = spec["act"] == "guardian"
    require(terms == expected and (f["hp_max"], f["dr"]) == ((t["hp"], t["dr"]) if guard else (None, 0)), "a working does not match its spell")
    if f["subject_feature"]:
        box = db.execute("select kind,place from feature where id=?", (f["subject_feature"],)).fetchone()
        require(t.get("on_structure") and box and box["kind"] == "object" and box["place"] == f["place"], "invalid reinforced structure")
