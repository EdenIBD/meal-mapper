#!/usr/bin/env python3
"""Reconstruct supported legacy history entries once, then freeze the result."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from foodgraph.activity_history import activity_snapshot_result
from foodgraph.config import ConfigError, Settings
from foodgraph.data import load_fixture_bundle
from foodgraph.identity import utc_now
from foodgraph.recipes import RECIPE_DIETS, RecipeService, load_recipe_bundle


ROOT = Path(__file__).resolve().parents[1]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Preview or apply an idempotent, local-only backfill for legacy "
            "FoodGraph history snapshots."
        )
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write reconstructed snapshots; without this flag the command is read-only",
    )
    return parser


def _recipe_service() -> RecipeService:
    products, product_manifest = load_fixture_bundle(ROOT / "data/fixtures")
    recipes, recipe_manifest = load_recipe_bundle(
        ROOT / "data/recipes",
        products=products,
        product_fixture_sha256=str(product_manifest["fixture"]["sha256"]),
    )
    return RecipeService(
        recipes=recipes,
        recipe_manifest=recipe_manifest,
        products=products,
        product_manifest=product_manifest,
    )


def reconstruct_snapshot(
    item: Mapping[str, Any],
    *,
    recipe_service: RecipeService,
    reconstructed_at: str,
) -> dict[str, Any]:
    """Return a transparent reconstruction for a supported legacy entry."""

    kind = str(item.get("kind") or "")
    context = item.get("context")
    if not isinstance(context, Mapping):
        context = {}
    if kind != "recipe" or context.get("action") != "generated_recipe":
        raise ValueError(
            f"{item.get('id', '<unknown>')}: unsupported legacy activity "
            f"{kind}/{context.get('action', '')}"
        )

    diet = context.get("diet") or "balanced"
    servings = context.get("servings") or 1
    exclusions = context.get("excluded_declared_allergens", [])
    if not isinstance(diet, str) or diet not in RECIPE_DIETS:
        raise ValueError(f"{item.get('id', '<unknown>')}: invalid legacy recipe diet")
    if isinstance(servings, bool) or not isinstance(servings, int) or not 1 <= servings <= 12:
        raise ValueError(f"{item.get('id', '<unknown>')}: invalid legacy serving count")
    if (
        not isinstance(exclusions, list)
        or len(exclusions) > 20
        or any(not isinstance(value, str) for value in exclusions)
    ):
        raise ValueError(f"{item.get('id', '<unknown>')}: invalid legacy allergen list")

    result = recipe_service.generate(
        prompt=str(item.get("prompt") or ""),
        diet=diet,
        servings=servings,
        excluded_declared_allergens=exclusions,
        client=None,
        model=None,
    )
    return {
        "version": 1,
        "kind": kind,
        "status": "completed",
        "origin": "legacy_reconstruction",
        "reconstructed_at": reconstructed_at,
        "result": activity_snapshot_result(kind, result),
    }


def _legacy_items(driver: Any, database: str) -> list[dict[str, Any]]:
    with driver.session(database=database) as session:
        rows = session.run(
            """
            MATCH (u:FoodGraphUser)-[:PERFORMED]->(i:FoodGraphInteraction)
            WHERE coalesce(i.snapshot_json, '') = ''
            RETURN u.id AS user_id, i.id AS id, i.kind AS kind,
                   i.prompt AS prompt, i.context_json AS context_json
            ORDER BY i.created_at, i.id
            """
        )
        return [
            {
                "user_id": str(row["user_id"]),
                "id": str(row["id"]),
                "kind": str(row["kind"]),
                "prompt": str(row["prompt"]),
                "context": json.loads(str(row["context_json"] or "{}")),
            }
            for row in rows
        ]


def _apply(driver: Any, database: str, updates: list[dict[str, str]]) -> int:
    with driver.session(database=database) as session:
        result = session.run(
            """
            UNWIND $updates AS update
            MATCH (u:FoodGraphUser {id: update.user_id})
                  -[:PERFORMED]->(i:FoodGraphInteraction {id: update.id})
            WHERE coalesce(i.snapshot_json, '') = ''
            SET i.snapshot_json = update.snapshot_json,
                i.snapshot_origin = 'legacy_reconstruction',
                i.reconstructed_at = update.reconstructed_at
            RETURN count(i) AS updated
            """,
            updates=updates,
        ).single(strict=True)
    return int(result["updated"])


def _is_supported(item: Mapping[str, Any]) -> bool:
    context = item.get("context")
    return (
        item.get("kind") == "recipe"
        and isinstance(context, Mapping)
        and context.get("action") == "generated_recipe"
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        from foodgraph.graph import open_driver

        settings = Settings.from_env(ROOT)
        with open_driver(settings) as driver:
            items = _legacy_items(driver, settings.database)
            supported = [item for item in items if _is_supported(item)]
            skipped = len(items) - len(supported)
            reconstructed_at = utc_now()
            service = _recipe_service()
            updates = [
                {
                    "user_id": str(item["user_id"]),
                    "id": str(item["id"]),
                    "snapshot_json": json.dumps(
                        reconstruct_snapshot(
                            item,
                            recipe_service=service,
                            reconstructed_at=reconstructed_at,
                        ),
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    "reconstructed_at": reconstructed_at,
                }
                for item in supported
            ]
            if not args.apply:
                print(
                    f"FoodGraph history backfill preview: reconstructable={len(updates)} "
                    f"skipped={skipped} writes=0 (pass --apply to persist)"
                )
                return 0
            updated = _apply(driver, settings.database, updates)
            if updated != len(updates):
                raise RuntimeError(
                    f"concurrent history change: expected {len(updates)} updates, wrote {updated}"
                )
        print(
            f"FoodGraph history backfill OK: reconstructed={len(updates)} "
            f"skipped={skipped} database={settings.database}"
        )
        return 0
    except (ConfigError, ValueError, RuntimeError) as error:
        print(f"FoodGraph history backfill failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            f"FoodGraph history backfill failed ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
