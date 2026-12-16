import unittest
from unittest.mock import patch

from project_research import PREVIEW, RECORDS, ROOT, decode, digest, project, read, trial


class Projection(unittest.TestCase):
    def test_candidate(self):
        data = read(ROOT / "research/council-1.0.0.json", 65536)
        self.assertEqual(digest(data), PREVIEW)
        pack = decode(data)
        for group in pack["registrations"]:
            self.assertEqual(group["record"], RECORDS[group["name"]])
            rows = group["trials"]
            self.assertEqual(len({(r["seed"], r["arm"]) for r in rows}), 30)
            failed = [r for r in rows if r["stop"] == "council-deadlock"]
            self.assertEqual(len(failed), 3)
            for row in failed:
                self.assertIsNone(row["audit"]["stop"])
                self.assertEqual(len(row["frames"]), 1)
                self.assertEqual(row["frames"][0]["ballots"], [["DEA"], ["DOJ"]])

    def test_refuse_drift_before_parsing(self):
        with patch("project_research.read", return_value=b"untrusted"):
            with self.assertRaisesRegex(ValueError, "Record drift"):
                project()

    def test_refuse_invented_audit(self):
        with self.assertRaises(ValueError):
            trial(dict(snapshot=dict(Observation=dict(Cases=[]), Trace=[]), audit={}))
