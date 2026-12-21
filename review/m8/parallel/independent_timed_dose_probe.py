"""Exercise a scheduled synthetic player decision at the exact end of an ordinary treatment."""
import json

from engine import characters as c, equipment as eq, kernel as k
from independent_probe import Rolls
from test_m8_stream_b import StreamB


def main():
    case = StreamB()
    try:
        case.setUp()
        case.make("npc")
        case.give("pc", "item.leather_boots", "boots")
        case.give("pc", "consumable.leather_wax", "wax")
        case.tx("schedule", actor=None, id="choice", due=k.state(case.db)["seconds"] + 600, notice="Await choice", decision=True)
        before = k.state(case.db)
        apply = dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)
        gift = dict(op="transfer_item", actor="pc", lot="boots", count=1, new_lot="gift", target="npc", public=True)
        request = dict(id="application-then-transfer", expected_revision=before["revision"], actions=[apply, gift])
        try:
            result = k.transact(case.db, request, Rolls())
        except ValueError as error:
            print(json.dumps(dict(batch_refused=True, unchanged=before == k.state(case.db), refusal=str(error)), indent=2))
            return
        waiting = k.state(case.db)["waiting"]
        received = eq.lot(c.load(case.db, "npc"), "gift")
        print(json.dumps(dict(batch_refused=False, waiting=waiting, transfer_committed=True,
                              wax_applied="leather_wax_until" in received, outcomes=result["outcomes"]), indent=2))
        try:
            k.transact(case.db, dict(id="follow-up", expected_revision=k.state(case.db)["revision"],
                       actions=[dict(gift, actor="npc", lot="gift", target="pc", new_lot="returned")]), Rolls())
        except ValueError as error:
            assert "answer the pending decision first" in str(error)
        else:
            raise AssertionError("follow-up should have been held by the pending choice")
    finally:
        case.doCleanups()


if __name__ == "__main__":
    main()
