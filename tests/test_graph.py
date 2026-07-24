from __future__ import annotations

import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from foodgraph.config import ConfigError, Settings, require_demo_database
from foodgraph.graph import (
    FixtureMismatchError,
    RuntimeContractError,
    SOURCE_AGENT,
    assert_fixture_hash,
    batched,
    count_mismatches,
    expected_counts,
    fact_id,
    load_cypher_statements,
    load_named_queries,
    manifest_count_mismatches,
    project_batch,
    validate_runtime_info,
    vector_dimensions,
)
from scripts.reset_graph import main as reset_main


def product() -> dict[str, object]:
    return {
        "additives_tags": ["en:e322"],
        "allergens_tags": ["en:milk"],
        "brands_tags": ["brand-a"],
        "categories_tags": ["en:breakfasts"],
        "code": "12345678",
        "image_front_url": None,
        "ingredients_tags": ["en:cocoa", "en:sugar"],
        "labels_tags": [],
        "lang": "en",
        "last_modified_t": 1700000000,
        "nova_group": 4,
        "nutriments": {
            "carbohydrates_100g": 50.0,
            "energy_kcal_100g": 500.0,
            "fat_100g": 20.0,
            "fiber_100g": None,
            "proteins_100g": 5.0,
            "salt_100g": 0.1,
            "saturated_fat_100g": 8.0,
            "sugars_100g": 45.0,
        },
        "nutriscore_grade": "d",
        "product_name": "Cocoa breakfast",
        "source_url": "https://world.openfoodfacts.org/product/12345678",
    }


def manifest() -> dict[str, object]:
    return {
        "captured_at": "2026-07-21T12:00:00Z",
        "fixture": {"sha256": "a" * 64},
        "snapshot_id": "off-20260721-aaaaaaaaaaaa",
        "validation_counts": {
            "additives": 1,
            "agents": 1,
            "allergens": 1,
            "brands": 1,
            "categories": 1,
            "fact_candidates": 15,
            "ingredients": 2,
            "labels": 0,
            "products": 1,
            "sources": 1,
        },
    }


class SettingsTests(unittest.TestCase):
    def test_injected_environment_does_not_need_dotenv(self) -> None:
        settings = Settings.from_env(
            environ={
                "NEO4J_URI": "bolt://localhost:7687",
                "NEO4J_USER": "neo4j",
                "NEO4J_PASSWORD": "not-a-real-secret",
                "NEO4J_DATABASE": "foodgraph",
                "LLM_MODEL": "demo-model",
            }
        )
        self.assertEqual(settings.database, "foodgraph")
        self.assertEqual(settings.llm_model, "demo-model")
        self.assertNotIn("not-a-real-secret", repr(settings))

    def test_non_secret_demo_defaults(self) -> None:
        settings = Settings.from_env(
            environ={
                "NEO4J_URI": "bolt://localhost:7687",
                "NEO4J_USER": "neo4j",
                "NEO4J_PASSWORD": "not-a-real-secret",
            }
        )
        self.assertEqual(settings.database, "foodgraph")
        self.assertEqual(settings.embedding_model, "nomic-embed-text")

    def test_missing_key_names_are_reported_without_values(self) -> None:
        with self.assertRaisesRegex(ConfigError, "NEO4J_PASSWORD"):
            Settings.from_env(
                environ={
                    "NEO4J_URI": "bolt://localhost:7687",
                    "NEO4J_USER": "neo4j",
                    "NEO4J_DATABASE": "foodgraph",
                }
            )

    def test_non_demo_database_is_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            require_demo_database("neo4j")

    def test_uri_cannot_embed_credentials(self) -> None:
        with self.assertRaisesRegex(ConfigError, "embedded credentials"):
            Settings.from_env(
                environ={
                    "NEO4J_URI": "bolt://user:password@localhost:7687",
                    "NEO4J_USER": "neo4j",
                    "NEO4J_PASSWORD": "not-a-real-secret",
                    "NEO4J_DATABASE": "foodgraph",
                }
            )

    def test_remote_neo4j_uri_is_rejected(self) -> None:
        with self.assertRaisesRegex(ConfigError, "local Neo4j"):
            Settings.from_env(
                environ={
                    "NEO4J_URI": "neo4j://graph.example.com:7687",
                    "NEO4J_USER": "neo4j",
                    "NEO4J_PASSWORD": "not-a-real-secret",
                }
            )

    def test_compose_service_host_requires_explicit_docker_mode(self) -> None:
        settings = Settings.from_env(
            environ={
                "NEO4J_URI": "neo4j://neo4j:7687",
                "NEO4J_USER": "neo4j",
                "NEO4J_PASSWORD": "not-a-real-secret",
                "NEO4J_DATABASE": "foodgraph",
                "FOODGRAPH_DOCKER": "1",
            }
        )
        self.assertEqual(settings.neo4j_uri, "neo4j://neo4j:7687")


