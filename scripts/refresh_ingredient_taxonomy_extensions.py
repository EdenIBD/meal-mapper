#!/usr/bin/env python3
"""Build the reviewed recipe-only subset of the official OFF ingredient taxonomy."""

from __future__ import annotations

import argparse
import hashlib
from datetime import UTC, datetime
from pathlib import Path

from foodgraph.data import load_fixture_bundle
from foodgraph.ingredient_taxonomy import (
    TAXONOMY_EXTENSION_VERSION,
    canonical_taxonomy_bytes,
    parse_off_ingredient_taxonomy,
    select_taxonomy_extension_entries,
)
from foodgraph.recipe_network import (
    MATCHER_VERSION,
    _ALIASES,
    load_recipe_network_bundle,
    project_external_recipe_export,
)


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-file", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/ingredient_taxonomy")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def _write(path: Path, payload: bytes, *, force: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(f"refusing to overwrite {path}; pass --force after review")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def main() -> int:
    args = parse_args()
    if len(args.source_commit) != 40 or any(
        character not in "0123456789abcdef" for character in args.source_commit
    ):
        raise ValueError("source-commit must be a full lowercase Git SHA")
    source_bytes = args.source_file.read_bytes()
    source_text = source_bytes.decode("utf-8")
    all_entries = parse_off_ingredient_taxonomy(source_text)
    products, product_manifest = load_fixture_bundle(ROOT / "data/fixtures")
    recipe_export, recipe_manifest = load_recipe_network_bundle(
        ROOT / "data/recipe_network"
    )
    product_tags = sorted(
        {
            str(tag)
            for product in products
            for tag in product["ingredients_tags"]
        }
    )
    base = project_external_recipe_export(
        recipe_export,
        foodgraph_ingredient_tags=product_tags,
        snapshot_sha256=recipe_manifest["artifact"]["sha256"],
    )
    matched_concepts = {row["concept_id"] for row in base["matches"]}
    unmatched_names = [
        str(row["name"])
        for row in base["ingredients"]
        if row["id"] not in matched_concepts
    ]
    entries, _selected_matches = select_taxonomy_extension_entries(
        all_entries,
        ingredient_names=unmatched_names,
        reviewed_aliases=_ALIASES,
        excluded_tags=product_tags,
    )
    extended = project_external_recipe_export(
        recipe_export,
        foodgraph_ingredient_tags=product_tags,
        taxonomy_extension_entries=entries,
    )
    retrieved_at = (
        datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    source_url = (
        "https://raw.githubusercontent.com/openfoodfacts/openfoodfacts-server/"
        f"{args.source_commit}/taxonomies/food/ingredients.txt"
    )
    artifact = {
        "schema_version": TAXONOMY_EXTENSION_VERSION,
        "scope": "explicit-recipe-vocabulary-extension",
        "source": {
            "provider": "Open Food Facts",
            "source_url": source_url,
            "source_commit": args.source_commit,
            "source_commit_url": (
                "https://github.com/openfoodfacts/openfoodfacts-server/commit/"
                f"{args.source_commit}"
            ),
            "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
            "retrieved_at": retrieved_at,
            "license": "ODbL-1.0",
            "attribution": "Open Food Facts contributors",
        },
        "binding": {
            "recipe_snapshot_sha256": recipe_manifest["artifact"]["sha256"],
            "product_fixture_sha256": product_manifest["fixture"]["sha256"],
            "matcher_version": MATCHER_VERSION,
            "selection_policy": (
                "unique English taxonomy name/synonym or reviewed alias; "
                "target entries plus ancestor closure"
            ),
            "unmatched_concepts_considered": len(unmatched_names),
            "taxonomy_resolved_concepts": len(extended["taxonomy_matches"]),
        },
        "entries": entries,
    }
    artifact_bytes = canonical_taxonomy_bytes(artifact)
    artifact_path = args.output_dir / "off-ingredient-extensions.json"
    manifest = {
        "artifact": {
            "path": "data/ingredient_taxonomy/off-ingredient-extensions.json",
            "byte_count": len(artifact_bytes),
            "sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "entry_count": len(entries),
            "target_count": sum(
                entry["selection_reason"] == "recipe-unmatched-target"
                for entry in entries
            ),
        },
        "source_file": {
            "byte_count": len(source_bytes),
            "sha256": hashlib.sha256(source_bytes).hexdigest(),
            "entry_count": len(all_entries),
        },
    }
    _write(artifact_path, artifact_bytes, force=args.force)
    _write(
        args.output_dir / "manifest.json",
        canonical_taxonomy_bytes(manifest),
        force=args.force,
    )
    print(
        f"taxonomy extension OK: targets={manifest['artifact']['target_count']} "
        f"entries_with_ancestors={len(entries)} "
        f"resolved_concepts={len(extended['taxonomy_matches'])}/{len(unmatched_names)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
