from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from foodgraph.data import (
    DataValidationError,
    build_manifest,
    canonical_json_bytes,
    load_fixture_bundle,
    normalize_product,
    validate_products,
)


def sample_products() -> list[dict[str, object]]:
    products = []
    for index in range(100):
        brand = (
            "brand-alpha"
            if index < 2
            else "brand-beta"
            if index < 4
            else f"brand-{index:03d}"
        )
        ingredients = (
            ["en:hazelnut", "en:sugar"] if index == 0 else ["en:oats", "en:sugar"]
        )
        if index == 4:
            ingredients.append("en:palm-oil")
        products.append(
            {
                "additives_tags": [],
                "allergens_tags": ["en:nuts"] if index == 0 else [],
                "brands_tags": [brand],
                "categories_tags": ["en:chocolate-spreads"]
                if index == 0
                else ["en:breakfast-cereals"],
                "code": f"{10000000 + index}",
                "image_front_url": None,
                "ingredients_tags": sorted(ingredients),
                "labels_tags": [],
                "lang": "en",
                "last_modified_t": 1_700_000_000 + index,
                "nova_group": None,
                "nutriments": {
                    "carbohydrates_100g": 50.0,
                    "energy_kcal_100g": 400.0,
                    "fat_100g": 10.0,
                    "fiber_100g": None,
                    "proteins_100g": 8.0,
                    "salt_100g": 0.2,
                    "saturated_fat_100g": 2.0,
                    "sugars_100g": 12.0,
                },
                "nutriscore_grade": "a" if index < 4 else "c",
                "product_name": f"Product {index}",
                "source_url": f"https://world.openfoodfacts.org/product/{10000000 + index}",
            }
        )
    return products


def write_bundle(directory: Path, products: list[dict[str, object]]) -> None:
    products = sorted(products, key=lambda product: product["code"])
    products_bytes = canonical_json_bytes(products)
    manifest = build_manifest(
        products_bytes,
        products,
        captured_at="2026-07-21T12:00:00Z",
        input_count=len(products),
        rejection_counts={},
        queries=[{"name": "unit-test"}],
        command="python tests/test_data.py",
        user_agent="FoodGraphKGAssistant/0.1 (https://github.com/teopaleface/foodgraph-kg-assistant)",
    )
    (directory / "products.json").write_bytes(products_bytes)
    (directory / "manifest.json").write_bytes(canonical_json_bytes(manifest))


class FixtureValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.products = sample_products()
        write_bundle(self.directory, self.products)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_valid_bundle(self) -> None:
        products, manifest = load_fixture_bundle(self.directory)
        self.assertEqual(100, len(products))
        self.assertEqual(100, manifest["fixture"]["record_count"])

    def test_corrupt_digest_fails(self) -> None:
        manifest_path = self.directory / "manifest.json"
        import json

        manifest = json.loads(manifest_path.read_bytes())
        manifest["fixture"]["sha256"] = "0" * 64
        manifest_path.write_bytes(canonical_json_bytes(manifest))
        with self.assertRaisesRegex(DataValidationError, "SHA-256 mismatch"):
            load_fixture_bundle(self.directory)

    def test_duplicate_product_code_fails(self) -> None:
        products = copy.deepcopy(self.products)
        products[1]["code"] = products[0]["code"]
        products[1]["source_url"] = products[0]["source_url"]
        write_bundle(self.directory, products)
        with self.assertRaisesRegex(DataValidationError, "unique"):
            load_fixture_bundle(self.directory)

    def test_missing_provenance_fails(self) -> None:
        products = copy.deepcopy(self.products)
        del products[0]["source_url"]
        write_bundle(self.directory, products)
        with self.assertRaisesRegex(DataValidationError, "source_url"):
            load_fixture_bundle(self.directory)

    def test_invalid_type_fails(self) -> None:
        products = copy.deepcopy(self.products)
        products[0]["last_modified_t"] = "1700000000"
        write_bundle(self.directory, products)
        with self.assertRaisesRegex(DataValidationError, "last_modified_t"):
            load_fixture_bundle(self.directory)

    def test_contributor_identifier_fails(self) -> None:
        products = copy.deepcopy(self.products)
        products[0]["contributor"] = "not-retained"
        write_bundle(self.directory, products)
        with self.assertRaisesRegex(DataValidationError, "contributor"):
            load_fixture_bundle(self.directory)

    def test_missing_optional_tag_arrays_normalize_to_empty(self) -> None:
        raw = copy.deepcopy(self.products[0])
        for field in ("additives_tags", "allergens_tags", "labels_tags"):
            del raw[field]
        raw["nutriments"]["energy-kcal_100g"] = raw["nutriments"].pop(
            "energy_kcal_100g"
        )
        raw["nutriments"]["saturated-fat_100g"] = raw["nutriments"].pop(
            "saturated_fat_100g"
        )
        normalized = normalize_product(raw)
        self.assertEqual(normalized["additives_tags"], [])
        self.assertEqual(normalized["allergens_tags"], [])
        self.assertEqual(normalized["labels_tags"], [])

    def test_hazelnut_spread_without_chocolate_does_not_satisfy_anchor(self) -> None:
        products = copy.deepcopy(self.products)
        products[0]["categories_tags"] = ["en:nut-spreads"]
        with self.assertRaisesRegex(DataValidationError, "chocolate/hazelnut"):
            validate_products(products)


if __name__ == "__main__":
    unittest.main()
