# Caldris 6.0 — Perk catalogue v0.1

**Consolidated player review draft · 150 perks · No spell catalogue spoilers**

This catalogue is a proposed implementation of System XIV. All entries cost one perk point. Natural attributes, not equipment-enhanced attributes, satisfy thresholds. All named prerequisites are required. All trees are classless; “Kindled” entries require magical aptitude. Unmarked entries are available to either aptitude. Hybrid tier II requires +3 in both attributes, hybrid tier III +5 in both. Normal actions remain available without perks unless a perk explicitly unlocks a distinct technique.

## Reading and general implementation conventions

- **Passive:** always applied when eligible. **Active:** deliberately invoked with the listed cost and action timing. **Reactive:** triggered by a stated event; consumes a reaction when specified. **Conditional:** triggered automatically if eligible. **Transformative:** changes an existing rule or unlocks a major ability; exact activation follows its text.
- All perks require ownership and currently satisfied prerequisites. Perks do not change attributes themselves unless explicitly stated. Resource maximum adjustments follow M2 ruling D03; no free recovery from capacity changes.
- Bonuses apply only to the specified event, once per stated trigger. Where a perk says “replaces,” use the stated replacement. Otherwise distinct applicable bonuses stack subject to base rules; advantage never stacks. Durations begin at the triggering event. Percent progress multipliers multiply progress, not time; round required work up to whole minutes when converting to a schedule. No perk permits impossible actions, creates free inventory, removes material requirements, or bypasses established spell eligibility.
- Discounts cannot make a cost negative. Costs explicitly reduced to zero are free; where an effect states a minimum, enforce it. Resolve reactions and additional choices before rolling unless a perk specifically permits a post-roll response. All new dice and rerolls are engine-generated and auditable; rerolls replace the original result as specified. A once-per-encounter or once-per-event benefit cannot be reset by artificially splitting the same encounter or event.
- These are authoring definitions, not executable handlers. Codex must integrate and test them against the engine and bring genuine conflicts to review. No spell names, hidden items or campaign content are disclosed here.

## Tree overview

| Tree | I (+1) | II (+3) | III (+5) | IV (+7) | Total |
|---|---:|---:|---:|---:|---:|
| Strength | 6 | 6 | 5 | 3 | 20 |
| Agility | 6 | 6 | 5 | 3 | 20 |
| Vitality | 6 | 6 | 5 | 3 | 20 |
| Intelligence | 6 | 6 | 5 | 3 | 20 |
| Spirit | 6 | 6 | 5 | 3 | 20 |
| Charisma | 6 | 6 | 5 | 3 | 20 |
| Hybrid (both attributes) | — | 15 | 15 | — | 30 |
| **Total** | **36** | **51** | **45** | **18** | **150** |

## Strength (STR) — 20 perks

### Tier I — Natural STR +1

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Powerful Build** | Passive | Increase carrying capacity by 20 kg before encumbrance thresholds are applied; does not increase vehicle capacity or weapon handling Strength. |
| **Heavy Hitter** | Passive | Add 2 flat damage to successful melee weapon attacks made with a heavy weapon. Apply once per target per attack, not per die. |
| **Iron Grip** | Passive | Gain +2 on checks to resist being disarmed and to maintain an existing grapple against escape. |
| **Forceful Blow** | Passive | Gain +2 on your opposed shove checks. A successful shove may move the target 1 m farther if space permits. |
| **Shield Arm** | Passive | Shield bash costs 1 SP instead of 2; gain +2 on checks to brace a wielded shield against displacement. |
| **Laborer's Strength** | Passive | Multiply progress per hour of manual digging, hauling or demolition by 1.25 when Strength is the limiting factor; does not create materials or speed up travel. |

### Tier II — Natural STR +3

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Armor Breaker** | Passive; Heavy Hitter | Successful melee attacks with heavy weapons gain 2 additional penetration against worn physical armor; cannot bypass magical resistance or force barriers. |
| **Sweeping Strike** | Passive; Heavy Hitter | Reduce the SP cost of Cleave by 2; both targets still require separate attack resolution. |
| **Wrestling Expert** | Passive; Iron Grip | Gain +2 on checks to initiate grapples; initiating a grapple costs 1 SP instead of 2. |
| **Driving Charge** | Active; Forceful Blow | Once per turn, after moving at least 5 m in a straight unobstructed line toward a target, spend 2 SP and use your action for one melee attack with +2 flat damage. On hit, may attempt a shove without another action or SP; resolve opposition normally. |
| **Shield Ram** | Active; Shield Arm | As an action spend 2 SP for a shield bash. On hit, also attempt a normal opposed shove without an additional action or SP cost. Requires a shield and reachable target. |
| **Siegebreaker** | Passive; Laborer's Strength | Double final damage of successful physical melee attacks against nonliving, non-creature physical barriers and structures after DR. Does not affect constructs, worn items or magical barriers. |

