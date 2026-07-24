from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from foodgraph.recipe_network import (
    RecipeNetworkCatalog,
    RecipeNetworkValidationError,
    import_external_recipe_network,
    load_recipe_network_bundle,
    project_external_recipe_export,
)


def export_fixture() -> dict:
    return {
        "source": {
            "id": "wikibooks-cookbook-en",
            "name": "Wikibooks Cookbook",
            "url": "https://en.wikibooks.org/wiki/Cookbook",
            "license": "CC BY-SA 4.0",
            "retrieved_at": "2026-07-23T00:00:00Z",
        },
        "recipes": [
            {
                "title": "Oat bowl",
                "url": "https://en.wikibooks.org/wiki/Cookbook:Oat_bowl",
                "revision_url": "https://en.wikibooks.org/w/index.php?oldid=11",
                "revision_timestamp": "2026-07-22T00:00:00Z",
                "page_id": 7,
                "revision_id": 11,
                "ingredients": ["Oats", "Milk"],
                "raw_ingredient_lines": [
                    "* 1 cup [[Cookbook:Oats|rolled oats]]",
                    "* 250 ml milk",
                ],
                "raw_wikitext": """{{recipesummary
|Servings = 2
|Time = 15 minutes
}}
== Procedure ==
# Mix the [[Cookbook:Oats|oats]] and milk.
# Rest for five minutes.
""",
                "diet_tags": [{"tag": "vegetarian", "basis": "source-category"}],
            },
            {
                "title": "Oat cup",
                "url": "https://en.wikibooks.org/wiki/Cookbook:Oat_cup",
                "revision_url": "https://en.wikibooks.org/w/index.php?oldid=12",
                "revision_timestamp": "2026-07-22T00:00:00Z",
                "page_id": 8,
                "revision_id": 12,
                "ingredients": ["Oats", "Apple"],
            },
        ],
    }


