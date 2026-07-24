"""Audited Wikibooks recipe corpus and deterministic FoodGraph links."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class RecipeNetworkValidationError(ValueError):
    """Raised when the committed external recipe corpus is not auditable."""


MATCHER_VERSION = "foodgraph-ingredient-matcher-v2"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ALIASES = {
    "apples": "en:apple",
    "cocoa": "en:cocoa",
    "cocoa powder": "en:cocoa-powder",
    "eggs": "en:egg",
    "garlic cloves": "en:garlic",
    "lemons": "en:lemon",
    "limes": "en:lime",
    "milk": "en:milk",
    "oats": "en:oat",
    "olive oil": "en:olive-oil",
    "onions": "en:onion",
    "peanuts": "en:peanut",
    "soybean oil": "en:soya-bean-oil",
    "soybeans": "en:soya-beans",
    "tomatoes": "en:tomato",
}
_LEXICAL_MODIFIERS = {
    "all",
    "boiled",
    "cold",
    "dried",
    "fresh",
    "ground",
    "large",
    "minced",
    "powder",
    "red",
    "small",
    "white",
}
_AMBIGUOUS_CONTAINED_TARGETS = {"butter", "cream", "milk", "oil"}


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalized_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _concept_id(name: str) -> str:
    normalized = _normalized_name(name)
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:20]
    return f"ingredient_concept:wikibooks:{digest}"


def _canonical_bytes(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def load_reviewed_export(path: str | Path) -> dict[str, Any]:
    """Load and validate a source-bound recipe export."""

    export_path = Path(path)
    raw = json.loads(export_path.read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise RecipeNetworkValidationError("recipe export must be an object")
    source = raw.get("source")
    recipes = raw.get("recipes")
    if not isinstance(source, Mapping) or not isinstance(recipes, list) or not recipes:
        raise RecipeNetworkValidationError("recipe export requires source metadata and recipes")
    for key in ("id", "name", "url", "license", "retrieved_at"):
        if not isinstance(source.get(key), str) or not str(source[key]).strip():
            raise RecipeNetworkValidationError(f"source.{key} is required")

    seen_pages: set[int] = set()
    seen_revisions: set[int] = set()
    for index, recipe in enumerate(recipes):
        if not isinstance(recipe, Mapping):
            raise RecipeNetworkValidationError(f"recipes[{index}] must be an object")
        for key in ("title", "url", "revision_url", "revision_timestamp"):
            if not isinstance(recipe.get(key), str) or not str(recipe[key]).strip():
                raise RecipeNetworkValidationError(f"recipes[{index}].{key} is required")
        page_id = recipe.get("page_id")
        revision_id = recipe.get("revision_id")
        ingredients = recipe.get("ingredients")
        if not isinstance(page_id, int) or page_id <= 0:
            raise RecipeNetworkValidationError(f"recipes[{index}].page_id is invalid")
        if not isinstance(revision_id, int) or revision_id <= 0:
            raise RecipeNetworkValidationError(f"recipes[{index}].revision_id is invalid")
        if page_id in seen_pages or revision_id in seen_revisions:
            raise RecipeNetworkValidationError("recipe page and revision IDs must be unique")
        if (
            not isinstance(ingredients, list)
            or len(ingredients) < 2
            or any(not isinstance(item, str) or not item.strip() for item in ingredients)
        ):
            raise RecipeNetworkValidationError(
                f"recipes[{index}].ingredients requires at least two names"
            )
        seen_pages.add(page_id)
        seen_revisions.add(revision_id)
    return {"source": dict(source), "recipes": [dict(row) for row in recipes]}


def load_recipe_network_bundle(directory: str | Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load the committed snapshot only when its manifest identity matches."""

    root = Path(directory)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    artifact = manifest.get("artifact") if isinstance(manifest, Mapping) else None
    if not isinstance(artifact, Mapping):
        raise RecipeNetworkValidationError("recipe network manifest is incomplete")
    path = root / "wikibooks-recipes.json"
    payload = path.read_bytes()
    expected_hash = artifact.get("sha256")
    if not isinstance(expected_hash, str) or not _SHA256_RE.fullmatch(expected_hash):
        raise RecipeNetworkValidationError("recipe network manifest hash is invalid")
    if hashlib.sha256(payload).hexdigest() != expected_hash:
        raise RecipeNetworkValidationError("recipe network snapshot hash mismatch")
    if artifact.get("byte_count") != len(payload):
        raise RecipeNetworkValidationError("recipe network snapshot byte count mismatch")
    export = load_reviewed_export(path)
    source = export["source"]
    for key in ("api_url", "license_url", "attribution"):
        if not isinstance(source.get(key), str) or not str(source[key]).strip():
            raise RecipeNetworkValidationError(f"source.{key} is required")
    if not isinstance(source.get("extractor_version"), int):
        raise RecipeNetworkValidationError("source.extractor_version is required")
    for index, recipe in enumerate(export["recipes"]):
        if not re.fullmatch(r"[0-9a-f]{40}", str(recipe.get("revision_sha1") or "")):
            raise RecipeNetworkValidationError(
                f"recipes[{index}].revision_sha1 is invalid"
            )
        if not str(recipe["revision_url"]).endswith(
            f"oldid={recipe['revision_id']}"
        ):
            raise RecipeNetworkValidationError(
                f"recipes[{index}].revision_url does not pin revision_id"
            )
        diet_tags = recipe.get("diet_tags", [])
        if not isinstance(diet_tags, list) or any(
            not isinstance(tag, Mapping)
            or tag.get("basis") != "source-category"
            or not isinstance(tag.get("tag"), str)
            for tag in diet_tags
        ):
            raise RecipeNetworkValidationError(
                f"recipes[{index}].diet_tags must be source-category grounded"
            )
    if artifact.get("recipe_count") != len(export["recipes"]):
        raise RecipeNetworkValidationError("recipe network recipe count mismatch")
    if len(export["recipes"]) < 200:
        raise RecipeNetworkValidationError("recipe network snapshot must contain at least 200 recipes")
    return export, dict(manifest)


