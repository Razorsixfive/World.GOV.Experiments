# Fictional dispatch councils · format 3

Use the [setup](README.md), [security rules](SECURITY.md) and [dispatch controls](DISPATCH.md). Work offline in a private, quiescent installation. Review the engine, adapter receipt, local Python sources and input identity independently. Never execute submitted code. No pip step, GPU, external services or checkpoint upload.

## Local reproduction

From this checkout use the reviewed BUILD receipt, absolute ROOT and reference IDENTITY from discovery. Use a fresh storage name. Replace DIGEST with the train result. The exact example requires the LF bytes of experiments/dispatch.json and dispatch_lab/audit.py.

~~~sh
python -B -m council_lab train --build BUILD --root ROOT --identity IDENTITY --definition experiments/council.json --storage council
python -B -m council_lab verify --build BUILD --root ROOT --identity IDENTITY --definition experiments/council.json --storage council --artifact DIGEST
python -B -m council_lab replay --build BUILD --root ROOT --identity IDENTITY --definition experiments/council.json --storage council --artifact DIGEST
~~~

Verify requires byte-identical regeneration, including four model fingerprints. Replay reconstructs every training edge, legal decision, arbitration, return, audit and snapshot without calling a policy or fitting tables. Ballots are replay inputs. Replay alone cannot prove who chose them or whether model digests are correct. Both checks are required. Preserve the original installation for recovery. Never change a pin to make verification pass.

## Who decides

This is a fictional experiment in allocating a shared dispatch slot. The two ordered seats must be distinct enabled IDs discovered by the bridge. The example appoints MOT and DOJ. They can choose a recipient even when neither seat is that recipient. They cannot control agency operations, create messages, alter clocks, change the stopping rule or see audit results. Only .NET runs the intake and dispatches. A trusted local runner supplies each seat the same step, legal order, projected queue, four counters and previous recipients. No plugin API or private communication.

Reuse v2's complete training tree, frozen official and revised Q values, uniform random and first-legal baselines. Official values favor reporting. Revised values favor processing and solving with an extension penalty. Each ballot lists every maximizing recipient in engine order. Seats submit simultaneously. Rotation gives seat one the first decision and alternates. Consent takes the first recipient common to both ballots. With disjoint ballots consent stops deliberation, leaving the engine live. No agency operation or fabricated engine event represents this deadlock.

| Arm | First seat | Second seat | Rule |
|---|---|---|---|
| rotation | Official Q | Revised Q | Rotate |
| consent | Official Q | Revised Q | Consent |
| joint-report | Official Q | Official Q | Consent |
| joint-service | Revised Q | Revised Q | Consent |
| strategic | Official | Revised | Rotate with backward induction |
| adversarial | Official | Negative official | Rotate with backward induction |

For the last two arms, propagate the terminal pair of returns back through each decision prefix. Each chair chooses the successor maximizing its own return given subsequent chairs' choices. Propagate both values from the first tied optimum. The other ballot records preferences over the same continuations. Reject unseen strategic views. These are exact finite games with known transitions. No claim of online multi-agent learning or optimality under other workloads. For each held-out seed compare official return against first, check independently solved and unsupported cases, missed work and costs. Calendar variation alone gives little evidence of generalization.

## Compatible changes

Reproduce the extra-ministry comparison in a fresh private directory outside the checkouts. Copy only schemas, government, countries, geography, locales and civilizational-library.json from the reviewed input. Create government/agencies/MOTEST/agency.json with the following single UTF-8 line.

~~~json
{"schemaVersion":1,"id":"MOTEST","name":"Ministry of Testing","mandate":"Review fictional tests.","motto":"Test twice.","parent":"EXECUTIVE","emblem":"registry","enabled":true,"operationsPerRun":1,"policies":["DK:GOV-002"],"subscriptions":[{"eventType":"case.registered","operation":"documentation.request"}],"reportTemplate":"{decision}"}
~~~

Discover again. Check the additional ID, unchanged content, profile and lock, reviewed routes and new capability hash. Repeat all three commands with independently reviewed new inputs and storage expanded. Refit even if the experienced paths match. Compare definitions, source, versions, seeds, initial views, legal masks and workloads before comparing results. State preconditions bind to the environment, so never transplant actions. A separate local plan can name the newly enabled ID in either seat without Python registration. A seat assignment change is a new treatment.

## Closed data and bounds

The definition accepts only integer version 3, dispatch (SHA-256 of the fixed local v2 plan), and seats (two ordered agency IDs). The v2 plan supplies the seed split, horizon, random seed, weights, deadline and audit pin. The format 3 record in .local/runs/STORAGE/DIGEST.json contains metadata, training, trials and models. Metadata includes both plans, ordered preferences and rules, limits, source inventory of both study packages, host, receipt, runtime, enabled IDs and simulation identity. Training follows format 2. Trials add arm, stop and rounds with ordered ballots, conflict and target. A null target is valid only on failed consent. Models are SHA-256 digests of canonical rational Q tables or sorted prefix/ballot plans. No executable fields. The validator uses canonical reconstruction and exact comparison. Digests do not authenticate results.

Apply [protocol 1](PROTOCOL.md) and all v2 bounds. One job, serial workers, two cores and 2 GiB under external supervision, no GPU, 180 seconds per example command, up to 40 leaves and 64 total trajectories, five per worker plus checked replay, six operations maximum, 128 KiB per model, 10 MiB record, 1 GiB private scratch and seven-day review. A larger tree may require fewer test seeds in a separately reviewed study. Abort with Ctrl+C. Confirm process exit before clearing stale locks. Retain failures separately. Follow [recovery and tests](CONTRIBUTING.md). Nothing here modifies historical, contributor or government state.
