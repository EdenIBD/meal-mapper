"""Small, explicit safety gate for the FoodGraph Text2Cypher demo."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

CANONICAL_TEXT2CYPHER_QUESTION = (
    "Which brands have at least two products with Nutri-Score A or B and no "
    "declared palm-oil marker in this snapshot?"
)

REVIEWED_CANONICAL_CYPHER = """
MATCH (b:Brand)<-[:MADE_BY]-(p:Product)
WHERE p.nutriscore_grade IN ['a', 'b']
  AND NOT EXISTS {
    MATCH (p)-[:CONTAINS]->(:Ingredient {tag: 'en:palm-oil'})
  }
WITH b, collect(DISTINCT p) AS products
WHERE size(products) >= 2
RETURN b.tag AS brand, size(products) AS product_count,
       [p IN products | p.code] AS product_codes
ORDER BY product_count DESC, brand
LIMIT 20
""".strip()

SCHEMA_PROMPT = """You translate one question into Cypher 25 for FoodGraph.
Return only one Cypher statement, without Markdown or comments.
Allowed labels: Product, Brand, Category, Ingredient, Allergen, Additive, Label,
Fact, Source, Agent. Allowed relationships: MADE_BY, IN_CATEGORY, CONTAINS,
DECLARES_ALLERGEN, CONTAINS_ADDITIVE, HAS_LABEL, HAS_FACT, VALUE_NODE,
OBSERVED_IN, ATTRIBUTED_TO. Use only MATCH, OPTIONAL MATCH, WHERE, WITH, UNWIND,
RETURN, ORDER BY, and a literal LIMIT from 1 to 50. Never use CALL or writes.
An absent en:palm-oil relationship means only no declared marker in this snapshot.
Question: {question}
"""

_ALLOWED_SCHEMA_NAMES = {
    "Product",
    "Brand",
    "Category",
    "Ingredient",
    "Allergen",
    "Additive",
    "Label",
    "Fact",
    "Source",
    "Agent",
    "MADE_BY",
    "IN_CATEGORY",
    "CONTAINS",
    "DECLARES_ALLERGEN",
    "CONTAINS_ADDITIVE",
    "HAS_LABEL",
    "HAS_FACT",
    "VALUE_NODE",
    "OBSERVED_IN",
    "ATTRIBUTED_TO",
}

_ALLOWED_PROPERTIES = {
    "code",
    "name",
    "lang",
    "nutriscore_grade",
    "nova_group",
    "energy_kcal_100g",
    "fat_100g",
    "saturated_fat_100g",
    "carbohydrates_100g",
    "sugars_100g",
    "fiber_100g",
    "proteins_100g",
    "salt_100g",
    "embedding_text",
    "embedding",
    "embedding_model",
    "snapshot_id",
    "tag",
    "id",
    "predicate",
    "source_field",
    "value_text",
    "value_number",
    "confidence",
    "confidence_kind",
    "url",
    "captured_at",
    "off_last_modified_t",
    "snapshot_sha256",
    "display_name",
    "kind",
}

_FORBIDDEN_KEYWORDS = {
    "ALTER",
    "CALL",
    "CREATE",
    "DELETE",
    "DENY",
    "DETACH",
    "DROP",
    "FOREACH",
    "GRANT",
    "EXPLAIN",
    "FINISH",
    "INDEX",
    "INSERT",
    "LET",
    "LOAD",
    "MERGE",
    "REMOVE",
    "RENAME",
    "REVOKE",
    "SET",
    "SHOW",
    "SKIP",
    "START",
    "STOP",
    "TERMINATE",
    "TRANSACTION",
    "UNION",
    "USE",
    "USING",
    "YIELD",
}

_ALLOWED_CLAUSES = {
    "MATCH",
    "OPTIONAL MATCH",
    "WHERE",
    "WITH",
    "UNWIND",
    "RETURN",
    "ORDER BY",
    "LIMIT",
}
_KNOWN_CLAUSE_RE = re.compile(
    r"\b(?:OPTIONAL\s+MATCH|ORDER\s+BY|LOAD\s+CSV|DETACH\s+DELETE|"
    r"MATCH|WHERE|WITH|UNWIND|RETURN|LIMIT|CALL|CREATE|INSERT|MERGE|SET|"
    r"REMOVE|DELETE|FOREACH|UNION|USE|SHOW|YIELD|FINISH|LET|SKIP|OFFSET)\b",
    flags=re.IGNORECASE,
)


def strip_cypher_fence(text: str) -> str:
    """Accept a single whole-output Markdown fence; never extract a substring."""

    value = text.strip()
    match = re.fullmatch(
        r"```(?:cypher)?\s*\n?(.*?)\n?```", value, flags=re.IGNORECASE | re.DOTALL
    )
    return match.group(1).strip() if match else value


def _mask_strings(query: str) -> str:
    """Replace quoted contents while preserving positions and token boundaries."""

    chars = list(query)
    quote: str | None = None
    index = 0
    while index < len(chars):
        char = chars[index]
        if quote is None:
            if char in {"'", '"'}:
                quote = char
            index += 1
            continue
        if char == "\\":
            chars[index] = " "
            if index + 1 < len(chars):
                chars[index + 1] = " "
                index += 2
                continue
        if char == quote:
            if index + 1 < len(chars) and chars[index + 1] == quote:
                chars[index] = chars[index + 1] = " "
                index += 2
                continue
            quote = None
        chars[index] = " "
        index += 1
    if quote is not None:
        raise ValueError("unterminated string literal")
    return "".join(chars)


def validate_cypher(query: str) -> dict[str, Any]:
    """Validate the deliberately narrow, read-only demo subset."""

    if not isinstance(query, str) or not query.strip():
        return {"valid": False, "error": "query is empty"}
    normalized = strip_cypher_fence(query)
    if any(marker in normalized for marker in (";", "//", "/*", "*/", "`")):
        return {
            "valid": False,
            "error": "semicolons, comments, and quoted identifiers are forbidden",
        }
    try:
        masked = _mask_strings(normalized)
    except ValueError as error:
        return {"valid": False, "error": str(error)}

    words = {word.upper() for word in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", masked)}
    forbidden = sorted(words & _FORBIDDEN_KEYWORDS)
    if forbidden:
        return {"valid": False, "error": f"forbidden keyword: {forbidden[0]}"}
    clauses = {
        " ".join(match.group(0).upper().split())
        for match in _KNOWN_CLAUSE_RE.finditer(masked)
    }
    outside_subset = sorted(clauses - _ALLOWED_CLAUSES)
    if outside_subset:
        return {"valid": False, "error": f"clause is not allowed: {outside_subset[0]}"}
    if not re.match(
        r"^\s*(?:(?:OPTIONAL\s+)?MATCH|UNWIND)\b", masked, flags=re.IGNORECASE
    ):
        return {
            "valid": False,
            "error": "query must start with MATCH, OPTIONAL MATCH, or UNWIND",
        }
    if not re.search(r"\bRETURN\b", masked, flags=re.IGNORECASE):
        return {"valid": False, "error": "query must contain RETURN"}
    limit = re.search(r"\bLIMIT\s+([0-9]+)\s*$", masked, flags=re.IGNORECASE)
    if limit is None or not 1 <= int(limit.group(1)) <= 50:
        return {
            "valid": False,
            "error": "query must end with a literal LIMIT from 1 to 50",
        }

    schema_names = set(re.findall(r":\s*([A-Za-z_][A-Za-z0-9_]*)", masked))
    unknown_schema = sorted(schema_names - _ALLOWED_SCHEMA_NAMES)
    if unknown_schema:
        return {
            "valid": False,
            "error": f"schema name is not allowed: {unknown_schema[0]}",
        }
    if not schema_names:
        return {"valid": False, "error": "query must use an allowlisted label"}

    node_matches = list(
        re.finditer(
            r"(?<![A-Za-z0-9_])\(\s*([A-Za-z_][A-Za-z0-9_]*)?\s*(?::\s*([A-Za-z_][A-Za-z0-9_]*))?",
            masked,
        )
    )
    node_variables = {match.group(1) for match in node_matches if match.group(1)}
    typed_variables = {
        match.group(1) for match in node_matches if match.group(1) and match.group(2)
    }
    untyped_variables = sorted(node_variables - typed_variables)
    if untyped_variables:
        return {
            "valid": False,
            "error": f"node variable lacks an allowlisted label: {untyped_variables[0]}",
        }

    properties = set(re.findall(r"\.\s*([A-Za-z_][A-Za-z0-9_]*)", masked))
    map_keys = set(re.findall(r"(?:\{|,)\s*([A-Za-z_][A-Za-z0-9_]*)\s*:", masked))
    unknown_properties = sorted((properties | map_keys) - _ALLOWED_PROPERTIES)
    if unknown_properties:
        return {
            "valid": False,
            "error": f"property is not allowed: {unknown_properties[0]}",
        }
    if re.search(r"\b[A-Za-z_]\w*\s*\.\s*[A-Za-z_]\w*\s*\(", masked):
        return {"valid": False, "error": "namespaced functions are forbidden"}
    if re.search(r"\b(?:properties|keys)\s*\(", masked, flags=re.IGNORECASE):
        return {"valid": False, "error": "property enumeration is forbidden"}
    if re.search(r"\{[^}]*\.\s*\*", masked):
        return {"valid": False, "error": "property enumeration is forbidden"}
    if re.search(r"(?:\)|\]|\})\s*\[", masked):
        return {"valid": False, "error": "dynamic property access is forbidden"}
    bracket_prefixes = {
        match.group(1).upper()
        for match in re.finditer(r"\b([A-Za-z_]\w*)\s*\[", masked)
    }
    if bracket_prefixes - {"IN", "RETURN"}:
        return {"valid": False, "error": "dynamic property access is forbidden"}
    return {"valid": True, "error": None, "cypher": normalized}


def load_reviewed_cypher_fallback(
    path: str | Path,
    *,
    question: str,
    fixture_sha256: str,
    model: str,
) -> str:
    """Load a fixture-bound fallback for the exact reviewed CQ2 prompt."""

    if question != CANONICAL_TEXT2CYPHER_QUESTION:
        raise ValueError(
            "reviewed Cypher fallback applies only to the canonical question"
        )
    with Path(path).open(encoding="utf-8") as handle:
        artifact = json.load(handle)
    if (
        not isinstance(artifact, Mapping)
        or set(artifact)
        != {
            "canonical_question",
            "canonical_text2cypher_question",
            "cypher",
            "dimension",
            "fixture_sha256",
            "model",
            "query_embedding",
        }
        or artifact.get("canonical_text2cypher_question") != question
        or artifact.get("fixture_sha256") != fixture_sha256
        or artifact.get("model") != model
        or not isinstance(artifact.get("cypher"), str)
    ):
        raise ValueError("reviewed Cypher fallback metadata mismatch")
    decision = validate_cypher(artifact["cypher"])
    if not decision["valid"]:
        raise ValueError(f"reviewed Cypher fallback is unsafe: {decision['error']}")
    return decision["cypher"]


def generate_cypher(client: Any, *, model: str, question: str) -> str:
    """Generate query text only; validation and execution are separate gates."""

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": SCHEMA_PROMPT.format(question=question)}],
        temperature=0,
    )
    content = response.choices[0].message.content
    if not isinstance(content, str):
        raise ValueError("Text2Cypher endpoint returned no text")
    return strip_cypher_fence(content)


def execute_readonly_cypher(
    driver: Any,
    cypher: str,
    *,
    parameters: Mapping[str, Any] | None = None,
    database: str,
    timeout_seconds: float = 5.0,
    display: Callable[[str], None] | None = print,
) -> dict[str, Any]:
    """Display, validate, EXPLAIN, then execute in a read transaction."""

    if display is not None:
        display(cypher)
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    validation = validate_cypher(cypher)
    result: dict[str, Any] = {
        "cypher": cypher,
        "parameters": dict(parameters or {}),
        "validation": validation,
        "explain": None,
        "rows": [],
        "error": validation["error"],
        "fallback_used": False,
    }
    if database != "foodgraph":
        result["error"] = "query execution is restricted to database 'foodgraph'"
        return result
    if not validation["valid"]:
        return result

    from neo4j import unit_of_work

    params = dict(parameters or {})

    @unit_of_work(timeout=timeout_seconds)
    def explain(tx: Any) -> dict[str, Any]:
        summary = tx.run(f"EXPLAIN {validation['cypher']}", **params).consume()
        plan = summary.plan or {}
        return {"ok": True, "operator_type": plan.get("operatorType")}

    @unit_of_work(timeout=timeout_seconds)
    def execute(tx: Any) -> list[dict[str, Any]]:
        return [record.data() for record in tx.run(validation["cypher"], **params)]

    try:
        with driver.session(database=database) as session:
            result["explain"] = session.execute_read(explain)
            result["rows"] = session.execute_read(execute)
        result["error"] = None
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"
    return result


def run_text2cypher(
    driver: Any,
    *,
    question: str,
    generator: Callable[[str], str],
    database: str,
    parameters: Mapping[str, Any] | None = None,
    reviewed_fallback: str = REVIEWED_CANONICAL_CYPHER,
    display: Callable[[str], None] | None = print,
) -> dict[str, Any]:
    """Use a labeled reviewed fallback only for the exact canonical question."""

    generated: str | None = None
    fallback_reason: str | None = None
    try:
        generated = generator(question)
        if display is not None:
            display(generated)
        validation = validate_cypher(generated)
        if not validation["valid"]:
            fallback_reason = f"generated query rejected: {validation['error']}"
        else:
            result = execute_readonly_cypher(
                driver,
                validation["cypher"],
                parameters=parameters,
                database=database,
                display=None,
            )
            result["generated_cypher"] = generated
            if result["error"] is None:
                result["fallback_reason"] = None
                return result
            fallback_reason = (
                f"generated query failed EXPLAIN/execution: {result['error']}"
            )
    except Exception as error:
        fallback_reason = f"generation unavailable: {type(error).__name__}"

    if question != CANONICAL_TEXT2CYPHER_QUESTION:
        return {
            "generated_cypher": generated,
            "cypher": generated,
            "parameters": dict(parameters or {}),
            "validation": validate_cypher(generated or ""),
            "explain": None,
            "rows": [],
            "error": fallback_reason,
            "fallback_used": False,
            "fallback_reason": None,
        }

    result = execute_readonly_cypher(
        driver,
        reviewed_fallback,
        parameters=parameters,
        database=database,
        display=display,
    )
    result.update(
        {
            "generated_cypher": generated,
            "fallback_used": True,
            "fallback_reason": fallback_reason,
        }
    )
    return result
