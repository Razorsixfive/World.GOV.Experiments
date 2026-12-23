# Verification and recovery

Build the selected engine CLI in Release first. Build the lab as described in README. Set LAB_ROOT to the trusted full checkout and LAB_BUILD to the reviewed local receipt digest. Run from this root.

~~~sh
python -B -m unittest discover -s tests -v
dotnet build tests/Control.csproj -c Release -p:EngineRoot=ENGINE
dotnet tests/bin/Release/net10.0/Control.dll ENGINE ENGINE_SOURCE_SHA256 ARTIFACT_PATH
~~~

The last command takes the receipt's engine field and the private reference closure file. In a separate bounded job it runs direct institutional discovery with the reviewed 4202 recipe and compares the entire final snapshot. This test never approves a report. The integration suite creates a disposable lock against the reviewed checkout. Only disposable inputs are modified.

For recovery preserve exact source, binary and input bytes, build receipt, reviewed identity, study and result digest. Restore to a new private copy, recheck all hashes and rerun verification before use. If a rebuilt environment differs, retain the original installation and run a separately named comparison. Deselecting the lab requires no engine changes.

Maintain independent semantic versions. Increment major for incompatible SDK or wire changes, minor for additive capabilities and patch for fixes. Include regression coverage, resource impact, contract matrix and provenance with a proposed change. Keep technical issues private. MIT covers original contributions under that grant. Third-party inputs retain their terms. Before opening submissions or distributing results, confirm the owner, license, private reporting channel, branch protections and read-only CI. Review the tracked inventory and seek explicit authorization. No credential sharing, automatic upload or inherited publishing rights.

## Publishing compatible projections

Use the trusted engine [manifest schema](https://github.com/Razorsixfive/World.GOV/blob/main/schemas/research-manifest-v1.schema.json) and [comparison contract](https://github.com/Razorsixfive/World.GOV/blob/main/schemas/comparison-v1.schema.json). Add research/ID-VERSION.json and a public reproduction and review note at research/ID-VERSION.md. Use a distinct lowercase ID. Keep drafts and private runs out of the manifest. Include failures, environment and input hashes, configuration, study code commit and limitations. Use null for unsupported dimensions and empty arrays for absent measurements. The original council projection retains its closed contract and evidence.

After checking the actual replay record, attribution, MIT reuse rights, methods and disclosure, list the exact UTF-8 byte length and SHA-256 of the projection, SHA-256 of its evidence and the four review declarations in research/manifest.json. Use Git LF bytes. Never assert independent reproduction without evidence. Validate committed HEAD from a trusted 6.27 engine checkout with `dotnet run --project src/World.GOV.Cli -c Release -- research inventory ../World.GOV.Experiments`. The pinned legacy workflow verifies the original candidate separately. A maintainer change on main expresses publication intent. Remove an entry to withdraw it. No new signature is required.
