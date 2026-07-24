from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from foodgraph.query import (
    CANONICAL_TEXT2CYPHER_QUESTION,
    REVIEWED_CANONICAL_CYPHER,
    _generate_direct_cypher,
    compile_query_plan,
    execute_readonly_cypher,
    generate_cypher,
    load_reviewed_cypher_fallback,
    run_text2cypher,
    strip_cypher_fence,
    validate_cypher,
)


class _Message:
    def __init__(self, content):
        self.content = content


class _Choice:
    def __init__(self, content):
        self.message = _Message(content)


class _Response:
    def __init__(self, content):
        self.choices = [_Choice(content)]


class _Completions:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _Response(next(self.responses))


class _Client:
    def __init__(self, responses):
        self.chat = type("Chat", (), {"completions": _Completions(responses)})()


class _Record(dict):
    def data(self):
        return dict(self)


class _Summary:
    plan = {"operatorType": "ProduceResults"}


class _Result:
    def __init__(self, rows=()):
        self.rows = [_Record(row) for row in rows]

    def consume(self):
        return _Summary()

    def __iter__(self):
        return iter(self.rows)


class _Transaction:
    def __init__(self, calls):
        self.calls = calls

    def run(self, query, **parameters):
        self.calls.append((query, parameters))
        if query.startswith("EXPLAIN "):
            return _Result()
        return _Result([{"brand": "demo", "product_count": 2}])


class _Session:
    def __init__(self, calls):
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute_read(self, callback):
        return callback(_Transaction(self.calls))


class _Driver:
    def __init__(self):
        self.calls = []
        self.databases = []

    def session(self, *, database):
        self.databases.append(database)
        return _Session(self.calls)


