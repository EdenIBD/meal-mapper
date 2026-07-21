#!/usr/bin/env python3
"""Validate and import committed product embeddings without network access."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from foodgraph.config import Settings
from foodgraph.graph import open_driver
from foodgraph.retrieval import import_embeddings, load_embedding_artifact


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--products", type=Path, default=Path("data/fixtures/products.json")
    )
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/fixtures/manifest.json")
    )
    parser.add_argument(
        "--embeddings", type=Path, default=Path("data/fixtures/product_embeddings.json")
    )
    parser.add_argument("--batch-size", type=int, default=50)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings.from_env()
    if not settings.embedding_model:
        raise RuntimeError("EMBEDDING_MODEL is required to import embeddings")
    products = json.loads(args.products.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    rows = load_embedding_artifact(
        args.embeddings,
        expected_codes=(product["code"] for product in products),
        fixture_sha256=manifest["fixture"]["sha256"],
        model=settings.embedding_model,
    )
    driver = open_driver(settings)
    try:
        updated = import_embeddings(
            driver,
            rows,
            fixture_sha256=manifest["fixture"]["sha256"],
            model=settings.embedding_model,
            database=settings.database,
            batch_size=args.batch_size,
        )
    finally:
        driver.close()
    print(f"imported embeddings for {updated} products into foodgraph")


if __name__ == "__main__":
    main()
