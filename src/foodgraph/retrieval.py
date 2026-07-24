"""Fixture-bound embeddings and grounded Neo4j vector retrieval."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EMBEDDING_DIMENSION = 768
EMBEDDING_INDEX = "product_embedding"
LEXICAL_INDEX = "product_lexical"
SEMANTIC_MIN_SCORE = 0.75
LEXICAL_BOOST = 0.25
CANONICAL_GRAPHRAG_QUESTION = (
    "Find breakfast products similar to a chocolate-hazelnut spread with no "
    "declared palm-oil marker in this snapshot, then show allergens, brand, "
    "Nutri-Score, and evidence."
)

GROUNDED_RETRIEVAL_CYPHER = """
CALL () {
  MATCH (p:Product)
    SEARCH p IN (VECTOR INDEX product_embedding FOR $query_embedding LIMIT $candidate_count) SCORE AS semantic_score
  RETURN p, semantic_score, 0.0 AS lexical_score
  UNION
  CALL db.index.fulltext.queryNodes('product_lexical', $lexical_query, {limit: $candidate_count})
  YIELD node, score
  RETURN node AS p, 0.0 AS semantic_score, score AS lexical_score
}
WITH p, max(semantic_score) AS semantic_score, max(lexical_score) AS lexical_score
WITH p, semantic_score, lexical_score,
     CASE
       WHEN semantic_score = 0.0
       THEN CASE WHEN lexical_score > 1.0 THEN 1.0 ELSE lexical_score END
       ELSE semantic_score + $lexical_boost *
         CASE WHEN lexical_score > 1.0 THEN 1.0 ELSE lexical_score END
     END AS score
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
       p.image_front_url AS image_url,
       score, semantic_score, lexical_score,
       collect(DISTINCT b.tag) AS brands,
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

SEMANTIC_RETRIEVAL_CYPHER = """
CALL () {
  MATCH (p:Product)
    SEARCH p IN (VECTOR INDEX product_embedding FOR $query_embedding LIMIT $vector_limit) SCORE AS semantic_score
  RETURN p, semantic_score, 0.0 AS lexical_score, 0 AS exact_allergen_match,
         0 AS exact_category_match, 1 AS vector_entry
  UNION
  CALL db.index.fulltext.queryNodes('product_lexical', $lexical_query, {limit: $candidate_count})
  YIELD node, score
  RETURN node AS p, 0.0 AS semantic_score, score AS lexical_score,
         0 AS exact_allergen_match, 0 AS exact_category_match, 0 AS vector_entry
  UNION
  CALL db.index.fulltext.queryNodes(
    'product_lexical',
    $constraint_lexical_query,
    {limit: $candidate_count}
  )
  YIELD node, score
  RETURN node AS p, 0.0 AS semantic_score, score AS lexical_score,
         0 AS exact_allergen_match, 0 AS exact_category_match, 0 AS vector_entry
  UNION
  MATCH (p:Product)-[:DECLARES_ALLERGEN]->(matched_allergen:Allergen)
  WHERE matched_allergen.tag IN $preferred_allergen_tags AND p.embedding IS NOT NULL
  RETURN p, vector.similarity.cosine(p.embedding, $query_embedding) AS semantic_score,
         0.0 AS lexical_score, 1 AS exact_allergen_match, 0 AS exact_category_match,
         0 AS vector_entry
  UNION
  MATCH (p:Product)-[:IN_CATEGORY]->(matched_category:Category)
  WHERE matched_category.tag IN $preferred_category_tags AND p.embedding IS NOT NULL
  RETURN p, vector.similarity.cosine(p.embedding, $query_embedding) AS semantic_score,
         0.0 AS lexical_score, 0 AS exact_allergen_match, 1 AS exact_category_match,
         0 AS vector_entry
}
WITH p, max(semantic_score) AS semantic_score, max(lexical_score) AS lexical_score,
     max(exact_allergen_match) AS exact_allergen_match,
     max(exact_category_match) AS exact_category_match,
     max(vector_entry) AS vector_entry
WHERE NOT $enforce_categories OR EXISTS {
  MATCH (p)-[:IN_CATEGORY]->(required_category:Category)
  WHERE required_category.tag IN $preferred_category_tags
}
WITH p, semantic_score, lexical_score, exact_allergen_match, exact_category_match,
     vector_entry,
     CASE
       WHEN semantic_score = 0.0
       THEN CASE WHEN lexical_score > 1.0 THEN 1.0 ELSE lexical_score END
       ELSE semantic_score + $lexical_boost *
         CASE WHEN lexical_score > 1.0 THEN 1.0 ELSE lexical_score END
     END AS score
OPTIONAL MATCH (p)-[:MADE_BY]->(b:Brand)
OPTIONAL MATCH (p)-[:DECLARES_ALLERGEN]->(a:Allergen)
OPTIONAL MATCH (p)-[:IN_CATEGORY]->(c:Category)
OPTIONAL MATCH (p)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->(s:Source)
WHERE f.predicate IN ['brand', 'nutriscore_grade', 'declares_allergen']
OPTIONAL MATCH (f)-[:VALUE_NODE]->(value_node)
OPTIONAL MATCH (f)-[:ATTRIBUTED_TO]->(source_agent:Agent)
RETURN p.code AS code, p.name AS product, p.nutriscore_grade AS nutriscore,
       p.image_front_url AS image_url,
       score, semantic_score, lexical_score,
       collect(DISTINCT b.tag) AS brands,
       collect(DISTINCT a.tag) AS declared_allergens,
       collect(DISTINCT c.tag) AS categories,
       exact_allergen_match, exact_category_match, vector_entry,
       count(DISTINCT s) > 0 AS has_source,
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
ORDER BY exact_category_match DESC, exact_allergen_match DESC,
         CASE WHEN $prefer_vector_entry THEN vector_entry ELSE 0 END DESC,
         score DESC, code ASC
LIMIT $result_limit
""".strip()

