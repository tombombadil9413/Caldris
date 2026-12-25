# CALDRIS 6.0 — Master implementation specification

**Status:** Player-approved design baseline; implementation and catalogue production outstanding.  
**Date:** 19 December 2026  
**Audience:** Codex (engine implementer), ChatGPT (campaign author and DM), player (design authority).

## 0. Authority, scope, and delivery contract

Build a reusable, classless, persistent fantasy RPG played through ChatGPT, backed by portable Python and SQLite. This is not a standalone game or a continuation of Sophia's isekai campaign. Sophia's campaign is retired and may be archived separately; no character, plot, world-state, rules or item migration is required. A new campaign and character are created from scratch. Existing candidate code is not an approved implementation; reuse only where it satisfies this specification and tests. Do not overwrite or modify the retired campaign.

ChatGPT authors core creative catalogues and new campaign worlds, then serves as DM. Codex builds reusable mechanics, schemas, importers, validators, map tools and persistence. The player approves material rules changes. Codex may identify problems, propose solutions and implement approved decisions, but must not silently simplify, replace or invent core rules. Numerical examples labelled illustrative are not final catalogue entries. Where implementation details are unspecified, use a documented proposal and request approval before treating it as a rule; do not block unrelated work. The latest explicit amendment overrides earlier proposals. The decision register at the end identifies unresolved mechanics and reconciliation points.

### Non-negotiable priorities

- Player agency, persistent consequences, no protagonist privileges, no forced main quest, no enemy level scaling, no fudged dice.
- Genuine physical injury represented by HP; extraordinary circumstances can bypass ordinary combat damage. True death is irreversible. Reloading is a player choice, not an in-world resurrection.
- Eight and only eight magical currents; hybrid magic is permitted. Known ordinary spells cast reliably without a universal casting check.
- Classless character growth through six attributes, skills, perk trees, equipment and choices; professions are valid entire playstyles.
- World and narrative depth must not translate into routine turn processing overhead. No routine global scans; use indexed, event-driven, contextual processing. Do not treat conversation memory as state.
- Campaign creation and major narrative authorship prioritize quality over speed; ordinary gameplay prioritizes responsiveness. Initialization and authorship must support resumable checkpoints, not unattended background work or promises of future delivery.
- Ordinary gameplay narration typically 1–3 substantial literary paragraphs, distinct voices, natural dialogue, no narration of unchosen player speech, action, emotion or thought. Administration stays invisible unless a decision or error matters.

## I. Character architecture

Six direct attribute modifiers (natural range −3…+7; 0 ordinary; above +7 only effective equipment or exceptional narrative effects). STR physical power/melee/carry; AGI dexterity/evasion/precision/reflex; VIT health/endurance/physical resilience; INT reasoning/magical aptitude/learning/control; SPI magical potency/mana/concentration/willpower/supernatural resistance; CHA influence. No classes. Attributes gate perks but do not grant perks automatically. Perks independently purchased; passive, active, reactive, conditional and transformative talents with branching prerequisites and hybrids (XIV). Ordinary attempts not locked behind perks unless the ability fundamentally requires specialized training or magic.

## II. Resolution and dice

Use d20 + applicable attribute + applicable proficiency + modifiers ≥ DC. Only roll for consequential uncertainty. Establish DC, risks and modifiers before rolling. No routine rolls, invented rolls, fudging or unapproved rerolls. Use an engine RNG and audit records; expose rolls when not secret. DC baseline 5 trivial, 10 easy, 15 moderate, 20 hard, 25 exceptional, 30 master, 35 legendary, 40+ supernatural. Difficulty is task-based, not player-level-based.

| Margin (total − DC) | General outcome |
|---|---|
| ≤−10 | Severe failure |
| −9…−5 | Failure |
| −4…−1 | Near success (not automatic success) |
| 0…4 | Success |
| 5…9 | Exceptional success |
| ≥10 | Extraordinary success |

Natural 20 improves degree by one; natural 1 worsens it by one, bounded by the scale and feasibility. Standard combat attacks are an exception (VI). Advantage/disadvantage rolls two d20 and takes high/low; does not stack; cancels when both apply. Opposed checks use appropriate modifiers on both sides; ties favor defender/existing situation. Passive score 10 + modifiers for routine opposition where applicable. Example: grapple STR vs STR/AGI; pickpocket AGI vs INT; deception CHA vs INT; intimidation CHA vs SPI; domination SPI vs SPI; stealth AGI vs INT. The engine supports task-specific attribute/skill pairing rather than assuming one immutable pairing per skill.

## III. Skills and proficiency

| Rank | Modifier | SXP required to reach this rank from previous rank |
|---|---:|---:|
| Untrained | 0 | 0 |
| Novice | 1 | 25 |
| Apprentice | 2 | 50 |
| Journeyman | 3 | 100 |
| Expert | 4 | 200 |
| Master | 5 | 400 |
| Grandmaster | 6 | 800 |

Costs are incremental; cumulative thresholds 0,25,75,175,375,775,1575. SXP per skill/current, independent of character XP. 1 meaningful routine application, 3 challenging, 5 particularly difficult, 10 exceptional learning; deliberate practice 2/hour, relevant study 3/hour, qualified instruction 4/hour. Failure may teach. No daily cap, arbitrary skill cap or decay; no trivial repetitive grind. Persist fractions/progress as necessary; notify rank change, not every point. Skill check can use a non-default attribute (e.g. AGI + Medicine for delicate surgery).

Initial skill registry (30): STR—Bladed Weapons, Blunt Weapons, Polearms, Unarmed, Athletics; AGI—Archery, Stealth, Sleight of Hand, Lockpicking, Acrobatics; VIT—Endurance, Survival, Swimming; INT—Medicine, Investigation, Lore, Spellcraft, Alchemy, Enchanting, Smithing, Artifice; SPI—Meditation, Concentration, Spiritual Attunement; CHA—Persuasion, Deception, Intimidation, Performance, Commerce, Leadership. VIII.3 adds unified Armor Handling. IX permits distinct trades such as Woodworking, Tailoring, Cooking, Jewelcraft; registry extensible. Eight current proficiencies use the same rank system independently. Do not automatically stack general Spellcraft and current proficiency; use the skill relevant to the task.

## IV. Character progression

Level range 1–30. XP required to next level = 500 × current level; lifetime threshold for level L = 250L(L−1). Track lifetime and current-level XP consistently. Level 1 starts with 2 net attribute points and **3 perk points** (XV amendment overrides original 1). Each gained level awards +1 attribute point and +1 perk point. Negative starting attributes fund positive ones. Unspent points persist. No automatic HP, MP, SP, accuracy or damage gain solely from level. Natural attribute cap +7. No enemy scaling. Skills, spell learning, mastery, achievements and bonus perk points continue beyond level 30.

XP award bands (not mandatory per encounter): minor discovery 10–25; meaningful challenge 25–75; significant discovery 75–150; minor quest 100–250; major quest 250–750; dangerous encounter 50–500; significant personal event 100–500; major narrative 500–1500; extraordinary 1500–3000. No repeat trivial XP. Professional, intellectual and social achievements count; no combat monopoly. See XIV for bonus perk points.

## V. Derived attributes and resources

Using applicable effective attributes unless a rule expressly uses natural values:

- HPmax = max(8, 24 + 4×VIT); MPmax = max(0, 12 + 4×SPI); SPmax = max(3, 12 + 3×VIT). Add applicable perks/equipment. Mana channeling limited to Kindled as VII/XV; see decision register for Unkindled accounting.
- Physical defense = 10 + AGI + applicable shield/cover/other modifiers. Armor provides DR, not ordinary evasion. Magical resistance = 10 + SPI + applicable modifiers. Physical resistance check d20+VIT+skill; mental check d20+SPI+skill. Spell can target appropriate physical or mental defense.
- HP is actual bodily damage, not luck. No hourly regeneration; safe 8h rest restores 50% max rounded up, subject to injuries. MP safe nonstrenuous regeneration per hour = 2 + 2×floor(max(0,SPI)/2); no regeneration during combat, exertion or sustained concentration; fully restored by safe 8h rest. SP fully restores after 10 minutes safe rest or 8h rest.
- Ordinary attacks and daily activities do not cost SP; strenuous combat maneuvers do. HP0 incapacitated, SP0 cannot take paid SP actions, MP0 paid magic requires reservoir or vitality casting (VII.12 overrides original hard mana limit). Injuries tracked separately from HP as specific structural/pathological conditions, not a separate abstract health pool.
- No universal hunger, thirst, hygiene, morale, sleep or magical exhaustion meters. Contextual consequences and appropriate travel supplies are allowed.

## VI. Combat, injury, and decisive damage

Initiative d20+AGI+mods, descending; similar foes may group; ambush advantage when justified. Round = 6s. Each turn: one action, movement, one reaction per round and free minor actions. No universal bonus action; perks and specific dual-wield rule may grant extra activity. Default movement 10m. Theater-of-mind bands: Engaged 0–2m, Near 2–10m, Far 10–30m, Distant 30–100m, Remote >100m. Engine tracks adequate positioning, not an obligatory grid.

Standard attack d20+attribute+weapon proficiency+mods ≥ physical defense. Binary hit; no ordinary degree ladder. Natural 20 on a successful hit doubles base damage dice (not flat mods); no automatic hit/miss or fumble. Damage dice separate from attack roll. Melee adds STR, finesse may use AGI instead; bows/crossbows AGI accuracy with no attribute damage, thrown melee retains applicable melee damage. DR flat subtraction min0. Ordinary unarmed 1d4+STR or appropriate AGI finesse. VIII defines catalogue, penetration, resistance, range and shield rules.

