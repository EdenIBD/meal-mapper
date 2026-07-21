"""Fixture-bound embeddings and grounded Neo4j vector retrieval."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EMBEDDING_DIMENSION = 768
EMBEDDING_INDEX = "product_embedding"
CANONICAL_GRAPHRAG_QUESTION = (
    "Find breakfast products similar to a chocolate-hazelnut spread with no "
    "declared palm-oil marker in this snapshot, then show allergens, brand, "
    "Nutri-Score, and evidence."
)

GROUNDED_RETRIEVAL_CYPHER = """
MATCH (p:Product)
  SEARCH p IN (VECTOR INDEX product_embedding FOR $query_embedding LIMIT $candidate_count) SCORE AS score
WHERE NOT EXISTS {
  MATCH (p)-[:CONTAINS]->(:Ingredient {tag: 'en:palm-oil'})
}
MATCH (p)-[:IN_CATEGORY]->(c:Category)
WHERE c.tag IN $breakfast_category_tags
OPTIONAL MATCH (p)-[:MADE_BY]->(b:Brand)
OPTIONAL MATCH (p)-[:DECLARES_ALLERGEN]->(a:Allergen)
OPTIONAL MATCH (p)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->(s:Source)
WHERE f.predicate IN ['brand', 'nutriscore_grade', 'declares_allergen']
OPTIONAL MATCH (f)-[:VALUE_NODE]->(value_node)
OPTIONAL MATCH (f)-[:ATTRIBUTED_TO]->(source_agent:Agent)
RETURN p.code AS code, p.name AS product, p.nutriscore_grade AS nutriscore,
       score, collect(DISTINCT b.tag) AS brands,
       collect(DISTINCT a.tag) AS declared_allergens,
       collect(DISTINCT {
         fact_id: f.id,
         predicate: f.predicate,
         value: coalesce(value_node.tag, f.value_text, toString(f.value_number)),
         source_id: s.id,
         source_field: f.source_field,
         source_url: s.url,
         captured_at: s.captured_at,
         source_agent: source_agent.id
       }) AS evidence
