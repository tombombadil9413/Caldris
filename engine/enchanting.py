"""M8 section 6: what the remaining catalogue enchantments do, and where each may be bound.

Every row is pinned to the exact authored source; a changed row has no effect until it is reviewed again. WORKS says how
each one is used:
  scope    a check modifier claimed for one check through the shared trait resolver (the DM names the claim, so the DM
           vouches for the circumstance)
  passive  the engine applies it itself while the item is worn, held or carrying (sight, falls, a shield, a compartment)
  harm     a declared reaction inside one harm event
  scene    one DM-framed use: `use_binding`. The DM confirms the authored conditions word for word; the engine owns the
           action or working time, the charge or mana, every number, the lifetime and the record
A fixture is an ordinary heavy or furnishing item with the binding on it. It works only while set down where its owner is
(location ground/, residence/ or warehouse/ of that place), and moving it ends whatever it is sustaining."""
import json
import uuid
from hashlib import sha256

from . import characters as c, encounter as e, equipment as eq, kernel as k
from .resolution import boolean, fields, identifier, integer, label, require

DM_ACTIONS = {"use_binding"}
FACILITY = "artifice_shop"   # S6: every binding technique is worked at an artifice shop
DAY = 86400
SET_DOWN = ("ground", "residence", "warehouse")
TOOLS = ("craft_tools", "medicine_alchemy", "field_work", "camp_travel", "writing_navigation", "household", "arms_accessories")
NOT_AN_OBJECT = ("provisions",)