### Tier III — Natural STR +5

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Brutal Critical** | Passive; Heavy Hitter | On a successful natural-20 STR-based melee weapon attack, add one extra base weapon damage die after ordinary critical doubling; not an extra full damage roll. |
| **Relentless Assault** | Conditional; Heavy Hitter | Once per combat round, recover 3 SP when your melee attack genuinely defeats a hostile creature posing a meaningful threat. No reward for repeat defeat of the same creature in that encounter, helpless victims or staged opponents. |
| **Crushing Hold** | Active; Wrestling Expert | While maintaining a grapple, spend 2 SP and your action to deal 1d6+STR bludgeoning damage, min 0, after winning an opposed grapple check. Normal DR and injury rules apply; losing does not automatically end your existing hold. |
| **Linebreaker** | Passive; Driving Charge | When Driving Charge succeeds against a target, you may follow it into the space it vacates, up to 3 m, without additional movement expenditure. Cannot move through occupied or obstructed space. |
| **Shield Fortress** | Reactive; Shield Ram | When using Block with a shield, reduce the physical damage of that triggering attack by 2 after DR and before resistance/vulnerability; costs the usual Block reaction and SP. |

### Tier IV — Natural STR +7

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Titan's Grip** | Transformative; Armor Breaker | Wield a normally two-handed heavy melee weapon in one hand at its normal base dice, reach and properties; still meet handling requirements. May equip a shield or light off-hand weapon, but may not dual-wield two heavy weapons or gain off-hand attacks with a heavy weapon. |
| **Unstoppable Force** | Transformative; Linebreaker | Once per turn when using Driving Charge, choose up to two additional reachable hostile creatures adjacent to the first target; resolve a separate opposed shove against each after the attack hits. No additional damage, no movement through solid barriers, no bypass of size feasibility. |
| **Master of the Clinch** | Transformative; Crushing Hold | When you win an opposed grapple check by 5 or more, choose either to restrain one free limb while maintaining the grapple or to move the target up to 3 m within available movement. A restrained limb cannot be used until the grapple ends or the target wins an escape check; no automatic helplessness or decisive damage. |

## Agility (AGI) — 20 perks

### Tier I — Natural AGI +1

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Fleetfoot** | Passive | Increase ordinary combat movement by 3 m before movement penalties and multipliers. Does not increase daily travel distance automatically. |
| **Light Fingers** | Passive | Gain +2 on Sleight of Hand checks involving discreet manipulation or theft. |
| **Quick Draw** | Passive | Once per turn, switch between accessible weapons or a handheld focus as a free minor action instead of an action. Does not retrieve packed items or equip armor. |
| **Surefooted** | Passive | Gain +2 on Acrobatics checks to balance, land safely or traverse unstable footing; difficult terrain and supernatural obstacles still apply. |
| **Marksman's Eye** | Passive | Gain +1 on ranged weapon attack rolls against targets outside engaged range while not moving on the current turn before the shot. |
| **Silent Step** | Passive | Gain +2 on Stealth checks specifically to move quietly; does not conceal visibility, tracks or other evidence. |

### Tier II — Natural AGI +3

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Dual Weapon Expert** | Passive; Quick Draw | Reduce the SP cost of eligible light off-hand weapon attacks from 2 to 1. No additional off-hand attacks or positive off-hand attribute damage. |
| **Evasive Reflexes** | Reactive; Fleetfoot | Gain one additional reaction per combat round restricted to Dodge or Parry. At most one defensive reaction from you per triggering attack; normal costs apply. |
| **Deadeye** | Passive; Marksman's Eye | Reduce partial or substantial cover's defense bonus by 2 on ranged weapon attacks, to a minimum of 0; no effect on total cover. |
| **Ghostwalk** | Passive; Silent Step | Moving at up to your normal movement rather than a cautious pace does not by itself penalize a Stealth check; running, open observation and noisy terrain still matter. |
| **Escape Artist** | Passive; Surefooted | Gain +3 on checks to escape a grapple or mundane restraint; no effect on restraints that cannot physically be escaped. |
| **Precision Strike** | Passive; Quick Draw | With a finesse melee weapon or ranged weapon, reduce Called Strike's added attack DC from +5 to +3. Normal SP cost and injury resolution apply. |

### Tier III — Natural AGI +5

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Riposte** | Reactive; Evasive Reflexes | Once per round when a melee attack misses specifically because of your successful Parry defense bonus, spend 2 additional SP and immediately make one melee counterattack with a wielded weapon against that attacker if reachable. Uses the same reaction, no off-hand follow-up. |
| **Longshot** | Passive; Deadeye | For bows and crossbows increase effective range by 50% (round down to whole meters); maximum range remains twice the revised effective range. No effect on total cover. |
| **Opportunist** | Conditional; Precision Strike | Once per round add 1d6 precision damage to a successful finesse or ranged weapon attack when you had advantage on its attack roll. Apply before DR; not doubled by criticals. |
| **Vanishing Act** | Active; Ghostwalk | Once per turn spend 2 SP to attempt a Stealth check as part of movement rather than using your action, provided you reach genuine concealment or break line of sight. Does not create concealment or erase witnesses' knowledge. |
| **Acrobatic Recovery** | Passive; Escape Artist | Standing from prone costs no movement once per turn; gain +2 on physical resistance checks to avoid being knocked prone. Does not end immobilization or other conditions. |