def _tag_label(tag: str) -> str:
    return _normalized_name(re.sub(r"[^a-z0-9]+", " ", tag.split(":", 1)[-1]))


def _match_ingredient(name: str, available_tags: set[str]) -> dict[str, Any] | None:
    normalized = _normalized_name(name)
    direct = "en:" + re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    candidates = [direct]
    if direct.endswith("ies"):
        candidates.append(direct[:-3] + "y")
    if direct.endswith("es"):
        candidates.append(direct[:-2])
    if direct.endswith("s"):
        candidates.append(direct[:-1])
    for candidate in candidates:
        if candidate in available_tags:
            return {
                "ingredient_tag": candidate,
                "method": "normalized-exact",
                "channel": "lexical",
                "score": 1.0,
                "matcher_version": MATCHER_VERSION,
                "reviewed": True,
            }
    alias = _ALIASES.get(normalized)
    if alias in available_tags:
        return {
            "ingredient_tag": alias,
            "method": "reviewed-alias",
            "channel": "semantic",
            "score": 0.95,
            "matcher_version": MATCHER_VERSION,
            "reviewed": True,
        }
    source_tokens = {
        token
        for token in re.findall(r"[a-z0-9]+", normalized)
        if token not in _LEXICAL_MODIFIERS
    }
    contained = [
        (len(target_tokens), tag)
        for tag in available_tags
        if tag.startswith("en:")
        and (target_tokens := set(_tag_label(tag).split()))
        and target_tokens.issubset(source_tokens)
        and len(target_tokens) <= 2
        and not (
            len(target_tokens) == 1
            and next(iter(target_tokens)) in _AMBIGUOUS_CONTAINED_TARGETS
        )
    ]
    if contained:
        _, ingredient_tag = max(contained, key=lambda item: (item[0], len(item[1]), item[1]))
        return {
            "ingredient_tag": ingredient_tag,
            "method": "lexical-contained",
            "channel": "lexical",
            "score": 0.85,
            "matcher_version": MATCHER_VERSION,
            "reviewed": False,
        }
    return None


