# Rulings for you to look over

One running list of every judgement made while finishing M8, where the written rules were silent or unclear. Each is
already working as described. To change one, name its number and what you want instead. Approved rulings are not
repeated here; they are in [DECISIONS](../../DECISIONS.md).

**All six open decisions were approved on 2026-12-24** and are built (L-01, S8-00, S8-01, S4-00, B-1, B-4; see
[DECISIONS](../../DECISIONS.md)). Nothing is waiting for you. **Section 10 is new**: people, rewards and starting gear. Section 9 lists the details I had to settle to build them.
Of the rest, S4-01, S4-02, S3-01, S3-03 and S2-05 are most worth a look.

## Section 10 · people, rewards and starting gear

You approved these on 2026-12-25 without seeing numbers, so all of the numbers are my choices.

| # | Subject | Ruling | Alternative |
|---|---|---|---|
| S10-01 | The nineteen people | Attributes, skills, hit points, gear and spells as in `engine/people.py`. The seven toughest types, from the duelist up, have more hit points than their VIT gives | |
| S10-02 | Their XP | 15 for a townsperson, 50 for a bandit, 130 for a soldier, 420 for a knight, 650 for an archmage. Set from simulated fights | Any other scale |
| S10-03 | Difficulty table | Read off simulated fights, 30 per pairing, rounded by hand. It assumes everyone attacks and nobody retreats | |
| S10-04 | Pay | Errand up to 2 silver, small quest 5–15 silver, dangerous job 20–60 silver, major quest 1–3 gold. Based on the spec's daily wages | Richer or poorer world |
| S10-05 | Loot | Everything the opponent carries can be taken, at its real condition. Coin and gear leave the body. Not during a battle | Only part of it survives |
| S10-06 | A named NPC | May take a person's sheet under their own name, if they have no sheet yet | |
| S10-07 | What a new character may buy | Ordinary weapons, armor, shields, foci and equipment at catalogue price. No potions, materials or enchantments | Packages only |
| S10-08 | Packages | Burglar, fighter, hunter, mage, scholar, healer, artisan, trader, wanderer; 6 to 22 silver each. The rest of the 50 silver stays as coin | |
| S10-09 | Worn at the start | The first armor is worn, the first weapon is in hand with a shield, and the rest is carried | |

## Section 9 · details of the six approved rules

| # | Rule | Ruling | Alternative |
|---|---|---|---|
| S9-01 | Bows (B-1) | Shortbow, longbow and composite bow. Crossbows and slings stay as written: a crossbow's force is mechanical, and it already ignores some armor | Crossbows too |
| S9-02 | Half of AGI | Rounded toward zero: AGI 3 gives +1, AGI 7 gives +3, AGI -3 gives -1. Not doubled by a critical hit | |
| S9-03 | Time for finer work (B-4) | Counts for crafting and alchemy, by the quality aimed for. A lucky roll that improves the result costs no extra time. Repairs and enchantments keep their own times | |
| S9-04 | Material families (S8-01) | Metals; woods; and cotton, linen, silk and wool as cloth. Leather, hide, crystal, stone and the rest are not swapped | Rawhide and fur for leather |
| S9-05 | What changes with the material | Durability, enchantment capacity, price, and the weight of that material's share of the item. Damage and armor do not change, because the catalogue gives materials no such number | |
| S9-06 | How much is needed | The same volume of metal or wood, so light mithril needs fewer kilograms; the same area of cloth | |
| S9-07 | Price | The usual price plus the difference in material cost, added once and not multiplied by quality | Multiply it by quality too |
| S9-08 | Which items | Items with a recipe, since the recipe says how much of the item is that material. Shops can stock them too | |
| S9-09 | Shield Wall | The DM names the adjacent allies. An ally who lowers their shield drops out; if the bearer does, the wall ends. Two walls do not add up | |
| S9-10 | Shade elemental | Any physical damage, magical or not. The DM states bright light on each attack; the engine tracks the round after radiant damage | |
| S9-11 | Starting spells (L-01) | One point each, and the usual INT minimum applies. Tier 0 spells are not in the offer, because you approved tier 1 | Offer tier 0 too |

## Section 8 · the last partial rules

