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

from foodgraph.ingredient_taxonomy import (
    TAXONOMY_MATCHER_VERSION,
    match_ingredient_taxon,
)


class RecipeNetworkValidationError(ValueError):
    """Raised when the committed external recipe corpus is not auditable."""


MATCHER_VERSION = TAXONOMY_MATCHER_VERSION
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
_TEMPLATE_RE = re.compile(r"\{\{[^{}]*\}\}")
_HTML_RE = re.compile(r"<[^>]+>")
_PROCEDURE_RE = re.compile(
    r"(?ims)^==+\s*(?:procedure|method|directions?|preparation|instructions?)\s*==+\s*"
    r"(.*?)(?=^==+[^=]|\Z)"
)
_RECIPE_META_RE = re.compile(
    r"(?is)\{\{\s*Recipesummary\b(.*?)\}\}"
)
_ALIASES = {
    "apples": "en:apple",
    "black peppercorns": "en:pepper",
    "bread crumbs": "en:breadcrumbs",
    "cocoa": "en:cocoa",
    "cocoa powder": "en:cocoa-powder",
    "canola oil": "en:colza-oil",
    "chile": "en:chili-pepper",
    "chile peppers": "en:chili-pepper",
    "chiles": "en:chili-pepper",
    "cornstarch": "en:corn-starch",
    "eggs": "en:egg",
    "garlic cloves": "en:garlic",
    "lemons": "en:lemon",
    "limes": "en:lime",
    "milk": "en:milk",
    "oats": "en:oat",
    "olive oil": "en:olive-oil",
    "onions": "en:onion",
    "peanuts": "en:peanut",
    "peppercorns": "en:pepper",
    "soybean oil": "en:soya-bean-oil",
    "soybeans": "en:soya-bean",
    "tomatoes": "en:tomato",
    "yoghurt": "en:yogurt",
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
_AMBIGUOUS_VARIANTS = {
    "double cream": ("en:cream",),
    "fat free milk": ("en:milk",),
    "heavy cream": ("en:cream",),
    "light cream": ("en:cream",),
    "low fat milk": ("en:milk",),
    "melted butter": ("en:butter",),
    "pasteurized milk": ("en:milk",),
    "pasteurized semi skimmed milk": ("en:semi-skimmed-milk", "en:milk"),
    "pasteurized skimmed milk": ("en:skimmed-milk", "en:milk"),
    "salted butter": ("en:butter",),
    "semi skimmed milk": ("en:semi-skimmed-milk", "en:milk"),
    "skimmed milk": ("en:skimmed-milk", "en:milk"),
    "unsalted butter": ("en:butter",),
    "whipping cream": ("en:cream",),
    "whole milk": ("en:milk",),
}
_SAFE_SPECIFIC_VARIANT_MODIFIERS = {"melted", "pasteurized", "salted", "unsalted"}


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


def _clean_recipe_markup(value: str) -> str:
    value = _WIKILINK_RE.sub(
        lambda match: match.group(2) or match.group(1).split(":", 1)[-1],
        value,
    )
    while _TEMPLATE_RE.search(value):
        value = _TEMPLATE_RE.sub(" ", value)
    value = _HTML_RE.sub(" ", value)
    value = re.sub(r"'{2,}", "", value)
    return re.sub(r"\s+", " ", value).strip(" \t\r\n*#;:,")


def _recipe_details(raw: Mapping[str, Any]) -> dict[str, Any]:
    ingredient_lines = [
        cleaned
        for line in raw.get("raw_ingredient_lines", [])
        if isinstance(line, str) and (cleaned := _clean_recipe_markup(line))
    ]
    wikitext = str(raw.get("raw_wikitext") or "")
    procedure = _PROCEDURE_RE.search(wikitext)
    steps = []
    if procedure:
        steps = [
            cleaned
            for line in procedure.group(1).splitlines()
            if line.lstrip().startswith(("#", "*"))
            and (cleaned := _clean_recipe_markup(line))
        ]
    metadata = _RECIPE_META_RE.search(wikitext)
    metadata_text = metadata.group(1) if metadata else ""

    def field(name: str) -> str:
        match = re.search(
            rf"(?im)^\s*\|\s*{re.escape(name)}\s*=\s*(.+?)\s*$",
            metadata_text,
        )
        return _clean_recipe_markup(match.group(1))[:120] if match else ""

    return {
        "ingredient_lines": ingredient_lines,
        "steps": steps,
        "servings": field("Servings"),
        "time": field("Time"),
    }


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
    variant = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    for ingredient_tag in _AMBIGUOUS_VARIANTS.get(variant, ()):
        if ingredient_tag in available_tags:
            return {
                "ingredient_tag": ingredient_tag,
                "method": "ambiguous-variant-fallback",
                "channel": "lexical",
                "score": 0.85,
                "matcher_version": MATCHER_VERSION,
                "reviewed": False,
            }
    all_source_tokens = set(re.findall(r"[a-z0-9]+", normalized))
    source_tokens = {
        token
        for token in all_source_tokens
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
            target_tokens & _AMBIGUOUS_CONTAINED_TARGETS
            and (
                len(target_tokens) == 1
                or not all_source_tokens - target_tokens
                <= _SAFE_SPECIFIC_VARIANT_MODIFIERS
            )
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
    taxonomy_extension_entries: Sequence[Mapping[str, Any]] = (),
    taxonomy_snapshot_sha256: str | None = None,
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
    taxonomy_matches: dict[str, dict[str, Any]] = {}
    matchable_taxons = [
        entry
        for entry in taxonomy_extension_entries
        if entry.get("selection_reason") == "recipe-unmatched-target"
    ]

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
            elif taxonomy_match := match_ingredient_taxon(
                name,
                matchable_taxons,
                reviewed_aliases=_ALIASES,
            ):
                taxonomy_matches[concept_id] = {
                    "concept_id": concept_id,
                    "taxonomy_snapshot_sha256": taxonomy_snapshot_sha256,
                    **taxonomy_match,
                }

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
                **_recipe_details(raw),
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
    taxonomy_occurrences = sum(
        1
        for recipe in rows
        for ingredient in recipe["ingredients"]
        if ingredient["concept_id"] in taxonomy_matches
    )
    taxonomy_recipes = sum(
        any(
            ingredient["concept_id"] in taxonomy_matches
            for ingredient in recipe["ingredients"]
        )
        for recipe in rows
    )
    vocabulary_recipes = sum(
        any(
            ingredient["concept_id"] in matches
            or ingredient["concept_id"] in taxonomy_matches
            for ingredient in recipe["ingredients"]
        )
        for recipe in rows
    )
    resolved_occurrences = matched_occurrences + taxonomy_occurrences
    resolved_concepts = len(matches) + len(taxonomy_matches)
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
        "taxonomy_matches": sorted(
            taxonomy_matches.values(), key=lambda item: item["concept_id"]
        ),
        "coverage": {
            "recipes": len(rows),
            "recipes_with_match": matched_recipes,
            "ingredient_occurrences": occurrences,
            "matched_ingredient_occurrences": matched_occurrences,
            "matched_concepts": len(matches),
            "recipes_with_product_link": matched_recipes,
            "product_linked_occurrences": matched_occurrences,
            "product_linked_concepts": len(matches),
            "recipes_with_taxonomy_extension": taxonomy_recipes,
            "taxonomy_extension_occurrences": taxonomy_occurrences,
            "taxonomy_extension_concepts": len(taxonomy_matches),
            "recipes_with_vocabulary_resolution": vocabulary_recipes,
            "vocabulary_resolved_occurrences": resolved_occurrences,
            "vocabulary_resolved_concepts": resolved_concepts,
            "unresolved_occurrences": occurrences - resolved_occurrences,
            "unresolved_concepts": len(ingredients) - resolved_concepts,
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
        image_manifest: Mapping[str, Any] | None = None,
        taxonomy_artifact: Mapping[str, Any] | None = None,
        usda_pantry: Sequence[Mapping[str, Any]] = (),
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
            taxonomy_extension_entries=(taxonomy_artifact or {}).get("entries", []),
            taxonomy_snapshot_sha256=(
                str((taxonomy_artifact or {}).get("snapshot_sha256") or "") or None
            ),
        )
        self.manifest = dict(manifest)
        images = {
            str(row.get("page_id")): dict(row)
            for row in (image_manifest or {}).get("images", [])
            if isinstance(row, Mapping) and row.get("page_id")
        }
        products_by_code = {str(product["code"]): product for product in products}
        products_by_tag: dict[str, set[str]] = defaultdict(set)
        for product in products:
            for tag in product.get("ingredients_tags", []):
                products_by_tag[str(tag)].add(str(product["code"]))
        matches = {
            row["concept_id"]: row for row in self.projection["matches"]
        }
        taxonomy_matches = {
            row["concept_id"]: row
            for row in self.projection["taxonomy_matches"]
        }
        concepts_by_id = {
            row["id"]: row["name"] for row in self.projection["ingredients"]
        }
        usda_by_ingredient = {
            str(row["ingredient"]): dict(row)
            for row in usda_pantry
            if row.get("status") == "resolved" and isinstance(row.get("ingredient"), str)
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
            recipe_taxonomy_matches = [
                taxonomy_matches[item["concept_id"]]
                for item in recipe["ingredients"]
                if item["concept_id"] in taxonomy_matches
            ]
            product_match_tags: dict[str, set[str]] = defaultdict(set)
            for match in reviewed_recipe_matches:
                for code in products_by_tag[match["ingredient_tag"]]:
                    product_match_tags[code].add(match["ingredient_tag"])
            candidate_codes = set(product_match_tags)
            ingredient_names = [
                concepts_by_id[item["concept_id"]]
                for item in recipe["ingredients"]
            ]
            usda_ingredients = [
                usda_by_ingredient[name]
                for name in ingredient_names
                if name in usda_by_ingredient
            ]
            covered_names = {
                concepts_by_id[match["concept_id"]] for match in reviewed_recipe_matches
            } | {str(item["ingredient"]) for item in usda_ingredients}
            self.rows.append(
                {
                    "id": recipe["id"],
                    "title": recipe["title"],
                    "summary": recipe["summary"],
                    "url": recipe["url"],
                    "revision_url": recipe["revision_url"],
                    "revision_id": recipe["revision_id"],
                    "revision_timestamp": recipe["revision_timestamp"],
                    "ingredient_lines": list(recipe.get("ingredient_lines") or []),
                    "steps": list(recipe.get("steps") or []),
                    "servings": str(recipe.get("servings") or ""),
                    "time": str(recipe.get("time") or ""),
                    "image": images.get(str(recipe["page_id"])),
                    "ingredients": ingredient_names,
                    "ingredient_count": len(ingredient_names),
                    "matched_ingredient_count": len(recipe_matches),
                    "reviewed_ingredient_count": len(reviewed_recipe_matches),
                    "suggested_ingredient_count": (
                        len(recipe_matches) - len(reviewed_recipe_matches)
                    ),
                    "candidate_product_count": len(candidate_codes),
                    "usda_ingredient_count": len(usda_ingredients),
                    "unresolved_ingredients": sorted(set(ingredient_names) - covered_names),
                    "usda_ingredients": [
                        {
                            "id": item["id"],
                            "ingredient": item["ingredient"],
                            "name": item["name"],
                            "source_url": item["source_url"],
                            "nutriments": dict(item["nutriments"]),
                        }
                        for item in usda_ingredients
                    ],
                    "taxonomy_extension_count": len(recipe_taxonomy_matches),
                    "taxonomy_extensions": [
                        {
                            "ingredient": concepts_by_id[match["concept_id"]],
                            "ingredient_tag": match["ingredient_tag"],
                            "method": match["method"],
                            "channel": "extension",
                            "score": match["score"],
                            "extension": True,
                            "product_observed": False,
                        }
                        for match in recipe_taxonomy_matches
                    ],
                    "matched_concepts": [
                        {
                            "ingredient": concepts_by_id[match["concept_id"]],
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
                    "composable": len(covered_names) == len(set(ingredient_names)),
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
    taxonomy_matches = list(projection.get("taxonomy_matches", []))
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
            MATCH (c:IngredientConcept {id: row.concept_id})
            MATCH (t:IngredientTaxon {tag: row.ingredient_tag, extension: true})
            MERGE (c)-[m:MATCHES_OFF_TAXON]->(t)
            SET m.method = row.method, m.score = row.score,
                m.channel = 'extension', m.reviewed = row.reviewed,
                m.taxonomy_snapshot_sha256 = row.taxonomy_snapshot_sha256,
                m.extension = true, m.product_observed = false
            """,
            rows=taxonomy_matches,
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
        "taxonomy_extension_links": len(taxonomy_matches),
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
            "MATCHES_OFF_TAXON": len(projection.get("taxonomy_matches", [])),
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
        "MATCHES_OFF_TAXON",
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
