#!/usr/bin/env python3
"""Validate the committed fixture and idempotently project it into Neo4j."""

from __future__ import annotations

import sys
from pathlib import Path

from foodgraph.config import ConfigError, Settings
from foodgraph.data import DataValidationError, load_fixture_bundle
from foodgraph.graph import (
    GraphError,
    apply_schema,
    count_mismatches,
    expected_counts,
    import_graph,
    manifest_count_mismatches,
    open_driver,
    verify_runtime,
    wait_for_vector_index,
)


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        settings = Settings.from_env(ROOT)
        products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
        with open_driver(settings) as driver:
            runtime = verify_runtime(driver, settings.database)
            apply_schema(driver, settings.database)
            index = wait_for_vector_index(driver, settings.database)
            counts = import_graph(
                driver, settings.database, products, manifest, batch_size=50
            )
        mismatches = count_mismatches(counts, expected_counts(products))
        mismatches.extend(manifest_count_mismatches(counts, manifest))
        if mismatches:
            raise GraphError("graph count mismatch: " + "; ".join(mismatches))
        print(
            "FoodGraph import OK: "
            f"database={settings.database} "
            f"neo4j={runtime['version']} "
            f"fixture_sha256={manifest['fixture']['sha256']} "
            f"products={counts['nodes']['Product']} "
            f"facts={counts['nodes']['Fact']} "
            f"vector_index={index['state']}"
        )
        return 0
    except (ConfigError, DataValidationError, GraphError) as error:
        print(f"FoodGraph import failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # driver errors are concise and contain no credentials
        print(
            f"FoodGraph import failed ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