### Tier IV — Natural AGI +7

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Perfect Evasion** | Reactive; Evasive Reflexes | Once per round when an attack against you hits despite your Dodge, you may spend 3 additional SP using the same reaction to increase your defense by 4 against that attack only; recompute hit using original dice, not a reroll. No effect on unavoidable damage. |
| **Phantom Step** | Transformative; Vanishing Act | Once per turn after a successful Vanishing Act check, move an additional 5 m along a physically traversable route without consuming movement. Any new exposure can reveal you normally; not teleportation or magical invisibility. |
| **Peerless Precision** | Transformative; Opportunist | Once per turn when making a finesse or ranged Called Strike, choose before rolling to spend 2 additional SP to ignore up to 3 physical armor DR on that strike and gain +2 on the attack. Normal injury resistance and reach apply. |

## Vitality (VIT) — 20 perks

### Tier I — Natural VIT +1

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Hardy** | Passive | Increase maximum HP by 6; apply ordinary maximum-change rules, not free healing. |
| **Deep Reserves** | Passive | Increase maximum SP by 4; apply ordinary maximum-change rules. |
| **Resilient** | Passive | Gain +2 on VIT-based physical resistance checks against environmental hazards and injury; not on attack defense or damage reduction. |
| **Long Haul** | Passive | Increase sustainable walking distance by 20% before terrain and weather adjustments; no automatic benefit to mounts, forced marches or movement in combat. |
| **Second Wind** | Active | Once per encounter as an action recover 4 SP, capped at maximum. Requires consciousness and a genuine combat or strenuous encounter; cannot reset by briefly leaving it. |
| **Weathered** | Passive | Gain +2 on VIT resistance checks against harmful ambient heat and cold, excluding direct attacks; compatible with Resilient but total perk bonus on the same check capped at +3. |

### Tier II — Natural VIT +3

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Rapid Recovery** | Passive; Hardy | Safe eight-hour rest restores an additional 15% of normal maximum HP (round down), capped at recoverable maximum; does not repair injuries beyond rest's normal scope. |
| **Pain Tolerance** | Passive; Resilient | Reduce numerical penalties caused solely by pain from physical injuries by 2, to a minimum penalty of zero. No effect on structural loss of function, bleeding or incapacitation. |
| **Efficient Exertion** | Passive; Deep Reserves | Reduce Sprint SP cost by 1; restore full SP after 5 minutes of safe rest instead of 10. |
| **Iron Constitution** | Passive; Resilient | Gain +3 on physical resistance checks against disease, infection and poison, replacing rather than stacking with Resilient on those checks; no automatic immunity or removal of existing condition. |
| **Steady March** | Passive; Long Haul | When walking or hiking while encumbered up to 100% of carrying capacity, ignore the movement penalty arising from the 75–100% load band; also gain +2 on Endurance checks for extended travel. |
| **Hold the Line** | Reactive; Second Wind | When a hostile effect would physically displace or knock you prone, spend 1 SP and a reaction for advantage on the corresponding resistance check. Cannot resist impossible forces solely through this perk. |

### Tier III — Natural VIT +5

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Refuse Death** | Conditional; Hardy | Once per encounter when reduced to 0 HP by non-instantly-lethal damage, add 2 rounds to your initial dying survival window. No extra window for later damage, no stabilization, no protection from decisive instant death. |
| **Immovable** | Passive; Hold the Line | Gain +2 on opposed checks to resist grapples and shoves. Hold the Line costs 0 SP but still consumes a reaction. |
| **Seasoned Body** | Passive; Rapid Recovery | Natural safe eight-hour HP recovery gains a further 10% of normal max HP (round down), in addition to Rapid Recovery. No separate healing event or injury cure. |
| **Unflagging** | Passive; Efficient Exertion | Once per turn reduce one paid physical maneuver's SP cost by 1 after other discounts (minimum 1 if original cost was positive, unless another rule expressly makes it free); does not apply to reaction or magic costs. |
| **Survivor's Instinct** | Passive; Iron Constitution | Gain advantage on VIT resistance checks against noncombat environmental hazards when failure would cause severe injury or death. Never negates exposure, lack of oxygen or impossible survival. |

### Tier IV — Natural VIT +7

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Indomitable** | Reactive; Refuse Death | Once per encounter, after failing an injury resistance check, reroll it once using the same modifiers and take the new result. No reroll of attack, damage or decisive outcomes; requires no action and works if the triggering injury incapacitates you. |
| **Marathoner** | Transformative; Unflagging | Once per turn your first Sprint costs 0 SP; restore full SP after 1 minute of safe rest. Does not regenerate SP during combat or remove carrying penalties. |
| **Living Fortress** | Transformative; Immovable | Reduce incoming physical damage by 3 after armor DR and before resistance/vulnerability, min 0, when conscious and physically capable of bracing. Excludes vitality sacrifice, internal disease and decisive damage. Does not grant additional armor penetration targets. |

## Intelligence (INT) — 20 perks