LEXICAL_RETRIEVAL_CYPHER = """
CALL () {
  CALL db.index.fulltext.queryNodes(
    'product_lexical',
    $lexical_query,
    {limit: $candidate_count}
  )
  YIELD node, score
  RETURN node AS p, score AS lexical_score, 0 AS exact_category_match
  UNION
  MATCH (p:Product)-[:IN_CATEGORY]->(matched_category:Category)
  WHERE matched_category.tag IN $preferred_category_tags
  RETURN p, 0.0 AS lexical_score, 1 AS exact_category_match
}
OPTIONAL MATCH (p)-[:MADE_BY]->(b:Brand)
OPTIONAL MATCH (p)-[:DECLARES_ALLERGEN]->(a:Allergen)
OPTIONAL MATCH (p)-[:IN_CATEGORY]->(c:Category)
OPTIONAL MATCH (p)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->(s:Source)
WHERE f.predicate IN ['brand', 'nutriscore_grade', 'declares_allergen']
OPTIONAL MATCH (f)-[:VALUE_NODE]->(value_node)
OPTIONAL MATCH (f)-[:ATTRIBUTED_TO]->(source_agent:Agent)
RETURN p.code AS code, p.name AS product, p.nutriscore_grade AS nutriscore,
       p.image_front_url AS image_url,
       CASE WHEN lexical_score > 1.0 THEN 1.0 ELSE lexical_score END AS score,
       0.0 AS semantic_score, lexical_score,
       collect(DISTINCT b.tag) AS brands,
       collect(DISTINCT a.tag) AS declared_allergens,
       collect(DISTINCT c.tag) AS categories,
       0 AS exact_allergen_match, exact_category_match,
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
ORDER BY exact_category_match DESC, score DESC, code ASC
LIMIT 5
""".strip()