| # | Text | Ruling | Alternative |
|---|---|---|---|
| S8-02 | Brace, 2 stamina, timing "to finalize" | An action. Until your next turn starts you have advantage against being pushed or knocked down, while you hold the shield | A reaction, but that would make the Hold the Line perk pointless |
| S8-03 | Take Cover, 2 stamina, tower shield | An action. Until your next turn starts, attacks from the side the shield faces meet substantial cover (+5), on top of the shield's own bonus. A pavise counts as a tower shield | Replace the shield's bonus instead of adding to it |
| S8-04 | Melee reach | 2 m, 3 m with reach, 5 m with extended reach. Checked whenever the DM states a distance | |
| S8-05 | Giving a dose to someone else | An action beside a willing or helpless creature, confirmed by the DM. The dose works as if they had taken it | |
| S8-06 | Major Healing "minor bleeding", Healing Elixir "acute injuries", Restoration Elixir "organ dysfunction" | One named hemorrhage; every acute injury and hemorrhage, and stabilizes; one named structural injury | |
| S8-07 | Detection spheres and ritual instruments | Their quality bonus is claimed on a check to sense magic or control a ritual. A standard one gives nothing, like any standard focus | |
| S8-08 | Courage and Misdirection, mastered, "a second creature" | One casting and one payment. Misdirection attacks each separately, under one concentration; one creature breaking free leaves the other held | |
| S8-09 | Zones a master can move | An action, up to the written distance. The DM keeps the position | |
| S8-10 | What a spell does to scenery (fires, broken walls, frozen water) and what a tool is good for | The DM describes it. Objects given HP can be struck and destroyed | |

## Section 7 · spells and scrolls

| # | Text | Ruling | Alternative |
|---|---|---|---|
| S7-01 | 175 spells change a scene rather than roll damage | The engine takes the cost, time, range, mastery and duration, and works out every number. The DM says where and on whom, and applies the written effect | |
| S7-02 | Slick, terror, briar, gravel, pollen and flare name no defense | Physical defense against matter and glare, magical resistance against fear, calming and rebuke. Rime Slick's DC is 10 + INT + proficiency + affinity | |
| S7-03 | Ground that affects creatures | One attack roll for each creature per casting. Leaving ends it, coming back applies it again without a new roll; roots hold until escaped or cut | A new roll each round |
| S7-04 | Flare has no duration | Two rounds | One round |
| S7-05 | Terror Field's dread | Disadvantage on the creature's attacks and checks while it stays inside | Fear that also forbids approaching |
| S7-06 | Barriers "in 2 m sections"; Force Bastion and Force Cage give none | Each 2 m has its own HP and DR, and the barrier ends when its last section falls. The bastion has four sections, the cage one | One pool for the whole barrier |
| S7-07 | Stone Wall | The stone stays after the casting, as ordinary structure | It crumbles |
| S7-08 | Stone Sentinel and Ancient Ent | An object with HP and DR that strikes once a round when the DM says so. One of each kind per caster | A full creature with its own turn |
| S7-09 | Crown of Tempests, "split" damage | One roll, half fire and half lightning; an odd point is fire | |
| S7-10 | Cyclone | Damage only on the first hit of the casting; every later hit still pushes and knocks down | Damage each round |
| S7-11 | Spell Matrix and Ward Relay | The stored spell's full cost is paid when it is stored, and is lost if it expires. The relay takes Radiance wards only, which today means Radiant Ward | |
| S7-12 | Spatial Satchel and Cold Vault close | Everything inside can always be taken back, even after the spell ends | Contents spill or are lost |
| S7-13 | Teleport and Gateway | Teleport needs an anchor point or a place the caster knows. A gateway needs an anchor point at both ends. The DM states the distance | |
| S7-14 | Beast Form | Any reviewed ordinary animal. It gives movement and senses; HP and attributes stay your own. No weapons, and no spells that need a voice or hands | The animal's own attack |
| S7-15 | Great Metamorphosis lists no options | Three: aquatic (breathe water), winged (fly 10 m), night-eyed (see in the dark to 30 m) | More options |
| S7-16 | Garden and Sanctuary | A rest uses the better one, not both, and each serves every rest while it lasts | |
| S7-17 | Forge of Embers +3 | Replaces a smaller workshop bonus, does not add to it. Tempered Steel or a crystal prism still adds | |
| S7-18 | Sharpen | +1 slashing damage; not on an enchanted blade | |
| S7-19 | Air Passage "travel speed +50%" | Land travel only, for the hours the wind lasts | Boats too |
| S7-20 | Unbinding, Sever Malediction | Your magic against the binding's own strength; for a curse of the story the DM states its tier and strength. One try until something changes | |
| S7-21 | Purify, Respite, Regenerate | Purify needs no roll. Respite suspends an injury's penalties without healing it. Regenerate restores a lost part and heals 8d6 + SPI | |
| S7-22 | Who may read a scroll | Anyone, Kindled or not. It works with its maker's strength, and always at Learned level | Kindled only |
| S7-23 | Scroll of Alarm | Reading it still takes the ritual's ten minutes and its prepared site. Light and Gust take one action | One action for all |
| S7-24 | When a scroll is paid for | When the work starts. A failed scroll loses the mana with its materials | When it succeeds |