### Tier I — Natural INT +1

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Well Read** | Passive | Multiply spell-learning and deliberate theoretical skill-study progress per hour by 1.25 after ordinary method and INT multipliers; not practical practice, instruction time or original research. |
| **Analyze** | Passive | Gain +2 on Investigation checks to reconstruct physical evidence or identify inconsistencies in documents; conclusions remain limited to available evidence. |
| **Clinical Eye** | Passive | Gain +2 on Medicine checks for diagnosis and determining an appropriate course of treatment; does not grant treatment knowledge or magical detection. |
| **Methodical Craftsman** | Passive | Gain +2 on crafting checks for mundane non-consumable objects when working from a complete known design with proper tools; no bonus to enchanting or alchemy. |
| **Experimental Mind** | Passive | Gain +2 on theory-stage checks for original magical or mundane research; does not apply to experimental practical checks or routine learning. |
| **Field Scholar** | Passive | Gain +2 on Lore checks involving physical remains, inscriptions and historical records that you can directly examine; does not grant knowledge absent from evidence. |

### Tier II — Natural INT +3

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Polymath** | Passive; Well Read | Multiply progress per hour of deliberate theoretical study of nonmagical skills by a further 1.2; no effect on actual practice or character XP. |
| **Forensic Reconstruction** | Active; Analyze | Spend 10 minutes examining an accessible scene with relevant evidence; gain advantage on one Investigation check reconstructing a specific sequence of past events. Once per scene unless materially new evidence is found; cannot reveal unobservable facts. |
| **Steady Hands** | Passive; Clinical Eye | Gain +2 on Medicine checks to perform nonmagical treatment; halve time for routine nonmagical stabilization when tools and access permit, minimum one combat action. No change to treatment limits. |
| **Efficient Craftsman** | Passive; Methodical Craftsman | Multiply progress per hour of mundane non-consumable crafting by 1.25; material requirements and quality DC unchanged. Does not accelerate gathering, alchemy or enchanting. |
| **Spell Architect** | Passive; Kindled; Experimental Mind | Reduce creative spell-modification DC by 2, excluding cosmetic changes and original research; normal MP, current and INT restrictions apply. |
| **Archivist** | Passive; Field Scholar | Multiply progress per hour of searching organized records for a specified subject by 1.5; gain +2 on checks to locate a relevant accessible source, not on the subsequent factual interpretation. |

### Tier III — Natural INT +5

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Master Researcher** | Passive; Experimental Mind | Multiply original research progress per hour by 1.5 for magical or mundane projects you personally conduct. Does not bypass feasibility, research stages, materials or skill checks. |
| **Arcane Innovator** | Passive; Kindled; Spell Architect | Reduce additional MP for minor, moderate or major creative spell modifications by 1, minimum 1 additional MP; reduce fundamental reconstruction surcharge by 1 if positive, also minimum 1. No cost discount to the original spell. |
| **Master Artisan** | Passive; Efficient Craftsman | Reduce superior and masterwork target quality DC modifiers for mundane non-consumable crafting by 2; no change to material limits or lower quality modifiers. |
| **Clinical Authority** | Passive; Steady Hands | When performing a qualified nonmagical treatment, a near success counts as ordinary success if the treatment is feasible and not experimental. Does not apply to diagnosis, magical casting or other check types. |
| **Living Index** | Passive; Archivist | Gain advantage on Lore checks to recall information you have previously studied or directly documented; no recall of facts never known and no bypass of deliberate secret-knowledge restrictions. |

### Tier IV — Natural INT +7

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Revolutionary Mind** | Transformative; Master Researcher | Once per research project, after a failed theory-stage check (including severe failure), choose to spend additional work equal to 10% of that stage's originally established workload instead of the usual failure-related additional work. Preserve normal material loss and hazards; then attempt that stage again. No instant breakthrough or free retries. |
| **Perfect Understanding** | Transformative; Polymath | On a failed or near-success learning check for a complete instructional source (spell or known recipe), halve the additional work required, round up to whole minutes; severe failure unchanged. Does not bypass the learning check or grant unavailable knowledge. |
| **Master of Methods** | Transformative; Master Artisan | Once per mundane non-consumable craft project at initiation, choose either +3 on that check or, at project initiation, reduce required work by 25% (round up to whole minutes). Choice cannot be revised; no quality beyond material limits, no duplicate application to individual batch units. |

## Spirit (SPI) — 20 perks

### Tier I — Natural SPI +1

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Mana Well** | Passive; Kindled | Increase maximum personal MP by 6; follow ordinary maximum-change rules. |
| **Steady Mind** | Passive | Gain +2 on Concentration checks to maintain an ongoing effect through disruption; no additional concentration slots and no bonus to unrelated checks. |
| **Arcane Vessel** | Passive | Increase personal Arcane Capacity by 4; available to Unkindled characters, no effect on item capacity. |
| **Inner Resolve** | Passive | Gain +2 on SPI-based resistance checks against fear, compulsion or mental intrusion; not a passive magical-defense bonus. |
| **Attuned Sense** | Passive | Gain +2 on Spiritual Attunement checks to interpret a perceptible spiritual or magical phenomenon. Does not independently detect magic or grant channeling. |
| **Reservoir Keeper** | Passive; Kindled | Multiply progress per hour of personally transferring mana into a compatible reservoir by 1.5; actual MP transferred remains conserved, normal reservoir capacity and access apply. |