ORDER BY score DESC
LIMIT 5
""".strip()


class EmbeddingContractError(ValueError):
    """Raised before any graph write when an embedding artifact is invalid."""


def build_embedding_text(product: Mapping[str, Any]) -> str:
    """Build the stable text projection documented by the graph contract."""

    name = str(product["product_name"]).strip()
    if not name:
        raise EmbeddingContractError("product_name must be non-empty")

    lines = [f"product: {name}"]
    for field, label in (
        ("brands_tags", "brands"),
        ("categories_tags", "categories"),
        ("ingredients_tags", "ingredients"),
        ("additives_tags", "additives"),
        ("labels_tags", "labels"),
    ):
        values = sorted(str(value) for value in product.get(field, ()))
        if values:
            lines.append(f"{label}: {', '.join(values)}")
    grade = product.get("nutriscore_grade")
    if grade is not None:
        lines.append(f"nutriscore: {grade}")
    return "\n".join(lines)


def validate_embedding(
    vector: Sequence[float], *, field: str = "embedding"
) -> list[float]:
    if (
        not isinstance(vector, Sequence)
        or isinstance(vector, (str, bytes))
        or len(vector) != EMBEDDING_DIMENSION
    ):
        raise EmbeddingContractError(
            f"{field} must contain exactly {EMBEDDING_DIMENSION} numbers"
        )
    validated: list[float] = []
    for index, value in enumerate(vector):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise EmbeddingContractError(f"{field}[{index}] is not a number")
        number = float(value)
        if not math.isfinite(number):
            raise EmbeddingContractError(f"{field}[{index}] is not finite")
        validated.append(number)
    return validated


def build_embedding_artifact(
    products: Sequence[Mapping[str, Any]],
    vectors: Sequence[Sequence[float]],
    *,
    fixture_sha256: str,
    model: str,
    generated_at: str | None = None,
) -> dict[str, Any]:
    if len(products) != len(vectors):
        raise EmbeddingContractError("product and vector counts differ")
    if not model:
        raise EmbeddingContractError("embedding model must be non-empty")
    rows = []
    for product, vector in sorted(
        zip(products, vectors, strict=True), key=lambda item: str(item[0]["code"])
    ):
        rows.append(
            {
                "code": str(product["code"]),
                "embedding": validate_embedding(
                    vector, field=f"embedding[{product['code']}]"
                ),
            }
        )
    return {
        "dimension": EMBEDDING_DIMENSION,
        "fixture_sha256": fixture_sha256,
        "generated_at": generated_at
        or datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "model": model,
        "vectors": rows,
    }


def validate_embedding_artifact(
    artifact: Mapping[str, Any],
    *,
    expected_codes: Iterable[str],
    fixture_sha256: str,
    model: str,
) -> list[dict[str, Any]]:
    expected_root_keys = {
        "dimension",
        "fixture_sha256",
        "generated_at",
        "model",
        "vectors",
    }
    if set(artifact) != expected_root_keys:
        raise EmbeddingContractError(
            "embedding artifact root keys do not match contract"
        )
    if artifact.get("dimension") != EMBEDDING_DIMENSION:
        raise EmbeddingContractError("embedding artifact dimension mismatch")
    if artifact.get("fixture_sha256") != fixture_sha256:
        raise EmbeddingContractError("embedding artifact fixture SHA-256 mismatch")
    if artifact.get("model") != model:
        raise EmbeddingContractError("embedding artifact model mismatch")
    generated_at = artifact.get("generated_at")
    if not isinstance(generated_at, str):
        raise EmbeddingContractError("embedding artifact generated_at is invalid")
    try:
        datetime.strptime(generated_at, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError as error:
        raise EmbeddingContractError(
            "embedding artifact generated_at must be UTC to whole seconds"
        ) from error
    raw_rows = artifact.get("vectors")
    if not isinstance(raw_rows, list):
        raise EmbeddingContractError("embedding artifact vectors must be a list")

    rows: list[dict[str, Any]] = []
    for index, row in enumerate(raw_rows):
        if not isinstance(row, Mapping) or set(row) != {"code", "embedding"}:
            raise EmbeddingContractError(f"vectors[{index}] has invalid keys")
        code = row["code"]
        if not isinstance(code, str):
            raise EmbeddingContractError(f"vectors[{index}].code must be a string")
        rows.append(
            {
                "code": code,
                "embedding": validate_embedding(
                    row["embedding"], field=f"vectors[{index}].embedding"
                ),
            }
        )

    codes = [row["code"] for row in rows]
    if codes != sorted(codes) or len(codes) != len(set(codes)):
        raise EmbeddingContractError(
            "embedding product codes must be unique and sorted"
        )
    if set(codes) != {str(code) for code in expected_codes}:
        raise EmbeddingContractError(
            "embedding product-code set does not match products.json"
        )
    return rows


def load_embedding_artifact(
    path: str | Path,
    *,
    expected_codes: Iterable[str],
    fixture_sha256: str,
    model: str,
) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        artifact = json.load(handle)
    if not isinstance(artifact, Mapping):
        raise EmbeddingContractError("embedding artifact root must be an object")
    return validate_embedding_artifact(
        artifact,
        expected_codes=expected_codes,
        fixture_sha256=fixture_sha256,
        model=model,
    )


def generate_embeddings(
    client: Any,
    products: Sequence[Mapping[str, Any]],
    *,
    model: str,
    batch_size: int = 32,
) -> list[list[float]]:
    """Call an OpenAI-compatible embedding client in stable product order."""

    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    ordered = sorted(products, key=lambda product: str(product["code"]))
    if list(products) != ordered:
        raise EmbeddingContractError("products must be sorted by code before embedding")
    texts = [build_embedding_text(product) for product in ordered]
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        response = client.embeddings.create(
            model=model, input=texts[start : start + batch_size]
        )
        batch = sorted(response.data, key=lambda item: item.index)
        if len(batch) != len(texts[start : start + batch_size]):
            raise EmbeddingContractError(
                "embedding endpoint returned the wrong batch size"
            )
        if [item.index for item in batch] != list(range(len(batch))):
            raise EmbeddingContractError(
                "embedding endpoint returned invalid item indexes"
            )
        vectors.extend(validate_embedding(item.embedding) for item in batch)
    return vectors


def import_embeddings(
    driver: Any,
    rows: Sequence[Mapping[str, Any]],
    *,
    fixture_sha256: str,
    model: str,
    database: str,
    batch_size: int = 50,
) -> int:
    """Validate graph/index compatibility, then set only embedding properties."""

    if database != "foodgraph":
        raise EmbeddingContractError(
            "embedding import is restricted to database 'foodgraph'"
        )
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    if len(fixture_sha256) != 64 or any(
        character not in "0123456789abcdef" for character in fixture_sha256
    ):
        raise EmbeddingContractError(
            "fixture_sha256 must be 64 lowercase hex characters"
        )
    validated = [
        {"code": str(row["code"]), "embedding": validate_embedding(row["embedding"])}
        for row in rows
    ]
    if len({row["code"] for row in validated}) != len(validated):
        raise EmbeddingContractError("duplicate embedding product code")

    with driver.session(database=database) as session:
        metadata = session.execute_read(
            lambda tx: tx.run(
                "MATCH (m:FoodGraphMetadata {id: 'active'}) "
                "RETURN m.fixture_sha256 AS fixture_sha256"
            ).single()
        )
        if metadata is None or metadata["fixture_sha256"] != fixture_sha256:
            raise EmbeddingContractError(
                "active graph fixture SHA-256 does not match embedding artifact"
            )
        index = session.execute_read(
            lambda tx: tx.run(
                "SHOW VECTOR INDEXES YIELD name, state, options "
                "WHERE name = $name RETURN name, state, options",
                name=EMBEDDING_INDEX,
            ).single()
        )
        if index is None or index["state"] != "ONLINE":
            raise EmbeddingContractError(
                f"vector index {EMBEDDING_INDEX!r} is not ONLINE"
            )
        options = index["options"] or {}
        dimensions = (options.get("indexConfig") or {}).get("vector.dimensions")
        if dimensions is None or int(dimensions) != EMBEDDING_DIMENSION:
            raise EmbeddingContractError(
                f"vector index {EMBEDDING_INDEX!r} must have {EMBEDDING_DIMENSION} dimensions"
            )

        graph_codes = set(
            session.execute_read(
                lambda tx: tx.run("MATCH (p:Product) RETURN p.code AS code").value(
                    "code"
                )
            )
        )
        row_codes = {row["code"] for row in validated}
        if graph_codes != row_codes:
            raise EmbeddingContractError(
                "graph Product code set does not match embedding artifact"
            )

        query = (
            "UNWIND $rows AS row MATCH (p:Product {code: row.code}) "
            "SET p.embedding = row.embedding, p.embedding_model = $model "
            "RETURN count(p) AS updated"
        )
        updated = 0
        for start in range(0, len(validated), batch_size):
            batch = validated[start : start + batch_size]
            updated += session.execute_write(
                lambda tx, values=batch: tx.run(
                    query, rows=values, model=model
                ).single()["updated"]
            )
    return updated


def retrieve_grounded_context(
    driver: Any,
    *,
    question: str,
    query_embedding: Sequence[float],
    breakfast_category_tags: Sequence[str],
    database: str,
    candidate_count: int = 25,
    fallback_used: bool = False,
) -> dict[str, Any]:
    if database != "foodgraph":
        raise ValueError("retrieval is restricted to database 'foodgraph'")
    if not 5 <= candidate_count <= 100:
        raise ValueError("candidate_count must be between 5 and 100")
    vector = validate_embedding(query_embedding, field="query_embedding")
    tags = sorted(set(breakfast_category_tags))
    if not tags:
        raise ValueError("breakfast_category_tags must not be empty")

    parameters = {
        "query_embedding": vector,
        "candidate_count": candidate_count,
        "breakfast_category_tags": tags,
    }
    with driver.session(database=database) as session:
        rows = session.execute_read(
            lambda tx: [
                record.data()
                for record in tx.run(GROUNDED_RETRIEVAL_CYPHER, **parameters)
            ]
        )
    return {
        "question": question,
        "candidates": rows,
        "applied_filters": {
            "breakfast_category_tags": tags,
            "palm_oil_semantics": "no declared en:palm-oil marker in this snapshot",
        },
        "fallback_used": fallback_used,
    }


def render_grounded_answer(context: Mapping[str, Any]) -> dict[str, Any]:
    """Render only values already present in the retrieved graph context."""

    candidates = context.get("candidates", [])
    if not isinstance(candidates, list) or not candidates:
        return {
            "answer": "No matching products were returned by the captured snapshot.",
            "cited_product_codes": [],
            "cited_fact_ids": [],
            "source_ids": [],
            "sources": [],
        }

    lines = [
        "Results with no declared palm-oil marker in this captured snapshot "
        "(this does not prove physical absence):"
    ]
    product_codes: list[str] = []
    fact_ids: set[str] = set()
    source_ids: set[str] = set()
    sources: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        code = str(candidate["code"])
        product_codes.append(code)
        evidence = [
            item
            for item in (candidate.get("evidence") or [])
            if isinstance(item, Mapping)
            and item.get("fact_id")
            and item.get("source_id")
            and item.get("source_url")
            and item.get("captured_at")
        ]
        predicates = {item.get("predicate") for item in evidence}
        brands = (
            ", ".join(candidate.get("brands") or [])
            if "brand" in predicates
            else "not available in retrieved evidence"
        )
        allergens = (
            ", ".join(candidate.get("declared_allergens") or [])
            if "declares_allergen" in predicates
            else "no declared-allergen fact returned"
        )
        grade = (
            candidate.get("nutriscore") or "not available"
            if "nutriscore_grade" in predicates
            else "not available in retrieved evidence"
        )
        for item in evidence:
            fact_ids.add(str(item["fact_id"]))
            source_id = str(item["source_id"])
            source_ids.add(source_id)
            sources[source_id] = {
                "source_id": source_id,
                "source_url": item["source_url"],
                "captured_at": item["captured_at"],
            }
        citations = (
            ", ".join(sorted(str(item["fact_id"]) for item in evidence))
            or "no fact IDs"
        )
        source_citations = ", ".join(
            sorted(
                {
                    f"{item['source_url']} captured {item['captured_at']}"
                    for item in evidence
                }
            )
        )
        lines.append(
            f"- {candidate.get('product') or 'Unnamed product'} [{code}]; brands: {brands}; "
            f"Nutri-Score: {grade}; declared allergens: {allergens}; facts: {citations}; "
            f"evidence: {source_citations or 'none'}."
        )
    return {
        "answer": "\n".join(lines),
        "cited_product_codes": product_codes,
        "cited_fact_ids": sorted(fact_ids),
        "source_ids": sorted(source_ids),
        "sources": [sources[source_id] for source_id in sorted(sources)],
    }


def resolve_query_embedding(
    question: str,
    embed: Callable[[str], Sequence[float]],
    *,
    fallback_path: str | Path,
    fixture_sha256: str,
    model: str,
) -> tuple[list[float], bool]:
    """Use the exact-question fallback only when live embedding fails."""

    try:
        return validate_embedding(embed(question), field="query_embedding"), False
    except Exception as live_error:
        if question != CANONICAL_GRAPHRAG_QUESTION:
            raise RuntimeError(
                "live query embedding failed and no fallback applies"
            ) from live_error
        with Path(fallback_path).open(encoding="utf-8") as handle:
            fallback = json.load(handle)
        if (
            not isinstance(fallback, Mapping)
            or set(fallback)
            != {
                "canonical_question",
                "canonical_text2cypher_question",
                "cypher",
                "dimension",
                "fixture_sha256",
                "model",
                "query_embedding",
            }
            or fallback.get("canonical_question") != question
            or fallback.get("fixture_sha256") != fixture_sha256
            or fallback.get("model") != model
            or fallback.get("dimension") != EMBEDDING_DIMENSION
        ):
            raise EmbeddingContractError(
                "query fallback metadata mismatch"
            ) from live_error
        return validate_embedding(
            fallback.get("query_embedding"), field="query_embedding"
        ), True