PINS = {
    "night_ink": "f01768979e03fa456593530e7b67b33595640a3c71c9671865a1d94fa94106f8",
    "duskweave": "5aa6b3d34845c7e0f6569f617913fda7386f71e7ffd899408052f11454e5f811",
    "darkglass": "eca19b388a9e8f6f2ed0f19da1e85e541d87807a1d6f6a2c6dbff4d70c1c65fa",
    "unremarkable_finish": "f6b8d32f080f25e83c48b0cde324aa67744e7b2d05da7cd06e256ee0763fce57",
    "false_face_brooch": "38abba9d1c5632eef18aac3379560ff3c16c6b066669b3c5d1c58553f02ed81b",
    "ghost_edge": "10de11a8b732d415cc59a937734ee4b4de3d5cfb29260c21775a43a46e1bcb82",
    "hidden_compartment": "065f2926dbf1009fc414445a4e310d9034e73c5f581f1bbfc2b1fa7bb032f00b",
    "dread_seal": "b47290374bc870fa706c32732d059ae2e3ebd88b9744b534a5e7eb093812206d",
    "vanishing_mantle": "653f3b0ac3029a8bed27e0cca31a65f00650b88e3061887e62f38d6327b60249",
    "unseen_pavilion": "562efe39262131b59ea3c8e707ed627c23ed74a586e2fb6fed4d6021e71651e2",
    "procession_of_echoes": "c070e659c3d990d731c3d29a12c7557ce1252cd2083deafb1de8eebac5232c44",
    "everglow": "7c811945cf92c3f88d966ba6cd80395fe42a7793698c97435753769e1c397fa8",
    "sanitary_vessel": "48c5e13b67d245e307e2e0f25c677662d800bc369008533f5082495826691c20",
    "merciful_band": "23440d26d94e74c221af9c9207a58399bf7ef05de28344be240c460e5ce9d601",
    "beacon_lens": "1aabe94911a35f0251aa82cbe3d2934784fa0bb4499b044e38e125852486f40a",
    "purity_basin": "df58dbe3774873eb585a811ed9ae867594d78fe7243ddc979a5543737609a128",
    "witness_lamp": "48c1fda7325b25941ff3b31150b45c93e82c857d21f3b97426a343bb6b2c74d2",
    "restorative_reliquary": "a0c815986ca2c0e95a09837cffc5cc77d44a64c1f0896864465ec11fa6616c1f",
    "hallowed_threshold": "616090d5c83678412e96e57f6fc3d18f9ecac3b9587069c1362e992d620bfdac",
    "hearthstone": "fb9d4d9f76506f4135df07a6ace49e2f25b07336b6d6bfb4af1ad36afb08c46d",
    "ember_key": "28e2c8a8f4b59409c70c0113e68b78a631868adf15c75348be2b7c87e66025fa",
    "firesafe_apron": "09174abcbf11793ef31b7148dc7353df67fd24f9037e6642f172f6a17eb7a026",
    "smith_s_hand": "727ee9b9bd3c3770038af19216e6c6fcf403d9d167e0f532ba770f5d87b87d68",
    "cinder_compass": "dbd133e4974678f1d9d782f9c3039999fc2bec9d2b04014e1328581de4665ba4",
    "thermal_shunt": "d145d791355a9d2efdbe7f00d4c41c47caf5101f311feed316237371555070d8",
    "kiln_heart": "0de53820769bc6d8440689b9dfe9f817a4c468cf2890fa899da22fa18c458c53",
    "smoke_draw": "77a9520b08b805c32603919f222d8cc5107545f885fe3f7a401eb74dc4046384",
    "furnace_scepter": "607de5816f9a9a7daa7669b2d083f71ad5ee5e90406414737812762f9b796b23",
    "solar_crucible": "84217d878b1f382e1e625b8526852c6eecef7167cae964d9138d1fbbd1295d90",
    "cool_cup": "57c941f9eb5030a615fde517f5fe3aac997de96acb99f359ab75eb765e58666b",
    "winter_lining": "e8d3c1b4c6ac91aff500e4b77f3afc3a0fe073e8d7739feff0e32dde9fe6dd0d",
    "clear_condenser": "bdc1ca434010e92108b287310ab665d161e8829089f8b6443373a92436c9aa65",
    "rime_treads": "a0c6ace7ad5a57c67adc43b16a561ff474df9308c31797b4770955abaff0b176",
    "thawing_clasp": "cb21c9574704d866d820fe0b06cfdb707c9a32d3bb5b173474a641d1e04d3e26",
    "gill_pendant": "c305e0337d79ef11173eb356989542e8884e627cabd583d05a55b139f192717b",
    "preserver_chest": "d4a2f3655a2e620568a4d315211f2b46959ac299d8f4cc23e7afc47ae8e03bb4",
    "mist_cloak": "5243035b54f8bb391bf007d5d70326ec4d25772ebaafd7e98ef8105bd48231e7",
    "harbor_anchor": "dfa45666d6bd6e3af3cae4a67d74ebbce2ab3784428ec54b5003a1f719a91cd0",
    "stasis_casket": "b2a201a5d65d9cf6645b3d98112a75502538c8785d91164c8410396f4ad50e93",
    "plumb_charm": "f77eb8bb904c3825f97e484398f474dba716ea5e112d0537e7270842a175b717",
    "mason_s_measure": "6ab999fc0a4c3c0fd19937724c9c72b78101b1189eee5b9f1b9ce637cf27fdc0",
    "surefoot_sole": "142ced6e9e6767d875ed1183e431f58d13d8ae7e5757c57fdd699f4a57458025",
    "ore_needle": "aa01bc41b7dfed138dadc0852c32ea7d8c0a975704f5e13bc3eaafb4e20f99cf",
    "seismic_plate": "4000021c948f3e3f6e2a9de91142e3e1f7db6be9eafb93a27c7d76439f318440",
    "mineral_sieve": "bf327a8dc15794579d55d38a2bab8051a6f7e80a8a0359bf68b1f35465fb362c",
    "unyielding_shield": "6f46243a396741b6a556413b363f030a3a5245d0c1e4bf6d112aa1d078237646",
    "foundation_rune": "c41a3a352b3f7402d9a96d9c6ac1756546bb188f625106a9aab75a39ba507c27",
    "deepwork_frame": "f00a93426caac797849319552ebdf6fc7c0f23b0590e7370de4b3315f7143339",
    "draught_fan": "edd8b4ef5496b07098f694a1557879cd15c68116297a9e4dc3dd1bb7bf0fe97c",
    "dryweave": "0545a3227d1dc0ea11f94e6cd7da12cb9530bfa70c38385f79ae91f935b74df1",
    "quiet_sole": "36e9923c5559e3170f6037c74864214cd36c528dea9486eee7e14cdbf3d80099",
    "wind_vane": "2b37dccccdda19b98ccd7994f0e3815328cf579b8929cb27ddf312659f5b3c34",
    "speaking_horn": "0545ea796d19a656c4e0924dbabdda402b6d5301cc8ed65bce7209663e7799a0",
    "fallcatch_ring": "dcf9aa92c51d0cddea21b64b0cbdb38041595c68aefd678519f9af242b12f221",
    "windstep_boots": "b786e2eaff257e96e4487668a797d186e03342a7bb8485579041b8115526f42a",
    "echo_chamber": "8e1fc1ad5e5f28c3d9632764adbc40b228ca2c0e5152030bf9a4396ffb10063d",
    "sailkeeper": "c5f52e84ff187d6f8fb29d1f4c3e4421c762aadf77291fff67b9c216530cc463",
    "sky_harness": "fc3650f406775bb7dbb336efba204982c13cc434ee2d917959dbb0906900c3ad",
    "tempest_bell": "62a0f7ea7576cb2637052fd10f5c2751fd2bf484e8b0a36ff0b33c4572c96583",
    "seed_keeper": "11fca1cb75e3387b9254fda561a54b90ee6695eae64b9cfe84942c62bb1bed36",
    "herbal_lens": "98b14a48dc45fb5da6720096e4d038d37269403b6b64b482881074645190c149",
    "graft_knife": "922aba2f3a68b2b62b3d609731e6d6f66b1880d0c125cb7836a98fa799f156a9",
    "calm_rein": "8148aae7c1b7e56c18054df7466df96309e0201a74e6c0aedc0ce4227f75e6ee",
    "trail_locket": "82e4ce38b16081b2334be5ee0d76bbd68dcbddd2d37be4afae5917ca7f8878f0",
    "briar_guard": "9e1844fc8ef4686343735a3193fc3c886d0c7dd65620b8bc83339ec19391de66",
    "root_hook": "62cb90838769eb236545217db1ab65ecfbbfed6040f208035189b0c10544d274",
    "pollinator_frame": "d3232cfcaab0a518a4887e47e625786deefc25b2c0928f7c46edae601304a403",
    "adaptation_cloak": "9d6c6da1ea61b594dd7ceafeedc56c4f14ab35477b02e0271f947194db79df79",
    "orchard_covenant": "76a0bff23be184eb8cf0d0fd13b2bd95cec115237a80874cf67a82b10485abbb",
    "living_span": "1c85d4756217504bcae5f7ee4493d538d491fba7c65bd8a73e38f4ae85bd38ef",
    "true_mark": "989930c16595eca34691cee6bd972a0c2853fda55a8a970e6eeca4877b456d48",
    "sentinel_chime": "dc2608e1600954e813f0bbca6778cd2fd985a9e43c2fe0c5f3a3bff615859f57",
    "lens_of_appraisal": "c9300ea6f6f3e09977d13ce6fa4cfdf1118008b139c3d944878ba038cbf7e4de",
    "force_grip": "19b88d6809c9cd3ece21ad69dee5b9439fba52116fc6795b4b19c1a976a4dbe4",
    "spatial_pouch": "068bccb761cddaaea296f64711a1d9b805782a6c123cee928cba95bafd1a1f3e",
    "disjunction_rod": "bf12b5d81d6a195687fb20b7c0007eabeef194368533aa52ddd2fc204d66dc7f",
    "spatial_coffer": "a2bcf3154c01cb17e4bb577015f68e2c9588b03bca61f4895357cb48bf251702",
    "threshold_gate": "ed310e093ac325d5c19637b90088cd17980efcab97b39b6bd46bc996a08a4a65",
    "silent_screen": "be12f30f44190fc23aef194bc3ad660b333cc30f1ded0c5e5057f1e278ddf8b2",
    "physician_s_rest": "f96cdf5c2237fd15fc0204f2835f63879b89c4d6c60d5dda8bb52b629f5abf04",
    "tempering_frame": "277209c60e8fa1b5ecc5f43743fed32383bc11a81226a47cc296d789c7995744",
    "cold_archive": "4a0416deb6504674aeefb680b7bf0b5a6b552d836f39e9ab99591d6c4f288818",
}


