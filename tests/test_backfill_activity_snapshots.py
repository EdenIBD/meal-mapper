from __future__ import annotations

import unittest

from scripts.backfill_activity_snapshots import _is_supported, reconstruct_snapshot


class _RecipeService:
    def generate(self, **values):
        self.values = values
        return {
            "recipe": {"id": "generated-fixture", "name": "Lunch"},
            "ingredients": [{"name": "Fixture ingredient"}],
            "steps": [{"instruction": "Combine."}],
            "generation": {"mode": "reviewed-fallback"},
            "trace": [{"secret": "must not persist"}],
        }


class ActivitySnapshotBackfillTests(unittest.TestCase):
    def test_generated_recipe_is_reconstructed_with_explicit_provenance(self) -> None:
        service = _RecipeService()
        snapshot = reconstruct_snapshot(
            {
                "id": "act_legacy",
                "kind": "recipe",
                "prompt": "Create lunch",
                "context": {
                    "action": "generated_recipe",
                    "diet": "balanced",
                    "servings": 2,
                    "excluded_declared_allergens": ["en:milk"],
                },
            },
            recipe_service=service,
            reconstructed_at="2026-07-24T22:00:00Z",
        )

        self.assertEqual(snapshot["origin"], "legacy_reconstruction")
        self.assertEqual(snapshot["result"]["recipe"]["name"], "Lunch")
        self.assertNotIn("trace", snapshot["result"])
        self.assertEqual(service.values["servings"], 2)
        self.assertIsNone(service.values["client"])

    def test_unsupported_legacy_entry_fails_instead_of_guessing(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported legacy activity"):
            reconstruct_snapshot(
                {
                    "id": "act_unknown",
                    "kind": "query",
                    "prompt": "MATCH",
                    "context": {},
                },
                recipe_service=_RecipeService(),
                reconstructed_at="2026-07-24T22:00:00Z",
            )

    def test_unknown_kind_can_be_skipped_without_blocking_supported_rows(self) -> None:
        self.assertTrue(
            _is_supported(
                {
                    "kind": "recipe",
                    "context": {"action": "generated_recipe"},
                }
            )
        )
        self.assertFalse(_is_supported({"kind": "query", "context": {}}))

    def test_malformed_legacy_recipe_context_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid legacy allergen list"):
            reconstruct_snapshot(
                {
                    "id": "act_invalid",
                    "kind": "recipe",
                    "prompt": "Create lunch",
                    "context": {
                        "action": "generated_recipe",
                        "diet": "balanced",
                        "servings": 1,
                        "excluded_declared_allergens": "en:milk",
                    },
                },
                recipe_service=_RecipeService(),
                reconstructed_at="2026-07-24T22:00:00Z",
            )


if __name__ == "__main__":
    unittest.main()