def project_external_recipe_export(
    export: Mapping[str, Any],
    *,
    foodgraph_ingredient_tags: Sequence[str] = (),
    snapshot_sha256: str | None = None,
) -> dict[str, Any]:
    """Return stable, idempotent rows plus transparent semantic links."""

    source = export.get("source")
    recipes = export.get("recipes")
    if not isinstance(source, Mapping) or not isinstance(recipes, Sequence):
        raise RecipeNetworkValidationError("invalid recipe export")
    # Reuse the complete validation contract for callers that construct data in tests.
    validated = load_reviewed_export_from_value({"source": source, "recipes": recipes})
    source = validated["source"]
    recipes = validated["recipes"]
    source_id = str(source["id"])
    available_tags = {str(tag) for tag in foodgraph_ingredient_tags if str(tag).startswith("en:")}
    rows: list[dict[str, Any]] = []
    ingredients: dict[str, dict[str, Any]] = {}
    matches: dict[str, dict[str, Any]] = {}

    for raw in recipes:
        recipe_id = f"external:{source_id}:{raw['page_id']}"
        version_id = f"external_version:{source_id}:{raw['revision_id']}"
        ingredient_rows: list[dict[str, str]] = []
        for position, ingredient in enumerate(raw["ingredients"], start=1):
            name = str(ingredient).strip()
            concept_id = _concept_id(name)
            ingredients[concept_id] = {
                "id": concept_id,
                "name": _normalized_name(name),
                "project": "foodgraph-recipe-network",
            }
            ingredient_rows.append(
                {
                    "version_id": version_id,
                    "concept_id": concept_id,
                    "position": position,
                }
            )
            match = _match_ingredient(name, available_tags)
            if match:
                matches[concept_id] = {"concept_id": concept_id, **match}

        diet_tags = [
            str(tag["tag"])
            for tag in raw.get("diet_tags", [])
            if isinstance(tag, Mapping) and isinstance(tag.get("tag"), str)
        ]
        rows.append(
            {
                "id": recipe_id,
                "version_id": version_id,
                "page_id": raw["page_id"],
                "revision_id": raw["revision_id"],
                "revision_sha1": str(raw.get("revision_sha1") or ""),
                "revision_timestamp": str(raw["revision_timestamp"]),
                "title": str(raw["title"]),
                "url": str(raw["url"]),
                "revision_url": str(raw["revision_url"]),
                "summary": str(raw.get("summary") or "").strip()[:1_000],
                "language": str(raw.get("language") or "en")[:24],
                "categories": [str(value) for value in raw.get("categories", [])],
                "diet_tags": sorted(set(diet_tags)),
                "ingredients": ingredient_rows,
                "project": "foodgraph-recipe-network",
            }
        )

    matched_occurrences = sum(
        1
        for recipe in rows
        for ingredient in recipe["ingredients"]
        if ingredient["concept_id"] in matches
    )
    occurrences = sum(len(recipe["ingredients"]) for recipe in rows)
    matched_recipes = sum(
        any(ingredient["concept_id"] in matches for ingredient in recipe["ingredients"])
        for recipe in rows
    )
    return {
        "source": {
            **source,
            "imported_at": _now(),
            "project": "foodgraph-recipe-network",
            "snapshot_sha256": snapshot_sha256,
        },
        "recipes": rows,
        "ingredients": sorted(ingredients.values(), key=lambda item: item["id"]),
        "matches": sorted(matches.values(), key=lambda item: item["concept_id"]),
        "coverage": {
            "recipes": len(rows),
            "recipes_with_match": matched_recipes,
            "ingredient_occurrences": occurrences,
            "matched_ingredient_occurrences": matched_occurrences,
            "matched_concepts": len(matches),
        },
    }


def load_reviewed_export_from_value(value: Mapping[str, Any]) -> dict[str, Any]:
    """Validate an in-memory export without weakening the file contract."""

    source = value.get("source")
    recipes = value.get("recipes")
    if not isinstance(source, Mapping) or not isinstance(recipes, Sequence):
        raise RecipeNetworkValidationError("invalid recipe export")
    for key in ("id", "name", "url", "license", "retrieved_at"):
        if not isinstance(source.get(key), str) or not str(source[key]).strip():
            raise RecipeNetworkValidationError(f"source.{key} is required")
    normalized = {"source": dict(source), "recipes": [dict(row) if isinstance(row, Mapping) else row for row in recipes]}
    # The validation loop intentionally mirrors the on-disk checks.
    seen_pages: set[int] = set()
    seen_revisions: set[int] = set()
    if not normalized["recipes"]:
        raise RecipeNetworkValidationError("recipe export requires at least one recipe")
    for index, recipe in enumerate(normalized["recipes"]):
        if not isinstance(recipe, Mapping):
            raise RecipeNetworkValidationError(f"recipes[{index}] must be an object")
        for key in ("title", "url", "revision_url", "revision_timestamp"):
            if not isinstance(recipe.get(key), str) or not str(recipe[key]).strip():
                raise RecipeNetworkValidationError(f"recipes[{index}].{key} is required")
        page_id, revision_id = recipe.get("page_id"), recipe.get("revision_id")
        if not isinstance(page_id, int) or page_id <= 0:
            raise RecipeNetworkValidationError(f"recipes[{index}].page_id is invalid")
        if not isinstance(revision_id, int) or revision_id <= 0:
            raise RecipeNetworkValidationError(f"recipes[{index}].revision_id is invalid")
        if page_id in seen_pages or revision_id in seen_revisions:
            raise RecipeNetworkValidationError("recipe page and revision IDs must be unique")
        components = recipe.get("ingredients")
        if not isinstance(components, list) or len(components) < 2 or any(
            not isinstance(item, str) or not item.strip() for item in components
        ):
            raise RecipeNetworkValidationError(
                f"recipes[{index}].ingredients requires at least two names"
            )
        seen_pages.add(page_id)
        seen_revisions.add(revision_id)
    return normalized