| Maneuver | SP | Rule |
|---|---:|---|
| Ordinary attack | 0 | Standard attack |
| Heavy attack | 2 | Additional base weapon die, −2 accuracy |
| Dodge | 2 | Reaction, disadvantage on eligible incoming attack |
| Parry | 2 | Reaction, +3 defense vs melee (defensive weapon reduces cost by 1) |
| Sprint | 2 | Double movement |
| Disarm | 3 | Opposed check |
| Grapple | 2 | Restrict movement, opposed check |
| Shove | 1 | Displace/knock prone, appropriate opposition |
| Cleave | 4 | Two adjacent targets with suitable weapon |
| Called strike | 3 | +5 attack DC, meaningful targeted injury when justified |
| Off-hand attack | 2 | After standard attack using light weapon pair; no positive attribute damage modifier on off-hand |

Injury triggers: single hit ≥50% max HP, reduced to 0 by damage, meaningful called strike, or specific hazard/ability. Ordinary injury resistance VIT check DC15 adjusted by circumstances. Injuries include fracture, bleeding, burns, concussion, impaired eye/function. At HP0 incapacitated; lethal injury has 3-round survival window, with medicine or Mend capable of stabilization. Further damage can shorten window; catastrophic overkill ≥half max HP may cause immediate death. Nonlethal outcomes possible if feasible. Same rules for NPCs and player. Defeated NPCs may retreat, negotiate or surrender.

### VI amendment: exceptional and decisive damage

Combat-ready → ordinary attack; unaware → advantage; compromised → context-specific defense/accuracy adjustment; restrained → reduced defense and possible enhanced harm; genuinely defenseless → eligible for decisive resolution. Surprise is not automatically defenselessness. Determine category and risk before rolling. Standard, critical, traumatic (circumstantial damage and significant injury), decisive (direct incapacitation, mortal injury or immediate death) are separate. Decisive effects require genuine helplessness, a feasible action, no intervening protection/resilience, and resolution of meaningful uncertainty. No mandatory universal multiplier. Catastrophic environmental events may bypass ordinary dice when justified. Applies equally to player and NPC; cannot bypass ordinary combat merely by declaring lethal intent against a capable defender. Record explicit injury/incapacitation/death and justification. True death irreversible.

## VII. Magic

### VII.1 Currents (exhaustive)

| Current | Domain and boundaries |
|---|---|
| Umbra | Shadow, illusion, perception, concealment, fear; not physical matter creation |
| Radiance | Restoration, purification, blessing, light, spiritual protection; not reversal of true death |
| Flame | Heat, combustion, thermal manipulation; not unrelated forces |
| Frost | Water, ice, cold, mist, heat extraction; not universal liquid control |
| Stone | Earth, minerals, metal, inorganic solid reinforcement; not direct living tissue |
| Storm | Air, lightning, sound, velocity, atmosphere, momentum; not space |
| Verdance | Plants, animals, biological processes; not unlimited complex life creation |
| Arcane | Force, magic, space, enchantment; not a substitute for all other currents |

All magic, including divine, ancient or supernatural, derives from one or more of these currents. Overlap via different methods is intentional. No ninth current.

### VII.2 Affinity and aptitude

Kindled may learn all eight with eligibility; Unkindled cannot ordinarily channel. Single affinity most common, dual uncommon, 3+ very rare; no population quota. Affinity +2 on applicable casting/learning checks and −1 MP per paid spell (minimum 1), innate minor techniques in that current. Non-affinity does not prevent Grandmaster or highest-tier access. Affinity not ordinarily acquired by study or perks; extraordinary narrative exceptions only. Hybrid rule VII.11.

### VII.3–4 Tiers, Intelligence gate, casting resolution

| Tier | Minimum INT | Baseline MP | Base learning DC | Base learning hours |
|---|---:|---:|---:|---:|
| 0 (minor) | −3 | 0 | 5 | 1 (none if innate) |
| I | −1 | 2 | 10 | 2 |
| II | +1 | 4 | 14 | 6 |
| III | +3 | 7 | 18 | 16 |
| IV | +5 | 11 | 22 | 40 |
| V | +7 | 16 | 26 | 100 |

Spell-specific variations allowed. Rarity independent of tier. No level gate. Proficiency does not bypass INT. Known standard spells cast automatically if eligible and paid; no universal casting DC. For attacks: d20+INT+current proficiency+affinity/mods vs applicable defense. Separate opposition checks for resistance, counterspell, dispel, concentration and creative modification where required. Do not add a redundant cast check. Mana spent on miss/resistance. Willing target healing ordinarily no cast check; healing dice still engine-rolled. Minor magic is free, harmless, generally no roll, not a workaround for paid spell capabilities.

### VII.5 Potency

Scalable damage/healing base dice + SPI, min0, once per applicable effect/target (not per die); recurring/multi-projectile distribution explicitly defined per spell. Crit doubles applicable base dice, not SPI. Every spell specifies what scales, including magnitude, capacity, area or duration where appropriate. INT/proficiency control precision; SPI potency. Fixed effects (e.g. Breathe Water, Detect Magic, Disguise Self, Alarm) need not scale. Voluntary reduction of potency free, no cost discount; exceeding baseline requires modification/Overcast. Examples only: Firebolt 1d8, Fire Lash 2d6, Fireball 3d6, Inferno 5d6, Meteor 8d6; Gust 3+SPI m min1; disk 50+20SPI kg min10; Stoneskin 1d6+SPI min0; Shield 2+floor(max(0,SPI)/2); Light 5+SPI m. These examples require final catalogue balance.

### VII.6 Spell acquisition

No automatic spells from leveling. Sources: reusable instructional scrolls/grimoires, teachers, academies, ancient inscriptions, experiments, extraordinary sources. Study progress persists, no daily cap or mandatory intervals. Base times and DCs in VII.3. Method multipliers: independent 1×, qualified instruction 2×, master 3×, incomplete source 0.5×. Progress multiplier 1+0.1×INT, multiplicative applicable perks (e.g. +25%). Check after study: d20+INT+current proficiency+applicable mods including +2 affinity. Severe failure adds 50% base study, failure 25%, near success 10%, success learns spell, exceptional/extraordinary learns and awards additional current SXP (exact awards pending). No lost progress. Prerequisites only if justified by spell; no spell count caps, slots, preparation, forgetting, or need to carry source after learning. Qualified mages may teach and write instructional materials. No daily SXP cap.

### VII.7 Current and individual mastery

Current proficiency uses III. Applies to spell attack, learning, modification, practical experimentation, appropriate anti-magic opposition. No automatic cost/damage increase from proficiency. Spellcraft for general theory, diagnosis/research; not automatically stacked with current proficiency. No rank cap beyond Grandmaster; any number of currents. Individual spell mastery is separately tracked (VII.14). Meaningful casts can award both current SXP and spell mastery XP; trivial repetitions cannot. No automatic current rank from spells known.

### VII.8 Casting methods

Minor (immediate), standard (one action/few seconds), reaction (trigger + available reaction), sustained (initial action plus concentration), ritual (minutes to days), Overcast (perk). Each spell specifies verbal, somatic, material, focus and/or mental requirements as applicable; no universal requirement. Some require conscious intent only. Reaction needs awareness of trigger. Sustained spells primarily pay initial cost; exceptionally demanding channeling may require periodic MP. Rituals may require preparation, components, location and participants. Collaborative rituals: leader meets knowledge/INT; contributors may supply energy without knowing whole ritual. Illustrative ritual bands 10–30m, 1–3h, 4–12h, days+. Manifestation classification subtle/apparent/overt/spectacular; detection can reveal otherwise imperceptible activity.

Overcast perk intensities: Enhanced 1.5× MP and scalable effect; Greater 2×; Extreme 3×. Round MP up; stronger intensities may require advanced perks. Each spell defines which effect scales. Extreme may require control check; no bypass of INT or domain. Precise rounding/ordering with affinities and other modifiers unresolved.

### VII.9 Persistence and concentration

Instantaneous, independent duration-based, concentration, permanent. No universal cap on independent effects; mana, compatibility and duration constrain them. One concentration spell baseline, two/three with specialized perks. At capacity player chooses which to dismiss, never auto-select. On damage concentration check d20+SPI+Concentration vs max(10,floor(final damage/2)); other substantial disruptions may require contextual checks. Walking, speaking, fighting, nonconcentration casting and most study allowed; unconsciousness/sleep breaks concentration. No natural MP recovery while maintaining concentration. Exact expiration timestamps, indexed processing when clock advances. Duration bands 6s/1m/10m/1h/8h/24h/permanent; spell may differ. Identical spell effects strongest applies; compatible different effects may stack; recasting can refresh duration for normal cost. Voluntarily dismiss own dismissible effects free; permanent physical consequences cannot be undone by dismissal. Counterspell interrupts casting; Dispel removes ongoing effect; Suppression temporarily disables; Destruction removes physical source. Opposition checks and specialized methods as appropriate.

### VII.10 Creative modification

Open-ended modification within currents, INT eligibility, spell nature and fundamental limits. Cosmetic no check/MP; minor DC12 +1MP; moderate DC16 +2MP; major DC20 +4MP; fundamental reconstruction DC26+ variable MP. Check INT+current proficiency+mods. These are modification checks, not universal cast checks. Improvisation does not automatically create a permanently learned spell. Overcast amplifies existing scalable effect; modification changes function.

### VII.11 Research and hybrid magic

Concept → theory (INT+Spellcraft) → experimentation (applicable current) → refinement → register permanent technique. Establish feasibility, tier, effect and difficulty before substantial investment. Original research baseline 3× normal learning hours: I6, II18, III48, IV120, V300, subject to modifiers. No daily limit; persistent progress. Original spells and hybrid effects permitted; hybrid uses lowest participating current proficiency; affinity benefit only if all involved currents are affinities; no stacking. No ninth current. New spells receive full catalogue entries and validation.