## Section 6 · enchantments

| # | Text | Ruling | Alternative |
|---|---|---|---|
| S6-01 | No row says where a binding is worked | An artifice shop, by named grant, for all 100. Keen Edge moved there from the test bench | A forge for arms and armor, a sewing bench for clothing, and so on |
| S6-02 | Vessels are named only by class ("wearable", "tool", "fixture") | Any item of that class: any clothing for a wearable, so a "ring" or "brooch" goes on a garment because the catalogue has no jewelry. Soles and boots need footwear; reins need the halter | Add rings, brooches and cloaks as their own items |
| S6-03 | "Fixture" | A tool, furnishing or container set down where its owner is. It works only there, and moving it ends what it was doing | Fixtures built into a building and never portable |
| S6-04 | Three bindings fit one garment only: Steady Heart (work tunic), Deflection Band (work gloves), Last Breath (travel cloak) | Left as approved earlier | Open them to any clothing, like the rest |
| S6-05 | The +2 and +3 check bonuses | The DM claims the bonus on the check and so vouches for the circumstance. The same benefit twice counts once | |
| S6-06 | Ghost Edge: "first melee attack each encounter" | The wielder's first melee attack in a declared encounter, whoever it is against. Attacking first with another weapon uses it up | The first attack against each creature |
| S6-07 | Unyielding Shield "while braced" | Holding the shield is bracing, as for the Shield Arm perk; no action or stamina | Require a brace action (none is written) |
| S6-08 | Thermal Shunt with several fire components | It halves the largest one that is not already halved. If there is nothing to halve, no charge is spent | |
| S6-09 | Fallcatch Ring | Works by itself, after a windlift potion; halves round down | Ask before spending the charge |
| S6-10 | Spatial pouch and coffer give litres, but no item has a volume | Both allow 1.5 L per kg, so the weight limit decides | Author item volumes |
| S6-11 | Merciful Band "control minor acute bleeding" | It heals and stabilizes. A recorded hemorrhage still needs treatment | Remove one hemorrhage |
| S6-12 | Restorative Reliquary "one complex acute structural injury" | One recorded structural injury, named before the ten minutes | |
| S6-13 | Dread Seal and Vanishing Mantle | Same fear and invisibility effects as spells and potions. A creature's fear defenses count | |
| S6-14 | Furnace Scepter "+6" | A flat +6 with nothing from the bearer. A natural 20 doubles its dice, like any attack | |
| S6-15 | Stasis Casket | A dying creature must be stabilized first. An occupant cannot act or be healed | Let it pause a dying creature's clock |
| S6-16 | Threshold Gate "traversable for 1 min" | Name the travellers when it opens. Both gates must belong to the same person. Return needs another charge | Track the open minute and two-way traffic |
| S6-17 | Foundation Rune | Doubles recorded durability up to the engine's maximum of 500. Removing it halves what is left, rounded up | |
| S6-18 | Orchard Covenant "cultivation work time 20% less" | Recorded for the DM. The engine has no farming activity to shorten | |
| S6-19 | Kiln, crucible, lens, chime and other effects without a number | Conditions, time and charges are enforced; the DM applies the written effect | |