class RecipeNetworkProjectionTests(unittest.TestCase):
    def test_import_replaces_only_the_project_owned_projection(self) -> None:
        queries: list[tuple[str, dict]] = []

        class Result:
            def consume(self) -> None:
                return None

        class Session:
            def __enter__(self) -> Session:
                return self

            def __exit__(self, *_args: object) -> None:
                return None

            def execute_write(self, callback):
                transaction = type(
                    "Transaction",
                    (),
                    {
                        "run": lambda _self, query, **parameters: (
                            queries.append((query, parameters)) or Result()
                        )
                    },
                )()
                return callback(transaction)

        class Driver:
            def session(self, *, database: str) -> Session:
                self.database = database
                return Session()

        projection = {
            "source": {
                "id": "wikibooks-cookbook-en",
                "project": "foodgraph-recipe-network",
                "imported_at": "2026-07-24T00:00:00Z",
            },
            "ingredients": [],
            "matches": [],
            "recipes": [],
        }
        import_external_recipe_network(Driver(), "foodgraph", projection)

        self.assertIn("DETACH DELETE n", queries[0][0])
        self.assertEqual(
            queries[0][1]["project"],
            "foodgraph-recipe-network",
        )

    def test_import_rejects_any_database_other_than_foodgraph(self) -> None:
        with self.assertRaisesRegex(ValueError, "restricted"):
            import_external_recipe_network(
                object(),
                "neo4j",
                {
                    "source": {
                        "id": "wikibooks-cookbook-en",
                        "project": "foodgraph-recipe-network",
                        "imported_at": "2026-07-24T00:00:00Z",
                    },
                    "ingredients": [],
                    "matches": [],
                    "recipes": [],
                },
            )

    def test_projection_uses_page_identity_and_exact_version_edges(self) -> None:
        projection = project_external_recipe_export(
            export_fixture(),
            foodgraph_ingredient_tags=["en:oat", "en:milk", "en:apple"],
        )
        self.assertEqual(len(projection["recipes"]), 2)
        self.assertEqual(len(projection["ingredients"]), 3)
        self.assertEqual(
            projection["recipes"][0]["id"],
            "external:wikibooks-cookbook-en:7",
        )
        self.assertEqual(
            projection["recipes"][0]["ingredients"][0]["version_id"],
            "external_version:wikibooks-cookbook-en:11",
        )
        self.assertEqual(projection["coverage"]["recipes_with_match"], 2)
        self.assertEqual(projection["coverage"]["matched_ingredient_occurrences"], 4)

    def test_catalog_searches_title_ingredient_and_source_diet(self) -> None:
        products = [
            {"code": "12345678", "ingredients_tags": ["en:oat", "en:apple"]},
            {"code": "87654321", "ingredients_tags": ["en:milk"]},
        ]
        catalog = RecipeNetworkCatalog(
            export_fixture(),
            {
                "artifact": {
                    "sha256": "a" * 64,
                    "recipe_count": 2,
                    "byte_count": 1,
                }
            },
            products,
        )
        result = catalog.search(query="milk", limit=10)
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["recipes"][0]["candidate_product_count"], 2)
        self.assertEqual(
            result["recipes"][0]["retrieval_mode"],
            "hybrid-lexical-semantic-graph",
        )
        self.assertGreater(result["recipes"][0]["hybrid_score"], 0)
        self.assertFalse(result["recipes"][0]["composable"])
        self.assertEqual(catalog.search(diet="vegetarian")["total"], 1)

    def test_catalog_exposes_clean_details_and_attributed_cached_image(self) -> None:
        catalog = RecipeNetworkCatalog(
            export_fixture(),
            {
                "artifact": {
                    "sha256": "a" * 64,
                    "recipe_count": 2,
                    "byte_count": 1,
                }
            },
            [],
            {
                "images": [
                    {
                        "page_id": 7,
                        "path": "/recipe-images/7.jpg",
                        "file_name": "Oat bowl.jpg",
                        "source_url": "https://commons.wikimedia.org/wiki/File:Oat_bowl.jpg",
                        "author": "Example author",
                        "license": "CC BY-SA 4.0",
                    }
                ]
            },
        )
        recipe = catalog.search(query="Oat bowl")["recipes"][0]
        self.assertEqual(recipe["ingredient_lines"][0], "1 cup rolled oats")
        self.assertEqual(recipe["steps"], ["Mix the oats and milk.", "Rest for five minutes."])
        self.assertEqual(recipe["servings"], "2")
        self.assertEqual(recipe["time"], "15 minutes")
        self.assertEqual(recipe["image"]["author"], "Example author")

    def test_conservative_contained_term_is_an_auditable_lexical_bridge(self) -> None:
        fixture = export_fixture()
        fixture["recipes"][0]["ingredients"] = ["Black pepper", "Milk"]
        projection = project_external_recipe_export(
            fixture,
            foodgraph_ingredient_tags=["en:pepper", "en:milk"],
        )
        bridge = next(
            row
            for row in projection["matches"]
            if row["ingredient_tag"] == "en:pepper"
        )
        self.assertEqual(bridge["method"], "lexical-contained")
        self.assertEqual(bridge["channel"], "lexical")
        self.assertFalse(bridge["reviewed"])

    def test_taxonomy_extensions_never_create_product_candidates(self) -> None:
        fixture = export_fixture()
        fixture["recipes"][0]["ingredients"] = ["Cardamom", "Water"]
        projection = project_external_recipe_export(
            fixture,
            foodgraph_ingredient_tags=["en:oat", "en:apple"],
            taxonomy_extension_entries=[
                {
                    "tag": "en:cardamom",
                    "name_en": "Cardamom",
                    "synonyms_en": [],
                    "selection_reason": "recipe-unmatched-target",
                },
                {
                    "tag": "en:spice",
                    "name_en": "Spice",
                    "synonyms_en": [],
                    "selection_reason": "ancestor",
                },
            ],
            taxonomy_snapshot_sha256="b" * 64,
        )
        self.assertEqual(projection["coverage"]["product_linked_occurrences"], 2)
        self.assertEqual(projection["coverage"]["taxonomy_extension_occurrences"], 1)
        self.assertNotIn(
            "en:spice",
            {row["ingredient_tag"] for row in projection["taxonomy_matches"]},
        )

        catalog = RecipeNetworkCatalog(
            fixture,
            {"artifact": {"sha256": "a" * 64}},
            [{"code": "12345678", "ingredients_tags": ["en:oat", "en:apple"]}],
            taxonomy_artifact={
                "snapshot_sha256": "b" * 64,
                "entries": [
                    {
                        "tag": "en:cardamom",
                        "name_en": "Cardamom",
                        "synonyms_en": [],
                        "selection_reason": "recipe-unmatched-target",
                    }
                ],
            },
        )
        extension_recipe = catalog.search(query="cardamom")["recipes"][0]
        self.assertEqual(extension_recipe["candidate_product_count"], 0)
        self.assertEqual(extension_recipe["taxonomy_extension_count"], 1)
        self.assertFalse(
            extension_recipe["taxonomy_extensions"][0]["product_observed"]
        )

    def test_bundle_rejects_hash_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = json.dumps(export_fixture()).encode()
            (root / "wikibooks-recipes.json").write_bytes(payload)
            (root / "manifest.json").write_text(
                json.dumps(
                    {
                        "artifact": {
                            "sha256": "0" * 64,
                            "byte_count": len(payload),
                            "recipe_count": 2,
                        }
                    }
                )
            )
            with self.assertRaisesRegex(
                RecipeNetworkValidationError, "hash mismatch"
            ):
                load_recipe_network_bundle(root)

    def test_projection_rejects_an_unattributed_export(self) -> None:
        with self.assertRaisesRegex(RecipeNetworkValidationError, "source.id"):
            project_external_recipe_export({"source": {}, "recipes": []})


if __name__ == "__main__":
    unittest.main()
