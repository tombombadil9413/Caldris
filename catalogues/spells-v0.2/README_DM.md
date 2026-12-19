# Caldris 6.0 — DM-only spell catalogue v0.2

**Spoiler warning: this package contains undiscovered spells, mastery effects and mechanics. Do not expose its contents in player-facing outputs.**

320 authored entries: 240 core (30 per current), 40 hybrids and 40 minor techniques. Existing Umbra/Radiance entries retained with common visibility and current metadata. This is an authoring draft, not an executable engine-ready catalogue.

## Codex integration
Read the approved master specification first. Convert these records into the final schema with exact effect operations, targeting, geometry, durations, costs, reaction triggers, and defenses. Preserve authored intent and IDs; report contradictions and pending decisions rather than silently changing rules. Use approved dice generation, effect stacking, INT eligibility, affinity, hybrid and mastery rules. No universal casting roll. No ninth current, resurrection, mana creation loops, or vitality lockout bypass. Validate bounds of direct and recurring effects; test representative builds and spell combinations before campaign activation. Unresolved rule references (D01–D18) refer to the master specification. Spell-specific ranges and durations are design defaults subject to review. Minor effects are cosmetic, not a paid-spell bypass. Major ritual material specifications, exact effect semantics and balance remain pending.

Player-facing interfaces must expose only appropriately discovered spell names/details; character creation may show eligible starting choices. Files are owner-accessible, not technically encrypted or hidden.

Structural validation is recorded in VALIDATION_REPORT.json. No final-schema, combat simulation or runtime balance validation is claimed.
