"""Open Food Facts fixture normalization and offline validation."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import urlsplit


class DataValidationError(ValueError):
    """Raised when source data or a committed fixture violates the contract."""


TAG_FIELDS = (
    "additives_tags",
    "allergens_tags",
    "brands_tags",
    "categories_tags",
    "ingredients_tags",
    "labels_tags",
)
NUTRIMENT_KEYS = (
    "carbohydrates_100g",
    "energy_kcal_100g",
    "fat_100g",
    "fiber_100g",
    "proteins_100g",
    "salt_100g",
    "saturated_fat_100g",
    "sugars_100g",
)
UPSTREAM_FIELDS = tuple(
    sorted(
        (
            "additives_tags",
            "allergens_tags",
            "brands_tags",
            "categories_tags",
            "code",
            "image_front_url",
            "ingredients_tags",
            "labels_tags",
            "lang",
            "last_modified_t",
            "nova_group",
            "nutriments",
            "nutriscore_grade",
            "product_name",
        )
    )
)
PRODUCT_KEYS = frozenset(
    (
        *TAG_FIELDS,
        "code",
        "image_front_url",
        "lang",
        "last_modified_t",
        "nova_group",
        "nutriments",
        "nutriscore_grade",
        "product_name",
        "source_url",
    )
)
MANIFEST_KEYS = frozenset(
    (
        "captured_at",
        "fixture",
        "generator",
        "license",
        "selection",
        "source",
        "snapshot_id",
        "validation_counts",
    )
)
LICENSE = {
    "attribution": "Contains information from Open Food Facts, made available under the Open Database License.",
    "database": "ODbL-1.0",
    "images": "CC-BY-SA",
    "individual_contents": "DbCL-1.0",
}

_BARCODE_RE = re.compile(r"[0-9]{8,14}\Z")
_SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
_UTC_RE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
_SENSITIVE_KEY_RE = re.compile(
    r"(?:password|passwd|secret|api[_-]?key|access[_-]?token|authorization|contributor|last[_-]?editor|user[_-]?id)",
    re.IGNORECASE,
)
_SENSITIVE_VALUE_RE = re.compile(
    r"(?:sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|bearer\s+[A-Za-z0-9._~+/-]{12,})",
    re.IGNORECASE,
)
_NUTRIMENT_SOURCE_KEYS = {
    "carbohydrates_100g": "carbohydrates_100g",
    "energy_kcal_100g": "energy-kcal_100g",
    "fat_100g": "fat_100g",
    "fiber_100g": "fiber_100g",
    "proteins_100g": "proteins_100g",
    "salt_100g": "salt_100g",
    "saturated_fat_100g": "saturated-fat_100g",
    "sugars_100g": "sugars_100g",
}


def canonical_json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _fail(message: str) -> None:
    raise DataValidationError(message)


def _is_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def _https_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    return (
        parsed.scheme == "https"
        and bool(parsed.netloc)
        and not parsed.username
        and not parsed.password
    )


def _normalized_tags(value: object, field: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        _fail(f"{field} must be an array of strings")
    return sorted({item.strip().lower() for item in value if item.strip()})


def _optional_number(value: object, field: str) -> int | float | None:
    if value is None:
        return None
    if not _is_number(value):
        _fail(f"{field} must be a finite non-negative number or null")
    return value


def normalize_product(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize one API product; reject records missing required source facts."""

    if not isinstance(raw, Mapping):
        _fail("API product must be an object")
    code = raw.get("code")
    if not isinstance(code, str) or not _BARCODE_RE.fullmatch(code):
        _fail("code must contain 8-14 ASCII digits")
    product_name = raw.get("product_name")
    if not isinstance(product_name, str) or not product_name.strip():
        _fail(f"{code}: product_name must be non-empty")
    lang = raw.get("lang")
    if not isinstance(lang, str) or not re.fullmatch(r"[a-z]{2}", lang.strip().lower()):
        _fail(f"{code}: lang must be a two-letter language code")

    optional_tag_fields = {"additives_tags", "allergens_tags", "labels_tags"}
    tags = {
        field: _normalized_tags(
            raw.get(field, [] if field in optional_tag_fields else None), field
        )
        for field in TAG_FIELDS
    }
    for field in ("brands_tags", "categories_tags", "ingredients_tags"):
        if not tags[field]:
            _fail(f"{code}: {field} must not be empty")

    source_nutriments = raw.get("nutriments")
    if not isinstance(source_nutriments, Mapping):
        _fail(f"{code}: nutriments must be an object")
    nutriments = {
        target: _optional_number(source_nutriments.get(source), f"nutriments.{source}")
        for target, source in _NUTRIMENT_SOURCE_KEYS.items()
    }

    grade = raw.get("nutriscore_grade")
    grade = grade.strip().lower() if isinstance(grade, str) else None
    if grade not in {"a", "b", "c", "d", "e"}:
        grade = None

    nova_group = raw.get("nova_group")
    if (
        isinstance(nova_group, bool)
        or not isinstance(nova_group, int)
        or nova_group not in {1, 2, 3, 4}
    ):
        nova_group = None

    image_url = raw.get("image_front_url")
    image_url = image_url.strip() if isinstance(image_url, str) else None
    if not _https_url(image_url):
        image_url = None

    modified = raw.get("last_modified_t")
    if isinstance(modified, bool) or not isinstance(modified, int) or modified <= 0:
        _fail(f"{code}: last_modified_t must be a positive integer")

    return {
        **tags,
        "code": code,
        "image_front_url": image_url,
        "lang": lang.strip().lower(),
        "last_modified_t": modified,
        "nova_group": nova_group,
        "nutriments": nutriments,
        "nutriscore_grade": grade,
        "product_name": product_name.strip(),
        "source_url": f"https://world.openfoodfacts.org/product/{code}",
    }


