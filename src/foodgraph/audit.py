"""Read-only provenance lookup and small demo evaluation helpers."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import asdict, dataclass
from typing import Any

from neo4j import unit_of_work


AUDIT_QUERY = """
MATCH (p:Product {code: $code})-[:HAS_FACT]->
      (f:Fact {predicate: 'declares_allergen'})-[:VALUE_NODE]->
      (a:Allergen {tag: $allergen_tag})
MATCH (f)-[:OBSERVED_IN]->(s:Source)
MATCH (f)-[:ATTRIBUTED_TO]->(g:Agent)
RETURN p.code AS code, f.id AS fact_id,
       a.tag AS declared_allergen, f.source_field AS source_field,
       s.url AS source_url, toString(s.captured_at) AS captured_at,
       s.off_last_modified_t AS source_modified_at,
       g.display_name AS source_agent, f.confidence AS confidence,
       f.confidence_kind AS confidence_kind
LIMIT 1
""".strip()


class EvidenceNotFound(LookupError):
    """Raised when a requested claim has no complete provenance trail."""


@dataclass(frozen=True)
class AuditEvidence:
    code: str
    fact_id: str
    declared_allergen: str
    source_field: str
    source_url: str
    captured_at: str
    source_modified_at: int
    source_agent: str
    confidence: float
    confidence_kind: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationRow:
    check: str
    passed: bool
    evidence: str


def evidence_from_record(record: Mapping[str, Any] | None) -> AuditEvidence:
    """Validate and shape one Neo4j audit record."""
    if record is None:
        raise EvidenceNotFound("No provenance evidence exists for that claim.")
    required = (
        "code",
        "fact_id",
        "declared_allergen",
        "source_field",
        "source_url",
        "captured_at",
        "source_modified_at",
        "source_agent",
        "confidence",
        "confidence_kind",
    )
    missing = [key for key in required if record.get(key) is None]
    if missing:
        raise EvidenceNotFound(
            "The provenance trail is incomplete: " + ", ".join(sorted(missing))
        )
    return AuditEvidence(
        code=str(record["code"]),
        fact_id=str(record["fact_id"]),
        declared_allergen=str(record["declared_allergen"]),
        source_field=str(record["source_field"]),
        source_url=str(record["source_url"]),
        captured_at=str(record["captured_at"]),
        source_modified_at=int(record["source_modified_at"]),
        source_agent=str(record["source_agent"]),
        confidence=float(record["confidence"]),
        confidence_kind=str(record["confidence_kind"]),
    )


def fetch_allergen_evidence(
    driver: Any,
    *,
    code: str,
    allergen_tag: str,
    database: str = "foodgraph",
) -> AuditEvidence:
    """Read one product/allergen provenance trail from local FoodGraph."""
    if database != "foodgraph":
        raise ValueError("FoodGraph demo queries may target only database 'foodgraph'.")
    if not code.isascii() or not code.isdigit() or not 8 <= len(code) <= 14:
        raise ValueError("Product code must contain 8-14 ASCII digits.")
    if not allergen_tag.startswith("en:"):
        raise ValueError("Allergen tag must be a normalized English taxonomy tag.")

    @unit_of_work(timeout=5.0)
    def read(tx: Any) -> Mapping[str, Any] | None:
        result = tx.run(
            AUDIT_QUERY,
            code=code,
            allergen_tag=allergen_tag,
        )
        record = result.single(strict=False)
        return None if record is None else dict(record)

    with driver.session(database=database) as session:
        return evidence_from_record(session.execute_read(read))


def render_audit(evidence: AuditEvidence) -> str:
    """Render current graph evidence without adding unsupported claims."""
    return (
        f"Product {evidence.code} declares {evidence.declared_allergen} in this "
        f"snapshot. Fact {evidence.fact_id} was copied from "
        f"{evidence.source_field} at {evidence.captured_at}; source: "
        f"{evidence.source_url}; agent: {evidence.source_agent}; extraction "
        f"confidence: {evidence.confidence:.2f} ({evidence.confidence_kind})."
    )


def render_direct_audit(evidence: AuditEvidence) -> str:
    """Render the compact non-agentic answer for the Audit page."""
    return (
        f"Product {evidence.code} declares {evidence.declared_allergen} in this "
        f"snapshot. The declaration was captured from {evidence.source_field} at "
        f"{evidence.captured_at}; confidence: {evidence.confidence:.0%}."
    )


def evaluate_demo(
    *,
    retrieved_codes: Collection[str],
    answer_codes: Collection[str],
    generated_cypher: str,
    cypher_is_read_only: bool,
    audit_evidence: AuditEvidence | None,
) -> tuple[EvaluationRow, EvaluationRow, EvaluationRow]:
    """Return the three visible pass/fail rows used at the end of the demo."""
    retrieved = set(retrieved_codes)
    answered = set(answer_codes)
    unsupported = sorted(answered - retrieved)
    grounded = not unsupported and bool(answered)
    query_safe = bool(generated_cypher.strip()) and cypher_is_read_only
    auditable = bool(
        audit_evidence
        and audit_evidence.source_url.startswith("https://")
        and audit_evidence.captured_at
        and audit_evidence.fact_id
    )
    return (
        EvaluationRow(
            "Grounded IDs",
            grounded,
            "all answer product IDs occur in retrieval"
            if grounded
            else "unsupported product IDs: "
            + (", ".join(unsupported) or "none returned"),
        ),
        EvaluationRow(
            "Visible read-only Cypher",
            query_safe,
            "query displayed and accepted by guard"
            if query_safe
            else "query missing or rejected",
        ),
        EvaluationRow(
            "Source and time",
            auditable,
            "fact links to source URL and capture time"
            if auditable
            else "complete provenance evidence missing",
        ),
    )