_ALLERGEN_ALIASES = {
    "en:sesame-seeds": ("sesame", "sesame seed", "sesame seeds"),
    "en:soybeans": ("soy", "soya", "soybean", "soybeans"),
}
_FOODGRAPH_TERMS = {
    "additive",
    "allergen",
    "beverage",
    "brand",
    "bread",
    "breakfast",
    "category",
    "declare",
    "declared",
    "declares",
    "declaring",
    "cereal",
    "chocolate",
    "dairy",
    "drink",
    "fat",
    "fiber",
    "food",
    "gluten",
    "hazelnut",
    "ingredient",
    "kcal",
    "label",
    "milk",
    "muesli",
    "nut",
    "nutrition",
    "oat",
    "organic",
    "peanut",
    "product",
    "protein",
    "salt",
    "sesame",
    "soy",
    "soya",
    "spread",
    "sugar",
    "yoghurt",
    "yogurt",
}
_PRODUCT_QUERY_ACTIONS = {
    "compare",
    "find",
    "list",
    "retrieve",
    "search",
    "show",
    "which",
}
_UNSUPPORTED_QUERY_TERMS = {
    "chromodynamic",
    "define",
    "explain",
    "field",
    "poem",
    "quantum",
    "story",
    "winner",
    "world",
}
_LEXICAL_STOPWORDS = {
    "and",
    "category",
    "enforce",
    "find",
    "from",
    "product",
    "products",
    "related",
    "retrieve",
    "search",
    "semantically",
    "show",
    "similar",
    "the",
    "this",
    "without",
    "with",
}
_LEXICAL_SYNONYMS = {
    "soy": "soya",
    "soya": "soy",
    "yogurt": "yoghurt",
    "yoghurt": "yogurt",
}

_DIRECT_PRODUCT_ALIASES = (
    (re.compile(r"\b(?:ovaz|oatmeals?)\b"), "oat"),
    (re.compile(r"\bnutella\b"), "nutella"),
)
_DIRECT_PRODUCT_FILLER = {
    "as",
    "cauta",
    "caut",
    "gaseste",
    "gasesc",
    "imi",
    "please",
    "sa",
    "te",
    "rog",
    "vreau",
}


class EmbeddingContractError(ValueError):
    """Raised before any graph write when an embedding artifact is invalid."""