class PureGraphTests(unittest.TestCase):
    def test_fixture_guard(self) -> None:
        assert_fixture_hash(None, "new")
        assert_fixture_hash("same", "same")
        with self.assertRaises(FixtureMismatchError):
            assert_fixture_hash("old", "new")

    def test_runtime_contract(self) -> None:
        validate_runtime_info("2026.06.1", "enterprise")
        with self.assertRaises(RuntimeContractError):
            validate_runtime_info("5.26.0", "enterprise")
        with self.assertRaises(RuntimeContractError):
            validate_runtime_info("2026.06.1", "community")

    def test_fact_id_is_canonical_and_sensitive_to_value(self) -> None:
        first = fact_id("snapshot", "123", "brand", "x")
        self.assertEqual(first, fact_id("snapshot", "123", "brand", "x"))
        self.assertNotEqual(first, fact_id("snapshot", "123", "brand", "y"))
        self.assertEqual(len(first), 64)

    def test_projection_has_source_agent_not_contributor(self) -> None:
        projection = project_batch([product()], manifest())
        row = projection["products"][0]
        self.assertEqual(row["source"]["id"], "off:12345678@1700000000")
        self.assertNotIn("contributor", repr(projection).lower())
        self.assertEqual(set(SOURCE_AGENT), {"id", "display_name", "kind"})
        self.assertEqual(SOURCE_AGENT["id"], "openfoodfacts-community")
        self.assertEqual(len(projection["entities"]["ingredients_tags"]), 2)
        self.assertEqual(len(projection["scalar_facts"]), 9)

    def test_projection_and_expected_counts_are_deterministic(self) -> None:
        first = project_batch([product()], manifest())
        second = project_batch([product()], manifest())
        self.assertEqual(first, second)
        expected = expected_counts([product()])
        self.assertEqual(expected["nodes"]["Fact"], 15)
        self.assertEqual(expected["relationships"]["VALUE_NODE"], 6)
        self.assertEqual(count_mismatches(expected, expected), [])
        self.assertEqual(manifest_count_mismatches(expected, manifest()), [])

    def test_batches_validate_size(self) -> None:
        self.assertEqual(list(batched([1, 2, 3], 2)), [[1, 2], [3]])
        with self.assertRaises(ValueError):
            list(batched([1], 0))

    def test_cypher_files_are_parseable_and_named(self) -> None:
        queries = load_named_queries()
        self.assertEqual(
            set(queries),
            {
                "cq1_graphrag",
                "cq2_text2cypher",
                "cq3_provenance",
                "product_neighborhood",
            },
        )
        self.assertIn("LIMIT 20", queries["cq2_text2cypher"])
        schema_path = Path(__file__).resolve().parents[1] / "cypher/schema.cypher"
        # Schema grows additively as optional local workspace projections are
        # introduced; parsing and the required base statements are the contract.
        self.assertGreaterEqual(len(load_cypher_statements(schema_path)), 16)

    def test_named_query_parser_rejects_unnamed_statement(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queries.cypher"
            path.write_text("MATCH (n) RETURN n LIMIT 1;")
            with self.assertRaisesRegex(Exception, "missing"):
                load_named_queries(path)

    def test_vector_dimensions(self) -> None:
        self.assertEqual(
            vector_dimensions({"options": {"indexConfig": {"vector.dimensions": 768}}}),
            768,
        )

    def test_reset_requires_confirmation_and_exact_database(self) -> None:
        with redirect_stderr(StringIO()):
            self.assertEqual(reset_main(["--database", "foodgraph"]), 2)
            self.assertEqual(
                reset_main(["--database", "neo4j", "--confirm-delete-demo-data"]),
                1,
            )


if __name__ == "__main__":
    unittest.main()
