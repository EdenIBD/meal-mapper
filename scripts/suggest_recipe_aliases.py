#!/usr/bin/env python3
"""Rank offline embedding suggestions for unmatched recipe ingredient aliases."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Sequence

from foodgraph.config import Settings
from foodgraph.recipe_network import MATCHER_VERSION, _match_ingredient
from foodgraph.retrieval import format_embedding_input, validate_embedding


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--recipes",
        type=Path,
        default=Path("data/recipe_network/wikibooks-recipes.json"),
    )
    parser.add_argument(
        "--products", type=Path, default=Path("data/fixtures/products.json")
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def _tag_label(tag: str) -> str:
    return tag.split(":", 1)[-1].replace("-", " ").replace("_", " ").strip()


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    denominator = math.sqrt(sum(a * a for a in left)) * math.sqrt(
        sum(b * b for b in right)
    )
    return numerator / denominator if denominator else 0.0


def _embed(
    client: Any,
    values: Sequence[str],
    *,
    model: str,
    task: str,
    batch_size: int,
) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(values), batch_size):
        batch = values[start : start + batch_size]
        response = client.embeddings.create(
            model=model,
            input=[
                format_embedding_input(value, model=model, task=task)
                for value in batch
            ],
        )
        rows = sorted(response.data, key=lambda item: item.index)
        if [row.index for row in rows] != list(range(len(batch))):
            raise RuntimeError("embedding endpoint returned invalid indexes")
        vectors.extend(validate_embedding(row.embedding) for row in rows)
    return vectors


def main() -> None:
    args = parse_args()
    if args.limit < 1 or args.top_k < 1 or args.batch_size < 1:
        raise ValueError("limit, top-k and batch-size must be positive")
    if args.output.exists() and not args.force:
        raise FileExistsError(
            f"refusing to overwrite {args.output}; pass --force after review"
        )
    settings = Settings.from_env()
    if not settings.llm_endpoint:
        raise RuntimeError("LLM_ENDPOINT is required for offline alias curation")

    recipe_bytes = args.recipes.read_bytes()
    recipe_bundle = json.loads(recipe_bytes)
    products = json.loads(args.products.read_text(encoding="utf-8"))
    available_tags = sorted(
        {
            str(tag)
            for product in products
            for tag in product.get("ingredients_tags", ())
            if str(tag).startswith("en:")
        }
    )
    tag_set = set(available_tags)
    unmatched = Counter(
        str(name).strip().casefold()
        for recipe in recipe_bundle["recipes"]
        for name in recipe["ingredients"]
        if str(name).strip() and _match_ingredient(str(name), tag_set) is None
    )
    names = [
        name
        for name, _count in sorted(
            unmatched.items(), key=lambda item: (-item[1], item[0])
        )[: args.limit]
    ]

    from openai import OpenAI

    client = OpenAI(
        base_url=settings.llm_endpoint,
        api_key=settings.llm_api_key or "not-required",
        timeout=90,
        max_retries=0,
    )
    try:
        name_vectors = _embed(
            client,
            names,
            model=settings.embedding_model,
            task="query",
            batch_size=args.batch_size,
        )
        labels = [_tag_label(tag) for tag in available_tags]
        tag_vectors = _embed(
            client,
            labels,
            model=settings.embedding_model,
            task="document",
            batch_size=args.batch_size,
        )
    finally:
        client.close()

    suggestions = []
    for name, vector in zip(names, name_vectors, strict=True):
        ranked = sorted(
            (
                {
                    "tag": tag,
                    "label": label,
                    "similarity": round(_cosine(vector, tag_vector), 6),
                }
                for tag, label, tag_vector in zip(
                    available_tags, labels, tag_vectors, strict=True
                )
            ),
            key=lambda row: (-row["similarity"], row["tag"]),
        )[: args.top_k]
        suggestions.append(
            {
                "ingredient": name,
                "occurrences": unmatched[name],
                "candidates": ranked,
            }
        )
    artifact = {
        "purpose": "offline-human-review-only",
        "runtime_use": False,
        "reviewed": False,
        "recipe_snapshot_sha256": hashlib.sha256(recipe_bytes).hexdigest(),
        "matcher_version": MATCHER_VERSION,
        "embedding_model": settings.embedding_model,
        "available_tag_count": len(available_tags),
        "unmatched_unique_count": len(unmatched),
        "suggestions": suggestions,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"ranked {len(suggestions)} unmatched names against "
        f"{len(available_tags)} tags for human review"
    )


if __name__ == "__main__":
    main()