def normalize_direct_product_search(question: str) -> str:
    """Make a short, supported product lookup explicit without changing its meaning."""

    normalized = (
        unicodedata.normalize("NFD", question)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    matched = False
    for pattern, replacement in _DIRECT_PRODUCT_ALIASES:
        if pattern.search(normalized):
            normalized = pattern.sub(replacement, normalized)
            matched = True
    if not matched:
        return question

    terms = [word for word in normalized.split() if word not in _DIRECT_PRODUCT_FILLER]
    return f"Find products {' '.join(terms)}" if terms else question


def build_lexical_query(question: str) -> str:
    """Build a bounded Lucene query with synonym groups and precise term intersection."""

    tokens = {
        token
        for token in re.findall(r"[a-z0-9]+", _normalize_question_text(question))
        if len(token) > 2 and token not in _LEXICAL_STOPWORDS
    }
    groups = []
    consumed: set[str] = set()
    for token in sorted(tokens):
        if token in consumed:
            continue
        synonym = _LEXICAL_SYNONYMS.get(token)
        if synonym:
            consumed.update({token, synonym})
            groups.append(f"({token}* OR {synonym}*)")
        else:
            consumed.add(token)
            groups.append(f"{token}*" if len(token) >= 4 else token)
    return " AND ".join(groups) or "food"


def explicit_allergen_tags(question: str, available_tags: Sequence[str]) -> list[str]:
    """Resolve positive English allergen mentions without boosting negations."""

    normalized = _normalize_question_text(question)
    matched: list[tuple[int, str]] = []
    for tag in sorted(set(available_tags)):
        if not tag.startswith("en:"):
            continue
        variants = _allergen_variants(tag)
        if any(
            re.search(rf"\b{re.escape(value)}\b", normalized)
            and not _is_negated_allergen(normalized, value)
            for value in variants
        ):
            matched.append(tag)
    return matched


def explicit_category_tags(question: str, available_tags: Sequence[str]) -> list[str]:
    """Resolve category names explicitly written in a retrieval question."""

    normalized = _normalize_question_text(question)
    matched: list[str] = []
    for tag in sorted(set(available_tags)):
        if not tag.startswith("en:"):
            continue
        label = re.sub(r"[^a-z0-9]+", " ", tag.split(":", 1)[1].casefold())
        variants = {label}
        if label.endswith("s") and len(label) > 3:
            variants.add(label[:-1])
        matching_lengths = [
            len(value.split())
            for value in variants
            if re.search(rf"\b{re.escape(value)}s?\b", normalized)
        ]
        if matching_lengths:
            matched.append((max(matching_lengths), tag))
    if not matched:
        return []
    max_specificity = max(length for length, _tag in matched)
    return [tag for length, tag in matched if length == max_specificity]


def _retrieval_intent_question(question: str) -> str:
    search_intent, separator, _constraint = question.partition(" and enforce ")
    return search_intent if separator else question


def excluded_allergen_tags(question: str, available_tags: Sequence[str]) -> list[str]:
    """Resolve only explicitly negated English allergen mentions."""

    normalized = _normalize_question_text(question)
    return [
        tag
        for tag in sorted(set(available_tags))
        if tag.startswith("en:")
        and any(
            re.search(rf"\b{re.escape(value)}\b", normalized)
            and _is_negated_allergen(normalized, value)
            for value in _allergen_variants(tag)
        )
    ]


def _allergen_variants(tag: str) -> set[str]:
    label = re.sub(r"[^a-z0-9]+", " ", tag.split(":", 1)[1].casefold())
    variants = {label}
    if label.endswith("s") and len(label) > 3:
        variants.add(label[:-1])
    variants.update(_ALLERGEN_ALIASES.get(tag, ()))
    return variants


def _normalize_question_text(question: str) -> str:
    value = question.casefold().replace("’", "'")
    for contraction, expanded in {
        "don't": "do not",
        "doesn't": "does not",
        "didn't": "did not",
        "isn't": "is not",
        "aren't": "are not",
    }.items():
        value = value.replace(contraction, expanded)
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def _is_negated_allergen(question: str, allergen: str) -> bool:
    value = re.escape(allergen)
    negators = {
        "avoid",
        "avoiding",
        "exclude",
        "excluding",
        "never",
        "no",
        "not",
        "without",
    }
    for mention in re.finditer(rf"\b{value}\b", question):
        if set(question[: mention.start()].split()[-6:]).intersection(negators):
            return True
    patterns = (
        rf"\b(?:no|without|excluding|exclude|avoid|avoiding)\s+"
        rf"(?:(?:products?\s+)?(?:declared|declaring|containing|with|any)\s+)?"
        rf"{value}\b",
        rf"\b(?:do|does|did)\s+not\s+(?:declare|contain|have)\s+"
        rf"(?:any\s+)?{value}\b",
        rf"\bnot\s+(?:declared\s+with|declaring|containing|with|having)\s+"
        rf"(?:any\s+)?{value}\b",
        rf"\b{value}\s+free\b",
        rf"\bfree\s+(?:of|from)\s+{value}\b",
    )
    return any(re.search(pattern, question) for pattern in patterns)


def semantic_question_is_in_domain(question: str) -> bool:
    """Admit only product-retrieval intents that also mention FoodGraph vocabulary."""

    tokens = set(re.findall(r"[a-z]+", question.casefold()))
    if not tokens:
        return False
    singularized = tokens | {
        token[:-1] for token in tokens if token.endswith("s") and len(token) > 3
    }
    return bool(
        singularized & (_FOODGRAPH_TERMS - {"food"})
        and singularized & _PRODUCT_QUERY_ACTIONS
        and not singularized & _UNSUPPORTED_QUERY_TERMS
    )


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


def format_embedding_input(text: str, *, model: str, task: str) -> str:
    """Apply the task prefixes required by Nomic without changing other models."""

    if task not in {"query", "document"}:
        raise ValueError("embedding task must be 'query' or 'document'")
    value = str(text).strip()
    if "nomic-embed-text" not in model.casefold():
        return value
    prefix = "search_query" if task == "query" else "search_document"
    return f"{prefix}: {value}"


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
    texts = [
        format_embedding_input(
            build_embedding_text(product), model=model, task="document"
        )
        for product in ordered
    ]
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
        "lexical_query": build_lexical_query(question),
        "lexical_boost": LEXICAL_BOOST,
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
            "retrieval_mode": "hybrid lexical + semantic + graph",
        },
        "fallback_used": fallback_used,
    }


