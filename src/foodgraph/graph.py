"""Neo4j boundary and deterministic FoodGraph projection."""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from neo4j import Driver, GraphDatabase

from foodgraph.config import DEMO_DATABASE, Settings, require_demo_database
from foodgraph.retrieval import build_embedding_text


PROJECT_MARKER = "foodgraph-kg-assistant"
RECIPE_PROJECT_MARKER = "foodgraph-recipe-studio"
RECIPE_NETWORK_PROJECT_MARKER = "foodgraph-recipe-network"
METADATA_ID = "active"
RECIPE_METADATA_ID = "active"
VECTOR_INDEX = "product_embedding"
LEXICAL_INDEX = "product_lexical"
VECTOR_DIMENSIONS = 768
SOURCE_AGENT = {
    "id": "openfoodfacts-community",
    "display_name": "Open Food Facts community",
    "kind": "source-community",
}
RECIPE_AGENT = {
    "id": "foodgraph-team",
    "display_name": "FoodGraph team",
    "kind": "project-recipe-editor",
}
REPO_ROOT = Path(__file__).resolve().parents[2]

TAG_MAPPINGS = {
    "brands_tags": ("Brand", "MADE_BY", "brand"),
    "categories_tags": ("Category", "IN_CATEGORY", "category"),
    "ingredients_tags": ("Ingredient", "CONTAINS", "contains_ingredient"),
    "allergens_tags": ("Allergen", "DECLARES_ALLERGEN", "declares_allergen"),
    "additives_tags": ("Additive", "CONTAINS_ADDITIVE", "contains_additive"),
    "labels_tags": ("Label", "HAS_LABEL", "has_label"),
}
NUTRIMENT_KEYS = (
    "energy_kcal_100g",
    "fat_100g",
    "saturated_fat_100g",
    "carbohydrates_100g",
    "sugars_100g",
    "fiber_100g",
    "proteins_100g",
    "salt_100g",
)
LABELS = (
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
    "FoodGraphMetadata",
)
RELATIONSHIPS = (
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
)


class GraphError(RuntimeError):
    """Base error for FoodGraph graph operations."""


class FixtureMismatchError(GraphError):
    """Raised before two fixture snapshots can be mixed."""


class RuntimeContractError(GraphError):
    """Raised when the connected Neo4j runtime violates the demo contract."""


def open_driver(settings: Settings) -> Driver:
    """Open a driver; callers must still pass ``settings.database`` per session."""

    require_demo_database(settings.database)
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        connection_timeout=5.0,
    )


def validate_runtime_info(version: str, edition: str) -> None:
    if not version.startswith("2026.06."):
        raise RuntimeContractError(
            "FoodGraph requires Neo4j 2026.06.x; connected runtime reported " + version
        )
    if "enterprise" not in edition.lower():
        raise RuntimeContractError(
            "FoodGraph requires an Enterprise Developer database for the dedicated "
            f"{DEMO_DATABASE!r} database"
        )


def verify_runtime(driver: Driver, database: str) -> dict[str, str]:
    require_demo_database(database)
    with driver.session(database=database) as session:
        record = session.run(
            "CALL dbms.components() YIELD name, versions, edition "
            "WHERE name = 'Neo4j Kernel' "
            "RETURN versions[0] AS version, edition"
        ).single(strict=True)
    info = {"version": record["version"], "edition": record["edition"]}
    validate_runtime_info(info["version"], info["edition"])
    return info


def load_cypher_statements(path: Path) -> list[str]:
    return [
        statement.strip()
        for statement in path.read_text(encoding="utf-8").split(";")
        if statement.strip()
    ]


def load_named_queries(path: Path | None = None) -> dict[str, str]:
    """Load ``// name: ...`` delimited canonical queries."""

    queries: dict[str, str] = {}
    for statement in load_cypher_statements(
        path or REPO_ROOT / "cypher/demo_queries.cypher"
    ):
        lines = statement.splitlines()
        marker = next(
            (line for line in lines if line.strip().startswith("// name:")), None
        )
        if marker is None:
            raise GraphError("canonical query is missing a // name: marker")
        name = marker.split(":", 1)[1].strip()
        body = "\n".join(line for line in lines if line != marker).strip()
        if not name or name in queries or not body:
            raise GraphError(f"invalid or duplicate canonical query name: {name!r}")
        queries[name] = body
    return queries


def apply_schema(driver: Driver, database: str) -> None:
    require_demo_database(database)
    statements = load_cypher_statements(REPO_ROOT / "cypher/schema.cypher")
    with driver.session(database=database) as session:
        for statement in statements:
            session.run(statement).consume()


