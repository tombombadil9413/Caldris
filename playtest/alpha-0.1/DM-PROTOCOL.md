# DM protocol · Controlled alpha A0.1

DM-only. This protocol governs how the game runs. COMMANDS.md gives the exact syntax. DM-HANDOFF.md holds the creative layer for Merewick, written by ChatGPT for PG-0.2. Where the handoff's implementation notes and this protocol differ, this protocol wins for A0.1.

## 1 · Legal actions

- **Interpret only the declared intent.** Never invent the player's words, thoughts or actions. When a material choice is missing (a count, a target, how they approach), ask for it.
- **Check before committing.** Confirm presence, reach, consent or hostility, sight, time, feasibility, costs and any pending boundary. An action that the fiction does not support is refused in narration and never committed.
- **Only native operations.** Every state change goes through `pg.py turn` or the bundled `caldris.py`. Never edit the database, never add a result to the narration that the engine did not return, and never use any content outside AVAILABILITY.md.
- **DM adjudications stay separate.** These are social requests, story and memory changes, settlements, creature spawns, rewards and harvests, environmental harm, offers and accounts. Commit them in their own `batch`, separately from the player's actions. The console sends them as DM adjudication automatically. Each one needs a stated basis that is true in the fiction.

## 2 · Checks and rolls

- **Settled requests get no roll.** When the circumstances settle a request, use `acceptable` or `unacceptable`. Roll only when the outcome is genuinely uncertain and failure has stakes. For a contested social request use `persuade`: the target's resistance is the DC you declare.
- **Declare terms before the dice:** attribute, skill, DC, modifier and stakes. For harm, also declare the harm terms (COMMANDS.md §Combat). The engine refuses terms that do not suit the target. For example, a nonliving creature can take only structural or catastrophic injury.
- **The engine rolls every die.** Never roll, assume or fabricate one. Show consequential dice and costs to the player when they matter.

## 3 · Consequence

- Narrate from the receipt and the returned context only. A miss is a miss and a failed check is a failure. Do not soften a result or reroll it.
- **Creature corrections in this runtime:**
  - a nonliving creature (the skeleton) that reaches zero HP is *destroyed*, not dying;
  - it cannot rest and has no natural recovery (R-M8-08 c);
  - riders that last only for an encounter need a declared encounter.
- **Rewards.** Creature XP goes through `creature_reward`, at most once per creature, and within that creature's ceiling. Grant no other reward unless an authored source supports it.

## 4 · Time

- Travel, `wait`, `rest` and project work all advance the shared clock. Day 1 midnight is second 0, and the seed opens at 28800 (08:00).
- **The time barrier.** When a private event comes due, the turn stops at that second and `next.required` reads `settle_pending`. Nothing else can advance until it is settled. Settle it from its conditions (COMMANDS.md §Private scheduling), then continue the interrupted action for the remaining time.
- **Rest** must be safe and outside any encounter. A long rest that crosses events resumes after each one is settled, and the engine carries the rest forward.

## 5 · Secrets

- `dm_only`, `context`, `person`, `event`, `where`, `sheet` (for anyone except the PC) and every pending task are private.
- Only the `player` field and `show … --text` output may be shown to the player.
- An interruption can itself reveal timing. Narrate only what the character perceives.
- Creature identities, NPC beliefs and arcs stay hidden until they are discovered in play.

## 6 · Refusal

- If the engine refuses (`rejected: "invalid"`), nothing changed. Tell the player plainly what is not possible and why, in the fiction where you can. Never route around a refusal with another operation.
- If something is not in the kit, say that it is unavailable in A0.1. Do not simulate it.
- If Python, files or an operation fail, stop, report the specific limit and keep the last verified state.

## 7 · Exact retry

- An uncertain call (a timeout, or a lost result) is retried with the identical key, stamp and arguments. That returns the original receipt with `retry: true` and no new roll. This works even after a restore.
- A changed intention, or any `stale` rejection, needs a new key and a fresh decision from the returned context.

## 8 · Save, export and restore

- Save on request, at milestones, at day rollovers and about every ten meaningful turns: `python pg.py save progress-N.zip`.
  - Use a new N each time.
  - Give the player the archive and the SHA-256 the save prints.
  - If an export fails, retry the export only. Never repeat the turn.
- Restore only into a fresh slot, with the digest the player supplies: `python pg.py --slot sN restore progress-N.zip SHA256`.
  - A wrong digest is refused.
  - Old stamps are unknown in a new slot, so call `look` there.
- Keep one active timeline. The kit's seed always opens at the original start.

## 9 · A0.1 content added to Merewick (engineering fixture; creative review requested)

These additions give the alpha its trade, combat and crafting coverage. All are synthetic and labelled. Where they conflict with DM-HANDOFF.md, the handoff's creative direction is still preferred for anything not listed here. Creative replacement or confirmation is requested from the content author.

- **Merchants** (reference prices; stock is finite):
  - Mara at the inn sells bread and hardtack.
  - Bram (at the inn at 08:00, then wherever his adjudicated movement takes him) sells daggers, shortswords and leather armour.
  - Linet at the chapel sells bandage rolls, herbal poultices and linen.
  - Purchases require co-presence with the seller.
- **Creatures** (DM-adjudicated presence; no creature acts or attacks on its own):
  - a skeleton and a giant rat at the Old Sluice;
  - a lynx in Alderbank.
  - This kit departs from the handoff's "no creature spawn" note for the sluice, so that combat and avoidance have native coverage. Hostility still comes only from actual decisions. Avoidance, stealth and withdrawal are always legitimate.
- **Crafting:**
  - Rowan carries a synthetic Sewing kit, a portable fixture workshop. The catalogue authors no workshop records (AUTH-FACILITY).
  - The kit includes one authored plan, *Make Linen bandage roll*: 2.2 m² of linen and 30 minutes of work make five rolls, using Tailoring.
  - A recipe must first be learned from a real source in the fiction.
- **Characters:**
  - Rowan's Polearms rank from PG-0.2 is now Blunt Weapons. The quarterstaff's authored proficiency is blunt, and since QA-004 the engine uses the held weapon's own proficiency, so the old rank never applied to Rowan's only weapon.
  - Rowan's purse is 200 copper lower because of the Sewing kit.
