from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    EMBEDDING_DIMENSION,
    GROUNDED_RETRIEVAL_CYPHER,
    SEMANTIC_MIN_SCORE,
    SEMANTIC_RETRIEVAL_CYPHER,
    EmbeddingContractError,
    build_embedding_artifact,
    build_embedding_text,
    build_lexical_query,
    excluded_allergen_tags,
    explicit_allergen_tags,
    explicit_category_tags,
    format_embedding_input,
    generate_embeddings,
    import_embeddings,
    normalize_direct_product_search,
    render_grounded_answer,
    retrieve_lexical_context,
    retrieve_semantic_context,
    resolve_query_embedding,
    semantic_question_is_in_domain,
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


class _Record:
    def __init__(self, row):
        self.row = row

    def data(self):
        return self.row


class _SemanticSession:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute_read(self, callback):
        transaction = type(
            "Transaction",
            (),
            {"run": lambda _self, _query, **_params: map(_Record, self.rows)},
        )()
        return callback(transaction)


class _SemanticDriver:
    def __init__(self, rows):
        self.rows = rows
        self.session_calls = 0

    def session(self, *, database):
        self.session_calls += 1
        if database != "foodgraph":
            raise AssertionError("wrong database")
        return _SemanticSession(self.rows)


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

    def test_direct_product_aliases_become_supported_searches(self) -> None:
        self.assertEqual(
            normalize_direct_product_search("vreau ovăz"), "Find products oat"
        )
        self.assertEqual(
            normalize_direct_product_search("oatmeals"), "Find products oat"
        )
        self.assertEqual(
            normalize_direct_product_search("nutella"), "Find products nutella"
        )
        self.assertEqual(
            normalize_direct_product_search("Explain quantum physics"),
            "Explain quantum physics",
        )

    def test_nomic_embedding_inputs_declare_query_and_document_tasks(self) -> None:
        self.assertEqual(
            format_embedding_input(
                "find oat products", model="nomic-embed-text", task="query"
            ),
            "search_query: find oat products",
        )
        self.assertEqual(
            format_embedding_input(
                "product: oats", model="nomic-embed-text-v1.5", task="document"
            ),
            "search_document: product: oats",
        )
        self.assertEqual(
            format_embedding_input(
                "product: oats", model="other-embedding-model", task="document"
            ),
            "product: oats",
        )

    def test_product_generation_uses_nomic_document_prefix(self) -> None:
        captured: list[str] = []

        class Embeddings:
            @staticmethod
            def create(*, model, input):
                captured.extend(input)
                rows = [
                    type("Embedding", (), {"index": index, "embedding": vector(0.1)})()
                    for index, _value in enumerate(input)
                ]
                return type("Response", (), {"data": rows})()

        client = type("Client", (), {"embeddings": Embeddings()})()
        generated = generate_embeddings(
            client, self.products, model="nomic-embed-text", batch_size=2
        )
        self.assertEqual(len(generated), 2)
        self.assertTrue(all(value.startswith("search_document: ") for value in captured))

    def test_semantic_retrieval_applies_only_explicit_structural_filters(self) -> None:
        self.assertNotIn("en:palm-oil", SEMANTIC_RETRIEVAL_CYPHER)
        self.assertIn("$preferred_category_tags", SEMANTIC_RETRIEVAL_CYPHER)
        self.assertIn("en:palm-oil", GROUNDED_RETRIEVAL_CYPHER)
        self.assertIn("IN_CATEGORY", GROUNDED_RETRIEVAL_CYPHER)

    def test_explicit_allergen_matching_is_exact_and_supports_singulars(self) -> None:
        tags = ["en:nuts", "en:peanuts", "en:soybeans", "fr:arachides"]
        self.assertEqual(
            explicit_allergen_tags("Prove a declared peanut allergen.", tags),
            ["en:peanuts"],
        )
        self.assertEqual(
            explicit_allergen_tags("Find products declaring nuts.", tags),
            ["en:nuts"],
        )
        self.assertEqual(explicit_allergen_tags("Find a donut.", tags), [])

    def test_allergen_aliases_match_but_negated_mentions_never_boost(self) -> None:
        tags = ["en:milk", "en:nuts", "en:sesame-seeds", "en:soybeans"]
        self.assertEqual(
            explicit_allergen_tags("Products declaring sesame", tags),
            ["en:sesame-seeds"],
        )
        self.assertEqual(
            explicit_allergen_tags("Foods with soya or soy allergen", tags),
            ["en:soybeans"],
        )
        for question in (
            "products with no declared milk",
            "products without milk",
            "products not containing nuts",
            "products not declared with milk",
            "products that don't contain nuts",
            "products that doesn't contain milk",
            "products that isn't declared with soy",
            "products that don't explicitly contain nuts",
            "products that do not appear to declare milk",
            "products not known to contain soy",
            "nut-free products",
            "foods free from soy",
            "products that do not declare sesame seeds",
        ):
            self.assertEqual(explicit_allergen_tags(question, tags), [])
        self.assertEqual(
            excluded_allergen_tags("products with no declared milk", tags),
            ["en:milk"],
        )
        self.assertEqual(
            excluded_allergen_tags("foods free from soy", tags), ["en:soybeans"]
        )
        self.assertEqual(
            excluded_allergen_tags("products not containing nuts", tags), ["en:nuts"]
        )
        self.assertEqual(
            excluded_allergen_tags("products not declared with milk", tags),
            ["en:milk"],
        )
        self.assertEqual(
            excluded_allergen_tags("products that don't contain nuts", tags),
            ["en:nuts"],
        )
        self.assertEqual(
            excluded_allergen_tags("products that doesn't contain milk", tags),
            ["en:milk"],
        )
        self.assertEqual(
            excluded_allergen_tags("products that isn't declared with soy", tags),
            ["en:soybeans"],
        )
        self.assertEqual(
            excluded_allergen_tags("products that don't explicitly contain nuts", tags),
            ["en:nuts"],
        )
        self.assertEqual(
            excluded_allergen_tags("products that do not appear to declare milk", tags),
            ["en:milk"],
        )
        self.assertEqual(
            excluded_allergen_tags("products not known to contain soy", tags),
            ["en:soybeans"],
        )

    def test_semantic_query_uses_real_similarity_and_stable_tie_break(self) -> None:
        self.assertNotIn("2.0 AS score", SEMANTIC_RETRIEVAL_CYPHER)
        self.assertIn("vector.similarity.cosine", SEMANTIC_RETRIEVAL_CYPHER)
        self.assertIn(
            "CASE WHEN $prefer_vector_entry THEN vector_entry ELSE 0 END DESC",
            SEMANTIC_RETRIEVAL_CYPHER,
        )
        self.assertIn("score DESC, code ASC", SEMANTIC_RETRIEVAL_CYPHER)
        self.assertIn("db.index.fulltext.queryNodes", SEMANTIC_RETRIEVAL_CYPHER)

    def test_lexical_query_is_bounded_and_expands_reviewed_spelling(self) -> None:
        query = build_lexical_query(
            "Retrieve products semantically related to a soy drink."
        )
        self.assertEqual(query, "drink* AND (soy* OR soya*)")

    def test_out_of_domain_and_low_score_queries_abstain(self) -> None:
        self.assertFalse(semantic_question_is_in_domain("Explain quantum physics"))
        self.assertFalse(semantic_question_is_in_domain("asdf qwerty zxcv"))
        self.assertFalse(
            semantic_question_is_in_domain("Explain the quantum chromodynamics of milk")
        )
        self.assertFalse(semantic_question_is_in_domain("Write a poem about soy"))
        self.assertFalse(semantic_question_is_in_domain("Who won the Food World Cup?"))
        self.assertFalse(semantic_question_is_in_domain("What is an allergen?"))
        self.assertFalse(semantic_question_is_in_domain("What is nutrition?"))
        self.assertFalse(
            semantic_question_is_in_domain("Which food won the World Cup?")
        )
        self.assertFalse(
            semantic_question_is_in_domain("Compare milk to quantum fields")
        )
        self.assertFalse(
            semantic_question_is_in_domain("Show me a poem about soy products")
        )
        self.assertTrue(semantic_question_is_in_domain("Find oat cereals"))

        driver = _SemanticDriver([])
        context = retrieve_semantic_context(
            driver,
            question="Explain quantum physics",
            query_embedding=vector(0.1),
            database="foodgraph",
        )
        self.assertTrue(context["abstained"])
        self.assertEqual(driver.session_calls, 0)
        self.assertIn("abstained", render_grounded_answer(context)["answer"])

        driver = _SemanticDriver(
            [
                {
                    "code": "00000001",
                    "score": SEMANTIC_MIN_SCORE - 0.01,
                    "evidence": [],
                }
            ]
        )
        context = retrieve_semantic_context(
            driver,
            question="Find oat cereals",
            query_embedding=vector(0.1),
            database="foodgraph",
        )
        self.assertTrue(context["abstained"])
        self.assertEqual(context["candidates"], [])

        exact_driver = _SemanticDriver(
            [
                {
                    "code": "00000002",
                    "score": SEMANTIC_MIN_SCORE - 0.20,
                    "exact_allergen_match": 1,
                    "declared_allergens": ["en:milk"],
                    "evidence": [],
                }
            ]
        )
        exact_context = retrieve_semantic_context(
            exact_driver,
            question="Find products declaring milk",
            query_embedding=vector(0.1),
            database="foodgraph",
            available_allergen_tags=["en:milk"],
        )
        self.assertFalse(exact_context["abstained"])
        self.assertEqual(exact_context["candidates"][0]["code"], "00000002")

    def test_lexical_only_candidate_can_rescue_a_vector_miss(self) -> None:
        driver = _SemanticDriver(
            [
                {
                    "code": "00000003",
                    "score": 0.60,
                    "semantic_score": 0.0,
                    "lexical_score": 1.4,
                    "declared_allergens": [],
                    "evidence": [],
                }
            ]
        )
        context = retrieve_semantic_context(
            driver,
            question="Find chocolate spread products",
            query_embedding=vector(0.1),
            database="foodgraph",
        )
        self.assertFalse(context["abstained"])
        self.assertEqual(context["candidates"][0]["code"], "00000003")

    def test_explicit_category_is_seeded_and_enforced(self) -> None:
        tags = ["en:chocolate-spreads", "en:dairy-substitutes"]
        self.assertEqual(
            explicit_category_tags(
                "Retrieve a chocolate spread and enforce the chocolate-spread category.",
                tags,
            ),
            ["en:chocolate-spreads"],
        )
        rows = [
            {
                "code": "anchor",
                "score": 0.6,
                "semantic_score": 0.6,
                "lexical_score": 0.0,
                "exact_category_match": 1,
                "categories": ["en:chocolate-spreads"],
                "declared_allergens": [],
                "evidence": [],
            },
            {
                "code": "wrong-category",
                "score": 0.99,
                "semantic_score": 0.99,
                "lexical_score": 0.0,
                "exact_category_match": 0,
                "categories": ["en:snacks"],
                "declared_allergens": [],
                "evidence": [],
            },
        ]
        context = retrieve_semantic_context(
            _SemanticDriver(rows),
            question=(
                "Retrieve products semantically related to a chocolate spread "
                "and enforce the chocolate-spread category."
            ),
            query_embedding=vector(0.1),
            database="foodgraph",
            available_category_tags=tags,
        )
        self.assertEqual([row["code"] for row in context["candidates"]], ["anchor"])
        self.assertEqual(
            context["applied_filters"]["exact_category_tags"],
            ["en:chocolate-spreads"],
        )

    def test_offline_lexical_context_uses_the_local_fulltext_contract(self) -> None:
        driver = _SemanticDriver(
            [
                {
                    "code": "00000004",
                    "score": 1.0,
                    "semantic_score": 0.0,
                    "lexical_score": 2.1,
                    "declared_allergens": [],
                    "evidence": [],
                }
            ]
        )
        context = retrieve_lexical_context(
            driver,
            question="Find chocolate spread products",
            database="foodgraph",
        )
        self.assertEqual(context["candidates"][0]["code"], "00000004")
        self.assertTrue(context["fallback_used"])
        self.assertIn("offline fallback", context["applied_filters"]["retrieval_mode"])

    def test_explicit_allergen_constraints_are_filters_not_ranking_hints(self) -> None:
        rows = [
            {
                "code": "milk",
                "score": 0.70,
                "exact_allergen_match": 1,
                "declared_allergens": ["en:milk"],
                "evidence": [],
            },
            {
                "code": "unrelated",
                "score": 0.99,
                "exact_allergen_match": 0,
                "declared_allergens": [],
                "evidence": [],
            },
        ]
        positive = retrieve_semantic_context(
            _SemanticDriver(rows),
            question="Find products declaring milk",
            query_embedding=vector(0.1),
            database="foodgraph",
            available_allergen_tags=["en:milk"],
        )
        self.assertEqual([row["code"] for row in positive["candidates"]], ["milk"])
        self.assertEqual(
            positive["applied_filters"]["structural_filters"],
            "declared-allergen required",
        )

        negative = retrieve_semantic_context(
            _SemanticDriver(rows),
            question="Find products with no declared milk",
            query_embedding=vector(0.1),
            database="foodgraph",
            available_allergen_tags=["en:milk"],
        )
        self.assertEqual([row["code"] for row in negative["candidates"]], ["unrelated"])
        self.assertEqual(
            negative["applied_filters"]["structural_filters"],
            "declared-allergen excluded",
        )

    def test_multiple_allergens_preserve_and_or_semantics(self) -> None:
        rows = [
            {
                "code": "milk-only",
                "score": 0.9,
                "exact_allergen_match": 1,
                "declared_allergens": ["en:milk"],
                "evidence": [],
            },
            {
                "code": "both",
                "score": 0.8,
                "exact_allergen_match": 1,
                "declared_allergens": ["en:milk", "en:soybeans"],
                "evidence": [],
            },
        ]
        both = retrieve_semantic_context(
            _SemanticDriver(rows),
            question="Find products declaring milk and soy",
            query_embedding=vector(0.1),
            database="foodgraph",
            available_allergen_tags=["en:milk", "en:soybeans"],
        )
        self.assertEqual([row["code"] for row in both["candidates"]], ["both"])

        either = retrieve_semantic_context(
            _SemanticDriver(rows),
            question="Find products declaring milk or soy",
            query_embedding=vector(0.1),
            database="foodgraph",
            available_allergen_tags=["en:milk", "en:soybeans"],
        )
        self.assertEqual(
            [row["code"] for row in either["candidates"]],
            ["milk-only", "both"],
        )
        rendered = render_grounded_answer(either)
        self.assertIn("at least one of", rendered["answer"])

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