## Section 5 · perks

All 150 perks can now be bought. The numbers are the authored ones. These are the gaps I had to fill.

| # | Text | Ruling | Alternative |
|---|---|---|---|
| S5-01 | Overcast multiplies the "applicable scalable effect" and never says which spells or numbers | It scales the rolled total (dice, flat and SPI together) of damage, healing or an absorbing shield, rounded down. Duration, range, conditions, flat bonuses, zones, rituals and reactions do not scale | Scale only the dice, or name spells one by one |
| S5-02 | Extreme Overcast "when circumstances require a control check" | The DM may add a control check with a stated difficulty; otherwise there is none | Always require one |
| S5-03 | Acrobatic Recovery: standing "costs no movement" | Standing up costs an action in this engine, so the perk makes it free once per turn, on your own turn | Leave the action cost and make the perk nearly worthless |
| S5-04 | Spellstep and Arcane Duelist assume you can Dodge a spell | Anyone may Dodge a spell attack that targets physical defense, for the usual reaction and 2 SP | Only holders of those perks |
| S5-05 | Evasive Reflexes' extra reaction | It is spent before the ordinary one, so Block or a spell reaction stays available | The player picks each time |
| S5-06 | Riposte and Perfect Evasion react to a result | Both are declared with the Parry or Dodge and cost nothing if they turn out not to apply. This keeps an attack to one message | Stop and ask after the roll |
| S5-07 | Shield bash has a cost and dice but no skill | STR attack with the better of Unarmed and Blunt Weapons, and it uses the action. "May off-balance" gives nothing without Shield Ram | A free shove on every bash |
| S5-08 | Titan's Grip allows a "light off-hand weapon" | Only weapons with the light property; the dagger does not have it in your catalogue | Count the dagger as light |
| S5-09 | Commanding Voice and Warlord on one attack | The larger bonus applies and both are used up | Keep the unused one |
| S5-10 | Spellblade is declared before the roll | The 2 MP are spent even on a miss | Spend them only on a hit |
| S5-11 | Driving Charge's "straight unobstructed line" | The engine checks 5 m of real movement that turn; the DM judges the line | |
| S5-12 | Living Fortress "physically capable of bracing" | Conscious and not restrained; being prone does not stop it | Also require standing |
| S5-13 | Iron Advance and difficult footing | The rules have no difficult ground, so the DM states its extra cost in metres | Author a fixed cost |
| S5-14 | Digging, record searches, rumours, planning, camp work | One DM action, `undertake`: the DM sets the hours, the perk speeds them. A failed closing check adds 10%, 25% or 50% work, like learning | |
| S5-15 | Failed research stages cost nothing before | A failed check now adds the same 10%, 25% or 50% of one stage's work. **This also makes ordinary spell research slower after a failure.** Revolutionary Mind needs it to mean anything | Free retries, and Revolutionary Mind does nothing |
| S5-16 | Mundane research has no rules | It follows the spell research stages; the DM sets the topic, skill and hours per stage | |
| S5-17 | Perfect Understanding on recipes | Learning a recipe has no check, so only its spell half does anything | Add a check to learning recipes |
| S5-18 | Two study or crafting speed perks together | They multiply: Well Read with Polymath is x1.5 on a nonmagical skill | Use only the best |
| S5-19 | "Nonmagical mechanical device" | Any mundane, non-consumable item made with Artifice | |
| S5-20 | Once per scene, audience, negotiation or person | The DM names the subject and the engine remembers it | |
| S5-21 | Legendary Presence replaces "any other CHA-tree flat bonus" | Silver Tongue, Intimidating Bearing and Renowned Performer. Advantage from other perks still counts | |

## Section 4 · creatures