def _w(form, kind, **terms):
    return dict(form=form, kind=kind, **terms)


def _scope(form, purpose, skills=("any",), context="active", **terms):
    return _w(form, "scope", purpose=purpose, skills=tuple(skills), context=context, amount=2, **terms)


def _say(form, time="free", needs=(), **terms):
    """A use with no engine number: time and conditions are enforced, and the authored text is returned to the DM."""
    return _w(form, "scene", act="say", time=time, needs=tuple(needs), **terms)


def _self(form, channel, power, seconds, needs=(), concentration=False):
    return _w(form, "scene", act="self", time="action", needs=tuple(needs), channel=channel, power=power, seconds=seconds,
              concentration=concentration)


def _place(form, time, seconds, place, needs=(), concentration=False, channel=None, power=0, **terms):
    return _w(form, "scene", act="place", time=time, needs=tuple(needs), seconds=seconds, place=place,
              concentration=concentration, channel=channel, power=power, **terms)


def _act(form, act, time, needs=(), **terms):
    return _w(form, "scene", act=act, time=time, needs=tuple(needs), **terms)


WORKS = {
    # --- check modifiers -------------------------------------------------------------------------------------------
    "duskweave": _scope("clothing", "visual_stealth_in_partial_concealment_or_dim_light", ("Stealth",)),
    "unremarkable_finish": _scope("object", "conceal_this_object_among_similar_mundane_objects", anywhere=True),
    "firesafe_apron": _scope("clothing", "resist_environmental_heat", context="resistance"),
    "smith_s_hand": _scope("tool", "control_a_heated_workpiece_with_this_tool"),
    "winter_lining": _scope("clothing", "resist_environmental_cold", context="resistance"),
    "rime_treads": _scope("footwear", "avoid_slipping_on_ice"),
    "mason_s_measure": _scope("tool", "fit_or_assess_dressed_stone_with_this_tool"),
    "surefoot_sole": _scope("footwear", "keep_footing_on_loose_earth_or_gravel"),
    "quiet_sole": _scope("footwear", "conceal_ordinary_footsteps", ("Stealth",)),
    "herbal_lens": _scope("tool", "identify_exposed_medicinal_plants_with_this_tool"),
    "graft_knife": _scope("tool", "graft_compatible_plants_with_this_tool"),
    "calm_rein": _scope("reins", "calm_a_trained_mount_with_these_reins"),
    "briar_guard": _scope("armor", "resist_ordinary_plant_abrasion", context="resistance"),
    "lens_of_appraisal": _scope("focus", "identify_enchantments_with_this_focus"),
    "force_grip": _scope("tool", "hold_or_manipulate_a_small_workpiece_with_this_tool"),
    # --- applied by the engine -------------------------------------------------------------------------------------
    "darkglass": _w("clothing", "passive", range_m=15),
    "ghost_edge": _w("melee", "passive", accuracy=1),
    "unyielding_shield": _w("shield", "passive", amount=2),
    "fallcatch_ring": _w("clothing", "passive"),
    "spatial_pouch": _w("container", "passive", container=dict(mass_g=10000, volume_ml=15000, spatial=True)),
    "spatial_coffer": _w("container", "passive", container=dict(mass_g=200000, volume_ml=300000, spatial=True)),
    "thermal_shunt": _w("armor", "harm"),
    # --- no number of their own -----------------------------------------------------------------------------------
    "night_ink": _say("object"),
    "hidden_compartment": _say("container"),
    "everglow": _say("object", toggle=True),
    "beacon_lens": _say("object", toggle=True),
    "hearthstone": _say("object", toggle=True),
    "draught_fan": _say("object", toggle=True),
    "sanitary_vessel": _say("container"),
    "cool_cup": _say("container"),
    "preserver_chest": _say("container"),
    "seed_keeper": _say("container"),
    "true_mark": _say("object"),
    "plumb_charm": _say("tool"),
    "speaking_horn": _say("tool"),
    "smoke_draw": _say("fixture", needs=("one functioning chimney is attached",)),
    "sentinel_chime": _say("fixture", needs=("one doorway is defined",)),
    "ember_key": _say("tool", "action", ("the tinder is ordinary, exposed and dry",)),
    "cinder_compass": _say("object", "action", range_m=10),
    "clear_condenser": _say("tool", 3600, ("the air is humid", "a clean collector is attached")),
    "thawing_clasp": _say("tool", 60, ("the ice already exists and is in direct contact",)),
    "ore_needle": _say("tool", 60, ("the mineral is exposed and touched",)),
    "seismic_plate": _say("tool", 60, ("the plate rests on solid ground",), range_m=15),
    "mineral_sieve": _say("tool", 3600, ("the feedstock is loose and its coarse mineral is known",)),
    "dryweave": _say("clothing", 600, ("the fabric is exposed to air",)),
    "wind_vane": _say("tool", "action", ("the place is open to the wind",)),
    "echo_chamber": _say("tool", "action", range_m=10),
    "trail_locket": _say("tool", "action", ("the plant's scent is known, fresh and detectable",), range_m=10),
    "purity_basin": _say("fixture", 60, ("up to 5 L of water holds one ordinary infectious contaminant or nonmagical toxin",)),
    "kiln_heart": _say("fixture", 3600, ("the kiln is small and ceramic, with a chamber of up to 30 L",)),
    "solar_crucible": _say("fixture", 14400, ("the recipe, workshop and up to 50 kg of compatible feedstock are present",)),
    "deepwork_frame": _say("fixture", 3600, ("the excavation is marked and no creature is in it",)),
    # --- on the wearer --------------------------------------------------------------------------------------------
    "false_face_brooch": _self("clothing", "state:disguise", 12, 1800),
    "vanishing_mantle": _self("clothing", "state:invisible", 1, 600, concentration=True),
    "gill_pendant": _self("clothing", "state:water_breathing", 1, 1800),
    "sky_harness": _self("clothing", "state:flight", 10, 600, concentration=True),
    "adaptation_cloak": _act("clothing", "adapt", "action", seconds=7200, power=3),
    "windstep_boots": _act("footwear", "step", "action", ("the path is a clear surface without a gap",), range_m=5),
    # --- on another creature --------------------------------------------------------------------------------------
    "dread_seal": _act("object", "dread", "action", ("the creature can see the seal",), range_m=10, dc=14, lockout=600),
    "merciful_band": _act("clothing", "heal", "action", ("the creature is touched and willing",), dice=(1, 4, 1), stabilizes=True),
    "restorative_reliquary": _act("fixture", "heal", 600, ("the patient stays in contact throughout",), dice=(3, 8, 0), mends=True),
    "physician_s_rest": _act("fixture", "heal", 600, ("the patient is willing",), dice=(2, 8, 0), stabilizes=True,
                             linked=dict(channel="linked:acute_wound", power=2, seconds=3600)),
    "furnace_scepter": _act("focus", "cone", "action", ("the line of effect is clear",), size_m=5, accuracy=6, dice=(3, 6)),
    "disjunction_rod": _act("focus", "disjoin", "action", range_m=10, control=5, max_tier=2),
    # --- fixed in the scene --------------------------------------------------------------------------------------
    "mist_cloak": _place("clothing", "action", 60, dict(radius_m=3, obscures=True), ("no strong wind disperses it",)),
    "witness_lamp": _place("object", "action", 600, dict(radius_m=3, reveals="existing blood traces")),
    "root_hook": _place("tool", "action", 600, dict(capacity_kg=100), ("healthy rooted vegetation stands there", "an appropriate rope is attached"), range_m=5),
    "silent_screen": _place("fixture", "action", 600, dict(radius_m=2, conceals="sight and ordinary conversation"), concentration=True),
    "unseen_pavilion": _place("fixture", 600, 28800, dict(radius_m=10, conceals="the interior from sight")),
    "procession_of_echoes": _place("fixture", 600, 3600, dict(figures=40, illusion=True, radius_m=40, dc=26), concentration=True),
    "hallowed_threshold": _place("fixture", 600, 28800, dict(radius_m=10), channel="check:spiritual_ward", power=3),
    "tempest_bell": _place("fixture", 600, 7200, dict(radius_m=20, shelters="ordinary precipitation and wind")),
    "sailkeeper": _place("fixture", 600, 7200, dict(wind="moderate and favorable"), ("a sail is attached", "no stronger favorable wind blows")),
    "harbor_anchor": _place("fixture", 600, 3600, dict(radius_m=5, ice_cm=20), ("the water is existing, still and fresh",)),
    "pollinator_frame": _place("fixture", 600, DAY, dict(radius_m=5), ("the flowering plants are living, in season and tended",),
                               channel="check:cultivation", power=2),
    "orchard_covenant": _place("fixture", 3600, 7 * DAY, dict(radius_m=20, work_time_percent=80), ("the plants are ordinary and viable",)),
    "living_span": _place("fixture", 3600, DAY, dict(length_m=10), ("mature vegetation has the living mass and supports for it",)),
    "cold_archive": _place("fixture", 600, 7 * DAY, dict(volume_ml=100000), ("the samples are nonliving",), channel="check:stored_fragile", power=2),
    "stasis_casket": _act("fixture", "stasis", 600, ("the occupant consents, or is freshly dead",), seconds=DAY),
    "threshold_gate": _act("fixture", "gate", 600, ("both openings are intact, keyed to each other and unoccupied",), range_m=1000),
    "foundation_rune": _act("fixture", "reinforce", "free", ("the section is contiguous nonliving masonry of up to 5 cubic metres",)),
    "tempering_frame": _act("tool", "temper", 3600, ("the workpiece is compatible metal",), mass_g=5000),
}
# What a lasting check benefit covers. The claim, and so the circumstance, is the DM's.
SCOPES = {
    "check:environmental_heat": dict(skills=["any"], contexts=("resistance",)),
    "check:environmental_cold": dict(skills=["any"], contexts=("resistance",)),
    "check:spiritual_ward": dict(skills=["any"], contexts=("resistance",)),      # supernatural fear, hostile spiritual effects
    "check:cultivation": dict(skills=["any"], contexts=("active",)),
    "check:stored_fragile": dict(skills=["any"], contexts=("active",)),
    "linked:acute_wound": dict(skills=["Medicine"], contexts=("active",), use="once"),
}
ENDS_WITH_ITEM = ("clothing", "footwear", "fixture")   # taken off, moved or unbound: the benefit stops