### Tier II — Natural SPI +3

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Mana Recovery** | Passive; Kindled; Mana Well | Increase eligible natural MP regeneration by 2 per hour; no recovery during combat, exertion or maintained concentration. |
| **Overcast** | Active; Kindled; Mana Well | Unlock Enhanced Overcast for spells with defined scalable effects: multiply applicable base effect and MP by 1.5, round mana up. Declare intensity before resolution; no change to INT eligibility, non-scalable effects or required checks. Use the engine's approved ordering for modifiers. |
| **Dual Focus** | Passive; Kindled; Steady Mind | May maintain two simultaneous concentration effects instead of one. Each effect resolves its own disruption check; no natural MP regeneration while any effect is maintained. |
| **Deep Capacity** | Passive; Arcane Vessel | Increase personal Arcane Capacity by a further 6; stacks with Arcane Vessel. No effect on item capacity or overload thresholds. |
| **Blood Channel** | Passive; Kindled; Mana Well | Vitality casting sacrifices 1 HP for the first missing MP of each eligible cast and 2 HP for each additional missing MP. All sacrificed HP reduces recoverable maximum; normal eligibility and incapacitation remain. |
| **Spiritual Ward** | Reactive; Inner Resolve | When targeted by a magical effect resolved against magical resistance, spend a reaction and 2 SP to gain +3 magical resistance against that effect only; declare before attack/opposition roll. No effect on physical-defense spells or automatic effects. |

### Tier III — Natural SPI +5

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Font of Power** | Passive; Kindled; Mana Recovery | Increase maximum MP by a further 8 and eligible natural regeneration by a further 1 per hour; stacks with Mana Well and Mana Recovery. No change to prohibited regeneration periods. |
| **Greater Overcast** | Active; Kindled; Overcast | Unlock Greater Overcast at 2 times MP and applicable scalable effect; same restrictions as Enhanced. Intensities are alternatives, never multiplied together. |
| **Triple Focus** | Passive; Kindled; Dual Focus | Increase simultaneous concentration capacity to three instead of two. All effects still independently check disruption; no mana recovery while maintaining any concentration. |
| **Blood Mastery** | Passive; Kindled; Blood Channel | For vitality casting, replace Blood Channel's cost rule with 1 HP per missing MP. Every HP sacrificed still reduces recoverable maximum; cannot sacrifice more HP than available or avoid incapacitation. |
| **Spiritual Anchor** | Passive; Spiritual Ward | Gain advantage on SPI-based checks against forced possession or involuntary spiritual displacement when resistance is possible; Spiritual Ward costs 1 SP instead of 2. No passive immunity. |

### Tier IV — Natural SPI +7

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Extreme Overcast** | Transformative; Kindled; Greater Overcast | Unlock Extreme Overcast at 3 times MP and applicable scalable effect. When the spell or declared circumstances require a control check, resolve it at the predeclared difficulty; never waive risks, requirements or current boundaries. Other intensities remain available. |
| **Mana Nexus** | Transformative; Kindled; Font of Power | Increase maximum MP by a further 12. Once per safe eight-hour rest cycle, after 10 minutes of uninterrupted meditation outside combat and with no concentration effects, restore up to 8 spent personal MP. Cannot exceed maximum or recharge reservoirs directly; reset only after completing safe eight-hour rest. |
| **Living Relic** | Transformative; Deep Capacity | Increase personal Arcane Capacity by a further 10 and allow one active wearable enchantment of your choice to contribute 2 less wearer load, minimum 0. Change selection only outside combat/unresolved encounters; no change to item capacity, weapon-independent rules or overload thresholds. |

## Charisma (CHA) — 20 perks

### Tier I — Natural CHA +1

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Silver Tongue** | Passive | Gain +2 on Persuasion checks in genuine conversation; no effect on impossible requests or automatic agreements. |
| **Liar's Face** | Passive | Gain +2 on Deception checks to communicate a deliberate falsehood; does not fabricate evidence or alter listeners' memories. |
| **Merchant's Eye** | Passive | Gain +2 on Commerce checks to appraise accessible goods, evaluate offers or identify an anomalous price; no automatic knowledge of undiscovered markets. |
| **Inspiring Presence** | Passive | Gain +2 on Leadership checks to organize willing participants in a defined shared task; does not override their judgment or consent. |
| **Stagecraft** | Passive | Gain +2 on Performance checks involving an intentional performance for an audience; no automatic revenue or fame. |
| **Intimidating Bearing** | Passive | Gain +2 on Intimidation checks when your threat is credible to the target; consequences and target autonomy remain. |

