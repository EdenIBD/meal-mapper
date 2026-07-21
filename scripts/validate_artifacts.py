#!/usr/bin/env python3
"""Validate the committed offline embedding and query fallback artifacts."""

from __future__ import annotations

import sys
from pathlib import Path

from foodgraph.config import DEFAULT_EMBEDDING_MODEL
from foodgraph.data import DataValidationError, load_fixture_bundle
from foodgraph.query import (
    CANONICAL_TEXT2CYPHER_QUESTION,
    load_reviewed_cypher_fallback,
)
from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    EmbeddingContractError,
    load_embedding_artifact,
    resolve_query_embedding,
)


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
        fixture_sha256 = manifest["fixture"]["sha256"]
        model = DEFAULT_EMBEDDING_MODEL
        rows = load_embedding_artifact(
            ROOT / "data/fixtures/product_embeddings.json",
            expected_codes=(product["code"] for product in products),
            fixture_sha256=fixture_sha256,
            model=model,
        )
        vector, fallback_used = resolve_query_embedding(
            CANONICAL_GRAPHRAG_QUESTION,
            lambda _question: (_ for _ in ()).throw(ConnectionError()),
            fallback_path=ROOT / "data/fixtures/fallbacks.json",
            fixture_sha256=fixture_sha256,
            model=model,
        )
        cypher = load_reviewed_cypher_fallback(
            ROOT / "data/fixtures/fallbacks.json",
            question=CANONICAL_TEXT2CYPHER_QUESTION,
            fixture_sha256=fixture_sha256,
            model=model,
        )
        if not fallback_used:
            raise EmbeddingContractError("offline query vector fallback was not used")
        print(
            "FoodGraph artifacts OK: "
            f"products={len(rows)} dimensions={len(vector)} "
            f"model={model} fixture_sha256={fixture_sha256} "
            f"cypher_limit={cypher.rsplit('LIMIT ', 1)[-1]}"
        )
        return 0
    except (OSError, DataValidationError, EmbeddingContractError, ValueError) as error:
        print(f"FoodGraph artifact validation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
