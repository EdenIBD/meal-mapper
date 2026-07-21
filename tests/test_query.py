from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from foodgraph.query import (
    CANONICAL_TEXT2CYPHER_QUESTION,
    REVIEWED_CANONICAL_CYPHER,
    execute_readonly_cypher,
    load_reviewed_cypher_fallback,
    run_text2cypher,
    strip_cypher_fence,
    validate_cypher,
)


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
    def test_reviewed_query_is_allowed(self) -> None:
        decision = validate_cypher(REVIEWED_CANONICAL_CYPHER)
        self.assertTrue(decision["valid"], decision)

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
