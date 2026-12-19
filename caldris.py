"""Caldris master foundation. JSON commands accept inline JSON, @file, or stdin (-)."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from zipfile import BadZipFile
from engine import author,kernel,portable,resolution,geography


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text",action="store_true",help="plain text response")
    parser.add_argument("--db",default="state.sqlite")
    parser.add_argument("command",choices=("init","init-fixture","status","transact","context","audit","import","entry","preview","draft","route","export","restore","contracts"))
    parser.add_argument("args",nargs="*")
    args=parser.parse_args()
    cmd=args.command
    if cmd in ("init","init-fixture"):
        kernel.init(args.db,cmd=="init-fixture")
        return {"mode":"synthetic" if cmd=="init-fixture" else "staging"}
    if cmd=="restore": return portable.restore(*args.args)
    if cmd=="contracts": return {k:{**(author.MECH if k in author.MECHANICAL else {}),**v} for k,v in author.TYPES.items()}
    if cmd in ("transact","context","import","preview","draft","route"):
        source=args.args[0]
        q=json.loads(sys.stdin.read() if source=="-" else Path(source[1:]).read_text() if source.startswith("@") else source)
        if cmd=="draft": return resolution.creation_budget(**q)
        if cmd=="preview": return resolution.preview(**q)
    db=kernel.connect(args.db)
    try:
        if cmd=="transact": return kernel.transact(db,q)
        if cmd=="import": return author.author_import(db,q)
        if cmd=="export": return portable.export(db,args.args[0])
        db.execute("pragma query_only=on");db.execute("begin")
        if cmd=="status": return kernel.state(db)
        if cmd=="context": return kernel.context(db,q)
        if cmd=="route": return geography.preview(db,q)
        if cmd=="entry": return kernel.lookup(db,*args.args)
        if cmd=="audit":
            row=db.execute("select request,result from transaction_log where id=?",(args.args[0],)).fetchone()
            kernel.require(row,"unknown action")
            return {"transaction":{k:json.loads(v) for k,v in dict(row).items()},
                    "dice":[{"slot":r[0],"terms":json.loads(r[1]),"result":json.loads(r[2])} for r in db.execute("select slot,terms,result from dice where action=? order by slot",(args.args[0],))]}
    finally: db.close()


if __name__=="__main__":
    try:
        result=main()
        if "--text" in sys.argv[1:] and isinstance(result,dict):
            print("\n".join(f"{key.replace('_',' ')} — {value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)}" for key,value in result.items()))
        else:
            print(kernel.encode(result))
    except (ValueError,KeyError,IndexError,TypeError,sqlite3.Error,OSError,BadZipFile) as exc:
        print(kernel.encode({"error":str(exc)}),file=sys.stderr)
        sys.exit(1)