def scope_of(channel):
    return dict(grant="bonus", use="lasting") | SCOPES[channel]


def source(db, ref):
    """The authored row, only at its pinned text."""
    key = ref["id"][8:]
    raw = c.record(db, ref, {"enchantment"}).get("catalogue_source")
    require(ref["version"] == 1 and key in WORKS and isinstance(raw, str) and sha256(raw.encode()).hexdigest() == PINS[key],
            "unreviewed enchantment")
    return WORKS[key], json.loads(raw)


def mapped(key):
    """(pin, effect) in the form engine/bindings.py uses for every reviewed row."""
    key = key[8:]
    if key not in WORKS:
        return None
    work = WORKS[key]
    effect = dict(scope="intrinsic" if work["form"] == "melee" else "wearer", group=key, form=work["form"])
    if work.get("toggle"): effect["toggle"] = True
    if "accuracy" in work and work["kind"] == "passive": effect["accuracy_first"] = work["accuracy"]
    if "container" in work: effect["container"] = work["container"]
    return PINS[key], effect


# --- vessels and where they work -----------------------------------------------------------------------------------

def compatible(db, line, form):
    entry = k.lookup(db, **line["entry"])
    kind, data = entry["kind"], entry["data"]
    group = data.get("profile", {}).get("category")
    if form in ("armor", "shield", "focus"):
        return kind == form
    if form == "melee":
        return kind == "weapon" and data.get("profile", {}).get("skill") != "archery"
    if kind != "equipment":
        return False
    if form == "clothing": return group == "clothing"
    if form == "footwear": return entry["id"] in ("item.leather_boots", "item.soft_shoes")
    if form == "reins": return entry["id"] == "item.halter"
    if form == "container": return group == "containers"
    if form == "tool": return group in TOOLS
    if form == "fixture": return group in TOOLS + ("containers",)
    return group is not None and group not in NOT_AN_OBJECT


