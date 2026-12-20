"""Read-only evidence integrity and consistency check. Paths are relative to each summary."""
from collections import Counter
from pathlib import Path
import json
from run import check, sha


def verify(root):
    files=runs=0
    counts=Counter()
    for path in sorted(root.glob("*/summary.json")):
        meta=json.loads(path.read_text())
        for rel,h in meta["artifacts"].items():
            source=path.parent/rel
            check(sha(source.read_bytes())==h,str(source))
            files+=1
        for run in meta["runs"]:
            key=f"{run['case']}-{run['repeat']}/events.jsonl"
            check(key in meta["artifacts"],key)
            events=list(map(json.loads,(path.parent/key).read_text().splitlines()))
            check(Counter(r["status"] for r in events)==run["counts"],str(path))
            counts.update(run["counts"])
            runs+=1
    issues=json.loads((root/"issues.json").read_text())
    check(len({x["id"] for x in issues})==len(issues),"duplicate issue")
    for x in issues:
        latest=x["latest"]
        result=json.loads((root/latest["digests"]).read_text())
        evidence=root/latest["log"]
        check(result["engine"]==latest["commit"] and
              result["artifacts"][str(evidence.relative_to((root/latest["digests"]).parent))]==sha(evidence.read_bytes()),
              x["id"])
        events=list(map(json.loads,evidence.read_text().splitlines()))
        expected = {"closed": "pass", "open": "failure"}[x["status"]]
        matches = [e for e in events if e["name"] == x["id"]]
        check(bool(matches) and all(e["status"] == expected for e in matches), x["id"])
    print(dict(runs=runs,hashed_outputs=files,issues_by_status=dict(Counter(x["status"] for x in issues)),event_counts=counts))


if __name__=="__main__":
    verify(Path(__file__).resolve().parents[2]/"review/m9-preparation")
