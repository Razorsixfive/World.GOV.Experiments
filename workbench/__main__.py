"""Authenticated loopback application. No paths, subprocess arguments or model input on the wire."""
import argparse
import os
import re
import secrets
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from worldgov_lab import pins, session, study
from worldgov_lab.pins import ROOT, decode, encode, read, require
from worldgov_lab.session import Selection
from . import packs, studies
from .jobs import HERE, HOME, Jobs, inspect_engine

ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body=b"", content="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", content + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; object-src 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def valid(self, key, value):
        return self.headers.get_all(key) == [value]

    def do_GET(self):
        if not self.valid("Host", self.server.host) or self.path not in ASSETS:
            return self.send(404)
        name, content = ASSETS[self.path]
        self.send(200, read(HERE / name, 1 << 20), content)

    def do_POST(self):
        s = self.server
        if not (self.valid("Host", s.host) and self.valid("Origin", "http://" + s.host)
                and self.valid("Content-Type", "application/json")
                and self.headers.get_all("X-Lab", []) == [s.token]
                and not self.headers.get("Transfer-Encoding")):
            return self.send(403)
        try:
            n = int(self.headers["Content-Length"])
            require(self.valid("Content-Length", str(n)) and 1 <= n <= 8192)
            raw = self.rfile.read(n)
            require(len(raw) == n)
            value = decode(raw)
            result = self.route(value)
        except (ValueError, KeyError, TypeError, IndexError, OSError, OverflowError):
            return self.send(400, encode("Rejected. Check configuration, evidence, queue and review conditions."))
        self.send(200, encode(result))

    def route(self, value):
        jobs = self.server.jobs
        if self.path == "/state" and value is None:
            return dict(jobs=jobs.list(), engine=self.server.engine, build=jobs.selection.build,
                        identity=jobs.identity, code=jobs.code, revision=jobs.revision,
                        catalog=studies.catalog(), actions=jobs.actions, arms=studies.ARMS,
                        units=studies.METRICS, limitations=studies.LIMITS)
        if self.path == "/history" and value is None:
            return packs.history()
        if self.path == "/validate":
            return studies.validate(value, jobs.actions)
        if self.path == "/run":
            return jobs.submit("run", value)
        require(type(value) is str and value in jobs.jobs)
        if self.path in ("/verify", "/replay"):
            return jobs.submit(self.path[1:], value)
        if self.path == "/cancel":
            return jobs.cancel(value)
        if self.path == "/inspect":
            return jobs.detail(value)
        if self.path == "/pack":
            return packs.staged(jobs, value)
        if self.path in ("/draft", "/candidate"):
            return packs.stage(jobs, value, self.path == "/candidate")
        raise ValueError()


class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = False
    def __init__(self, jobs, engine, port=0):
        self.slots = threading.BoundedSemaphore(8)
        self.jobs, self.engine, self.token = jobs, engine, secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        request.settimeout(5)
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


@contextmanager
def exclusive(build):
    require(re.fullmatch("[0-9a-f]{64}", build))
    require(HOME.resolve() == HOME)
    HOME.mkdir(mode=0o700, exist_ok=True)
    guard = HOME / "instance.lock"
    require(guard.resolve() == guard)
    with guard.open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # The pinned SDK imports its binary and storage locations by value.
        # Bind them once, before discovery or worker creation. Source inventory,
        # recipes and CLI worker locks stay rooted in the real checkout.
        binary = ROOT / ".local/builds" / build
        data = HOME / ".local"
        require(binary.resolve() == binary and data.resolve() == data)
        data.mkdir(mode=0o700, exist_ok=True)
        previous = pins.BIN, session.BIN, study.ROOT, studies.ROOT
        try:
            if binary.exists():
                pins.BIN = session.BIN = binary
            study.ROOT = studies.ROOT = HOME
            yield
        finally:
            pins.BIN, session.BIN, study.ROOT, studies.ROOT = previous


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=os.environ.get("LAB_ROOT"))
    parser.add_argument("--build", default=os.environ.get("LAB_BUILD"))
    parser.add_argument("--identity", default=os.environ.get("LAB_IDENTITY"))
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    saved = HOME / "selection.json"
    if not any((args.root, args.build, args.identity)) and saved.exists():
        require(saved.resolve() == saved)
        config = decode(read(saved, 1024))
        require(set(config) == {"build", "identity"})
        args.root = ROOT.parent / "World.GOV"
        args.build, args.identity = config["build"], config["identity"]
    if not all((args.root, args.build, args.identity)):
        parser.error("Supply reviewed --root, --build and --identity or LAB_ROOT, LAB_BUILD and LAB_IDENTITY")
    selection = Selection(args.build, args.root.resolve(strict=True), "reference")
    with exclusive(args.build):
        jobs = Jobs(selection, args.identity, {}, revision=packs.committed_source())
        try:
            jobs.actions, key = inspect_engine(selection, args.identity)
            with Server(jobs, key, args.port) as http:
                print(f"Private Workbench - open http://{http.host}/#{http.token}", flush=True)
                http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            jobs.close()


if __name__ == "__main__":
    main()
