"""Three stateful, read-only tools exposed to the FoodGraph Evidence Agent."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from foodgraph.audit import AuditEvidence, fetch_allergen_evidence, render_audit
from foodgraph.evidence import AUDIT_TOOL, QUERY_TOOL, SEARCH_TOOL
from foodgraph.query import execute_readonly_cypher
from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    render_grounded_answer,
    resolve_query_embedding,
    retrieve_grounded_context,
    retrieve_semantic_context,
)


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": SEARCH_TOOL,
            "description": (
                "Search FoodGraph semantically, traverse the product graph and return "
                "stable product/fact IDs with source URL and capture time."
            ),
            "parameters": {
                "type": "object",
                "properties": {"question": {"type": "string", "minLength": 1}},
                "required": ["question"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": QUERY_TOOL,
            "description": (
                "Submit one read-only Cypher candidate for a structured FoodGraph "
                "question. Reuse the same question during repair."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "minLength": 1},
                    "cypher": {"type": "string", "minLength": 1},
                },
                "required": ["question", "cypher"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": AUDIT_TOOL,
            "description": (
                "Trace one declared-allergen claim to its fact, source, capture "
                "time, source field and extraction confidence."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "pattern": "^[0-9]{8,14}$"},
                    "allergen_tag": {"type": "string", "pattern": "^en:"},
                },
                "required": ["code", "allergen_tag"],
                "additionalProperties": False,
            },
        },
    },
]


def _query_repair_hint(error: str | None) -> str | None:
    if not error:
        return None
    if "LIMIT" in error or "limit" in error:
        return "Keep the same question and end the query with a literal LIMIT from 1 to 50."
    if "forbidden keyword" in error:
        return "Remove writes, procedures or administration clauses and submit read-only Cypher."
    if "schema" in error or "label" in error or "property" in error:
        return "Use only the FoodGraph schema exposed in the tool instructions."
    return "Repair the same query using the allowlisted read-only Cypher subset."


def _product_ids_from_rows(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    product_ids: set[str] = set()
    for row in rows:
        for key, value in row.items():
            if key in {"code", "product_code"} and isinstance(value, str):
                product_ids.add(value)
            elif key in {"codes", "product_codes"}:
                if isinstance(value, str):
                    product_ids.add(value)
                elif isinstance(value, Sequence):
                    product_ids.update(str(item) for item in value)
    return sorted(product_ids)


class FoodGraphTools:
    """Tool registry plus per-run state; model code never receives the handlers."""

    def __init__(
        self,
        *,
        search_products: Callable[[str], Mapping[str, Any]],
        query_graph: Callable[[str], Mapping[str, Any]],
        audit_claim: Callable[[str, str], AuditEvidence | Mapping[str, Any]],
    ) -> None:
        self._search_products = search_products
        self._query_graph = query_graph
        self._audit_claim = audit_claim
        self.structured_question: str | None = None
        self.last_product_ids: tuple[str, ...] = ()

    @property
    def registry(self) -> dict[str, Callable[..., dict[str, Any]]]:
        return {
            SEARCH_TOOL: self.foodgraph_search_products,
            QUERY_TOOL: self.foodgraph_query_graph,
            AUDIT_TOOL: self.foodgraph_audit_claim,
        }

    def foodgraph_search_products(self, question: str) -> dict[str, Any]:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be non-empty")
        raw = dict(self._search_products(question.strip()))
        answer = render_grounded_answer(raw)
        product_ids = tuple(str(value) for value in answer["cited_product_codes"])
        self.last_product_ids = product_ids
        sources = [
            {
                "url": source["source_url"],
                "captured_at": str(source["captured_at"]),
            }
            for source in answer["sources"]
        ]
        products = [
            {
                "code": str(candidate["code"]),
                "name": str(candidate.get("product") or "Unnamed product"),
            }
            for candidate in raw.get("candidates", ())
            if isinstance(candidate, Mapping) and candidate.get("code")
        ]
        return {
            "tool": SEARCH_TOOL,
            "ok": True,
            "question": question.strip(),
            "answer": answer["answer"],
            "products": products,
            "product_ids": list(product_ids),
            "fact_ids": list(answer["cited_fact_ids"]),
            "sources": sources,
            "fallback_used": bool(raw.get("fallback_used")),
        }

    def foodgraph_query_graph(self, question: str, cypher: str) -> dict[str, Any]:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be non-empty")
        normalized_question = question.strip()
        if self.structured_question is None:
            self.structured_question = normalized_question
        elif normalized_question != self.structured_question:
            raise ValueError("structured question cannot change during repair")

        result = dict(self._query_graph(cypher))
        validation = result.get("validation") or {}
        passed = bool(validation.get("valid") and result.get("error") is None)
        rows = result.get("rows") if isinstance(result.get("rows"), list) else []
        error = result.get("error") or validation.get("error")
        return {
            "tool": QUERY_TOOL,
            "ok": True,
            "passed": passed,
            "question": normalized_question,
            "cypher": result.get("cypher") or cypher,
            "validation": validation,
            "explain": result.get("explain"),
            "rows": rows,
            "error": error,
            "repair_hint": None if passed else _query_repair_hint(str(error)),
            "product_ids": _product_ids_from_rows(rows),
            "fact_ids": [],
            "sources": [],
            "fallback_used": bool(result.get("fallback_used")),
        }

    def foodgraph_audit_claim(self, code: str, allergen_tag: str) -> dict[str, Any]:
        if not self.last_product_ids:
            raise ValueError("audit requires a successful product search first")
        if code not in self.last_product_ids:
            raise ValueError("audit code must come from the preceding search result")
        evidence = self._audit_claim(code, allergen_tag)
        if isinstance(evidence, AuditEvidence):
            shaped = evidence.as_dict()
            rendered = render_audit(evidence)
        else:
            shaped = dict(evidence)
            required = {
                "code",
                "fact_id",
                "source_url",
                "captured_at",
                "declared_allergen",
            }
            missing = sorted(required - set(shaped))
            if missing:
                raise ValueError("audit result missing: " + ", ".join(missing))
            rendered = str(shaped.get("answer") or "Complete provenance returned.")
        return {
            "tool": AUDIT_TOOL,
            "ok": True,
            "answer": rendered,
            "product_ids": [str(shaped["code"])],
            "fact_ids": [str(shaped["fact_id"])],
            "sources": [
                {
                    "url": str(shaped["source_url"]),
                    "captured_at": str(shaped["captured_at"]),
                }
            ],
            "evidence": shaped,
            "fallback_used": False,
        }


def build_runtime_tools(
    *,
    driver: Any,
    database: str,
    products: Sequence[Mapping[str, Any]],
    fixture_sha256: str,
    embedding_model: str,
    fallback_path: str | Path,
    embed_question: Callable[[str], Sequence[float]],
    use_live_embeddings: bool = True,
) -> FoodGraphTools:
    """Wire the trusted tools to the existing FoodGraph implementation."""

    breakfast_terms = ("breakfast", "cereal", "porridge", "muesli", "granola", "spread")
    breakfast_tags = sorted(
        {
            str(tag)
            for product in products
            for tag in product["categories_tags"]
            if any(term in str(tag) for term in breakfast_terms)
        }
    )
    if not breakfast_tags:
        raise ValueError("fixture has no reviewed breakfast category tags")
    allergen_tags = sorted(
        {str(tag) for product in products for tag in product["allergens_tags"]}
    )
    category_tags = sorted(
        {str(tag) for product in products for tag in product["categories_tags"]}
    )

    def offline_embedding(_question: str) -> Sequence[float]:
        raise ConnectionError("replay mode uses the committed query embedding")

    embedding_provider = embed_question if use_live_embeddings else offline_embedding

    def search(question: str) -> Mapping[str, Any]:
        vector, fallback_used = resolve_query_embedding(
            question,
            embedding_provider,
            fallback_path=fallback_path,
            fixture_sha256=fixture_sha256,
            model=embedding_model,
        )
        if question == CANONICAL_GRAPHRAG_QUESTION:
            return retrieve_grounded_context(
                driver,
                question=question,
                query_embedding=vector,
                breakfast_category_tags=breakfast_tags,
                database=database,
                fallback_used=fallback_used,
            )
        return retrieve_semantic_context(
            driver,
            question=question,
            query_embedding=vector,
            database=database,
            available_allergen_tags=allergen_tags,
            available_category_tags=category_tags,
        )

    def query(cypher: str) -> Mapping[str, Any]:
        return execute_readonly_cypher(
            driver,
            cypher,
            database=database,
            display=None,
        )

    def audit(code: str, allergen_tag: str) -> AuditEvidence:
        return fetch_allergen_evidence(
            driver,
            code=code,
            allergen_tag=allergen_tag,
            database=database,
        )

    return FoodGraphTools(search_products=search, query_graph=query, audit_claim=audit)