### VII.12 Failure and universal vitality casting (amended)

Ordinary casting no random backlash; attacks miss/resist, concentration may end, experimental/modification failure contextual. Risk of backlash declared before roll; effects current-specific, not generic random punishment. No magical exhaustion meter. **Any Kindled practitioner** may use vitality when insufficient available mana: spend available mana first, then 2 HP per missing MP; bypass armor/DR. May sacrifice remaining HP to complete a spell and risk incapacitation/death. No cast when combined available resources insufficient. Perks may improve efficiency. Sacrificed vitality reduces recoverable maximum HP until proper rest, cannot be magically restored beforehand; prevents recursive Mend exploit. Reservoirs VIII.4 may supply MP first as directed. Exact rest definition/resource order edges pending.

### VII.13 Restoration (amended)

HP directly represents physical trauma and bleeding. Descriptive severity bands: 100% uninjured in general HP terms; 75–99 minor, 50–74 moderate, 25–49 significant, 1–24 critical, 0 incapacitated/potentially dying; not automatic status penalties or guarantee of absence of chronic injury.

| Illustrative spell | Tier | Role |
|---|---|---|
| Soothe | 0 | Relieve minor pain, not repair damage |
| Mend | I | Restore HP, close wounds, stop hemorrhage, repair acute damage, address immediate life threats and stabilize dying patients |
| Purify | II | Specified infections, toxins, diseases |
| Greater Mend | III | Complex structural injury, fractures, extensive tissue damage |
| Restoration | IV | Severe anatomy and impaired organ/neurological function |
| Regenerate | V | Lost limbs/organs, destroyed biological structures |

No separate Stabilize spell. Mend inherently stabilizes without separate casting/roll; later Radiance spells address lasting structural/pathological/functional problems. Clinical knowledge supports diagnosis and treatment selection; not a universal requirement for basic Mend. True death cannot be reversed by spells, rituals, hybrids or divine intervention. Reanimation of dead matter is not resurrection. Catalogue defines exact limits and healing dice.

### VII.14 Catalogue and mastery

Approx 30 diverse core spells per current, 240 total, plus minor/hybrid content (XIX). Illustrative per-current tiers I10, II8, III6, IV4, V2. Diversity more important than rigid quotas; no repetitive size variants. Spell schema: stable ID/name, current(s), tier, rarity, INT, MP, requirements, target/range/area, dice/potency scaling, casting time, manifestation, duration, concentration/channeling, defenses/resolution, limits, prerequisites, learning requirements, mastery effects, tags. Learned/Refined/Mastered at cumulative 0/20/60 mastery XP. Meaningful routine 1, challenge 3, difficult 5, extraordinary 10, deliberate practical practice 2/h. No daily cap, no trivial grind. Each spell defines distinct refined/mastered benefit (accuracy, range, cost, duration, potency etc); no generic universal bonus. Example Firebolt refined +1 accuracy, mastered 1d8→1d10 is provisional. Controlled catalogue expansion through documented research/discovery, no arbitrary mutation during encounters. No Sophia migration.

## VIII. Equipment, items and enchantment

### VIII.1 Quality, rarity and materials

| Quality | Applicable check modifier | Durability multiplier | Price multiplier |
|---|---:|---:|---:|
| Crude | −2 | 0.50 | 0.40 |
| Poor | −1 | 0.75 | 0.70 |
| Standard | 0 | 1.00 | 1.00 |
| Fine | +1 | 1.25 | 1.50 |
| Superior | +2 | 1.50 | 2.50 |
| Masterwork | +3 | 2.00 | 5.00 |

Apply craftsmanship only where relevant (weapon accuracy, tool function, armor DR). Rarity common/uncommon/rare/epic/legendary/unique describes availability, history and value, not direct power. Materials independently affect weight, physical/magical properties, resistance, durability, enchantment compatibility/capacity. Example iron, steel, silver, mithril, adamantine, hardwood, livingwood, arcane crystal (not finalized canon). Higher quality raises enchantment capacity, not automatic potency. No equipment level restriction; physical handling, aptitude and item-specific requirements allowed.

### VIII.2 Weapon templates and properties

| Weapon | Base dice | Damage type | Properties |
|---|---|---|---|
| Dagger | 1d4 | piercing | finesse, concealable, thrown |
| Shortsword | 1d6 | piercing | finesse, light |
| Rapier | 1d8 | piercing | finesse |
| Longsword | 1d8 | slashing | versatile |
| Battleaxe | 1d8 | slashing | cleaving |
| Mace | 1d6 | bludgeoning | penetration 1 |
| Warhammer | 1d8 | bludgeoning | penetration 2 |
| Club | 1d4 | bludgeoning | light |
| Spear | 1d8 | piercing | reach, thrown |
| Greatsword | 2d6 | slashing | heavy, two-handed, cleaving |
| Greataxe | 1d12 | slashing | heavy, two-handed, cleaving |
| Maul | 2d6 | bludgeoning | heavy, two-handed, penetration 2 |
| Halberd | 1d10 | slashing | heavy, two-handed, reach, cleaving |
| Pike | 1d10 | piercing | heavy, two-handed, extended reach |
| Glaive | 1d10 | slashing | two-handed, reach, cleaving |
| Quarterstaff | 1d6 | bludgeoning | defensive, versatile |
| Sling | 1d4 | bludgeoning | light, 30m |
| Shortbow | 1d6 | piercing | two-handed, 40m |
| Longbow | 1d8 | piercing | heavy, two-handed, 100m |
| Light crossbow | 1d8 | piercing | reload, penetration 1, 60m |
| Heavy crossbow | 1d10 | piercing | reload, penetration 2, heavy, 100m |
| Throwing knife | 1d4 | piercing | finesse, concealable, 10m |
| Javelin | 1d6 | piercing | thrown, 30m |

Finesse permits AGI instead of STR for attack and damage. Light supports dual wielding (VI). Heavy requires STR≥+2 or disadvantage. Versatile increases base die one step with both hands. Reach 3m, extended 5m. Cleaving enables Cleave. Penetration bypasses stated physical DR. Defensive reduces parry SP by 1. Thrown range per weapon. Concealable advantage on concealment checks. Reload uses movement opportunity unless perk. Range ≤effective normal, >effective through twice disadvantage, beyond twice normally impossible. Partial cover +2 defense, substantial +5, total cannot target directly. Firing while engaged disadvantage. Ammunition tracked automatically in meaningful encounters. Weapon proficiencies as III; category mappings flexible per task. Unarmed viable via perks and equipment. Base damage and properties are baseline templates; catalogue expands them.

### VIII.3 Armor, shields, resistance

| Armor | Base DR | Min STR | kg |
|---|---:|---:|---:|
| Clothing | 0 | none | 1 |
| Gambeson | 1 | −3 | 3 |
| Leather | 2 | −2 | 5 |
| Reinforced leather | 3 | −1 | 7 |
| Chainmail | 4 | +1 | 12 |
| Brigandine | 4 | +1 | 15 |
| Partial plate | 5 | +2 | 18 |
| Full plate | 6 | +3 | 24 |

Light DR1–2, medium3–4, heavy5–6 base. Quality adjusts DR −2 to +3 (min0), durability as VIII.1. Medium stealth/swimming −2; heavy stealth/swimming disadvantage, movement −2m, strenuous action SP +1. Insufficient STR disadvantage on physically demanding actions and half movement. No inherent spellcasting penalty. Primary armor rating with exposed areas for called strikes, not per-body-part rolls.

Unified Armor Handling skill (III rank system). Rank1 +1 to checks impaired by armor; rank2 +2 to applicable checks; rank3 reduce heavy movement penalty by1m; rank4 eliminate additional SP; rank5 eliminate heavy movement penalty; rank6 convert armor-imposed disadvantage to −2 on affected checks. Benefits cumulative; no ordinary DR or accuracy increase. Interaction with other skill checks to finalize.

| Shield | Defense bonus | Min STR |
|---|---:|---:|
| Buckler | +1 | −1 |
| Round | +2 | 0 |
| Heater | +3 | +1 |
| Tower | +4 | +3 |

Tower movement −2m. Shield protection directional, only when reasonably interceptable; no rear or internal effect protection. Shield Bash 2SP (1d4+STR, may off-balance); Shield Block 2SP reaction doubles shield bonus against one attack; Brace 2SP advantage vs displacement/knockdown; Shield Wall 3SP coordinate adjacent allies; Take Cover 2SP tower shield substantial directional cover. Exact action timings beyond stated reaction to finalize. Physical damage types slashing/piercing/bludgeoning; special elemental etc per entry. Damage pipeline raw → penetration → subtract applicable DR → resistance (50% damage), immunity (zero), or vulnerability (+50%) → floor and deduct HP. Identical resistances do not stack. Ordinary armor primarily physical; other protections require relevant source.

### VIII.4 Magical focuses and reservoirs

Focuses optional except explicit spell/ritual/instrument requirements. Staff potency/sustained; wand accuracy/precision; scepter resistance/control; orb detection/perception; grimoire learning/research/modification; talisman efficiency/protection; ritual instrument rituals/enchantment. These are specializations, not restrictions. Quality applies to designated function only. Properties may be amplifying, precise, efficient, stabilizing, conductive, scholarly, protective, reservoir. Universal/current-specific/hybrid focuses possible; no affinity or eligibility bypass. Legendary focuses may grant unique capabilities (still within eight currents). Complementary bonuses may stack, identical effects do not.