| # | Text | Ruling | Alternative |
|---|---|---|---|
| S4-01 | Eagle "sharp distance vision", fox "excellent hearing" (no number) | Advantage on Investigation and Survival checks that rely on that sense, as D&D does | A flat +2, or description only |
| S4-02 | Breath attacks do not say if damage is rolled once or per target | Each target gets its own dice and its own resistance roll, following your area-spell ruling (R-M8-01) | One damage roll for everyone |
| S4-03 | Creature teleports do not mention being grabbed | A restrained creature must break free first, like the farstep potion (S3-07) | Teleporting escapes a hold |
| S4-04 | "+2 damage once per round after a 6 m approach" | Only in battle, and the creature must really have moved 6 m that turn; not doubled on a critical | Allow it on an opening attack before battle starts |
| S4-05 | Giant boar: "target resists shove" | On a hit, the DM first names the result (pushed or knocked prone); the target rolls STR + Athletics against the attack total | Always prone |
| S4-06 | Shade fox and night court stag "concealed" | They use the same invisibility as the potions: attacks relying on sight have disadvantage. Attacking ends it for the attacker only | Hiding only, no attack penalty |
| S4-07 | Mimic: "opposed disguise vs investigation", with no disguise skill | The mimic rolls AGI + Stealth; the viewer rolls INT + Investigation | CHA + Deception, which makes it much easier to spot |
| S4-08 | Seeing through an illusion or a mimic | Takes an action in battle; a tie keeps the deception. Touching the mirror beast's duplicate exposes it with no roll | Free to attempt |
| S4-09 | Stone elemental: "action shift through loose gravel at half movement" | It uses the action and the movement | Movement only |
| S4-10 | Thorn maw "root range" has no distance | The DM states each move whether it stays in range or is uprooted | Fix a number, such as 6 m |
| S4-11 | World turtle's exposed head and limbs have DR 2 | Only a called strike (3 stamina, +5 difficulty) that the DM accepts reaches them | Any attack from the front |
| S4-12 | Paper familiar and salt horror weak to water | "Water" is a damage type they are vulnerable to; for the salt horror the DM uses it only for sustained erosion | DM description only |
| S4-13 | Mercy serpent "suppresses" a poison for a minute | Venom waits one more minute, then still takes effect | The venom's clock keeps running and it simply hurts later |
| S4-14 | Flame elemental "can ignite suitable matter" | It takes an action and costs nothing; the DM decides what the fire does | Give it damage numbers |
| S4-15 | Lantern moth can dismiss its light | Free, at any time | Costs an action |
| S4-16 | Giant eagle carries a grappled creature "subject to weight" | Body weight (stated by the DM) plus gear must fit its ordinary STR carrying limit of 70 kg | A higher limit, since 70 kg excludes most armoured adults |
| S4-17 | Storm dragon: "no forced movement on successful resistance" | Its breath never pushes, because no push is written for a failure either | Add a push on a failure |
| S4-18 | Horse "carry capacity per transport rules if trained"; giant lizard and cold | No number is written, so nothing is automatic. The horse carries by its STR (70 kg) and the DM handles training and cold | Author numbers |

## Section 3 · consumables

| # | Text | Ruling |
|---|---|---|
| S3-01 | Cleanser is instant but says "1 minute" | Its +1 applies to the next Medicine check within one minute |
| S3-02 | Field clot takes a minute to apply | The check is rolled first, because a dying patient cannot wait a minute |
| S3-03 | Invisibility has no combat number | Attacks relying on sight have disadvantage against the invisible creature; nothing else |
| S3-04 | "Hostile action" ends shadow body | Attacks, grapples, shoves, disarms, attack spells, thrown bursts and breath weapons end it. The DM ends it for anything else |
| S3-05 | Ward break against a spell | A tie keeps the spell |
| S3-06 | Venom veil's disadvantage | It is lost unused when the coating's ten minutes run out |
| S3-07 | Farstep in danger | Cannot be used in battle or while held |
| S3-08 | Verdant sight adaptation | Covers ordinary dim light and ordinary darkness, both to 30 m |

## Section 2 · ancestries

| # | Text | Ruling |
|---|---|---|
| S2-01 | "At least a week" of residence | One week of the world's own calendar, or seven days if it names no weekdays |
| S2-02 | Human "one environmental acclimation check" | Once for each environment, not once in a lifetime |
| S2-03 | No numbers for squeezing, dim light or holding breath | The DM states them each time |
| S2-05 | The size of each ancestry's bonuses | My numbers, on your D&D instruction. Fae-Blooded and Riverborn look weakest |
