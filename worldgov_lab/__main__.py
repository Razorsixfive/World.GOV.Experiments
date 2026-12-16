import argparse
from pathlib import Path

from .pins import digest, encode, require
from .session import Environment, Selection
from .study import execute


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=["discover", "run", "verify"])
    parser.add_argument("--build", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--profile", required=True)
    for name in ("plan", "lock", "source", "descriptor", "definition"):
        parser.add_argument("--" + name, type=Path)
    for name in ("identity", "storage", "artifact"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    selection = Selection(args.build, args.root, args.profile, args.plan, args.lock, args.source, args.descriptor)
    require((args.artifact is not None) == (args.mode == "verify"))
    if args.mode == "discover":
        with Environment(selection) as env:
            print(encode(env.metadata).decode())
            print(digest(encode(env.capabilities["Identity"])))
    else:
        require(args.identity and args.storage and args.definition)
        print(execute(selection, args.identity, args.definition, args.storage, args.artifact))


if __name__ == "__main__":
    main()