External mana reservoirs track capacity and charge separately. No natural regeneration unless specifically enchanted; compatible personal mana transfer requires time and conserves energy. Player chooses reservoir(s) to use; multiple allowed subject to activation/equipment. Stored mana itself does not impose personal Arcane Capacity. Exact payment order and charge rates explicit in item rules.

### VIII.5 Equipment and Arcane Capacity (amended)

Physical/logical equipment locations: head, neck, shoulders, back/cloak, torso, wrists, hands/gloves, fingers, waist, legs, feet, held equipment. Layering permitted where plausible; not fixed accessory slot caps. Two hands ordinarily; two-handed equipment occupies both. Somatic requirements per spell. Draw or sheath free once/turn; drop free; switch accessible weapons, retrieve from backpack, adjust accessory each action; armor requires appropriate time. Outside combat natural handling. Identical enchantment strongest applies; different compatible effects may stack. Equipment can raise effective stats above natural +7; effective stats influence checks/resources/capabilities, not permanent perk or spell-learning eligibility. Removing item removes benefit.

Personal Arcane Capacity = max(2, 10+3×natural SPI) + applicable permanent perk increases. Unkindled can use capacity. Enchanted SPI does not bootstrap it. Load per enchantment by intensity: minor1, lesser2, moderate4, greater6, master9, legendary12+. Total depends on effects, not rarity. Active enchanted accessories/armor/focuses and permanent bodily alterations count; inactive inventory, temporary spells/consumables, stored MP, affinities/perks and mundane items do not. **Player's weapon exemption:** enchanted weapons hold their own energy; intrinsic weapon effects consume item capacity only, not wielder capacity. The subsequent accepted explanation also distinguishes direct continuous alterations to the wearer originating from a weapon (count personally); see decision register for narrow reconciliation if needed.

| Load/capacity | Status | Effects |
|---|---|---|
| ≤100% | Stable | None |
| >100–125% | Strained | −2 concentration/magical resistance checks |
| >125–150% | Unstable | Disadvantage magical control; potential backlash |
| >150–200% | Overloaded | Periodic damage and involuntary suppression |
| >200% | Critical | Severe instability, incapacitation/death possible |

Overload is permitted, not hard-blocked. Checks only at meaningful intervals or magical exertion; no every-turn global scan. Precise damage/timing/suppression rules pending. Capacity and overload tolerance perk specializations permitted.

### VIII.6 Enchanting

Requires physical vessel, effect knowledge, Enchanting proficiency, materials and mana. Check INT+Enchanting, underlying current governs effect. May commission base item; no requirement enchanter also crafts it. Item capacity independent of personal capacity: crude1, poor3, standard6, fine10, superior16, masterwork24, modified by materials. Exceeding item capacity risks instability/destruction; no arbitrary capacity growth by reapplication.

| Tier | Capacity cost | Base work | DC |
|---|---:|---:|---:|
| 0 minor | 1 | 30m | 5 |
| I lesser | 2 | 2h | 10 |
| II moderate | 4 | 6h | 14 |
| III greater | 6 | 16h | 18 |
| IV master | 9 | 40h | 22 |
| V legendary | 12+ | 100h+ | 26+ |

INT gate matches spells. No daily cap; persistent progress. Passive, triggered, activated, charged, reservoir, permanent utility and conditional effects. Mixed energy model: ordinary permanent passive/intrinsic triggered effects self-sustaining; demanding activations require charges or mana. Recharge methods manual, natural, environmental, consumable, ritual only as defined by item. Known spells help develop corresponding enchantments but binding technique must be independently learned/researched; some effects lack spell equivalent. Original enchantment research permitted. On completion check: severe failure risk item/material loss or backlash (declare beforehand); failure +25% work; near +10%; success completed; exceptional efficiency/material benefit; extraordinary superior characteristics within limits. Trained enchanter can inspect, identify, remove, replace, repair, upgrade; removal frees capacity. Unkindled can use passive/self-powered/charged items and enchanted weapons, not personal mana-powered effects or conventional casting focus benefits. No level gate.

### VIII.7 Consumables and magical items

Potions, prolonged elixirs, single-use spell scrolls, oils, throwable alchemical items, salves, ward seals, mana crystals, poisons; effects and limitations entry-specific. Manufacture determines potency, not consumer SPI. Examples healing potion 1d8+2 HP and corresponding acute damage; mana 2d6 MP; stamina 2d4 SP; temporary +2 attribute elixirs 1h (provisional). Identical enhancements do not stack. Substance-specific interactions/adverse effects, no universal tolerance meter. Temporary consumables no capacity load; permanent bodily enchantment applicable load. Instructional scroll reusable, teaches via VII.6; spell scroll consumed to release stored spell, normally no personal MP, does not teach; generally accessible including Unkindled, advanced may have requirements.

Alchemy INT+Alchemy, recipe/materials/tools/time. Nonmagical alchemy accessible to Unkindled; magic-dependent requires qualified source. Tiers 0/I/II/III/IV/V base work 15m/30m/2h/6h/16h/40h+, DC5/10/14/18/22/26+. Batch with suitable workshop: first item full time, each additional 60%, round total up in minutes; full ingredient sets per unit; capacity based on facility. No daily cap. Consumable quality effect multipliers crude .50, poor .75, standard1, fine1.15, superior1.30, masterwork1.50; entry identifies scalable effect and rounding. Action to drink accessible potion/activate ordinary scroll/throw/apply oil (or longer); salve treatment time; reaction only if designed. Original recipes allowed. Other magic items (communication, preservation, navigation, warding, memory, gateways) have independent charge/activation/maintenance definitions.

### VIII.8 Inventory and logistics

Carrying cap = max(10,40+10×effective STR) kg. Worn/carried items count. Sustained capacity, not maximum lift. Utilization ≤75% unencumbered; >75–100% loaded movement −2m; >100–125% half movement and +1SP strenuous; >125–150% physical checks disadvantage and quarter movement; >150% cannot sustain ordinary travel. Contextual STR/Athletics for lift/drag. Location-based inventory with equipped, pouches, backpack, mount, residence, warehouse, vehicle etc; only accessible items immediately usable. No universal ownership limit. Automatic quantities, weight, ammo, consumption, transfers, condition, capacity, notifications on material change.

Durability standard clothing30, leather armor60, metal weapons100, wood shields80, metal shields120, metal armor150, focuses60, tools80. Quality/material modify. Condition 76–100 excellent; 51–75 worn (no penalties); 26–50 damaged −1; 1–25 severe −2; 0 broken unusable. Armor penalty to DR. Event-based degradation, not each use: ordinary combat1–3; demanding3–6; exceptional impact5–15; severe exposure5–20; deliberate damage circumstantial; routine negligible. Alerts at condition threshold. Maintenance/field/professional/magical repair or reconstruction; normal repair does not lower max durability; enchantment repair separate. Finite extradimensional storage (weight AND volume), contents no encumbrance; no ordinary living-creature survival or nested spatial storage unless expressly supported. Illustrative spatial pouch10kg II, satchel50 III, ring200 IV, vault1000 V. Transportation independent cargo: mule100kg, packhorse150, handcart200, wagon1000, freight2500, vessels specified; terrain, security, care and accessibility relevant.

## IX. Crafting, professions and resources

Professions are occupations, not classes. Multiple allowed. Use existing skills and attributes for blacksmith, alchemist, enchanter, artificer, physician, scholar, merchant, hunter, entertainer, explorer and artisan; registry can add appropriate trade skills. Crafting requires known design/recipe, materials, tools/facility, time, consequential check. Use relevant attribute (STR smithing physical, INT metallurgical theory, AGI delicate work). No daily cap; pause/resume projects indefinitely.

| Complexity | DC | Illustrative work time |
|---|---:|---|
| Elementary | 5 | minutes |
| Simple | 10 | 30m–2h |
| Standard | 15 | 2–8h |
| Advanced | 20 | 1–3 days |
| Masterwork | 25 | 3–10 days |
| Exceptional | 30 | weeks |
| Legendary | 35+ | weeks–months |

Choose target quality, adjusted DC crude−4, poor−2, standard0, fine+3, superior+6, masterwork+9. Outcome: severe failure may lose material/unusable; failure +25% work or lower quality; near +10% or accept lower; success target; exceptional efficiency/quality; extraordinary within material limitations. Allow correction or acceptance where feasible. Materials independent type, quality, purity, rarity, compatibility; no roll circumvents material limits.

Gathering skill by task: mining Athletics/Lore, herbs Survival/Lore, hunting Survival/Archery, fishing Survival, animal harvesting Survival/Medicine, archaeology Investigation/Lore, reagent collection Spellcraft/current, salvage relevant craft. Aggregate repeated actions. Resources environmentally appropriate, naturally renewable or finite. Workshops improvised−2/basic0/established+1/advanced+2/master+3; replace, not stack with tool quality for same function. Appropriate facilities enable batch/complex projects. Own/rent/upgrade/share facilities.

Recipes via instruction, references, apprenticeship, reverse engineering, experiment, professional experience. Original inventions allowed; feasibility/DC before investment, permanent registry. Employees independent attributes/skills/knowledge; direct, delegated or autonomous management. Production queues persist and aggregate as clock advances; consume actual materials, labor and time, report important changes. Professional SXP per III; important invention/achievement awards character XP and reputation; no grind or combat requirement.

## X. Economy, commerce and property

Currency integer copper: 100c=1s, 100s=1g, 100g=1p (1p=1,000,000c). Automatic denominations. Regional currencies/exchange possible. Baselines for prosperous city, adjusted by local conditions:

| Good/service | Price | Good/service | Price |
|---|---|---|---|
| Bread | 3c | Ale | 5c |
| Ordinary meal | 10c | Quality meal | 30c |
| Common room | 25c | Comfortable room | 75c |
| Fine room | 2s | Ordinary clothes | 1s |
| Dagger | 2s | Longsword | 12s |
| Leather armor | 15s | Chainmail | 50s |
| Full plate | 2g | Riding horse | 1g50s |
| Healing potion | 5s | Modest house | 15–30g |
| Commercial property | 25–100g | Estate | 200g+ |

