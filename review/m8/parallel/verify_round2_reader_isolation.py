"""Check that the exact prior runtime refuses a verified save carrying new bound storage."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from engine import kernel as k, portable
from test_m8_round2_b import Round2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("previous_checkout", type=Path)
    location = parser.parse_args().previous_checkout.resolve()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=location, check=True, capture_output=True, text=True).stdout.strip()
    assert head == "7e247722534b3d510b76836fa168fb672d7edbea"
    trial = Round2()
    try:
        trial.setUp()
        trial.reservoir()
        with patch.object(k, "BOUND_CHARGE_V1", True, create=True):
            trial.tx("charge_bound_reservoir", lot="store", amount=2)
        save = trial.root / "reader-probe.zip"
        receipt = portable.export(trial.db, save)
        portable.verified_restore(save, trial.root / "reader-current", receipt)
        previous_destination = trial.root / "reader-previous"
        snippet = """
from pathlib import Path
import sys
from engine import portable
try:
    portable.verified_restore(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
except ValueError as error:
    print(str(error))
    if str(error) == "missing or unexpected fields":
        sys.exit(4)
    sys.exit(5)
"""
        result = subprocess.run([sys.executable, "-B", "-c", snippet, str(save),
                                 str(previous_destination), receipt["sha256"]], cwd=location, capture_output=True, text=True)
        assert result.returncode == 4 and not previous_destination.exists(), (result.returncode, result.stdout, result.stderr)
        print(json.dumps(dict(previous_runtime=head, current_restore_succeeded=True,
                              earlier_reader_refused=True, reason=result.stdout.strip(),
                              partial_destination_created=False), indent=2))
    finally:
        trial.doCleanups()


if __name__ == "__main__":
    main()
