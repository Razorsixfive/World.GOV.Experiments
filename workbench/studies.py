"""Plan validation, SDK dispatch and disclosure-limited, paired read models."""
import re
import statistics
import tempfile
from pathlib import Path

from council_lab import runner as council
from dispatch_lab import runner as dispatch
from dispatch_lab.audit import evaluate
from worldgov_lab import study
from worldgov_lab.pins import ROOT, decode, digest, encode, read, require

RECIPES = ROOT / "experiments"
RUNNERS = {1: study, 2: dispatch, 3: council}
ARMS = {1: ("ordered",), 2: dispatch.ARMS, 3: council.ARMS}
METRICS = dict(untouched="cases", unsupported="cases", reported="cases", solved="cases",
               spent="budget units", excess="budget units", reportedExcess="budget units",
               operations="events", pending="messages", official="points", revised="points")
LIMITS = ("Exploratory finite simulation. Calendar seeds may have identical dynamics. "
          "Training sees the full reachable training tree for fitted policies. "
          "Repeats check determinism only. Expenditure includes initial conditions.")


def recipe(name):
    return decode(read(RECIPES / (name + ".json"), 4096))


def default_plan(d):
    v = d["version"]
    return dict(format="paired-v1", definition=d, repeats=1, metric="solved",
                baseline="ordered" if v == 1 else "first",
                candidates=[a for a in ARMS[v] if a != "first" and v != 1],
                question=["What service follows the ordered trace?", "Does reward improve service?",
                          "Does voting improve service?"][v-1],
                hypothesis="Reported resolutions can occur without a solved case.")


def catalog():
    return {"Service gap · paired": recipe("service-gap"),
            **{name.title(): default_plan(recipe(name)) for name in ("dispatch", "closure", "council")}}


def validate(plan, actions):
    require(type(plan) is dict and len(encode(plan)) <= 4096)
    if "version" in plan:
        plan = default_plan(plan)
    d = plan["definition"]
    v = d["version"]
    require(type(v) is int and v in RUNNERS and set(plan) == set(default_plan(d))
            and plan["format"] == "paired-v1")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "definition.json"
        path.write_bytes(encode(d))
        RUNNERS[v].definition(path)
    if v == 1:
        require(d["hyperparameters"]["scenario"] in actions["scenario"])
    elif v == 2:
        require(d["agency"] in actions["schedule"])
    else:
        require(d == recipe("council") and "DOJ" in actions["schedule"])
    for key in ("question", "hypothesis"):
        s = plan[key]
        require(type(s) is str and s.strip() == s and 1 <= len(s) <= 180 and s.isprintable()
                and "<" not in s and ">" not in s)
    arms = [plan["baseline"], *plan["candidates"]]
    require(type(plan["candidates"]) is list and len(set(arms)) == len(arms)
            and all(a in ARMS[v] for a in arms) and (v == 1 or len(arms) >= 2))
    require(plan["metric"] in METRICS and (v != 1 or plan["metric"] not in ("official", "revised")))
    repeats = plan["repeats"]
    require(type(repeats) is int and 1 <= repeats <= 3 and repeats * base(plan)["seconds"] <= 600)
    return plan


def base(plan):
    d = plan["definition"]
    return recipe("dispatch") if d["version"] == 3 else d


def execute(selection, identity, folder, plan, storage, mode, pin):
    v = plan["definition"]["version"]
    args = selection, identity, folder / "definition.json", storage, pin
    if mode == "replay" and v == 1:
        from worldgov_lab.session import Environment
        data = record(storage, pin)
        d = base(plan)
        with Environment(selection, d["seconds"]) as env:
            require(digest(encode(env.capabilities["Identity"])) == identity and data["definition"] == d)
            snapshot = env.replay(d["seed"], d["steps"], data["snapshot"]["Actions"])
            require(encode(snapshot) == encode(data["snapshot"]))
        return pin
    if v == 1:
        return study.execute(*args)
    return RUNNERS[v].execute(*args, replay=mode == "replay")


def record(storage, pin):
    require(study.NAME.fullmatch(storage) and re.fullmatch("[a-f0-9]{64}", pin))
    path = ROOT / ".local/runs" / storage / (pin + ".json")
    require(path.resolve() == path)
    raw = read(path, study.MAX)
    require(digest(raw) == pin)
    return decode(raw)


def rows(data, plan):
    d = base(plan)
    trials = data.get("trials")
    if trials is None:
        trials = [dict(snapshot=data["snapshot"], seed=d["seed"], arm="ordered")]
    result = []
    for trial in trials:
        snapshot = trial["snapshot"]
        obs = snapshot["Observation"]
        audit = evaluate(snapshot)
        require(trial.get("audit", audit) == audit)
        metrics = {k: audit[k] if k in audit else trial[k] for k in METRICS if k in audit or k in trial}
        frames = []
        for i, action in enumerate(snapshot["Actions"]):
            frame = dict(target=action["Target"], kind=action["Kind"], before=action["BeforeSha256"])
            if i < len(snapshot["Trace"]):
                frame["operation"] = snapshot["Trace"][i]["Operation"]
            if i < len(trial.get("views", [])):
                frame.update(trial["views"][i])
            if i < len(trial.get("rounds", [])):
                frame["vote"] = trial["rounds"][i]
            frames.append(frame)
        result.append(dict(seed=trial["seed"], arm=trial["arm"], metrics=metrics, frames=frames,
                           stop=trial.get("stop", audit["stop"]), state=obs["StateSha256"]))
    return result


def compare(trials, plan, metric):
    d = base(plan)
    seeds = d["heldOut"] if "heldOut" in d else [d["seed"]]
    index = {(t["seed"], t["arm"]): t for t in trials}
    require(len(index) == len(trials) and set(index) ==
            {(s, a) for s in seeds for a in ARMS[plan["definition"]["version"]]})
    summary = []
    for arm in [plan["baseline"], *plan["candidates"]]:
        values = [index[s, arm]["metrics"][metric] for s in seeds]
        delta = [x - index[s, plan["baseline"]]["metrics"][metric] for x, s in zip(values, seeds)]
        summary.append(dict(arm=arm, values=values, delta=delta, n=len(values),
                            mean=statistics.mean(values), median=statistics.median(values),
                            spread=statistics.pstdev(values), difference=statistics.mean(delta)))
    return summary
