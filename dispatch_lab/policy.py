"""Finite horizon offline Q learning. No engine, seed, audit or test data in the table."""
from collections import defaultdict
from fractions import Fraction

FEATURES = ("Resolved", "Solved", "Processed", "Extensions")


def reward(metrics, weights):
    return sum(metrics[k] * weights[k] for k in FEATURES)


def observe(obs):
    return dict(step=obs["Step"], legal=[a["Target"] for a in obs["AvailableActions"]],
                queue=[[m["Recipient"], m["Type"], m["Depth"]] for m in obs["Pending"]],
                metrics={k: obs["Metrics"][k] for k in FEATURES})


def mask(view, rule):
    legal = view["legal"]
    if rule == "intake":
        fresh = {agency for agency, _, depth in view["queue"] if depth == 0}
        return [a for a in legal if a in fresh] or legal
    return legal


def key(view, visibility):
    if visibility == "clock":
        return (view["step"],)
    return (view["step"], tuple(view["legal"]), tuple(map(tuple, view["queue"])),
            tuple(view["metrics"][k] for k in FEATURES))


def fit(paths, weights, visibility="queue", rule="open"):
    # One sample per distinct prefix. Do not overweight choices with many continuations.
    levels = defaultdict(dict)
    for path in paths:
        prefix = ()
        for before, action, after in zip(path["views"], path["targets"], path["views"][1:]):
            if action not in mask(before, rule):
                break
            prefix += (action,)
            levels[before["step"]][prefix] = (before, action, after)
    q = {}
    for step in sorted(levels, reverse=True):
        samples = defaultdict(list)
        for before, action, after in levels[step].values():
            future = max((q[key(after, visibility), a] for a in mask(after, rule)), default=0)
            gain = reward(after["metrics"], weights) - reward(before["metrics"], weights)
            samples[key(before, visibility), action].append(gain + future)
        for pair, values in samples.items():
            q[pair] = Fraction(sum(values), len(values))
    return q


def greedy(q, view, visibility, rule):
    return max(mask(view, rule), key=lambda a: q.get((key(view, visibility), a), 0))


def table(q):
    return [[state, action, v.numerator, v.denominator] for (state, action), v in sorted(q.items())]
