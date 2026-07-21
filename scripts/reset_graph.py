#!/usr/bin/env python3
"""Explicitly delete only FoodGraph-stamped nodes from local database foodgraph."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from foodgraph.config import ConfigError, DEMO_DATABASE, Settings, require_demo_database
from foodgraph.graph import GraphError, open_driver, reset_demo_graph


ROOT = Path(__file__).resolve().parents[1]


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--database", required=True)
    result.add_argument(
        "--confirm-delete-demo-data",
        action="store_true",
        help="required typed confirmation; only project-stamped local demo nodes are deleted",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if not args.confirm_delete_demo_data:
        print("refusing reset without --confirm-delete-demo-data", file=sys.stderr)
        return 2
    try:
        require_demo_database(args.database)
        settings = Settings.from_env(ROOT)
        if settings.database != args.database:
            raise ConfigError("--database must match NEO4J_DATABASE")
        with open_driver(settings) as driver:
            deleted = reset_demo_graph(driver, settings.database)
        print(f"FoodGraph reset OK: database={DEMO_DATABASE} deleted_nodes={deleted}")
        return 0
    except (ConfigError, GraphError) as error:
        print(f"FoodGraph reset failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            f"FoodGraph reset failed ({type(error).__name__}): {error}", file=sys.stderr
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
