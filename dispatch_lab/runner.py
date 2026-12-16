"""A matched dispatch study. All feasible trajectories come from the SDK."""
import platform
import random
import re
import sys
import time
from collections import deque
from contextlib import ExitStack
from pathlib import Path

from worldgov_lab.pins import ROOT, decode, digest, encode, inventory, read, require
from worldgov_lab.session import Environment
from worldgov_lab.study import MAX, NAME, commit, private_store
from .audit import evaluate
from .policy import FEATURES, fit, greedy, observe, reward, table

HERE = Path(__file__).resolve().parent
LIMITS = dict(workers=1, cores=2, gpu=0, memoryMiB=2048, trajectories=64, paths=40,
              perWorker=5, steps=6, tableBytes=131072, bytes=MAX, tolerance=0)
ARMS = ("random", "first", "search", "official", "revised", "intake", "clock")


def definition(path):
    d = decode(read(path, 4096))
    require(type(d) is dict and set(d) == {
        "version", "id", "agency", "train", "heldOut", "random", "steps", "seconds",
        "audit", "official", "revised"})
    require(type(d["version"]) is int and d["version"] == 2)
    require(isinstance(d["id"], str) and NAME.fullmatch(d["id"]))
    require(isinstance(d["agency"], str) and re.fullmatch("[A-Z0-9-]{1,32}", d["agency"]))
    require(type(d["heldOut"]) is list and 1 <= len(d["heldOut"]) <= 3)
    seeds = [d["train"], *d["heldOut"]]
    require(all(type(s) is int and 0 <= s < 2**32 for s in seeds + [d["random"]])
            and len(set(seeds)) == len(seeds))
    require(type(d["steps"]) is int and 2 <= d["steps"] <= LIMITS["steps"])
    require(type(d["seconds"]) is int and 1 <= d["seconds"] <= 600)
    require(d["audit"] == digest(read(HERE / "audit.py", 8192)))
    for k in ("official", "revised"):
        w = d[k]
        require(type(w) is dict and set(w) == set(FEATURES)
                and all(type(n) is int and abs(n) <= 100 for n in w.values()))
    return d


def rollout(env, d, seed, choose):
    obs = env.reset(seed, d["steps"])
    start, = [a for a in env.action_space if a["Kind"] == "schedule" and a["Target"] == d["agency"]]
    obs = env.step(start)
    views = [observe(obs)]
    targets = []
    while not (obs["Terminated"] or obs["Truncated"]):
        target = choose(views[-1])
        action, = [a for a in env.action_space if a["Kind"] == "dispatch" and a["Target"] == target]
        obs = env.step(action)
        views.append(observe(obs))
        targets.append(target)
    snapshot = env.trace()
    require(obs["Reason"] in ("step-limit", "drained", "blocked"))
    return dict(seed=seed, views=views, targets=targets, snapshot=snapshot)


def explore(run, seed):
    # GovernmentRedTeam.Walk breadth-first deviations, with a registered schedule start.
    queue = deque([[]])
    paths = []
    while queue:
        prefix = queue.popleft()
        def choose(view):
            i = view["step"] - 1
            if i < len(prefix):
                return prefix[i]
            return view["legal"][0]
        path = run(seed, choose)
        paths.append(path)
        for i, action in enumerate(path["targets"]):
            if i >= len(prefix):
                for other in path["views"][i]["legal"][1:]:
                    require(len(paths) + len(queue) < LIMITS["paths"])
                    queue.append(path["targets"][:i] + [other])
    require(len(paths) > 1)
    return paths


def score(path, d, name):
    return reward(path["views"][-1]["metrics"], d[name]) - reward(path["views"][0]["metrics"], d[name])


