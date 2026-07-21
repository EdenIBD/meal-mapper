#!/usr/bin/env python3
"""Read-only schema, count, index, and provenance smoke verification."""

from __future__ import annotations

import sys
from pathlib import Path

from foodgraph.config import ConfigError, Settings
from foodgraph.data import DataValidationError, load_fixture_bundle
from foodgraph.graph import (
    GraphError,
    VECTOR_DIMENSIONS,
    audit_one_declared_allergen,
    count_mismatches,
    expected_counts,
    graph_counts,
    manifest_count_mismatches,
    open_driver,
    schema_status,
    validate_runtime_info,
    vector_dimensions,
    verify_runtime,
)


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_CONSTRAINTS = {
    "product_code",
    "brand_tag",
    "category_tag",
    "ingredient_tag",
    "allergen_tag",
    "additive_tag",
    "label_tag",
    "fact_id",
    "source_id",
    "agent_id",
    "foodgraph_metadata_id",
}


def main() -> int:
    try:
        settings = Settings.from_env(ROOT)
        products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
        with open_driver(settings) as driver:
            runtime = verify_runtime(driver, settings.database)
            status = schema_status(driver, settings.database)
            missing = REQUIRED_CONSTRAINTS - status["constraints"]
            if missing:
                raise GraphError("missing constraints: " + ", ".join(sorted(missing)))
            vector = status["vector_index"]
            if vector is None or vector.get("state") != "ONLINE":
                raise GraphError("product_embedding vector index is not ONLINE")
            if vector_dimensions(vector) != VECTOR_DIMENSIONS:
                raise GraphError(f"vector index dimension is not {VECTOR_DIMENSIONS}")
            counts = graph_counts(driver, settings.database)
            mismatches = count_mismatches(counts, expected_counts(products))
            mismatches.extend(manifest_count_mismatches(counts, manifest))
            if mismatches:
                raise GraphError("graph count mismatch: " + "; ".join(mismatches))
            audit = audit_one_declared_allergen(driver, settings.database, products)
        validate_runtime_info(runtime["version"], runtime["edition"])
        print(
            "FoodGraph smoke OK: "
            f"database={settings.database} "
            f"fixture_sha256={manifest['fixture']['sha256']} "
            f"products={counts['nodes']['Product']} "
            f"facts={counts['nodes']['Fact']} "
            f"audit_code={audit['code']}"
        )
        return 0
    except (ConfigError, DataValidationError, GraphError) as error:
        print(f"FoodGraph smoke failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            f"FoodGraph smoke failed ({type(error).__name__}): {error}", file=sys.stderr
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