def _scan_sensitive(value: object, path: str = "$") -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if _SENSITIVE_KEY_RE.search(str(key)):
                _fail(f"credential-like key at {path}.{key}")
            _scan_sensitive(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _scan_sensitive(child, f"{path}[{index}]")
    elif isinstance(value, str) and _SENSITIVE_VALUE_RE.search(value):
        _fail(f"credential-like value at {path}")


def _validate_product(product: object, index: int) -> dict[str, Any]:
    if not isinstance(product, dict):
        _fail(f"products[{index}] must be an object")
    if set(product) != PRODUCT_KEYS:
        missing = sorted(PRODUCT_KEYS - set(product))
        unknown = sorted(set(product) - PRODUCT_KEYS)
        _fail(f"products[{index}] key mismatch; missing={missing}, unknown={unknown}")
    code = product["code"]
    if not isinstance(code, str) or not _BARCODE_RE.fullmatch(code):
        _fail(f"products[{index}].code is invalid")
    if (
        not isinstance(product["product_name"], str)
        or not product["product_name"].strip()
        or product["product_name"] != product["product_name"].strip()
    ):
        _fail(f"{code}: product_name is not canonical")
    if not isinstance(product["lang"], str) or not re.fullmatch(
        r"[a-z]{2}", product["lang"]
    ):
        _fail(f"{code}: lang is invalid")
    for field in TAG_FIELDS:
        tags = product[field]
        if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
            _fail(f"{code}: {field} must be a string array")
        if tags != sorted(set(tags)) or any(
            not tag or tag != tag.strip().lower() for tag in tags
        ):
            _fail(f"{code}: {field} is not canonical")
    for field in ("brands_tags", "categories_tags", "ingredients_tags"):
        if not product[field]:
            _fail(f"{code}: {field} must not be empty")
    if product["nutriscore_grade"] not in {None, "a", "b", "c", "d", "e"}:
        _fail(f"{code}: nutriscore_grade is invalid")
    if product["nova_group"] not in {None, 1, 2, 3, 4} or isinstance(
        product["nova_group"], bool
    ):
        _fail(f"{code}: nova_group is invalid")
    nutriments = product["nutriments"]
    if not isinstance(nutriments, dict) or set(nutriments) != set(NUTRIMENT_KEYS):
        _fail(f"{code}: nutriment keys do not match the contract")
    for field, value in nutriments.items():
        if value is not None and not _is_number(value):
            _fail(f"{code}: nutriments.{field} is invalid")
    if product["image_front_url"] is not None and not _https_url(
        product["image_front_url"]
    ):
        _fail(f"{code}: image_front_url is invalid")
    if product["source_url"] != f"https://world.openfoodfacts.org/product/{code}":
        _fail(f"{code}: source_url is invalid")
    if (
        isinstance(product["last_modified_t"], bool)
        or not isinstance(product["last_modified_t"], int)
        or product["last_modified_t"] <= 0
    ):
        _fail(f"{code}: last_modified_t is invalid")
    return product


def _validate_selection_coverage(products: Sequence[Mapping[str, Any]]) -> None:
    palm = [p for p in products if "en:palm-oil" in p["ingredients_tags"]]
    no_palm = [p for p in products if "en:palm-oil" not in p["ingredients_tags"]]
    if not palm:
        _fail("selection must include at least one declared palm-oil product")
    if len(no_palm) < 10:
        _fail("selection must include at least ten no-declared-palm-oil candidates")
    if not any(p["allergens_tags"] for p in products):
        _fail("selection must include a declared allergen fact")

    qualifying_brands: Counter[str] = Counter()
    for product in no_palm:
        if product["nutriscore_grade"] in {"a", "b"}:
            qualifying_brands.update(product["brands_tags"])
    if sum(count >= 2 for count in qualifying_brands.values()) < 2:
        _fail(
            "selection must include two brands with at least two Nutri-Score A/B products without a declared palm-oil marker"
        )

    spread_anchor = any(
        "en:hazelnut" in p["ingredients_tags"]
        and any("spread" in category for category in p["categories_tags"])
        and any(
            marker in tag
            for tag in (*p["ingredients_tags"], *p["categories_tags"])
            for marker in ("chocolate", "cocoa")
        )
        for p in products
    )
    if not spread_anchor:
        _fail("selection must include a structured chocolate/hazelnut spread anchor")
    breakfast_no_palm = [
        p
        for p in no_palm
        if any(
            any(word in category for word in ("breakfast", "cereal", "spread"))
            for category in p["categories_tags"]
        )
    ]
    if len(breakfast_no_palm) < 5:
        _fail("selection must include five no-declared-palm-oil breakfast candidates")


def validate_products(products: object) -> list[dict[str, Any]]:
    if not isinstance(products, list):
        _fail("products.json root must be an array")
    if not 100 <= len(products) <= 200:
        _fail("fixture must contain 100-200 products")
    validated = [
        _validate_product(product, index) for index, product in enumerate(products)
    ]
    codes = [product["code"] for product in validated]
    if codes != sorted(codes):
        _fail("products must be sorted by code")
    if len(codes) != len(set(codes)):
        _fail("product codes must be unique")
    _scan_sensitive(validated)
    _validate_selection_coverage(validated)
    return validated


def calculate_validation_counts(
    products: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    entities = {
        "additives": {tag for p in products for tag in p["additives_tags"]},
        "allergens": {tag for p in products for tag in p["allergens_tags"]},
        "brands": {tag for p in products for tag in p["brands_tags"]},
        "categories": {tag for p in products for tag in p["categories_tags"]},
        "ingredients": {tag for p in products for tag in p["ingredients_tags"]},
        "labels": {tag for p in products for tag in p["labels_tags"]},
    }
    fact_candidates = sum(
        1
        + sum(len(p[field]) for field in TAG_FIELDS)
        + (p["nutriscore_grade"] is not None)
        + sum(value is not None for value in p["nutriments"].values())
        for p in products
    )
    return {
        "additives": len(entities["additives"]),
        "agents": 1 if products else 0,
        "allergens": len(entities["allergens"]),
        "brands": len(entities["brands"]),
        "categories": len(entities["categories"]),
        "fact_candidates": fact_candidates,
        "ingredients": len(entities["ingredients"]),
        "labels": len(entities["labels"]),
        "products": len(products),
        "sources": len(products),
    }


def calculate_nullable_coverage(
    products: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    result = {
        "image_front_url": sum(p["image_front_url"] is not None for p in products),
        "nova_group": sum(p["nova_group"] is not None for p in products),
        "nutriscore_grade": sum(p["nutriscore_grade"] is not None for p in products),
    }
    result.update(
        {
            f"nutriments.{key}": sum(p["nutriments"][key] is not None for p in products)
            for key in NUTRIMENT_KEYS
        }
    )
    return dict(sorted(result.items()))


def build_manifest(
    products_bytes: bytes,
    products: Sequence[Mapping[str, Any]],
    *,
    captured_at: str,
    input_count: int,
    rejection_counts: Mapping[str, int],
    queries: Sequence[Mapping[str, object]],
    command: str,
    user_agent: str,
) -> dict[str, Any]:
    fixture_hash = sha256_bytes(products_bytes)
    accepted = len(products)
    date = captured_at[:10].replace("-", "")
    return {
        "captured_at": captured_at,
        "fixture": {
            "bytes": len(products_bytes),
            "path": "data/fixtures/products.json",
            "record_count": accepted,
            "sha256": fixture_hash,
        },
        "generator": {"command": command, "contract_version": "1.0"},
        "license": dict(LICENSE),
        "selection": {
            "accepted_count": accepted,
            "criteria": "Curated structured records covering CQ1-CQ3; not statistically representative.",
            "input_count": input_count,
            "queries": list(queries),
            "rejected_count": input_count - accepted,
            "rejection_counts": dict(sorted(rejection_counts.items())),
        },
        "source": {
            "api_version": "v3",
            "fields": list(UPSTREAM_FIELDS),
            "name": "Open Food Facts",
            "request_url_template": "https://world.openfoodfacts.org/api/v3/product/{code}",
            "user_agent": user_agent,
        },
        "snapshot_id": f"off-{date}-{fixture_hash[:12]}",
        "validation_counts": calculate_validation_counts(products),
    }


def _required_object(
    value: object, keys: set[str] | frozenset[str], path: str, *, exact: bool = True
) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{path} must be an object")
    missing = keys - set(value)
    unknown = set(value) - keys if exact else set()
    if missing or unknown:
        _fail(
            f"{path} key mismatch; missing={sorted(missing)}, unknown={sorted(unknown)}"
        )
    return value


def _validate_captured_at(value: object) -> str:
    if not isinstance(value, str) or not _UTC_RE.fullmatch(value):
        _fail("manifest.captured_at must be UTC to whole seconds")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError as error:
        raise DataValidationError("manifest.captured_at is not a valid date") from error
    if parsed.year < 2020:
        _fail("manifest.captured_at is implausible")
    return value


def validate_manifest(
    manifest: object, products_bytes: bytes, products: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    manifest = _required_object(manifest, MANIFEST_KEYS, "manifest")
    _scan_sensitive(manifest)
    captured_at = _validate_captured_at(manifest["captured_at"])

    fixture = _required_object(
        manifest["fixture"],
        {"bytes", "path", "record_count", "sha256"},
        "manifest.fixture",
    )
    actual_hash = sha256_bytes(products_bytes)
    if fixture["path"] != "data/fixtures/products.json":
        _fail("manifest.fixture.path is invalid")
    if fixture["bytes"] != len(products_bytes) or isinstance(fixture["bytes"], bool):
        _fail("manifest fixture byte size mismatch")
    if fixture["record_count"] != len(products) or isinstance(
        fixture["record_count"], bool
    ):
        _fail("manifest fixture record count mismatch")
    if (
        not isinstance(fixture["sha256"], str)
        or not _SHA_RE.fullmatch(fixture["sha256"])
        or fixture["sha256"] != actual_hash
    ):
        _fail("manifest fixture SHA-256 mismatch")

    generator = _required_object(
        manifest["generator"], {"command", "contract_version"}, "manifest.generator"
    )
    if (
        not isinstance(generator["command"], str)
        or not generator["command"]
        or generator["contract_version"] != "1.0"
    ):
        _fail("manifest generator metadata is invalid")
    if manifest["license"] != LICENSE:
        _fail("manifest license metadata is invalid")

    selection = _required_object(
        manifest["selection"],
        {
            "accepted_count",
            "criteria",
            "input_count",
            "queries",
            "rejected_count",
            "rejection_counts",
        },
        "manifest.selection",
    )
    for key in ("accepted_count", "input_count", "rejected_count"):
        if (
            isinstance(selection[key], bool)
            or not isinstance(selection[key], int)
            or selection[key] < 0
        ):
            _fail(f"manifest.selection.{key} is invalid")
    if (
        selection["accepted_count"] != len(products)
        or selection["input_count"]
        != selection["accepted_count"] + selection["rejected_count"]
    ):
        _fail("manifest selection arithmetic mismatch")
    if not isinstance(selection["criteria"], str) or not selection["criteria"]:
        _fail("manifest selection criteria is invalid")
    if not isinstance(selection["queries"], list) or not selection["queries"]:
        _fail("manifest selection query audit is missing")
    rejection_counts = selection["rejection_counts"]
    if not isinstance(rejection_counts, dict) or any(
        not isinstance(key, str)
        or isinstance(value, bool)
        or not isinstance(value, int)
        or value < 0
        for key, value in rejection_counts.items()
    ):
        _fail("manifest rejection counts are invalid")
    if sum(rejection_counts.values()) != selection["rejected_count"]:
        _fail("manifest rejection reason count mismatch")

    source = _required_object(
        manifest["source"],
        {"api_version", "fields", "name", "request_url_template", "user_agent"},
        "manifest.source",
    )
    if source["api_version"] != "v3" or source["name"] != "Open Food Facts":
        _fail("manifest source identity is invalid")
    if source["fields"] != list(UPSTREAM_FIELDS):
        _fail("manifest source field list is incomplete or unsorted")
    if (
        source["request_url_template"]
        != "https://world.openfoodfacts.org/api/v3/product/{code}"
    ):
        _fail("manifest request URL template is invalid")
    if not isinstance(source["user_agent"], str) or not re.fullmatch(
        r"[^/\s]+/[^\s]+ \(https://[^)]+\)", source["user_agent"]
    ):
        _fail("manifest source User-Agent is not descriptive")

    expected_snapshot = f"off-{captured_at[:10].replace('-', '')}-{actual_hash[:12]}"
    if manifest["snapshot_id"] != expected_snapshot:
        _fail("manifest snapshot_id mismatch")
    expected_counts = calculate_validation_counts(products)
    if manifest["validation_counts"] != expected_counts:
        _fail("manifest validation counts mismatch")
    return manifest


def load_fixture_bundle(
    fixtures_dir: str | Path = Path("data/fixtures"),
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load and fully validate the committed products and manifest offline."""

    directory = Path(fixtures_dir)
    products_path = directory / "products.json"
    manifest_path = directory / "manifest.json"
    try:
        products_bytes = products_path.read_bytes()
        manifest_bytes = manifest_path.read_bytes()
    except OSError as error:
        raise DataValidationError(
            f"cannot read fixture bundle: {error.filename}"
        ) from error
    try:
        products = json.loads(products_bytes)
        manifest = json.loads(manifest_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DataValidationError(f"fixture JSON is invalid: {error}") from error
    if products_bytes != canonical_json_bytes(products):
        _fail("products.json serialization is not canonical")
    if manifest_bytes != canonical_json_bytes(manifest):
        _fail("manifest.json serialization is not canonical")
    validated_products = validate_products(products)
    validated_manifest = validate_manifest(manifest, products_bytes, validated_products)
    return validated_products, validated_manifest
