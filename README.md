# World.GOV Laboratory

**Training artificial intelligence to discover new forms of government incompetence since 2026.**

Use the [local Workbench](WORKBENCH.md) to configure and run the studies, compare held-out outcomes and verify private records. After setup run `python -B -m workbench`. The [service-gap study](SERVICE-GAP.md) compares administrative reporting with case coverage.

Can a ministry close a case without solving it? In this fictional administration the answer depends on which counter you read. Python chooses legal actions. The [.NET engine](https://github.com/Razorsixfive/World.GOV) applies them, records the consequences and reconstructs the run. An independent audit compares the reported outcome with service delivered.

| Study | Question | Reproduce it |
| --- | --- | --- |
| Administrative closure | What changes across a fixed sequence of twelve operations? | [Reference trace](experiments/closure.json) and the example below |
| Dispatch | How does a learned policy compare with baseline choices? | [Training and held-out evaluation](DISPATCH.md) |
| Councils | What happens when policies have to vote, and when another ministry joins? | [Two registrations and replay](COUNCIL.md) |

The [council candidate](RESEARCH.md) retains all 60 held-out trials. Six deadlocked. None solved a case. Reported resolutions are a separate measure. The horizon is short, the seeds vary the calendar and the training process had access to the environment tree. These observations describe a particular simulation and cannot establish how real institutions behave.

## Local setup

Read SECURITY.md. Use a private, stationary workspace on Windows x64 or Linux x64 with trusted Git, Python 3.11+ and the .NET 10 SDK on PATH. The verification target is Python 3.13 and SDK 10.0.404 with engine aee7bce9edbe4b245604f6bda99fdc8c3d084ca7 and simulation 1/1/1. No pip step. Use source mode at this repository root. The .NET project inherits the reviewed engine package graph. Configure a local NuGet feed or cached packages for offline builds. Run jobs in a private account without network access or secrets. Limit the whole job externally to two cores, 2 GiB and ten minutes. Use one job at a time.

Choose ENGINE as an absolute reviewed engine checkout, REV as its independently approved full Git SHA and ROOT as a reviewed complete simulation input root. The checkout can serve both roles. Substitute these and the following uppercase arguments before running.

~~~sh
python -B build.py ENGINE REV
python -B -m worldgov_lab discover --build BUILD --root ROOT --profile reference
~~~

Review the build receipt before selecting its last printed digest as BUILD. Retain the receipt under .local, its executable directory and the original source bytes. Every build is labelled candidate. The receipt covers the base revision, Core and Tooling C# and project inputs, lab runtime and build sources and the flat Release binary inventory. Hashes use compact sorted JSON maps from relative paths to raw SHA-256. A changed binary or local SDK requires explicit review and a new build pin. Verify the trusted .NET host separately.

Discovery prints capabilities then the SHA-256 of compact sorted identity JSON. Review the content, profile and three contract versions and save that digest as IDENTITY. Do not pipe a new discovery into an old job. For a locked selection use the same arguments on all three commands, replacing the reference option using one of these forms.

~~~sh
--profile production --plan PLAN --lock LOCK
--profile development --plan PLAN --lock LOCK --source CONTENT --descriptor DESCRIPTOR
~~~

Choose one line. The second selects a separately reviewed data-only override. Retain the original bytes of the catalog, government registrations, plan, descriptor, pack and lock. Follow the engine development guide to prepare a new selection. Discovery never resolves a replacement lock.

~~~sh
python -B -m worldgov_lab run --build BUILD --root ROOT --profile reference --identity IDENTITY --definition experiments/closure.json --storage trial
python -B -m worldgov_lab verify --build BUILD --root ROOT --profile reference --identity IDENTITY --definition experiments/closure.json --storage trial --artifact DIGEST
~~~

Use the run output for DIGEST. The record is .local/runs/trial/DIGEST.json. Expected results include 12 operations and one unresolved case. Verify checks the original digest, definition, every ordered choice, intermediate hashes, complete reconstructed .NET snapshot and exact metadata. Changing machine or runtime can fail this strict check. For an independent action-only comparison, select the reviewed build and identity and call replay as below. Keep any comparison result separate. A trained policy would require additional provenance and numerical tolerances.

~~~python
from pathlib import Path
from worldgov_lab.session import Environment, Selection
from worldgov_lab.pins import digest, encode

with Environment(Selection(build, Path(root), "reference")) as env:
    if digest(encode(env.capabilities["Identity"])) != identity:
        raise ValueError("Selection drift")
    print(env.metadata, env.observation_space)
    obs = env.reset(seed=4202, steps=64)
    first = next(a for a in env.action_space if a["Target"] == "administrative-closure")
    obs = env.step(first)
    while not (obs["Terminated"] or obs["Truncated"]):
        obs = env.step(env.action_space[0])
    print(env.metrics, obs["Reason"], obs["Cases"])
    snapshot = env.trace()
    assert env.replay(4202, 64, snapshot["Actions"]) == snapshot
~~~

One serial caller per environment. Treat returned dictionaries as read-only. Cancel a blocked call from a supervising thread with env.cancel(). Discard a failed session. See [protocol and storage](PROTOCOL.md) and [verification and recovery](CONTRIBUTING.md).

## Changing an experiment

Start from an existing definition. Specify the legal action set, horizon, seed split, baseline and audit criteria before comparing outcomes. Register a changed environment separately. Add direct replay and malformed-input tests using the [verification guide](CONTRIBUTING.md). Preserve failures and record the precise build, inputs and limitations. A new discovery cannot repair a mismatched historical run.

## From a private trial to the Laboratory

The [public viewer](https://razorsixfive.github.io/World.GOV/laboratory) reads a separately selected static projection. For local playback, follow the [ecosystem rehearsal](https://github.com/Razorsixfive/World.GOV/blob/main/docs/development.md#ecosystem-rehearsal) with [council-1.0.0.json](research/council-1.0.0.json). Select a registration and seed, compare reported and solved cases, then step through a policy. Pairing with [editorial history](https://github.com/Razorsixfive/World.GOV.Content) leaves the study identity unchanged.

Keep private runs, learners and training data out of the web tree. The [publication manifest](research/manifest.json) selects replay-verified projections for automatic discovery on main under [ADR 058](https://github.com/Razorsixfive/World.GOV/blob/main/docs/architecture/ADR-058-research.md). Remove an entry to withdraw a study. The historical review status in RESEARCH.md describes the original candidate. Preserve that file as pinned evidence.