def here(db, ident, actor, line):
    """Set down at the authored place where its owner actually is."""
    from .atlas import fixed_place
    kind, _, at = eq.where(line).partition("/")
    return kind in SET_DOWN and at == actor["place"]["id"] and fixed_place(db, ident) == actor["place"]


def placed_right(db, line, form, ident=None, actor=None):
    """Whether the item is where its form works. Without an actor, only worn and held positions count (arcane load)."""
    at = eq.where(line)
    if form == "footwear": return at == "feet"
    if form == "clothing": return at in eq.WORN
    if form == "armor": return at == "torso"
    if form in ("shield", "focus", "melee", "tool", "reins"): return at in eq.HAND
    down = actor is not None and here(db, ident, actor, line)
    if form == "fixture": return down
    if form == "container": return at in eq.ON_BODY or down
    return at in eq.HAND | eq.WORN or down


def ready(db, ident, actor, line, ref):
    work, row = source(db, ref)
    require(ref in line.get("enchants", ()) and line.get("condition", 1) > 0 and ref["id"] not in line.get("disabled", {}),
            "binding inactive or suppressed")
    require(placed_right(db, line, work["form"], ident, actor), "the item is not in use where its binding works")
    require(row["unkindled_use"] == "yes" or actor["aptitude"] == "Kindled", "Kindled use only")
    return work, row


def bearing(db, ident, actor, name):
    """The first item whose named passive binding is working now."""
    ref = {"id": "enchant." + name, "version": 1}
    for line in sorted((g for g in actor["gear"] if ref in g.get("enchants", ())), key=eq.identity):
        try:
            ready(db, ident, actor, line, ref)
        except ValueError:
            continue
        return line, ref
    return None, ref


# --- check modifiers and passive effects ------------------------------------------------------------------------------

def item_scope(db, actor, lot_id, ref, purpose):
    line = eq.lot(actor, identifier(lot_id))
    work, row = source(db, ref)
    require(work["kind"] == "scope" and purpose == work["purpose"], "no such item scope purpose")
    require(ref in line.get("enchants", ()) and line.get("condition", 1) > 0 and ref["id"] not in line.get("disabled", {})
            and (eq.where(line) in eq.ON_BODY if work.get("anywhere") else placed_right(db, line, work["form"])),
            "binding is not active on the claimed lot")
    require(row["unkindled_use"] == "yes" or actor["aptitude"] == "Kindled", "Kindled scope")
    contexts = (work["context"],)
    return dict(purpose=purpose, skills=work["skills"], contexts=contexts, attributes=None, grant="bonus", amount=work["amount"],
                against=None, excludes=(), group=None, cause=None, capability=("bonus", purpose, contexts, None, None))


def sees(db, ident, light, distance):
    return light in ("ordinary_dim", "ordinary_darkness") and distance <= WORKS["darkglass"]["range_m"] \
        and bearing(db, ident, c.load(db, ident), "darkglass")[0] is not None


def first_strike(db, actor, line):
    """Ghost Edge: the wielder's first melee attack of a declared encounter, whichever weapon carries it."""
    from .limited import scope_id
    now = scope_id(db, None, "encounter")
    ref = {"id": "enchant.ghost_edge", "version": 1}
    if now is None or actor.get("ghost_edge") == now or ref not in line.get("enchants", ()) or ref["id"] in line.get("disabled", {}):
        return 0
    return source(db, ref)[0]["accuracy"]


def mark_strike(db, actor):
    """Every melee attack in an encounter uses up its first one, so a later change of weapon gains nothing."""
    from .limited import scope_id
    now = scope_id(db, None, "encounter")
    if now is not None and any(r["id"] == "enchant.ghost_edge" for g in actor["gear"] for r in g.get("enchants", ())):
        actor["ghost_edge"] = now


def braced(db, ident, actor):
    return WORKS["unyielding_shield"]["amount"] if bearing(db, ident, actor, "unyielding_shield")[0] else 0


def compartment(db, line):
    """The extradimensional compartment bound to this container, whether or not anything else suppresses it."""
    for ref in line.get("enchants", ()):
        work = WORKS.get(ref["id"][8:], {})
        if "container" in work:
            return source(db, ref)[0]["container"]
    return None


def spend(db, line, ref):
    from .bindings import definition, energy_at
    state = energy_at(db, line, ref)
    cost = definition(db, ref)["binding"]["energy"]["cost_per_activation"]
    require(state["charges"] >= cost, "insufficient charges")
    line["energy"][ref["id"]] = dict(state, charges=state["charges"] - cost)


def fallcatch(db, ident, actor, raw):
    """An uncontrolled fall: the ring halves the damage by itself while it holds a charge."""
    from .bindings import energy_at
    total = sum(p["raw"] for p in raw) if isinstance(raw, list) else raw
    line, ref = bearing(db, ident, actor, "fallcatch_ring")
    if total <= 0 or line is None or not energy_at(db, line, ref)["charges"]:
        return raw, False
    spend(db, line, ref)
    return ([{**p, "raw": p["raw"] // 2} for p in raw] if isinstance(raw, list) else raw // 2), True


def shunt(db, ident, actor, raw, spec):
    """Thermal Shunt: one fire component gains the ordinary resistant trait, so it halves after DR and never twice."""
    fields(spec, ("lot", "binding"))
    require(spec["binding"] == {"id": "enchant.thermal_shunt", "version": 1}, "ineligible item reaction")
    line = eq.lot(actor, identifier(spec["lot"]))
    ready(db, ident, actor, line, spec["binding"])
    e.living(actor, True)
    e.turn_available(db, ident, reaction=True)
    fire = [r for r in raw if r["type"] == "fire" and r["raw"] > 0 and not {"resistant", "immune"} & set(r["traits"])]
    if not fire:
        return raw   # nothing it could halve: neither the reaction nor the charge is spent
    chosen = max(fire, key=lambda r: r["raw"])
    spend(db, line, spec["binding"])
    e.consume_turn(db, ident, True)
    return [dict(r, traits=r["traits"] + ["resistant"]) if r is chosen else r for r in raw]


# --- one DM-framed use ------------------------------------------------------------------------------------------------

SCENE = {"say": (), "self": (), "place": ("at",), "adapt": ("against",), "step": ("distance_m",), "dread": ("target", "distance_m"),
         "heal": ("patient",), "cone": ("exposed",), "disjoin": ("effect", "distance_m", "observed"), "stasis": ("occupant",),
         "gate": ("partner", "distance_m", "travellers"), "reinforce": ("feature",), "temper": ("project",)}
OPTIONAL = {"heal": ("injury_id",), "dread": ("resistance",), "cone": ("excluded",), "disjoin": ("circumstance",)}


def lasting(db, caster, target, ref, channel, power, seconds, concentration=False):
    key = uuid.uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,'Private effect expires',0,0)",
               (key, k.state(db)["seconds"] + seconds))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
               (key, caster, target, ref["id"], ref["version"], channel, power, int(concentration), key))
    return key


