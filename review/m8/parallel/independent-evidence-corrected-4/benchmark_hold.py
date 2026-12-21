"""Measure local activity cost before and after held-document composition."""
import json
from statistics import median
from time import perf_counter_ns

from engine import characters as c, kernel as k
from independent_probe import Rolls
from test_m8_round2_b import Round2, ref


def measure(lots):
    case = Round2()
    case.setUp()
    try:
        if lots:
            case.document("pc", lambda actor: actor["gear"].extend(
                dict(entry=ref("item.leather_boots"), lot=f"bench-{n}", count=1) for n in range(lots)))
        action = dict(op="activity", actor="pc", seconds=1, safe=True, public=True)

        def commit(index):
            rev = k.state(case.db)["revision"]
            request = dict(id=f"activity-{index}", expected_revision=rev, actions=[action])
            result = k.transact(case.db, request, Rolls())["outcomes"][0]
            assert result["seconds"] == index + 1

        for index in range(5):
            commit(index)
        samples = []
        for index in range(5, 45):
            start = perf_counter_ns()
            commit(index)
            samples.append((perf_counter_ns() - start) / 1_000_000)
        traced = []
        case.db.set_trace_callback(traced.append)
        try:
            commit(45)
        finally:
            case.db.set_trace_callback(None)
        assert c.load(case.db, "pc")["mana_seconds"] == 46
        writes = sum(statement.lower().startswith("update actor set document=") for statement in traced)
        return dict(additional_lots=lots, attempts=len(samples), median_ms=round(median(samples), 3),
                    p95_ms=round(sorted(samples)[37], 3), actor_update_trace_entries=writes,
                    sql_statements=len(traced))
    finally:
        case.doCleanups()


if __name__ == "__main__":
    print(json.dumps([measure(0), measure(80)], indent=2))
