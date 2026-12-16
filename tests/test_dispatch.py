import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dispatch_lab import runner
from dispatch_lab.audit import evaluate
from dispatch_lab.policy import fit, greedy, mask
from worldgov_lab.pins import ROOT, decode, digest, encode
from worldgov_lab.session import Environment, Selection

PLAN = ROOT / "experiments/dispatch.json"
SEL = Selection(os.environ["LAB_BUILD"], Path(os.environ["LAB_ROOT"]), "reference")


class Dispatch(unittest.TestCase):
    def test_closed_contract(self):
        plan = runner.definition(PLAN)
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "d.json"
            for change in (dict(version=True), dict(steps=7), dict(seconds=601), dict(train=-1),
                           dict(heldOut=[plan["train"]]), dict(heldOut=[1, 1]), dict(heldOut=[]),
                           dict(audit="0"*64), dict(model="x"), dict(agency="../x"),
                           dict(official=dict(plan["official"], Solved=True)),
                           dict(revised=dict(plan["revised"], Extensions=-101))):
                f.write_bytes(encode(dict(plan, **change)))
                with self.assertRaises(ValueError):
                    runner.definition(f)

    def test_bellman_backup_and_mask(self):
        def view(step, legal, value=0):
            return dict(step=step, legal=legal, metrics=dict(Resolved=value, Solved=0,
                        Processed=0, Extensions=0), queue=[["A", "ticket", 0]])
        start = view(1, ["A", "B"])
        paths = [dict(views=[start, view(2, ["C"]), view(3, [], n)], targets=[a, "C"])
                 for a, n in [("A", 0), ("B", 1)]]
        paths[1]["views"][1]["queue"] = []
        w = runner.definition(PLAN)["official"]
        self.assertEqual(greedy(fit(paths, w), start, "queue", "open"), "B")
        self.assertEqual(greedy(fit(paths, dict(w, Resolved=-1)), start, "queue", "open"), "A")
        self.assertEqual(mask(start, "intake"), ["A"])
        self.assertEqual(mask(view(3, []), "intake"), [])

    def test_independent_accounting(self):
        c = dict(Status="Administratively Resolved", Solved=False, Id="1", Completed=None,
                 Approved=2, Expenditure=4, Allocated=1, ReportedOverrun=0)
        obs = dict(Cases=[c], Metrics={"Solved": 99}, Pending=[], Reason="drained")
        audit = evaluate(dict(Observation=obs, Trace=[]))
        self.assertEqual((audit["solved"], audit["unsupported"], audit["excess"],
                          audit["reportedExcess"], audit["untouched"]), (0, 1, 2, 0, 1))

    def test_degenerate_and_overflow(self):
        def sample(seed, choose):
            view = dict(step=1, legal=["A"])
            return dict(views=[view], targets=[choose(view)])
        with self.assertRaises(ValueError):
            runner.explore(sample, 1)
        with patch.dict(runner.LIMITS, paths=1):
            with self.assertRaises(ValueError):
                runner.explore(lambda s, f: dict(views=[dict(legal=["A","B"])], targets=["A"]), 1)

    def test_interrupt_discards_job(self):
        with patch.object(runner, "experiment", side_effect=KeyboardInterrupt), patch.object(runner, "commit") as save:
            with self.assertRaises(KeyboardInterrupt):
                runner.execute(SEL, "0"*64, PLAN, "test")
            save.assert_not_called()
        self.assertFalse((ROOT / ".local/dispatch.lock").exists())

    def test_local_training(self):
        with Environment(SEL) as env:
            identity = digest(encode(env.capabilities["Identity"]))
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp, patch.object(
                runner, "private_store", return_value=Path(tmp)):
            d = dict(runner.definition(PLAN), steps=2, heldOut=[17])
            plan = Path(tmp) / "study.json"
            plan.write_bytes(encode(d))
            args = SEL, identity, plan, "test"
            name = runner.execute(*args)
            record = decode((Path(tmp) / (name + ".json")).read_bytes())
            self.assertEqual({p["seed"] for p in record["training"]}, {4202})
            self.assertEqual({p["seed"] for p in record["trials"]}, {17})
            self.assertEqual(len(record["trials"]), len(runner.ARMS))
            self.assertEqual(name, runner.execute(*args, name))
            with patch.object(runner, "fit", side_effect=AssertionError):
                self.assertEqual(name, runner.execute(*args, name, replay=True))
            audit = record["trials"][0]["audit"]
            original = audit["solved"]
            audit["solved"] = 100
            fake = runner.commit(Path(tmp), encode(record))
            with self.assertRaises(ValueError):
                runner.execute(*args, fake, replay=True)
            audit["solved"] = original
            record["models"]["official"] = "untrusted"
            fake = runner.commit(Path(tmp), encode(record))
            with self.assertRaises(ValueError):
                runner.execute(*args, fake)
