"""Validated, provenance-bound USDA generic pantry fixture and Neo4j projection."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


class USDAPantryError(ValueError):
    pass


def load_usda_pantry_bundle(directory: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    try:
        raw = (directory / "ingredients.json").read_bytes()
        rows = json.loads(raw)
        manifest = json.loads((directory / "manifest.json").read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise USDAPantryError("cannot read USDA pantry fixture") from error
    if not isinstance(rows, list) or not isinstance(manifest, Mapping):
        raise USDAPantryError("USDA pantry fixture is malformed")
    fixture = manifest.get("fixture")
    if not isinstance(fixture, Mapping) or fixture.get("sha256") != hashlib.sha256(raw).hexdigest():
        raise USDAPantryError("USDA pantry fixture hash does not match manifest")
    if fixture.get("record_count") != len(rows) or fixture.get("bytes") != len(raw):
        raise USDAPantryError("USDA pantry record count does not match manifest")
    if not isinstance(manifest.get("captured_at"), str):
        raise USDAPantryError("USDA pantry capture time is missing")
    ingredients: set[str] = set()
    for row in rows:
        if not isinstance(row, Mapping) or not isinstance(row.get("ingredient"), str):
            raise USDAPantryError("USDA pantry row is invalid")
        ingredient = str(row["ingredient"])
        if ingredient in ingredients:
            raise USDAPantryError("USDA pantry ingredients must be unique")
        ingredients.add(ingredient)
        if row.get("status") == "resolved":
            if (
                not isinstance(row.get("fdc_id"), int)
                or not isinstance(row.get("nutriments"), Mapping)
                or not isinstance(row.get("source_url"), str)
            ):
                raise USDAPantryError("resolved USDA pantry row is invalid")
        elif row.get("status") != "unresolved":
            raise USDAPantryError("USDA pantry row status is invalid")
    return [dict(row) for row in rows], dict(manifest)


def import_usda_pantry(driver: Any, database: str, rows: list[dict[str, Any]], manifest: Mapping[str, Any]) -> dict[str, int]:
    if database != "foodgraph":
        raise USDAPantryError("USDA pantry import is restricted to database 'foodgraph'")
    resolved = [row for row in rows if row.get("status") == "resolved"]
    source_id = "usda:fooddata-central:" + str(manifest["fixture"]["sha256"])[:12]
    with driver.session(database=database) as session:
        def write(tx: Any) -> None:
            tx.run("MATCH (n:USDAIngredient) DETACH DELETE n").consume()
            tx.run("MATCH (s:USDAPantrySource) DETACH DELETE s").consume()
            tx.run("MERGE (s:USDAPantrySource {id:$id}) SET s.name='USDA FoodData Central', s.captured_at=$captured_at, s.fixture_sha256=$sha", id=source_id, captured_at=manifest["captured_at"], sha=manifest["fixture"]["sha256"]).consume()
            tx.run("""
              UNWIND $rows AS row
              MATCH (s:USDAPantrySource {id:$source_id})
              MERGE (i:USDAIngredient {id:row.id})
              SET i.ingredient=row.ingredient, i.fdc_id=row.fdc_id, i.name=row.name,
                  i.data_type=row.data_type, i.source_url=row.source_url,
                  i.energy_kcal_100g=row.nutriments.energy_kcal_100g,
                  i.proteins_g=row.nutriments.proteins_g,
                  i.carbohydrates_g=row.nutriments.carbohydrates_g,
                  i.sugars_g=row.nutriments.sugars_g,
                  i.fat_g=row.nutriments.fat_g,
                  i.saturated_fat_g=row.nutriments.saturated_fat_g,
                  i.fiber_g=row.nutriments.fiber_g,
                  i.salt_g=row.nutriments.salt_g
              MERGE (i)-[:SOURCED_FROM]->(s)
              WITH i, row
              OPTIONAL MATCH (c:IngredientConcept {name:row.ingredient})
              FOREACH (_ IN CASE WHEN c IS NULL THEN [] ELSE [1] END | MERGE (c)-[:HAS_USDA_PANTRY]->(i))
            """, rows=resolved, source_id=source_id).consume()
        session.execute_write(write)
    return {"resolved": len(resolved), "unresolved": len(rows) - len(resolved)}


def usda_pantry_graph_counts(driver: Any, database: str) -> dict[str, int]:
    """Counts the dedicated pantry projection without touching other graph data."""

    with driver.session(database=database) as session:
        record = session.run(
            """
            MATCH (s:USDAPantrySource)
            WITH count(s) AS sources
            OPTIONAL MATCH (i:USDAIngredient)
            WITH sources, count(i) AS ingredients
            OPTIONAL MATCH (:IngredientConcept)-[r:HAS_USDA_PANTRY]->(:USDAIngredient)
            RETURN sources, ingredients, count(r) AS concept_links
            """
        ).single()
    return {
        "sources": int(record["sources"]),
        "ingredients": int(record["ingredients"]),
        "concept_links": int(record["concept_links"]),
    }
