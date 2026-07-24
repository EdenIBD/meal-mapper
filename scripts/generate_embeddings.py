#!/usr/bin/env python3
"""Generate fixture-bound product and canonical-query embeddings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from foodgraph.config import Settings
from foodgraph.query import CANONICAL_TEXT2CYPHER_QUESTION, REVIEWED_CANONICAL_CYPHER
from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    EMBEDDING_DIMENSION,
    build_embedding_artifact,
    format_embedding_input,
    generate_embeddings,
    validate_embedding,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--products", type=Path, default=Path("data/fixtures/products.json")
    )
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/fixtures/manifest.json")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("data/fixtures/product_embeddings.json")
    )
    parser.add_argument(
        "--fallbacks", type=Path, default=Path("data/fixtures/fallbacks.json")
    )
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def write_json(path: Path, value: object, *, force: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(
            f"refusing to overwrite {path}; pass --force after review"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    settings = Settings.from_env()
    if not settings.llm_endpoint:
        raise RuntimeError("LLM_ENDPOINT is required to generate embeddings")
    if not settings.embedding_model:
        raise RuntimeError("EMBEDDING_MODEL is required to generate embeddings")

    products = json.loads(args.products.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    products = sorted(products, key=lambda product: product["code"])
    fixture_sha256 = manifest["fixture"]["sha256"]

    from openai import OpenAI

    client = OpenAI(
        base_url=settings.llm_endpoint,
        api_key=settings.llm_api_key or "not-required",
    )
    vectors = generate_embeddings(
        client, products, model=settings.embedding_model, batch_size=args.batch_size
    )
    artifact = build_embedding_artifact(
        products,
        vectors,
        fixture_sha256=fixture_sha256,
        model=settings.embedding_model,
    )
    query_response = client.embeddings.create(
        model=settings.embedding_model,
        input=[
            format_embedding_input(
                CANONICAL_GRAPHRAG_QUESTION,
                model=settings.embedding_model,
                task="query",
            )
        ],
    )
    query_embedding = validate_embedding(
        query_response.data[0].embedding, field="canonical query embedding"
    )
    fallbacks = {
        "canonical_question": CANONICAL_GRAPHRAG_QUESTION,
        "canonical_text2cypher_question": CANONICAL_TEXT2CYPHER_QUESTION,
        "cypher": REVIEWED_CANONICAL_CYPHER,
        "dimension": EMBEDDING_DIMENSION,
        "fixture_sha256": fixture_sha256,
        "model": settings.embedding_model,
        "query_embedding": query_embedding,
    }

    write_json(args.output, artifact, force=args.force)
    write_json(args.fallbacks, fallbacks, force=args.force)
    print(
        f"generated {len(vectors)} product embeddings and one query fallback "
        f"({settings.embedding_model}, {EMBEDDING_DIMENSION} dimensions)"
    )


if __name__ == "__main__":
    main()
