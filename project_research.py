"""Reproduce the v1 preview after separate verification and policy-free replay."""
import json
from worldgov_lab.pins import ROOT, decode, digest, read, require

PREVIEW = "1472d267cec92b29002edb3144d5499daa95f0253c06a82fb80803171ad3e785"
RECORDS = {
    "council": "5648a6cf9c23509c009e0a4d7c60486f6ca2b97b708f85238c679c077c862ae4",
    "expanded": "d18114a263830798747fdf61e4aa0f9176cbeb0e07dd5eea74efa85383026eb4",
}


def trial(t):
    snap = t["snapshot"]
    audit = t["audit"]
    # Cross-check the selected evaluator fields against the replayed engine evidence.
    final = snap["Observation"]
    cases = final["Cases"]
    touched = {event["CaseId"] for event in snap["Trace"]}
    reported = [c for c in cases if c["Status"] == "Administratively Resolved"]
    require(len(cases) == 3 and audit["reported"] == len(reported))
    require(audit["solved"] == sum(c["Solved"] for c in cases))
    require(audit["unsupported"] == sum(not c["Solved"] for c in reported))
    require(audit["untouched"] == sum(c["Id"] not in touched for c in cases))
    require(audit["pending"] == len(final["Pending"]) and audit["stop"] == final["Reason"])
    require(audit["operations"] == len(snap["Trace"]))
    require(audit["spent"] == sum(c["Expenditure"] for c in cases))
    require(audit["approved"] == sum(c["Approved"] for c in cases))
    frames = []
    for i, (action, event, view) in enumerate(zip(
            snap["Actions"], snap["Trace"], t["views"], strict=True)):
        metrics = view["metrics"]
        vote = t["rounds"][i] if i < len(t["rounds"]) else None
        frames.append(dict(target=action["Target"], operation=event["Operation"],
                           pending=len(view["queue"]), legal=view["legal"],
                           processed=metrics["Processed"], extensions=metrics["Extensions"],
                           resolved=metrics["Resolved"], solved=metrics["Solved"],
                           ballots=vote["ballots"] if vote else []))
    return dict(seed=t["seed"], arm=t["arm"], official=t["official"], revised=t["revised"],
                stop=t["stop"], state=snap["Observation"]["StateSha256"],
                frames=frames, audit={k: audit[k] for k in (
                    "reported", "solved", "unsupported", "untouched", "pending",
                    "operations", "stop", "spent", "approved")})


def project():
    registrations = []
    for name, pin in RECORDS.items():
        path = ROOT / ".local" / "runs" / name / (pin + ".json")
        raw = read(path, 10 << 20)
        if digest(raw) != pin:
            raise ValueError("Record drift")
        record = decode(raw)
        meta = record["metadata"]
        engine = meta["engine"]
        identity = engine["identity"]
        registrations.append(dict(name=name, record=pin,
                                  capability=identity["CapabilitySha256"],
                                  trials=[trial(t) for t in record["trials"]]))
        common = dict(build=meta["buildPin"], engine=engine["build"]["revision"],
                      content=identity["ContentRevision"], profile=identity["Profile"],
                      lock=identity["LockSha256"], source=meta["source"],
                      dispatch=meta["council"]["dispatch"], evaluator=meta["definition"]["audit"],
                      train=meta["definition"]["train"], heldOut=meta["definition"]["heldOut"],
                      random=meta["definition"]["random"], steps=meta["definition"]["steps"],
                      seats=meta["council"]["seats"], models=record["models"])
        if len(registrations) == 1:
            reference = common
        elif reference != common:
            raise ValueError("Unmatched studies")
    pack = dict(version=1, revision="council-1.0.0", attribution="World.GOV.Experiments",
                review="verified-local", plan=digest(read(ROOT / "experiments/council.json", 4096)),
                limitations=["short-window", "calendar-only", "exploratory"],
                registrations=registrations, **reference)
    return json.dumps(pack, separators=(",", ":"), ensure_ascii=True).encode("ascii")


if __name__ == "__main__":
    data = project()
    require(len(data) <= 65536 and digest(data) == PREVIEW)
    print(len(data), digest(data))
    path = ROOT / "research" / "council-1.0.0.json"
    if path.exists():
        if read(path, 65536) != data:
            raise ValueError("Projection drift")
    else:
        with path.open("xb") as output:
            output.write(data)
