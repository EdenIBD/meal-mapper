#!/usr/bin/env python3
"""Build an explicit, deterministic Open Food Facts demo fixture."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from foodgraph.data import (
    DataValidationError,
    UPSTREAM_FIELDS,
    build_manifest,
    canonical_json_bytes,
    load_fixture_bundle,
    normalize_product,
)


USER_AGENT = (
    "FoodGraphKGAssistant/0.1 (https://github.com/teopaleface/foodgraph-kg-assistant)"
)
SEARCH_URL = "https://world.openfoodfacts.org/api/v2/search"
PRODUCT_URL = "https://world.openfoodfacts.org/api/v3/product/{code}"
SEARCH_INTERVAL_SECONDS = 6.2
PRODUCT_INTERVAL_SECONDS = 4.2
MAX_ATTEMPTS = 3
RECIPES = (
    ("chocolate_spreads", {"categories_tags_en": "Chocolate spreads"}, 25),
    ("breakfast_cereals", {"categories_tags_en": "Breakfast cereals"}, 25),
    ("alpro_a", {"brands_tags": "alpro", "nutrition_grades_tags": "a"}, 20),
    ("alpro_b", {"brands_tags": "alpro", "nutrition_grades_tags": "b"}, 10),
    ("carrefour_a", {"brands_tags": "carrefour", "nutrition_grades_tags": "a"}, 20),
    ("carrefour_b", {"brands_tags": "carrefour", "nutrition_grades_tags": "b"}, 10),
    ("yogurts", {"categories_tags_en": "Yogurts"}, 10),
    ("breads", {"categories_tags_en": "Breads"}, 10),
)


class RateLimiter:
    def __init__(self, interval: float) -> None:
        self.interval = interval
        self.last_request = 0.0

    def wait(self) -> None:
        delay = self.interval - (time.monotonic() - self.last_request)
        if delay > 0:
            time.sleep(delay)
        self.last_request = time.monotonic()


def get_json(url: str, limiter: RateLimiter) -> dict[str, Any]:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        limiter.wait()
        request = urllib.request.Request(
            url, headers={"Accept": "application/json", "User-Agent": USER_AGENT}
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.status != 200:
                    raise RuntimeError(f"unexpected HTTP {response.status}")
                payload = json.load(response)
                if not isinstance(payload, dict):
                    raise RuntimeError("API response root is not an object")
                return payload
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError,
        ) as error:
            status = getattr(error, "code", None)
            if attempt == MAX_ATTEMPTS or status not in {None, 429, 500, 502, 503, 504}:
                raise RuntimeError(
                    f"bounded API request failed: HTTP {status or 'network'}"
                ) from error
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


def search_candidates() -> tuple[list[str], list[dict[str, object]]]:
    limiter = RateLimiter(SEARCH_INTERVAL_SECONDS)
    fields = ",".join(UPSTREAM_FIELDS)
    candidates_by_recipe: list[tuple[str, int, list[str]]] = []
    audit: list[dict[str, object]] = []
    for name, query, quota in RECIPES:
        params = {
            **query,
            "fields": fields,
            "page_size": min(100, max(30, quota * 3)),
            "sort_by": "unique_scans_n",
        }
        payload = get_json(f"{SEARCH_URL}?{urllib.parse.urlencode(params)}", limiter)
        codes: list[str] = []
        for raw in payload.get("products", []):
            try:
                product = normalize_product(raw)
            except DataValidationError:
                continue
            codes.append(product["code"])
        codes = sorted(set(codes))
        candidates_by_recipe.append((name, quota, codes))
        audit.append(
            {
                "name": name,
                "parameters": dict(sorted(query.items())),
                "prevalidated_candidates": len(codes),
                "quota": quota,
            }
        )

    primary: list[str] = []
    overflow: list[str] = []
    seen: set[str] = set()
    for _name, quota, codes in candidates_by_recipe:
        chosen = codes[:quota]
        for code in chosen:
            if code not in seen:
                primary.append(code)
                seen.add(code)
        overflow.extend(codes[quota:])
    ordered = primary + [
        code for code in overflow if code not in seen and not seen.add(code)
    ]
    return ordered, audit


def fetch_products(
    codes: list[str], target: int
) -> tuple[list[dict[str, Any]], int, Counter[str]]:
    limiter = RateLimiter(PRODUCT_INTERVAL_SECONDS)
    accepted: dict[str, dict[str, Any]] = {}
    rejected: Counter[str] = Counter()
    attempted = 0
    query = urllib.parse.urlencode(
        {"fields": ",".join(UPSTREAM_FIELDS), "tags_lc": "en"}
    )
    for code in codes:
        if len(accepted) >= target:
            break
        attempted += 1
        try:
            payload = get_json(f"{PRODUCT_URL.format(code=code)}?{query}", limiter)
            if payload.get("status") != "success" or not isinstance(
                payload.get("product"), Mapping
            ):
                rejected["not_found"] += 1
                continue
            product = normalize_product(payload["product"])
        except DataValidationError as error:
            rejected[str(error).split(":", 1)[-1].strip()] += 1
            continue
        except RuntimeError:
            rejected["request_failed"] += 1
            continue
        accepted[product["code"]] = product
        if len(accepted) % 10 == 0:
            print(f"accepted {len(accepted)}/{target}", file=sys.stderr, flush=True)
    return (
        sorted(accepted.values(), key=lambda product: product["code"]),
        attempted,
        rejected,
    )


def write_bundle(
    output_dir: Path,
    products: list[dict[str, Any]],
    attempted: int,
    rejected: Counter[str],
    audit: list[dict[str, object]],
    target: int,
) -> None:
    products_bytes = canonical_json_bytes(products)
    captured_at = (
        datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    command = f"python scripts/fetch_off.py --target {target} --output-dir {output_dir.as_posix()}"
    manifest = build_manifest(
        products_bytes,
        products,
        captured_at=captured_at,
        input_count=attempted,
        rejection_counts=rejected,
        queries=audit,
        command=command,
        user_agent=USER_AGENT,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "products.json").write_bytes(products_bytes)
    (output_dir / "manifest.json").write_bytes(canonical_json_bytes(manifest))
    load_fixture_bundle(output_dir)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        type=int,
        default=130,
        help="accepted record target (100-200; default: 130)",
    )
    parser.add_argument(
        "--output-dir", type=Path, required=True, help="explicit fixture destination"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace products.json and manifest.json if present",
    )
    args = parser.parse_args()
    if not 100 <= args.target <= 200:
        parser.error("--target must be between 100 and 200")
    existing = [
        args.output_dir / name
        for name in ("products.json", "manifest.json")
        if (args.output_dir / name).exists()
    ]
    if existing and not args.force:
        parser.error(
            "destination already contains fixture files; pass --force to replace them explicitly"
        )
    try:
        codes, audit = search_candidates()
        products, attempted, rejected = fetch_products(codes, args.target)
        if len(products) != args.target:
            raise RuntimeError(
                f"only {len(products)} valid products from {attempted} bounded requests; target was {args.target}"
            )
        write_bundle(args.output_dir, products, attempted, rejected, audit, args.target)
    except (RuntimeError, OSError, DataValidationError) as error:
        print(f"capture failed: {error}", file=sys.stderr)
        return 1
    print(f"wrote {len(products)} validated records to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
