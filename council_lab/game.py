"""Pure decisions over projected dispatch observations. No host callbacks."""
from dispatch_lab.policy import fit, key, table
from worldgov_lab.pins import encode, require

# Arbitration, followed by the two seats' fictional preferences.
RULES = {
    "rotation": ("chair", "official", "revised"),
    "consent": ("intersection", "official", "revised"),
    "joint-report": ("intersection", "official", "official"),
    "joint-service": ("intersection", "revised", "revised"),
    "strategic": ("chair", "official", "revised"),
    "adversarial": ("chair", "official", "opposition"),
}
ARMS = ("random", "first", "official", "revised", *RULES)


def best(legal, values):
    high = max(values)
    return [a for a, v in zip(legal, values, strict=True) if v == high]


def resolve(arm, view, ballots):
    legal = view["legal"]
    require(type(ballots) is list and len(ballots) == 2)
    for vote in ballots:
        require(type(vote) is list and vote and vote == [a for a in legal if a in vote])
    common = [a for a in ballots[0] if a in ballots[1]]
    if RULES[arm][0] == "chair":
        target = ballots[(view["step"] - 1) % 2][0]
    else:
        target = common[0] if common else None
    return dict(ballots=ballots, conflict=not common, target=target)


def induction(nodes, utilities):
    """Both seats anticipate the next chair's tie-broken choice."""
    values = dict(utilities)
    plan = {}
    for prefix in sorted(nodes, key=len, reverse=True):
        legal = nodes[prefix]["legal"]
        outcomes = [values[prefix + (a,)] for a in legal]
        votes = [best(legal, [v[i] for v in outcomes]) for i in range(2)]
        chosen = votes[len(prefix) % 2][0]
        values[prefix] = values[prefix + (chosen,)]
        plan[prefix] = votes
    return plan


def train(paths, definition, limit):
    projected = [dict(views=p["views"], targets=p["targets"]) for p in paths]
    q = {k: fit(projected, definition[k]) for k in ("official", "revised")}
    nodes = {}
    for p in projected:
        for i, view in enumerate(p["views"][:-1]):
            prefix = tuple(p["targets"][:i])
            require(nodes.setdefault(prefix, view) == view)
    plans = {}
    for arm in ("strategic", "adversarial"):
        utilities = {tuple(p["targets"]): (p["official"], p["revised"] if arm == "strategic"
                                            else -p["official"]) for p in paths}
        plans[arm] = induction(nodes, utilities)
    models = {k: table(v) for k, v in q.items()}
    models.update({k: sorted(v.items()) for k, v in plans.items()})
    require(all(len(encode(m)) <= limit for m in models.values()))

    def choose(arm, view, prefix):
        if arm in plans:
            require(nodes.get(prefix) == view)
            return plans[arm][prefix]
        legal = view["legal"]

        def ballot(name):
            return best(legal, [q[name].get((key(view, "queue"), a), 0) for a in legal])

        if arm in q:
            return ballot(arm)[0]
        return [ballot(name) for name in RULES[arm][1:]]

    return choose, models