class RecipeNetworkCatalog:
    """Fast, bounded search over the committed corpus; no stage-time network."""

    def __init__(
        self,
        export: Mapping[str, Any],
        manifest: Mapping[str, Any],
        products: Sequence[Mapping[str, Any]],
    ) -> None:
        tags = sorted(
            {
                str(tag)
                for product in products
                for tag in product.get("ingredients_tags", [])
            }
        )
        self.projection = project_external_recipe_export(
            export,
            foodgraph_ingredient_tags=tags,
            snapshot_sha256=str(manifest["artifact"]["sha256"]),
        )
        self.manifest = dict(manifest)
        products_by_code = {str(product["code"]): product for product in products}
        products_by_tag: dict[str, set[str]] = defaultdict(set)
        for product in products:
            for tag in product.get("ingredients_tags", []):
                products_by_tag[str(tag)].add(str(product["code"]))
        matches = {
            row["concept_id"]: row for row in self.projection["matches"]
        }
        self.rows: list[dict[str, Any]] = []
        for recipe in self.projection["recipes"]:
            recipe_matches = [
                matches[item["concept_id"]]
                for item in recipe["ingredients"]
                if item["concept_id"] in matches
            ]
            reviewed_recipe_matches = [
                match for match in recipe_matches if bool(match["reviewed"])
            ]
            product_match_tags: dict[str, set[str]] = defaultdict(set)
            for match in reviewed_recipe_matches:
                for code in products_by_tag[match["ingredient_tag"]]:
                    product_match_tags[code].add(match["ingredient_tag"])
            candidate_codes = set(product_match_tags)
            ingredient_names = [
                next(
                    concept["name"]
                    for concept in self.projection["ingredients"]
                    if concept["id"] == item["concept_id"]
                )
                for item in recipe["ingredients"]
            ]
            self.rows.append(
                {
                    "id": recipe["id"],
                    "title": recipe["title"],
                    "summary": recipe["summary"],
                    "url": recipe["url"],
                    "revision_url": recipe["revision_url"],
                    "revision_id": recipe["revision_id"],
                    "revision_timestamp": recipe["revision_timestamp"],
                    "ingredients": ingredient_names,
                    "ingredient_count": len(ingredient_names),
                    "matched_ingredient_count": len(recipe_matches),
                    "reviewed_ingredient_count": len(reviewed_recipe_matches),
                    "suggested_ingredient_count": (
                        len(recipe_matches) - len(reviewed_recipe_matches)
                    ),
                    "candidate_product_count": len(candidate_codes),
                    "matched_concepts": [
                        {
                            "ingredient": next(
                                concept["name"]
                                for concept in self.projection["ingredients"]
                                if concept["id"] == match["concept_id"]
                            ),
                            "ingredient_tag": match["ingredient_tag"],
                            "method": match["method"],
                            "channel": match["channel"],
                            "score": match["score"],
                            "reviewed": match["reviewed"],
                        }
                        for match in recipe_matches
                    ],
                    "candidate_products": [
                        {
                            "code": code,
                            "name": str(
                                products_by_code[code].get("product_name") or code
                            ),
                            "matched_ingredient_tags": sorted(product_match_tags[code]),
                        }
                        for code in sorted(
                            candidate_codes,
                            key=lambda value: (
                                -len(product_match_tags[value]),
                                value,
                            ),
                        )[:6]
                    ],
                    "diet_tags": recipe["diet_tags"],
                    "source": {
                        "name": self.projection["source"]["name"],
                        "license": self.projection["source"]["license"],
                    },
                    "composable": False,
                }
            )
        self.rows.sort(key=lambda row: (row["title"].casefold(), row["id"]))

    def search(
        self,
        *,
        query: str = "",
        diet: str = "",
        limit: int = 24,
        offset: int = 0,
    ) -> dict[str, Any]:
        needle = _normalized_name(query)
        terms = set(re.findall(r"[a-z0-9]+", needle))
        diet_key = _normalized_name(diet)
        filtered = []
        for row in self.rows:
            if diet_key and diet_key not in row["diet_tags"]:
                continue
            title = _normalized_name(row["title"])
            ingredients = [_normalized_name(value) for value in row["ingredients"]]
            summary = _normalized_name(row["summary"])
            title_tokens = set(re.findall(r"[a-z0-9]+", title))
            ingredient_tokens = set(
                token
                for value in ingredients
                for token in re.findall(r"[a-z0-9]+", value)
            )
            summary_tokens = set(re.findall(r"[a-z0-9]+", summary))
            matched_terms = sorted(
                terms & (title_tokens | ingredient_tokens | summary_tokens)
            )
            if terms and not matched_terms and needle not in " ".join(
                [title, summary, *ingredients, *row["diet_tags"]]
            ):
                continue
            lexical_score = (
                (6.0 if needle and needle in title else 0.0)
                + 3.0 * len(terms & title_tokens)
                + 2.0 * len(terms & ingredient_tokens)
                + 0.5 * len(terms & summary_tokens)
            )
            graph_score = (
                (
                    row["reviewed_ingredient_count"]
                    + 0.25 * row["suggested_ingredient_count"]
                )
                / row["ingredient_count"]
                if row["ingredient_count"]
                else 0.0
            )
            semantic_bridge_score = max(
                (
                    float(match["score"])
                    for match in row["matched_concepts"]
                    if match["channel"] == "semantic"
                ),
                default=0.0,
            )
            filtered.append(
                {
                    **row,
                    "lexical_score": round(lexical_score, 4),
                    "graph_score": round(graph_score, 4),
                    "semantic_bridge_score": round(semantic_bridge_score, 4),
                    "hybrid_score": round(
                        lexical_score + graph_score + semantic_bridge_score, 4
                    ),
                    "matched_terms": matched_terms,
                    "retrieval_mode": "hybrid-lexical-semantic-graph",
                }
            )
        filtered.sort(
            key=lambda row: (
                -float(row["hybrid_score"]),
                row["title"].casefold(),
                row["id"],
            )
        )
        page = filtered[offset : offset + limit]
        artifact = self.manifest["artifact"]
        return {
            "recipes": page,
            "total": len(filtered),
            "corpus_total": len(self.rows),
            "offset": offset,
            "limit": limit,
            "has_more": offset + len(page) < len(filtered),
            "query": query,
            "diet": diet,
            "snapshot_sha256": artifact["sha256"],
            "source": {
                "name": self.projection["source"]["name"],
                "url": self.projection["source"]["url"],
                "license": self.projection["source"]["license"],
                "retrieved_at": self.projection["source"]["retrieved_at"],
            },
            "coverage": dict(self.projection["coverage"]),
            "retrieval": {
                "mode": "hybrid-lexical-semantic-graph",
                "matcher_version": MATCHER_VERSION,
            },
        }


