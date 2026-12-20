"""M8 one-pass facet and dependency audit across every catalogue family (spec/M8-EXECUTION-PRIORITIES.md §1).

Reads the pinned source archives and the readiness ledger and writes facets.json plus FACET-MATRIX.md. Structured
families are classified from their authored fields. Prose families get keyword-derived dependency HINTS used only
to order work: a hint never maps or executes an entry, and every entry is still reviewed against its own row.

Usage: python -B review/m8/audit.py OUT_DIR   (OUT_DIR must not exist)"""
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Primitive -> (description, keyword pattern). Hints are multi-label and deliberately conservative.
HINTS = {
    "object-state": ("bounded persistent object/feature state (R-M8-03)",
                     r"\b(object|door|lock|wall|barrier|terrain|structure|surface|bridge|item touched|fixture|container)\b"),
    "creature-tag": ("creature categories and tags (M8E)",
                     r"\b(undead|animal|beast|spirit|construct|elemental|fey|aberration|creature type|living creature)\b"),
    "sense": ("detection, senses and knowledge outputs",
              r"\b(detect|sense|reveal|perceive|locate|identify|scry|see invisible|tremor|scent|darkvision)\b"),
    "check-modifier": ("typed check modifiers (exists: validate_scope)",
                       r"(\+\d+ (to|on) [a-z ]*check|advantage on|disadvantage on [a-z ]*check|reroll)"),
    "derived-modifier": ("passive derived-statistic modifiers (capacity, maxima, defense, movement, regeneration)",
                         r"(carrying capacity|maximum (hp|mp|sp)|max(imum)? (health|mana|stamina)|physical defense|magical resistance|movement|regenerat|recovery rate|initiative)"),
    "progress-multiplier": ("learning, practice and production progress multipliers",
                            r"(progress|per hour|study|learning|work time|production time|practice)"),
    "restoration": ("HP/MP/SP restoration and injury treatment (exists: heal, mend, transfer)",
                    r"\b(restore|regain|heal|recover \d|hp|mp|sp|stamina|mana)\b"),
    "damage": ("damage and attack terms (exists: damage, riders, D08)",
               r"(\d+d\d+|damage|attack roll|accuracy|penetration)"),
    "condition": ("conditions and holds (exists: holds, dread, pain)",
                  r"\b(restrain|prone|frighten|fear|blind|deafen|stun|paraly|charm|poison|slow|hamper)"),
    "persistent-area": ("persistent or recurring areas (R-M8-01 recurring exposure)",
                        r"(each round|at the start of|while inside|zone|aura|lingering|persist)"),
    "ritual-lifecycle": ("ritual casting, long durations and maintenance lifecycle",
                         r"\b(ritual|hours?|days?|until dispelled|permanent)\b"),
    "anti-magic": ("counterspell, dispel, suppression (D05, pending R-M8-06)",
                   r"(dispel|counter|suppress|anti-magic|ward against magic)"),
    "social": ("NPC attitude and social influence state",
               r"\b(persuad|attitude|trust|intimidat|deceiv|charm|calm|befriend)"),
    "movement": ("movement, displacement, teleport and travel",
                 r"\b(teleport|fly|flight|jump|climb|swim|push|pull|travel|speed)\b"),
    "summon-create": ("summoning or creating creatures or matter",
                      r"\b(summon|conjure|create|animate|construct a)\b"),
    "reaction": ("reaction timing (exists: D07 reaction declarations)", r"\breaction\b"),
}
PATTERNS = {k: re.compile(v[1], re.I) for k, v in HINTS.items()}


def hints(text):
    return sorted(k for k, p in PATTERNS.items() if p.search(text or ""))


def rows(archive, member, key=None):
    data = json.loads(zipfile.ZipFile(ROOT / archive).read(member))
    if isinstance(data, dict):
        data = data[key] if key else next(v for v in data.values() if isinstance(v, list))
    return data


def spell_rows():
    out = {}
    for f in sorted((ROOT / "catalogues/spells-v0.2").glob("*.json")):
        d = json.loads(f.read_text())
        if isinstance(d, dict):
            d = next((v for v in d.values() if isinstance(v, list) and v and isinstance(v[0], dict)), [])
        for r in d:
            if isinstance(r, dict) and "id" in r:
                out[r["id"]] = r
    return out


