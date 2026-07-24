#!/usr/bin/env python3
"""Refresh the optional, reviewed Wikibooks Cookbook snapshot.

The live demo never calls Wikibooks. This script is the explicit maintainer
workflow that pins source revisions and writes canonical local artifacts.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


API_URL = "https://en.wikibooks.org/w/api.php"
SOURCE_URL = "https://en.wikibooks.org/wiki/Cookbook"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/deed.en"
EXTRACTOR_VERSION = 4
DEFAULT_USER_AGENT = (
    "FoodGraphCourseDemo/0.1 "
    "(educational local snapshot; "
    "https://github.com/teopaleface/foodgraph-kg-assistant)"
)
INGREDIENT_HEADING = re.compile(
    r"(?ims)^==+\s*(?:ingredients?|ingredient list)\s*==+\s*(.*?)(?=^==+[^=]|\Z)"
)
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
HTML_TAG = re.compile(r"<[^>]+>")
COMMENT = re.compile(r"<!--.*?-->", re.S)
QUANTITY_PREFIX = re.compile(
    r"^\s*(?:[\d¼½¾⅓⅔⅛⅜⅝⅞.,/–—+-]+\s*)+"
    r"(?:(?:cups?|tablespoons?|teaspoons?|pounds?|ounces?|grams?|kilograms?|"
    r"milliliters?|liters?|cloves?|cans?|packages?|pinches?|slices?|pieces?)\b\.?\s*)*",
    re.I,
)
NON_INGREDIENT_LINKS = {
    "baking",
    "beat",
    "boiling",
    "centimetre (cm)",
    "chiffonade",
    "chop",
    "chopping",
    "cookbook",
    "cube",
    "cup",
    "deep fat frying",
    "dice",
    "each",
    "frying",
    "g",
    "garnish",
    "gram",
    "grater",
    "grating",
    "inch",
    "julienne",
    "kilogram",
    "knife skills",
    "liter",
    "milliliter",
    "mince",
    "mincing",
    "mixing",
    "ml",
    "ounce",
    "pinch",
    "pound",
    "puréeing",
    "roasting",
    "sifting",
    "slicing",
    "soaking beans",
    "tablespoon",
    "tbsp",
    "teaspoon",
}
DIET_RULES = {
    "vegan": ("vegan recipes",),
    "vegetarian": ("vegetarian recipes",),
    "gluten-free": ("gluten-free recipes", "gluten free recipes"),
    "halal": ("halal recipes",),
    "kosher": ("kosher recipes",),
    "low-carbohydrate": ("low-carbohydrate recipes", "low carb recipes"),
    "low-gi": ("low-gi recipes",),
    "high-protein": ("high-protein recipes", "high protein recipes"),
    "raw-food": ("raw food recipes",),
}


def canonical_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode()


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def api_get(params: dict[str, str], *, user_agent: str) -> dict[str, Any]:
    query = {
        "format": "json",
        "formatversion": "2",
        "maxlag": "5",
        **params,
    }
    request = urllib.request.Request(
        API_URL + "?" + urllib.parse.urlencode(query),
        headers={"User-Agent": user_agent, "Accept": "application/json"},
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.load(response)
            if "error" in payload:
                if payload["error"].get("code") == "maxlag" and attempt < 4:
                    time.sleep(2**attempt)
                    continue
                raise RuntimeError(f"Wikibooks API error: {payload['error'].get('code')}")
            return payload
        except urllib.error.HTTPError as error:
            if error.code not in {429, 503} or attempt == 4:
                raise
            retry_after = int(error.headers.get("Retry-After", "0") or 0)
            time.sleep(max(retry_after, 2**attempt))
    raise RuntimeError("Wikibooks API retry budget exhausted")


def category_members(*, user_agent: str) -> list[dict[str, Any]]:
    members: list[dict[str, Any]] = []
    continuation: dict[str, str] = {}
    while True:
        payload = api_get(
            {
                "action": "query",
                "list": "categorymembers",
                "cmtitle": "Category:Recipes",
                "cmnamespace": "102",
                "cmtype": "page",
                "cmprop": "ids|title|type",
                "cmlimit": "max",
                **continuation,
            },
            user_agent=user_agent,
        )
        members.extend(payload["query"]["categorymembers"])
        if "continue" not in payload:
            return sorted(
                (
                    member
                    for member in members
                    if str(member.get("title", "")).startswith("Cookbook:")
                ),
                key=lambda member: (str(member["title"]).casefold(), int(member["pageid"])),
            )
        continuation = {
            key: str(value) for key, value in payload["continue"].items()
        }


def evenly_spaced(items: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    if count >= len(items):
        return items
    if count <= 1:
        return items[:count]
    indexes = {round(index * (len(items) - 1) / (count - 1)) for index in range(count)}
    return [items[index] for index in sorted(indexes)]


def clean_markup(value: str) -> str:
    value = COMMENT.sub(" ", value)
    while TEMPLATE.search(value):
        value = TEMPLATE.sub(" ", value)
    value = WIKILINK.sub(lambda match: match.group(2) or match.group(1).split(":", 1)[-1], value)
    value = HTML_TAG.sub(" ", value)
    value = re.sub(r"'{2,}", "", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip(" \t\r\n*#;:,")


def ingredient_name(line: str) -> str | None:
    candidates: list[str] = []
    for target, label in WIKILINK.findall(line):
        canonical = clean_markup(target.split(":", 1)[-1]).casefold()
        name = clean_markup(label or canonical).casefold()
        if canonical not in NON_INGREDIENT_LINKS and name:
            candidates.append(name)
    if candidates:
        return candidates[-1][:160]
    cleaned = clean_markup(line)
    cleaned = QUANTITY_PREFIX.sub("", cleaned)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.split(
        r"\b(?:to taste|for garnish|as needed|optional)\b",
        cleaned,
        maxsplit=1,
        flags=re.I,
    )[0]
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;:-").casefold()
    return cleaned[:160] if 2 <= len(cleaned) <= 160 else None


def extract_recipe(page: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    revisions = page.get("revisions") or []
    if not revisions:
        return None, "missing_revision"
    revision = revisions[0]
    slot = (revision.get("slots") or {}).get("main") or {}
    wikitext = str(slot.get("content") or "")
    section = INGREDIENT_HEADING.search(wikitext)
    if section is None:
        return None, "missing_ingredients_section"
    raw_lines = [
        line.strip()
        for line in section.group(1).splitlines()
        if line.lstrip().startswith(("*", "#"))
    ]
    ingredients: list[str] = []
    seen: set[str] = set()
    for line in raw_lines:
        name = ingredient_name(line)
        if name and name not in seen:
            seen.add(name)
            ingredients.append(name)
    if len(ingredients) < 2:
        return None, "fewer_than_two_ingredients"
    categories = sorted(
        {
            str(item.get("title") or "").removeprefix("Category:")
            for item in page.get("categories") or []
            if item.get("title")
        },
        key=str.casefold,
    )
    category_text = " | ".join(categories).casefold()
    diets = sorted(
        diet
        for diet, needles in DIET_RULES.items()
        if any(needle in category_text for needle in needles)
    )
    intro = wikitext[: section.start()]
    summary = next(
        (
            clean_markup(paragraph)
            for paragraph in re.split(r"\n\s*\n", intro)
            if clean_markup(paragraph)
            and not clean_markup(paragraph).startswith(("__NOTOC__", "=="))
        ),
        "",
    )[:1_000]
    if summary.casefold().startswith(("|", "thumb|", "file:", "image:")):
        summary = ""
    page_id = int(page["pageid"])
    revision_id = int(revision["revid"])
    title = str(page["title"]).removeprefix("Cookbook:")
    source_url = str(
        page.get("canonicalurl")
        or f"https://en.wikibooks.org/wiki/{urllib.parse.quote(str(page['title']).replace(' ', '_'))}"
    )
    return {
        "categories": categories,
        "diet_tags": [{"basis": "source-category", "tag": diet} for diet in diets],
        "ingredients": ingredients,
        "language": "en",
        "page_id": page_id,
        "raw_ingredient_lines": raw_lines,
        "raw_wikitext": wikitext,
        "revision_id": revision_id,
        "revision_sha1": str(revision.get("sha1") or ""),
        "revision_timestamp": str(revision.get("timestamp") or ""),
        "revision_url": f"https://en.wikibooks.org/w/index.php?oldid={revision_id}",
        "summary": summary,
        "title": title,
        "url": source_url,
    }, None


def reparse_existing_snapshot(output_directory: Path) -> dict[str, Any]:
    """Rebuild normalized ingredient names from the committed raw source lines."""

    export_path = output_directory / "wikibooks-recipes.json"
    manifest_path = output_directory / "manifest.json"
    export = json.loads(export_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for recipe in export["recipes"]:
        ingredients: list[str] = []
        seen: set[str] = set()
        for line in recipe["raw_ingredient_lines"]:
            name = ingredient_name(line)
            if name and name not in seen:
                seen.add(name)
                ingredients.append(name)
        if len(ingredients) < 2:
            raise RuntimeError(
                f"recipe {recipe.get('page_id')} has fewer than two ingredients after reparsing"
            )
        recipe["ingredients"] = ingredients
    export["source"]["extractor_version"] = EXTRACTOR_VERSION
    export_bytes = canonical_bytes(export)
    manifest["artifact"].update(
        {
            "byte_count": len(export_bytes),
            "recipe_count": len(export["recipes"]),
            "sha256": hashlib.sha256(export_bytes).hexdigest(),
        }
    )
    manifest["extractor_version"] = EXTRACTOR_VERSION
    export_path.write_bytes(export_bytes)
    manifest_path.write_bytes(canonical_bytes(manifest))
    return manifest


def fetch_pages(
    members: list[dict[str, Any]], *, user_agent: str
) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    for start in range(0, len(members), 40):
        page_ids = "|".join(str(item["pageid"]) for item in members[start : start + 40])
        payload = api_get(
            {
                "action": "query",
                "pageids": page_ids,
                "prop": "info|revisions|categories",
                "inprop": "url",
                "rvslots": "main",
                "rvprop": "ids|timestamp|sha1|contentmodel|content",
                "cllimit": "max",
            },
            user_agent=user_agent,
        )
        pages.extend(payload["query"]["pages"])
    return sorted(pages, key=lambda page: str(page["title"]).casefold())


def site_rights(*, user_agent: str) -> dict[str, str]:
    payload = api_get(
        {
            "action": "query",
            "meta": "siteinfo",
            "siprop": "general|rightsinfo",
        },
        user_agent=user_agent,
    )
    rights = payload["query"]["rightsinfo"]
    return {
        "license": str(rights.get("text") or "Creative Commons Attribution-ShareAlike 4.0"),
        "license_url": str(rights.get("url") or LICENSE_URL),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=320)
    parser.add_argument("--candidates", type=int, default=560)
    parser.add_argument(
        "--output-directory",
        type=Path,
        default=Path("data/recipe_network"),
    )
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    parser.add_argument(
        "--reparse-existing",
        action="store_true",
        help="rebuild normalized names from the committed raw lines without network access",
    )
    args = parser.parse_args()
    if not 200 <= args.count <= 1_000:
        parser.error("--count must be between 200 and 1000")
    if args.candidates < args.count:
        parser.error("--candidates must be at least --count")
    if args.reparse_existing:
        manifest = reparse_existing_snapshot(args.output_directory)
        print(
            "Wikibooks snapshot reparsed offline: "
            f"recipes={manifest['artifact']['recipe_count']} "
            f"sha256={manifest['artifact']['sha256']}"
        )
        return 0

    retrieved_at = utc_now()
    members = category_members(user_agent=args.user_agent)
    candidates = evenly_spaced(members, min(args.candidates, len(members)))
    pages = fetch_pages(candidates, user_agent=args.user_agent)
    recipes: list[dict[str, Any]] = []
    rejected: dict[str, int] = {}
    for page in pages:
        recipe, reason = extract_recipe(page)
        if recipe is None:
            rejected[reason or "unknown"] = rejected.get(reason or "unknown", 0) + 1
            continue
        recipes.append(recipe)
        if len(recipes) == args.count:
            break
    if len(recipes) < args.count:
        raise RuntimeError(
            f"only {len(recipes)} valid recipes were extracted from "
            f"{len(candidates)} candidates"
        )

    rights = site_rights(user_agent=args.user_agent)
    export = {
        "recipes": recipes,
        "source": {
            "api_url": API_URL,
            "attribution": (
                "Wikibooks contributors; each recipe retains its page and "
                "immutable revision URL. Ingredient names and summaries were normalized."
            ),
            "category": "Category:Recipes",
            "extractor_version": EXTRACTOR_VERSION,
            "id": "wikibooks-cookbook-en",
            "language": "en",
            "license": rights["license"],
            "license_url": rights["license_url"],
            "name": "English Wikibooks Cookbook",
            "retrieved_at": retrieved_at,
            "url": SOURCE_URL,
        },
    }
    export_bytes = canonical_bytes(export)
    manifest = {
        "artifact": {
            "byte_count": len(export_bytes),
            "path": "data/recipe_network/wikibooks-recipes.json",
            "recipe_count": len(recipes),
            "sha256": hashlib.sha256(export_bytes).hexdigest(),
        },
        "candidate_count": len(candidates),
        "extractor_version": EXTRACTOR_VERSION,
        "rejected": dict(sorted(rejected.items())),
        "retrieved_at": retrieved_at,
        "source_member_count": len(members),
    }
    args.output_directory.mkdir(parents=True, exist_ok=True)
    (args.output_directory / "wikibooks-recipes.json").write_bytes(export_bytes)
    (args.output_directory / "manifest.json").write_bytes(canonical_bytes(manifest))
    print(
        "Wikibooks snapshot refreshed: "
        f"recipes={len(recipes)} members={len(members)} "
        f"sha256={manifest['artifact']['sha256']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
