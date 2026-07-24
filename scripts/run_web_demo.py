#!/usr/bin/env python3
"""Run the local FoodGraph API and Evidence Workbench together."""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        default=ROOT / ".env",
        help="Local ignored env file. Values are loaded but never printed.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Disable live model calls and use fixture-bound fallbacks.",
    )
    return parser.parse_args()


def stop(processes: list[subprocess.Popen[str]]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    deadline = time.monotonic() + 4
    for process in processes:
        if process.poll() is None:
            try:
                process.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                process.kill()


def wait_until_ready(
    url: str, process: subprocess.Popen[str], *, timeout: float = 30.0
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"process exited before becoming ready: {url}")
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:  # noqa: S310
                if 200 <= response.status < 300:
                    return
        except (OSError, urllib.error.URLError):
            time.sleep(0.2)
    raise TimeoutError(f"timed out waiting for local service: {url}")


def main() -> int:
    args = parse_args()
    if not args.env_file.is_file():
        raise SystemExit(
            f"Environment file not found: {args.env_file}. Copy .env.example to .env "
            "or pass --env-file PATH."
        )
    if not (FRONTEND / "node_modules").is_dir():
        raise SystemExit(
            "Frontend dependencies missing. Run: cd frontend && npm install"
        )

    load_dotenv(args.env_file, override=False)
    if args.offline:
        os.environ["FOODGRAPH_OFFLINE"] = "1"

    processes: list[subprocess.Popen[str]] = []
    try:
        processes.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "foodgraph.api:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ],
                cwd=ROOT,
                text=True,
            )
        )
        wait_until_ready("http://127.0.0.1:8000/api/meta", processes[0])
        processes.append(
            subprocess.Popen(
                ["npm", "run", "dev"],
                cwd=FRONTEND,
                env={**os.environ, "VITE_DISABLE_REACT_DEVTOOLS": "1"},
                text=True,
            )
        )
        wait_until_ready("http://127.0.0.1:5173", processes[1])
        print("FoodGraph API:       http://127.0.0.1:8000/api/meta")
        print("Evidence Workbench: http://127.0.0.1:5173")
        print("Press Ctrl+C to stop both processes.")

        while all(process.poll() is None for process in processes):
            time.sleep(0.25)
        return next(
            (
                process.returncode or 1
                for process in processes
                if process.poll() is not None
            ),
            1,
        )
    except KeyboardInterrupt:
        return 0
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        stop(processes)


if __name__ == "__main__":
    raise SystemExit(main())