def vector_index_status(driver: Driver, database: str) -> dict[str, Any] | None:
    require_demo_database(database)
    with driver.session(database=database) as session:
        record = session.run(
            "SHOW VECTOR INDEXES YIELD name, state, options "
            "WHERE name = $name RETURN name, state, options",
            name=VECTOR_INDEX,
        ).single()
    return dict(record) if record is not None else None


def lexical_index_status(driver: Driver, database: str) -> dict[str, Any] | None:
    require_demo_database(database)
    with driver.session(database=database) as session:
        record = session.run(
            "SHOW FULLTEXT INDEXES YIELD name, state, labelsOrTypes, properties "
            "WHERE name = $name RETURN name, state, labelsOrTypes, properties",
            name=LEXICAL_INDEX,
        ).single()
    return dict(record) if record is not None else None


def vector_dimensions(status: Mapping[str, Any]) -> int | None:
    options = status.get("options") or {}
    config = options.get("indexConfig") or {}
    value = config.get("vector.dimensions")
    return int(value) if value is not None else None


def wait_for_vector_index(
    driver: Driver,
    database: str,
    *,
    timeout: float = 30.0,
    poll_interval: float = 0.25,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = vector_index_status(driver, database)
        if status and status.get("state") == "ONLINE":
            if vector_dimensions(status) != VECTOR_DIMENSIONS:
                raise RuntimeContractError(
                    f"vector index {VECTOR_INDEX!r} must have {VECTOR_DIMENSIONS} dimensions"
                )
            return status
        time.sleep(poll_interval)
    raise RuntimeContractError(
        f"vector index {VECTOR_INDEX!r} did not become ONLINE within {timeout:g}s"
    )


def wait_for_lexical_index(
    driver: Driver,
    database: str,
    *,
    timeout: float = 30.0,
    poll_interval: float = 0.25,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = lexical_index_status(driver, database)
        if status and status.get("state") == "ONLINE":
            return status
        time.sleep(poll_interval)
    raise RuntimeContractError(
        f"full-text index {LEXICAL_INDEX!r} did not become ONLINE within {timeout:g}s"
    )


def assert_fixture_hash(stored: str | None, incoming: str) -> None:
    if stored is not None and stored != incoming:
        raise FixtureMismatchError(
            "database already contains another fixture snapshot; run only on the "
            "local demo database: python scripts/reset_graph.py --database foodgraph "
            "--confirm-delete-demo-data"
        )


def _guard_fixture_tx(tx: Any, fixture_sha256: str, snapshot_id: str) -> None:
    record = tx.run(
        "MERGE (m:FoodGraphMetadata {id: $metadata_id}) "
        "ON CREATE SET m.fixture_sha256 = $fixture_sha256, "
        "              m.snapshot_id = $snapshot_id "
        "SET m.foodgraph_project = $project "
        "RETURN m.fixture_sha256 AS fixture_sha256",
        metadata_id=METADATA_ID,
        fixture_sha256=fixture_sha256,
        snapshot_id=snapshot_id,
        project=PROJECT_MARKER,
    ).single(strict=True)
    assert_fixture_hash(record["fixture_sha256"], fixture_sha256)


def fact_id(snapshot_id: str, product_code: str, predicate: str, value: Any) -> str:
    payload = json.dumps(
        [snapshot_id, product_code, predicate, value],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _text_fact(
    snapshot_id: str,
    code: str,
    predicate: str,
    source_field: str,
    value: str,
) -> dict[str, Any]:
    return {
        "id": fact_id(snapshot_id, code, predicate, value),
        "predicate": predicate,
        "source_field": source_field,
        "value_text": value,
        "value_number": None,
        "confidence": 1.0,
        "confidence_kind": "structured-copy",
    }


def _number_fact(
    snapshot_id: str,
    code: str,
    predicate: str,
    source_field: str,
    value: int | float,
) -> dict[str, Any]:
    if isinstance(value, bool) or not math.isfinite(value):
        raise GraphError(f"invalid numeric fact for {source_field}")
    return {
        "id": fact_id(snapshot_id, code, predicate, value),
        "predicate": predicate,
        "source_field": source_field,
        "value_text": None,
        "value_number": value,
        "confidence": 1.0,
        "confidence_kind": "structured-copy",
    }


def project_batch(
    products: Sequence[Mapping[str, Any]], manifest: Mapping[str, Any]
) -> dict[str, Any]:
    snapshot_id = str(manifest["snapshot_id"])
    fixture_sha256 = str(manifest["fixture"]["sha256"])
    captured_at = str(manifest["captured_at"])
    product_rows: list[dict[str, Any]] = []
    entity_rows = {field: [] for field in TAG_MAPPINGS}
    scalar_rows: list[dict[str, Any]] = []

    for product in products:
        code = str(product["code"])
        properties = {
            "name": product["product_name"],
            "lang": product["lang"],
            "nutriscore_grade": product.get("nutriscore_grade"),
            "nova_group": product.get("nova_group"),
            "image_front_url": product.get("image_front_url"),
            "snapshot_id": snapshot_id,
            "embedding_text": build_embedding_text(product),
        }
        properties.update(product["nutriments"])
        source_id = f"off:{code}@{product['last_modified_t']}"
        product_rows.append(
            {
                "code": code,
                "properties": properties,
                "source": {
                    "id": source_id,
                    "url": product["source_url"],
                    "captured_at": captured_at,
                    "off_last_modified_t": product["last_modified_t"],
                    "snapshot_id": snapshot_id,
                    "snapshot_sha256": fixture_sha256,
                },
            }
        )

        for field, (_label, _relationship, predicate) in TAG_MAPPINGS.items():
            for tag in product[field]:
                entity_rows[field].append(
                    {
                        "product_code": code,
                        "source_id": source_id,
                        "tag": tag,
                        "fact": _text_fact(
                            snapshot_id, code, predicate, f"{field}[]", tag
                        ),
                    }
                )

        scalar_rows.append(
            {
                "product_code": code,
                "source_id": source_id,
                "fact": _text_fact(
                    snapshot_id,
                    code,
                    "product_name",
                    "product_name",
                    str(product["product_name"]),
                ),
            }
        )
        if product.get("nutriscore_grade") is not None:
            scalar_rows.append(
                {
                    "product_code": code,
                    "source_id": source_id,
                    "fact": _text_fact(
                        snapshot_id,
                        code,
                        "nutriscore_grade",
                        "nutriscore_grade",
                        str(product["nutriscore_grade"]),
                    ),
                }
            )
        for key in NUTRIMENT_KEYS:
            value = product["nutriments"][key]
            if value is not None:
                scalar_rows.append(
                    {
                        "product_code": code,
                        "source_id": source_id,
                        "fact": _number_fact(
                            snapshot_id,
                            code,
                            f"nutriment.{key}",
                            f"nutriments.{key}",
                            value,
                        ),
                    }
                )

    return {
        "products": product_rows,
        "entities": entity_rows,
        "scalar_facts": scalar_rows,
    }


_UPSERT_PRODUCTS = """
MERGE (agent:Agent {id: $agent.id})
SET agent.display_name = $agent.display_name,
    agent.kind = $agent.kind,
    agent.foodgraph_project = $project
WITH agent
UNWIND $rows AS row
MERGE (p:Product {code: row.code})
SET p += row.properties,
    p.foodgraph_project = $project
MERGE (s:Source {id: row.source.id})
SET s.url = row.source.url,
    s.captured_at = row.source.captured_at,
    s.off_last_modified_t = row.source.off_last_modified_t,
    s.snapshot_id = row.source.snapshot_id,
    s.snapshot_sha256 = row.source.snapshot_sha256,
    s.foodgraph_project = $project
""".strip()

_UPSERT_SCALAR_FACTS = """
UNWIND $rows AS row
MATCH (p:Product {code: row.product_code})
MATCH (s:Source {id: row.source_id})
MATCH (agent:Agent {id: $agent_id})
MERGE (f:Fact {id: row.fact.id})
SET f.predicate = row.fact.predicate,
    f.source_field = row.fact.source_field,
    f.value_text = row.fact.value_text,
    f.value_number = row.fact.value_number,
    f.confidence = row.fact.confidence,
    f.confidence_kind = row.fact.confidence_kind,
    f.foodgraph_project = $project
MERGE (p)-[:HAS_FACT]->(f)
MERGE (f)-[:OBSERVED_IN]->(s)
MERGE (f)-[:ATTRIBUTED_TO]->(agent)
""".strip()


def _entity_fact_query(label: str, relationship: str) -> str:
    return f"""
UNWIND $rows AS row
MATCH (p:Product {{code: row.product_code}})
MATCH (s:Source {{id: row.source_id}})
MATCH (agent:Agent {{id: $agent_id}})
MERGE (entity:{label} {{tag: row.tag}})
SET entity.foodgraph_project = $project
MERGE (p)-[:{relationship}]->(entity)
MERGE (f:Fact {{id: row.fact.id}})
SET f.predicate = row.fact.predicate,
    f.source_field = row.fact.source_field,
    f.value_text = row.fact.value_text,
    f.value_number = row.fact.value_number,
    f.confidence = row.fact.confidence,
    f.confidence_kind = row.fact.confidence_kind,
    f.foodgraph_project = $project
MERGE (p)-[:HAS_FACT]->(f)
MERGE (f)-[:VALUE_NODE]->(entity)
MERGE (f)-[:OBSERVED_IN]->(s)
MERGE (f)-[:ATTRIBUTED_TO]->(agent)
""".strip()


def _import_batch_tx(tx: Any, projection: Mapping[str, Any]) -> None:
    tx.run(
        _UPSERT_PRODUCTS,
        rows=projection["products"],
        agent=SOURCE_AGENT,
        project=PROJECT_MARKER,
    ).consume()
    for field, (label, relationship, _predicate) in TAG_MAPPINGS.items():
        rows = projection["entities"][field]
        if rows:
            tx.run(
                _entity_fact_query(label, relationship),
                rows=rows,
                agent_id=SOURCE_AGENT["id"],
                project=PROJECT_MARKER,
            ).consume()
    tx.run(
        _UPSERT_SCALAR_FACTS,
        rows=projection["scalar_facts"],
        agent_id=SOURCE_AGENT["id"],
        project=PROJECT_MARKER,
    ).consume()


def batched(items: Sequence[Any], size: int) -> Iterable[Sequence[Any]]:
    if size < 1:
        raise ValueError("batch size must be positive")
    for offset in range(0, len(items), size):
        yield items[offset : offset + size]


def import_graph(
    driver: Driver,
    database: str,
    products: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any],
    *,
    batch_size: int = 50,
) -> dict[str, dict[str, int]]:
    require_demo_database(database)
    fixture_sha256 = str(manifest["fixture"]["sha256"])
    snapshot_id = str(manifest["snapshot_id"])
    with driver.session(database=database) as session:
        session.execute_write(_guard_fixture_tx, fixture_sha256, snapshot_id)
        for batch in batched(products, batch_size):
            session.execute_write(_import_batch_tx, project_batch(batch, manifest))
    return graph_counts(driver, database)


def _recipe_fact_id(recipe_sha256: str, *parts: object) -> str:
    payload = json.dumps(
        [recipe_sha256, *parts],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def project_recipe_bundle(
    recipes: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any],
) -> dict[str, Any]:
    """Project validated recipe templates into deterministic import rows."""

    recipe_sha256 = str(manifest["fixture"]["sha256"])
    product_sha256 = str(manifest["product_fixture_sha256"])
    source_id = f"recipe-fixture:{recipe_sha256}"
    recipe_rows: list[dict[str, Any]] = []
    slot_rows: list[dict[str, Any]] = []
    candidate_rows: list[dict[str, Any]] = []
    step_rows: list[dict[str, Any]] = []
    next_rows: list[dict[str, Any]] = []
    step_slot_rows: list[dict[str, Any]] = []
    step_tool_rows: list[dict[str, Any]] = []
    fact_rows: list[dict[str, Any]] = []

    for recipe in recipes:
        recipe_id = str(recipe["id"])
        recipe_rows.append(
            {
                "id": recipe_id,
                "name": recipe["name"],
                "description": recipe["description"],
                "base_servings": recipe["base_servings"],
                "total_time_minutes": recipe["total_time_minutes"],
            }
        )
        for position, slot in enumerate(recipe["ingredient_slots"], start=1):
            slot_id = f"{recipe_id}:{slot['id']}"
            slot_rows.append(
                {
                    "id": slot_id,
                    "recipe_id": recipe_id,
                    "local_id": slot["id"],
                    "name": slot["name"],
                    "grams": slot["grams"],
                    "position": position,
                }
            )
            for rank, code in enumerate(slot["candidate_product_codes"], start=1):
                candidate_rows.append(
                    {
                        "slot_id": slot_id,
                        "product_code": code,
                        "rank": rank,
                    }
                )
            fact_rows.append(
                {
                    "owner_label": "Recipe",
                    "owner_id": recipe_id,
                    "id": _recipe_fact_id(
                        recipe_sha256,
                        recipe_id,
                        "required_grams",
                        slot["id"],
                        slot["grams"],
                    ),
                    "predicate": "recipe.required_grams",
                    "source_field": (
                        f"recipes[id={recipe_id}].ingredient_slots[id={slot['id']}].grams"
                    ),
                    "value_text": None,
                    "value_number": slot["grams"],
                    "value_slot_id": slot_id,
                }
            )
        for index, step in enumerate(recipe["steps"]):
            step_id = f"{recipe_id}:{step['id']}"
            step_rows.append(
                {
                    "id": step_id,
                    "recipe_id": recipe_id,
                    "local_id": step["id"],
                    "position": step["position"],
                    "instruction": step["instruction"],
                    "duration_minutes": step["duration_minutes"],
                }
            )
            if index + 1 < len(recipe["steps"]):
                next_rows.append(
                    {
                        "source_id": step_id,
                        "target_id": f"{recipe_id}:{recipe['steps'][index + 1]['id']}",
                    }
                )
            step_slot_rows.extend(
                {
                    "step_id": step_id,
                    "slot_id": f"{recipe_id}:{slot_id}",
                }
                for slot_id in step["slot_ids"]
            )
            tool_by_id = {tool["id"]: tool for tool in recipe["tools"]}
            step_tool_rows.extend(
                {
                    "step_id": step_id,
                    "tool_id": tool_id,
                    "tool_name": tool_by_id[tool_id]["name"],
                }
                for tool_id in step["tool_ids"]
            )
            fact_rows.append(
                {
                    "owner_label": "RecipeStep",
                    "owner_id": step_id,
                    "id": _recipe_fact_id(
                        recipe_sha256,
                        recipe_id,
                        "step_instruction",
                        step["id"],
                        step["instruction"],
                    ),
                    "predicate": "recipe.step_instruction",
                    "source_field": (
                        f"recipes[id={recipe_id}].steps[id={step['id']}].instruction"
                    ),
                    "value_text": step["instruction"],
                    "value_number": None,
                    "value_slot_id": None,
                }
            )

    return {
        "metadata": {
            "id": RECIPE_METADATA_ID,
            "recipe_fixture_sha256": recipe_sha256,
            "product_fixture_sha256": product_sha256,
            "authored_at": manifest["authored_at"],
            "schema_version": manifest["schema_version"],
        },
        "source": {
            "id": source_id,
            "url": "data/recipes/recipes.json",
            "captured_at": manifest["authored_at"],
            "recipe_fixture_sha256": recipe_sha256,
            "product_fixture_sha256": product_sha256,
        },
        "recipes": recipe_rows,
        "slots": slot_rows,
        "candidates": candidate_rows,
        "steps": step_rows,
        "next": next_rows,
        "step_slots": step_slot_rows,
        "step_tools": step_tool_rows,
        "facts": fact_rows,
    }


def _guard_recipe_fixture_tx(tx: Any, metadata: Mapping[str, Any]) -> None:
    product = tx.run(
        "MATCH (m:FoodGraphMetadata {id: $id}) "
        "RETURN m.fixture_sha256 AS fixture_sha256",
        id=METADATA_ID,
    ).single()
    if product is None:
        raise FixtureMismatchError("product graph must be imported before recipes")
    assert_fixture_hash(
        str(product["fixture_sha256"]),
        str(metadata["product_fixture_sha256"]),
    )
    record = tx.run(
        "MERGE (m:RecipeStudioMetadata {id: $metadata.id}) "
        "ON CREATE SET m.recipe_fixture_sha256 = $metadata.recipe_fixture_sha256, "
        "              m.product_fixture_sha256 = $metadata.product_fixture_sha256 "
        "SET m.authored_at = $metadata.authored_at, "
        "    m.schema_version = $metadata.schema_version, "
        "    m.foodgraph_project = $project "
        "RETURN m.recipe_fixture_sha256 AS recipe_fixture_sha256",
        metadata=dict(metadata),
        project=RECIPE_PROJECT_MARKER,
    ).single(strict=True)
    if record["recipe_fixture_sha256"] != metadata["recipe_fixture_sha256"]:
        raise FixtureMismatchError(
            "database already contains another recipe fixture; reset the local "
            "FoodGraph demo before importing a replacement"
        )


_UPSERT_RECIPE_HEADERS = """
MERGE (agent:Agent {id: $agent.id})
SET agent.display_name = $agent.display_name,
    agent.kind = $agent.kind,
    agent.foodgraph_project = $project
MERGE (source:Source {id: $source.id})
SET source.url = $source.url,
    source.captured_at = $source.captured_at,
    source.recipe_fixture_sha256 = $source.recipe_fixture_sha256,
    source.product_fixture_sha256 = $source.product_fixture_sha256,
    source.foodgraph_project = $project
WITH agent, source
UNWIND $rows AS row
MERGE (recipe:Recipe {id: row.id})
SET recipe.name = row.name,
    recipe.description = row.description,
    recipe.base_servings = row.base_servings,
    recipe.total_time_minutes = row.total_time_minutes,
    recipe.foodgraph_project = $project
MERGE (recipe)-[:SUPPORTED_BY]->(source)
MERGE (recipe)-[:ATTRIBUTED_TO]->(agent)
""".strip()

_UPSERT_RECIPE_SLOTS = """
UNWIND $rows AS row
MATCH (recipe:Recipe {id: row.recipe_id})
MERGE (slot:IngredientSlot {id: row.id})
SET slot.local_id = row.local_id,
    slot.name = row.name,
    slot.foodgraph_project = $project
MERGE (recipe)-[requires:REQUIRES]->(slot)
SET requires.grams = row.grams,
    requires.position = row.position
""".strip()

_UPSERT_RECIPE_CANDIDATES = """
UNWIND $rows AS row
MATCH (slot:IngredientSlot {id: row.slot_id})
MATCH (product:Product {code: row.product_code})
MERGE (slot)-[mapping:MAY_USE]->(product)
SET mapping.rank = row.rank
""".strip()

_UPSERT_RECIPE_STEPS = """
UNWIND $rows AS row
MATCH (recipe:Recipe {id: row.recipe_id})
MERGE (step:RecipeStep {id: row.id})
SET step.local_id = row.local_id,
    step.position = row.position,
    step.instruction = row.instruction,
    step.duration_minutes = row.duration_minutes,
    step.foodgraph_project = $project
MERGE (recipe)-[has_step:HAS_STEP]->(step)
SET has_step.position = row.position
""".strip()

_UPSERT_RECIPE_NEXT = """
UNWIND $rows AS row
MATCH (source:RecipeStep {id: row.source_id})
MATCH (target:RecipeStep {id: row.target_id})
MERGE (source)-[:NEXT]->(target)
""".strip()

_UPSERT_RECIPE_STEP_SLOTS = """
UNWIND $rows AS row
MATCH (step:RecipeStep {id: row.step_id})
MATCH (slot:IngredientSlot {id: row.slot_id})
MERGE (step)-[:USES_INGREDIENT]->(slot)
""".strip()

_UPSERT_RECIPE_STEP_TOOLS = """
UNWIND $rows AS row
MATCH (step:RecipeStep {id: row.step_id})
MERGE (tool:Tool {id: row.tool_id})
SET tool.name = row.tool_name,
    tool.foodgraph_project = $project
MERGE (step)-[:USES_TOOL]->(tool)
""".strip()

_UPSERT_RECIPE_FACTS = """
UNWIND $rows AS row
MATCH (source:Source {id: $source_id})
MATCH (agent:Agent {id: $agent_id})
CALL (row) {
  WITH row
  WHERE row.owner_label = 'Recipe'
  MATCH (owner:Recipe {id: row.owner_id})
  RETURN owner
  UNION
  WITH row
  WHERE row.owner_label = 'RecipeStep'
  MATCH (owner:RecipeStep {id: row.owner_id})
  RETURN owner
}
MERGE (fact:Fact {id: row.id})
SET fact.predicate = row.predicate,
    fact.source_field = row.source_field,
    fact.value_text = row.value_text,
    fact.value_number = row.value_number,
    fact.confidence = 1.0,
    fact.confidence_kind = 'authored-project-fixture',
    fact.foodgraph_project = $project
MERGE (owner)-[:HAS_FACT]->(fact)
MERGE (fact)-[:OBSERVED_IN]->(source)
MERGE (fact)-[:ATTRIBUTED_TO]->(agent)
WITH fact, row
OPTIONAL MATCH (slot:IngredientSlot {id: row.value_slot_id})
FOREACH (_ IN CASE WHEN slot IS NULL THEN [] ELSE [1] END |
  MERGE (fact)-[:VALUE_NODE]->(slot)
)
""".strip()


def _import_recipe_tx(tx: Any, projection: Mapping[str, Any]) -> None:
    _guard_recipe_fixture_tx(tx, projection["metadata"])
    tx.run(
        _UPSERT_RECIPE_HEADERS,
        rows=projection["recipes"],
        source=projection["source"],
        agent=RECIPE_AGENT,
        project=RECIPE_PROJECT_MARKER,
    ).consume()
    for query, key in (
        (_UPSERT_RECIPE_SLOTS, "slots"),
        (_UPSERT_RECIPE_CANDIDATES, "candidates"),
        (_UPSERT_RECIPE_STEPS, "steps"),
        (_UPSERT_RECIPE_NEXT, "next"),
        (_UPSERT_RECIPE_STEP_SLOTS, "step_slots"),
        (_UPSERT_RECIPE_STEP_TOOLS, "step_tools"),
    ):
        rows = projection[key]
        if rows:
            tx.run(query, rows=rows, project=RECIPE_PROJECT_MARKER).consume()
    tx.run(
        _UPSERT_RECIPE_FACTS,
        rows=projection["facts"],
        source_id=projection["source"]["id"],
        agent_id=RECIPE_AGENT["id"],
        project=RECIPE_PROJECT_MARKER,
    ).consume()


def import_recipe_graph(
    driver: Driver,
    database: str,
    recipes: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any],
) -> dict[str, dict[str, int]]:
    """Idempotently import the authored recipe templates after the product graph."""

    require_demo_database(database)
    projection = project_recipe_bundle(recipes, manifest)
    with driver.session(database=database) as session:
        session.execute_write(_import_recipe_tx, projection)
    return recipe_graph_counts(driver, database)


def recipe_graph_counts(driver: Driver, database: str) -> dict[str, dict[str, int]]:
    require_demo_database(database)
    labels = (
        "Recipe",
        "RecipeStep",
        "IngredientSlot",
        "Tool",
        "Fact",
        "Source",
        "Agent",
        "RecipeStudioMetadata",
    )
    relationships = (
        "REQUIRES",
        "MAY_USE",
        "HAS_STEP",
        "NEXT",
        "USES_INGREDIENT",
        "USES_TOOL",
        "SUPPORTED_BY",
        "ATTRIBUTED_TO",
        "HAS_FACT",
        "OBSERVED_IN",
        "VALUE_NODE",
    )
    with driver.session(database=database) as session:
        nodes = {
            label: session.run(
                f"MATCH (n:{label}) WHERE n.foodgraph_project = $project "
                "RETURN count(n) AS count",
                project=RECIPE_PROJECT_MARKER,
            ).single(strict=True)["count"]
            for label in labels
        }
        relation_counts = {
            relationship: session.run(
                f"MATCH (a)-[r:{relationship}]->(b) "
                "WHERE a.foodgraph_project = $project "
                "RETURN count(r) AS count",
                project=RECIPE_PROJECT_MARKER,
            ).single(strict=True)["count"]
            for relationship in relationships
        }
    return {"nodes": nodes, "relationships": relation_counts}


def expected_recipe_counts(
    recipes: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, int]]:
    slot_count = sum(len(recipe["ingredient_slots"]) for recipe in recipes)
    step_count = sum(len(recipe["steps"]) for recipe in recipes)
    candidate_count = sum(
        len(slot["candidate_product_codes"])
        for recipe in recipes
        for slot in recipe["ingredient_slots"]
    )
    step_slot_count = sum(
        len(step["slot_ids"]) for recipe in recipes for step in recipe["steps"]
    )
    step_tool_count = sum(
        len(step["tool_ids"]) for recipe in recipes for step in recipe["steps"]
    )
    tool_count = len(
        {str(tool["id"]) for recipe in recipes for tool in recipe["tools"]}
    )
    recipe_count = len(recipes)
    fact_count = slot_count + step_count
    return {
        "nodes": {
            "Recipe": recipe_count,
            "RecipeStep": step_count,
            "IngredientSlot": slot_count,
            "Tool": tool_count,
            "Fact": fact_count,
            "Source": 1,
            "Agent": 1,
            "RecipeStudioMetadata": 1,
        },
        "relationships": {
            "REQUIRES": slot_count,
            "MAY_USE": candidate_count,
            "HAS_STEP": step_count,
            "NEXT": step_count - recipe_count,
            "USES_INGREDIENT": step_slot_count,
            "USES_TOOL": step_tool_count,
            "SUPPORTED_BY": recipe_count,
            "ATTRIBUTED_TO": recipe_count + fact_count,
            "HAS_FACT": fact_count,
            "OBSERVED_IN": fact_count,
            "VALUE_NODE": slot_count,
        },
    }


