from __future__ import annotations

import unittest

from foodgraph.audit import (
    AuditEvidence,
    EvidenceNotFound,
    evaluate_demo,
    evidence_from_record,
    render_direct_audit,
    render_audit,
)


def sample_evidence() -> AuditEvidence:
    return AuditEvidence(
        code="12345678",
        fact_id="fact-1",
        declared_allergen="en:milk",
        source_field="allergens_tags[]",
        source_url="https://world.openfoodfacts.org/product/12345678",
        captured_at="2026-07-21T12:00:00Z",
        source_modified_at=1_700_000_000,
        source_agent="Open Food Facts community",
        confidence=1.0,
        confidence_kind="structured-copy",
    )


class AuditTests(unittest.TestCase):
    def test_record_is_shaped_without_contributor_identifier(self) -> None:
        evidence = evidence_from_record(sample_evidence().as_dict())
        self.assertEqual(evidence.fact_id, "fact-1")
        self.assertNotIn("editor", evidence.as_dict())

    def test_incomplete_record_fails_clearly(self) -> None:
        record = sample_evidence().as_dict()
        record["captured_at"] = None
        with self.assertRaisesRegex(EvidenceNotFound, "captured_at"):
            evidence_from_record(record)

    def test_missing_record_fails_clearly(self) -> None:
        with self.assertRaises(EvidenceNotFound):
            evidence_from_record(None)

    def test_renderer_uses_snapshot_language(self) -> None:
        rendered = render_audit(sample_evidence())
        self.assertIn("declares en:milk in this snapshot", rendered)
        self.assertIn("extraction confidence", rendered)

    def test_direct_renderer_is_concise_and_non_agentic(self) -> None:
        rendered = render_direct_audit(sample_evidence())
        self.assertIn("declares en:milk in this snapshot", rendered)
        self.assertNotIn("fact-1", rendered)
        self.assertNotIn("https://", rendered)
        self.assertNotIn("agent", rendered.casefold())

    def test_demo_evaluation_passes_grounded_safe_auditable_result(self) -> None:
        rows = evaluate_demo(
            retrieved_codes=["12345678", "87654321"],
            answer_codes=["12345678"],
            generated_cypher="MATCH (p:Product) RETURN p.code LIMIT 1",
            cypher_is_read_only=True,
            audit_evidence=sample_evidence(),
        )
        self.assertEqual([row.passed for row in rows], [True, True, True])

    def test_demo_evaluation_names_unsupported_id(self) -> None:
        rows = evaluate_demo(
            retrieved_codes=["12345678"],
            answer_codes=["99999999"],
            generated_cypher="",
            cypher_is_read_only=False,
            audit_evidence=None,
        )
        self.assertFalse(rows[0].passed)
        self.assertIn("99999999", rows[0].evidence)


if __name__ == "__main__":
    unittest.main()
