import hashlib, io, json, subprocess, tarfile
from pathlib import Path
from zipfile import ZipFile
archive = Path("review/m8/parallel/integration-evidence-3/Caldris-M8-Integration-Phase1-Kit-Corrected-2.zip")
def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()
digest = sha(archive)
assert digest == "3ac7c08dc73c876e9b6b7b41fa1947d5c7b65d8e153e49032f013aecb259ad7d"
previous = {}
for directory in ("integration-evidence", "integration-evidence-2"):
    old = next((archive.parent.parent / directory).glob("*.zip"))
    previous[old.name] = sha(old)
assert set(previous.values()) == {"c59018a6bba5229beff25d8dc00bac7bfd8a56d1a66b5e979cbb2f297ec4e5c4",
                                  "1af01c76bfee59b3c3a548509e3fae42062b0335275ac38dde8bc2c641c3d8f8"}
with ZipFile(archive) as kit:
    names = kit.namelist()
    assert len(names) == len(set(names))
    verified = {}
    for prefix, pin, limited in (("runtime/", "b2cf0e04c0090a74faf380666b54a84581d49801", False),
                                  ("prior-reader-271e3b7/", "271e3b7", True), ("prior-reader-7e24772/", "7e24772", True)):
        files = ["caldris.py", "engine"] if limited else []
        all_paths = {}
        data = subprocess.check_output(["git", "archive", pin, *files])
        with tarfile.open(fileobj=io.BytesIO(data)) as expected:
            for member in expected:
                if member.isfile() and not member.name.startswith("spec/"):
                    all_paths[prefix + member.name] = hashlib.sha256(expected.extractfile(member).read()).hexdigest()
        actual = {name: hashlib.sha256(kit.read(name)).hexdigest() for name in names if name.startswith(prefix)}
        assert all_paths == actual, prefix
        verified[prefix] = len(actual)
    assert not subprocess.check_output(["git", "diff", "--name-only", "8d5e4b9", "28911bf", "--",
        "dm/Caldris-v0.2.zip", "review/Caldris-Enchantments-v0.1.zip", "review/Caldris-Equipment-Materials-v0.1.zip",
        "review/Caldris-Final-Catalogue-Additions-v0.1.zip", "review/Caldris-Perks-v0.1.zip"]).strip()
    for name in ("m82-holds.zip", "m82-holds.receipt.json", "m83-ward.zip", "m83-ward.receipt.json"):
        assert kit.read(f"migration-inputs/{name}") == Path("tests/fixtures", name).read_bytes()
print(json.dumps(dict(corrected_kit_sha256=digest, previous=previous, packaged_files_verified=verified,
                      original_catalogues_unchanged=True, historical_kit_inputs_match_repository=True),indent=2))