def retrieve_semantic_context(
    driver: Any,
    *,
    question: str,
    query_embedding: Sequence[float],
    database: str,
    available_allergen_tags: Sequence[str] = (),
    available_category_tags: Sequence[str] = (),
    candidate_count: int = 25,
) -> dict[str, Any]:
    """Retrieve arbitrary semantic candidates without pretending fixed filters apply."""

    if database != "foodgraph":
        raise ValueError("retrieval is restricted to database 'foodgraph'")
    if not 5 <= candidate_count <= 100:
        raise ValueError("candidate_count must be between 5 and 100")
    vector = validate_embedding(query_embedding, field="query_embedding")
    if not semantic_question_is_in_domain(question):
        return {
            "question": question,
            "candidates": [],
            "applied_filters": {
                "semantic_similarity": "not run",
                "structural_filters": "domain abstention",
            },
            "abstained": True,
            "abstention_reason": "question is outside the FoodGraph domain",
            "fallback_used": False,
        }
    preferred_allergen_tags = explicit_allergen_tags(question, available_allergen_tags)
    preferred_category_tags = explicit_category_tags(question, available_category_tags)
    excluded_tags = excluded_allergen_tags(question, available_allergen_tags)
    allergen_match_mode = (
        "any"
        if len(preferred_allergen_tags) > 1
        and re.search(r"\bor\b", _normalize_question_text(question))
        else "all"
    )
    rows = retrieve_hybrid_rows(
        driver,
        question=question,
        query_embedding=vector,
        database=database,
        preferred_allergen_tags=preferred_allergen_tags,
        preferred_category_tags=preferred_category_tags,
        candidate_count=candidate_count,
        vector_limit=candidate_count,
        result_limit=5,
    )
    preferred_set = set(preferred_allergen_tags)
    preferred_category_set = set(preferred_category_tags)
    rows = [
        row
        for row in rows
        if (
            not preferred_set
            or (
                bool(preferred_set.intersection(row.get("declared_allergens") or []))
                if allergen_match_mode == "any"
                else preferred_set.issubset(row.get("declared_allergens") or [])
            )
        )
        and (
            not preferred_category_set
            or bool(preferred_category_set.intersection(row.get("categories") or []))
        )
        and not set(row.get("declared_allergens") or []).intersection(excluded_tags)
        and (
            int(row.get("exact_allergen_match") or 0) == 1
            or int(row.get("exact_category_match") or 0) == 1
            or float(row.get("score") or 0) >= SEMANTIC_MIN_SCORE
            or float(row.get("lexical_score") or 0) > 0
        )
    ]
    return {
        "question": question,
        "candidates": rows,
        "applied_filters": {
            "semantic_similarity": "vector similarity in the captured snapshot",
            "lexical_similarity": "full-text match over product name and contracted projection",
            "retrieval_mode": "hybrid lexical + semantic + graph",
            "exact_allergen_tags": preferred_allergen_tags,
            "exact_category_tags": preferred_category_tags,
            "allergen_match_mode": allergen_match_mode,
            "excluded_allergen_tags": excluded_tags,
            "structural_filters": (
                "category required"
                if preferred_category_tags
                else "declared-allergen required"
                if preferred_allergen_tags
                else "declared-allergen excluded"
                if excluded_tags
                else "none"
            ),
        },
        "fallback_used": False,
        "abstained": not rows,
        "abstention_reason": (
            None
            if rows
            else f"no semantic candidate reached score {SEMANTIC_MIN_SCORE:.2f}"
        ),
    }


