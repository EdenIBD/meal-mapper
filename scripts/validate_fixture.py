#!/usr/bin/env python3
"""Validate the committed FoodGraph fixture without network access."""

from __future__ import annotations

import argparse
import json
import sys

from foodgraph.data import (
    DataValidationError,
    calculate_nullable_coverage,
    load_fixture_bundle,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixtures-dir",
        default="data/fixtures",
        help="directory containing products.json and manifest.json",
    )
    args = parser.parse_args()
    try:
        products, manifest = load_fixture_bundle(args.fixtures_dir)
    except DataValidationError as error:
        print(f"fixture invalid: {error}", file=sys.stderr)
        return 1
    fixture = manifest["fixture"]
    report = {
        "bytes": fixture["bytes"],
        "fixture_sha256": fixture["sha256"],
        "nullable_coverage": calculate_nullable_coverage(products),
        "record_count": len(products),
        "validation_counts": manifest["validation_counts"],
    }
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
