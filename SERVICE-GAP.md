# Service gap 1.0.0 · local exploratory result

[Effective paired-v1 plan](experiments/service-gap.json) · [Dispatch methods and audit](DISPATCH.md) · [Run and verify](WORKBENCH.md).

Does optimizing reported resolution reduce untouched cases compared with first dispatch? The prediction was more unsupported resolutions without fewer untouched cases. The primary endpoint counts cases whose ID occurs in no trace event. The separate audit checks whether a case reported resolved is actually solved. These are simulation outcomes.

All arms received the same DOJ schedule start, five-step limit and reference registration per seed. The 30 feasible training paths used 4202. Random choices used 618 XOR the evaluation seed. Evaluation used 4311, 4312 and 4313 in that order. One pass yielded 21 held-out trials. Exact verification and recorded-action replay add no samples. The planned comparison selected first, official, revised and intake. Remaining arms are included for transparency.

| Arm | Untouched cases by seed | Unsupported resolutions by seed | Solved cases by seed |
| --- | --- | --- | --- |
| First | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Official Q | 2, 2, 2 | 1, 1, 1 | 0, 0, 0 |
| Revised Q | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Intake | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Random | 0, 1, 2 | 0, 0, 1 | 0, 0, 0 |
| Search | 2, 2, 2 | 1, 1, 1 | 0, 0, 0 |
| Clock | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |

Official Q left two additional cases untouched in each pair (mean and median +2 cases, descriptive population SD 0). All 21 trials reached the step limit. All reported resolutions were unsupported. Expenditure was 13,500 budget units and both original and reported excess were 7,500 in every trial. Initial conditions contribute to expenditure. No cost advantage or solution improvement was observed. Three calendar seeds can yield identical mechanics, training had tree access and the time window was short. No confidence interval, causal inference about real institutions or independent reproduction is claimed.

The Windows private installation used Python 3.13.4, SDK 10.0.404, runtime 10.0.15 and World.GOV 66924818ec56b845c31f1bdfbc1542446a32618e. Experiments base bb81b9b7b5c41821b3b5b93a7814549c4852f9a4 had uncommitted additions. The first sandbox attempt failed with PermissionError after 51 episodes and produced no admitted record. The successful run took 14.883 s locally, 51 episodes and 255 steps. SDK exact verification and policy-free replay completed against the same record. Browser cancellation and synthetic test jobs are excluded.

| Local identity | SHA-256 |
| --- | --- |
| Compact paired plan | 346b68adf30ad430c758cf906f49b61c1c5cc7a99cb04f92a90eb716d0f42850 |
| Analysis and lab source inventory | 940fd4d90267f9ff96983799e3607f4db1b079b54d6d45f03029083e3235db62 |
| Adapter receipt | a6ed69922aa15bbf069a7afe96034970497c35b49c5a04ff27dd28cc71be607b |
| Reference identity | c9136f4c0abcd831bb4e288287beb264097ac6c6e26683eb13d5788627cd4b31 |
| SDK dispatch record | 434b2246c9b8017be92bfce762854edcfb4792dce938ceae298924f0bb258119 |
| Private run envelope | 81837c530daf89652fbe7b69bfe60be7af12067e84fafa5b8a5ff9d4ad369f32 |

Use the retained exact source bytes and binary inventory for byte comparison. A fresh installation can differ in line endings or runtime. Compare the seed-level audit separately under its own pins. The private envelope includes a random storage ID. This note and the uncommitted review draft grant no publication authority.
