"""Offline only. Keep the completed tester file private. No host observations are inferred."""
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from run import check, stats

GROUP="kit archive_sha256 runtime model setting phase scenario".split()
RATINGS="quality correctness continuity prose agency".split()
COUNTS="calls output_bytes tokens failures retries stale missing_context".split()
OTHER="session turn archive save revision_before revision_after sent first full evidence quality_note failure_quotes platform_notes transfer".split()
FIELDS=GROUP+RATINGS+COUNTS+OTHER


def ts(value):
    x=datetime.fromisoformat(value)
    check(x.tzinfo is not None,"include UTC offset")
    return x.timestamp()


def summarize(rows):
    groups=defaultdict(list)
    seen=set()
    for r in rows:
        check(set(r)==set(FIELDS),"wrong trial fields")
        check(all(isinstance(r[k],str) and r[k].strip() for k in ("session","kit","phase","scenario")),"identify session and scenario")
        check(r["phase"] in ("smoke","free","matched"),"phase")
        for k in ("archive_sha256","runtime"):
            check(r[k] is None or re.fullmatch("[a-fA-F0-9]{64}",r[k]),k)
        for k in COUNTS+RATINGS+["turn","revision_before","revision_after"]:
            v=r[k]
            check(v is None or type(v) is int and (1<=v<=5 if k in RATINGS else v>=0),k)
        key=(r["session"],r["turn"])
        check(key not in seen and r["turn"] is not None,"missing or duplicate turn")
        seen.add(key)
        times=[ts(r[k]) if r[k] is not None else None for k in ("sent","first","full")]
        available=[x for x in times if x is not None]
        check(available==sorted(available),"timestamps out of order")
        row=dict(r)
        for k,t in zip(("first_s","full_s"),times[1:]):
            row[k]=None if t is None or times[0] is None else round(t-times[0],3)
        groups[tuple(r[k] for k in GROUP)].append(row)
    result=[]
    for key,turns in groups.items():
        metrics={}
        for k in COUNTS+RATINGS+["first_s","full_s"]:
            vals=[r[k] for r in turns if r[k] is not None]
            metrics[k]=dict(stats(vals),missing=len(turns)-len(vals),min=min(vals,default=None),max=max(vals,default=None))
            if k in COUNTS:
                metrics[k]["observed_sum"]=sum(vals) if vals else None
        result.append(dict(zip(GROUP,key),turns=len(turns),metrics=metrics,
                           missing_evidence=sum(not t["evidence"] for t in turns),
                           missing_quality_notes=sum(not t["quality_note"] for t in turns),
                           transfer_notes_recorded=sum(bool(t["transfer"]) for t in turns)))
    check(result,"empty trial")
    return result


if __name__=="__main__":
    if sys.argv[1:]==["--template"]:
        print(json.dumps(dict.fromkeys(FIELDS)))
    elif len(sys.argv)==2:
        with Path(sys.argv[1]).open() as f:
            print(json.dumps(summarize(json.loads(line) for line in f if line.strip()),indent=2))
    else:
        raise SystemExit("provide a private JSONL file or --template")