### Tier II — Natural CHA +3

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Negotiator** | Passive; Silver Tongue | Gain advantage on Persuasion checks for a negotiated agreement when offering a real reciprocal concession. The concession must be declared before rolling; cannot make impossible terms acceptable. |
| **Whisper Network** | Passive; Liar's Face | Multiply progress per hour of discreetly gathering rumors from existing willing or paid contacts by 1.5; gain +2 on checks to identify which existing contact might know a specified subject. Does not create contacts or guaranteed information. |
| **Bargain Broker** | Passive; Merchant's Eye | Gain +2 on Commerce checks for negotiating actual transaction terms; not cumulative with Merchant's Eye for the same check. Prices remain bounded by genuine supply, demand and willingness. |
| **Commanding Voice** | Active; Inspiring Presence | As an action spend 2 SP to direct one willing ally within 10 m who can hear and understand you; the ally gains +2 on their next weapon attack or physical skill check toward the declared task before the end of their next turn. Does not grant an action, force compliance or stack with itself. |
| **Captive Audience** | Active; Stagecraft | After at least 1 minute of a willing audience's attention, gain advantage on one Performance check for the ongoing act; once per performance. Does not compel attendance or prevent interruption. |
| **Measured Threat** | Passive; Intimidating Bearing | Gain advantage on Intimidation checks to obtain surrender or withdrawal when the target recognizes an immediate credible threat and has a viable alternative to fighting. No forced surrender or consequence immunity. |

### Tier III — Natural CHA +5

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Master Manipulator** | Passive; Whisper Network | Gain +2 on checks to detect inconsistencies in a person's stated motives through conversation, using an appropriate single skill; when you exploit a genuinely established motive in a Deception check, gain advantage. No mind reading or knowledge of concealed motives by fiat. |
| **Second Offer** | Passive; Negotiator | Once per materially distinct negotiation, after a failed non-hostile Persuasion check, you may offer a new genuine concession and make one new check if the counterparty remains willing to negotiate. Both outcomes persist; no reroll of the same offer, no legal immunity. |
| **Trade Strategist** | Passive; Bargain Broker | Gain +2 on Commerce checks to plan procurement, distribution or inventory strategy for an actual business; multiply personal planning progress per hour by 1.25. No automatic price change, free income or passive company-wide multiplier. |
| **Rally** | Active; Commanding Voice | Once per combat encounter, spend your action and 3 SP to allow up to three willing allies within 10 m who can hear and understand you to immediately make a new resistance check against an ongoing fear effect that permits resistance. No free movement, action, immunity or effect on non-fear conditions. |
| **Renowned Performer** | Passive; Captive Audience | On a successful meaningful public Performance check, gain +2 on a subsequent applicable Persuasion check with an audience member who witnessed it within 24 hours; once per person per performance. Reputation still follows witnessed events and ordinary propagation. |

### Tier IV — Natural CHA +7

| Perk | Type / prerequisite | Mechanical effect |
|---|---|---|
| **Born Leader** | Transformative; Rally | Commanding Voice can target up to three willing allies instead of one for the same action and SP; each chooses an eligible next check. Range increases to 20 m; no stacking or additional actions. |
| **Legendary Presence** | Transformative; Negotiator | Once per materially distinct consequential social encounter, before rolling a feasible Persuasion or Intimidation check, choose to gain +4 on that check instead of any other CHA-tree flat bonus. Normal advantage, evidence, reputation, consequences and autonomy apply. |
| **Master of Masks** | Transformative; Master Manipulator | After at least 1 hour preparing a credible cover identity with appropriate access to clothing, documents or a plausible story, gain advantage on Deception checks specifically to maintain that identity. Does not create documents, change appearance, erase evidence or grant advantage against observers with conclusive contrary evidence. |

## Hybrid specializations — 30 perks

### Strength + Agility

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Weaponmaster** | +3 each; Passive; Heavy Hitter; Quick Draw | When using a versatile melee weapon two-handed, gain +1 on its attack roll; when wielding it one-handed gain +1 on Parry defense granted by that weapon. Stance benefits are mutually exclusive for a given attack or reaction. |
| **Adaptive Blade** | +5 each; Reactive; Weaponmaster | Once per round after a successful melee attack with a versatile weapon, change grip between one and two hands without an action if the necessary hand is free. Your first subsequent Parry before your next turn costs 1 less SP, minimum 0; still consumes a reaction. |

### Strength + Vitality

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Juggernaut** | +3 each; Passive; Heavy Hitter; Deep Reserves | When wearing heavy armor and meeting its Strength requirement, reduce the armor's additional strenuous maneuver SP cost by 1 (minimum 0). Does not stack with Armor Handling removal of that same surcharge. |
| **Iron Advance** | +5 each; Active; Juggernaut | Once per turn spend 2 SP as part of normal movement to ignore nonmagical difficult footing caused by loose debris or mud for that movement. Gain +2 against displacement triggered along that path; no passage through barriers or immunity to hazards. |

### Strength + Intelligence

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Master Artificer** | +3 each; Passive; Laborer's Strength; Methodical Craftsman | Gain +2 on Artifice checks to design or construct nonmagical mechanical devices using known principles and suitable tools; multiply personal construction progress per hour for such projects by 1.25, not for gathering or enchanting. |
| **Enginewright** | +5 each; Passive; Master Artificer | When constructing a nonmagical mechanical device for which you have a validated design, reduce target quality DC modifier by 2 for fine or better quality; does not stack with Master Artisan for the same check. Engineering feasibility, materials and safety constraints remain. |

