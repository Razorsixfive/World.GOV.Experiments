import argparse
from pathlib import Path
from worldgov_lab.session import Selection
from worldgov_lab.pins import require
from .runner import execute


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=["train", "verify", "replay"])
    for name in ("build", "identity", "storage"):
        parser.add_argument("--" + name, required=True)
    for name in ("root", "definition"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--artifact")
    args = parser.parse_args()
    require((args.artifact is None) == (args.mode == "train"))
    print(execute(Selection(args.build, args.root, "reference"), args.identity, args.definition,
                  args.storage, args.artifact, args.mode == "replay"))


if __name__ == "__main__":
    main()