Daily wages: laborer40–60c, apprentice50–80c, guard80c–1s20c, skilled trades1–2s, experienced professional2–4s, master4–8s, physician3–8s, established mage4–12s; exceptional negotiated. Distinguish wages from gross business revenue. Price P=base×quality×regional availability×market conditions×transaction/merchant modifier; quality multipliers VIII.1, materials/enchantments/history valued separately. Persistent scarcity/demand, not random reprice each visit. Retail purchase100–120% local market; merchant purchase from player50–75%; wholesale60–85%; direct consumer90–110%; urgent liquidation25–50%. CHA+Commerce or relevant skill for deliberate negotiation, routine purchase no roll. Finite merchant money/demand.

Businesses across retail, hospitality, manufacturing, medicine, education, trade, agriculture, finance etc. Own accounts, employees, assets, stocks, reputation, policy. Direct or manager-delegated. Separate personal/business books: revenue, materials, wages, rent, overhead, taxes, net; withdrawals/reinvestment recorded, loss/failure possible. Banking regional deposits, letters of credit, loans/collateral/default, escrow, exchange, investments, vaults. Own/rent/sell/inherit/develop residential, commercial, industrial, agricultural, undeveloped, fortified land/estates. Construction labor/material/time/permissions. Regional taxes/fees/licenses/guild dues/tolls/permits established rates and due dates, automated recurring payments with consequences. Illegal trade possible under local laws. No wealth cap, wealth doesn't buy levels or replace competence.

Selective economic simulation: stable baselines; on-demand merchant inventory/price calculations, actual transactions, indexed obligations and aggregated player-owned production/accounting. No unrelated economic processing for dialogue/movement/spell use. Distant markets not simulated transaction-by-transaction. Economic events may occur independently, only established relevant processes run. XVIII performance applies.

## XI. Social interactions and relationships

Persistent significant NPC profile: identity, ancestry/age/background, personality/voice, values, motivations, occupation, capabilities, knowledge, relationships, routine, memory and secrets. Minor NPC simplified then expanded on relevance; generated details become canon. Ordinary dialogue/request no roll; consequential uncertain interactions use CHA+Persuasion/Deception/Intimidation/Commerce/Performance/Leadership, INT+Investigation to read intentions, SPI+relevant skill to resist coercion; alternative attribute/skill if appropriate. Requests acceptable (no roll), negotiable (check), unacceptable (impossible absent changed circumstances). Evidence, leverage, trust and concessions may change feasibility. Social skills do not override autonomy; player eloquence alone does not negate low CHA.

Relationships directed and independent: affection/trust/respect each −100…+100, fear0…100. Change magnitude minor0–2, meaningful3–5, significant6–10, major11–20, extraordinary21–40, transformative contextual; signs/dimensions according to personality and actual event. No repeat gift/compliment grind. Qualitative player visibility only when supported by character observations, concealed values internally. Significant memory event stores participants, facts learned, emotional significance, consequences. Knowledge firsthand/reported/rumored/inferred/unknown; no universal awareness. Plausible information spread; disguises, secrets and confidential conversations matter.

Romance/relationships organic, reciprocal, independent preferences/orientations/boundaries/commitments; no universal threshold or protagonist privilege. NPCs may initiate/refuse/end relationships. Companions (friends, mercenaries, apprentices, retainers, partners, faction subordinates, independent adventurers) have sheets, equipment, growth, motivations. Autonomous with tactical instructions/reasonable direction; may refuse, disagree, leave. Consequences depend on who knows and interpretation. NPC schedule stored; ordinary eating/sleeping/work assumed, travel departure/arrival, actual appointments and personal developments indexed, relevant professional tasks aggregate. Load only relevant profile/memories on scene entry; cache until changes. No global personality or relationship scans. Literary narration standards in 0 and XVII.

## XII. Exploration, travel and world simulation

World hierarchy continent/kingdom or region/province/settlement, geography, climate, history, cultures, borders, resources, routes. Established major geography/civilizations/history before play, minor details authored on encounter and persist. XVI overrides single fixed world: fresh ChatGPT-authored setting per new campaign, optional existing world/custom creation to be supported as described there. Discovery states unknown/rumored/documented/discovered/explored/surveyed; existence independent of knowledge. Important discoveries may award XP.

| Transport | Baseline km/day |
|---|---:|
| Walk | 30 |
| Forced march | 45 |
| Riding horse | 50 |
| Frequent remounts | 80 |
| Wagon | 25 |
| River vessel | 50–100 |
| Sailing vessel | 100–200 |

Terrain multipliers road1, open .9, forest .7, hills .65, swamp .4, mountains .35; weather further reduction (illustrative poor .8 severe .5). Actual route distance, terrain, mode, circumstances determine duration. Forced travel contextual exhaustion/injury, no universal meter. Travel modes detailed, standard, accelerated (interrupt consequential events), established route summarized. Physical travel always advances clock; instant movement only appropriate Arcane magic/portal infrastructure. No arbitrary instant fast travel. Food routine expense or supplies, water assumed absent scarcity, sleep recovery, temperature/shelter/navigation contextual, no daily chores. Exploration checks only for meaningful uncertainty. Established/situational/random encounters, including social/discovery/environment/commercial/mystery/hostile. Journey-level encounter operation, no hourly random rolls. Regional dangers secure/ordinary/dangerous/hostile/extreme/legendary, no player level scaling or level gates.

Selective persistent world: exact deadlines for commitments, scheduled aggregate business, relevant faction milestones, local/distant established events indexed, undiscovered opportunities dormant until activation unless actual independent events already scheduled. No universal offscreen simulation. One 24-hour authoritative clock, campaign calendar/seasons/festivals/eras; 6s combat, minutes dialogue, hours work, days travel. Process relevant recovery, expirations and due events only, no per-hour/day loops if aggregate feasible. Regional weather generated when relevant, consistent through duration, effects contextual. Dungeons persistent defeated inhabitants, treasure, doors, passages, traps, modifications; no automatic reset/respawn, later occupation only plausible. Downtime aggregate time, expenses, recovery, SXP, obligations; interrupt only meaningful decision.

## XIII. Quests, factions and reputation (including authored-tier amendment)

Quest types contract/personal/investigation/exploration/professional/faction/political/self-directed/major narrative. No mandatory main quest. Lifecycle dormant → discovered → active → developing → resolved; discovery not acceptance. Real independent events may precede acceptance. Deadline none/flexible/fixed/conditional/immediate, established in world and indexed. Outcomes completed/partial/alternative/failed/abandoned/expired/superseded; failure can create new story. Rewards actual money, material, knowledge, social/political/professional access, XP or personal resolution; not every story pays. Journal only character-known facts, objectives and known deadlines, no secret walkthrough.

Five narrative tiers (independent of level or combat danger): V epic 4 target (range3–5), IV major arcs12 (10–15), III authored side quests50 (40–60), II minor expandable hybrid, I renewable procedural contracts/activities. Authored III–V designed and reviewed before activation, not all before character creation (XVII amendment). Depth, recurring characters, foreshadowing, complications, consequences, multiple approaches, satisfying endings. No predetermined player experience or mandatory outcome. Procedural/emergent supplement, not replace. Total target66, 53–80 initial planning range before adaptive distribution.

Factions persistent government/military/religious/commercial/academic/professional/criminal/revolutionary/cultural/adventuring. Leadership, values, territory, resources, entry, internal divisions, allies/rivals, objectives. Membership outsider/associate/initiate/member/senior/officer/leader/former generic; actual titles unique, merit/service/qualifications/relationships/vacancies/politics not level. Multiple compatible affiliations, voluntary; player-founded organizations supported, independent personnel/resources/policies, existing leadership/economy mechanics, delegated routine administration.

Reputation distinct regional, faction, professional. Regional/faction scale −100…100: revered80–100, esteemed50–79, respected20–49, neutral−19…19, disliked−49…−20, hostile−79…−50, despised−100…−80. Professional recognition unknown to renowned based on competence/public recognition. Fame separate from standing: unknown/local/regional/national/international/legendary; spreads through plausible channels, not universal. Qualitative player-known standing only. No objective universal morality/alignment. Crime local law, evidence, witnesses, jurisdiction, enforcement; clear/suspected/investigation/wanted/charged/convicted/pardoned; consequences fines/restitution/imprisonment/confiscation/exile/execution. Authority real privileges/responsibilities and institutional constraints, no level requirements. Faction developments discrete established milestones, routine assumed/aggregated, no global scan.

## XIV. Perk trees and specialization

Approx 150 core perks: six attribute trees ×20 and 30 hybrids. Attribute tier I +1 (6/tree), II +3 (6), III +5 (5), IV +7 (3). Natural attributes only; equipment cannot satisfy permanent prerequisites. One point each by default. Branching relevant prerequisites or standalone; no required irrelevant perk chain. Types passive, active, reactive, conditional, transformative. At level 1 three points (XV amendment), +1 each gained level, 32 earned by level30, plus bonuses. Unspent points persist. No class restrictions. Perks processed only when relevant subsystem invoked.

Design branches and illustrative concepts (not final catalogue definitions):

