"""One queue, one serial SDK caller. Only job status files are mutable."""
import os
import queue
import re
import threading
import time
import uuid
from copy import deepcopy

from worldgov_lab.pins import ROOT, decode, digest, encode, inventory, read, require
from worldgov_lab.session import Environment, observer
from worldgov_lab.study import commit
from . import studies

HOME = ROOT / ".local/workbench"
ACTIVE = ("Pending", "Running")
HERE = ROOT / "workbench"


def source():
    return inventory(ROOT, [HERE / "studies.py", *ROOT.glob("*_lab/*.py"),
                            ROOT / "experiments/dispatch.json"])


def atomic(path, value):
    temp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
    with temp.open("xb") as f:
        f.write(encode(value))
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def inspect_engine(selection, identity):
    with Environment(selection) as env:
        key = env.capabilities["Identity"]
        require(digest(encode(key)) == identity)
        actions = env.reset(4202, 5)["AvailableActions"]
        return {kind: [a["Target"] for a in actions if a["Kind"] == kind]
                for kind in ("scenario", "schedule")}, key


class Jobs:
    def __init__(self, selection, identity, actions, home=HOME, revision=None):
        self.selection, self.identity, self.actions = selection, identity, actions
        self.home, self.revision = home, revision
        self.code = source()
        self.lock = threading.RLock()
        self.queue = queue.Queue()
        self.jobs = {}
        self.current = self.env = None
        self.closed = False
        self.restore()
        self.thread = threading.Thread(target=self.worker)
        self.thread.start()

    def restore(self):
        home = self.home
        require(home.resolve() == home)
        home.mkdir(mode=0o700, exist_ok=True)
        for folder in home.iterdir():
            if not re.fullmatch("w[a-f0-9]{32}", folder.name):
                continue
            require(folder.resolve() == folder)
            if not (folder / "job.json").exists():
                continue
            j = decode(read(folder / "job.json", 65536))
            require(j["id"] == folder.name)
            self.jobs[j["id"]] = j
            if j["status"] in ACTIVE:
                self.update(j, status="Interrupted", reason="Server stopped. Inspect worker locks.")

    def update(self, job, **fields):
        job.update(fields)
        atomic(self.home / job["id"] / "job.json", job)

    def list(self):
        with self.lock:
            return deepcopy(sorted(self.jobs.values(), key=lambda j: -j["created"]))

    def submit(self, mode, value):
        with self.lock:
            require(not self.closed and len(self.jobs) < 256 and
                    sum(j["status"] in ACTIVE for j in self.jobs.values()) < 4)
            require(mode in ("run", "verify", "replay"))
            if mode == "run":
                plan = studies.validate(value, self.actions)
                parent = None
            else:
                parent = self.jobs[value]
                require(parent["mode"] == "run" and parent["status"] == "Completed")
                plan = self.evidence(value)["plan"]
                require(parent["build"] == self.selection.build and parent["identity"] == self.identity)
            key = "w" + uuid.uuid4().hex
            folder = self.home / key
            folder.mkdir(mode=0o700)
            (folder / "definition.json").write_bytes(encode(plan["definition"]))
            (folder / "plan.json").write_bytes(encode(plan))
            job = dict(id=key, mode=mode, parent=value if parent else None, created=time.time(),
                       title=studies.base(plan)["id"], planHash=digest(encode(plan)),
                       identity=self.identity, build=self.selection.build, code=self.code,
                       revision=self.revision, steps=0, episodes=0, logs=[], cancelled=False)
            self.update(job, status="Pending")
            self.jobs[key] = job
            self.queue.put(job)
            return key

    def cancel(self, key):
        with self.lock:
            j = self.jobs[key]
            require(j["status"] in ACTIVE)
            if j["status"] == "Pending":
                self.update(j, status="Cancelled", cancelled=True)
            else:
                j["cancelled"] = True
                if self.env:
                    self.env.cancel()

    def close(self):
        with self.lock:
            self.closed = True
            for key, j in self.jobs.items():
                if j["status"] in ACTIVE:
                    self.cancel(key)
            self.queue.put(None)
        self.thread.join()

    def report(self, env, op, result):
        with self.lock:
            self.env = env
            j = self.current
            if j["cancelled"]:
                raise InterruptedError()
            if time.monotonic() >= self.deadline:
                raise TimeoutError()
            if result is None:
                if op == "step":
                    j.setdefault("choiceMicros", []).append(round((time.perf_counter()-self.last)*1e6))
                return
            if op == "reset":
                j["episodes"] += 1
            if op == "step":
                j["steps"] += 1
                j["metrics"] = {k: result["Metrics"][k] for k in ("Processed","Resolved","Solved")}
            if op in ("discover", "trace"):
                j["logs"] = (j["logs"] + [dict(event=op, episode=j["episodes"],
                                                seconds=round(time.monotonic()-self.start, 3))])[-30:]
            self.last = time.perf_counter()

    def worker(self):
        while (job := self.queue.get()) is not None:
            with self.lock:
                if job["cancelled"]:
                    continue
                self.current = job
                self.start = time.monotonic()
                self.deadline = self.start + 600
            token = observer.set(self.report)
            try:
                with self.lock:
                    self.update(job, status="Running")
                result = self.perform(job)
                status, reason = "Completed", None
            except Exception as exc:
                result = {}
                status = "Failed"
                reason = "Timeout" if isinstance(exc, TimeoutError) or time.monotonic() >= self.deadline else (
                    type(exc).__name__ + " · check pins, definition, action tree limits and storage")
            finally:
                observer.reset(token)
            with self.lock:
                self.env = self.current = None
                if job["cancelled"]:
                    status, reason, result = "Cancelled", None, {}
                try:
                    self.update(job, status=status, reason=reason,
                                elapsed=round(time.monotonic()-self.start, 3), **result)
                except OSError:
                    job.update(status="Failed", reason="Cannot persist status. Check private storage.")

    def perform(self, j):
        folder = self.home / j["id"]
        plan = decode(read(folder / "plan.json", 4096))
        require(digest(encode(plan)) == j["planHash"] and
                read(folder / "definition.json", 4096) == encode(plan["definition"]))
        parent = self.jobs[j["parent"]] if j["parent"] else None
        pin = parent["artifact"] if parent else None
        storage = parent["id"] if parent else j["id"]
        repeat = 1 if parent else plan["repeats"]
        self.deadline = self.start + repeat * studies.base(plan)["seconds"]
        require(source() == self.code)
        for i in range(repeat):
            with self.lock:
                j["iteration"] = i + 1
            pin = studies.execute(self.selection, self.identity, folder, plan, storage, j["mode"], pin)
            if time.monotonic() > self.deadline:
                raise TimeoutError()
        require(source() == self.code)
        data = studies.record(storage, pin)
        studies.compare(studies.rows(data, plan), plan, plan["metric"])
        evidence = dict(artifact=pin, storage=storage, plan=plan, code=self.code, revision=self.revision,
                        identity=self.identity, build=self.selection.build, mode=j["mode"])
        return dict(artifact=pin, evidence=commit(folder, encode(evidence)))

    def evidence(self, key):
        j = self.jobs[key]
        pin = j["evidence"]
        require(re.fullmatch("[a-f0-9]{64}", pin))
        raw = read(self.home / key / (pin + ".json"), 16384)
        require(digest(raw) == pin)
        e = decode(raw)
        require(all(e[k] == j[k] for k in ("artifact","code","identity","build","mode","revision"))
                and e["storage"] == (j["parent"] or key) and digest(encode(e["plan"])) == j["planHash"])
        return e

    def detail(self, key):
        with self.lock:
            e = self.evidence(key)
            require(e["mode"] == "run" and self.jobs[key]["status"] == "Completed")
            checks = {}
            for j in sorted(self.jobs.values(), key=lambda j: j["created"]):
                if j["parent"] == key:
                    checks[j["mode"]] = j["status"] == "Completed" and self.evidence(j["id"]) == dict(
                        e, mode=j["mode"], revision=j["revision"])
        data = studies.record(key, e["artifact"])
        trials = studies.rows(data, e["plan"])
        meta = data.get("metadata") or {k: data[k] for k in ("identity","build","definition","runtime")}
        summaries = {m: studies.compare(trials, e["plan"], m) for m in trials[0]["metrics"]}
        return dict(evidence=e, metadata=meta, trials=trials, comparisons=summaries, checks=checks,
                    compatible=e["identity"] == self.identity and e["build"] == self.selection.build)