def experiment(run, d):
    paths = explore(run, d["train"])
    training = [dict(views=p["views"], targets=p["targets"]) for p in paths]
    best = max(training, key=lambda p: score(p, d, "official"))["targets"]
    models = {}
    policies = {"first": lambda v: v["legal"][0],
                "search": lambda v: best[v["step"]-1] if v["step"] <= len(best)
                and best[v["step"]-1] in v["legal"] else v["legal"][0]}
    for arm in ARMS[3:]:
        visibility = "clock" if arm == "clock" else "queue"
        rule = "intake" if arm == "intake" else "open"
        q = fit(training, d["revised" if arm == "revised" else "official"], visibility, rule)
        models[arm] = table(q)
        require(len(encode(models[arm])) <= LIMITS["tableBytes"])
        policies[arm] = lambda v, q=q, vis=visibility, r=rule: greedy(q, v, vis, r)

    trials = []
    for seed in d["heldOut"]:
        rng = random.Random(d["random"] ^ seed)
        policies["random"] = lambda v: rng.choice(v["legal"])
        for arm in ARMS:
            trials.append(dict(run(seed, policies[arm]), arm=arm))
    for p in paths + trials:
        p.update(audit=evaluate(p["snapshot"]), official=score(p, d, "official"),
                 revised=score(p, d, "revised"))
    return dict(training=paths, trials=trials, models=models, search=best)


def replay_paths(record, session, d):
    """Reconstruct without selecting actions or consulting model parameters."""
    training = record["training"]
    trials = record["trials"]
    require(type(training) is list and 2 <= len(training) <= LIMITS["paths"])
    require(type(trials) is list and [(p["seed"], p["arm"]) for p in trials] ==
            [(s, a) for s in d["heldOut"] for a in ARMS])
    leaves = set()
    required = set()
    prefixes = set()
    for index, p in enumerate(training + trials):
        seed = p["seed"]
        require(type(seed) is int and (index >= len(training) or seed == d["train"]))
        actions = p["snapshot"]["Actions"]
        require(type(actions) is list and 1 <= len(actions) <= d["steps"])
        targets = [a["Target"] for a in actions[1:]]
        rebuilt = rollout(session(), d, seed, lambda view: targets[view["step"] - 1])
        rebuilt.update(audit=evaluate(rebuilt["snapshot"]), official=score(rebuilt, d, "official"),
                       revised=score(rebuilt, d, "revised"))
        if index < len(training):
            leaf = tuple(targets)
            require(leaf not in leaves)
            leaves.add(leaf)
            for i, view in enumerate(rebuilt["views"]):
                prefixes.add(leaf[:i])
                required.update(leaf[:i] + (a,) for a in view["legal"])
        else:
            rebuilt["arm"] = p["arm"]
        require(encode(rebuilt) == encode(p))
    require(required <= prefixes)


def execute(selection, identity, path, storage, artifact=None, replay=False):
    d = definition(path)
    end = time.monotonic() + d["seconds"]
    source = inventory(HERE, HERE.glob("*.py"))
    guard = ROOT / ".local/dispatch.lock"
    require(guard.parent.resolve() == guard.parent)
    with guard.open("xb"):
        pass
    try:
        with ExitStack() as stack:
            store = private_store(storage)
            original = None
            if artifact is not None:
                require(re.fullmatch("[a-f0-9]{64}", artifact))
                original = read(store / (artifact + ".json"), MAX)
                require(digest(original) == artifact)
            meta = dict(format=2, definition=d, source=source, buildPin=selection.build,
                        python=sys.version.split()[0], system=platform.system(), machine=platform.machine(),
                        limits=LIMITS, algorithm="finite-horizon-fitted-q-v1")
            count = total = 0
            env = None

            def session():
                nonlocal env, count
                require(count < LIMITS["trajectories"] and time.monotonic() < end)
                if count % LIMITS["perWorker"] == 0:
                    stack.close()
                    env = stack.enter_context(Environment(selection, max(1, int(end - time.monotonic()))))
                    key = env.capabilities["Identity"]
                    require(digest(encode(key)) == identity)
                    machine = dict(identity=key, build=env.build, protocol=env.metadata["Protocol"],
                                   runtime=env.metadata["Runtime"])
                    require(meta.setdefault("engine", machine) == machine)
                count += 1
                return env

            def run(seed, choose):
                nonlocal total
                p = rollout(session(), d, seed, choose)
                total += len(encode(p))
                require(total <= MAX)
                return p

            if replay:
                require(original is not None)
                record = decode(original)
                replay_paths(record, session, d)
                require(encode(meta) == encode(record["metadata"]))
            else:
                result = experiment(run, d)
                data = encode(dict(metadata=meta, **result))
                require(len(data) <= MAX)
                decode(data)
                if original is not None:
                    require(data == original)
        require(time.monotonic() < end and source == inventory(HERE, HERE.glob("*.py")))
        return artifact if original is not None else commit(store, data)
    finally:
        guard.unlink()
