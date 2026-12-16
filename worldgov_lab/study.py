"""Version 1 studies and exact, independently replayable action records."""
import os
import platform
import re
import sys
import tempfile
import time
from pathlib import Path

from .pins import ROOT, decode, digest, encode, read, require
from .session import Environment

MAX = 10 << 20
BUDGET = dict(workers=1, cores=2, gpu=0, memoryMiB=2048, episodes=2,
              traceBytes=MAX, checkpoints=0, frameBytes=65536, tolerance=0)
NAME = re.compile("[a-z][a-z0-9-]{0,62}")


def definition(path):
    d = decode(read(path, 4096))
    require(isinstance(d, dict) and set(d) == {
        "version", "id", "algorithm", "hyperparameters", "evaluation", "seed", "steps", "seconds"})
    for key, lo, hi in (("version", 1, 1), ("steps", 1, 256), ("seed", 0, 2**32-1), ("seconds", 1, 600)):
        require(type(d[key]) is int and lo <= d[key] <= hi)
    require(isinstance(d["id"], str) and NAME.fullmatch(d["id"])
            and d["algorithm"] == "ordered-trace-v1" and d["evaluation"] == "exact-engine-replay")
    h = d["hyperparameters"]
    require(isinstance(h, dict) and set(h) == {"scenario", "dispatchIndex"}
            and isinstance(h["scenario"], str) and 1 <= len(h["scenario"]) <= 128
            and type(h["dispatchIndex"]) is int and 0 <= h["dispatchIndex"] < 128)
    return d


def private_store(name):
    require(NAME.fullmatch(name))
    local = ROOT / ".local"
    store = local / "runs" / name
    require(store.resolve() == store)
    store.mkdir(parents=True, mode=0o700, exist_ok=True)
    total = count = 0
    pending = [local / "runs"]
    while pending:
        directory = pending.pop()
        for p in directory.iterdir():
            count += 1
            require(count <= 2048 and p.resolve() == p and not p.is_symlink())
            if p.is_dir():
                require(directory == local / "runs")
                pending.append(p)
            else:
                require(p.is_file())
                stat = p.stat()
                require(time.time() - stat.st_mtime <= 7 * 86400)
                total += stat.st_size
    require(total + MAX <= 1 << 30)
    return store


def commit(store, data):
    require(len(data) <= MAX)
    name = digest(data)
    target = store / (name + ".json")
    if target.exists():
        require(read(target, MAX) == data)
        return name
    with tempfile.NamedTemporaryFile(dir=store, delete=False) as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.link(f.name, target)
        finally:
            f.close()
            Path(f.name).unlink()
    return name


def choose(env, h):
    if env.observation["Step"] == 0:
        choices = [a for a in env.action_space if a["Kind"] == "scenario" and a["Target"] == h["scenario"]]
        require(len(choices) == 1)
        return choices[0]
    require(h["dispatchIndex"] < len(env.action_space))
    return env.action_space[h["dispatchIndex"]]


def execute(selection, identity, path, storage, replay=None):
    d = definition(path)
    with Environment(selection, d["seconds"]) as env:
        store = private_store(storage)
        expected = None
        if replay is not None:
            require(re.fullmatch("[0-9a-f]{64}", replay))
            expected = read(store / (replay + ".json"), MAX)
            require(digest(expected) == replay)
            original = decode(expected)
            require(encode(original["definition"]) == encode(d))
            actions = original["snapshot"]["Actions"]
            require(type(actions) is list and 1 <= len(actions) <= d["steps"])
        key = env.capabilities["Identity"]
        require(digest(encode(key)) == identity)
        metadata = dict(build=env.build, identity=key, budget=BUDGET, definition=d,
                        protocol=env.metadata["Protocol"], runtime=env.metadata["Runtime"],
                        python=sys.version.split()[0], system=platform.system(), machine=platform.machine())
        obs = env.reset(d["seed"], d["steps"])
        states = [obs["StateSha256"]]
        while not (obs["Terminated"] or obs["Truncated"]):
            step = len(states) - 1
            require(step < d["steps"])
            choice = choose(env, d["hyperparameters"])
            if expected is not None:
                require(step < len(actions) and actions[step] == choice)
                choice = actions[step]
            obs = env.step(choice)
            states.append(obs["StateSha256"])
        data = encode(dict(metadata, states=states, snapshot=env.trace()))
        env.finish()
        if expected is not None:
            require(data == expected)
            return replay
        return commit(store, data)