| Attribute | Branches and example perks |
|---|---|
| STR | Heavy weapons, grappling, force; Powerful Build, Heavy Hitter, Iron Grip, Armor Breaker, Sweeping Strike, Wrestling Expert, Brutal Critical, Relentless Assault, Titan's Grip, Unstoppable Force |
| AGI | Stealth, ranged, precision, mobility, dual wield; Fleetfoot, Light Fingers, Quick Draw, Silent Step, Dual Weapon Expert, Marksman, Evasive Reflexes, Precision Strike, Perfect Evasion, Phantom Step |
| VIT | Health, stamina, recovery, resilience; Hardy, Deep Reserves, Resilient, Second Wind, Rapid Recovery, Pain Tolerance, Refuse Death, Iron Constitution, Immovable, Indomitable |
| INT | Research, medicine, craft, technique; Well Read, Analyze, Methodical, Polymath, Spell Architect, Efficient Craftsman, Master Researcher, Arcane Innovator, Revolutionary Mind, Perfect Understanding |
| SPI | Mana, concentration, potency, capacity, vitality casting; Mana Well, Steady Mind, Arcane Vessel, Mana Recovery, Overcast, Deep Capacity, Font of Power, Dual Focus, Blood Channel, Mana Nexus, Triple Focus, Living Relic |
| CHA | Influence, leadership, commerce, deception; Silver Tongue, Liar's Face, Merchant's Eye, Whisper Network, Inspiring Presence, Negotiator, Commanding Voice, Master Manipulator, Born Leader, Legendary Presence |

Illustrative perk effects previously proposed: STR Powerful Build +20kg, Heavy Hitter +2 heavy damage, Armor Breaker penetration2, Sweeping Strike −2 Cleave SP, Brutal Critical extra base die, Relentless Assault restore3SP on defeat; AGI Fleetfoot +3m, Light Fingers +2, Quick Draw free accessible switch, Dual Weapon Expert offhand1SP, Evasive Reflexes extra defensive reaction; VIT Hardy +6HP, Deep Reserves +4SP, Resilient +2 physical resistance; INT Well Read +25% study; SPI Mana Well +6MP, Steady Mind +2 concentration, Arcane Vessel +4 capacity, Overcast unlock, Dual/Triple Focus 2/3 concentration; CHA Silver Tongue +2 persuasion. Exact entries, prerequisites, activation and balance are catalogue work, not automatically final. Pinnacle transformative without deleting foundational mechanics. Unkindled SPI capacity/resistance viable, no automatic channeling.

15 attribute pairs, approx2 hybrid perks each; advanced +3/+3, master +5/+5 plus relevant prerequisite. Examples STR/AGI Weaponmaster; STR/VIT Juggernaut; STR/INT Master Artificer; STR/SPI Spellblade; STR/CHA Warlord; AGI/VIT Survivalist; AGI/INT Surgical Precision; AGI/SPI Arcane Duelist; AGI/CHA Infiltrator; VIT/INT Master Physician; VIT/SPI Templar; VIT/CHA Guardian; INT/SPI Archmage; INT/CHA Statesman; SPI/CHA Hierophant. No formal classes. Exceptional narrative abilities outside trees possible, not routinely purchased, individually specified and registered, no ninth current.

### XIV.18 Respecialization (amended)

Player-controlled at any time outside combat/unresolved encounter, no required NPC/quest. Approved proposed costs: individual perk reassignment 50s/perk; complete perk reset 25c×level²; attribute reassignment 50c×level²; complete respec 75c×level². Preserve level, skills, known spells, history and professional knowledge. Recalculate prerequisites/derived values, preserve inaccessible known spells until eligibility returns. No sacrificing levels. See decision register for pricing anomaly and dependency/refund details; don't silently change formula.

### XIV.19 Extra perk points

Uncapped total, scarce nonrepeatable bonus sources; no bonus attributes/levels. Ancient insight tomes or legendary instructor, personal breakthrough, exceptional professional achievement +1; major narrative milestone/trial/extraordinary discovery +1–2; legendary accomplishment +1–3. Rare single-use Tome of Insight +1, epic Enlightenment +2, legendary Ascension +3, may be found/rewarded or exceptionally sold. No repeat ordinary contracts or crafting grind. Unique reward source record prevents duplicate collection, including after maximum level.

## XV. Character creation (amended)

Interactive, editable, validated draft: identity/name/age/gender/appearance; ancestry; culture/origin/upbringing/status; background/education/occupation; starting level; attributes; aptitude/affinities; skills; spells; perks; equipment/finances; personal history/relationships/ambitions; starting location/circumstances; review and explicit confirmation. No permanent character before confirm; support back navigation, previews, valid choices, selective randomization, custom background, portrait optional through supported tools; text fallback. Starting character native to authored world, no isekai. No predetermined class or destiny.

Ancestry distinct innate traits, not fixed stat bonus/penalty or purely cosmetic; cultures separate. Proposed human, elven, dwarven, orcish, beastkin, draconic, fae-blooded, mixed heritage; exact 8–12 roster and traits pending. Background recommendations, not class locks: soldier, scholar, physician, artisan, merchant, street urchin, noble, hunter, acolyte, sailor, criminal, commoner, custom. Appearance does not determine CHA. Personal history cannot grant arbitrary mechanical advantages.

| Starting level | Net attributes | Perk points | Lifetime XP |
|---|---:|---:|---:|
| 1 | 2 | 3 | 0 |
| 2 | 3 | 4 | 500 |
| 3 | 4 | 5 | 1500 |
| 4 | 5 | 6 | 3000 |

Choose level1–4; max starting natural stat +3, min −3; negative values release points; normal cap +7 thereafter. Start at exact XP threshold, zero toward next. No auto HP/MP/SP/damage; no world scaling. Starting skills/equipment budgets unchanged across levels. Unspent attribute/perk points retained as approved; validate total budget.

Aptitude player-selected: Unkindled 12 skill allocation points, no channeling; single-affinity Kindled 8 skill points +4 spell points; dual-affinity Kindled 8 skill +2 spell points. Select 1 or 2 affinities from eight; 3+ unavailable ordinarily at creation. Skill allocations cumulative costs untrained0, novice1, apprentice3, journeyman6; starting max journeyman; current skills available Kindled only. Starting spells minor innate free or1, I1, II2, III3; INT gate and background-accessible catalogue, no arbitrary legendary secrets. All start Learned. Perk filter prerequisites/aptitude; spend or retain points.

Starting resource budget 50s including gear; customize background packages and keep unspent currency. Example soldier weapon/armor/clothes/supplies, scholar books/tools, physician instruments, mage instructional material/focus, merchant stock/capital, hunter bow/knife/supplies. Inherited noble assets may come with obligations/circumstances; specific exceptions approval. Starting scenario resident/new arrival/apprentice/adventurer/traveling professional/fresh start/custom; no mandatory tutorial dungeon. World-integrated background and NPC relationships persist. Final review shows all attributes/resources/defenses/capacity/weight/XP/skills/spells/perks/gear/currency/origin. Validate budgets, eligibility and relationships, then establish initial save.

## XVI. Campaign world generation and cosmology

Each new campaign is an original ChatGPT-authored setting, not an instant random terrain generator or fixed Caldris map. Reusable engine and core catalogues remain consistent; different geography, history, cultures, religions, states, factions, NPCs and stories per campaign. Earlier seeded-world idea superseded by approved creative authorship approach; deterministic tooling can support reproducible imports/maps, not substitute for authorship. Optional existing-world/custom-world workflow should allow a new character in existing setting, with explicit choice of original baseline or continued timeline (detailed UI pending).

ChatGPT author responsibilities: concept/tone, coherent geography and political/social cultures, historical chronology, contemporary state, named NPCs/factions, authored quest material, review/revision, narration. Codex: reusable data contracts, importers, map renderer/validation, travel graph/calculations, mechanical validation, DB and persistence. Both review balance. ChatGPT provides structured geographic data (coordinates, distances, terrain, boundaries, routes), not merely a raster picture; map engine renders and validates. Campaign-specific calendar, institutions and world rules consistent with immutable mechanical foundations. Eight-current cosmology fixed; setting-specific religions/interpretations can differ, no new magical current.

Initialization pipeline: (1) concept/tone/technology/magic relationship, (2) geographic design, (3) civilizations, (4) coherent centuries of history, (5) contemporary world state, (6) first authored narrative tranche (XVII), (7) editorial review/revision, (8) structured import, (9) technical validation, (10) spoiler-free world overview and character creator, (11) character-specific narrative tranche and review before activation, (12) verified initial gameplay snapshot. Large work may span several resumable user-initiated turns; persist progress and staged imports. No promised elapsed duration or unattended background work. Completion governed by deliverables/quality gates rather than speed. Minor undiscovered locations and NPCs can develop during play without contradicting canon.

Target scale per campaign (guidelines, not quotas): one continent, 6–10 states, 20–35 major cities, 60–100 smaller settlements, 8–12 cultures, 4–8 major religions, 30–50 significant factions, 5–8 historical eras, 150–250 major NPCs. Authored story targets XVII. Geography/culture/history/political/trade/route consistency validated. Original campaign worlds should differ substantively, not just renamed template. Core engine, campaign-specific content and mutable save separate logical layers. Existing campaign content archived and immutable except versioned canonical additions/corrections.

## XVII. Authored narrative and adaptive authorship (amended)

66 authored narratives target per campaign lifetime initial plan, plus procedural/emergent content. **Do not write all 66 before character creation.** Allocate approximately half independent world-driven and half adaptive character-driven; all authored Tier III–V developed and reviewed before activation.

| Tier | Total target | World initialization | After character creation | During campaign checkpoints |
|---|---:|---:|---:|---:|
| V epic (5–8 acts illustrative) | 4 | 2 | 1 | 1 |
| IV major (3–5 acts) | 12 | 6 | 3 | 3 |
| III side (2–5 developments) | 50 | 25 | 12 | 13 |
| Total | 66 | 33 | 16 | 17 |

