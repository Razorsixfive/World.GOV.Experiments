# Private protocol 1

Launch the fixed Release Lab.dll with a trusted dotnet host. Operator arguments are root alone, root/profile/plan/lock, or those four plus override root and descriptor. No arguments come from experiment data. Local stdin and stdout only. No plugin loading or persistent session. Stderr goes to the null device. Rejection closes the process with a fixed diagnostic or nonzero exit. Never accept a partial response.

Each frame starts with a big-endian unsigned 32-bit byte count excluding that prefix, maximum 65536. Requests are single UTF-8 JSON arrays, depth at most two, beginning with 1 and a consecutive integer starting at zero. Append exactly one suffix below.

| Suffix | Result |
|---|---|
| "discover" | First request only. Protocol, Runtime and SimulationCapabilities |
| "reset", uint32 seed, step limit | SimulationObservation |
| "step", before SHA-256, kind, target | SimulationObservation after a currently available action |
| "trace" | SimulationSnapshot after independent .NET Replay and full comparison |
| "close" | true, EOF and zero exit |

Responses carry a big-endian 32-bit request number and one final flag byte (0 or 1) inside each length. Concatenate the remaining payloads before UTF-8 decoding. Nonfinal frames must be full. At most 65 frames, 4 MiB total payload, depth 32 and 100000 JSON nodes. The engine retains its stricter 1 MiB snapshot and existing catalog and registry limits. Contract field names, action preconditions and metrics come directly from Core SimulationContracts.cs. Use state hashes for exact comparisons. Never infer legality from an earlier observation. Blocked queues and step limits can truncate. A dispatch interruption needs the separate chaos contract.

## Study and record v1

The executable closed schema is worldgov_lab.study.definition. UTF-8 JSON, 4096 bytes maximum, unique keys. See experiments/closure.json for every required property. ID and storage names use a lowercase ASCII letter followed by up to 62 lowercase letters, digits or hyphens. Supported algorithm ordered-trace-v1 selects a discovered scenario then a zero-based dispatchIndex from each returned list. The only evaluation is exact-engine-replay. Seed is unsigned 32-bit, steps 1–256 and seconds 1–600. No file names, commands, model or expression fields. Missing actions invalidate the run.

Record fields include the complete definition, build receipt, protocol, simulation identity including lock and capabilities, runtime, Python, OS, machine architecture, budget, ordered state hashes and final snapshot including actions and trace. Serialization uses pins.encode. The filename hashes all bytes. Exact re-execution is the validator. Compare original and reported accounting, solved, completed and administrative status separately. No statistical claim follows from a single trace.

## Limits and custody

One exclusive worker marker per checkout, at most ten reset/replay episodes total, 2600 post-discovery requests, two episodes per study. Python kills on wall timeout and waits up to five seconds on cleanup. The bridge sets CPU affinity, limits managed heap through the launcher and samples time and working set every 250 ms. Discovery and replay retain their shorter engine limits. Sampling can overshoot. Enforce hard aggregate quotas and network isolation externally, including Python. No GPU, models, checkpoints, persistent logs or datasets are produced.

Use a private local filesystem with hard links. A complete record of at most 10 MiB becomes visible by exclusive link only after clean worker exit. Existing results must match. The runs area admits at most 1 GiB with headroom for the next record, checks up to 2048 entries and stops on files older than seven days. Only operator-owned test and run directories are supported. Do not mount external trees here. Keep the whole scratch area including builds below 1 GiB and review within seven days. If thresholds are reached stop and inventory the area. Preserve reviewed originals in separately approved private storage. Manually retire only confirmed disposable copies and interrupted temporary files. After confirming no worker survives, remove a stale worker.lock manually. Never purge authored research or use ordinary Git for generated data.
