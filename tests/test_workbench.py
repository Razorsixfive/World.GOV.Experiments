"""Synthetic negative cases and local integration tests. No release inputs are changed."""
import concurrent.futures
import http.client
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from workbench import packs, studies
from workbench.__main__ import Server
from workbench.jobs import ACTIVE, Jobs, atomic
from worldgov_lab.pins import ROOT, decode, digest, encode, read
from worldgov_lab.session import Selection

ACTIONS = {"schedule": ["DOJ"], "scenario": ["administrative-closure"]}
SEL = Selection(os.environ["LAB_BUILD"], Path(os.environ["LAB_ROOT"]), "reference")


def fixture():
    plan = studies.recipe("service-gap")
    evidence = dict(revision="b"*40, identity="c"*64, plan=plan)
    trials = [dict(seed=s, arm=a, stop="step-limit", metrics={"untouched": i+s%3})
              for s in plan["definition"]["heldOut"] for i,a in enumerate(studies.dispatch.ARMS)]
    return dict(evidence=evidence, compatible=True, trials=trials, metadata={"build":"fixture"},
                comparisons={"untouched": []}, checks={"verify":True,"replay":True})


class Science(unittest.TestCase):
    def test_paired(self):
        f = fixture()
        trials = f["trials"]
        plan = f["evidence"]["plan"]
        for i in range(len(trials)):
            summary = studies.compare(trials[i:]+trials[:i],plan,"untouched")
            self.assertEqual(summary[1]["delta"],[2,2,2])
            self.assertEqual(summary[1]["mean"],4)
            self.assertEqual(summary[1]["median"],4)
            self.assertEqual(summary[1]["n"],3)
            self.assertAlmostEqual(summary[1]["spread"],(2/3)**.5)
        for invalid in [trials[:-1], trials+[trials[0]]]:
            with self.assertRaises(ValueError):
                studies.compare(invalid,plan,"untouched")

    def test_definitions(self):
        for plan in studies.catalog().values():
            self.assertEqual(studies.validate(plan,ACTIONS),plan)
            self.assertEqual(studies.validate(plan["definition"],ACTIONS)["definition"],plan["definition"])
        for change in (dict(heldOut=[4202]),dict(heldOut=[1,1]),dict(agency="ZZZ"),
                       dict(id="../runs"),dict(steps=True),dict(version=4)):
            plan = studies.recipe("service-gap")
            plan["definition"].update(change)
            with self.assertRaises(ValueError):
                studies.validate(plan,ACTIONS)
        for change in (dict(repeats=True),dict(format="unknown"),dict(candidates=["first"]),
                       dict(metric="absent"),dict(output="x")):
            with self.assertRaises(ValueError):
                studies.validate(dict(studies.recipe("service-gap"),**change),ACTIONS)
        with self.assertRaises(ValueError):
            studies.record("../runs","0"*64)

    def test_projection(self):
        h = packs.history()
        self.assertEqual(len(h["registrations"]),2)
        trials = [t for g in h["registrations"] for t in g["trials"]]
        self.assertEqual((len(trials),sum(t["stop"]=="council-deadlock" for t in trials),
                          sum(t["audit"]["solved"] for t in trials)),(60,6,0))
        self.assertTrue(all(t["frames"] and len(t["state"])==64 for t in trials))
        self.assertEqual(h["engine"],"aee7bce9edbe4b245604f6bda99fdc8c3d084ca7")
        self.assertEqual(h["build"],"3d4f78c27c11651b9e265f712803270361319c88d9a43cff0389406c0d5decec")

    def test_review(self):
        path = ROOT/"research/manifest.json"
        before = read(path,16384)
        f = fixture()
        self.assertNotIn("manifest.json",packs.prepare(f,False)["files"])
        files = packs.prepare(f,True)["files"]
        entries = json.loads(files["manifest.json"])["packs"]
        self.assertEqual(entries[:-1],decode(before)["packs"])
        e = entries[-1]
        stem = e["id"]+"-"+e["version"]
        self.assertEqual(e["sha256"],digest(files[stem+".json"].encode()))
        self.assertEqual(e["evidenceSha256"],digest(files[stem+".md"].encode()))
        self.assertEqual(read(path,16384),before)
        for key in ("verify","replay"):
            with self.assertRaises(ValueError):
                packs.prepare(dict(f,checks=dict(f["checks"],**{key:False})),True)
        f["evidence"]["revision"] = None
        with self.assertRaises(ValueError):
            packs.prepare(f,True)