Planning targets, not lifetime limits. World-driven conflicts, histories and hidden truths independent of player; different archetypes may approach from different sides. Character-driven narratives authored around established background, ambitions, occupation, faction, choices and relationships. E.g. criminal career gets substantial criminal arcs, not perpetual generic contracts. Dedicated authorship checkpoints at major occupation/faction/location/ambition changes or story resolutions; not continuous story generation during every turn. Save/review/register new narrative before activation. No retcon of established geography/history/secrets/characters, no guaranteed favorable outcomes, no level-scaling, no predefined personal trajectory. Emergent quests remain possible. Preserve old consequences if player changes direction.

Authorship method: central premise → fixed underlying truth → developed characters/motives/relationships → conditional stages/escalation/turning points → clues/foreshadowing → alternative approaches and allegiances → multiple plausible conclusions and consequences → critical editorial revision. Themes diverse (politics, mystery, horror, magic, crime, war, romance/tragedy, religion, exploration, academia, economy, personal redemption). Stakes personal/local/regional/national/continental; not all combat, conspiracy, world-ending or morally ambiguous. Antagonists have coherent independent motivations, vulnerabilities and limits. Interconnection independent/contextual/direct with documented dependencies; not everything tied to one conspiracy. Pacing exposition/development/escalation/reflection/climax/aftermath; room for quiet life. Acts conditional, not mandatory; player may bypass clues/acts, correctly deduce early, ally with antagonist, kill important NPC, abandon or fail; never rewrite truth to force surprise. Consequences persist, no plot armor. Stakes and tier independent of player level/danger.

Concealed quest record minimum: stable ID, tier, premise/themes, underlying truth, history, NPC IDs and motives, secrets/revelations, clues and discovery conditions, conditional developments, activation/deadlines, alternatives, rewards, consequences, cross-quest links. Retrieve only relevant records at activation/need. Player journal only observed/known material. Owner can inspect files, so DM secrecy is separation and controlled presentation, not guaranteed cryptographic inaccessibility.

Quality gate: at least two distinct passes (authorship then critical editorial review/revision). Review originality, character depth, coherence, engagement, earned foreshadowing, agency, emotional impact, satisfying possible resolutions, setting integration. Codex validates references, conditions and mechanics; ChatGPT judges literary quality. No automated test guarantees compelling fiction. New worlds get original stories, not simple renaming. Ordinary DM prose as 0: concrete sensory details, distinct voices, subtext, natural dialogue, varied sentences, restraint, no forced emotional significance or player thoughts/actions. Author the conflicts, never the player's story.

## XVIII. Engine architecture, persistence and performance

### XVIII.1 System design

Python mechanical engine + SQLite authoritative mutable campaign state + ChatGPT narrative/intent/adjudication. Portable inside supported ChatGPT execution environment. No standalone app requirement. Modular character, resolution, combat, magic, progression, equipment, crafting, economy, social, world, narrative, scheduler, persistence, interface. Central dispatcher; batch related operations, target 1–2 engine calls per ordinary turn. No per-subsystem tool roundtrips. No Python implementation of creative narration or mandatory model calls from mechanical engine.

Turn: player intent → scoped scene/context retrieval → DM adjudicates appropriate checks/parameters (before RNG) → engine executes and commits → narrative from committed outcome. Do not preempt player choices. Pure dialogue no unnecessary mechanical rolls; state changes only if material (knowledge, time, relationships, etc). Only invoke relevant modules: dialogue/social; travel/world+clock; purchase/economy+inventory; Firebolt/magic+resolution+combat; study/magic+progression+clock; crafting/craft+inventory+progression+clock; extended travel/world+scheduler+recovery. Character sheet read-only, no unrelated validation. Return compact structured outcomes, relevant changes and player-facing facts; separate concealed details.

### XVIII.2 State and transactions

One authoritative SQLite database per campaign save for mutable character/world/quest/relationship/inventory/currency/clock/XP/mastery/events. Versioned content records for authored source/catalogues; stable IDs and revision references. Derived views/journals/sheets generated from actual state, not independent ledgers or competing copies. Atomic state-changing operations (all resource costs, rolls, effects, damage, progression, time/events, journal updates as appropriate). Rollback on failure. Unique transaction/idempotency key prevents duplicate actions; state revision checking recommended engineering mechanism, not an additional game mechanic. Engine records actual RNG dice, modifiers, target fixed pre-roll, outcomes, action ID; concealed rolls protected from player projection. Deterministic replay using recorded dice/results; retries must not offer free rerolls. Audit log sufficient for debugging/recovery without reconstructing all current state from chat. Full save validation on import/export/migration, not every read-only turn.

### XVIII.3 Event scheduler and retrieval

Indexed actual due events, query only due time interval (and relevant dependencies). No global quest/NPC/business scanning or all-world daily checks. Aggregate recurring production/accounting/recovery/time advancement; stop at first decision-requiring consequential event; no skipping genuine deadlines. Exact world clock and effect expiration, no universal tick loops. Ordinary offscreen routines assumed. Four retrieval layers: core protocol/essentials on session startup; scene location/active NPCs on entry/change; mechanical entries when invoked; narrative secrets/history/dependencies only relevant. Cache scene until change, database authoritative; revisions invalidate stale relevant cache. Repeated conversation with same NPC does not reload whole biography each line. No full campaign bible/catalogue loaded each turn. Context budgets/record sizes measured in benchmarks.

### XVIII.4 Saving and transfer

Local transactional autosave for every committed change; periodic portable export approx10 meaningful turns (configurable), major milestones, manual save, thread transition. Local DB persistence not equivalent to externally accessible portable save. Export consistent SQLite snapshot, engine/version/schema, catalogues, campaign records, manifest integrity hashes, resume current scene/revision, protocols. Verify bundle integrity and compatibility before resuming; restore only necessary scene and core context; no assuming player action. Named manual checkpoints allowed, reload player discretion. Bundle self-contained for supported sessions; no reliance on inaccessible conversation memory. Storage/connector availability cannot be guaranteed; document supported retrieval paths and fallback user-provided bundle; never claim export persisted remotely without verified operation. Corruption recover verified snapshot; mismatch validated migration; missing record retrieve or approved repair; transaction fail rollback; unavailable file/tool stop affected gameplay and report blocker. Do not invent successful file operations or gameplay outcomes.

Recommended portable layout: engine/, catalogues/, campaign/, state.sqlite, manifest.json, resume.json, protocols/. Manifest includes version and per-file integrity digest, save identity and revision; exact serialization/hash convention to be defined and tested. Keep archive generation path safe. Core gameplay protocol is generated from this spec, not inherited mandatory old-system scripts/scans. Save portability and security tested in actual target environment before activation.

### XVIII.5 Player-facing UI

On demand: character sheet, inventory, spellbook, perk tree, world map, journal, relationships, finances, crafting queues, character creator. Codex emits structured view data and presentation contracts; ChatGPT renders supported interactive components. Do not assume engine can call UI controls directly or use undocumented client APIs. Plain text fallback mandatory. Draft selections validate server-side at confirmation, no UI-only authority. Player projection filters hidden facts, numerical relationship values and secrets. Do not generate UI panels for every ordinary narrative turn.

### XVIII.6 Performance acceptance targets

| Operation | Target local engine execution |
|---|---:|
| Routine dialogue context | <100ms |
| Ordinary skill check | <100ms |
| Combat action | <200ms |
| Spellcasting | <200ms |
| Commercial transaction | <200ms |
| Business accounting period | <500ms |
| Typical extended time advancement | <1s |
| Ordinary gameplay roundtrips | 1–2 engine calls |

These are engineering benchmarks, not guaranteed total ChatGPT latency. Benchmark small and large realistic databases, report environment, fixture sizes, sample counts and observed distributions; separate startup/serialization/IO from mechanical compute and report both. Include indexed query evidence and proof unrelated records do not trigger work. Prohibit global scans, universal daily NPC reviews, repetitive unchanged reads, duplicate state, inactive plot loading, redundant calculations and full validation for reads. Complexity of capability must not become complexity of execution.

### XVIII.7 Required tests

- Formula boundaries, all attributes/ranks/tiers, HP/MP/SP, XP/SXP, creation/respec, affinity and resource deductions.
- Attack binary/natural20, advantage, defense/DR/penetration, resistance, injury, decisive attack justification, death/stabilization.
- Automatic known casting, opposed rolls, mastery, concentration, modification/research, hybrid, Overcast, vitality lockout/healing exploit prevention.
- Inventory weight/locations, dual wield and equipment restrictions, Arcane Capacity/weapon exemption, item capacity, charges, durability, crafting time/materials/batches, market prices and currency.
- Social knowledge/secrecy, relationships and factions, quest branches/deadlines, travel/discovery, scheduler interruption and aggregated downtime.
- Atomicity, duplicate action rejection, interrupted action/replay, save/load equivalence, integrity verification, corruption, migration, cross-thread transfer, unavailable storage behavior.
- Large database scaling, query indexing and turn-call counts; simulated campaign hundreds of actions with combat, travel, business, research, quest progression, repeated exports/imports. No actual player campaign start until validation and approval.

## XIX. Catalogue development and mechanical balancing

Core catalogues shared across campaigns; campaign-specific and discovered entries use same schemas and validation. ChatGPT authors catalogue concepts and detailed mechanics in dedicated passes; Codex implements/tests; ChatGPT reviews; player resolves significant balance decisions, no approval required for every mundane entry if within approved rules. Do not treat illustrative entries as a finished catalogue or generate arbitrary placeholder content and call it approved.

