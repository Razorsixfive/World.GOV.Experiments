# World.GOV Laboratory

## Revision 6.24

The [research decision](RESEARCH.md) remains on hold. The original council projection and executable evidence are unchanged. Only the compact file is eligible for separate review. Keep local verification distinct from hosted checks, release authorization and delivery.

## Ecosystem integration · Revision 6.23

[World.GOV](https://github.com/Razorsixfive/World.GOV) owns the .NET runtime, CLI, schemas, MCP, validation and static portal. [World.GOV.Content](https://github.com/Razorsixfive/World.GOV.Content) owns editorial releases and inline historical translations. [World.GOV.Experiments](https://github.com/Razorsixfive/World.GOV.Experiments) owns optional Python studies and compact research candidates. Each versions independently. The engine includes a standalone catalog and requires neither sibling.

Use the setup below with a separate trusted engine, then follow [test and recovery](CONTRIBUTING.md) and [research review](RESEARCH.md). The read-only workflow checks the bounded research-v1 projection with a pinned engine. SDK tests run only on main pushes. Keep private records out of Git and Actions. A new executable identity requires fresh discovery. Restore the original installation for exact replay. Record failed trials as well as successes.

For interface text use only [World.GOV/locales](https://github.com/Razorsixfive/World.GOV/tree/main/locales) and its English keys. Submit proposals privately to the appropriate reviewer under the [contribution guide](CONTRIBUTING.md). Hosting enables neither public intake nor publication. The engine owner must review repository, commit, version, SHA-256, compatibility and rights, then authorize selection and delivery separately. See [release and withdrawal](https://github.com/Razorsixfive/World.GOV/blob/main/docs/ecosystem-release.md). Withdraw this slot alone, rebuild a fresh candidate and verify the prior bundle before any authorized restore. Preserve the other slot and government state.

Training artificial intelligence to discover new forms of government incompetence since 2026.

For Revision 6.20 see [Research pack review](RESEARCH.md). The optional data-only projection is for local review only.

For Revision 6.19 see [Fictional dispatch councils](COUNCIL.md). This private source-only study reuses v2 training, independent evaluation and the original .NET bridge.

For Revision 6.18 use [Dispatch research v2](DISPATCH.md) after the setup and discovery below. It runs from source alongside the unchanged adapter. The v1 instructions and records remain valid.

This private checkout SDK runs a fictional trace on a CPU. Python selects legal actions. World.GOV.Tooling owns every transition and checks replay. There is no learner, reward, credit issuer or publication integration in version 1.0.0.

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

## Revision 6.21 interoperability

The engine can pair the council candidate with a separately locked editorial preview. The experiment still describes its original reference environment. A portal lock cannot relabel a training run. Use the engine guide under docs/development.md, section Ecosystem rehearsal. A reviewed local copy of the compact JSON is sufficient for display. Never copy .local or the learner into a web tree.

For changes repeat discovery, regenerate and replay against the registered installation, then check the projection using [the review guide](RESEARCH.md). Test the additional ministry independently. Reject an incompatible capability, identity or build even if reported scores match. Follow the retention policy and keep original evidence private. No publication or awards are enabled.

## Revision 6.22 review

The optional dispatch study compares reinforcement learning with baseline policies. The council study adds voting and a second registration. Use [the review guide](RESEARCH.md) to check held-out seeds, negative results, provenance and replay. The original engine installation remains part of each study's identity.

For display, select research/council-1.0.0.json explicitly using the engine’s docs/development.md ecosystem rehearsal. Open Laboratory, choose a registration and seed, compare reported and solved cases, then open a policy to step through the recorded decisions. The static viewer cannot train a model, award credits or approve a publication. Withdraw by regenerating a fresh export without the pack.
