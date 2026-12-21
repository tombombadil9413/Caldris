"""Probe entry to harvest with an undelivered decision at the current clock."""
import json

from engine import host, kernel, portable
from beta_boundaries import setup_events, settle, txn
from test_m8_creatures import Creatures


def main():
    case = Creatures()
    case.setUp()
    try:
        _, material, _, _ = case.harvest_world()
        case.kill("bear")
        setup_events(case, "decision", 0, ["pc", "bear"])
        start = kernel.state(case.db)["seconds"]
        terms = dict(actor="pc", creature="bear", material=material, quantity={"count": 1},
                     check=dict(attribute="INT", skill="Survival", dc=10), tools=[], feasibility="Intact hide",
                     risk="None", seconds=1800, safe=True, basis="Synthetic butchery", public=True)
        failed = txn(case, "harvest-zero", "harvest", dm=True, **terms)
        state = kernel.state(case.db)
        assert failed["error"] == "integer outside allowed range" and failed["state_unchanged"] and failed["draws"] == 0, failed
        delivery = txn(case, "deliver-due", "advance", seconds=0)
        assert delivery["accepted"] and host.next_step(case.db)["required"] == "answer"
        assert settle(case, "decision")["accepted"] and kernel.state(case.db)["seconds"] == start
        done = txn(case, "harvest-final", "harvest", dm=True, dice=(19,), **terms)
        assert done["accepted"] and done["draws"] == 1 and done["receipt"]["harvested"]
        assert done["receipt"]["elapsed_seconds"] == 1800 and kernel.state(case.db)["seconds"] - start == 1800
        portable.validate(case.db)
        print(json.dumps(dict(failed=failed, start=start, rollback_clock=state["seconds"], recovery_elapsed=0,
                              harvest_elapsed=done["receipt"]["elapsed_seconds"], draws=done["draws"], valid_save=True)))
    finally:
        case.doCleanups()


if __name__ == "__main__":
    main()
