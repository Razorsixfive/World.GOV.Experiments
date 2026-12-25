import os
import shutil
from contextlib import contextmanager
from contextvars import ContextVar
import struct
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

from .pins import ROOT, BIN, decode, encode, installation, require

# Per-caller observer. Keep supervision out of the protocol and recorded bytes.
observer = ContextVar("laboratory_observer", default=None)


@dataclass(frozen=True)
class Selection:
    build: str
    root: Path
    profile: str
    plan: Path | None = None
    lock: Path | None = None
    source: Path | None = None
    descriptor: Path | None = None

    def arguments(self):
        require(self.profile in {"reference", "development", "production"})
        require((self.plan is None) == (self.lock is None))
        require((self.source is None) == (self.descriptor is None))
        args = [str(self.root.resolve(strict=True))]
        if self.plan is None:
            require(self.profile == "reference" and self.source is None)
        else:
            args.append(self.profile)
            args.extend(str(p.resolve(strict=True)) for p in
                        (self.plan, self.lock, self.source, self.descriptor) if p is not None)
        return args


def exact(stream, n):
    data = stream.read(n)
    if len(data) != n:
        raise EOFError("Incomplete laboratory frame")
    return data


def response(stream, seq):
    body = bytearray()
    for _ in range(65):
        size, = struct.unpack(">I", exact(stream, 4))
        require(5 < size <= 65536 and len(body) + size - 5 <= 4 << 20)
        received, final = struct.unpack(">IB", exact(stream, 5))
        require(received == seq and final in (0, 1) and (final or size == 65536))
        body.extend(exact(stream, size - 5))
        if final:
            return decode(body)
    raise ValueError("Too many frames")


@contextmanager
def worker_slot(selection):
    local = ROOT / ".local"
    require(local.resolve() == local)
    for root in (selection.root, selection.source):
        if root:
            path = root.resolve(strict=True)
            require(not local.is_relative_to(path) and not path.is_relative_to(local))
    guard = local / "worker.lock"
    with guard.open("xb"):
        pass
    try:
        yield
    finally:
        guard.unlink()


class Environment:
    """One trusted, private, serial session. Always use as a context manager."""

    def __init__(self, selection, seconds=90):
        require(type(seconds) is int and 1 <= seconds <= 600)
        self.selection = selection
        self.seconds = seconds
        self.seq = 0
        self.observation = None
        self.worker = None
        self.finished = False
        self.guard = threading.Lock()

    def __enter__(self):
        require(self.worker is None)
        self.slot = worker_slot(self.selection)
        self.slot.__enter__()
        try:
            return self._start()
        except BaseException:
            self.slot.__exit__(None, None, None)
            raise

    def _start(self):
        self.build = installation(self.selection.build)
        host = shutil.which("dotnet")
        require(host and Path(host).is_absolute())
        env = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP", "LD_LIBRARY_PATH")
               if k in os.environ}
        env.update(DOTNET_PROCESSOR_COUNT="2", DOTNET_GCHeapHardLimit="40000000",
                   DOTNET_EnableDiagnostics="0", DOTNET_CLI_TELEMETRY_OPTOUT="1")
        self.worker = subprocess.Popen([host, str(BIN / "Lab.dll"), *self.selection.arguments()],
                                       cwd=BIN, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL)
        self.timer = threading.Timer(self.seconds, self.cancel)
        try:
            self.timer.start()
            self.metadata = self._call("discover")
            self.capabilities = self.metadata["Capabilities"]
            identity = self.capabilities["Identity"]
            require(self.metadata["Protocol"] == 1 and identity["Profile"] == self.selection.profile
                    and all(identity[k + "Version"] == 1 for k in ("Environment", "Observation", "Action")))
            self.observation_space = tuple(self.capabilities["ObservationFields"])
            return self
        except BaseException:
            self._stop()
            raise

    def cancel(self):
        if self.worker and self.worker.poll() is None:
            self.worker.kill()

    def _stop(self):
        self.timer.cancel()
        self.cancel()
        self.worker.wait(timeout=5)
        self.worker.stdin.close()
        self.worker.stdout.close()

    def finish(self):
        if not self.finished:
            require(self._call("close") is True and self.worker.wait(timeout=5) == 0)
            require(not self.worker.stdout.read(1))
            self.finished = True

    def __exit__(self, exc, *_):
        try:
            if exc is None:
                self.finish()
        finally:
            try:
                self._stop()
            finally:
                self.slot.__exit__(None, None, None)

    def _call(self, *args):
        with self.guard:
            try:
                report = observer.get()
                if report:
                    report(self, args[0], None)
                data = encode([1, self.seq, *args])
                require(len(data) <= 65536)
                self.worker.stdin.write(struct.pack(">I", len(data)) + data)
                self.worker.stdin.flush()
                result = response(self.worker.stdout, self.seq)
                self.seq += 1
                if report:
                    report(self, args[0], result)
                return result
            except BaseException:
                self.cancel()
                raise

    @property
    def action_space(self):
        return tuple(self.observation["AvailableActions"])

    @property
    def metrics(self):
        return self.observation["Metrics"]

    def reset(self, seed, steps):
        self.observation = self._call("reset", seed, steps)
        return self.observation

    def step(self, action):
        require(set(action) == {"BeforeSha256", "Kind", "Target"})
        self.observation = self._call("step", action["BeforeSha256"], action["Kind"], action["Target"])
        return self.observation

    def trace(self):
        snapshot = self._call("trace")
        require(snapshot["Observation"] == self.observation)
        return snapshot

    def replay(self, seed, steps, actions):
        """Reconstruct recorded legal choices without invoking any policy."""
        require(type(actions) is list and len(actions) <= steps <= 256)
        self.reset(seed, steps)
        for action in actions:
            self.step(action)
        return self.trace()
