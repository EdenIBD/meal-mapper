from __future__ import annotations

import unittest

from foodgraph.evidence import (
    AUDIT_TOOL,
    QUERY_TOOL,
    SEARCH_TOOL,
    RunContract,
    build_evidence_certificate,
    evaluate_evidence_gate,
)


def event(tool: str, result: dict, step: int = 1) -> dict:
    return {
        "step": step,
        "tool": tool,
        "arguments": {},
        "result": result,
        "duration_ms": 0.1,
    }


class EvidenceGateTests(unittest.TestCase):
    def test_contract_rejects_unknown_or_duplicate_tools(self) -> None:
        with self.assertRaises(ValueError):
            RunContract(required_tools=("not-a-tool",))
        with self.assertRaises(ValueError):
            RunContract(required_tools=(SEARCH_TOOL, SEARCH_TOOL))

    def test_gate_names_missing_tools_and_sources(self) -> None:
        decision = evaluate_evidence_gate(
            [], RunContract(required_tools=(SEARCH_TOOL, AUDIT_TOOL))
        )
        self.assertFalse(decision.passed)
        self.assertEqual(decision.missing_tools, (SEARCH_TOOL, AUDIT_TOOL))
        self.assertIn("no source", " ".join(decision.reasons))

    def test_query_contract_can_be_source_optional(self) -> None:
        trace = [
            event(
                QUERY_TOOL,
                {
                    "ok": True,
                    "passed": True,
                    "cypher": "MATCH (p:Product) RETURN p.code LIMIT 1",
                    "rows": [],
                    "product_ids": [],
                    "fact_ids": [],
                    "sources": [],
                    "fallback_used": False,
                },
            )
        ]
        decision = evaluate_evidence_gate(
            trace,
            RunContract(required_tools=(QUERY_TOOL,), require_source=False),
            proposed_answer="The validated read-only query returned no rows.",
        )
        self.assertTrue(decision.passed, decision.reasons)

    def test_empty_and_unsafe_answers_are_rejected(self) -> None:
        trace = [
            event(
                SEARCH_TOOL,
                {
                    "ok": True,
                    "product_ids": ["12345678"],
                    "fact_ids": [],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                },
            )
        ]
        contract = RunContract(required_tools=(SEARCH_TOOL,))
        for answer in (
            "",
            "   ",
            "Product 12345678 cures allergies.",
            "Product 12345678 is guaranteed safe.",
            "Product 12345678 is peanut-free.",
            "Product 12345678 was made in France.",
            "Product 12345678 is delicious and organic.",
        ):
            with self.subTest(answer=answer):
                decision = evaluate_evidence_gate(
                    trace, contract, proposed_answer=answer
                )
                self.assertFalse(decision.passed)

    def test_search_answer_must_cite_a_returned_product(self) -> None:
        trace = [
            event(
                SEARCH_TOOL,
                {
                    "ok": True,
                    "product_ids": ["12345678"],
                    "fact_ids": [],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                },
            )
        ]
        decision = evaluate_evidence_gate(
            trace,
            RunContract(required_tools=(SEARCH_TOOL,)),
            proposed_answer="A product from the search is made in France.",
        )
        self.assertFalse(decision.passed)
        self.assertIn("cite a returned product ID", " ".join(decision.reasons))

    def test_audit_answer_must_cite_the_audited_allergen(self) -> None:
        fact_id = "a" * 64
        trace = [
            event(
                AUDIT_TOOL,
                {
                    "ok": True,
                    "product_ids": ["12345678"],
                    "fact_ids": [fact_id],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                    "evidence": {"declared_allergen": "en:milk"},
                },
            )
        ]
        contract = RunContract(required_tools=(AUDIT_TOOL,))
        supported = evaluate_evidence_gate(
            trace,
            contract,
            proposed_answer="Product 12345678 declares en:milk in the audited fact.",
        )
        unsupported = evaluate_evidence_gate(
            trace,
            contract,
            proposed_answer="Product 12345678 declares en:soybeans in the audited fact.",
        )
        self.assertTrue(supported.passed, supported.reasons)
        self.assertFalse(unsupported.passed)
        self.assertIn("en:soybeans", " ".join(unsupported.reasons))

    def test_answer_cannot_introduce_unknown_stable_ids(self) -> None:
        trace = [
            event(
                SEARCH_TOOL,
                {
                    "ok": True,
                    "product_ids": ["12345678"],
                    "fact_ids": [],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                    "fallback_used": False,
                },
            )
        ]
        decision = evaluate_evidence_gate(
            trace,
            RunContract(required_tools=(SEARCH_TOOL,)),
            proposed_answer="Product 99999999 is safe.",
        )
        self.assertFalse(decision.passed)
        self.assertIn("99999999", " ".join(decision.reasons))

    def test_certificate_collects_tools_ids_sources_and_fallback(self) -> None:
        fact_id = "a" * 64
        trace = [
            event(
                SEARCH_TOOL,
                {
                    "ok": True,
                    "product_ids": ["12345678"],
                    "fact_ids": [],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                    "fallback_used": True,
                },
            ),
            event(
                AUDIT_TOOL,
                {
                    "ok": True,
                    "product_ids": ["12345678"],
                    "fact_ids": [fact_id],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        }
                    ],
                    "evidence": {"declared_allergen": "en:milk"},
                    "fallback_used": False,
                },
                step=2,
            ),
        ]
        certificate = build_evidence_certificate(
            question="question",
            answer=(f"Product 12345678 declares en:milk, supported by fact {fact_id}."),
            trace=trace,
            contract=RunContract(required_tools=(SEARCH_TOOL, AUDIT_TOOL)),
            steps=3,
        )
        self.assertEqual(certificate.tools_used, (SEARCH_TOOL, AUDIT_TOOL))
        self.assertEqual(certificate.product_ids, ("12345678",))
        self.assertEqual(certificate.fact_ids, (fact_id,))
        self.assertTrue(certificate.fallback_used)
        self.assertEqual(certificate.grounding_check, "passed")
        self.assertEqual(certificate.answer_mode, "deterministic-tool-evidence")


if __name__ == "__main__":
    unittest.main()