class QueryGuardTests(unittest.TestCase):
    def test_generation_gets_one_bounded_repair_after_local_rejection(self) -> None:
        client = _Client(
            [
                "MATCH (p:Product) RETURN p.name AS product",
                "MATCH (p:Product) RETURN p.name AS product ORDER BY product LIMIT 20",
            ]
        )
        generated = _generate_direct_cypher(
            client, model="test", question="List products"
        )
        self.assertTrue(validate_cypher(generated)["valid"])
        self.assertEqual(len(client.chat.completions.calls), 2)
        self.assertIn(
            "query must end with a literal LIMIT",
            client.chat.completions.calls[1]["messages"][0]["content"],
        )

    def test_valid_generation_is_not_called_twice(self) -> None:
        client = _Client(
            [
                json.dumps(
                    {
                        "intent": "product_allergen",
                        "tag": "milk",
                        "grade": None,
                        "threshold": None,
                        "minimum": None,
                    }
                )
            ]
        )
        generated = generate_cypher(
            client, model="test", question="Which products declare milk?"
        )
        self.assertTrue(validate_cypher(generated)["valid"])
        self.assertIn("en:milk", generated)
        self.assertIn("DECLARES_ALLERGEN", generated)
        self.assertEqual(len(client.chat.completions.calls), 1)
        self.assertEqual(
            client.chat.completions.calls[0]["response_format"]["type"],
            "json_schema",
        )

    def test_invalid_plan_uses_the_strict_direct_generator(self) -> None:
        client = _Client(
            [
                "not-json",
                "MATCH (p:Product) RETURN p.code AS code ORDER BY code LIMIT 20",
            ]
        )
        generated = generate_cypher(client, model="test", question="List product codes")
        self.assertTrue(validate_cypher(generated)["valid"])
        self.assertEqual(len(client.chat.completions.calls), 2)
        self.assertNotIn("response_format", client.chat.completions.calls[1])

    def test_schema_guided_compiler_covers_supported_query_families(self) -> None:
        cases = [
            ({"intent": "product_nutriscore", "grade": "A"}, "nutriscore_grade"),
            ({"intent": "brand_min_products", "minimum": 3}, "product_count >= 3"),
            ({"intent": "product_allergen", "tag": "milk"}, "en:milk"),
            (
                {"intent": "product_category_nutriscore", "tag": "breakfast cereals"},
                "en:breakfast-cereals",
            ),
            ({"intent": "product_ingredient", "tag": "hazelnut"}, "CONTAINS"),
            ({"intent": "brand_ab_without_palm_oil"}, "en:palm-oil"),
            ({"intent": "product_label", "tag": "organic"}, "HAS_LABEL"),
            (
                {"intent": "product_protein_threshold", "threshold": 10},
                "proteins_100g >= 10",
            ),
            ({"intent": "additive_frequency"}, "CONTAINS_ADDITIVE"),
            ({"intent": "product_fact_source"}, "OBSERVED_IN"),
        ]
        for plan, marker in cases:
            with self.subTest(intent=plan["intent"]):
                cypher = compile_query_plan(plan, question="at least 3 products")
                self.assertTrue(validate_cypher(cypher)["valid"])
                self.assertIn(marker, cypher)

    def test_explicit_number_word_overrides_an_incorrect_planner_slot(self) -> None:
        cypher = compile_query_plan(
            {"intent": "brand_min_products", "minimum": 1},
            question="Which brands have at least two products?",
        )
        self.assertIn("product_count >= 2", cypher)

    def test_unrelated_number_does_not_override_product_minimum(self) -> None:
        cypher = compile_query_plan(
            {"intent": "brand_min_products", "minimum": 2},
            question="In 2025, which brands have at least two products?",
        )
        self.assertIn("product_count >= 2", cypher)
        self.assertNotIn("product_count >= 2025", cypher)

    def test_schema_guided_compiler_rejects_unsafe_slots_and_unknown_intents(
        self,
    ) -> None:
        cases = [
            {"intent": "product_allergen", "tag": "milk'}) MATCH (n"},
            {"intent": "product_nutriscore", "grade": "z"},
            {"intent": "product_protein_threshold", "threshold": 1000},
            {"intent": "unsupported"},
            {"intent": "delete_everything"},
        ]
        for plan in cases:
            with self.subTest(plan=plan):
                with self.assertRaises(ValueError):
                    compile_query_plan(plan, question="unsupported")

    def test_reviewed_query_is_allowed(self) -> None:
        decision = validate_cypher(REVIEWED_CANONICAL_CYPHER)
        self.assertTrue(decision["valid"], decision)
        count_all = validate_cypher(
            "MATCH (p:Product) RETURN count(*) AS product_count LIMIT 1"
        )
        self.assertTrue(count_all["valid"], count_all)

    def test_whole_fence_is_normalized(self) -> None:
        fenced = f"```cypher\n{REVIEWED_CANONICAL_CYPHER}\n```"
        self.assertEqual(strip_cypher_fence(fenced), REVIEWED_CANONICAL_CYPHER)
        self.assertTrue(validate_cypher(fenced)["valid"])

    def test_adversarial_queries_are_rejected(self) -> None:
        cases = {
            "write": "MATCH (p:Product) DELETE p RETURN p LIMIT 1",
            "cypher 25 insert": "MATCH (p:Product) INSERT (:Product {code: '99999999'}) RETURN p LIMIT 1",
            "procedure": "MATCH (p:Product) CALL db.labels() RETURN p LIMIT 1",
            "semicolon": "MATCH (p:Product) RETURN p LIMIT 1; MATCH (n) RETURN n LIMIT 1",
            "line comment": "MATCH (p:Product) RETURN p // hidden\nLIMIT 1",
            "block comment": "MATCH (p:Product) /* hidden */ RETURN p LIMIT 1",
            "unknown label": "MATCH (p:Password) RETURN p LIMIT 1",
            "unknown property": "MATCH (p:Product) RETURN p.secret LIMIT 1",
            "untyped node": "MATCH (p:Product), (n) RETURN n LIMIT 1",
            "parameter limit": "MATCH (p:Product) RETURN p.code LIMIT $limit",
            "large limit": "MATCH (p:Product) RETURN p.code LIMIT 51",
            "backtick": "MATCH (p:`Product`) RETURN p LIMIT 1",
            "namespaced function": "MATCH (p:Product) RETURN apoc.text.join([p.code], ',') LIMIT 1",
            "property enumeration": "MATCH (p:Product) RETURN properties(p) LIMIT 1",
            "key enumeration": "MATCH (p:Product) RETURN keys(p) LIMIT 1",
            "map projection enumeration": "MATCH (p:Product) RETURN p{.*} LIMIT 1",
            "extended map projection enumeration": (
                "MATCH (p:Product) RETURN p{.*, code: 1} LIMIT 1"
            ),
            "dynamic property": "MATCH (p:Product) RETURN p['foodgraph_project'] LIMIT 1",
            "parameterized dynamic property": "MATCH (p:Product) RETURN p[$property] LIMIT 1",
            "expression dynamic property": (
                "MATCH (p:Product) RETURN coalesce(p,p)['foodgraph_project'] LIMIT 1"
            ),
            "whole node": "MATCH (p:Product) RETURN p AS product LIMIT 1",
            "whole node collection": (
                "MATCH (p:Product) RETURN collect(p) AS products LIMIT 1"
            ),
            "whole relationship": (
                "MATCH (p:Product)-[r:CONTAINS]->(i:Ingredient) "
                "RETURN r AS relationship LIMIT 1"
            ),
            "relationship property": (
                "MATCH (p:Product)-[:IN_CATEGORY {tag: 'en:cereal'}]->"
                "(c:Category) RETURN p.code AS code ORDER BY code LIMIT 20"
            ),
            "bounded relationship list": (
                "MATCH (p:Product)-[r*1..2]->(i:Ingredient) "
                "RETURN r AS relationships LIMIT 1"
            ),
            "whole path": (
                "MATCH path=(p:Product)-[:CONTAINS]->(i:Ingredient) "
                "RETURN path AS evidence_path LIMIT 1"
            ),
            "internal embedding": (
                "MATCH (p:Product) RETURN p.embedding AS embedding LIMIT 1"
            ),
            "label property mismatch": (
                "MATCH (a:Allergen) RETURN a.name AS name LIMIT 1"
            ),
            "label map property mismatch": (
                "MATCH (c:Category {name: 'cereal'}) RETURN c.tag AS category LIMIT 1"
            ),
            "huge range": (
                "UNWIND range(1, 1000000000) AS value "
                "MATCH (p:Product) RETURN value AS value LIMIT 1"
            ),
            "unbounded path": (
                "MATCH (p:Product)-[*]-(:Brand) RETURN p.code AS code LIMIT 1"
            ),
            "deep path": (
                "MATCH (p:Product)-[*1..100]-(:Brand) RETURN p.code AS code LIMIT 1"
            ),
        }
        for name, query in cases.items():
            with self.subTest(name=name):
                self.assertFalse(validate_cypher(query)["valid"])

    def test_reviewed_fallback_loader_is_question_and_fixture_bound(self) -> None:
        artifact = {
            "canonical_question": "canonical CQ1",
            "canonical_text2cypher_question": CANONICAL_TEXT2CYPHER_QUESTION,
            "dimension": 768,
            "fixture_sha256": "a" * 64,
            "model": "nomic-embed-text",
            "query_embedding": [0.0] * 768,
            "cypher": REVIEWED_CANONICAL_CYPHER,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "fallbacks.json")
            path.write_text(json.dumps(artifact), encoding="utf-8")
            self.assertEqual(
                load_reviewed_cypher_fallback(
                    path,
                    question=CANONICAL_TEXT2CYPHER_QUESTION,
                    fixture_sha256="a" * 64,
                    model="nomic-embed-text",
                ),
                REVIEWED_CANONICAL_CYPHER,
            )
            with self.assertRaises(ValueError):
                load_reviewed_cypher_fallback(
                    path,
                    question=CANONICAL_TEXT2CYPHER_QUESTION,
                    fixture_sha256="b" * 64,
                    model="nomic-embed-text",
                )

    def test_invalid_query_never_opens_driver_session(self) -> None:
        class NoDriver:
            def session(self, **_kwargs):
                raise AssertionError("unsafe query reached database")

        result = execute_readonly_cypher(
            NoDriver(),
            "MATCH (p:Product) DELETE p RETURN p LIMIT 1",
            database="foodgraph",
            display=None,
        )
        self.assertIsNotNone(result["error"])
        self.assertIsNone(result["explain"])

    def test_cross_graph_recipe_path_is_read_only_and_allowlisted(self) -> None:
        decision = validate_cypher(
            "MATCH (r:ExternalRecipe)-[:HAS_VERSION]->"
            "(v:ExternalRecipeVersion)-[:USES]->(c:IngredientConcept)-"
            "[:MATCHES_FOODGRAPH_INGREDIENT]->(i:Ingredient) "
            "RETURN r.id AS recipe_id, r.title AS recipe, i.tag AS ingredient "
            "ORDER BY recipe LIMIT 20"
        )
        self.assertTrue(decision["valid"], decision["error"])

    def test_execution_errors_do_not_expose_driver_details(self) -> None:
        class FailingDriver:
            def session(self, **_kwargs):
                raise RuntimeError("password=hunter2 host=private.example")

        result = execute_readonly_cypher(
            FailingDriver(),
            "MATCH (p:Product) RETURN p.code AS code LIMIT 1",
            database="foodgraph",
            display=None,
        )
        self.assertEqual(
            result["error"], "query failed during EXPLAIN or read execution"
        )
        self.assertNotIn("hunter2", result["error"])
        self.assertNotIn("private.example", result["error"])

    def test_explain_precedes_read_execution(self) -> None:
        driver = _Driver()
        displayed = []
        result = execute_readonly_cypher(
            driver,
            REVIEWED_CANONICAL_CYPHER,
            database="foodgraph",
            display=displayed.append,
        )
        self.assertIsNone(result["error"])
        self.assertEqual(displayed, [REVIEWED_CANONICAL_CYPHER])
        self.assertTrue(driver.calls[0][0].startswith("EXPLAIN "))
        self.assertFalse(driver.calls[1][0].startswith("EXPLAIN "))
        self.assertEqual(result["rows"][0]["brand"], "demo")

    def test_canonical_generation_failure_uses_labeled_reviewed_fallback(self) -> None:
        driver = _Driver()
        displayed = []
        result = run_text2cypher(
            driver,
            question=CANONICAL_TEXT2CYPHER_QUESTION,
            generator=lambda _question: (_ for _ in ()).throw(ConnectionError()),
            database="foodgraph",
            display=displayed.append,
        )
        self.assertTrue(result["fallback_used"])
        self.assertIn("generation unavailable", result["fallback_reason"])
        self.assertEqual(displayed, [REVIEWED_CANONICAL_CYPHER])
        self.assertIsNone(result["error"])

    def test_normalized_canonical_question_uses_reviewed_fallback(self) -> None:
        result = run_text2cypher(
            _Driver(),
            question="  " + CANONICAL_TEXT2CYPHER_QUESTION.upper() + "  ",
            generator=lambda _question: (_ for _ in ()).throw(ConnectionError()),
            database="foodgraph",
            display=None,
        )
        self.assertTrue(result["fallback_used"])
        self.assertIsNone(result["error"])

    def test_noncanonical_generation_failure_has_no_fallback(self) -> None:
        result = run_text2cypher(
            _Driver(),
            question="unreviewed question",
            generator=lambda _question: (_ for _ in ()).throw(ConnectionError()),
            database="foodgraph",
            display=None,
        )
        self.assertFalse(result["fallback_used"])
        self.assertIn("generation unavailable", result["error"])


if __name__ == "__main__":
    unittest.main()