def audit():
    ledger = json.loads((ROOT / "review/m8/ledger.json").read_text())
    status = {(e["family"], e["id"]): e["status"] for e in ledger if e.get("head", True)}
    entries = []

    def add(family, ident, primitives, structure, text=""):
        entries.append(dict(family=family, id=ident, status=status.get((family, ident), "unknown"),
                            primitives=sorted(set(primitives)), structure=structure, hints=hints(text)))

    from engine import catalogue_map as cm
    for ident, r in spell_rows().items():
        if ident in cm.SPELLS and not cm.SPELLS[ident]["blocked"]:
            continue
        text = " ".join(str(r.get(k, "")) for k in ("target", "effect", "limitations", "refined", "mastered", "duration", "casting_time"))
        prim = ["spell-program"] + (["unblock-facets"] if ident in cm.SPELLS else [])
        add("spell", ident, prim, dict(resolution=r["resolution"], tier=r.get("tier"), concentration=r["concentration"],
                                       casting=r["casting_time"], duration=r["duration"]), text)

    for r in rows("review/Caldris-Perks-v0.1.zip", "Caldris_6.0_Perk_Catalogue_v0.1.json"):
        add("perk", r["id"], ["perk-effect"], dict(type=r["type"], tier=r["tier"], tree=r["tree"]), r["effect_text"])

    for r in rows("review/Caldris-Final-Catalogue-Additions-v0.1.zip", "ancestries.json"):
        structured = bool(r["natural_attribute_adjustments"] or r["starting_budget_adjustments"] or r["affinity_grants"])
        add("ancestry", r["id"], ["creator-ancestry"] + (["ancestry-trait"] if r["traits"] else []),
            dict(structured_adjustments=structured, traits=len(r["traits"])), " ".join(r["traits"]))

    for r in rows("review/Caldris-Final-Catalogue-Additions-v0.1.zip", "creatures.json"):
        add("creature", r["id"], ["creature-instance"] + (["creature-ability"] if r.get("special_abilities_text") else []),
            dict(category=r["category"], size=r["size"], attack=r["attack"]["resolution"] if r.get("attack") else None,
                 living=r["living"]), r.get("special_abilities_text", ""))

    for r in rows("review/Caldris-Final-Catalogue-Additions-v0.1.zip", "recipes.json"):
        add("recipe", r["id"], ["production-plan"], dict(skill=r["skill"], facility=r["facility"],
                                                          outputs=[o["item_id"].split(".")[0] for o in r["outputs"]]))

    for r in rows("review/Caldris-Final-Catalogue-Additions-v0.1.zip", "consumables.json"):
        p = r["production"]
        add("alchemical-formula", p["recipe_id"], ["production-plan"] + (["scroll-program"] if r["scroll_spell_id"] else []),
            dict(skill=p["skill"], facility=p["facility"], magical_source=p["requires_qualified_magical_source"]))
        add("consumable", r["id"], ["consumable-program"] + (["scroll-program"] if r["scroll_spell_id"] else []),
            dict(form=r["form"], tier=r["tier"], scroll=r["scroll_spell_id"]), r["effect"]["description"] + " " + r["effect"]["limitations"])

    for r in rows("review/Caldris-Enchantments-v0.1.zip", "enchantments.json", "entries"):
        text = json.dumps(r.get("effect", "")) + " " + str(r.get("limitations", ""))
        add("enchantment", r["id"], ["enchantment-effect"], dict(mode=r["mode"], tier=r["tier"], vessel=r["vessel_category"]), text)
        add("binding-technique", r["binding_technique_id"], ["production-plan", "enchantment-effect"],
            dict(tier=r["tier"], dc=r["binding"]["completion_dc"]))

    for e in ledger:
        if e["family"] == "equipment-materials" and e.get("head", True):
            add("equipment-materials", e["id"], ["equipment-profile"], dict(kind=e["kind"]))
    return entries


def matrix(entries):
    by_family = defaultdict(Counter)
    by_primitive = defaultdict(Counter)
    hint_family = defaultdict(Counter)
    for e in entries:
        by_family[e["family"]][e["status"]] += 1
        for p in e["primitives"]:
            by_primitive[p][e["family"]] += 1
        for h in e["hints"]:
            hint_family[h][e["family"]] += 1
    return by_family, by_primitive, hint_family


def render(entries):
    by_family, by_primitive, hint_family = matrix(entries)
    lines = ["# M8 facet and dependency matrix (generated by review/m8/audit.py)", "",
             "Counts are entries still needing work, by required primitive. Hints are keyword triage across prose, multi-label and "
             "conservative; they order work and never map an entry.", "",
             "## Required primitives by family", "", "| Primitive | " + " | ".join(sorted(by_family)) + " | Total |",
             "|---|" + "---:|" * (len(by_family) + 1)]
    for p, fam in sorted(by_primitive.items(), key=lambda x: -sum(x[1].values())):
        lines.append(f"| {p} | " + " | ".join(str(fam.get(f, "")) for f in sorted(by_family)) + f" | {sum(fam.values())} |")
    lines += ["", "## Dependency hints in prose families", "", "| Hint | Meaning | " + " | ".join(sorted(by_family)) + " | Total |",
              "|---|---|" + "---:|" * (len(by_family) + 1)]
    for h, fam in sorted(hint_family.items(), key=lambda x: -sum(x[1].values())):
        lines.append(f"| {h} | {HINTS[h][0]} | " + " | ".join(str(fam.get(f, "")) for f in sorted(by_family)) + f" | {sum(fam.values())} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    found = audit()
    (out / "facets.json").write_text(json.dumps(found, indent=1) + "\n")
    (out / "FACET-MATRIX.md").write_text(render(found))
    print(json.dumps({f: dict(c) for f, c in matrix(found)[0].items()}))