def import_external_recipe_network(
    driver: Any, database: str, projection: Mapping[str, Any]
) -> dict[str, int]:
    """Idempotently import only the project-owned external recipe subgraph."""

    if database != "foodgraph":
        raise ValueError("recipe network import is restricted to database 'foodgraph'")
    source = projection["source"]
    recipes = list(projection["recipes"])
    ingredients = list(projection["ingredients"])
    matches = list(projection["matches"])
    uses = [
        ingredient
        for recipe in recipes
        for ingredient in recipe["ingredients"]
    ]

    def replace_project_graph(tx: Any) -> None:
        tx.run(
            """
            MATCH (n)
            WHERE n.foodgraph_project = $project
            DETACH DELETE n
            """,
            project=source["project"],
        ).consume()
        tx.run(
            """
            MERGE (s:RecipeNetworkSource {id: $id})
            SET s += $source, s.foodgraph_project = $project
            """,
            id=source["id"],
            source=dict(source),
            project=source["project"],
        ).consume()
        tx.run(
            """
            UNWIND $rows AS row
            MERGE (i:IngredientConcept {id: row.id})
            SET i.name = row.name, i.foodgraph_project = row.project
            """,
            rows=ingredients,
        ).consume()
        tx.run(
            """
            UNWIND $rows AS row
            MATCH (c:IngredientConcept {id: row.concept_id})
            MATCH (i:Ingredient {tag: row.ingredient_tag})
            MERGE (c)-[m:MATCHES_FOODGRAPH_INGREDIENT]->(i)
            SET m.method = row.method, m.score = row.score,
                m.channel = row.channel, m.matcher_version = row.matcher_version,
                m.reviewed = row.reviewed
            """,
            rows=matches,
        ).consume()
        tx.run(
            """
            UNWIND $rows AS row
            MERGE (r:ExternalRecipe {id: row.id})
            SET r.title = row.title, r.url = row.url, r.language = row.language,
                r.page_id = row.page_id, r.current_version_id = row.version_id,
                r.foodgraph_project = row.project, r.updated_at = $now
            MERGE (v:ExternalRecipeVersion {id: row.version_id})
            SET v.revision_id = row.revision_id, v.revision_sha1 = row.revision_sha1,
                v.revision_timestamp = row.revision_timestamp,
                v.revision_url = row.revision_url, v.summary = row.summary,
                v.categories = row.categories, v.diet_tags = row.diet_tags,
                v.foodgraph_project = row.project, v.imported_at = $now
            MERGE (r)-[:HAS_VERSION]->(v)
            WITH v
            MATCH (s:RecipeNetworkSource {id: $source_id})
            MERGE (v)-[:SOURCED_FROM]->(s)
            """,
            rows=recipes,
            source_id=source["id"],
            now=source["imported_at"],
        ).consume()
        tx.run(
            """
            UNWIND $rows AS row
            MATCH (v:ExternalRecipeVersion {id: row.version_id})
            MATCH (i:IngredientConcept {id: row.concept_id})
            MERGE (v)-[u:USES]->(i)
            SET u.position = row.position
            """,
            rows=uses,
        ).consume()

    with driver.session(database=database) as session:
        session.execute_write(replace_project_graph)
    return {
        "sources": 1,
        "recipes": len(recipes),
        "versions": len(recipes),
        "ingredients": len(ingredients),
        "semantic_links": len(matches),
    }


