from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from foodgraph.data import load_fixture_bundle
from foodgraph.graph import (
    count_mismatches,
    expected_recipe_counts,
    project_recipe_bundle,
)
from foodgraph.recipes import (
    RecipeService,
    RecipeValidationError,
    load_recipe_bundle,
)


ROOT = Path(__file__).resolve().parents[1]


class RecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.products, cls.product_manifest = load_fixture_bundle(ROOT / "data/fixtures")
        cls.recipes, cls.recipe_manifest = load_recipe_bundle(
            ROOT / "data/recipes",
            products=cls.products,
            product_fixture_sha256=str(cls.product_manifest["fixture"]["sha256"]),
        )

    def service(
        self,
        products: list[dict] | None = None,
    ) -> RecipeService:
        return RecipeService(
            recipes=self.recipes,
            recipe_manifest=self.recipe_manifest,
            products=products or self.products,
            product_manifest=self.product_manifest,
        )

    def test_bundle_is_bound_to_the_product_snapshot(self) -> None:
        with self.assertRaisesRegex(RecipeValidationError, "active product fixture"):
            load_recipe_bundle(
                ROOT / "data/recipes",
                products=self.products,
                product_fixture_sha256="0" * 64,
            )
        catalog = self.service().catalog()
        self.assertEqual(len(catalog["recipes"]), 4)
        self.assertEqual(
            catalog["product_fixture_sha256"],
            self.product_manifest["fixture"]["sha256"],
        )

    def test_canonical_bowl_nutrition_is_deterministic(self) -> None:
        result = self.service().compose(
            "chocolate-apple-oat-bowl",
            servings=1,
        )
        self.assertTrue(result["feasible"])
        self.assertEqual(
            result["nutrition"]["per_serving"],
            {
                "energy_kcal": 420.95,
                "fat_g": 13.5,
                "saturated_fat_g": 2.3,
                "carbohydrates_g": 52.57,
                "sugars_g": 16.72,
                "fiber_g": 10.07,
                "proteins_g": 15.77,
                "salt_g": 0.2,
            },
        )
        self.assertEqual(
            result["declared_allergens"],
            ["en:gluten", "en:soybeans"],
        )
        self.assertIn("quantity_g / 100", result["nutrition"]["method"])

    def test_servings_scale_totals_but_not_per_serving_values(self) -> None:
        service = self.service()
        one = service.compose("chocolate-apple-oat-bowl", servings=1)
        two = service.compose("chocolate-apple-oat-bowl", servings=2)
        self.assertEqual(two["ingredients"][0]["grams"], 120.0)
        self.assertEqual(two["nutrition"]["total"]["energy_kcal"], 841.9)
        self.assertEqual(
            two["nutrition"]["per_serving"],
            one["nutrition"]["per_serving"],
        )

    def test_exclusions_choose_only_candidates_without_that_declaration(self) -> None:
        result = self.service().compose(
            "chocolate-apple-oat-bowl",
            servings=1,
            excluded_declared_allergens=["en:soybeans"],
        )
        selected = {
            ingredient["slot_id"]: ingredient["product"]["code"]
            for ingredient in result["ingredients"]
        }
        self.assertEqual(selected["creamy-base"], "20047559")
        self.assertEqual(selected["cocoa-spread"], "3501940369006")
        self.assertTrue(result["feasible"])
        self.assertNotIn("en:soybeans", result["declared_allergens"])
        self.assertIn("en:milk", result["declared_allergens"])

    def test_unresolvable_exclusions_return_visible_conflicts(self) -> None:
        result = self.service().compose(
            "chocolate-apple-oat-bowl",
            servings=1,
            excluded_declared_allergens=["en:milk", "en:soybeans"],
        )
        self.assertFalse(result["feasible"])
        self.assertEqual(result["conflicts"][0]["slot_id"], "creamy-base")
        self.assertEqual(
            next(
                gate["state"] for gate in result["gates"] if gate["id"] == "constraints"
            ),
            "rejected",
        )

    def test_invalid_manual_selection_is_rejected(self) -> None:
        with self.assertRaisesRegex(RecipeValidationError, "not a candidate"):
            self.service().compose(
                "chocolate-apple-oat-bowl",
                servings=1,
                selections={"oats": "16256163"},
            )

    def test_missing_nutrient_stays_unknown_instead_of_becoming_zero(self) -> None:
        products = copy.deepcopy(self.products)
        target = next(product for product in products if product["code"] == "20003166")
        target["nutriments"]["fiber_100g"] = None
        result = self.service(products).compose(
            "chocolate-apple-oat-bowl",
            servings=1,
        )
        self.assertIsNone(result["nutrition"]["total"]["fiber_g"])
        self.assertEqual(
            result["nutrition"]["coverage"]["fiber_g"],
            {"present": 3, "required": 4, "complete": False},
        )

    def test_recipe_projection_and_expected_counts_are_stable(self) -> None:
        first = project_recipe_bundle(self.recipes, self.recipe_manifest)
        second = project_recipe_bundle(self.recipes, self.recipe_manifest)
        self.assertEqual(first, second)
        counts = expected_recipe_counts(self.recipes)
        self.assertEqual(counts["nodes"]["Recipe"], 4)
        self.assertEqual(counts["nodes"]["Fact"], 25)
        self.assertEqual(counts["relationships"]["MAY_USE"], 24)
        self.assertEqual(count_mismatches(counts, counts), [])
        self.assertEqual(first["facts"][0]["predicate"], "recipe.required_grams")
        self.assertTrue(first["facts"][0]["source_field"].endswith(".grams"))

    def test_composed_graph_keeps_recipe_steps_and_product_subgraphs(self) -> None:
        graph = self.service().compose(
            "chocolate-apple-oat-bowl",
            servings=1,
        )["graph"]
        kinds = {node["kind"] for node in graph["nodes"]}
        edge_types = {edge["type"] for edge in graph["edges"]}
        self.assertTrue(
            {"Recipe", "RecipeStep", "IngredientSlot", "Product", "Allergen"} <= kinds
        )
        self.assertTrue(
            {
                "REQUIRES",
                "SELECTED_PRODUCT",
                "HAS_STEP",
                "NEXT",
                "USES_INGREDIENT",
            }
            <= edge_types
        )

    def test_generated_recipe_uses_reviewed_fallback_without_a_model(self) -> None:
        result = self.service().generate(
            prompt="A filling lunch with plenty of protein",
            diet="high-protein",
            servings=2,
        )
        self.assertEqual(result["generation"]["mode"], "reviewed-fallback")
        self.assertEqual(result["recipe"]["requested_servings"], 2)
        self.assertTrue(result["recipe"]["name"].startswith("High Protein"))
        self.assertEqual(result["gates"][0]["label"], "Recipe generated")

    def test_explicit_oat_request_overrides_balanced_couscous_template(self) -> None:
        result = self.service().generate(
            prompt="Vreau să îmi faci o rețetă cu ovăz",
            diet="balanced",
            servings=1,
        )
        slot_ids = {ingredient["slot_id"] for ingredient in result["ingredients"]}
        product_names = {
            ingredient["product"]["name"].lower()
            for ingredient in result["ingredients"]
        }
        self.assertIn("oats", slot_ids)
        self.assertFalse(any("couscous" in name for name in product_names))
        self.assertIn("oat", result["recipe"]["name"].lower())

    def test_generic_meal_mapper_snapshot_brief_uses_the_selected_style(self) -> None:
        result = self.service().generate(
            prompt="Create a practical lunch using products from my Meal Mapper snapshot.",
            diet="balanced",
            servings=1,
        )
        self.assertTrue(result["recipe"]["name"].startswith("Balanced"))

    def test_unknown_explicit_ingredient_is_not_silently_substituted(self) -> None:
        with self.assertRaisesRegex(
            RecipeValidationError,
            "requested ingredient: broccoli",
        ):
            self.service().generate(
                prompt="Create a recipe with broccoli",
                diet="balanced",
                servings=1,
            )

    def test_generated_recipe_rejects_product_ids_not_in_the_template(self) -> None:
        class Message:
            content = json.dumps(
                {
                    "name": "Invented bowl",
                    "description": "A deliberately invalid generated recipe.",
                    "total_time_minutes": 10,
                    "selections": {"protein": "16256163"},
                    "steps": [
                        {
                            "instruction": "Combine the selected ingredients.",
                            "duration_minutes": 2,
                            "slot_ids": ["protein"],
                        },
                        {
                            "instruction": "Warm everything and serve.",
                            "duration_minutes": 8,
                            "slot_ids": ["protein"],
                        },
                    ],
                }
            )

        class Completion:
            choices = [type("Choice", (), {"message": Message()})()]

        class Client:
            chat = type(
                "Chat",
                (),
                {
                    "completions": type(
                        "Completions",
                        (),
                        {"create": staticmethod(lambda **_: Completion())},
                    )()
                },
            )()

        with self.assertRaisesRegex(RecipeValidationError, "unknown product"):
            self.service().generate(
                prompt="Build a protein bowl",
                diet="high-protein",
                servings=1,
                client=Client(),
                model="test-model",
            )


if __name__ == "__main__":
    unittest.main()