def retrieve_hybrid_rows(
    driver: Any,
    *,
    question: str,
    query_embedding: Sequence[float],
    database: str,
    preferred_allergen_tags: Sequence[str] = (),
    preferred_category_tags: Sequence[str] = (),
    candidate_count: int = 25,
    vector_limit: int | None = None,
    result_limit: int = 5,
    prefer_vector_entry: bool = False,
) -> list[dict[str, Any]]:
    """Execute the one shared hybrid candidate contract used by runtime and evaluation."""

    if database != "foodgraph":
        raise ValueError("retrieval is restricted to database 'foodgraph'")
    if not 5 <= candidate_count <= 100:
        raise ValueError("candidate_count must be between 5 and 100")
    vector_limit = candidate_count if vector_limit is None else vector_limit
    if not 1 <= vector_limit <= 100 or not 1 <= result_limit <= 100:
        raise ValueError("retrieval limits must be between 1 and 100")
    vector = validate_embedding(query_embedding, field="query_embedding")
    category_tags = sorted(set(preferred_category_tags))
    lexical_question = _retrieval_intent_question(question)
    parameters = {
        "query_embedding": vector,
        "candidate_count": candidate_count,
        "vector_limit": vector_limit,
        "result_limit": result_limit,
        "preferred_allergen_tags": sorted(set(preferred_allergen_tags)),
        "preferred_category_tags": category_tags,
        "enforce_categories": bool(category_tags),
        "lexical_query": build_lexical_query(lexical_question),
        "constraint_lexical_query": build_lexical_query(question),
        "lexical_boost": LEXICAL_BOOST,
        "prefer_vector_entry": prefer_vector_entry,
    }
    with driver.session(database=database) as session:
        return session.execute_read(
            lambda tx: [
                record.data()
                for record in tx.run(SEMANTIC_RETRIEVAL_CYPHER, **parameters)
            ]
        )


def retrieve_lexical_context(
    driver: Any,
    *,
    question: str,
    database: str,
    available_allergen_tags: Sequence[str] = (),
    available_category_tags: Sequence[str] = (),
    candidate_count: int = 25,
) -> dict[str, Any]:
    """Use the local full-text index when a live query embedding is unavailable."""

    if database != "foodgraph":
        raise ValueError("retrieval is restricted to database 'foodgraph'")
    if not 5 <= candidate_count <= 100:
        raise ValueError("candidate_count must be between 5 and 100")
    if not semantic_question_is_in_domain(question):
        return {
            "question": question,
            "candidates": [],
            "applied_filters": {
                "lexical_similarity": "not run",
                "structural_filters": "domain abstention",
                "retrieval_mode": "lexical + graph (offline fallback)",
            },
            "abstained": True,
            "abstention_reason": "question is outside the FoodGraph domain",
            "fallback_used": True,
        }
    lexical_query = build_lexical_query(_retrieval_intent_question(question))
    if not lexical_query:
        return {
            "question": question,
            "candidates": [],
            "applied_filters": {
                "lexical_similarity": "no indexable food terms",
                "structural_filters": "domain abstention",
                "retrieval_mode": "lexical + graph (offline fallback)",
            },
            "abstained": True,
            "abstention_reason": "question has no indexable FoodGraph terms",
            "fallback_used": True,
        }
    preferred_allergen_tags = explicit_allergen_tags(question, available_allergen_tags)
    preferred_category_tags = explicit_category_tags(question, available_category_tags)
    excluded_tags = excluded_allergen_tags(question, available_allergen_tags)
    allergen_match_mode = (
        "any"
        if len(preferred_allergen_tags) > 1
        and re.search(r"\bor\b", _normalize_question_text(question))
        else "all"
    )
    with driver.session(database=database) as session:
        rows = session.execute_read(
            lambda tx: [
                record.data()
                for record in tx.run(
                    LEXICAL_RETRIEVAL_CYPHER,
                    lexical_query=lexical_query,
                    candidate_count=candidate_count,
                    preferred_category_tags=preferred_category_tags,
                )
            ]
        )
    preferred_set = set(preferred_allergen_tags)
    preferred_category_set = set(preferred_category_tags)
    rows = [
        row
        for row in rows
        if (
            not preferred_set
            or (
                bool(preferred_set.intersection(row.get("declared_allergens") or []))
                if allergen_match_mode == "any"
                else preferred_set.issubset(row.get("declared_allergens") or [])
            )
        )
        and (
            not preferred_category_set
            or bool(preferred_category_set.intersection(row.get("categories") or []))
        )
        and not set(row.get("declared_allergens") or []).intersection(excluded_tags)
    ]
    return {
        "question": question,
        "candidates": rows,
        "applied_filters": {
            "semantic_similarity": "unavailable offline",
            "lexical_similarity": "full-text match over product name and contracted projection",
            "retrieval_mode": "lexical + graph (offline fallback)",
            "exact_allergen_tags": preferred_allergen_tags,
            "exact_category_tags": preferred_category_tags,
            "allergen_match_mode": allergen_match_mode,
            "excluded_allergen_tags": excluded_tags,
            "structural_filters": (
                "category required"
                if preferred_category_tags
                else "declared-allergen required"
                if preferred_allergen_tags
                else "declared-allergen excluded"
                if excluded_tags
                else "none"
            ),
        },
        "fallback_used": True,
        "abstained": not rows,
        "abstention_reason": None if rows else "no lexical candidate matched",
    }


