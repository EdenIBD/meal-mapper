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
