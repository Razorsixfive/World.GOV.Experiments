"""Run only on reviewed source with trusted build tools."""
import argparse
import subprocess
from pathlib import Path
from worldgov_lab.pins import ROOT, binary, digest, encode, inventory, lab_source, require


def engine_source(root):
    paths = []
    for project in ("World.GOV.Core", "World.GOV.Tooling"):
        for p in (root / "src" / project).rglob("*"):
            if p.suffix in {".cs", ".csproj"} and not {"bin", "obj"}.intersection(p.relative_to(root).parts):
                paths.append(p)
    return inventory(root, paths)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("revision")
    args = parser.parse_args()
    root = args.engine.resolve(strict=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip()
    require(head == args.revision)
    inputs = dict(revision=head, engine=engine_source(root), lab=lab_source())
    subprocess.run(["dotnet", "build", "bridge", "-c", "Release", "--no-incremental",
                    "-p:EngineRoot=" + str(root)], cwd=ROOT, check=True)
    require(inputs["engine"] == engine_source(root) and inputs["lab"] == lab_source())
    receipt = encode(dict(inputs, binary=binary(), candidate=True))
    local = ROOT / ".local"
    local.mkdir(mode=0o700, exist_ok=True)
    require(local.resolve() == local)
    target = local / (digest(receipt) + ".json")
    if not target.exists():
        target.write_bytes(receipt)
    require(target.read_bytes() == receipt)
    print(receipt.decode(), digest(receipt))


if __name__ == "__main__":
    main()

