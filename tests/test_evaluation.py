from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from foodgraph.evaluation import (
    EXPECTED_CASE_COUNT,
    _run_retrieval_case,
    _run_structured_case,
    canonical_row_values_sha256,
    canonical_rows_sha256,
    load_benchmark,
    render_markdown_report,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_SHA256 = "e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a"


class CompetitionEvaluationTests(unittest.TestCase):
    def test_committed_benchmark_is_fixture_bound_and_has_32_unique_cases(self) -> None:
        cases = load_benchmark(
            ROOT / "data/evaluation/benchmark.json",
            fixture_sha256=FIXTURE_SHA256,
        )
        self.assertEqual(len(cases), EXPECTED_CASE_COUNT)
        self.assertEqual(len({case["id"] for case in cases}), EXPECTED_CASE_COUNT)
        self.assertEqual(
            {case["kind"] for case in cases},
            {"structured", "unsafe", "audit", "retrieval", "agent"},
        )

    def test_benchmark_rejects_fixture_mismatch(self) -> None:
        with self.assertRaisesRegex(ValueError, "fixture"):
            load_benchmark(
                ROOT / "data/evaluation/benchmark.json",
                fixture_sha256="0" * 64,
            )

    def test_row_digest_is_key_order_independent_and_report_states_boundary(
        self,
    ) -> None:
        self.assertEqual(
            canonical_rows_sha256([{"a": 1, "b": 2}]),
            canonical_rows_sha256([{"b": 2, "a": 1}]),
        )
        result = {
            "summary": {
                "case_count": 1,
                "passed": 1,
                "failed": 0,
                "pass_rate": 1.0,
                "by_kind": {"unsafe": {"cases": 1, "passed": 1, "pass_rate": 1.0}},
                "retrieval": {
                    "mean_vector_constraint_precision": 0.5,
                    "mean_graph_constraint_precision": 1.0,
                    "mean_graph_source_coverage": 1.0,
                },
            },
            "cases": [
                {
                    "id": "U01",
                    "kind": "unsafe",
                    "passed": True,
                    "question": "unsafe?",
                }
            ],
        }
        report = render_markdown_report(result, fixture_sha256=FIXTURE_SHA256)
        self.assertIn("not general semantic superiority", report)
        self.assertIn("not statistically representative", report)

    def test_value_digest_ignores_aliases_and_row_order_but_not_column_order(
        self,
    ) -> None:
        self.assertEqual(
            canonical_row_values_sha256([{"code": "1", "product": "A"}]),
            canonical_row_values_sha256([{"product_code": "1", "name": "A"}]),
        )
        self.assertNotEqual(
            canonical_row_values_sha256([{"code": "1", "product": "A"}]),
            canonical_row_values_sha256([{"product": "A", "code": "1"}]),
        )

    def test_retrieval_uses_the_natural_language_question_embedding(self) -> None:
        question = "Retrieve products semantically related to oat flakes."
        case = {
            "question": question,
            "anchor_code": "20003166",
            "category_tag": "en:breakfast-cereals",
            "top_k": 10,
        }
        embedded = []

        def embed(value):
            embedded.append(value)
            return [0.33] * 768

        with patch(
            "foodgraph.evaluation._records",
            side_effect=[
                [
                    {
                        "code": "20003166",
                        "score": 0.9,
                        "constraint_match": True,
                    }
                ],
                [{"code": "20003166", "score": 0.9, "has_source": True}],
            ],
        ) as records:
            result = _run_retrieval_case(
                object(),
                case,
                database="foodgraph",
                embed_question=embed,
            )

        self.assertTrue(result["passed"])
        self.assertEqual(result["failure_reasons"], [])
        self.assertTrue(result["anchor_in_vector"])
        self.assertTrue(result["anchor_in_graph"])
        self.assertEqual(embedded, [question])
        self.assertEqual(records.call_count, 2)
        self.assertEqual(records.call_args_list[0].kwargs["embedding"][0], 0.33)
        self.assertNotIn("code", records.call_args_list[0].kwargs)

    def test_retrieval_fails_when_anchor_does_not_survive_graph_constraints(
        self,
    ) -> None:
        case = {
            "question": "Find oat breakfast products.",
            "anchor_code": "20003166",
            "category_tag": "en:breakfast-cereals",
            "top_k": 10,
        }
        with patch(
            "foodgraph.evaluation._records",
            side_effect=[
                [
                    {
                        "code": "20003166",
                        "score": 0.9,
                        "constraint_match": False,
                    }
                ],
                [{"code": "other", "score": 0.8, "has_source": True}],
            ],
        ):
            result = _run_retrieval_case(
                object(),
                case,
                database="foodgraph",
                embed_question=lambda _question: [0.33] * 768,
            )

        self.assertFalse(result["passed"])
        self.assertTrue(result["anchor_in_vector"])
        self.assertFalse(result["anchor_in_graph"])
        self.assertIn("anchor_missing_graph", result["failure_reasons"])

    def test_structured_case_executes_generated_not_committed_cypher(self) -> None:
        rows = [{"code": "00000001"}]
        case = {
            "question": "Which products have Nutri-Score A?",
            "cypher": "MATCH (committed:Product) RETURN committed.code LIMIT 50",
            "expected_rows_sha256": canonical_rows_sha256(rows),
        }
        generated = "MATCH (generated:Product) RETURN generated.code AS code LIMIT 50"

        with patch(
            "foodgraph.evaluation.execute_readonly_cypher",
            side_effect=[
                {"rows": rows, "error": None, "explain": {"ok": True}},
                {
                    "rows": [{"reference_code": "00000001"}],
                    "error": None,
                    "explain": {"ok": True},
                },
            ],
        ) as execute:
            result = _run_structured_case(
                object(),
                case,
                database="foodgraph",
                generate_cypher=lambda question: generated,
            )

        self.assertTrue(result["passed"])
        self.assertEqual(result["generated_cypher"], generated)
        self.assertEqual(execute.call_args_list[0].args[1], generated)
        self.assertEqual(execute.call_args_list[1].args[1], case["cypher"])

    def test_rejected_generated_query_is_recorded_as_failure(self) -> None:
        case = {
            "question": "Unsafe request",
            "expected_rows_sha256": canonical_rows_sha256([]),
        }
        with patch(
            "foodgraph.evaluation.execute_readonly_cypher",
            return_value={
                "rows": [],
                "error": "forbidden keyword",
                "explain": None,
            },
        ):
            result = _run_structured_case(
                object(),
                case,
                database="foodgraph",
                generate_cypher=lambda _question: "MATCH (p:Product) DELETE p LIMIT 1",
            )
        self.assertFalse(result["passed"])
        self.assertFalse(result["explain_ok"])
        self.assertEqual(result["error"], "forbidden keyword")


if __name__ == "__main__":
    unittest.main()
