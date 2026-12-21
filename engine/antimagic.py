"""Round two A3: anti-magic under R-M8-05/06. Pinned opposition basis of persistent magic, Dispel and Greater
Dispel against one observed ongoing effect, and Counterspell as a declared reaction to a live cast.

Opposition is a genuine contest: challenger d20 + effective INT + current proficiency + affinity (2) + explicit
modifiers against the originating magic's pinned terms (a dispel) or its caster's live terms (a counterspell).
Ties favor the existing magic. Nothing is reconstructed for effects without a pinned basis: they cannot be dispelled.
Observation is a native sensory result (an active magical sense in range; a manifest cast) or typed DM attestation.
"""
from pathlib import Path
from . import characters as c, kernel as k
from .resolution import fields, integer, label, require

SCHEMA = Path(__file__).with_name("m84-schema.sql")
MANIFEST = ("apparent", "overt", "spectacular")   # a cast perceptible without a magical sense; subtle is not


def pin_basis(db, effect, entry, plan, modifier=0):
    """Record the originating magic's opposition terms when a spell creates a persistent effect."""
    db.execute("INSERT INTO effect_basis VALUES(?,?,?,?,?,?,?)",
               (effect, entry["tier"], plan["stat"]["INT"], plan["prof"], 2 * int(plan["affinity"]), modifier,
                k.encode(sorted(entry["currents"]))))


def challenger(plan):
    return plan["stat"]["INT"] + plan["prof"] + 2 * int(plan["affinity"]) + plan["antimagic"].get("modifier", 0)


def contest(rolls, why, attack, defense):
    """Two d20 totals; ties favor the existing magic (D01)."""
    a = rolls.dice(why + " (challenger)", 1, 20, attack)
    d = rolls.dice(why + " (opposing magic)", 1, 20, defense)
    return {"challenger": a, "opposing": d, "succeeded": a > d}


def observed(db, who, how, distance, live_cast):
    """An ongoing effect is observed through an active magical sense that reaches it; a live cast through its
    authored manifestation; either through typed DM attestation (authenticated before replay by the kernel)."""
    require(how in (("manifest", "attested") if live_cast else ("sense", "attested")), "declare how the magic is observed")
    if how == "sense":
        require(db.execute("SELECT 1 FROM effect WHERE target=? AND channel='sense:active_magic' AND power>=?",
                           (who, distance)).fetchone(), "no native sensory result reaches this magic")


def anchor(db, effect):
    """The authoritative location of a dispellable effect (QA-P2-01 audit). Every basis-pinned effect is one of:
    a zone (fixed at the zone's place; its effect row names the caster), a seal or other feature-bound effect (the
    feature and, for a seal, its subject container; its effect row also names the caster), or an effect on a creature
    (its target). A zone or seal channel without its anchor row, or a seal whose container disagrees, fails closed.
    Returns ("place", place key) or ("actor", id)."""
    import json
    zone = db.execute("SELECT place FROM zone WHERE effect=?", (effect["id"],)).fetchone()
    feature = db.execute("SELECT * FROM feature WHERE effect=?", (effect["id"],)).fetchone()
    require(not (zone and feature), "inconsistent effect anchor")
    if zone:
        place = json.loads(zone["place"])
        return "zone", (place["id"], place["version"])
    if feature:
        spot = feature["place"]
        if feature["subject_feature"] is not None:
            container = db.execute("SELECT place FROM feature WHERE id=?", (feature["subject_feature"],)).fetchone()
            require(container and container["place"] == spot, "inconsistent effect anchor")
        if feature["subject_actor"] is not None:
            return "actor", feature["subject_actor"]
        return "feature", spot
    require(not effect["channel"].startswith(("zone:", "seal:")), "missing effect anchor")
    return "actor", effect["target"]


def anchored(db, ident, effect):
    """The dispeller must actually be where the effect is anchored: same place (or shared travel encounter) as an
    affected creature, at a zone's fixed place, or where a sealed container or other feature is. Sensory reach and
    DM attestation never create presence."""
    from .atlas import presence, together
    from .features import where
    kind, spot = anchor(db, effect)
    if kind == "actor":
        together(db, [ident, spot])
    elif kind == "zone":
        here = presence(db, ident)
        require(here["kind"] == "place" and (here["place"], here["version"]) == spot,
                "the effect is not where the dispeller is")
    else:
        require(where(db, ident) == spot, "the effect is not where the dispeller is")


