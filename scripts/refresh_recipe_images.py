#!/usr/bin/env python3
"""Cache source-declared Wikibooks recipe images for the offline UI."""

from __future__ import annotations

import argparse
import html
import json
import mimetypes
import re
import time
import urllib.parse
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


API_URL = "https://en.wikibooks.org/w/api.php"
USER_AGENT = (
    "FoodGraphCourseDemo/0.1 "
    "(educational local snapshot; "
    "https://github.com/teopaleface/foodgraph-kg-assistant)"
)
FILE_LINK = re.compile(r"\[\[(?:File|Image):([^]|\n]+)", re.I)
IMAGE_FIELD = re.compile(
    r"(?im)^\s*\|\s*(?:image|image1|photo)\s*=\s*"
    r"(?:\[\[(?:File|Image):)?([^]|\n}]+)"
)
HTML_TAG = re.compile(r"<[^>]+>")
REQUEST_INTERVAL_SECONDS = 0.75
MAX_RETRIES = 5


def open_request(request: urllib.request.Request):
    for attempt in range(MAX_RETRIES):
        try:
            return urllib.request.urlopen(request, timeout=60)
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == MAX_RETRIES - 1:
                raise
            retry_after = error.headers.get("Retry-After")
            delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
            time.sleep(max(REQUEST_INTERVAL_SECONDS, delay))
    raise RuntimeError("request retry loop ended unexpectedly")


def api_get(params: dict[str, str]) -> dict[str, Any]:
    query = urllib.parse.urlencode(
        {"format": "json", "formatversion": "2", **params}
    )
    request = urllib.request.Request(
        f"{API_URL}?{query}",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with open_request(request) as response:
        return json.load(response)


def image_name(wikitext: str) -> str | None:
    match = FILE_LINK.search(wikitext) or IMAGE_FIELD.search(wikitext)
    if not match:
        return None
    return html.unescape(match.group(1)).strip().removeprefix("File:")[:240]


def plain(value: str | None) -> str:
    return re.sub(
        r"\s+",
        " ",
        html.unescape(HTML_TAG.sub(" ", value or "")),
    ).strip()


def extension(content_type: str, source_url: str) -> str:
    media_type = content_type.split(";", 1)[0].lower()
    known = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
    if media_type in known:
        return known[media_type]
    guessed = mimetypes.guess_extension(media_type)
    if guessed:
        return guessed
    return Path(urllib.parse.urlparse(source_url).path).suffix.lower() or ".jpg"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=Path("data/recipe_network/wikibooks-recipes.json"),
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/recipe_network/recipe-images.json"),
    )
    parser.add_argument(
        "--output-directory",
        type=Path,
        default=Path("frontend/public/recipe-images"),
    )
    args = parser.parse_args()

    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    requested: dict[str, list[dict[str, Any]]] = {}
    for recipe in snapshot["recipes"]:
        name = image_name(str(recipe.get("raw_wikitext") or ""))
        if name:
            requested.setdefault(name.casefold(), []).append(
                {"page_id": int(recipe["page_id"]), "file_name": name}
            )

    image_info: dict[str, dict[str, Any]] = {}
    file_names = sorted(
        {rows[0]["file_name"] for rows in requested.values()},
        key=str.casefold,
    )
    for start in range(0, len(file_names), 40):
        if start:
            time.sleep(REQUEST_INTERVAL_SECONDS)
        titles = "|".join(f"File:{name}" for name in file_names[start : start + 40])
        payload = api_get(
            {
                "action": "query",
                "titles": titles,
                "prop": "imageinfo",
                "iiprop": "url|mime|extmetadata",
                "iiurlwidth": "640",
            }
        )
        for page in payload.get("query", {}).get("pages", []):
            info = (page.get("imageinfo") or [None])[0]
            if info and info.get("thumburl"):
                title = str(page.get("title") or "").removeprefix("File:")
                image_info[title.casefold()] = info

    args.output_directory.mkdir(parents=True, exist_ok=True)
    images = []
    for key, recipes in sorted(requested.items()):
        info = image_info.get(key)
        if not info:
            continue
        request = urllib.request.Request(
            str(info["thumburl"]),
            headers={"User-Agent": USER_AGENT, "Accept": "image/*"},
        )
        time.sleep(REQUEST_INTERVAL_SECONDS)
        with open_request(request) as response:
            payload = response.read(5_000_001)
            if len(payload) > 5_000_000:
                raise RuntimeError(f"recipe image exceeds 5 MB: {key}")
            suffix = extension(response.headers.get("Content-Type", ""), str(info["thumburl"]))
        metadata = info.get("extmetadata") or {}
        for recipe in recipes:
            file_path = args.output_directory / f"{recipe['page_id']}{suffix}"
            file_path.write_bytes(payload)
            images.append(
                {
                    "page_id": recipe["page_id"],
                    "path": f"/recipe-images/{file_path.name}",
                    "file_name": recipe["file_name"],
                    "source_url": str(info.get("descriptionurl") or info.get("url") or ""),
                    "author": plain((metadata.get("Artist") or {}).get("value")),
                    "license": plain(
                        (metadata.get("LicenseShortName") or {}).get("value")
                    ),
                }
            )

    manifest = {
        "retrieved_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace(
            "+00:00", "Z"
        ),
        "source": "Wikibooks/Wikimedia source-declared recipe images",
        "images": sorted(images, key=lambda row: int(row["page_id"])),
    }
    args.manifest.write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
    )
    print(f"Cached {len(images)} source recipe images.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