class Service(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.jobs = Jobs(SEL,"a"*64,ACTIONS,self.home)
        self.addCleanup(self.jobs.close)
        self.server = Server(self.jobs,{})
        self.addCleanup(self.server.server_close)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.server.shutdown)
        self.plan = studies.recipe("service-gap")

    def request(self, path, body=b"null", **headers):
        s = self.server
        c = http.client.HTTPConnection(*s.server_address,timeout=5)
        h = {"Host":s.host,"Origin":"http://"+s.host,"X-Lab":s.token,"Content-Type":"application/json"}
        h.update(headers)
        try:
            c.request("POST",path,body,h)
            r=c.getresponse()
            return r.status,r.read()
        finally:
            c.close()

    def test_boundaries(self):
        self.assertEqual(self.server.server_address[0],"127.0.0.1")
        for h in ({"Host":"evil.test"},{"Origin":"null"},{"Origin":"https://evil.test"},
                  {"X-Lab":"fake"},{"Content-Type":"text/plain"}):
            self.assertEqual(self.request("/run",encode(self.plan),**h)[0],403)
        for bad in (b"{}",b'{"id":"a","id":"b"}',b" "*8193,b"NaN",b"[]"):
            self.assertEqual(self.request("/run",bad)[0],400)
        for path in ("/publish","/../.local","/candidate","/inspect"):
            self.assertEqual(self.request(path,b'"../file"')[0],400)
        self.assertFalse(self.jobs.list())
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            responses=list(pool.map(self.request,["/state"]*8))
        for status,data in responses:
            self.assertEqual(status,200)
            self.assertEqual(len(decode(data)["catalog"]),4)

    def wait(self,key,status):
        for _ in range(150):
            if self.jobs.jobs[key]["status"] == status:
                return
            time.sleep(.02)
        self.fail(self.jobs.jobs[key])

    def test_serial_cancel_failure_restart(self):
        event = threading.Event()
        def blocked(job):
            event.wait(4)
            raise TimeoutError()
        with patch.object(self.jobs,"perform",side_effect=blocked):
            first = decode(self.request("/run",encode(self.plan))[1])
            self.wait(first,"Running")
            pending = [self.jobs.submit("run",self.plan) for _ in range(3)]
            self.assertEqual(self.request("/run",encode(self.plan))[0],400)
            self.assertTrue(all(self.jobs.jobs[k]["status"]=="Pending" for k in pending))
            self.jobs.cancel(pending[0])
            self.jobs.cancel(first)
            event.set()
            self.wait(first,"Cancelled")
            self.wait(pending[2],"Failed")
            self.assertEqual(self.jobs.jobs[pending[2]]["reason"],"Timeout")
        self.jobs.close()
        atomic(self.home/first/"job.json",dict(self.jobs.jobs[first],status="Running"))
        recovered=Jobs(SEL,"a"*64,ACTIONS,self.home)
        try:
            self.assertEqual(recovered.jobs[first]["status"],"Interrupted")
            self.assertEqual(recovered.jobs[pending[0]]["status"],"Cancelled")
            self.assertEqual(recovered.jobs[pending[1]]["status"],"Failed")
        finally:
            recovered.close()

    def test_durable_evidence(self):
        plan = studies.default_plan(studies.recipe("closure"))
        data = {"identity":{},"build":{},"runtime":"fixture","definition":plan["definition"],
                "snapshot":{"Observation":{"Cases":[],"Pending":[],"Reason":"drained","StateSha256":"a"*64},
                            "Trace":[],"Actions":[]}}
        with patch.object(studies,"execute",return_value="a"*64),patch.object(studies,"record",return_value=data):
            key = self.jobs.submit("run",plan)
            self.wait(key,"Completed")
            self.jobs.close()
            recovered=Jobs(SEL,"a"*64,ACTIONS,self.home)
            try:
                self.assertEqual(recovered.detail(key)["trials"][0]["metrics"]["solved"],0)
                bad = dict(recovered.jobs[key],artifact="b"*64)
                recovered.jobs[key]=bad
                with self.assertRaises(ValueError):
                    recovered.detail(key)
            finally:
                recovered.close()