def dispel(db, a, rolls):
    """Dispel or Greater Dispel against one observed effect instance with a pinned basis (R-M8-06 (b)-(d))."""
    from . import encounter as e
    fields(a, ("op", "actor", "effect_id", "spell", "distance_m", "requirements", "vitality", "public", "observed"),
           ("reservoirs", "circumstance"))
    ident = a["actor"]
    caster = c.load(db, ident)
    e.living(caster, True)
    ref = a["spell"]
    entry = c.record(db, ref, {"spell"})
    plan = e.spell_plan(db, a, caster, ref, entry)
    mode = plan.get("antimagic")
    require(mode and mode["mode"] == "dispel", "this spell does not dispel")
    effect = db.execute("SELECT * FROM effect WHERE id=?", (label(a["effect_id"]),)).fetchone()
    require(effect, "unknown active effect")
    basis = db.execute("SELECT * FROM effect_basis WHERE effect=?", (effect["id"],)).fetchone()
    require(basis, "this magic has no pinned opposition basis")   # legacy, creature, item or dose effects
    require(basis["tier"] <= mode["max_tier"], "beyond this dispel's reach")
    anchored(db, ident, effect)   # QA-P2-01: effective presence with the effect's anchor, before sense, payment or RNG
    observed(db, ident, a["observed"], integer(a["distance_m"]), False)
    n = integer(a.get("circumstance", 0), 0, 1000)
    tried = db.execute("SELECT count(*) FROM dispel_attempt WHERE dispeller=? AND effect=?", (ident, effect["id"])).fetchone()[0]
    require(n == tried, "already attempted: a new attempt needs a DM-recorded change of circumstances")
    price = plan["cost"]
    reservoirs = a.get("reservoirs", [])
    _, remainder = e.reservoir_draws(db, caster, reservoirs, price)
    life = 2 * max(0, remainder - caster["resources"]["mp"])
    require(life < caster["resources"]["hp"] and (not life or a["vitality"] is True), "insufficient authorized payment")
    e.consume_turn(db, ident)
    payment = e.pay(db, ident, caster, price, a["vitality"], reservoirs)
    defense = basis["attribute"] + basis["proficiency"] + basis["affinity"] + basis["modifier"]
    out = contest(rolls, "Dispel", challenger(plan), defense)
    if out["succeeded"]:
        e.stop_effect(db, effect["id"])
    db.execute("INSERT INTO dispel_attempt VALUES(?,?,?,?)", (ident, effect["id"], n, "removed" if out["succeeded"] else "resisted"))
    caster["rest_until"] = None
    e.save(db, ident, caster)
    return {"applied": out["succeeded"], "payment": payment, "opposition": out, "effect_id": effect["id"]}


def prepare_counter(db, spec, source, entry, plan):
    """Validate a declared counterspell against a live cast before any RNG of either side (R-M8-06 (a))."""
    from . import encounter as e
    fields(spec, ("caster", "spell", "distance_m", "requirements", "vitality", "observed"), ("reservoirs",))
    who = spec["caster"]
    require(who != source, "a caster cannot counter their own spell")
    from .atlas import together
    together(db, [who, source])   # QA-P2-01: a claimed distance is not presence; same place or shared travel encounter
    counter = c.load(db, who)
    e.living(counter, True)
    ref = spec["spell"]
    centry = c.record(db, ref, {"spell"})
    cplan = e.spell_plan(db, spec, counter, ref, centry)
    require((cplan.get("antimagic") or {}).get("mode") == "counter", "this spell does not counter")
    require(spec["observed"] != "manifest" or entry["authored"].get("manifestation") in MANIFEST,
            "this cast is not manifest; attest how it is observed")
    if spec["observed"] == "manifest":
        require(not e.impaired(db, who, True), "the counterspeller cannot perceive the cast")
    observed(db, who, spec["observed"], integer(spec["distance_m"]), True)
    e.turn_available(db, who, True)   # in battle the counterspeller's reaction must be available
    reservoirs = spec.get("reservoirs", [])
    _, remainder = e.reservoir_draws(db, counter, reservoirs, cplan["cost"])
    life = 2 * max(0, remainder - counter["resources"]["mp"])
    require(life < counter["resources"]["hp"] and (not life or spec["vitality"] is True), "insufficient authorized payment")
    return dict(who=who, actor=counter, plan=cplan, reservoirs=reservoirs, vitality=spec["vitality"], spell=ref)


def resolve_counter(db, prepared, plan, rolls):
    """Both sides spend; the contest uses the interrupted caster's live terms."""
    from . import encounter as e
    who, counter = prepared["who"], prepared["actor"]
    e.consume_turn(db, who, True)
    payment = e.pay(db, who, counter, prepared["plan"]["cost"], prepared["vitality"], prepared["reservoirs"])
    live = plan["stat"]["INT"] + plan["prof"] + 2 * int(plan["affinity"])
    out = contest(rolls, "Counterspell", challenger(prepared["plan"]), live)
    counter["rest_until"] = None
    e.save(db, who, counter)
    return dict(out, caster=who, spell=prepared["spell"], payment=payment)


def upgrade(db):
    """Schema 10 to 11 for a verified M8.3 save. No basis is reconstructed for existing effects (R-M8-06 (c))."""
    require(db.execute("PRAGMA user_version").fetchone()[0] == 10, "schema 11 upgrade needs a schema 10 save")
    # The Stream B branch installed its workshop relations on top of schema 10. That intermediate layout was never an
    # approved format, and no schema 10 save of the accepted M8.3 chain has these relations: refuse it explicitly.
    present = [r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name IN "
                                        "('fixed_facility','facility_grant','facility_claim','zone','zone_hit',"
                                        "'effect_basis','dispel_attempt')")]
    require(not present, "unapproved intermediate layout: a schema 10 save already holds " + ", ".join(sorted(present)))
    db.executescript(SCHEMA.read_text())
    db.commit()


def audit(db):
    """Every basis names a live spell effect of that tier; attempts name actors; the facility relations stay empty
    until their Stream B handler is integrated."""
    for r in db.execute("SELECT b.*,e.spell,e.version FROM effect_basis b JOIN effect e ON e.id=b.effect").fetchall():
        entry = c.record(db, {"id": r["spell"], "version": r["version"]}, {"spell"})
        require(r["tier"] == entry["tier"] and r["currents"] == k.encode(sorted(entry["currents"])), "effect basis mismatch")
    require(db.execute("SELECT count(*) FROM effect_basis").fetchone()[0] ==
            db.execute("SELECT count(*) FROM effect_basis b JOIN effect e ON e.id=b.effect").fetchone()[0], "orphan effect basis")
    from . import professions
    professions.audit_facilities(db)   # integration: the installed handler audits claims, grants, projects and capacity
