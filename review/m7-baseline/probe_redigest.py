"""Limitation probe: restore checks internal manifest consistency, not authenticity.

    python -B review/m7-baseline/probe_redigest.py CHECKPOINT.zip RECEIPT.json WORKDIR

Alters one engine member and rewrites its manifest digest consistently. Reports
whether `caldris.py restore` accepts it and whether the external receipt detects
it. The restored output contains altered code and must never be executed.
"""
from pathlib import Path
from zipfile import ZipFile
import hashlib, json, subprocess, sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.kernel import encode  # noqa: E402


def main(src, receipt, work):
    work = Path(work); work.mkdir(parents=True)
    dst = work/"redigested.zip"
    with ZipFile(src) as a, ZipFile(dst, "x") as b:
        m = json.loads(a.read("manifest.json"))
        data = a.read("engine/timeline.py")+b"\n# altered\n"
        m["digests"]["engine/timeline.py"] = hashlib.sha256(data).hexdigest()
        for n in a.namelist():
            if n not in ("manifest.json", "engine/timeline.py"):
                b.writestr(n, a.read(n))
        b.writestr("engine/timeline.py", data)
        b.writestr("manifest.json", encode(m))
    p = subprocess.run([sys.executable, "-B", "caldris.py", "restore", str(dst), str(work/"out")],
                       cwd=ROOT, capture_output=True, text=True)
    expected = json.loads(Path(receipt).read_text())["sha256"]
    return dict(restore_exit=p.returncode, restore_accepted=p.returncode == 0,
                receipt_detects=hashlib.sha256(dst.read_bytes()).hexdigest() != expected)


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:4]), indent=2))
