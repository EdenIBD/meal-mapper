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
Fact, Source, Agent, ExternalRecipe, ExternalRecipeVersion, IngredientConcept,
RecipeNetworkSource. Allowed relationships: MADE_BY, IN_CATEGORY, CONTAINS,
DECLARES_ALLERGEN, CONTAINS_ADDITIVE, HAS_LABEL, HAS_FACT, VALUE_NODE,
OBSERVED_IN, ATTRIBUTED_TO, HAS_VERSION, USES, SOURCED_FROM,
MATCHES_FOODGRAPH_INGREDIENT. Use only MATCH, OPTIONAL MATCH, WHERE, WITH,
UNWIND, RETURN, ORDER BY, and a literal LIMIT from 1 to 50. Never use CALL or writes.
Product properties: code, name, lang, nutriscore_grade, nova_group,
energy_kcal_100g, fat_100g, saturated_fat_100g, carbohydrates_100g,
sugars_100g, fiber_100g, proteins_100g, salt_100g. Nutrition values are direct
Product properties; do not traverse Fact or VALUE_NODE for nutrition questions.
When ordering or comparing an optional numeric property, add a WHERE condition
that excludes null values before ORDER BY.
Entity tag properties use tag. Fact properties: id, predicate, source_field,
value_text, value_number, confidence, confidence_kind. Source properties: id,
url, captured_at. Alias every returned expression with AS.
Relationship directions are Product-[:MADE_BY]->Brand,
Product-[:IN_CATEGORY]->Category, Product-[:CONTAINS]->Ingredient,
Product-[:DECLARES_ALLERGEN]->Allergen, Product-[:CONTAINS_ADDITIVE]->Additive,
Product-[:HAS_LABEL]->Label, Product-[:HAS_FACT]->Fact,
Fact-[:OBSERVED_IN]->Source. The recipe path is
ExternalRecipe-[:HAS_VERSION]->ExternalRecipeVersion-[:USES]->IngredientConcept,
ExternalRecipeVersion-[:SOURCED_FROM]->RecipeNetworkSource and
IngredientConcept-[:MATCHES_FOODGRAPH_INGREDIENT]->Ingredient.
MATCHES_FOODGRAPH_INGREDIENT exposes method, channel, score, matcher_version and
reviewed. When a recipe-to-product answer treats a bridge as ingredient identity,
require bridge.reviewed = true; unreviewed links are discovery suggestions only.
Brand, Category, Ingredient, Allergen, Additive and
Label expose only tag, never name. Nutri-Score grades and normalized tags are
lowercase. Use WITH for aggregation filters because Cypher has no GROUP BY.
Return scalar properties only, never a whole node. Every query must finish with
ORDER BY followed by a literal LIMIT between 1 and 50. Normalized tags are
lowercase and prefixed with en:, for example en:milk and en:organic.
FoodGraph vocabulary: "declares milk" means DECLARES_ALLERGEN to Allergen
{{tag: 'en:milk'}}; "organic label" means HAS_LABEL to Label
{{tag: 'en:organic'}}; "hazelnut ingredient" means CONTAINS to Ingredient
{{tag: 'en:hazelnut'}}; "breakfast cereals" means IN_CATEGORY to Category
{{tag: 'en:breakfast-cereals'}}; "palm-oil marker" means CONTAINS to Ingredient
{{tag: 'en:palm-oil'}}. Never invent a Product property for these concepts.
Use these exact Cypher shapes, changing only tags, thresholds and return fields
required by the question:
MATCH (p:Product) RETURN p.code AS code, p.name AS product ORDER BY code LIMIT 50
MATCH (p:Product)-[:CONTAINS]->(i:Ingredient {{tag: 'en:cocoa'}})
RETURN p.code AS code, p.name AS product ORDER BY code LIMIT 50
MATCH (p:Product)-[:DECLARES_ALLERGEN]->(a:Allergen {{tag: 'en:milk'}})
RETURN p.code AS code, p.name AS product ORDER BY code LIMIT 50
MATCH (p:Product)-[:HAS_LABEL]->(l:Label {{tag: 'en:organic'}})
RETURN p.code AS code, p.name AS product ORDER BY code LIMIT 50
MATCH (c:Category {{tag: 'en:breakfast-cereals'}})<-[:IN_CATEGORY]-(p:Product)
RETURN p.code AS code, p.name AS product, p.nutriscore_grade AS nutriscore
ORDER BY code LIMIT 50
MATCH (b:Brand)<-[:MADE_BY]-(p:Product)
WITH b, count(DISTINCT p) AS product_count WHERE product_count >= 2
RETURN b.tag AS brand, product_count AS product_count
ORDER BY product_count DESC, brand LIMIT 20
MATCH (p:Product) WHERE p.proteins_100g >= 10
RETURN p.code AS code, p.name AS product, p.proteins_100g AS proteins_100g
ORDER BY proteins_100g DESC, code LIMIT 20
MATCH (a:Additive)<-[:CONTAINS_ADDITIVE]-(p:Product)
RETURN a.tag AS additive, count(DISTINCT p) AS product_count
ORDER BY product_count DESC, additive LIMIT 20
MATCH (p:Product)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->(s:Source)
RETURN p.code AS code, count(DISTINCT f) AS fact_count, s.url AS source_url
ORDER BY fact_count DESC, code LIMIT 10
MATCH (r:ExternalRecipe)-[:HAS_VERSION]->(v:ExternalRecipeVersion)
MATCH (v)-[:USES]->(c:IngredientConcept)-[bridge:MATCHES_FOODGRAPH_INGREDIENT]->(i:Ingredient)
WHERE bridge.reviewed = true
RETURN r.id AS recipe_id, r.title AS recipe, count(DISTINCT i) AS linked_ingredients
ORDER BY linked_ingredients DESC, recipe LIMIT 20
MATCH (b:Brand)<-[:MADE_BY]-(p:Product)
WHERE p.nutriscore_grade IN ['a', 'b'] AND NOT EXISTS {{
  MATCH (p)-[:CONTAINS]->(:Ingredient {{tag: 'en:palm-oil'}})
}}
WITH b, collect(DISTINCT p) AS products WHERE size(products) >= 2
RETURN b.tag AS brand, size(products) AS product_count,
       [p IN products | p.code] AS product_codes
