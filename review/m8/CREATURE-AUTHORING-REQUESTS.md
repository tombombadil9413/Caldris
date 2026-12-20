# Creature authoring requests (for creative review)

Claude Code, 2026-12-20. This file lists exact pinned rows from `review/Caldris-Final-Catalogue-Additions-v0.1.zip`, as ChatGPT's retest disposition requested. It proposes no new terms: each facet stays blocked or fails closed until a revised row or a ruling arrives. The pins are the digests in `catalogues/m6-pins.json`, and a revised row needs a new pin.

## 1. Modes without an authored speed (R-M8-08 d)
For these rows, a mode is named, or implied by "Aquatic", with no figure for the other modes. Ground movement is refused for all of them. Where a land speed is intended, please author it, for example "ground movement N m".

| Row | Source pin (sha256) | movement_m | special_abilities_text | Attack block |
|---|---|---|---|---|
| `creature.giant_bat` | `1882df71b956…` | 16 | Flight; acoustic echolocation within 20 m, blocked by sound suppression. | Bite: 1d6 piercing, physical_attack, STR + Unarmed 2, reach 1 m, 0 MP |
| `creature.thunderhawk` | `a95ad2cbc321…` | 20 | Flight; Storm: action 15 m lightning attack INT+Storm rank 3 vs magical resistance, 2d6+SPI lightning, 4 MP. | Talon: 1d8 piercing, magical_attack, INT + current:Storm 3, reach 2 m, 4 MP |
| `creature.sunwing` | `bad7c3ef1168…` | 16 | Flight; Radiance: action heal willing touched living creature 1d6+SPI HP, 2 MP; recoverable cap applies. | Beak: 1d6 piercing, physical_attack, STR + Unarmed 2, reach 2 m, 0 MP |
| `creature.sable_moth_swarm` | `efcb71d7eb73…` | 12 | Flight; Umbra: adjacent area visually obscured while swarm spends action, 2 MP per round; area damage affects swarm normally. | Dust cloud: 1d6 bludgeoning, physical_attack, STR + Unarmed 2, reach 1 m, 0 MP |
| `creature.storm_elemental` | `fb20747d034c…` | 20 | Nonliving; flight; immune lightning; attack INT+Storm rank 4 vs magical resistance, 2 MP. | Lightning lash: 2d8 lightning, magical_attack, INT + current:Storm 4, reach 5 m, 2 MP |
| `creature.wraith` | `a51520680b8d…` | 12 | Nonliving; flight; resistance to ordinary physical damage; may pass thin nonwarded walls at half move, cannot end inside. | Chill touch: 2d6 cold, physical_attack, STR + Unarmed 3, reach 2 m, 0 MP |
| `creature.paper_familiar` | `a2c094736e6e…` | 8 | Nonliving; flight 8 m; vulnerable fire and water damage; carries one page only. | Paper cut: 1d4 slashing, physical_attack, STR + Unarmed 1, reach 1 m, 0 MP |
| `creature.abyssal_leviathan` | `6b48330e7e60…` | 20 | Aquatic; Storm action pressure wave within 8 m VIT DC22 or displaced 5 m and take 3d6 blunt, success half damage no displacement, 11 MP. | Jaw: 4d10 piercing, physical_attack, STR + Unarmed 5, reach 5 m, 0 MP |
| `creature.shark` | `a8c89330afc7…` | 16 | Aquatic; detects blood in nearby water when currents carry it. | Bite: 1d10 piercing, physical_attack, STR + Unarmed 2, reach 2 m, 0 MP |
| `creature.reef_kraken` | `9c00ad7c9a6d…` | 16 | Aquatic; action sweep two distinct targets within 5 m, 4 SP; grapples using Athletics rank4; cannot use arms for infinite reactions. | Tentacle: 2d10 bludgeoning, physical_attack, STR + Unarmed 4, reach 5 m, 0 MP |
| `creature.whisper_ray` | `711ef9dbc2e1…` | 14 | Aquatic; Storm: detect nearby movement through water vibrations within 10 m, not across barriers. | Tail: 1d6 bludgeoning, physical_attack, STR + Unarmed 2, reach 2 m, 0 MP |
| `creature.world_turtle` | `550aa400d213…` | 12 | Aquatic; shell DR8 only where shell protects; exposed head and limbs DR2 on justified called strike; no invulnerability. | Bite: 4d10 piercing, physical_attack, STR + Unarmed 4, reach 5 m, 0 MP |