def render_grounded_answer(context: Mapping[str, Any]) -> dict[str, Any]:
    """Render only values already present in the retrieved graph context."""

    candidates = context.get("candidates", [])
    if not isinstance(candidates, list) or not candidates:
        abstained = bool(context.get("abstained"))
        return {
            "answer": (
                "FoodGraph abstained because the question was outside its supported "
                "food-product domain or no candidate met the semantic relevance gate."
                if abstained
                else "No matching products were returned by the captured snapshot."
            ),
            "cited_product_codes": [],
            "cited_fact_ids": [],
            "source_ids": [],
            "sources": [],
        }

    filters = context.get("applied_filters") or {}
    constrained = isinstance(filters, Mapping) and "palm_oil_semantics" in filters
    exact_allergens = (
        filters.get("exact_allergen_tags", []) if isinstance(filters, Mapping) else []
    )
    exact_categories = (
        filters.get("exact_category_tags", []) if isinstance(filters, Mapping) else []
    )
    allergen_match_mode = (
        filters.get("allergen_match_mode", "all")
        if isinstance(filters, Mapping)
        else "all"
    )
    excluded_allergens = (
        filters.get("excluded_allergen_tags", [])
        if isinstance(filters, Mapping)
        else []
    )
    lines = [
        (
            "Results with no declared palm-oil marker in this captured snapshot "
            "(this does not prove physical absence):"
        )
        if constrained
        else (
            "Graph-constrained matches from the captured snapshot: every returned "
            f"product belongs to {', '.join(exact_categories)}"
            + (
                f" and declares {', '.join(exact_allergens)}"
                if exact_allergens
                else ""
            )
            + ". Category and declaration claims are limited to captured label data:"
        )
        if exact_categories
        else (
            "Filtered semantic matches from the captured snapshot: every returned "
            f"product declares {'at least one of ' if allergen_match_mode == 'any' else ''}"
            f"{', '.join(exact_allergens)}. A declaration reports "
            "label data, not medical suitability:"
        )
        if exact_allergens
        else (
            "Filtered semantic matches from the captured snapshot: products declaring "
            f"{', '.join(excluded_allergens)} were excluded. Missing declarations do "
            "not prove physical absence or medical suitability:"
        )
        if excluded_allergens
        else (
            "Hybrid matches from the captured snapshot, ranked by lexical and vector "
            "signals before graph expansion. A missing declaration does not prove physical "
            "absence, and retrieval ranking "
            "does not guarantee every phrase in the question is a hard filter:"
        )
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
