from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    EMBEDDING_DIMENSION,
    EmbeddingContractError,
    build_embedding_artifact,
    build_embedding_text,
    import_embeddings,
    render_grounded_answer,
    resolve_query_embedding,
    validate_embedding,
    validate_embedding_artifact,
)


def vector(value: float = 0.0) -> list[float]:
    return [value] * EMBEDDING_DIMENSION


class _Result:
    def __init__(self, *, single=None, values=None):
        self._single = single
        self._values = values or []

    def single(self):
        return self._single

    def value(self, _key):
        return self._values


class _ImportTransaction:
    def __init__(self, graph_codes, writes, fixture_sha256):
        self.graph_codes = graph_codes
        self.writes = writes
        self.fixture_sha256 = fixture_sha256

    def run(self, query, **parameters):
        if query.startswith("MATCH (m:FoodGraphMetadata"):
            return _Result(single={"fixture_sha256": self.fixture_sha256})
        if query.startswith("SHOW VECTOR INDEXES"):
            return _Result(
                single={
                    "state": "ONLINE",
                    "options": {
                        "indexConfig": {"vector.dimensions": EMBEDDING_DIMENSION}
                    },
                }
            )
        if query.startswith("MATCH (p:Product) RETURN"):
            return _Result(values=self.graph_codes)
        self.writes.append((query, parameters))
        return _Result(single={"updated": len(parameters["rows"])})


class _ImportSession:
    def __init__(self, graph_codes, writes, fixture_sha256):
        self.transaction = _ImportTransaction(graph_codes, writes, fixture_sha256)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute_read(self, callback):
        return callback(self.transaction)

    def execute_write(self, callback):
        return callback(self.transaction)


class _ImportDriver:
    def __init__(self, graph_codes, fixture_sha256="a" * 64):
        self.graph_codes = graph_codes
        self.fixture_sha256 = fixture_sha256
        self.writes = []

    def session(self, *, database):
        if database != "foodgraph":
            raise AssertionError("wrong database")
        return _ImportSession(self.graph_codes, self.writes, self.fixture_sha256)


class RetrievalContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.products = [
            {
                "code": "00000001",
                "product_name": "Hazelnut spread",
                "brands_tags": ["z-brand", "a-brand"],
                "categories_tags": ["en:spreads"],
                "ingredients_tags": ["en:sugar", "en:hazelnut"],
                "additives_tags": [],
                "labels_tags": ["en:vegetarian"],
                "nutriscore_grade": "d",
            },
            {
                "code": "00000002",
                "product_name": "Breakfast cereal",
                "brands_tags": ["cereal-brand"],
                "categories_tags": ["en:breakfast-cereals"],
                "ingredients_tags": ["en:oats"],
                "additives_tags": [],
                "labels_tags": [],
                "nutriscore_grade": "a",
            },
        ]

    def test_embedding_text_is_deterministic_and_contracted(self) -> None:
        text = build_embedding_text(self.products[0])
        self.assertEqual(
            text,
            "product: Hazelnut spread\n"
            "brands: a-brand, z-brand\n"
            "categories: en:spreads\n"
            "ingredients: en:hazelnut, en:sugar\n"
            "labels: en:vegetarian\n"
            "nutriscore: d",
        )

    def test_embedding_requires_768_finite_numbers(self) -> None:
        self.assertEqual(len(validate_embedding(vector())), EMBEDDING_DIMENSION)
        with self.assertRaises(EmbeddingContractError):
            validate_embedding([0.0])
        bad = vector()
        bad[12] = math.nan
        with self.assertRaises(EmbeddingContractError):
            validate_embedding(bad)
        bad = vector()
        bad[12] = True
        with self.assertRaises(EmbeddingContractError):
            validate_embedding(bad)

    def test_artifact_is_sorted_and_fixture_bound(self) -> None:
        artifact = build_embedding_artifact(
            list(reversed(self.products)),
            [vector(2.0), vector(1.0)],
            fixture_sha256="a" * 64,
            model="nomic-embed-text",
            generated_at="2026-07-21T12:00:00Z",
        )
        rows = validate_embedding_artifact(
            artifact,
            expected_codes=["00000001", "00000002"],
            fixture_sha256="a" * 64,
            model="nomic-embed-text",
        )
        self.assertEqual([row["code"] for row in rows], ["00000001", "00000002"])
        with self.assertRaises(EmbeddingContractError):
            validate_embedding_artifact(
                artifact,
                expected_codes=["00000001"],
                fixture_sha256="a" * 64,
                model="nomic-embed-text",
            )
        artifact["api_key"] = "must-not-be-accepted"
        with self.assertRaisesRegex(EmbeddingContractError, "root keys"):
            validate_embedding_artifact(
                artifact,
                expected_codes=["00000001", "00000002"],
                fixture_sha256="a" * 64,
                model="nomic-embed-text",
            )

    def test_embedding_artifact_requires_utc_generation_time(self) -> None:
        artifact = build_embedding_artifact(
            self.products,
            [vector(1.0), vector(2.0)],
            fixture_sha256="a" * 64,
            model="nomic-embed-text",
            generated_at="not-a-time",
        )
        with self.assertRaisesRegex(EmbeddingContractError, "generated_at"):
            validate_embedding_artifact(
                artifact,
                expected_codes=["00000001", "00000002"],
                fixture_sha256="a" * 64,
                model="nomic-embed-text",
            )

    def test_query_fallback_is_exact_question_and_hash_bound(self) -> None:
        fallback = {
            "canonical_question": CANONICAL_GRAPHRAG_QUESTION,
            "canonical_text2cypher_question": "canonical CQ2",
            "cypher": "MATCH (p:Product) RETURN p.code LIMIT 1",
            "dimension": EMBEDDING_DIMENSION,
            "fixture_sha256": "b" * 64,
            "model": "nomic-embed-text",
            "query_embedding": vector(0.25),
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "fallbacks.json")
            path.write_text(json.dumps(fallback), encoding="utf-8")
            resolved, used = resolve_query_embedding(
                CANONICAL_GRAPHRAG_QUESTION,
                lambda _question: (_ for _ in ()).throw(ConnectionError()),
                fallback_path=path,
                fixture_sha256="b" * 64,
                model="nomic-embed-text",
            )
            self.assertTrue(used)
            self.assertEqual(resolved[0], 0.25)
            with self.assertRaises(RuntimeError):
                resolve_query_embedding(
                    "another question",
                    lambda _question: (_ for _ in ()).throw(ConnectionError()),
                    fallback_path=path,
                    fixture_sha256="b" * 64,
                    model="nomic-embed-text",
                )
            fallback["api_key"] = "must-not-be-accepted"
            path.write_text(json.dumps(fallback), encoding="utf-8")
            with self.assertRaises(EmbeddingContractError):
                resolve_query_embedding(
                    CANONICAL_GRAPHRAG_QUESTION,
                    lambda _question: (_ for _ in ()).throw(ConnectionError()),
                    fallback_path=path,
                    fixture_sha256="b" * 64,
                    model="nomic-embed-text",
                )

    def test_renderer_cites_only_ids_present_in_context(self) -> None:
        context = {
            "candidates": [
                {
                    "code": "00000002",
                    "product": "Breakfast cereal",
                    "brands": ["cereal-brand"],
                    "nutriscore": "a",
                    "declared_allergens": ["en:nuts"],
                    "evidence": [
                        {
                            "fact_id": "fact-1",
                            "predicate": "brand",
                            "source_id": "source-1",
                            "source_url": "https://example.test/product/00000002",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                }
            ]
        }
        rendered = render_grounded_answer(context)
        self.assertEqual(rendered["cited_product_codes"], ["00000002"])
        self.assertEqual(rendered["cited_fact_ids"], ["fact-1"])
        self.assertEqual(rendered["source_ids"], ["source-1"])
        self.assertEqual(
            rendered["sources"][0]["source_url"],
            "https://example.test/product/00000002",
        )
        self.assertIn("https://example.test/product/00000002", rendered["answer"])
        self.assertIn("captured 2026-07-21T12:00:00Z", rendered["answer"])
        self.assertIn("does not prove physical absence", rendered["answer"])

    def test_offline_import_validates_everything_before_first_write(self) -> None:
        rows = [
            {"code": "00000001", "embedding": vector(0.1)},
            {"code": "00000002", "embedding": vector(0.2)},
        ]
        driver = _ImportDriver(["00000001", "00000002"])
        self.assertEqual(
            import_embeddings(
                driver,
                rows,
                fixture_sha256="a" * 64,
                model="nomic-embed-text",
                database="foodgraph",
                batch_size=1,
            ),
            2,
        )
        self.assertEqual(len(driver.writes), 2)
        self.assertIn("SET p.embedding", driver.writes[0][0])

        mismatched = _ImportDriver(["00000001"])
        with self.assertRaises(EmbeddingContractError):
            import_embeddings(
                mismatched,
                rows,
                fixture_sha256="a" * 64,
                model="nomic-embed-text",
                database="foodgraph",
            )
        self.assertEqual(mismatched.writes, [])

        wrong_fixture = _ImportDriver(["00000001", "00000002"], fixture_sha256="b" * 64)
        with self.assertRaisesRegex(EmbeddingContractError, "active graph fixture"):
            import_embeddings(
                wrong_fixture,
                rows,
                fixture_sha256="a" * 64,
                model="nomic-embed-text",
                database="foodgraph",
            )
        self.assertEqual(wrong_fixture.writes, [])


if __name__ == "__main__":
    unittest.main()
