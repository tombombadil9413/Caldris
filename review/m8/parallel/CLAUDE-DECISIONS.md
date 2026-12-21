# Stream A decision queue (Claude)

Append-only. Branch `m8-completion-claude`, common base `8d5e4b9`. Spell ids are rows of `dm/Caldris-v0.2.zip`
(`20b497bf…`). Nothing here is a ruling. Every gated facet stays refused, before payment or dice, until the player
rules.

Each entry gives:
- the exact source;
- the existing decision;
- the readings;
- a recommendation;
- the coverage affected;
- the dependency;
- whether it is a prerequisite to a broad cohort.

## Carried from M8.3 (still unapproved)

- **Q-M83-01 · Glacial Spear against an Ice Prison feature.**
  - Source: `frost.glacial_spear` "armor penetration 2 against physical ice component only".
  - Existing decision: R-M8-02 left the component undefined, so it never applies.
  - Readings:
    - (a) an ice-prison feature is a physical ice component;
    - (b) it is not, until a component is defined.
  - Recommend (b). With feature DR 0 the difference is nil.
  - Affects 2 rows. Not a cohort prerequisite.
- **Q-M83-02 · Comfort and attack rolls.**
  - Source: `radiance.comfort` "reduce pain-related check penalty by 1".
  - Readings:
    - (a) checks only (implemented);
    - (b) also the pain penalty on attack rolls.
  - Recommend (a). Affects 2 rows. Not a prerequisite.