| Catalogue | Initial target |
|---|---:|
| Core spells | 240 (30/current, I10/II8/III6/IV4/V2 illustrative distribution) |
| Hybrid spells | 40 |
| Minor techniques | 40 |
| Attribute perks | 120 |
| Hybrid perks | 30 |
| Weapons | 40 |
| Armor/shields | 30 |
| Focuses | 30 |
| Enchantments | 100 |
| Consumables | 80 |
| Mundane equipment | 150 |
| Recipes | 150 |
| Materials/resources | 80 |
| Creature archetypes | 100 |
| Playable ancestries | 8–12 |

Targets not rigid quotas. Spell roles offensive, defensive, utility, exploration, support, control, ritual, professional as consistent with current. Low tiers remain useful and efficient; higher tiers power, area, range, distinct function. Perks meaningful identity, relevance, distinction, balance, predictable interactions; no mandatory universal perk. Creature archetypes wildlife/giant fauna/magical beasts/undead/constructs/elementals/monstrosities/legendary; actual stats, attacks, abilities, resistances, behavior, habitat, intelligence and rewards; tactical retreat/negotiation/surrender where appropriate, no scaling. Equipment and recipes diverse; regional variants possible. Stable entries, documented updates and player approval where material; no arbitrary mid-encounter changes.

Preserve legitimate synergy and exceptional specialization; correct infinite resources, recursive effects, duplication and fundamental contradictions. Test representative heavy warrior, duelist, assassin, archer, archmage, battle mage, healer, artifact specialist, craftsman, merchant, leader and generalist at levels1/4/10/20/30 and optimized extremes; not equal combat power for every profession. Audit vitality and healing, derived resource changes, Overcast/mastery/focus interactions, item/personal capacity, crit/DR/penetration/decisive effects, commercial arbitrage, respec eligibility, bonus perk cap. Difficulty grounded in world, no plot armor, no fudging, permanent death in timeline, reloading player discretion. Catalogue entries have stable ID, revision, requirements, costs, tags, effects, conditions, activation, duration, scaling/rounding, stacking, tests and relevant dependencies. Creature/item/recipe-specific fields in schema, not just prose.

## XX. Codex implementation and acceptance plan

This phase consolidates approved design; no new mechanics are declared by this handoff. Codex should build in testable milestones, not deliver a superficial monolith.

| Milestone | Deliverable | Exit evidence |
|---|---|---|
| M0 Contract and audit | Versioned schema/API proposal, rule-to-test traceability, discrepancy register | Review of all I–XIX; no silent substitutions |
| M1 Foundation | SQLite, dispatcher, dice, atomic transactions, clock/scheduler, event audit | Unit tests, idempotency and rollback proof |
| M2 Character mechanics | Attributes/resources, skills, XP, perk schema, creation/respec | Formula/budget/level tests; draft UI contract |
| M3 Combat and magic | Combat, injuries, cast/mastery/research/concentration/vitality, decisive adjudication | Mechanic integration and exploit tests |
| M4 Items and professions | Equipment/capacity, enchants/charges, inventory, alchemy, crafting | Resource conservation, capacity and production tests |
| M5 Economy and social | Markets, accounts/property, NPC knowledge/relationships/factions | Scoped transactions, secrecy and accounting tests |
| M6 World and narrative | Geography/map renderer, travel, discovery, quest records, adaptive authoring interface | Valid fixture import, route/deadline and journal tests |
| M7 Persistence and interface | Portable bundles, verified resumes, views and fallback | Cross-environment transfer, corruption/migration tests |
| M8 Catalogues | Import ChatGPT-authored approved entries incrementally | Schema/content validation, balance matrix |
| M9 Integration/benchmarks | Simulated campaign + large fixtures, all regressions | Actual measurements, test reports, known limitations |
| M10 Release candidate | Portable engine, authoring kit, DM protocol, documentation, acceptance report | Player review and explicit approval; no automatic campaign activation |

Work on engine foundation may proceed while creative catalogues are authored separately. Use clearly labelled synthetic test fixtures, never pass them off as final lore or catalogue. Implement importer and authoring templates early so ChatGPT can write content in machine-readable form without editing code. Do not generate a new actual campaign until engine/content readiness and player instruction. No existing Sophia continuation or migration.

### Deliverables required from Codex

1. Portable runnable Python engine, SQLite schema/migrations, dispatcher and documented commands, deterministic audit and indexed scheduling.
2. Schema definitions and authoring templates for core catalogues, campaign world/geography, NPCs, factions, quests, concealed secrets, player-visible knowledge, calendar, state and revisions; import/export validation and mapping/route tools.
3. Player and DM workflow protocols, scene caching/context contract, view schemas, plain-text fallback, creation draft, save/restore procedure and error handling.
4. Automated test suite and traceability matrix from this specification to implementation/tests, benchmark scripts/results and realistic test fixtures; test evidence must be real execution, not invented output.
5. Decision register with approved answers incorporated, outstanding blockers plainly stated, no hidden redesign. Release notes, version/fingerprint, verified release bundle, reproducible startup and resume instructions. Explicit report of implemented, partial and unimplemented functionality.

### Engineering decisions allowed without game-rule changes

Select practical Python/SQLite versions, internal table names, serialization, indexes, dispatch format, deterministic fixture seeds, test framework, map rendering library, packaging conventions and cache mechanics; document these. Do not require unnecessary external services, undocumented ChatGPT UI APIs or a continuously running process. Dependencies should be portable to the target execution environment. If a capability depends on unavailable storage/tools, identify the limitation and supported fallback. Do not claim tests/benchmarks or file operations were completed without evidence.

### Decision register — unresolved details, not authorization to improvise

The following arise from the approved design and need precise rules or catalogue-specific definitions before the affected mechanics are finalized. They are not reasons to delay unrelated implementation. Present proposed resolutions for player approval; do not quietly change approved values.

| ID | Topic | Required clarification |
|---|---|---|
| D01 | Outcome semantics | When near success or natural1/20 degree shifts change binary opposed, concentration, learning or resistance checks; preserve standard attack exception. Define tie policy for opposed total and natural adjustments consistently. |
| D02 | Damage/health | Injury duration, bleeding progression, exact zero-HP survival timing and further damage/overkill; Mend's immediate-threat scope vs finite healing dice, catastrophic injury vs greater restoration; specify outcomes without making HP abstract. |
| D03 | Resource accounting | Define proper rest for vitality cap recovery, order with natural HP recovery, zero-HP sacrificial cast that heals self, reservoir selection/payment order, MP for Unkindled, effective-stat changes and current/max clamping without resource creation. |
| D04 | Spell cost/potency | Exact modifier order, minimum MP, rounding, Overcast on dice/flat effects and multiple targets, mastery and perks/focus scaling, modification failure resource use, extreme check and backlash. |
| D05 | Concentration/anti-magic | Multiple concentration effects: one or multiple checks and choice of loss; DC/attribute for counterspell/dispel, degrees and suppression. |
| D06 | Learning/research | Exceptional learning SXP bonuses; research stage/check criteria, progress and costs, hybrid advancement allocation, teaching and partial-hour rounding. |
| D07 | Combat actions | Heavy additional die for multi-die weapons, versatile die steps, reaction timing, movement/reload, shield techniques, reach/engagement, negative offhand attribute damage, armor+encumbrance penalty stacking. |
| D08 | Armor Handling | Clarify cumulative rank benefits vs replacement, when skill bonus stacks with underlying action skill, shield proficiency requirements, resistance and vulnerability simultaneous precedence, mixed damage components. |
| D09 | Arcane Capacity | Player exempted weapons; accepted follow-up distinguished weapon-intrinsic vs continuous wearer-affecting effects. Confirm any disputed cases (e.g. sword granting wearer STR). Define overload cadence, checks, damage, suppression/recovery, exact percent boundaries, effects of duplicate worn enchantments. |
| D10 | Enchantment/consumables | Exact material/MP requirements, overloaded item resolution, charges and recharge rates, item capacity/material modifiers, quality effect rounding, alchemy failures, recipe learning and duration/temporary attribute eligibility. |
| D11 | Crafting/logistics | Material quality caps, batch failures, quality advancement and time accounting, repair prices/time, fractional durability thresholds, spatial volume and logistics. |
| D12 | Economy | Market multipliers and price rounding, recurring contracts/tax periods, finite supply and profit model, avoid infinite money without invalidating legitimate production. |
| D13 | Perk respec | Approved individual 50s vs full reset 25c×level² creates cheaper full resets at low levels (e.g. level1 25c). Do not silently reprice; confirm intended relationship if balancing. Define dependent perk refund, temporary disabled spells/gear, available points after respec. |
| D14 | Creation | Exact ancestry traits, trade skill registry, starting spell eligibility, unique background assets/liabilities, unspent attribute treatment, default current/skill XP for allocated ranks, custom starting scenario balance. |
| D15 | World/cosmology | Final core ancestry roster, fixed cosmological facts beyond eight currents, calendar defaults, world import/geography formats and existing-world branch/continuation UI. |
| D16 | Narrative/editorial | Exact authoring templates and secret projection, campaign readiness review, adaptive authoring trigger/approval and checkpoint resume. No numeric score substitutes for literary review. |
| D17 | Catalogues | All final spells/perks/items/recipes/creatures and exact effects are not yet authored; illustrative examples are not complete balance approval. Use test fixtures until supplied. |
| D18 | Persistence and performance | Actual target runtime storage availability, portable save transfer verification, resume behavior, fingerprint convention and benchmark environment. No performance claim before tests. |

## Final handoff status

Systems I–XIX and their explicit amendments were approved during design; XX is this consolidation. This document is the new baseline for Codex, superseding earlier redevelopment briefs where inconsistent. The engine, complete catalogues, actual campaign content and acceptance testing are not delivered by this document. Player approval required before activation and for material unresolved rules. Any omission identified in review should be added to this document or an explicit versioned amendment, not reconstructed through guesswork.