Two questions matter most. Does the world turtle or reef kraken have any land movement? And do the paper familiar's "flight 8 m" and `movement_m` 8 describe the same mode?

## 2. Night owl: a scope that needs a mode the row does not author
"Stealth rank 4 in flight" needs flight, but the row names no flight mode or speed. Its 18 m is the only speed, so the scope is refused (it fails closed). Please author "Flight N m" if flight is intended.

| Row | Source pin (sha256) | movement_m | special_abilities_text | Attack block |
|---|---|---|---|---|
| `creature.night_owl` | `a00ba1c599b3…` | 18 | Umbra: sees ordinary darkness 30 m; Stealth rank 4 in flight. | Talon: 1d6 piercing, physical_attack, STR + Unarmed 2, reach 1 m, 0 MP |

## 3. Shade elemental: conditional incorporeality (R-M8-08 e)
"Physical resistance while incorporeal" stays blocked (C-STATE). Please provide one of two things: when it is incorporeal (entry, exit and default), or confirmation that it is always incorporeal.

| Row | Source pin (sha256) | movement_m | special_abilities_text | Attack block |
|---|---|---|---|---|
| `creature.shade_elemental` | `8e7307946299…` | 12 | Umbra: lash is an illusory assault, use INT+Umbra rank 3 vs magical resistance; disadvantage next action on hit; 2 MP; physical resistance while incorporeal. | Shadow lash: 0d0 none, magical_attack, INT + current:Umbra 3, reach 2 m, 2 MP |

## 4. Attack blocks that contradict their prose (AUTH-CONFLICT)
The attack block names a physical bite or talon but gives it the prose ability's magical terms. Please revise each row so the physical attack (STR or AGI, Unarmed, no MP) and the magical ability are separate.

| Row | Source pin (sha256) | movement_m | special_abilities_text | Attack block |
|---|---|---|---|---|
| `creature.ember_hound` | `25ce8a508be4…` | 14 | Fire resistance; Flame: action ranged 10 m flame attack INT+Flame rank 3 vs magical resistance, 2d6+SPI fire; 4 MP. | Bite: 1d8 piercing, magical_attack, INT + current:Flame 3, reach 2 m, 4 MP |
| `creature.thunderhawk` | `a95ad2cbc321…` | 20 | Flight; Storm: action 15 m lightning attack INT+Storm rank 3 vs magical resistance, 2d6+SPI lightning, 4 MP. | Talon: 1d8 piercing, magical_attack, INT + current:Storm 3, reach 2 m, 4 MP |

## 5. Nonliving bodies at 0 HP (C-LIFE)
There are 28 rows with `living: false`, by category:
- **construct:** bronze_guard, clay_servant, clockwork_hound, crystal_sentinel, iron_golem, obsidian_sentinel, paper_familiar, stone_golem, weaver_automaton, wood_sentinel
- **elemental:** arcane_elemental, flame_elemental, frost_elemental, radiant_elemental, stone_elemental, storm_elemental
- **legendary:** astral_colossus
- **monstrosity:** salt_horror
- **undead:** armored_skeleton, bone_colossus, crypt_oracle, drowned_dead, ghoul, revenant, skeleton, wight, wraith, zombie

For each category, please give its life state at 0 HP: destroyed, inert or dormant, or reconstituting (with its terms). Until then the engine uses the ordinary 18 s lethal window, which nothing can stabilize, since Mend and medicine are refused. That interim path is not a complete rule. The shade elemental is `living: true`, and the three living plants are unaffected.
