import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from council_lab import runner
from council_lab.game import induction, resolve
from worldgov_lab.pins import ROOT, decode, digest, encode
from worldgov_lab.session import Environment, Selection

PLAN = ROOT / "experiments/council.json"
SEL = Selection(os.environ["LAB_BUILD"], Path(os.environ["LAB_ROOT"]), "reference")


class Council(unittest.TestCase):
    def test_strategic_second_chair_changes_first_choice(self):
        tree = {(): dict(legal=["A", "B"]), ("A",): dict(legal=["X", "Y"])}
        leaves = {("A", "X"): (4, 0), ("A", "Y"): (0, 1), ("B",): (2, 0)}
        self.assertEqual(induction(tree, leaves)[()][0], ["B"])
        leaves["A", "X"] = (4, 2)
        self.assertEqual(induction(tree, leaves)[()][0], ["A"])

    def test_chair_intersection_and_mask(self):
        view = dict(step=2, legal=["A", "B"])
        opposed = [["A"], ["B"]]
        self.assertEqual(resolve("rotation", view, opposed)["target"], "B")
        self.assertIsNone(resolve("consent", view, opposed)["target"])
        self.assertEqual(resolve("consent", view, [["A", "B"], ["B"]])["target"], "B")
        for bad in ([], ["C"], ["A", "A"], ["B", "A"]):
            with self.assertRaises(ValueError):
                resolve("rotation", view, [bad, ["A"]])

    def test_discovered_rights(self):
        caps = dict(Agencies=[dict(Id="NEW", Enabled=True, Schedules=[]),
                              dict(Id="D", Enabled=True, Schedules=[1])], Actions=["schedule", "dispatch"])
        self.assertEqual(runner.registry(caps, ["NEW", "D"], "D"), ["NEW", "D"])
        caps["Agencies"][0]["Enabled"] = False
        with self.assertRaises(ValueError):
            runner.registry(caps, ["NEW", "D"], "D")

    def test_closed_spec(self):
        spec = decode(PLAN.read_bytes())
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan"
            for change in (dict(version=3.0), dict(seats=["D", "D"]), dict(dispatch="0"*64),
                           dict(command="ignored"), dict(seats=["D", "../A"])):
                path.write_bytes(encode(dict(spec, **change)))
                with self.assertRaises(ValueError):
                    runner.definition(path)

    def test_interrupt_and_trajectory_budget(self):
        with patch.object(runner, "study", side_effect=KeyboardInterrupt), patch.object(runner, "commit") as save:
            with self.assertRaises(KeyboardInterrupt):
                runner.execute(SEL, "0"*64, PLAN, "test")
            save.assert_not_called()
        self.assertFalse((ROOT / ".local/dispatch.lock").exists())
        with patch.object(runner.dispatch, "explore", return_value=[{}]*35):
            with self.assertRaises(ValueError):
                runner.study(None, runner.definition(PLAN)[1])

    def test_regeneration_and_ballot_replay(self):
        with Environment(SEL) as env:
            identity = digest(encode(env.capabilities["Identity"]))
        spec, d = runner.definition(PLAN)
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp, patch.object(
                runner, "private_store", return_value=Path(tmp)), patch.object(
                runner, "definition", return_value=(spec, dict(d, steps=2, heldOut=[17]))):
            args = SEL, identity, PLAN, "test"
            name = runner.execute(*args)
            raw = (Path(tmp) / (name + ".json")).read_bytes()
            self.assertEqual(name, runner.execute(*args, name))
            with self.assertRaises(ValueError):
                runner.execute(SEL, "0"*64, PLAN, "test", name)
            with patch.object(runner, "train", side_effect=AssertionError):
                self.assertEqual(name, runner.execute(*args, name, replay=True))
                for tamper in ("audit", "ballots", "missing", "extra"):
                    record = decode(raw)
                    if tamper == "audit":
                        record["training"][0]["audit"]["solved"] = 999
                    elif tamper == "ballots":
                        record["trials"][4]["rounds"][0]["ballots"] = []
                    elif tamper == "missing":
                        record["training"].pop()
                    else:
                        record["other"] = True
                    fake = runner.commit(Path(tmp), encode(record))
                    with self.assertRaises(ValueError):
                        runner.execute(*args, fake, replay=True)
