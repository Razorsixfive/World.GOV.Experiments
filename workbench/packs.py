"""Local review copies only. Never edit research/ or invoke a release."""
import re
import subprocess

from project_research import PREVIEW
from worldgov_lab.pins import ROOT, decode, digest, encode, read, require
from worldgov_lab.study import commit
from .studies import METRICS, LIMITS, base

LICENSE = "2babd5683442d3532de8e0afb8a4e635c7c76c5c7fbcc3e9921a1af2c9ae1cbd"


def committed_source():
    # Trusted local checkout only, at startup. No browser-controlled Git input.
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, timeout=5)
    try:
        rev = git("rev-parse", "HEAD").decode().strip()
        require(re.fullmatch("[a-f0-9]{40}", rev))
        files = [*ROOT.glob("*_lab/*.py"), *ROOT.glob("workbench/*.py"), *ROOT.glob("bridge/*.cs"),
                 ROOT / "experiments/dispatch.json", ROOT / "bridge/Lab.csproj", ROOT / "LICENSE"]
        for path in files:
            if git("cat-file", "blob", rev + ":" + path.relative_to(ROOT).as_posix()) != (
                    read(path, 1 << 20).replace(b"\r\n", b"\n")):
                return None
        return rev
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def history():
    data = read(ROOT / "research/council-1.0.0.json", 65536)
    require(digest(data) == PREVIEW)
    return decode(data)


def inventory():
    manifest = decode(read(ROOT / "research/manifest.json", 16384))
    require(set(manifest) == {"format","packs"} and manifest["format"] == 1 and len(manifest["packs"]) < 16)
    for entry in manifest["packs"]:
        require(re.fullmatch("[a-z][a-z0-9-]{0,47}", entry["id"]) and
                re.fullmatch(r"(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}", entry["version"]))
        require(all(entry[k] is True for k in ("publicDisclosure","methodsReviewed","replayVerified","rightsCleared")))
        require(entry["contract"] in ("research-v1","comparison-v1"))
        stem = entry["id"] + "-" + entry["version"]
        public = ROOT / "research"
        evidence = public / (stem + ".md")
        if entry["contract"] == "research-v1":
            require(stem == "council-1.0.0" and entry["sha256"] == PREVIEW)
            evidence = ROOT / "RESEARCH.md"
        else:
            require(entry["id"] != "council")
        raw = read(public / (stem + ".json"), 65536)
        require(digest(raw) == entry["sha256"] and len(raw) == entry["bytes"]
                and digest(read(evidence, 32768)) == entry["evidenceSha256"])
    return manifest


def prepare(detail, review):
    e = detail["evidence"]
    plan = e["plan"]
    require(detail["checks"] == {"verify": True, "replay": True} and detail["compatible"])
    require(type(review) is bool)
    manifest = inventory()
    ids = {p["id"] for p in manifest["packs"]}
    require(len(ids) == len(manifest["packs"]) and
            digest(read(ROOT / "LICENSE", 4096).replace(b"\r\n", b"\n")) == LICENSE)
    d = base(plan)
    name = "paired-" + digest(encode(e))[:24]
    require(name not in ids)
    stem = name + "-1.0.0"
    metrics = list(detail["comparisons"])
    trials = []
    for t in detail["trials"]:
        require(0 <= t["seed"] < 2**31)
        trials.append(dict(trial=f"{t['arm']}-{t['seed']}", environment="reference",
                           algorithm=t["arm"], seed=t["seed"], outcome=t["stop"],
                           values=[t["metrics"][m] for m in metrics]))
    projection = dict(id=name, version="1.0.0", title="Laboratory · " + d["id"],
                      description=plan["question"] + " " + plan["hypothesis"],
                      category="Fictional government", attribution="World.GOV.Experiments contributors (MIT)",
                      method=f"Primary {plan['metric']} against {plan['baseline']}. Matched by seed where applicable. "
                             "All arms retained. Exact checks and action replay are local only.",
                      configuration=f"Reference, {d['steps']} steps. Training seed {d.get('train','none')}. "
                                    f"Repeats {plan['repeats']} counted once. See evidence for plan.",
                      inputsSha256=digest(encode(plan)), environmentSha256=e["identity"], sourceCommit=e["revision"],
                      reproduction="Import evidence plan into the pinned Workbench. Run, verify and replay.",
                      limitations=LIMITS, metrics=[dict(name=k, unit=METRICS[k]) for k in metrics], trials=trials)
    note = ("# Local comparison " + stem + "\n\n" + LIMITS + "\n\n"
            "Rebuild using the engine revision and SDK receipt below. Discover the reference identity. "
            "Import the plan and repeat execution, verification and recorded-action replay. "
            "No independent reproduction claimed.\n\n    " + encode(e).decode() +
            "\n\n    " + encode(detail["metadata"].get("engine", detail["metadata"])["build"]).decode() + "\n")
    raw = encode(projection)
    require(len(raw) <= 65536 and len(note.encode()) <= 32768)
    files = {stem + ".json": raw.decode(), stem + ".md": note}
    if not e["revision"]:
        require(not review)
        return dict(status="Draft · study source not committed", files=files)
    if not review:
        return dict(status="Draft · review required", files=files)
    require(re.fullmatch("[a-f0-9]{40}", e["revision"]) and int(e["revision"], 16))
    manifest["packs"].append(dict(id=name, version="1.0.0", contract="comparison-v1",
                                  bytes=len(raw), sha256=digest(raw), evidenceSha256=digest(note.encode()),
                                  rightsCleared=True, publicDisclosure=True, methodsReviewed=True,
                                  replayVerified=True))
    require(len(encode(manifest)) <= 16384)
    files["manifest.json"] = encode(manifest).decode()
    return dict(status="Publication candidate · trusted inventory validation pending", files=files)


def stage(jobs, key, review):
    detail = jobs.detail(key)
    require(detail["evidence"]["code"] == jobs.code)
    folder = jobs.home / key
    if review:
        # A reviewed request must refer to the current, already staged bytes.
        prior = staged(jobs, key)
        require(prior == prepare(detail, False))
    pack = prepare(detail, review)
    pin = commit(folder, encode(pack))
    with jobs.lock:
        jobs.update(jobs.jobs[key], pack=pin, preparation=pack["status"])
    return pack


def staged(jobs, key):
    with jobs.lock:
        pin = jobs.jobs[key]["pack"]
    require(re.fullmatch("[a-f0-9]{64}", pin))
    raw = read(jobs.home / key / (pin + ".json"), 256 << 10)
    require(digest(raw) == pin)
    return decode(raw)
