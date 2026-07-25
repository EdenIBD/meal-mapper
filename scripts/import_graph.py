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
    expected_recipe_counts,
    import_graph,
    import_recipe_graph,
    manifest_count_mismatches,
    open_driver,
    verify_runtime,
    wait_for_lexical_index,
    wait_for_vector_index,
)
from foodgraph.recipes import RecipeValidationError, load_recipe_bundle
from foodgraph.ingredient_taxonomy import (
    IngredientTaxonomyError,
    import_ingredient_taxonomy_extensions,
    load_ingredient_taxonomy_bundle,
)
from foodgraph.recipe_network import (
    RecipeNetworkValidationError,
    import_external_recipe_network,
    load_recipe_network_bundle,
    project_external_recipe_export,
)
from foodgraph.usda_pantry import (
    import_usda_pantry,
    load_usda_pantry_bundle,
    usda_pantry_graph_counts,
)


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        settings = Settings.from_env(ROOT)
        products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
        recipes, recipe_manifest = load_recipe_bundle(
            ROOT / "data/recipes",
            products=products,
            product_fixture_sha256=str(manifest["fixture"]["sha256"]),
        )
        external_export, external_manifest = load_recipe_network_bundle(
            ROOT / "data/recipe_network"
        )
        taxonomy_artifact, taxonomy_manifest = load_ingredient_taxonomy_bundle(
            ROOT / "data/ingredient_taxonomy",
            recipe_snapshot_sha256=str(external_manifest["artifact"]["sha256"]),
            product_fixture_sha256=str(manifest["fixture"]["sha256"]),
        )
        usda_rows, usda_manifest = load_usda_pantry_bundle(ROOT / "data/usda_pantry")
        external_projection = project_external_recipe_export(
            external_export,
            foodgraph_ingredient_tags=sorted(
                {
                    str(tag)
                    for product in products
                    for tag in product["ingredients_tags"]
                }
            ),
            snapshot_sha256=str(external_manifest["artifact"]["sha256"]),
            taxonomy_extension_entries=taxonomy_artifact["entries"],
            taxonomy_snapshot_sha256=str(taxonomy_manifest["artifact"]["sha256"]),
        )
        with open_driver(settings) as driver:
            runtime = verify_runtime(driver, settings.database)
            apply_schema(driver, settings.database)
            index = wait_for_vector_index(driver, settings.database)
            counts = import_graph(
                driver, settings.database, products, manifest, batch_size=50
            )
            lexical_index = wait_for_lexical_index(driver, settings.database)
            recipe_counts = import_recipe_graph(
                driver,
                settings.database,
                recipes,
                recipe_manifest,
            )
            import_ingredient_taxonomy_extensions(
                driver,
                database=settings.database,
                artifact=taxonomy_artifact,
            )
            external_counts = import_external_recipe_network(
                driver,
                settings.database,
                external_projection,
            )
            usda_counts = import_usda_pantry(
                driver, settings.database, usda_rows, usda_manifest
            )
            usda_graph_counts = usda_pantry_graph_counts(driver, settings.database)
        mismatches = count_mismatches(counts, expected_counts(products))
        mismatches.extend(manifest_count_mismatches(counts, manifest))
        if mismatches:
            raise GraphError("graph count mismatch: " + "; ".join(mismatches))
        recipe_mismatches = count_mismatches(
            recipe_counts,
            expected_recipe_counts(recipes),
        )
        if recipe_mismatches:
            raise GraphError(
                "recipe graph count mismatch: " + "; ".join(recipe_mismatches)
            )
        if (
            usda_graph_counts["sources"] != 1
            or usda_graph_counts["ingredients"] != usda_counts["resolved"]
            or usda_graph_counts["concept_links"] != usda_counts["resolved"]
        ):
            raise GraphError("USDA pantry graph count mismatch")
        print(
            "FoodGraph import OK: "
            f"database={settings.database} "
            f"neo4j={runtime['version']} "
            f"fixture_sha256={manifest['fixture']['sha256']} "
            f"products={counts['nodes']['Product']} "
            f"facts={counts['nodes']['Fact']} "
            f"recipes={recipe_counts['nodes']['Recipe']} "
            f"external_recipes={external_counts['recipes']} "
            f"bridge_links={external_counts['semantic_links']} "
            f"usda_resolved={usda_counts['resolved']} "
            f"lexical_index={lexical_index['state']} "
            f"vector_index={index['state']}"
        )
        return 0
    except (
        ConfigError,
        DataValidationError,
        RecipeValidationError,
        RecipeNetworkValidationError,
        IngredientTaxonomyError,
        GraphError,
    ) as error:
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
