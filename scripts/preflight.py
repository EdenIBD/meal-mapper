#!/usr/bin/env python3
"""Run FoodGraph release gates in a fixed, fail-fast order."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from foodgraph.config import Settings


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--settings-root",
        type=Path,
        default=ROOT,
        help="directory containing the local .env used for Neo4j",
    )
    parser.add_argument(
        "--include-notebook",
        action="store_true",
        help="also execute the notebook in deterministic offline mode",
    )
    parser.add_argument(
        "--include-live-evaluation",
        action="store_true",
        help="also run the non-deterministic live LLM/embedding benchmark",
    )
    return parser.parse_args()


def run(label: str, command: list[str], *, env: dict[str, str]) -> None:
    print(f"\n[{label}] {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def main() -> int:
    args = parse_args()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    settings = Settings.from_env(args.settings_root)
    env.update(
        {
            "NEO4J_URI": settings.neo4j_uri,
            "NEO4J_USER": settings.neo4j_user,
            "NEO4J_PASSWORD": settings.neo4j_password,
            "NEO4J_DATABASE": settings.database,
            "EMBEDDING_MODEL": settings.embedding_model,
        }
    )
    if settings.llm_endpoint:
        env["LLM_ENDPOINT"] = settings.llm_endpoint
    if settings.llm_api_key:
        env["LLM_API_KEY"] = settings.llm_api_key
    if settings.llm_model:
        env["LLM_MODEL"] = settings.llm_model

    gates = [
        ("fixture", [sys.executable, "scripts/validate_fixture.py"]),
        ("artifacts", [sys.executable, "scripts/validate_artifacts.py"]),
        (
            "unit-tests",
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        ),
        ("frontend-node", ["node", "--version"]),
        ("frontend-typecheck", ["npm", "--prefix", "frontend", "run", "typecheck"]),
        ("frontend-build", ["npm", "--prefix", "frontend", "run", "build"]),
        ("neo4j-smoke", [sys.executable, "scripts/smoke_test.py"]),
    ]

    # Settings.from_env reads a root-local .env. The caller may instead export
    # variables, which is useful for clean worktrees that intentionally have no .env.
    for label, command in gates:
        if label == "neo4j-smoke" and args.settings_root != ROOT:
            command.extend(["--settings-root", str(args.settings_root)])
        run(label, command, env=env)

    if args.include_live_evaluation:
        with tempfile.TemporaryDirectory(prefix="foodgraph-eval-") as temp_dir:
            temp = Path(temp_dir)
            run(
                "live-competition-evaluation",
                [
                    sys.executable,
                    "scripts/run_competition_evaluation.py",
                    "--settings-root",
                    str(args.settings_root),
                    "--json-output",
                    str(temp / "results.json"),
                    "--markdown-output",
                    str(temp / "report.md"),
                ],
                env=env,
            )

    if args.include_notebook:
        env["FOODGRAPH_OFFLINE"] = "1"
        with tempfile.TemporaryDirectory(prefix="foodgraph-notebook-") as temp_dir:
            run(
                "offline-notebook",
                [
                    sys.executable,
                    "-m",
                    "jupyter",
                    "nbconvert",
                    "--to",
                    "notebook",
                    "--execute",
                    "notebooks/foodgraph_demo.ipynb",
                    "--ExecutePreprocessor.kernel_name=environment",
                    "--ExecutePreprocessor.timeout=300",
                    "--output",
                    str(Path(temp_dir) / "executed.ipynb"),
                ],
                env=env,
            )

    print("\nFoodGraph preflight: all requested gates passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
