#!/usr/bin/env python3
"""Import a reviewed external recipe export into local FoodGraph Neo4j."""

from __future__ import annotations

import argparse
from pathlib import Path

from foodgraph.config import Settings
from foodgraph.graph import apply_schema, open_driver, verify_runtime
from foodgraph.data import load_fixture_bundle
from foodgraph.ingredient_taxonomy import (
    import_ingredient_taxonomy_extensions,
    load_ingredient_taxonomy_bundle,
)
from foodgraph.recipe_network import (
    import_external_recipe_network,
    load_recipe_network_bundle,
    project_external_recipe_export,
)


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "directory",
        nargs="?",
        type=Path,
        default=ROOT / "data/recipe_network",
        help="Committed recipe-network directory (default: data/recipe_network)",
    )
    args = parser.parse_args()
    settings = Settings.from_env(ROOT)
    products, product_manifest = load_fixture_bundle(ROOT / "data/fixtures")
    export, manifest = load_recipe_network_bundle(args.directory)
    taxonomy_artifact, taxonomy_manifest = load_ingredient_taxonomy_bundle(
        ROOT / "data/ingredient_taxonomy",
        recipe_snapshot_sha256=str(manifest["artifact"]["sha256"]),
        product_fixture_sha256=str(product_manifest["fixture"]["sha256"]),
    )
    projection = project_external_recipe_export(
        export,
        foodgraph_ingredient_tags=sorted(
            {
                str(tag)
                for product in products
                for tag in product["ingredients_tags"]
            }
        ),
        snapshot_sha256=str(manifest["artifact"]["sha256"]),
        taxonomy_extension_entries=taxonomy_artifact["entries"],
        taxonomy_snapshot_sha256=str(taxonomy_manifest["artifact"]["sha256"]),
    )
    with open_driver(settings) as driver:
        verify_runtime(driver, settings.database)
        apply_schema(driver, settings.database)
        import_ingredient_taxonomy_extensions(
            driver,
            database=settings.database,
            artifact=taxonomy_artifact,
        )
        counts = import_external_recipe_network(driver, settings.database, projection)
    coverage = projection["coverage"]
    print(
        "Recipe network import OK: "
        + " ".join(f"{key}={value}" for key, value in counts.items())
        + f" matched_occurrences={coverage['matched_ingredient_occurrences']}"
        + f"/{coverage['ingredient_occurrences']}"
        + f" taxonomy_extension_occurrences={coverage['taxonomy_extension_occurrences']}"
        + f" vocabulary_resolved={coverage['vocabulary_resolved_occurrences']}"
        + f"/{coverage['ingredient_occurrences']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