ORDER BY product_count DESC, brand LIMIT 20
For a plain filtered product listing use LIMIT 50. For aggregates or numeric
rankings use LIMIT 20, except the reified-fact ranking shape uses LIMIT 10.
For Nutri-Score A/B, compare p.nutriscore_grade with lowercase 'a'/'b'.
"Most often" means ORDER BY count DESC; do not use max(), GROUP BY, or HAVING.
An absent en:palm-oil relationship means only no declared marker in this snapshot.
Final checklist: Nutri-Score literals are lowercase. Category tags belong on a
Category node, never on a relationship. Protein rankings use exactly the shown
three return fields, ORDER BY proteins_100g DESC, code LIMIT 20. Plain product
listings use LIMIT 50. Aggregations use WITH, never GROUP BY or HAVING.
Question: {question}
"""

REPAIR_PROMPT = """Your previous Cypher candidate failed the local safety gate.
Return one corrected Cypher statement only, without Markdown or comments.
Question: {question}
Rejected candidate: {candidate}
Safety error: {error}

Follow every schema and output rule below:
{schema}
"""

QUERY_PLAN_PROMPT = """Classify one FoodGraph question into exactly one intent
and extract the relevant slots. Use null for every irrelevant slot.
product_nutriscore = filter products by a Nutri-Score grade only; grade a-e.
The phrase "Nutri-Score A" always means product_nutriscore with grade "a";
it is never a Category tag. Example: "Which products have Nutri-Score A?"
maps to intent product_nutriscore, grade "a", tag null.
brand_min_products = count products per brand; minimum is an integer.
product_allergen = products that declare an allergen such as milk; tag en:milk.
product_category_nutriscore = products in a category such as breakfast cereals;
tag en:breakfast-cereals.
product_ingredient = products containing an ingredient tag such as hazelnut;
tag en:hazelnut.
brand_ab_without_palm_oil = brands with A/B products and no declared palm-oil
ingredient marker.
product_label = products with a normalized label such as organic; tag en:organic.
product_protein_threshold = products above a protein-per-100g threshold.
additive_frequency = count products per additive tag.
product_fact_source = count reified facts per product and show its source.
unsupported = anything outside these query families.
Question: {question}
"""

_QUERY_PLAN_INTENTS = (
    "product_nutriscore",
    "brand_min_products",
    "product_allergen",
    "product_category_nutriscore",
    "product_ingredient",
    "brand_ab_without_palm_oil",
    "product_label",
    "product_protein_threshold",
    "additive_frequency",
    "product_fact_source",
    "unsupported",
)

_QUERY_PLAN_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "foodgraph_query_plan",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "intent": {"type": "string", "enum": list(_QUERY_PLAN_INTENTS)},
                "tag": {"type": ["string", "null"]},
                "grade": {"type": ["string", "null"]},
                "threshold": {"type": ["number", "null"]},
                "minimum": {"type": ["integer", "null"]},
            },
            "required": ["intent", "tag", "grade", "threshold", "minimum"],
        },
    },
}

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
    "ExternalRecipe",
    "ExternalRecipeVersion",
    "IngredientConcept",
    "RecipeNetworkSource",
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
    "HAS_VERSION",
    "USES",
    "SOURCED_FROM",
    "MATCHES_FOODGRAPH_INGREDIENT",
}

_LABEL_PROPERTIES = {
    "Product": {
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
    },
    "Brand": {"tag"},
    "Category": {"tag"},
    "Ingredient": {"tag"},
    "Allergen": {"tag"},
    "Additive": {"tag"},
    "Label": {"tag"},
    "Fact": {
        "id",
        "predicate",
        "source_field",
        "value_text",
        "value_number",
        "confidence",
        "confidence_kind",
    },
    "Source": {"id", "url", "captured_at", "off_last_modified_t"},
    "Agent": {"id", "display_name", "kind"},
    "ExternalRecipe": {"id", "title", "url", "language", "page_id"},
    "ExternalRecipeVersion": {
        "id",
        "revision_id",
        "revision_sha1",
        "revision_timestamp",
        "revision_url",
        "summary",
        "categories",
        "diet_tags",
    },
    "IngredientConcept": {"id", "name"},
    "RecipeNetworkSource": {
        "id",
        "name",
        "url",
        "license",
        "retrieved_at",
        "snapshot_sha256",
    },
}
_ALLOWED_PROPERTIES = set().union(*_LABEL_PROPERTIES.values()) | {
    "channel",
    "matcher_version",
    "method",
    "position",
    "reviewed",
    "score",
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
    if re.search(r"-\[[^\]]*\{[^\]]*\}", masked):
        return {
            "valid": False,
            "error": (
                "relationship properties are not allowed; put tag filters on "
                "the related typed node"
            ),
        }

    node_matches = list(
        re.finditer(
            r"(?<![A-Za-z0-9_])\(\s*([A-Za-z_][A-Za-z0-9_]*)?\s*(?::\s*([A-Za-z_][A-Za-z0-9_]*))?",
            masked,
        )
    )
    node_variables = {match.group(1) for match in node_matches if match.group(1)}
    variable_labels = {
        str(match.group(1)): str(match.group(2))
        for match in node_matches
        if match.group(1) and match.group(2)
    }
    typed_variables = set(variable_labels)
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
    for variable, property_name in re.findall(
        r"\b([A-Za-z_]\w*)\s*\.\s*([A-Za-z_]\w*)", masked
    ):
        label = variable_labels.get(variable)
        if label and property_name not in _LABEL_PROPERTIES[label]:
            return {
                "valid": False,
                "error": f"property {property_name} is not allowed on label {label}",
            }
    for node in re.finditer(
        r"\(\s*(?:[A-Za-z_]\w*\s*)?:\s*([A-Za-z_]\w*)\s*\{([^}]*)\}",
        masked,
    ):
        label, body = node.groups()
        for property_name in re.findall(r"(?:^|,)\s*([A-Za-z_]\w*)\s*:", body):
            if property_name not in _LABEL_PROPERTIES[label]:
                return {
                    "valid": False,
                    "error": f"property {property_name} is not allowed on label {label}",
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

    return_match = list(re.finditer(r"\bRETURN\b", masked, flags=re.IGNORECASE))[-1]
    return_body = masked[return_match.end() : limit.start()]
    return_body = re.split(
        r"\bORDER\s+BY\b", return_body, maxsplit=1, flags=re.IGNORECASE
    )[0]
    relationship_variables = {
        match.group(1) for match in re.finditer(r"-\[\s*([A-Za-z_]\w*)\b", masked)
    }
    path_variables = {
        match.group(1)
        for match in re.finditer(
            r"\b(?:OPTIONAL\s+)?MATCH\s+([A-Za-z_]\w*)\s*=\s*\(",
            masked,
            flags=re.IGNORECASE,
        )
    }
    for variable in sorted(relationship_variables | path_variables):
        if re.search(rf"\b{re.escape(variable)}\b", return_body):
            return {
                "valid": False,
                "error": f"returning relationship or path variable is forbidden: {variable}",
            }
    for variable in typed_variables:
        safe_body = re.sub(
            rf"\bcount\s*\(\s*(?:DISTINCT\s+)?{re.escape(variable)}\s*\)",
            "",
            return_body,
            flags=re.IGNORECASE,
        )
        safe_body = re.sub(
            rf"\b{re.escape(variable)}\s+IN\b", "", safe_body, flags=re.IGNORECASE
        )
        if re.search(
            rf"\b{re.escape(variable)}\b(?!\s*\.)", safe_body, flags=re.IGNORECASE
        ):
            return {
                "valid": False,
                "error": f"returning whole node variable is forbidden: {variable}",
            }

    for start, end in re.findall(
        r"\brange\s*\(\s*(-?\d+)\s*,\s*(-?\d+)", masked, flags=re.IGNORECASE
    ):
        if abs(int(end) - int(start)) + 1 > 10_000:
            return {"valid": False, "error": "range cardinality exceeds 10000"}

    for bounds in re.findall(
        r"\[[^\]]*\*\s*([0-9]*\s*(?:\.\.\s*[0-9]*)?)[^\]]*\]", masked
    ):
        value = bounds.replace(" ", "")
        if ".." not in value:
            return {
                "valid": False,
                "error": "unbounded variable-length path is forbidden",
            }
        _minimum, maximum = value.split("..", 1)
        if not maximum or int(maximum) > 5:
            return {"valid": False, "error": "variable-length path exceeds 5 hops"}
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


def _normalize_plan_tag(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("query plan requires a normalized tag")
    tag = value.strip().casefold()
    if tag.startswith("en:"):
        tag = tag[3:]
    tag = re.sub(r"[\s_]+", "-", tag)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tag):
        raise ValueError("query plan tag is not safe")
    return f"en:{tag}"


def _question_minimum(question: str) -> int | None:
    """Extract only an explicit product-count lower bound from the question."""

    words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
    }
    normalized = question.casefold()
    value_pattern = "|".join((*words, r"[0-9]+"))
    match = re.search(
        rf"\bat\s+least\s+(?P<value>{value_pattern})\s+products?\b",
        normalized,
    )
    if not match:
        return None
    value = match.group("value")
    return words.get(value, int(value) if value.isdigit() else 0)


def _format_number(value: float) -> str:
    return str(int(value)) if value.is_integer() else str(value)


def compile_query_plan(plan: Mapping[str, Any], *, question: str) -> str:
    """Compile one validated semantic plan into an allowlisted Cypher shape."""

    intent = plan.get("intent")
    if intent not in _QUERY_PLAN_INTENTS or intent == "unsupported":
        raise ValueError("question is outside the schema-guided query families")

    if intent == "product_nutriscore":
        grade = str(plan.get("grade") or plan.get("tag") or "").casefold()
        if grade not in {"a", "b", "c", "d", "e"}:
            raise ValueError("query plan has an invalid Nutri-Score grade")
        cypher = (
            "MATCH (p:Product) "
            f"WHERE p.nutriscore_grade = '{grade}' "
            "RETURN p.code AS code, p.name AS product "
            "ORDER BY code LIMIT 50"
        )
    elif intent == "brand_min_products":
        raw_minimum = plan.get("minimum")
        question_value = _question_minimum(question)
        if question_value is not None:
            raw_minimum = question_value
        elif not isinstance(raw_minimum, int):
            raw_minimum = 2
        if not 1 <= raw_minimum <= 50:
            raise ValueError("query plan minimum is outside 1..50")
        cypher = (
            "MATCH (b:Brand)<-[:MADE_BY]-(p:Product) "
            "WITH b, count(DISTINCT p) AS product_count "
            f"WHERE product_count >= {raw_minimum} "
            "RETURN b.tag AS brand, product_count AS product_count "
            "ORDER BY product_count DESC, brand LIMIT 20"
        )
    elif intent in {
        "product_allergen",
        "product_category_nutriscore",
        "product_ingredient",
        "product_label",
    }:
        tag = _normalize_plan_tag(plan.get("tag"))
        if intent == "product_allergen":
            cypher = (
                "MATCH (p:Product)-[:DECLARES_ALLERGEN]->"
                f"(a:Allergen {{tag: '{tag}'}}) "
                "RETURN p.code AS code, p.name AS product "
                "ORDER BY code LIMIT 50"
            )
        elif intent == "product_category_nutriscore":
            cypher = (
                f"MATCH (c:Category {{tag: '{tag}'}})<-[:IN_CATEGORY]-"
                "(p:Product) RETURN p.code AS code, p.name AS product, "
                "p.nutriscore_grade AS nutriscore ORDER BY code LIMIT 50"
            )
        elif intent == "product_ingredient":
            cypher = (
                "MATCH (p:Product)-[:CONTAINS]->"
                f"(i:Ingredient {{tag: '{tag}'}}) "
                "RETURN p.code AS code, p.name AS product "
                "ORDER BY code LIMIT 50"
            )
        else:
            cypher = (
                "MATCH (p:Product)-[:HAS_LABEL]->"
                f"(l:Label {{tag: '{tag}'}}) "
                "RETURN p.code AS code, p.name AS product "
                "ORDER BY code LIMIT 50"
            )
    elif intent == "brand_ab_without_palm_oil":
        cypher = REVIEWED_CANONICAL_CYPHER
    elif intent == "product_protein_threshold":
        threshold = plan.get("threshold")
        if not isinstance(threshold, (int, float)):
            threshold = _question_number(question)
        if threshold is None or not 0 <= float(threshold) <= 100:
            raise ValueError("query plan protein threshold is outside 0..100")
        literal = _format_number(float(threshold))
        cypher = (
            f"MATCH (p:Product) WHERE p.proteins_100g >= {literal} "
            "RETURN p.code AS code, p.name AS product, "
            "p.proteins_100g AS proteins_100g "
            "ORDER BY proteins_100g DESC, code LIMIT 20"
        )
    elif intent == "additive_frequency":
        cypher = (
            "MATCH (a:Additive)<-[:CONTAINS_ADDITIVE]-(p:Product) "
            "RETURN a.tag AS additive, count(DISTINCT p) AS product_count "
            "ORDER BY product_count DESC, additive LIMIT 20"
        )
    else:
        cypher = (
            "MATCH (p:Product)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->"
            "(s:Source) RETURN p.code AS code, count(DISTINCT f) AS fact_count, "
            "s.url AS source_url ORDER BY fact_count DESC, code LIMIT 10"
        )

    decision = validate_cypher(cypher)
    if not decision["valid"]:
        raise ValueError(f"compiled query failed the safety gate: {decision['error']}")
    return str(decision["cypher"])


def _generate_direct_cypher(client: Any, *, model: str, question: str) -> str:
    """Generate directly, with one bounded repair after local rejection."""

    prompt = SCHEMA_PROMPT.format(question=question)
    candidate = ""
    for attempt in range(2):
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        content = response.choices[0].message.content
        if not isinstance(content, str):
            raise ValueError("Text2Cypher endpoint returned no text")
        candidate = strip_cypher_fence(content)
        decision = validate_cypher(candidate)
        if decision["valid"] or attempt == 1:
            return candidate
        prompt = REPAIR_PROMPT.format(
            question=question,
            candidate=candidate,
            error=decision["error"],
            schema=SCHEMA_PROMPT.format(question=question),
        )
    return candidate


def generate_cypher(client: Any, *, model: str, question: str) -> str:
    """Plan and compile first; use strict direct generation only as a fallback."""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": QUERY_PLAN_PROMPT.format(question=question)}
            ],
            response_format=_QUERY_PLAN_RESPONSE_FORMAT,
            temperature=0,
        )
        content = response.choices[0].message.content
        if not isinstance(content, str):
            raise ValueError("Text2Cypher planner returned no text")
        plan = json.loads(strip_cypher_fence(content))
        if not isinstance(plan, Mapping):
            raise ValueError("Text2Cypher planner returned a non-object")
        return compile_query_plan(plan, question=question)
    except Exception:
        return _generate_direct_cypher(client, model=model, question=question)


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
    except Exception:
        result["error"] = "query failed during EXPLAIN or read execution"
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

    if (
        " ".join(question.split()).casefold()
        != " ".join(CANONICAL_TEXT2CYPHER_QUESTION.split()).casefold()
    ):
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