- **Q-M83-03 · Animal Vigor eligibility.** Superseded in part by DECISIONS `3cc8751`: a living-creature test is not
  sufficient and no category substitution is approved.
  - Source: `verdance.animal_vigor` target "one willing animal touched". `verdance.animal_scout` ("one willing
    ordinary animal touched"), `verdance.beast_rapport` and `verdance.calm_animal` ("ordinary animal") need the
    same test.
  - Status: gated in `102d224`, refused before payment.
  - Readings:
    - (a) an authored per-creature "animal" marker (the creature catalogue has none today; `category` and
      `intelligence_label` are not that marker);
    - (b) a per-cast DM declaration that the subject is an animal;
    - (c) a named list of creature ids.
  - Recommend (a): a source amendment adding an `animal`/`ordinary_animal` tag to the creature rows that qualify.
    Then all four spells share one eligibility test. (b) is the weakest because it moves a source fact into
    adjudication.
  - Affects 4 rows. Prerequisite to the animal cohort.

## New in Stream A

- **Q-S-01 · Minor techniques in battle.**
  - Source: master spec VII.8 "Minor (immediate), standard (one action/few seconds)…"; every minor row says
    `casting_time: immediate`.
  - Existing decision: none on the turn economy.
  - Readings:
    - (a) immediate costs nothing in the turn;
    - (b) it uses the action like a standard spell;
    - (c) once per turn, without the action.
  - Implemented: all 40 minor techniques run out of battle (free, no roll, no state). In battle they are refused
    before any change.
  - Recommend (a). The rows are cosmetic, with "no meaningful combat … advantage". A per-turn limit is unnecessary
    while no mechanical consequence exists.
  - Affects 40 rows (in battle only). Not a prerequisite.
- **Q-S-02 · Consumers for retaliation and scoped hostile check penalties.** This is a declaration-order
  question, not a rule change.
  - Sources:
    - `flame.fire_shield`: "first adjacent melee hit against caster each round deals 1d4 fire to attacker";
    - `storm.thunderclap`: "hit targets suffer -2 hearing checks for one round";
    - `flame.flare`: "-2 on sight-dependent checks until end of next turn".
  - Fire Shield's retaliation needs the attacker's harm terms (D08 DR, susceptibility, traits) declared before
    the attack's RNG, and a once-per-round marker.
  - The penalties need a hostile scoped check penalty: a skill or sense scope, not the global `pain`.
  - Implemented: Fire Shield's fire DR and Thunderclap's damage. The retaliation and the hearing penalty are
    blocked facets. Omitting them only withholds a benefit from the caster.
  - Recommend:
    - retaliation: the attack call carries an optional `retaliation_harm` for the attacker, declared with the
      attack;
    - penalties: a closed hostile `check_penalty` condition with an authored scope and the round expiry the
      engine already has.
  - Affects 3 rows. Not a prerequisite.
- **Q-S-03 · Bonus recovery "at next qualifying rest".**
  - Sources:
    - `verdance.accelerate_recovery` (duration 8h, "Increase ordinary natural HP recovery on next qualifying rest
      by 1d6+SPI");
    - `verdance.tissue_renewal` (24h);
    - `hybrid.accelerated_regeneration` (8h);
    - `hybrid.restorative_garden` (7d), `hybrid.sanctuary_of_renewal` (7d).
  - Conflicts:
    - An 8h effect expires exactly as an 8h rest completes. Does the rest have to start, or to complete, within
      the duration?
    - Does D02's injury-limited recovery also cap the bonus?
    - Is the die rolled at casting or when the rest completes?
  - Recommend:
    - the rest must start within the duration;
    - the bonus is rolled when the qualifying block completes;
    - the bonus is inside the D02 injury cap.
  - All five rows are also rituals (Q-S-04).
  - Affects 5 rows. Prerequisite to the recovery cohort.
- **Q-S-04 · Ritual casting time.**
  - Source: VII.8 "ritual (minutes to days)… Rituals may require preparation, components, location and
    participants". 58 staged rows have `casting_time` "Nm ritual" / "ritual N h".
  - Existing: the engine has world-time advance and safe-rest interruption, but no ritual casting.
  - Readings for interruption:
    - (a) the ritual advances world time as one terminal activity, and an interruption spends nothing;
    - (b) an interruption spends the MP;
    - (c) the DM settles it per ritual.
  - Also open: whether "prepared site and appropriate materials" consume any item. That is item-side and needs a
    Codex interface.
  - Recommend (a). Materials stay a declared requirement with no consumption until rows author quantities.
  - Affects 58 rows. Prerequisite to the ritual cohort.
- **Q-S-05 · Injury scope of Restoration and Regenerate.**
  - Sources:
    - `radiance.restoration`: "repair one identified severe anatomical or functional injury where tissue remains
      reconstructible";
    - `radiance.regenerate`: "Reconstruct one identified missing limb, organ…".
  - The engine's injury types are acute, hemorrhage, structural and catastrophic. D02 leaves "catastrophic injury
    vs greater restoration" open.
  - Readings for Restoration:
    - (a) structural, plus catastrophic where the DM declares the tissue reconstructible;
    - (b) structural only.
  - Recommend (a) for Restoration, together with a D02 ruling. Regenerate needs a "missing anatomy" injury
    marker, which the engine lacks.
  - Affects 2 rows, and these are also rituals (Q-S-04).
- **Q-S-06 · Linked-check bonuses granted through an object or a patient.**
  - Sources, all "+2 to linked … check":
    - `verdance.natural_splint`;
    - `flame.tempered_steel`, `stone.crystal_prism`, `verdance.graft`, `hybrid.sterile_hearth`,
      `hybrid.forge_of_embers`, `hybrid.sanctuary_of_renewal`.
  - Conflict: the existing check modifier binds to the creature that makes the check. Here the spell's target is
    a workpiece or a patient, and another person makes the check.
  - Readings:
    - (a) the bonus binds to the next qualifying check made on that subject, by anyone;
    - (b) it binds to the caster's own linked check only.
  - Recommend (a), expended on use. For production checks this needs a Codex-owned call site, which is offered in
    CLAUDE-INTERFACES.md.
  - Affects 7 rows. Prerequisite to the linked-craft cohort.
- **Q-S-07 · Well Read: "not … instruction time".**
  - Source: `perk.int.well_read` "Multiply spell-learning and deliberate theoretical skill-study progress per hour
    by 1.25 after ordinary method and INT multipliers; not practical practice, instruction time or original
    research".
  - `study_spell` has four methods: independent, qualified, master and incomplete.
  - Readings:
    - (a) qualified and master are instruction time, so the multiplier applies only to independent and incomplete
      study;
    - (b) "instruction time" means time a teacher spends, so every method's study hours qualify.
  - Separately, there is no consumer for deliberate theoretical study of nonmagical skills (a `train` action
    exists, but it does not separate theory from practice). This affects Well Read and `perk.int.polymath`.
  - Recommend (a). Polymath stays pending until theoretical skill study is authored.
  - Affects 2 rows. Prerequisite for `perk.int.perfect_understanding`, whose spell facet is implemented (it is
    locked behind Polymath).
- **Q-S-08 · Mundane original research.**
  - Source: `perk.int.experimental_mind` and `perk.int.master_researcher` ("original magical or mundane research").
  - The magical facets are implemented on the existing `research` action: theory-stage +2, and research time
    credited at 150%.
  - No mundane research activity exists, so the mundane facet stays blocked (C-RESEARCH). Both perks are therefore
    partial, and Spell Architect, Arcane Innovator and Archmage are locked behind Experimental Mind, although each
    of them is fully executable.
  - Readings:
    - (a) keep the chain locked until mundane research is authored;
    - (b) rule that the magical facet satisfies the prerequisite for acquisition, with the mundane facet still
      refused.
  - Recommend (b), which is the player's call. It would make 5 perks purchasable without inventing a mundane
    research rule.
  - Affects 5 rows. Prerequisite to the magic-perk chain.