def place_channel(name, work):
    return work["channel"] or "place:" + name


def still_active(db, ident, ref):
    require(not db.execute("select 1 from effect where caster=? and spell=? and channel not like 'lockout:%' and channel not like 'linked:%'",
                           (ident, ref["id"])).fetchone(), "this binding is still at work")


def stasis_ready(db, who, other):
    require(other.get("life", "alive") in ("alive", "dead"), "a dying creature must first be stabilized")
    require(other.get("life") == "dead" or other["resources"]["hp"] > 0, "a living occupant must be able to consent")
    require(not db.execute("select 1 from combatant where actor=?", (who,)).fetchone(), "leave the battle order first")
    require("ritual" not in other and "assigned_work" not in other, "the occupant's work must end first")
    require(not e.maintained(db, who), "the occupant must stop concentrating")


def use(db, a, rolls):
    from . import atlas, features
    from .bindings import definition, energy_at
    fields(a, ("op", "actor", "lot", "binding", "scene", "reason", "public"))
    label(a["reason"], 2000)
    ident, ref = a["actor"], a["binding"]
    fields(ref, ("id", "version"))
    actor = c.load(db, ident)
    e.living(actor, True)
    line = eq.lot(actor, identifier(a["lot"]))
    work, row = ready(db, ident, actor, line, ref)
    require(work["kind"] == "scene", "this binding works by itself or through a claim")
    name, act, scene = ref["id"][8:], work["act"], a["scene"]
    fields(scene, ("confirmed",) + SCENE[act] + (("distance_m",) if act in ("say", "place") and "range_m" in work else ()), OPTIONAL.get(act, ()))
    require(scene["confirmed"] == list(work["needs"]), "the DM confirms exactly: " + ("; ".join(work["needs"]) or "nothing"))
    if "distance_m" in scene and "range_m" in work:
        integer(scene["distance_m"], 0, work["range_m"])
    if "at" in scene:
        label(scene["at"], 120)

    # --- everything about the use is settled before time, payment or dice
    energy = row["energy"]
    if energy["type"] == "charges":
        require(energy_at(db, line, ref)["charges"] >= energy["cost_per_activation"], "insufficient charges")
    if energy["type"] == "personal_mana":
        require((c.spendable_mp(actor) or 0) >= energy["activation_mp"], "insufficient personal mana")
    if act in ("self", "place", "adapt", "stasis"):
        if act == "adapt":   # only one mode at a time: a new choice replaces the old
            require(scene["against"] in ("heat", "cold"), "choose heat or cold")
        else: still_active(db, ident, ref)
        if work.get("concentration"): require(not e.maintained(db, ident), "already concentrating")
    if act == "place":
        require(not db.execute("select 1 from feature where place=? and source=?", (features.where(db, ident), ref["id"])).fetchone(),
                "the same effect already covers this place")
    other = who = None
    for field in ("target", "patient", "occupant"):
        if field in scene:
            who = identifier(scene[field])
            other = actor if who == ident else c.load(db, who)
            require(atlas.colocated(db, [ident, who]), "that creature is not present")
    if act in ("dread", "stasis"): require(who != ident, "name another creature")
    if act == "dread":
        e.living(other)
        lock = "lockout:" + eq.identity(line)
        require(not db.execute("select 1 from effect where caster=? and target=? and spell=? and channel=?", (ident, who, ref["id"], lock)).fetchone(),
                "this seal cannot affect that creature again yet")
        from .creatures import claim
        if "resistance" in scene: claim(scene["resistance"])
    if act == "heal":
        from .creatures import biological
        biological(db, other, "this healing")
        e.living(other)
        require(("injury_id" in scene) <= bool(work.get("mends")), "this binding treats no injury")
        if "injury_id" in scene:
            require(any(i["id"] == scene["injury_id"] and i["type"] == "structural" for i in other.get("injuries", [])), "name one structural injury")
    if act == "stasis":
        stasis_ready(db, who, other)
    if act == "step": require(not e.movement_held(db, ident), "release the hold first")
    if act == "cone": exposed, people = exposure(db, ident, scene, work)
    if act == "disjoin":
        from . import antimagic
        magic = db.execute("select * from effect where id=?", (label(scene["effect"]),)).fetchone()
        basis = db.execute("select * from effect_basis where effect=?", (scene["effect"],)).fetchone()
        require(magic and basis and 1 <= basis["tier"] <= work["max_tier"], "only an active tier I or II spell can be dispelled this way")
        antimagic.anchored(db, ident, magic)
        antimagic.observed(db, ident, scene["observed"], scene["distance_m"], False)
        tried = db.execute("select count(*) from dispel_attempt where dispeller=? and effect=?", (ident, magic["id"])).fetchone()[0]
        require(integer(scene.get("circumstance", 0), 0, 1000) == tried, "already attempted: a new attempt needs a DM-recorded change of circumstances")
    if act == "gate": partner, arrive = gate(db, ident, actor, line, ref, scene)
    if act == "reinforce":
        section = features.structure(db, ident, scene["feature"])
        require(section["hp"] is not None and section["hp_max"] <= 250, "that section has no recorded durability, or already the most the engine records")
        require(not db.execute("select 1 from feature where source=? and (subject_feature=? or owner=? and place=?)",
                               (ref["id"], section["id"], ident, section["place"])).fetchone(), "already reinforced, or this rune already holds a section")
    if act == "temper":
        from .professions import recipe
        project = actor.get("projects", {}).get(identifier(scene["project"]))
        require(project and project["status"] == "working" and "tempered" not in project, "name one working project")
        data = recipe(db, project["recipe"])
        require(data["production"]["type"] == "craft" and data["skill"] == "Smithing" and project["batch"] == 1
                and sum(c.record(db, o["entry"], c.GEAR)["mass_g"] for o in data["outputs"]) <= work["mass_g"], "one metal workpiece of up to 5 kg")

    # --- time or the action, then payment
    if work["time"] == "action":
        e.consume_turn(db, ident)
    elif work["time"] != "free":
        also = [(who, other)] if other is not None and other is not actor and other.get("life") != "dead" else []
        _, elapsed = e.timed_activity(db, ident, actor, work["time"], True, also)
        require(elapsed == work["time"], "interrupted before completion")
        line = eq.lot(actor, identifier(a["lot"]))
        if other is not None:
            require(atlas.colocated(db, [ident, who]) and (act == "stasis" or other.get("life") != "dead"), "the patient was lost")
    if energy["type"] == "charges": spend(db, line, ref)
    if energy["type"] == "personal_mana": actor["resources"]["mp"] -= energy["activation_mp"]
    actor["rest_until"] = None

    out = dict(effect=row["effect"], limits=row["limitations"])
    if act == "self":
        out.update(effect_id=lasting(db, ident, ident, ref, work["channel"], work["power"], work["seconds"], work["concentration"]), seconds=work["seconds"])
    elif act == "adapt":
        for (old,) in db.execute("select id from effect where caster=? and spell=?", (ident, ref["id"])).fetchall(): e.stop_effect(db, old)
        out.update(effect_id=lasting(db, ident, ident, ref, "check:environmental_" + scene["against"], work["power"], work["seconds"]), seconds=work["seconds"])
    elif act == "place":
        key = lasting(db, ident, ident, ref, place_channel(name, work), work["power"], work["seconds"], work["concentration"])
        features.create_dose(db, key, ref, ident, scene["at"], None, work["place"], None)
        out.update(effect_id=key, feature=key, seconds=work["seconds"], **work["place"])
    elif act == "step":
        out.update(moved_m=scene["distance_m"], provokes=False)
    elif act == "dread":
        from .creatures import resist
        held = resist(db, who, "SPI", work["dc"], scene.get("resistance"), "Resist the dread seal", rolls, against="fear")["met_dc"]
        lasting(db, ident, who, ref, lock, 0, work["lockout"])
        if not held: lasting(db, ident, who, ref, "condition:dread", 1, 6)
        out.update(resisted=held)
    elif act == "heal":
        raw = rolls.dice("Restorative binding", *work["dice"])
        if "injury_id" in scene:
            from .professions import mended
            mended(other, scene["injury_id"]); out["repaired"] = scene["injury_id"]
        out["healed"] = e.restore(db, who, other, {"op": "heal"}, raw, False)
        if work.get("stabilizes") and other.get("life") == "dying": e.set_life(db, who, other, "stable")
        if "linked" in work:
            t = work["linked"]
            for (old,) in db.execute("select id from effect where target=? and channel=?", (who, t["channel"])).fetchall(): e.stop_effect(db, old)
            out["linked"] = lasting(db, ident, who, ref, t["channel"], t["power"], t["seconds"])
        if other is not actor: e.save(db, who, other)
    elif act == "cone":
        out["targets"] = scorch(db, ident, actor, exposed, people, work, rolls)
    elif act == "disjoin":
        test = antimagic.contest(rolls, "Disjunction", work["control"], sum(basis[x] for x in ("attribute", "proficiency", "affinity", "modifier")))
        if test["succeeded"]: e.stop_effect(db, magic["id"])
        db.execute("insert into dispel_attempt values(?,?,?,?)", (ident, magic["id"], tried, "removed" if test["succeeded"] else "resisted"))
        out.update(dispelled=test["succeeded"], opposition=test)
    elif act == "stasis":
        key = lasting(db, ident, who, ref, "state:stasis", 1, work["seconds"])
        out.update(effect_id=key, seconds=work["seconds"])
    elif act == "reinforce":
        key = features.create_dose(db, None, ref, ident, section["label"], None, dict(durability_percent=200), section)
        db.execute("update feature set hp=hp*2,hp_max=hp_max*2 where id=?", (section["id"],))
        out["feature"] = key
    elif act == "temper":
        actor["projects"][scene["project"]]["tempered"] = True
    elif act == "gate":
        spend(db, eq.lot(actor, partner), ref)
    actor["carried_g"] = eq.mass(db, actor)
    c.clamp(db, actor, ident)
    e.save(db, ident, actor)
    if act == "gate":
        for traveller in scene["travellers"]: atlas.locate(db, traveller, arrive)
        out.update(arrived=scene["travellers"], open_seconds=60)
    return out