def graph_counts(driver: Driver, database: str) -> dict[str, dict[str, int]]:
    require_demo_database(database)
    with driver.session(database=database) as session:
        node_counts = {
            label: session.run(
                f"MATCH (n:{label}) WHERE n.foodgraph_project = $project RETURN count(n) AS count",
                project=PROJECT_MARKER,
            ).single(strict=True)["count"]
            for label in LABELS
        }
        relationship_counts = {
            relationship: session.run(
                f"MATCH (a)-[r:{relationship}]->(b) "
                "WHERE a.foodgraph_project = $project AND b.foodgraph_project = $project "
                "RETURN count(r) AS count",
                project=PROJECT_MARKER,
            ).single(strict=True)["count"]
            for relationship in RELATIONSHIPS
        }
    return {"nodes": node_counts, "relationships": relationship_counts}


def expected_counts(products: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    node_counts = {
        "Product": len(products),
        "Brand": len({tag for p in products for tag in p["brands_tags"]}),
        "Category": len({tag for p in products for tag in p["categories_tags"]}),
        "Ingredient": len({tag for p in products for tag in p["ingredients_tags"]}),
        "Allergen": len({tag for p in products for tag in p["allergens_tags"]}),
        "Additive": len({tag for p in products for tag in p["additives_tags"]}),
        "Label": len({tag for p in products for tag in p["labels_tags"]}),
        "Source": len(products),
        "Agent": 1,
        "FoodGraphMetadata": 1,
    }
    categorical_facts = sum(
        len(product[field]) for product in products for field in TAG_MAPPINGS
    )
    scalar_facts = sum(
        1
        + (product.get("nutriscore_grade") is not None)
        + sum(product["nutriments"][key] is not None for key in NUTRIMENT_KEYS)
        for product in products
    )
    facts = categorical_facts + scalar_facts
    node_counts["Fact"] = facts
    relationship_counts = {
        relationship: sum(len(product[field]) for product in products)
        for field, (_label, relationship, _predicate) in TAG_MAPPINGS.items()
    }
    relationship_counts.update(
        {
            "HAS_FACT": facts,
            "VALUE_NODE": categorical_facts,
            "OBSERVED_IN": facts,
            "ATTRIBUTED_TO": facts,
        }
    )
    return {"nodes": node_counts, "relationships": relationship_counts}


def count_mismatches(
    actual: Mapping[str, Mapping[str, int]],
    expected: Mapping[str, Mapping[str, int]],
) -> list[str]:
    mismatches: list[str] = []
    for group in ("nodes", "relationships"):
        for name, expected_count in expected[group].items():
            actual_count = actual.get(group, {}).get(name)
            if actual_count != expected_count:
                mismatches.append(
                    f"{group}.{name}: expected {expected_count}, got {actual_count}"
                )
    return mismatches


def manifest_count_mismatches(
    actual: Mapping[str, Mapping[str, int]], manifest: Mapping[str, Any]
) -> list[str]:
    """Compare imported entity/source/fact counts with the validated manifest."""

    validation_counts = manifest["validation_counts"]
    manifest_to_label = {
        "products": "Product",
        "brands": "Brand",
        "categories": "Category",
        "ingredients": "Ingredient",
        "allergens": "Allergen",
        "additives": "Additive",
        "labels": "Label",
        "sources": "Source",
        "agents": "Agent",
        "fact_candidates": "Fact",
    }
    return [
        f"nodes.{label}: manifest expects {validation_counts[key]}, got "
        f"{actual.get('nodes', {}).get(label)}"
        for key, label in manifest_to_label.items()
        if actual.get("nodes", {}).get(label) != validation_counts[key]
    ]


def _reset_tx(tx: Any) -> int:
    deleted = int(
        tx.run(
            "MATCH (n) WHERE n.foodgraph_project IN $projects RETURN count(n) AS count",
            projects=[
                PROJECT_MARKER,
                RECIPE_PROJECT_MARKER,
                RECIPE_NETWORK_PROJECT_MARKER,
            ],
        ).single(strict=True)["count"]
    )
    tx.run(
        "MATCH (n) WHERE n.foodgraph_project IN $projects DETACH DELETE n",
        projects=[
            PROJECT_MARKER,
            RECIPE_PROJECT_MARKER,
            RECIPE_NETWORK_PROJECT_MARKER,
        ],
    ).consume()
    return deleted


def reset_demo_graph(driver: Driver, database: str) -> int:
    """Delete only nodes stamped by this project; the CLI owns confirmation."""

    require_demo_database(database)
    with driver.session(database=database) as session:
        return session.execute_write(_reset_tx)


def schema_status(driver: Driver, database: str) -> dict[str, Any]:
    require_demo_database(database)
    with driver.session(database=database) as session:
        constraints = {
            record["name"]
            for record in session.run("SHOW CONSTRAINTS YIELD name RETURN name")
        }
    return {
        "constraints": constraints,
        "vector_index": vector_index_status(driver, database),
        "lexical_index": lexical_index_status(driver, database),
    }


def audit_one_declared_allergen(
    driver: Driver, database: str, products: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    target = next(
        (
            (str(product["code"]), str(product["allergens_tags"][0]))
            for product in products
            if product["allergens_tags"]
        ),
        None,
    )
    if target is None:
        raise GraphError(
            "fixture has no declared-allergen fact for the audit smoke test"
        )
    query = load_named_queries()["cq3_provenance"]
    with driver.session(database=require_demo_database(database)) as session:
        record = session.run(query, code=target[0], allergen_tag=target[1]).single()
    if record is None:
        raise GraphError("declared-allergen provenance traversal returned no row")
    result = dict(record)
    if result.get("source_agent_id") != SOURCE_AGENT["id"]:
        raise GraphError("audit fact is not attributed to the source-community agent")
    return result