### Strength + Spirit

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Spellblade** | +3 each; Active; Kindled; Heavy Hitter; Mana Well | Once per turn before rolling a melee weapon attack, spend 2 personal MP to add 1d6 magical force damage if it hits. Use the weapon's normal attack defense, resolve physical and magical components by their respective protections; bonus die not doubled on critical. This is a perk technique, not an Arcane spell or new affinity; requires natural Arcane affinity or a known Arcane spell of tier I or higher to activate, not to purchase. |
| **Battle Conduit** | +5 each; Passive; Kindled; Spellblade | After hitting with an attack empowered by Spellblade, gain +2 on the next concentration maintenance check caused by damage before the start of your next turn. Once per round; no additional damage or stored mana. |

### Strength + Charisma

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Warlord** | +3 each; Active; Forceful Blow; Inspiring Presence | When your opposed shove succeeds against a hostile target, spend 1 additional SP to give one willing ally within 10 m who can see you +2 on their next melee attack against that target before the end of their next turn. Once per round; does not stack with Commanding Voice on that attack. |
| **Vanguard Captain** | +5 each; Passive; Warlord | Warlord may affect up to two willing allies instead of one. Additionally, gain +2 on Leadership checks to organize willing combatants for a specific breach or defensive formation; no forced actions or automatic victory. |

### Agility + Vitality

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Survivalist** | +3 each; Passive; Surefooted; Long Haul | Gain +2 on Survival checks to traverse hazardous natural terrain and locate a feasible campsite; multiply personal progress per hour setting up or dismantling a field camp by 1.25. No extra supplies or guaranteed safety. |
| **Trailblazer** | +5 each; Passive; Survivalist | When traveling on foot through forest, hills or swamp, increase applicable terrain travel multiplier by 0.10 up to 1.0, applied before weather; only travelers personally possessing this perk benefit. Does not bypass navigation, obstacles, mount limits or group pace. |

### Agility + Intelligence

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Surgical Precision** | +3 each; Passive; Surefooted; Clinical Eye | Gain +2 on Medicine checks for nonmagical procedures requiring precise instrument manipulation; replaces Steady Hands' flat bonus on the same check if owned. Normal clinical knowledge and material requirements apply. |
| **Fine Surgery** | +5 each; Passive; Surgical Precision | When performing a feasible nonmagical procedure requiring precise instrument manipulation, reduce the extra work imposed by a near success by half (round up to whole minutes); if the procedure instead uses an immediate binary treatment outcome, gain +1 on the initial check instead. No invented tissue repair or free retry. |

### Agility + Spirit

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Arcane Duelist** | +3 each; Reactive; Kindled; Fleetfoot; Steady Mind | Once per round when using Dodge against an attack spell that targets physical defense, you may spend 1 personal MP instead of its usual SP cost. Uses a reaction; no effect on magical-defense or automatic effects. |
| **Spellstep** | +5 each; Reactive; Kindled; Arcane Duelist | Once per round after successfully avoiding a physical-defense spell attack with Dodge, move up to 3 m along an unblocked, physically traversable route without consuming turn movement. Requires ability to move; no teleportation or immunity to hazards. |

### Agility + Charisma

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Infiltrator** | +3 each; Passive; Silent Step; Liar's Face | Gain +2 on Deception checks to explain your presence while trespassing if a plausible cover story exists; when navigating the same site covertly gain +1 on Stealth checks to avoid visual detection. No benefit against conclusive evidence or open direct observation. |
| **Social Chameleon** | +5 each; Passive; Infiltrator | After at least 30 minutes observing a specific group and its customs, gain +2 on Performance or Deception checks to mimic its ordinary mannerisms for 24 hours; use one applicable skill. Replaces Liar's Face on the same check; no access to secret knowledge, physical transformation or document forgery. |

### Vitality + Intelligence

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Master Physician** | +3 each; Passive; Resilient; Clinical Eye | Gain +2 on Medicine checks to assess or treat disease or poison by nonmagical means; use the highest applicable perk flat bonus among Master Physician, Clinical Eye and Steady Hands for the same check. Does not create a cure. |
| **Trauma Specialist** | +5 each; Active; Master Physician | When performing feasible nonmagical stabilization on a dying creature, spend 1 SP to gain advantage on that Medicine check. Once per patient per injury episode; normal action, tools and elapsed time apply, no benefit to magical healing. |

### Vitality + Spirit

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Templar** | +3 each; Passive; Hardy; Inner Resolve | Gain +2 on VIT or SPI resistance checks against ongoing supernatural effects that directly threaten bodily or spiritual integrity. Do not stack with Resilient or Inner Resolve on the same check; highest applies. Unkindled eligible. |
| **Sanctified Endurance** | +5 each; Reactive; Templar | Once per encounter after failing a resistance check to an ongoing supernatural effect targeting you, spend 3 SP and a reaction to reroll with unchanged modifiers; take the new result. No additional attempt if that check has already been rerolled, no attack or decisive rerolls. |

### Vitality + Charisma

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Guardian** | +3 each; Reactive; Hold the Line; Inspiring Presence | When a willing adjacent ally is targeted by a single-target physical attack you can perceive, spend 2 SP and a reaction before the roll to grant them +2 physical defense against that attack by interposing. Requires free physical access and a plausible means to interfere; no redirect, no protection against areas or automatic effects. |
| **Last Bastion** | +5 each; Reactive; Guardian | When using Guardian, you may instead become the target of the triggering attack if both you and the original ally are valid targets within the attack's reach and line. Resolve against your own defenses and protections, without Guardian's +2. Declare before rolling; cannot redirect effects that specifically require the original target. |