def exposure(db, ident, scene, work):
    """R-M8-01: the DM declares who is caught before any die; each rolls its own attack and damage."""
    from .atlas import colocated
    exposed = scene["exposed"]
    require(isinstance(exposed, list) and 1 <= len(exposed) <= 64, "declare the exposed creatures")
    people = {}
    for t in exposed:
        fields(t, ("target", "basis", "distance_m", "harm"), ("cover",))
        label(t["basis"]); integer(t["distance_m"], 0, work["size_m"])
        require(t["target"] != ident and t["target"] not in people, "each creature is exposed once, never the bearer")
        require(t.get("cover", "none") in e.COVER, "a totally covered creature cannot be exposed")
        people[t["target"]] = other = c.load(db, t["target"])
        e.living(other)
        e.harm_terms(t["harm"]); e.harm_for(db, other, t["harm"])
        require(t["harm"]["penetration"] == 0, "this heat does not penetrate armor")
    for x in scene.get("excluded", []):
        fields(x, ("target", "reason")); label(x["reason"])
        require(x["target"] not in people, "a creature cannot be both exposed and excluded")
    require(colocated(db, [ident, *people]), "exposed creature is not present")
    return exposed, people


def scorch(db, ident, actor, exposed, people, work, rolls):
    e.reveal(db, ident)
    pain, dreaded = e.afflictions(db, ident)
    out = {}
    for t in exposed:
        who, other = t["target"], people[t["target"]]
        dc = c.derived(db, other)["physical_defense"] + e.protection(db, who, "defense") + e.COVER[t.get("cover", "none")]
        # The item's own fixed +6: no attribute, proficiency, focus or mastery of the bearer.
        roll = rolls.check("Furnace scepter", "INT", 0, 0, work["accuracy"] - pain, dc, "attack", dis=dreaded or e.impaired(db, ident, False), who=actor)
        dreaded = False
        if not roll["hit"]:
            out[who] = {"hit": False}
            continue
        count, sides = work["dice"]
        raw = rolls.dice("Furnace heat", count * (1 + roll["double_base_dice"]), sides, 0)
        out[who] = {"hit": True, "damage": e.damage(db, who, other, raw, "fire", t["harm"], rolls, supernatural=True)}
        e.save(db, who, other)
    return out


