from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from foodgraph.recipe_network import _match_ingredient, project_external_recipe_export
from scripts.refresh_wikibooks_recipes import (
    EXTRACTOR_VERSION,
    canonical_bytes,
    ingredient_name,
    reparse_existing_snapshot,
)


class WikibooksIngredientParserTests(unittest.TestCase):
    def test_preparation_and_measurement_links_do_not_replace_the_ingredient(self) -> None:
        cases = {
            "* 4 cloves [[Cookbook:Garlic|garlic]], [[Cookbook:Mince|minced]]": "garlic",
            "* 1 [[Cookbook:Onion|onion]], [[Cookbook:Dice|diced]]": "onion",
            "* 3 lb [[Cookbook:Beef|beef]] bones, cut into 2-[[Cookbook:Inch|inch]] lengths": "beef",
            "* Fresh [[Cookbook:Parsley|parsley]], for [[Cookbook:Garnish|garnish]]": "parsley",
            "* 2 red [[Cookbook:Chilli|chillies]], [[Cookbook:Slicing|sliced]] "
            "1 [[Cookbook:Centimetre (cm)|cm]] thick": "chillies",
            "* 1 cup [[Cookbook:Grater|grated]] [[Cookbook:Kashkaval|kashkaval]]": "kashkaval",
            "* 4 [[Cookbook:Sweet Potato|sweet potatoes]], "
            "[[Cookbook:Julienne|julienned]]": "sweet potatoes",
            "* 1 cup [[Cookbook:Beans|beans]], "
            "[[Cookbook:Soaking Beans|soaked]] overnight": "beans",
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(ingredient_name(line), expected)

    def test_preparation_link_before_the_ingredient_is_ignored(self) -> None:
        self.assertEqual(
            ingredient_name(
                "* 2 tablespoons [[Cookbook:Mince|minced]] "
                "[[Cookbook:Parsley|fresh parsley]]"
            ),
            "fresh parsley",
        )

    def test_offline_reparse_is_idempotent_and_updates_the_manifest_hash(self) -> None:
        export = {
            "source": {"extractor_version": EXTRACTOR_VERSION - 1},
            "recipes": [
                {
                    "page_id": 7,
                    "ingredients": ["minced", "milk"],
                    "raw_ingredient_lines": [
                        "* 2 cloves [[Cookbook:Garlic|garlic]], [[Cookbook:Mince|minced]]",
                        "* 1 cup [[Cookbook:Milk|milk]]",
                    ],
                }
            ],
        }
        manifest = {
            "artifact": {
                "byte_count": 0,
                "recipe_count": 1,
                "sha256": "0" * 64,
            },
            "extractor_version": EXTRACTOR_VERSION - 1,
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "wikibooks-recipes.json").write_bytes(canonical_bytes(export))
            (root / "manifest.json").write_bytes(canonical_bytes(manifest))
            first = reparse_existing_snapshot(root)
            first_export = (root / "wikibooks-recipes.json").read_bytes()
            first_manifest = (root / "manifest.json").read_bytes()
            second = reparse_existing_snapshot(root)
            self.assertEqual(first_export, (root / "wikibooks-recipes.json").read_bytes())
            self.assertEqual(first_manifest, (root / "manifest.json").read_bytes())
            self.assertEqual(first, second)
            self.assertEqual(json.loads(first_export)["recipes"][0]["ingredients"], ["garlic", "milk"])
            self.assertEqual(first["extractor_version"], EXTRACTOR_VERSION)


class IngredientBridgeTests(unittest.TestCase):
    def test_specific_compound_wins_before_ambiguous_variant_fallback(self) -> None:
        tags = {"en:fat", "en:milk", "en:skimmed-milk"}
        self.assertEqual(
            _match_ingredient("skimmed milk", tags)["ingredient_tag"],
            "en:skimmed-milk",
        )
        whole = _match_ingredient("whole milk", tags)
        self.assertEqual(whole["ingredient_tag"], "en:milk")
        self.assertEqual(whole["method"], "ambiguous-variant-fallback")
        self.assertFalse(whole["reviewed"])
        for name in ("low-fat milk", "fat-free milk"):
            with self.subTest(name=name):
                self.assertEqual(
                    _match_ingredient(name, tags)["ingredient_tag"],
                    "en:milk",
                )
        self.assertEqual(
            _match_ingredient("pasteurized skimmed milk", tags)["ingredient_tag"],
            "en:skimmed-milk",
        )

    def test_different_substances_never_fall_back_to_generic_milk(self) -> None:
        for name in ("almond milk", "soy milk", "oat milk", "coconut milk"):
            with self.subTest(name=name):
                match = _match_ingredient(name, {"en:milk"})
                self.assertTrue(match is None or match["ingredient_tag"] != "en:milk")

    def test_malformed_variant_phrases_do_not_reach_generic_milk(self) -> None:
        for name in ("low milk", "fat milk", "whole skimmed milk"):
            with self.subTest(name=name):
                self.assertIsNone(
                    _match_ingredient(name, {"en:milk", "en:skimmed-milk"})
                )

    def test_reviewed_surface_aliases_use_existing_fixture_tags(self) -> None:
        self.assertEqual(
            _match_ingredient("canola oil", {"en:colza-oil"})["method"],
            "reviewed-alias",
        )
        self.assertEqual(
            _match_ingredient("yoghurt", {"en:yogurt"})["ingredient_tag"],
            "en:yogurt",
        )
        fixture_tags = {
            "en:breadcrumbs",
            "en:chili-pepper",
            "en:corn-starch",
            "en:pepper",
        }
        for name in (
            "bread crumbs",
            "chile",
            "chiles",
            "chile peppers",
            "cornstarch",
            "peppercorns",
            "black peppercorns",
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    _match_ingredient(name, fixture_tags)["method"],
                    "reviewed-alias",
                )

    def test_committed_snapshot_has_the_reviewed_matcher_v3_coverage(self) -> None:
        root = Path(__file__).resolve().parents[1]
        export = json.loads(
            (root / "data/recipe_network/wikibooks-recipes.json").read_text()
        )
        products = json.loads((root / "data/fixtures/products.json").read_text())
        tags = sorted(
            {
                tag
                for product in products
                for tag in product["ingredients_tags"]
                if tag.startswith("en:")
            }
        )
        projection = project_external_recipe_export(
            export,
            foodgraph_ingredient_tags=tags,
        )
        self.assertEqual(len(projection["ingredients"]), 733)
        self.assertEqual(
            projection["coverage"],
            {
                "recipes": 320,
                "recipes_with_match": 317,
                "ingredient_occurrences": 2596,
                "matched_ingredient_occurrences": 1589,
                "matched_concepts": 303,
                "recipes_with_product_link": 317,
                "product_linked_occurrences": 1589,
                "product_linked_concepts": 303,
                "recipes_with_taxonomy_extension": 0,
                "taxonomy_extension_occurrences": 0,
                "taxonomy_extension_concepts": 0,
                "recipes_with_vocabulary_resolution": 317,
                "vocabulary_resolved_occurrences": 1589,
                "vocabulary_resolved_concepts": 303,
                "unresolved_occurrences": 1007,
                "unresolved_concepts": 430,
            },
        )


if __name__ == "__main__":
    unittest.main()
