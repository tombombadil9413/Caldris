"""Faults affect only QA-owned scratch paths. No modified reader is ever executed."""
import json
import os
import subprocess
import sys
import time
from unittest.mock import patch
from zipfile import ZipFile, BadZipFile
from engine import kernel, portable, scope, world
from run import check, sha, digest, encode
from fixture import Session, semantic, tick, contract


def call(lab,slot,cmd,q,expected=0):
    payload=encode(q)
    start=time.perf_counter_ns()
    out=subprocess.run([sys.executable,"-B","caldris.py",cmd,"-"],input=payload.encode(),capture_output=True,cwd=slot)
    us=(time.perf_counter_ns()-start)//1000
    result=json.loads(out.stdout or out.stderr)
    lab.emit("bundled "+cmd,"exit "+str(expected),"pass" if out.returncode==expected else "failure",
             args=q,response_bytes=len(out.stdout)+len(out.stderr),request_bytes=len(payload.encode()),
             us=us,exit=out.returncode,channel="stdout" if out.stdout else "stderr",error=result.get("error"),
             response=digest(result),committed=result.get("committed"),rejected=result.get("rejected"))
    check(out.returncode==expected,"wrong CLI result")
    return result


def faults(lab,s,path,receipt):
    original=path.read_bytes()
    def reject(name,src,trust):
        dst=lab.tmp/name
        try:
            portable.verified_restore(src,dst,trust)
        except (ValueError,BadZipFile) as e:
            check(not dst.exists(),"partial restore left behind")
            lab.emit(name,"refusal without output","refused",reason=str(e),input_sha=sha(src.read_bytes()))
        else:
            raise AssertionError("accepted "+name)
    reject("bad-receipt",path,dict(receipt,resume=dict(receipt["resume"],revision=9000)))
    reject("bad-runtime",path,dict(receipt,runtime={}))
    for n,content in (("cut",original[:len(original)//2]),("bit",original[:100]+bytes([original[100]^1])+original[101:])):
        src=lab.tmp/(n+".zip")
        src.write_bytes(content)
        reject(n,src,receipt)
    altered=lab.tmp/"manifest.zip"
    with ZipFile(path) as z, ZipFile(altered,"x") as out:
        for member in z.namelist():
            data=z.read(member)
            out.writestr(member,data+b" " if member=="README.md" else data)
    # An isolated wrong member hash behind a matching outer digest. Never execute it.
    reject("member",altered,sha(altered.read_bytes()))
    try:
        portable.export(s.db,path)
    except ValueError as e:
        lab.emit("collision","do not replace source","refused",reason=str(e))
    else:
        raise AssertionError("export collision")
    check(path.read_bytes()==original and json.loads(path.with_suffix(".receipt.json").read_text())==receipt,"changed source")
    link=os.link
    broken=lab.tmp/"broken.zip"
    def interrupt(src,dst):
        if str(dst).endswith(".receipt.json"):
            raise OSError("QA simulated storage failure at second publication")
        return link(src,dst)
    prior=semantic(s.db)
    with patch.object(portable.os,"link",interrupt):
        try:
            portable.export(s.db,broken)
        except OSError as e:
            check("QA simulated" in str(e),"unexpected storage error")
        else:
            raise AssertionError("fault not reached")
    check(not list(lab.tmp.glob("broken*")) and prior==semantic(s.db),"partial publish")
    lab.emit("interrupted export","no partial publication, no database change","refused")


def run(lab):
    s=Session(lab,"transfer")
    s.accounts()
    s.turn(contract(periods=2,interval=60),dm=True)
    s.turn(tick(180))
    request,receipt=s.last,s.result["receipt"]
    check(s.result["next"]["required"]=="settle_pending","barrier")
    old_guard=scope.guard(s.db)
    archive,proof=s.snapshot("recovered")
    faults(lab,s,archive,proof)
    slot=s.path.parent
    initial=semantic(s.db)
    look=call(lab,slot,"look",dict(viewer="hero"))
    retried=call(lab,slot,"turn",request)
    check(retried["retry"] and receipt==retried["receipt"] and initial==semantic(s.db),"lost-response replay")
    stale=dict(id="stale",guard=old_guard,actions=[tick(1)])
    check(call(lab,slot,"turn",stale,1)["rejected"]=="stale","stale rejection")
    guard=look["context"]["guard"]
    event=look["next"]["pending"][0]["id"]
    settle=dict(id="decide",guard=guard,viewer="hero",adjudicate=True,
                actions=[dict(op="settle_pending",id=event,guard=guard,basis="synthetic decision",
                              effect=dict(feature="notice",value="posted"))])
    fork=lab.tmp/"fork.sqlite"
    world.branch(s.db,fork)
    other=kernel.connect(fork)
    try:
        check(kernel.state(s.db)["save_uid"]!=kernel.state(other)["save_uid"],"shared fork identity")
        from engine import host
        prior=semantic(other)
        check(host.turn(other,settle)["rejected"]=="stale","parent guard accepted")
        first=call(lab,slot,"turn",settle)
        check(call(lab,slot,"turn",settle)["receipt"]==first["receipt"],"settlement changed")
        call(lab,slot,"turn",dict(id="later",guard=first["context"]["guard"],actions=[tick(120)]))
        check(prior==semantic(other),"write leaked across fork")
    finally:
        other.close()
    check(list(map(tuple,s.db.execute("select at,amount from posting where source='pay' order by at")))==[(60,"2"),(120,"2")],
          "payment missed or repeated")
    lab.emit("fork","guard rejected and all source tables isolated",state=digest(semantic(s.db)))
    xp=dict(op="award_xp",actor="hero",amount=2,source="reward",reason="exercise")
    s.turn(xp)
    prior=semantic(s.db)
    duplicate=call(lab,slot,"turn",dict(id="duplicate",guard=scope.guard(s.db),actions=[xp]),1)
    check(semantic(s.db)==prior,"duplicate award changed state")
    valid=duplicate.get("committed") is False and duplicate.get("rejected")=="invalid"
    lab.emit("QA-002","structured invalid envelope for duplicate award","pass" if valid else "failure",
             rollback=True,observed=duplicate)
    s.snapshot("final")
    s.close()
