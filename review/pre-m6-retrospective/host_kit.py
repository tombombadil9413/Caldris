"""Make a disposable DM host kit and verify its cards through the actual restored CLI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from zipfile import ZipFile,ZIP_DEFLATED
from turns import NAMES,Lab,MarketLab,encode,json,lab,paths,portable

def build(dest):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        cards = {}
        for name in NAMES:
            seed = name if name in ("busy_week","interrupted","combat","retry","trade") else "base"
            with lab(MarketLab if name=="trade" else Lab) as f:
                short,long = paths(f,name)
                source = work/(seed+".zip")
                if not source.exists():
                    portable.export(f.db,source)
                restored = work/("test-"+name)
                portable.restore(source,restored)
                steps = [(cmd,q) for cmd,q in long if cmd!="restore"]
                cards[name]=dict(seed=source.name,prepared=[x for x in short if x[0]!="restore"],lookup=steps)
                for cmd,q in steps:
                    args = [] if q is None else [q if isinstance(q,str) else encode(q)]
                    out = subprocess.check_output([sys.executable,"-B","caldris.py",cmd,*args],cwd=restored)
                    json.loads(out)
                subprocess.check_output([sys.executable,"-B","caldris.py","verify"],cwd=restored)
        (work/"cards.json").write_text(json.dumps(cards,indent=2)+"\n")
        with ZipFile(dest,"x",ZIP_DEFLATED) as z:
            for p in sorted(work.iterdir()):
                if p.is_file():
                    z.write(p,p.name)
            for name in ("HOST-TRIAL.md","samples.csv"):
                z.write(Path(__file__).parent/name,name)
        print(len(cards),"lookup paths checked")

if __name__=="__main__":
    build(Path(sys.argv[1]))
