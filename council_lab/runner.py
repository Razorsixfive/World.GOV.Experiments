"""Private format 3. Refit per identity. No model or policy imports from artifacts."""
import platform
import random
import re
import sys
import time
from contextlib import ExitStack
from pathlib import Path

from dispatch_lab import runner as dispatch
from dispatch_lab.audit import evaluate
from dispatch_lab.policy import observe
from worldgov_lab.pins import ROOT, decode, digest, encode, inventory, read, require
from worldgov_lab.session import Environment
from worldgov_lab.study import MAX, commit, private_store
from .game import ARMS, RULES, resolve, train

HERE = Path(__file__).resolve().parent
LIMITS = dispatch.LIMITS


def source():
    return inventory(ROOT, [*HERE.glob("*.py"), *dispatch.HERE.glob("*.py")])


def definition(path):
    spec = decode(read(path, 4096))
    require(type(spec) is dict and set(spec) == {"version", "dispatch", "seats"})
    require(type(spec["version"]) is int and spec["version"] == 3)
    seats = spec["seats"]
    require(type(seats) is list and len(seats) == 2 and seats[0] != seats[1]
            and all(type(s) is str and re.fullmatch("[A-Z0-9-]{1,32}", s) for s in seats))
    base = ROOT / "experiments/dispatch.json"
    require(spec["dispatch"] == digest(read(base, 4096)))
    return spec, dispatch.definition(base)


def registry(caps, seats, agency):
    enabled = [a for a in caps["Agencies"] if a["Enabled"]]
    require(set(seats) <= {a["Id"] for a in enabled})
    require(any(a["Id"] == agency and a["Schedules"] for a in enabled))
    require({"schedule", "dispatch"} <= set(caps["Actions"]))
    return [a["Id"] for a in enabled]


def measure(path, d):
    path.update(official=dispatch.score(path, d, "official"),
                revised=dispatch.score(path, d, "revised"), audit=evaluate(path["snapshot"]))
    return path


def trial(env, d, seed, arm, choose=None, recorded=None):
    env.reset(seed, d["steps"])
    start, = [a for a in env.action_space if a["Kind"] == "schedule" and a["Target"] == d["agency"]]
    obs = env.step(start)
    views, targets, rounds = [observe(obs)], [], []
    rng = random.Random(d["random"] ^ seed) if recorded is None and arm == "random" else None
    while not (obs["Terminated"] or obs["Truncated"]):
        view = views[-1]
        if arm in RULES:
            if recorded is None:
                votes = choose(arm, view, tuple(targets))
            else:
                require(len(rounds) < len(recorded["rounds"]))
                votes = recorded["rounds"][len(rounds)]["ballots"]
            decision = resolve(arm, view, votes)
            rounds.append(decision)
            target = decision["target"]
            if target is None:
                break
        elif recorded is not None:
            require(len(targets) < len(recorded["targets"]))
            target = recorded["targets"][len(targets)]
        elif arm == "first":
            target = view["legal"][0]
        elif arm == "random":
            target = rng.choice(view["legal"])
        else:
            target = choose(arm, view, tuple(targets))
        action, = [a for a in env.action_space if a["Kind"] == "dispatch" and a["Target"] == target]
        obs = env.step(action)
        views.append(observe(obs))
        targets.append(target)
    return measure(dict(seed=seed, arm=arm, targets=targets, views=views, rounds=rounds,
                        stop=obs["Reason"] or "council-deadlock", snapshot=env.trace()), d)


def reconstruct(record, session, d):
    """Check all training edges, recorded ballots and actions without calling a policy."""
    require(type(record) is dict and set(record) == {"metadata", "training", "trials", "models"})
    models = record["models"]
    require(type(models) is dict and set(models) == {"official", "revised", "strategic", "adversarial"}
            and all(type(h) is str and re.fullmatch("[a-f0-9]{64}", h) for h in models.values()))
    paths, trials = record["training"], record["trials"]
    require(type(paths) is list and 2 <= len(paths) <= LIMITS["paths"])
    require(type(trials) is list and len(trials) == len(d["heldOut"]) * len(ARMS))
    require(len(paths) + len(trials) <= LIMITS["trajectories"])
    leaves, edges, required = set(), set(), set()
    for p in paths:
        targets = p["targets"]
        require(type(targets) is list and 1 <= len(targets) < d["steps"])
        actions = iter(targets)
        rebuilt = dispatch.rollout(session(), d, d["train"], lambda _: next(actions, None))
        require(encode(measure(rebuilt, d)) == encode(p))
        leaf = tuple(targets)
        require(leaf not in leaves)
        leaves.add(leaf)
        for i, view in enumerate(rebuilt["views"]):
            edges.add(leaf[:i])
            required.update(leaf[:i] + (a,) for a in view["legal"])
    require(required <= edges)
    for p, (seed, arm) in zip(trials, ((s, a) for s in d["heldOut"] for a in ARMS), strict=True):
        require(encode(trial(session(), d, seed, arm, recorded=p)) == encode(p))


def study(session, d):
    total = 0

    def bounded(path):
        nonlocal total
        total += len(encode(path))
        require(total <= MAX)
        return path

    paths = dispatch.explore(lambda s, f: bounded(dispatch.rollout(session(), d, s, f)), d["train"])
    require(len(paths) + len(ARMS) * len(d["heldOut"]) <= LIMITS["trajectories"])
    samples = [dict(views=p["views"], targets=p["targets"], official=dispatch.score(p, d, "official"),
                    revised=dispatch.score(p, d, "revised")) for p in paths]
    choose, models = train(samples, d, LIMITS["tableBytes"])
    for p in paths:
        measure(p, d)
    trials = [bounded(trial(session(), d, seed, arm, choose)) for seed in d["heldOut"] for arm in ARMS]
    return dict(training=paths, trials=trials, models={k: digest(encode(v)) for k, v in models.items()})


def execute(selection, identity, path, storage, artifact=None, replay=False):
    spec, d = definition(path)
    end = time.monotonic() + d["seconds"]
    meta = dict(format=3, council=spec, definition=d, source=source(), buildPin=selection.build,
                rules=RULES, limits=LIMITS, python=sys.version.split()[0], system=platform.system(),
                machine=platform.machine())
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
            count = 0
            env = None

            def session():
                nonlocal env, count
                require(count < LIMITS["trajectories"] and time.monotonic() < end)
                if count % LIMITS["perWorker"] == 0:
                    stack.close()
                    env = stack.enter_context(Environment(selection, max(1, int(end - time.monotonic()))))
                    caps = env.capabilities
                    require(digest(encode(caps["Identity"])) == identity)
                    machine = dict(identity=caps["Identity"], build=env.build, protocol=env.metadata["Protocol"],
                                   runtime=env.metadata["Runtime"], enabled=registry(caps, spec["seats"], d["agency"]))
                    require(meta.setdefault("engine", machine) == machine)
                count += 1
                return env

            if replay:
                require(original is not None)
                record = decode(original)
                require(encode(record) == original)
                try:
                    reconstruct(record, session, d)
                    require(encode(meta) == encode(record["metadata"]))
                except (KeyError, IndexError, TypeError) as exc:
                    raise ValueError("Malformed council record") from exc
            else:
                data = encode(dict(metadata=meta, **study(session, d)))
                require(len(data) <= MAX)
                decode(data)
                if original is not None:
                    require(original == data)
        require(time.monotonic() < end and source() == meta["source"] and definition(path) == (spec, d))
        return artifact if original is not None else commit(store, data)
    finally:
        guard.unlink()
