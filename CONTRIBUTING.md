# Verification and recovery

Build the selected engine CLI in Release first. Build the lab as described in README. Set LAB_ROOT to the trusted full checkout and LAB_BUILD to the reviewed local receipt digest. Run from this root.

~~~sh
python -B -m unittest discover -s tests -v
dotnet build tests/Control.csproj -c Release -p:EngineRoot=ENGINE
dotnet tests/bin/Release/net10.0/Control.dll ENGINE ENGINE_SOURCE_SHA256 ARTIFACT_PATH
~~~

The last command takes the receipt's engine field and the private reference closure file. In a separate bounded job it runs direct institutional discovery with the reviewed 4202 recipe and compares the entire final snapshot. This test never approves a report. The integration suite creates a disposable lock against the reviewed checkout. Only disposable inputs are modified.

For recovery preserve exact source, binary and input bytes, build receipt, reviewed identity, study and result digest. Restore to a new private copy, recheck all hashes and rerun verification before use. If a rebuilt environment differs, retain the original installation and run a separately named comparison. Deselecting the lab requires no engine changes.

Maintain independent semantic versions. Increment major for incompatible SDK or wire changes, minor for additive capabilities and patch for fixes. Include regression coverage, resource impact, contract matrix and provenance with a proposed change. Keep technical issues private. MIT covers original contributions under that grant. Third-party inputs retain their terms. Before any future hosting, obtain explicit authorization, confirm the owner, license, private reporting channel, branch protections and read-only CI, then separately review the proposed remote and tracked inventory. No credential sharing, automatic upload or inherited publishing rights.