def gate(db, ident, actor, line, ref, scene):
    """Threshold Gate: both fixtures are the owner's, both spend a charge, and named willing travellers cross."""
    from . import atlas
    from .bindings import energy_at
    partner = eq.lot(actor, identifier(scene["partner"]))
    require(partner is not line and ref in partner.get("enchants", ()) and partner.get("condition", 1) > 0
            and ref["id"] not in partner.get("disabled", {}), "the matching gate is not available")
    kind, _, at = eq.where(partner).partition("/")
    require(kind in SET_DOWN and at != actor["place"]["id"] and atlas.accessible(db, at), "the matching gate must stand open at another place")
    require(energy_at(db, partner, ref)["charges"] >= 1, "the matching gate has no charge")
    people = scene["travellers"]
    require(isinstance(people, list) and 1 <= len(people) <= 20 and len(set(people)) == len(people), "name the willing travellers")
    for who in people:
        e.living(actor if who == ident else c.load(db, who))
        require(not e.movement_held(db, who), "release the hold first")
    require(atlas.colocated(db, [ident, *people]), "a traveller is not present")
    return eq.identity(partner), at


def released(db, ident, line, only=None):
    """The item was taken off, moved, handed over or unbound: what it was sustaining ends."""
    from . import features
    for ref in line.get("enchants", ()):
        work = WORKS.get(ref["id"][8:])
        if not work or work["form"] not in ENDS_WITH_ITEM or work["kind"] != "scene" or only is not None and ref != only:
            continue
        for (key,) in db.execute("select id from effect where caster=? and spell=? and channel not like 'linked:%'", (ident, ref["id"])).fetchall():
            e.stop_effect(db, key)
        for f in db.execute("select * from feature where owner=? and source=? and effect is null", (ident, ref["id"])).fetchall():
            features.destroy(db, f)


def unreinforce(db, feature):
    """A foundation rune's section returns to its own durability, keeping its share of the damage."""
    db.execute("update feature set hp=(hp+1)/2,hp_max=hp_max/2 where id=?", (feature["subject_feature"],))


# --- audit -----------------------------------------------------------------------------------------------------------

def audit_effect(db, row):
    work, _ = source(db, {"id": row["spell"], "version": row["version"]})
    name, act, channel = row["spell"][8:], work.get("act"), row["channel"]
    terms = (channel, row["power"], row["concentration"])
    mine = row["caster"] == row["target"]
    good = {"self": lambda: mine and terms == (work["channel"], work["power"], int(work["concentration"])),
            "place": lambda: mine and terms == (place_channel(name, work), work["power"], int(work["concentration"]))
                     and db.execute("select 1 from feature where effect=? and kind='enclosure'", (row["id"],)).fetchone(),
            "adapt": lambda: mine and channel in ("check:environmental_heat", "check:environmental_cold") and terms[1:] == (work["power"], 0),
            "dread": lambda: not mine and (terms == ("condition:dread", 1, 0) or channel.startswith("lockout:") and terms[1:] == (0, 0)),
            "heal": lambda: "linked" in work and terms == (work["linked"]["channel"], work["linked"]["power"], 0),
            "stasis": lambda: not mine and terms == ("state:stasis", 1, 0)}.get(act)
    require(good and good(), "effect does not match its enchantment")


def audit_feature(db, f, terms, effect):
    work, _ = source(db, {"id": f["source"], "version": f["source_version"]})
    require(f["origin"] == "dm" and f["owner"] and f["hold"] is None and f["subject_actor"] is None and f["dr"] == 0 and f["hp"] is None,
            "invalid enchantment at a place")
    if work.get("act") == "place":
        require(effect and f["effect"] == f["id"] and terms == work["place"] and f["subject_feature"] is None
                and (effect["spell"], effect["version"]) == (f["source"], f["source_version"]) and effect["caster"] == f["owner"], "invalid enchantment at a place")
    else:
        section = db.execute("select * from feature where id=?", (f["subject_feature"],)).fetchone()
        require(work.get("act") == "reinforce" and effect is None and terms == dict(durability_percent=200)
                and section and section["kind"] == "object" and section["place"] == f["place"] and section["hp_max"] % 2 == 0, "invalid reinforcement")


def dispatch(db, a, aid, slot, rolls):
    boolean(a.get("public"))
    out = use(db, a, rolls)
    if rolls.records:
        from .adjudication import projection
        db.execute("insert into dice values(?,?,?,?)", (aid, slot, k.encode(a), k.encode(rolls.records)))
        if a["public"]: out["rolls"] = projection(rolls.records, {})
    return out if a["public"] else {"concealed": True}
