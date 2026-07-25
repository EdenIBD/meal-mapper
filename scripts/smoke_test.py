#!/usr/bin/env python3
"""Read-only schema, count, index, and provenance smoke verification."""

from __future__ import annotations

import argparse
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
    expected_recipe_counts,
    graph_counts,
    manifest_count_mismatches,
    open_driver,
    recipe_graph_counts,
    schema_status,
    validate_runtime_info,
    vector_dimensions,
    verify_runtime,
)
from foodgraph.recipes import RecipeValidationError, load_recipe_bundle
from foodgraph.ingredient_taxonomy import (
    IngredientTaxonomyError,
    ingredient_taxonomy_graph_counts,
    load_ingredient_taxonomy_bundle,
)
from foodgraph.recipe_network import (
    RecipeNetworkValidationError,
    expected_recipe_network_counts,
    load_recipe_network_bundle,
    project_external_recipe_export,
    recipe_network_graph_counts,
)
from foodgraph.usda_pantry import USDAPantryError, load_usda_pantry_bundle, usda_pantry_graph_counts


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
    "recipe_id",
    "recipe_step_id",
    "ingredient_slot_id",
    "recipe_studio_metadata_id",
    "recipe_network_source_id",
    "external_recipe_id",
    "external_recipe_version_id",
    "ingredient_concept_id",
    "ingredient_taxon_tag",
    "ingredient_taxonomy_snapshot_id",
    "usda_pantry_source_id",
    "usda_ingredient_id",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--settings-root",
        type=Path,
        default=ROOT,
        help="directory containing the local .env (default: repository root)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        settings = Settings.from_env(args.settings_root)
        products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
        recipes, _recipe_manifest = load_recipe_bundle(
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
        usda_rows, _usda_manifest = load_usda_pantry_bundle(ROOT / "data/usda_pantry")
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
            status = schema_status(driver, settings.database)
            missing = REQUIRED_CONSTRAINTS - status["constraints"]
            if missing:
                raise GraphError("missing constraints: " + ", ".join(sorted(missing)))
            vector = status["vector_index"]
            if vector is None or vector.get("state") != "ONLINE":
                raise GraphError("product_embedding vector index is not ONLINE")
            if vector_dimensions(vector) != VECTOR_DIMENSIONS:
                raise GraphError(f"vector index dimension is not {VECTOR_DIMENSIONS}")
            lexical = status["lexical_index"]
            if lexical is None or lexical.get("state") != "ONLINE":
                raise GraphError("product_lexical full-text index is not ONLINE")
            counts = graph_counts(driver, settings.database)
            mismatches = count_mismatches(counts, expected_counts(products))
            mismatches.extend(manifest_count_mismatches(counts, manifest))
            if mismatches:
                raise GraphError("graph count mismatch: " + "; ".join(mismatches))
            recipe_counts = recipe_graph_counts(driver, settings.database)
            recipe_mismatches = count_mismatches(
                recipe_counts,
                expected_recipe_counts(recipes),
            )
            if recipe_mismatches:
                raise GraphError(
                    "recipe graph count mismatch: " + "; ".join(recipe_mismatches)
                )
            external_counts = recipe_network_graph_counts(
                driver, settings.database
            )
            taxonomy_counts = ingredient_taxonomy_graph_counts(
                driver, settings.database
            )
            external_mismatches = count_mismatches(
                external_counts,
                expected_recipe_network_counts(external_projection),
            )
            if external_counts["snapshot_sha256"] != external_manifest["artifact"]["sha256"]:
                external_mismatches.append("snapshot_sha256 mismatch")
            if external_mismatches:
                raise GraphError(
                    "Wikibooks graph count mismatch: "
                    + "; ".join(external_mismatches)
                )
            expected_taxonomy_counts = {
                "taxons": len(taxonomy_artifact["entries"]),
                "parent_edges": sum(
                    len(entry["parents"]) for entry in taxonomy_artifact["entries"]
                ),
                "snapshot_sha256": taxonomy_manifest["artifact"]["sha256"],
                "invalid_taxons": 0,
                "unscoped_extension_taxons": 0,
                "invalid_extension_links": 0,
                "product_to_taxon": 0,
                "contains_taxon": 0,
                "extension_facts": 0,
            }
            if taxonomy_counts != expected_taxonomy_counts:
                raise GraphError("ingredient taxonomy extension graph mismatch")
            usda_counts = usda_pantry_graph_counts(driver, settings.database)
            expected_usda = sum(row.get("status") == "resolved" for row in usda_rows)
            if (
                usda_counts["sources"] != 1
                or usda_counts["ingredients"] != expected_usda
                or usda_counts["concept_links"] != expected_usda
            ):
                raise GraphError("USDA pantry graph count mismatch")
            audit = audit_one_declared_allergen(driver, settings.database, products)
        validate_runtime_info(runtime["version"], runtime["edition"])
        print(
            "FoodGraph smoke OK: "
            f"database={settings.database} "
            f"fixture_sha256={manifest['fixture']['sha256']} "
            f"products={counts['nodes']['Product']} "
            f"facts={counts['nodes']['Fact']} "
            f"recipes={recipe_counts['nodes']['Recipe']} "
            f"external_recipes={external_counts['nodes']['ExternalRecipe']} "
            f"bridge_links={external_counts['relationships']['MATCHES_FOODGRAPH_INGREDIENT']} "
            f"extension_links={external_counts['relationships']['MATCHES_OFF_TAXON']} "
            f"usda_ingredients={usda_counts['ingredients']} "
            f"audit_code={audit['code']}"
        )
        return 0
    except (
        ConfigError,
        DataValidationError,
        RecipeValidationError,
        RecipeNetworkValidationError,
        IngredientTaxonomyError,
        USDAPantryError,
        GraphError,
    ) as error:
        print(f"FoodGraph smoke failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            f"FoodGraph smoke failed ({type(error).__name__}): {error}", file=sys.stderr
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
