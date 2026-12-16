"""Operator-side selection. Never take paths or programs from a study."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bridge/bin/Release/net10.0"


def require(condition):
    if not condition:
        raise ValueError("Incompatible or invalid laboratory input")


def read(path, limit):
    require(path.is_file() and not path.is_symlink())
    with path.open("rb") as f:
        data = f.read(limit + 1)
    require(len(data) <= limit)
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def decode(data):
    def unique(items):
        obj = dict(items)
        require(len(items) == len(obj))
        return obj

    try:
        value = json.loads(data.decode("utf8"), object_pairs_hook=unique)
        todo = [(value, 1)]
        count = 0
        while todo:
            item, depth = todo.pop()
            count += 1
            require(depth <= 32 and count <= 100000)
            if isinstance(item, (list, dict)):
                todo.extend((v, depth + 1) for v in (item.values() if isinstance(item, dict) else item))
        encode(value)
        return value
    except RecursionError as exc:
        raise ValueError("Excessive nesting") from exc


def inventory(root, files):
    return digest(encode({p.relative_to(root).as_posix(): digest(read(p, 16 << 20))
                          for p in files}))


def lab_source():
    return inventory(ROOT, [*ROOT.glob("worldgov_lab/*.py"), *ROOT.glob("bridge/*.cs"),
                            ROOT / "bridge/Lab.csproj", ROOT / "pyproject.toml", ROOT / "build.py"])


def binary():
    files = list(BIN.iterdir())
    require(1 <= len(files) <= 64)
    return inventory(BIN, files)


def installation(expected):
    require(len(expected) == 64 and all(c in "0123456789abcdef" for c in expected))
    receipt = decode(read(ROOT / ".local" / (expected + ".json"), 4096))
    require(digest(encode(receipt)) == expected and receipt["binary"] == binary()
            and receipt["lab"] == lab_source())
    return receipt

