"""These generated unit inputs are not PG trials."""
import unittest
from host_trials import FIELDS, summarize


def sample(i,**kw):
    return dict.fromkeys(FIELDS)|dict(session="fake",turn=i,kit="sample",scenario="wait",phase="matched",
                      sent="2020-01-01T10:00:00Z",first="2020-01-01T11:00:02+01:00",
                      full="2020-01-01T10:00:03Z")|kw


class Analyzer(unittest.TestCase):
    def test_missing(self):
        row,=summarize([sample(1,calls=0),sample(2,first=None,calls=2)])
        m=row["metrics"]
        self.assertEqual((m["first_s"]["n"],m["first_s"]["median"],m["full_s"]["median"]),(1,2,3))
        self.assertEqual(m["calls"]["median"],1)
        self.assertIsNone(m["output_bytes"]["observed_sum"])
        self.assertIsNone(m["full_s"]["p95"])

    def test_group_and_percentile(self):
        a,b=summarize([sample(i,calls=i) for i in range(20)]+[sample(20,phase="free")])
        self.assertEqual(a["metrics"]["calls"]["p95"],18)
        self.assertEqual(b["turns"],1)

    def test_invalid(self):
        for rows in ([sample(1),sample(1)],[sample(1,calls=-1)],[sample(2,agency=6)],
                     [sample(1,first="2020-01-01T10:00:10Z")],[sample(1,sent="2020-01-01T10:00:00")]):
            with self.assertRaises(AssertionError):
                summarize(rows)


if __name__=="__main__":
    unittest.main()
