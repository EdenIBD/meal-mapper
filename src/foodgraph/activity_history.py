"""Small, shared serialization contract for immutable activity snapshots."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
from typing import Any


ACTIVITY_RESULT_FIELDS = {
    "ground": {
        "question", "answer", "candidates", "fallback_used", "retrieval_mode",
        "applied_filters", "disclaimer", "error",
    },
    "explorer": {
        "query", "entity_type", "results", "total", "offset", "has_more", "error",
    },
    "query": {
        "question", "input_mode", "generation_mode", "generated_cypher",
        "executed_cypher", "cypher", "validation", "explain", "rows", "error",
        "fallback_used", "fallback_reason", "rejection_reason",
    },
    "audit": {
        "status", "target", "answer", "candidate", "evidence", "traversal",
        "reason", "error",
    },
    "agent": {
        "mode", "question", "context_resolution", "content", "steps",
        "certificate", "error",
    },
    "recipe": {
        "id", "created_at", "updated_at", "latest", "recipe", "feasible",
        "excluded_declared_allergens", "declared_allergens", "conflicts",
        "ingredients", "steps", "nutrition", "graph", "evidence", "gates",
        "warnings", "snapshot_id", "recipe_fixture_sha256",
        "product_fixture_sha256", "generation", "error",
    },
    "voice": {"content", "error"},
}


def json_safe(value: Any) -> Any:
    """Convert public response values without serializing object internals."""

    if is_dataclass(value) and not isinstance(value, type):
        return json_safe(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): json_safe(child) for key, child in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_safe(child) for child in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def activity_snapshot_result(kind: str, result: Any) -> dict[str, Any]:
    """Keep only fields defined by the public response contract."""

    if not isinstance(result, Mapping):
        return {}
    allowed = ACTIVITY_RESULT_FIELDS[kind]
    return {
        str(key): json_safe(value)
        for key, value in result.items()
        if str(key) in allowed
    }
