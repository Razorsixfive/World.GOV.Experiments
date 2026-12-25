"""Disposable installation only. python -B tests/browser_workbench.py BROWSER"""
import os
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workbench.__main__ import Server, Selection, Jobs, exclusive, inspect_engine

if __name__ == "__main__":
    with exclusive(os.environ["LAB_BUILD"]):
        selection = Selection(os.environ["LAB_BUILD"], Path(os.environ["LAB_ROOT"]), "reference")
        identity = os.environ["LAB_IDENTITY"]
        actions, engine = inspect_engine(selection, identity)
        jobs = Jobs(selection, identity, actions)
        try:
            with Server(jobs, engine) as server:
                thread = threading.Thread(target=server.serve_forever)
                thread.start()
                try:
                    subprocess.run(["node", "tests/browser.mjs", sys.argv[1]], check=True, timeout=145,
                                   env=dict(os.environ, LAB_URL=f"http://{server.host}/#{server.token}"))
                finally:
                    server.shutdown()
                    thread.join()
        finally:
            jobs.close()
