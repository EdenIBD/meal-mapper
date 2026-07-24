from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from foodgraph.data import load_fixture_bundle
from foodgraph.ingredient_taxonomy import (
    IngredientTaxonomyError,
    load_ingredient_taxonomy_bundle,
    match_ingredient_taxon,
    parse_off_ingredient_taxonomy,
)
from foodgraph.recipe_network import (
    load_recipe_network_bundle,
    project_external_recipe_export,
)


class IngredientTaxonomyTests(unittest.TestCase):
    def test_parser_keeps_english_synonyms_and_parent_identity(self) -> None:
        entries = parse_off_ingredient_taxonomy(
            "en:Spice\n\n< en:Spice\nen:Cardamom, green cardamom\n"
        )
        self.assertEqual(entries[1]["tag"], "en:spice")
        cardamom = entries[0]
        self.assertEqual(cardamom["tag"], "en:cardamom")
        self.assertEqual(cardamom["synonyms_en"], ["green cardamom"])
        self.assertEqual(cardamom["parents"], ["en:spice"])

    def test_ambiguous_surface_is_not_auto_linked(self) -> None:
        entries = [
            {"tag": "en:a", "name_en": "Shared", "synonyms_en": []},
            {"tag": "en:b", "name_en": "Other", "synonyms_en": ["Shared"]},
        ]
        self.assertIsNone(match_ingredient_taxon("shared", entries))

    def test_loader_rejects_a_modified_artifact(self) -> None:
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            manifest = json.loads(
                (root / "data/ingredient_taxonomy/manifest.json").read_text()
            )
            (target / "manifest.json").write_text(json.dumps(manifest))
            payload = (
                root / "data/ingredient_taxonomy/off-ingredient-extensions.json"
            ).read_bytes()
            (target / "off-ingredient-extensions.json").write_bytes(payload + b" ")
            with self.assertRaisesRegex(IngredientTaxonomyError, "hash mismatch"):
                load_ingredient_taxonomy_bundle(target)

    def test_committed_extension_resolves_over_ninety_percent_without_inflating_products(
        self,
    ) -> None:
        root = Path(__file__).resolve().parents[1]
        products, product_manifest = load_fixture_bundle(root / "data/fixtures")
        export, recipe_manifest = load_recipe_network_bundle(
            root / "data/recipe_network"
        )
        artifact, taxonomy_manifest = load_ingredient_taxonomy_bundle(
            root / "data/ingredient_taxonomy",
            recipe_snapshot_sha256=recipe_manifest["artifact"]["sha256"],
            product_fixture_sha256=product_manifest["fixture"]["sha256"],
        )
        projection = project_external_recipe_export(
            export,
            foodgraph_ingredient_tags=sorted(
                {
                    tag
                    for product in products
                    for tag in product["ingredients_tags"]
                }
            ),
            taxonomy_extension_entries=artifact["entries"],
            taxonomy_snapshot_sha256=taxonomy_manifest["artifact"]["sha256"],
        )
        coverage = projection["coverage"]
        self.assertEqual(coverage["product_linked_occurrences"], 1589)
        self.assertEqual(coverage["taxonomy_extension_occurrences"], 773)
        self.assertEqual(coverage["vocabulary_resolved_occurrences"], 2362)
        self.assertEqual(coverage["unresolved_occurrences"], 234)
        self.assertGreaterEqual(
            coverage["vocabulary_resolved_occurrences"]
            / coverage["ingredient_occurrences"],
            0.9,
        )


if __name__ == "__main__":
    unittest.main()
