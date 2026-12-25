"""Caldris master foundation. JSON commands accept inline JSON, @file, or stdin (-)."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from zipfile import BadZipFile
from engine import author,kernel,portable,resolution,geography,characters,encounter


HOST = ("look","turn","view","views")
BUG_REPORTS = ("report-bug","report-bug-file","report-bug-clarify","report-bug-index","report-bug-mark","report-bug-export","beta-host-check")
WORLD_QUERIES = ("dm-pending","dm-manifest","dm-scope","dm-guard","world-ready","world-check","world-import","dm-routes","routes","dm-map","map","dm-travel-quote",
                 "journal","books","dm-settlement","dm-world","calendar","campaign-status","activation-statement","dm-creature")


def unique_keys(pairs):
    result = dict(pairs)
    resolution.require(len(result)==len(pairs),"duplicate JSON property")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text",action="store_true",help="plain text response")
    parser.add_argument("--db",default="state.sqlite")
    parser.add_argument("command",choices=("init","init-fixture","status","transact","context","audit","import","entry","preview","draft","route","export","restore","contracts","cast-quote","concentration","import-perk-review","import-people","import-dm","migrate-m1","migrate-m2","migrate-m3","draft-view","sheet","respec-quote","creator-contract","creator-choices","inventory","import-equipment","adjudicate","import-enchantments","import-production","material-quote","binding-review","migrate-m4","migrate-m41","market-quote","relationships","finances","dm-social","migrate-m5","migrate-m6","migrate-m61","verify-restore","verify-migrate","branch","baseline","import-population","world-schema","verify")+WORLD_QUERIES+HOST+BUG_REPORTS)
    parser.add_argument("args",nargs="*")
    args=parser.parse_args()
    cmd=args.command
    if cmd in BUG_REPORTS:
        # Issue #19: host-level bug reporting. Never opens the save for writing, draws no dice, advances nothing.
        try:
            from beta import bugreport
        except ImportError:
            resolution.require(False,"bug reporting is a host tool and is not bundled in save archives; run it from the installed Caldris host")
        source=args.args[0] if args.args else "{}"
        q=json.loads(sys.stdin.read() if source=="-" else Path(source[1:]).read_text() if source.startswith("@") else source,object_pairs_hook=unique_keys)
        if cmd=="report-bug":
            result=bugreport.report(args.db,q)
            if not result["saved"]:
                print(kernel.encode(result));sys.exit(1)
            return result
        return {"report-bug-file":bugreport.file_portable,"report-bug-clarify":bugreport.clarify,
                "report-bug-index":bugreport.index,"report-bug-mark":bugreport.mark,
                "report-bug-export":bugreport.export_portable,"beta-host-check":bugreport.host_check}[cmd](q)
    if cmd in ("init","init-fixture"):
        kernel.init(args.db,cmd=="init-fixture")
        return {"mode":"synthetic" if cmd=="init-fixture" else "staging"}
    if cmd=="views":
        from engine import views
        return views.catalogue()
    if cmd=="migrate-m61": return characters.migrate(args.db,args.args[0],8)
    if cmd=="migrate-m6": return characters.migrate(args.db,args.args[0],7)
    if cmd=="migrate-m5": return characters.migrate(args.db,args.args[0],6)
    if cmd=="world-schema":
        from engine.world import SCHEMA
        return SCHEMA
    if cmd=="migrate-m41": return characters.migrate(args.db,args.args[0],5)
    if cmd=="migrate-m4": return characters.migrate(args.db,args.args[0],4)
    if cmd=="migrate-m3": return characters.migrate(args.db,args.args[0],3)
    if cmd=="migrate-m2": return characters.migrate(args.db,args.args[0],2)
    if cmd=="migrate-m1": return characters.migrate(args.db,args.args[0])
    if cmd=="creator-contract": return {"fields":characters.DRAFT,"profile_fields":characters.PROFILE,
        "skills":characters.SKILLS,"currents":resolution.CURRENTS,"actions":sorted(characters.ACTIONS),
        "flow":["edit_draft","draft-view","confirm_draft","sheet"],"visibility":"synthetic only",
        "optional_catalogue_fields":{"perk":["aptitude","bonuses"],"focus":["price_c"]}}
    if cmd=="restore":
        return dict(portable.restore(*args.args),verified="internal-consistency-only",
                    note="Use verify-restore with a separately trusted SHA-256 or receipt before running transferred code.")
    if cmd in ("verify-restore","verify-migrate"):
        resolution.require(len(args.args)==3,cmd+" ARCHIVE DESTINATION SHA256|@RECEIPT")
        trusted=args.args[2]
        if trusted.startswith("@"): trusted=json.loads(Path(trusted[1:]).read_text(),object_pairs_hook=unique_keys)
        return (portable.verified_restore if cmd=="verify-restore" else portable.verified_migrate)(args.args[0],args.args[1],trusted)
    if cmd=="contracts": return {k:{**(author.MECH if k in author.MECHANICAL else {}),**v} for k,v in author.TYPES.items()}
    if cmd in ("look","turn","view") or cmd in WORLD_QUERIES or cmd in ("transact","market-quote","dm-social","material-quote","adjudicate","context","import","preview","draft","route","respec-quote","cast-quote"):
        source=args.args[0]
        q=json.loads(sys.stdin.read() if source=="-" else Path(source[1:]).read_text() if source.startswith("@") else source,object_pairs_hook=unique_keys)
        if cmd=="world-check":
            from engine.world import validate
            return validate(q)
        if cmd=="draft": return resolution.creation_budget(**q)
        if cmd=="preview": return resolution.preview(**q)
    db=kernel.connect(args.db)
    try:
        if cmd=="import-population":
            from engine.catalogue_integration import import_population
            return import_population(db,args.args[0])
        if cmd=="import-people":
            from engine.people import import_people
            return import_people(db)
        if cmd=="verify": return portable.validate(db)
        if cmd in ("world-import","branch","baseline"):
            from engine import world
            if cmd=="world-import":
                if "pack" in q:
                    resolution.fields(q,("pack",),("expected","catalogue"))
                    return world.install(db,**q)
                return world.install(db,q)
            return world.branch(db,args.args[0],int(args.args[1]) if cmd=="baseline" else None)
        if cmd=="import-enchantments":
            from engine.catalogue_integration import import_enchantments
            return import_enchantments(db,args.args[0])
        if cmd=="import-production":
            from engine.catalogue_integration import import_production
            return import_production(db,args.args[0])
        if cmd=="import-equipment":
            from engine.equipment import import_equipment
            return import_equipment(db,args.args[0])
        if cmd=="import-perk-review":
            from engine.perk_review import import_review
            return import_review(db,args.args[0])
        if cmd=="import-dm":
            from engine.spells import import_dm
            return import_dm(db,args.args[0])
        if cmd=="adjudicate":
            resolution.require(all((a.get("op") in kernel.dm_actions() or a.get("op")=="character_check" and ("context" in a or "opening" in a)) for a in q["actions"]),"expected scoped DM adjudication")
            return kernel.transact(db,q,dm=True)
        if cmd=="transact": return kernel.transact(db,q)
        if cmd=="turn":
            from engine import host
            result=host.turn(db,q)
            if not result["committed"]:
                print(kernel.encode(result));sys.exit(1)
            return result
        if cmd=="import": return author.author_import(db,q)
        if cmd=="export": return portable.export(db,args.args[0])
        db.execute("pragma query_only=on");db.execute("begin")
        if cmd in ("look","view"):
            from engine import host,views
            return host.look(db,q) if cmd=="look" else views.view(db,q)
        if cmd in WORLD_QUERIES:
            from engine import accounts,atlas,stories,scope
            if cmd=="dm-pending":
                resolution.fields(q,())
                rows=[dict(row) for row in db.execute("SELECT * FROM pending ORDER BY at,id LIMIT 9")]
                return dict(guard=scope.guard(db),pending=rows[:8],more=len(rows)>8)
            if cmd=="dm-manifest": return scope.manifest(db,**q)
            if cmd=="dm-scope": return scope.context(db,**q)
            if cmd=="dm-guard": return scope.guard(db)
            if cmd=="world-ready": return scope.readiness(db,q)
            if cmd=="activation-statement": return scope.activation_statement(db,q)
            if cmd=="campaign-status":
                resolution.fields(q,())
                act=kernel.activation(db)
                s=kernel.state(db)
                return dict(mode=s["mode"],campaign_active=kernel.active(db),play_allowed=s["mode"]=="synthetic" or kernel.active(db),
                            activation=None if act is None else dict(receipt=kernel.ACTIVATION,revision=act["revision"],
                                edition=act["edition"],manifest=act["launch"]["manifest"],origins=act["launch"]["origins"]))
            if cmd=="dm-creature":
                from engine import creatures
                return creatures.dm_view(db,**q)
            if cmd in ("routes","map"):
                resolution.identifier(q["viewer"])
            return {"routes":atlas.route_page,"dm-routes":atlas.route_page,"dm-map":atlas.render,"map":atlas.render,
                    "dm-travel-quote":atlas.plan,"calendar":atlas.calendar,"dm-world":stories.context,
                    "journal":stories.journal,"books":accounts.finances,"dm-settlement":accounts.preview_settlement}[cmd](db,**q)
        if cmd=="binding-review":
            from engine.catalogue_integration import binding_review,ref
            return binding_review(db,args.args[0],args.args[1],ref(args.args[2]))
        if cmd == "market-quote":
            from engine.commerce import market_quote
            return market_quote(db, q)
        if cmd == "dm-social":
            from engine.social import dm_context
            return dm_context(db, q)
        if cmd == "relationships":
            from engine.social import relationships
            return relationships(db, args.args[0], int(args.args[1]) if len(args.args) > 1 else 0)
        if cmd == "finances":
            from engine.accounts import finances
            return finances(db, *args.args)
        if cmd=="material-quote":
            from engine.commerce import invoice
            resolution.fields(q,("buyer","seller","lines"))
            return invoice(db,q["buyer"],q["seller"],q["lines"])[2]
        if cmd=="creator-choices": return characters.creator_choices(db,args.args[0])
        if cmd=="cast-quote": return encounter.cast_quote(db,q)
        if cmd=="concentration": return encounter.concentration_view(db,args.args[0])
        if cmd=="inventory":
            from engine.equipment import inventory
            return inventory(db,characters.load(db,args.args[0]))
        if cmd=="sheet": return characters.sheet(db,args.args[0])
        if cmd=="draft-view": return characters.draft_view(db,args.args[0])
        if cmd=="respec-quote":
            resolution.fields(q,("actor","plan"))
            return characters.respec_plan(db,characters.load(db,q["actor"]),q["plan"],q["actor"])
        if cmd=="status": return kernel.state(db)
        if cmd=="context": return kernel.context(db,q)
        if cmd=="route": return geography.preview(db,q)
        if cmd=="entry": return kernel.lookup(db,*args.args)
        if cmd=="audit":
            row=db.execute("select request,result from transaction_log where id=?",(args.args[0],)).fetchone()
            kernel.require(row,"unknown action")
            return {"overload":[dict(at=r[0], actor=r[1], result=json.loads(r[2])) for r in
                                db.execute("SELECT at,actor,result FROM overload_history WHERE action=? ORDER BY at,rowid", (args.args[0],))],
                    "transaction":{k:json.loads(v) for k,v in dict(row).items()},
                    "dice":[{"slot":r[0],"terms":json.loads(r[1]),"result":json.loads(r[2])} for r in db.execute("select slot,terms,result from dice where action=? order by slot",(args.args[0],))]}
    finally: db.close()


def text_view(result):
    if "spellbook" in result and "effective" in result:
        maxima=result["maxima"]
        pools="  ".join(f"{k.upper()} {v}/{maxima[k]}" if v is not None else f"{k.upper()} unavailable" for k,v in result["resources"].items())
        stats="  ".join(f"{k} {result['stats'][k]:+d} ({result['effective'][k]:+d})" for k in resolution.ATTRIBUTES)
        lines=[f"{result['profile']['name']} · Level {result['level']} · {result['aptitude']}",
               f"{result['xp']} lifetime XP · {result['copper']} copper",pools,stats,
               f"Unspent: {result['attribute_points']} attribute, {result['perk_points']} perk",
               f"Defense {result['physical_defense']} · Magical resistance {result['magical_resistance']} · Arcane Capacity {result['arcane_capacity']}",
               f"Carried {result['carried_g']} g · Capacity {result['carry_kg']} kg"]
        for name,data in result["skills"].items():
            low,high=data["rank_range"]
            lines.append(f"{name} · rank {low}" if low==high else f"{name} · rank {low}–{high} pending D14")
        lines.extend(f"{spell['entry']['id']} · {spell['mastery']}" for spell in result["spellbook"])
        return "\n".join(lines)
    if "draft_revision" in result and "confirmable" in result:
        summary=[f"Draft revision {result['draft_revision']}"]
        if result["missing"]: summary.append("Still needed: "+", ".join(result["missing"]))
        if "invalid" in result: summary.append("Needs correction: "+result["invalid"])
        if result["confirmable"]: summary.append("Ready for explicit confirmation")
        summary.extend(f"{k.replace('_',' ')} — {json.dumps(v,ensure_ascii=False)}" for k,v in result["document"].items())
        if "review" in result: summary.append(json.dumps(result["review"],indent=2,ensure_ascii=False))
        return "\n".join(summary)
    return "\n".join(f"{key.replace('_',' ')} — {value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)}" for key,value in result.items())


if __name__=="__main__":
    try:
        result=main()
        if "--text" in sys.argv[1:] and isinstance(result,dict) and "text" in result and result.get("audience")=="player":
            print(result["text"])
        elif "--text" in sys.argv[1:] and isinstance(result,dict):
            print(text_view(result))
        else:
            print(kernel.encode(result))
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,ArithmeticError,sqlite3.Error,OSError,BadZipFile) as exc:
        print(kernel.encode({"error":str(exc)}),file=sys.stderr)
        sys.exit(1)