def expected_recipe_network_counts(
    projection: Mapping[str, Any],
) -> dict[str, dict[str, int]]:
    return {
        "nodes": {
            "RecipeNetworkSource": 1,
            "ExternalRecipe": len(projection["recipes"]),
            "ExternalRecipeVersion": len(projection["recipes"]),
            "IngredientConcept": len(projection["ingredients"]),
        },
        "relationships": {
            "HAS_VERSION": len(projection["recipes"]),
            "SOURCED_FROM": len(projection["recipes"]),
            "USES": sum(len(row["ingredients"]) for row in projection["recipes"]),
            "MATCHES_FOODGRAPH_INGREDIENT": len(projection["matches"]),
        },
    }


def recipe_network_graph_counts(driver: Any, database: str) -> dict[str, Any]:
    node_labels = (
        "RecipeNetworkSource",
        "ExternalRecipe",
        "ExternalRecipeVersion",
        "IngredientConcept",
    )
    relationships = (
        "HAS_VERSION",
        "SOURCED_FROM",
        "USES",
        "MATCHES_FOODGRAPH_INGREDIENT",
    )
    project = "foodgraph-recipe-network"
    with driver.session(database=database) as session:
        nodes = {
            label: session.run(
                f"MATCH (n:{label}) WHERE n.foodgraph_project = $project "
                "RETURN count(n) AS count",
                project=project,
            ).single(strict=True)["count"]
            for label in node_labels
        }
        edges = {
            relationship: session.run(
                f"MATCH (a)-[r:{relationship}]->(b) "
                "WHERE a.foodgraph_project = $project OR b.foodgraph_project = $project "
                "RETURN count(r) AS count",
                project=project,
            ).single(strict=True)["count"]
            for relationship in relationships
        }
        source = session.run(
            "MATCH (s:RecipeNetworkSource) WHERE s.foodgraph_project = $project "
            "RETURN s.snapshot_sha256 AS snapshot_sha256",
            project=project,
        ).single()
    return {
        "nodes": nodes,
        "relationships": edges,
        "snapshot_sha256": None if source is None else source["snapshot_sha256"],
    }
