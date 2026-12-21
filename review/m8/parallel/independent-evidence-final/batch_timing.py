"""Measure local scheduler-boundary overhead on instantaneous scene actions."""
from collections import Counter
import json
from platform import python_version
from statistics import median
from time import perf_counter_ns

from engine import kernel, world
from independent_probe import Rolls
from test_m61 import ready
from test_m8_round2_b import Round2


def measure(count):
    case = Round2()
    case.setUp()
    try:
        world.install(case.db, ready())
        actions = [dict(op="enter", place=["a", "b"][index % 2]) for index in range(count)]

        def commit(index):
            request = dict(id=f"scene-{index}", expected_revision=kernel.state(case.db)["revision"], actions=actions)
            return kernel.transact(case.db, request, Rolls())

        for index in range(5):
            commit(index)
        timings = []
        for index in range(5, 65):
            start = perf_counter_ns()
            result = commit(index)
            timings.append((perf_counter_ns() - start) / 1_000_000)
            assert len(result["outcomes"]) == count
        traces = Counter()
        case.db.set_trace_callback(lambda statement: traces.update([statement.upper()]))
        try:
            commit(65)
        finally:
            case.db.set_trace_callback(None)
        state_reads = sum(n for sql, n in traces.items() if sql.startswith("SELECT MODE,REVISION,SECONDS,SCENE,WAITING"))
        return dict(actions=count, observations=len(timings), median_ms=round(median(timings), 3),
                    p95_ms=round(sorted(timings)[56], 3), state_reads_including_caller=state_reads)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(python=python_version(), benchmark=[measure(1), measure(64)]), indent=2))
