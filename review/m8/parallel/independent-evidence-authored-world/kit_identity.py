"""Check kit and source identities independently with Git archives."""
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile
from zipfile import ZipFile

BASE = Path("review/m8/parallel")
DELIVERY = "5316d0fd555f709d0e493504099c9bc29002ba5f"
RUNTIME = "f22a3108da51b8476a0f539740aea043a0e41532"
RECEIPTS = (
    ("integration-evidence", "c59018a6bba5229beff25d8dc00bac7bfd8a56d1a66b5e979cbb2f297ec4e5c4"),
    ("integration-evidence-2", "1af01c76bfee59b3c3a548509e3fae42062b0335275ac38dde8bc2c641c3d8f8"),
    ("integration-evidence-3", "3ac7c08dc73c876e9b6b7b41fa1947d5c7b65d8e153e49032f013aecb259ad7d"),
    ("integration-evidence-4", "a98d9e5356fdeb44da39e651ed9ac22b37fdaa447d5707ca7ae09d4ebf4779d5"),
    ("integration-evidence-5", "b4af085e3e97b0b8d98c44c97a92100c798f9091f8f5f2bd629c48e04c7c31dc"),
    ("integration-evidence-6", "a7626e2e8be9d6830ea5cfdc18ca0cd59f1c8a85133ffee4e70d16256470e96b"),
    ("integration-evidence-7", "21f0d10b8b96541bc283c6bdced7881e008b711afee1704e641c57eaabe2fb16"),
)
SOURCES = (
    "dm/Caldris-v0.2.zip",
    "review/Caldris-Enchantments-v0.1.zip",
    "review/Caldris-Equipment-Materials-v0.1.zip",
    "review/Caldris-Final-Catalogue-Additions-v0.1.zip",
    "review/Caldris-Perks-v0.1.zip",
)


def git(*arguments):
    return subprocess.check_output(["git", *arguments])


def expected_members(prefix, pin, paths):
    result = {}
    with tarfile.open(fileobj=BytesIO(git("archive", pin, *paths))) as tree:
        for member in tree:
            name = member.name
            if not member.isfile() or name.startswith("spec/"):
                continue
            if name.startswith(f"{BASE}/integration-evidence") and name.endswith(".zip"):
                continue
            with tree.extractfile(member) as stream:
                result[f"{prefix}/{name}"] = file_digest(stream, "sha256").hexdigest()
    return result


def main():
    checksums = {}
    for directory, digest in RECEIPTS:
        archives = list((BASE / directory).glob("*.zip"))
        assert len(archives) == 1, archives
        archive = archives[0]
        with archive.open("rb") as stream:
            measured = file_digest(stream, "sha256").hexdigest()
        assert measured == digest and archive.with_suffix(".zip.sha256").read_text().split()[0] == digest
        checksums[archive.name] = measured
    assert git("rev-parse", f"{DELIVERY}^").decode().strip() == RUNTIME
    assert not git("diff", "--name-only", "8d5e4b9", DELIVERY, "--", *SOURCES).strip()
    counts = {}
    with ZipFile(archive) as kit:
        names = kit.namelist()
        assert len(names) == len(set(names)) and kit.testzip() is None
        accounted = set()
        for prefix, pin, paths in (
            ("runtime", RUNTIME, ()),
            ("prior-reader-271e3b7", "271e3b7", ("caldris.py", "engine")),
            ("prior-reader-7e24772", "7e24772", ("caldris.py", "engine")),
        ):
            actual = {name: sha256(kit.read(name)).hexdigest() for name in names if name.startswith(prefix + "/")}
            assert actual == expected_members(prefix, pin, paths), prefix
            counts[prefix] = len(actual)
            accounted.update(actual)
        source = json.loads(kit.read("SOURCE.json"))
        assert source["runtime_commit"] == RUNTIME
        accounted.add("SOURCE.json")
        for seed, digest in source["seeds"].items():
            name = f"seeds/seed-{seed}"
            receipt = json.loads(kit.read(f"{name}.receipt.json"))
            assert sha256(kit.read(f"{name}.zip")).hexdigest() == receipt["sha256"] == digest
            assert receipt["runtime"] == source["runtime_fingerprint"]
            accounted.update((f"{name}.zip", f"{name}.receipt.json"))
        for fixture in ("m82-holds", "m83-ward"):
            for suffix in (".zip", ".receipt.json"):
                name = fixture + suffix
                assert kit.read(f"migration-inputs/{name}") == git("show", f"{RUNTIME}:tests/fixtures/{name}")
                accounted.add(f"migration-inputs/{name}")
        for external, internal in (("KIT-START-HERE.md", "START-HERE.md"), ("verify_kit.py", "verify_kit.py")):
            assert kit.read(internal) == git("show", f"{RUNTIME}:{BASE}/integration-kit/{external}")
            accounted.add(internal)
        assert accounted == set(names)
    print(json.dumps(dict(delivery=DELIVERY, checksums=checksums, matched_members=counts,
                          original_catalogues_unchanged=len(SOURCES), total_members=len(names), source=source), indent=2))


if __name__ == "__main__":
    main()