### Intelligence + Spirit

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Archmage** | +3 each; Passive; Kindled; Experimental Mind; Mana Well | Gain +2 on learning checks for hybrid spells and practical experimentation checks for hybrid research. All participating currents, lowest proficiency, affinity and INT rules remain; does not stack Spellcraft with current proficiency. |
| **Ritual Architect** | +5 each; Passive; Kindled; Archmage | Multiply personal preparation and execution progress per hour for known rituals by 1.25 where duration is work-dependent. Fixed waiting periods and external constraints unchanged; no reduced total mana or material requirements and no multiplication of others' progress. |

### Intelligence + Charisma

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Statesman** | +3 each; Passive; Analyze; Silver Tongue | Gain +2 on checks using Lore or Investigation to interpret actual laws, precedents or institutional documents, using a single applicable skill. If a subsequent negotiation directly cites an applicable established precedent, gain +2 on that Persuasion check instead of Silver Tongue's bonus. No invented authority. |
| **Institutional Architect** | +5 each; Passive; Statesman | Multiply personal planning progress per hour for a documented institutional reform, charter or organizational project by 1.5; gain +2 on one applicable Leadership check to organize its willing implementation. Does not alter budgets, laws or other actors' decisions automatically. |

### Spirit + Charisma

| Perk | Threshold / prerequisite | Mechanical effect |
|---|---|---|
| **Hierophant** | +3 each; Passive; Attuned Sense; Inspiring Presence | Gain +2 on Performance or Leadership checks to conduct a willing communal spiritual observance, choosing one skill. Gain +2 on Spiritual Attunement checks to interpret an observable communal spiritual phenomenon, replacing Attuned Sense's bonus. No casting or divine intervention granted. |
| **Ritual Convener** | +5 each; Active; Hierophant | During preparation for an established collaborative ritual, spend at least 10 minutes coordinating willing participants; grant +2 on one applicable Leadership check for coordination and give one selected willing participant +1 on their next required ritual check before the ritual ends. No extra mana, automatic success or eligibility bypass; once per ritual. |

## Review priorities and pending balance tests

The following are deliberate catalogue design choices, not changes to the master specification: active perks can spend resources for special maneuvers, some defensive perks explicitly grant extra reactions, higher Overcast intensities have separate perk investments, and a few narrowly limited rerolls are purchasable abilities rather than DM discretion. Hybrid entry perks require a relevant foundational perk in each tree; their successors require the entry perk.

Test these interactions before finalizing the catalogue:

| Area | Required test |
|---|---|
| Reaction economy | Evasive Reflexes + Riposte + Perfect Evasion + Adaptive Blade; one defensive reaction per triggering attack, no recursive counterattacks, correct round reset. |
| Damage | Heavy Hitter + Armor Breaker + Brutal Critical + Titan's Grip; one extra base die on critical, normal DR and independent weapon capacity, no decisive bypass. |
| Stamina | Relentless Assault, Unflagging, Marathoner, Juggernaut and armor handling; no duplicated discounts, fake defeats or combat regeneration loop. |
| HP and vitality casting | Hardy + rest perks + Blood Mastery; sacrificed HP remains unrecoverable until safe eight-hour rest, including when maximum HP changes. |
| Magical scaling | Overcast levels, affinities, mastery, Spell Architect, Arcane Innovator; use approved modifier ordering when settled; no stacking intensities. |
| Spellblade | Mixed damage components, cost on miss, activation requiring an Arcane affinity or learned tier-I+ Arcane spell, no bonus critical dice or vitality substitution. |
| Arcane Capacity | Arcane Vessel + Deep Capacity + Living Relic; chosen item discount only, never modifies item capacity, apply correct overload bands. |
| Professional builds | Multiplicative study, production and research speed, quality DC adjustments, time conservation, no extra materials or automatic commercial profit. |
| Social builds | Negotiator, Legendary Presence, Master Manipulator, Second Offer and leadership abilities; autonomy, evidence and meaningful new concessions preserved. |
| Hybrid travel | Long Haul + Steady March + Trailblazer; calculate only eligible travelers and preserve group pace constraints. |
| Respec | Transitive prerequisite removals, exact refunds, confirmed price, derived-resource clamping and access to learned spells. |
| Progression | Starting level 1–4 budgets, 32 base points at level 30, natural +7 gates, bonus perk sources, Unkindled pathways and all 15 hybrid pairings. |

Engine-specific ambiguities still requiring resolution include effect-hook naming, shield/movement timings in the underlying engine, physical/magical mixed-damage handling and Overcast modifier order. Do not resolve these by silently changing base rules. Specific numerical benefits are proposed for playtesting and review, not yet certified balanced.

**Validation performed:** exact total and tier distribution, complete hybrid pairs, unique stable IDs/names, all prerequisite references, acyclic prerequisite graph, attainable attribute minima, aptitude compatibility, one-point costs and nonempty effect definitions. No engine integration or simulation tests were performed for this draft.
