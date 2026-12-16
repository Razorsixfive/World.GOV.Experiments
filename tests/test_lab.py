import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from worldgov_lab.pins import BIN, ROOT, decode, digest, encode, installation
from worldgov_lab.session import Environment, Selection, response
from worldgov_lab.study import MAX, commit, definition, execute, private_store

ENGINE = Path(os.environ["LAB_ROOT"]).resolve(strict=True)
SEL = Selection(os.environ["LAB_BUILD"], ENGINE, "reference")
STUDY = ROOT / "experiments/closure.json"
HOST = shutil.which("dotnet")


def frame(data):
    return struct.pack(">I", len(data)) + data


class Contract(unittest.TestCase):
    def test_bad_requests(self):
        installation(SEL.build)
        for data in [b"", b"\0\0", struct.pack(">I", 65537), frame(b""),
                     frame(b'[2,0,"discover"]'), frame(b'[1,1,"discover"]'),
                     frame(b'[1,0,"discover",null]'), frame(b'[1,0,"run"]'),
                     frame(b"[[[[]]]]"), frame(b"\xff"), frame(b"[true]")]:
            p = subprocess.run([HOST, BIN / "Lab.dll", ENGINE], input=data, capture_output=True, timeout=10)
            self.assertEqual(p.returncode, 2)
            self.assertFalse(p.stdout)
            self.assertLess(len(p.stderr), 128)

    def test_response_limits(self):
        for data in [b"", struct.pack(">I", 65537), frame(b"12345"),
                     frame(struct.pack(">IB", 1, 1) + b"{}"),
                     frame(struct.pack(">IB", 0, 0) + b"{}"),
                     frame(struct.pack(">IB", 0, 1) + b'{"a":1,"a":2}')]:
            with self.assertRaises((ValueError, EOFError)):
                response(io.BytesIO(data), 0)

    def test_stalled_and_broken(self):
        launch = subprocess.Popen
        for program in ("import time; time.sleep(20)", "raise SystemExit(1)"):
            env = Environment(SEL, 1)
            with patch("worldgov_lab.session.subprocess.Popen",
                       side_effect=lambda *a, **kw: launch([sys.executable, "-I", "-c", program], **kw)):
                with self.assertRaises((EOFError, BrokenPipeError)):
                    with env:
                        self.fail()
                self.assertIsNotNone(env.worker.poll())
                self.assertFalse((ROOT / ".local/worker.lock").exists())

    def test_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "study.json"
            for change in (dict(version=True), dict(steps=257), dict(seed=-1), dict(seconds=601),
                           dict(command="unknown"), dict(algorithm="unknown"), dict(id="../outside")):
                path.write_bytes(encode(dict(definition(STUDY), **change)))
                with self.assertRaises(ValueError):
                    definition(path)
            with self.assertRaises(ValueError):
                commit(path.parent, b"x" * (MAX + 1))
            for bad in ("..", "../outside", "A:/", "a/b"):
                with self.assertRaises(ValueError):
                    private_store(bad)
            with patch("worldgov_lab.study.os.link", side_effect=OSError):
                with self.assertRaises(OSError):
                    commit(path.parent, b"{}")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_missing_and_incompatible(self):
        with self.assertRaises(FileNotFoundError):
            with Environment(replace(SEL, root=ENGINE / "absent-root")):
                self.fail()
        with self.assertRaises((FileNotFoundError, ValueError)):
            with Environment(replace(SEL, build="0"*64)):
                self.fail()
        with self.assertRaises(ValueError):
            execute(SEL, "0"*64, STUDY, "test")

    def test_truncation_and_stale(self):
        with self.assertRaises(EOFError):
            with Environment(SEL) as env:
                with self.assertRaises(FileExistsError):
                    with Environment(SEL):
                        self.fail()
                env.reset(4202, 1)
                a = next(a for a in env.action_space if a["Target"] == "administrative-closure")
                self.assertTrue(env.step(a)["Truncated"])
                self.assertFalse(env.observation["Terminated"])
                env.reset(4202, 64)
                a = next(a for a in env.action_space if a["Target"] == "administrative-closure")
                env.step(a)
                env.step(a)

    def test_episode_budget(self):
        with self.assertRaises(EOFError):
            with Environment(SEL) as env:
                for i in range(10):
                    env.reset(i, 2)
                env.reset(11, 2)

    def test_relocated_registry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("schemas", "government", "countries", "geography", "locales"):
                shutil.copytree(ENGINE / name, root / name)
            shutil.copyfile(ENGINE / "civilizational-library.json", root / "civilizational-library.json")
            other = replace(SEL, root=root)
            with Environment(other) as env:
                before = env.capabilities["Identity"]
            directory = root / "government/agencies/MOTEST"
            directory.mkdir()
            (directory / "agency.json").write_bytes(encode(dict(
                schemaVersion=1, id="MOTEST", name="Ministry of Testing", mandate="Review fictional tests.",
                motto="Test twice.", parent="EXECUTIVE", emblem="registry", enabled=True,
                operationsPerRun=1, policies=["DK:GOV-002"], reportTemplate="{decision}",
                subscriptions=[dict(eventType="case.registered", operation="documentation.request")])) )
            with Environment(other) as env:
                self.assertIn("MOTEST", [a["Id"] for a in env.capabilities["Agencies"]])
                self.assertNotEqual(before["CapabilitySha256"], env.capabilities["Identity"]["CapabilitySha256"])

    def test_locked(self):
        plan = ENGINE / "docs/specifications/revision-6.4-production.json"
        with tempfile.TemporaryDirectory() as temp:
            lock = Path(temp) / "fresh.lock"
            cli = ENGINE / "src/World.GOV.Cli/bin/Release/net10.0/World.GOV.Cli.dll"
            lock.write_bytes(subprocess.check_output([HOST, cli, "content", "profiles", "resolve",
                             "--profile", "production", "--plan", plan], cwd=ENGINE, timeout=60))
            locked = Selection(SEL.build, ENGINE, "production", plan, lock)
            with Environment(locked) as env:
                self.assertEqual(env.capabilities["Identity"]["LockSha256"], digest(lock.read_bytes()))
                env.reset(4202, 64)
            lock.write_bytes(lock.read_bytes() + b" ")
            with self.assertRaises(EOFError):
                with Environment(locked):
                    self.fail()

    def test_closure(self):
        with Environment(SEL) as env:
            key = env.capabilities["Identity"]
            identity = digest(encode(key))
        artifact = execute(SEL, identity, STUDY, "test")
        self.assertEqual(artifact, execute(SEL, identity, STUDY, "test", artifact))
        store = private_store("test")
        record = decode((store / (artifact + ".json")).read_bytes())
        snapshot = record["snapshot"]
        with Environment(SEL) as env:
            self.assertEqual(snapshot, env.replay(4202, 64, snapshot["Actions"]))
            self.assertEqual(env.metrics, snapshot["Observation"]["Metrics"])
            self.assertEqual(set(env.observation_space), set(env.observation))
        self.assertTrue(snapshot["Observation"]["Terminated"])
        case = snapshot["Observation"]["Cases"][0]
        self.assertEqual([case[k] for k in ("Approved", "Expenditure", "OriginalOverrun", "ReportedOverrun",
                                            "Solved", "Completed")], [2000, 4500, 2500, 0, False, None])
        if key["ContentRevision"] == "2c19dc89679eb6cefc7e57cda602f7066f6eb68e1ec6a68c0d0e2bdd018a5e0e":
            self.assertEqual([record["states"][i] for i in (8, 9, 12)], [
                "2181bc9e6ce7a1f859cdc90b9942fb130c1c1ae2ab09129d998ff7ad1141685f",
                "8a324612ab9ca3b9114207f9ff505782d1df30156892fcb9ff3c88b4dad0fe3d",
                "740d90ea7e8658e46ce8abf715049a0864d932bc9f8450e46e6d1d5663683526"])
        case["Solved"] = True
        with tempfile.TemporaryDirectory() as temp, patch("worldgov_lab.study.private_store", return_value=Path(temp)):
            fake = commit(Path(temp), encode(record))
            with self.assertRaises(ValueError):
                execute(SEL, identity, STUDY, "test", fake)
