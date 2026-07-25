#!/usr/bin/env python3
"""Capture a reproducible USDA generic-pantry snapshot for Wikibooks ingredients.

The API key is read only from USDA_FDC_API_KEY; it is never written to output.
"""
from __future__ import annotations

import argparse, hashlib, json, os, re, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
NUTRIENTS = {
    "energy_kcal_100g": ("Energy", "KCAL"), "proteins_g": ("Protein", "G"),
    "carbohydrates_g": ("Carbohydrate, by difference", "G"), "sugars_g": ("Sugars, Total", "G"),
    "fat_g": ("Total lipid (fat)", "G"), "saturated_fat_g": ("Fatty acids, total saturated", "G"),
    "fiber_g": ("Fiber, total dietary", "G"), "salt_g": ("Sodium, Na", "MG"),
}
_NON_GENERIC_FOOD_TOKENS = {"back", "feet", "gizzards", "rings", "roll", "skin", "spread", "tail", "wings"}

def request(path: str, body: dict) -> dict:
    key = os.environ.get("USDA_FDC_API_KEY")
    if not key: raise RuntimeError("USDA_FDC_API_KEY is required")
    raw = json.dumps(body).encode()
    req = Request("https://api.nal.usda.gov/fdc/v1/" + path + "?api_key=" + key,
                  data=raw, headers={"Content-Type":"application/json", "User-Agent":"MealMapper/0.1"}, method="POST")
    with urlopen(req, timeout=3) as response: return json.load(response)

def query_for(ingredient: str) -> str:
    value = ingredient.lower()
    value = re.sub(r"\b(?:a|an|about|additional|few|drops?|cup|cups|tablespoons?|teaspoons?|for|of|to|taste|as|needed|plus|extra|fresh|dried|ground|raw)\b", " ", value)
    value = re.sub(r"\d+(?:[./]\d+)?", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def search_queries(ingredient: str) -> list[str]:
    """Keep the source ingredient intact but try a conservative generic-food query."""
    primary = query_for(ingredient)
    variants = [primary]
    simplified = re.sub(r"\([^)]*\)", " ", primary)
    simplified = re.sub(r"\b(?:or|and)\b.*", "", simplified).strip(" ,;:-")
    if simplified and simplified not in variants:
        variants.append(simplified)
    return variants

def best_food(ingredient: str, foods: list[dict]) -> dict | None:
    def tokens(value: str) -> set[str]:
        raw = set(re.findall(r"[a-z]+", value.lower()))
        return raw | {word[:-1] for word in raw if len(word) > 3 and word.endswith("s")}

    wanted = tokens(query_for(ingredient))
    ranked = []
    for food in foods:
        description = str(food.get("description") or "").lower()
        description_tokens = tokens(description)
        overlap = len(wanted & description_tokens)
        extra = len(description_tokens - wanted)
        first_words = re.findall(r"[a-z]+", description)
        first_token = first_words[0] if first_words else ""
        starts_with_target = first_token in wanted or first_token.rstrip("s") in wanted
        category_matches = bool(wanted & tokens(str(food.get("foodCategory") or "")))
        non_generic_terms = len(description_tokens & _NON_GENERIC_FOOD_TOKENS)
        ranked.append((
            overlap / max(1, len(wanted)),
            int(starts_with_target),
            int(category_matches),
            {"Foundation": 2, "SR Legacy": 1, "Survey (FNDDS)": 0}.get(food.get("dataType"), -1),
            -non_generic_terms,
            -extra,
            food,
        ))
    score, _starts_with_target, _category_matches, _source_priority, _non_generic, _extra, food = max(ranked, default=(0, 0, 0, 0, 0, 0, None), key=lambda item: item[:6])
    # A two-word source term such as "bell pepper" can legitimately map to a
    # USDA generic description containing only its food head ("pepper").
    # Never accept a no-token match; retain the original term and FDC URL for review.
    return food if score >= min(0.6, 1 / max(1, len(wanted))) else None


def row_id(ingredient: str, fdc_id: int) -> str:
    return f"usda:{fdc_id}:{hashlib.sha256(ingredient.encode()).hexdigest()[:12]}"

def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir", type=Path, default=ROOT / "data/usda_pantry"); parser.add_argument("--limit", type=int); parser.add_argument("--start", type=int, default=0); parser.add_argument("--end", type=int); parser.add_argument("--retry-unresolved", action="store_true"); parser.add_argument("--refresh-all", action="store_true"); parser.add_argument("--workers", type=int, default=1); parser.add_argument("--rekey", action="store_true")
    args = parser.parse_args()
    recipes = json.loads((ROOT / "data/recipe_network/wikibooks-recipes.json").read_text())
    ingredients = sorted({item for recipe in recipes["recipes"] for item in recipe["ingredients"]})
    ingredients = ingredients[args.start:args.end]
    if args.limit: ingredients = ingredients[:args.limit]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = args.output_dir / "ingredients.partial.json"
    final = args.output_dir / "ingredients.json"
    try:
        rows = json.loads((checkpoint if checkpoint.exists() else final).read_text())
    except (OSError, json.JSONDecodeError):
        rows = []
    if args.rekey:
        for row in rows:
            if row.get("status") == "resolved":
                row["id"] = row_id(str(row["ingredient"]), int(row["fdc_id"]))
    completed = {
        str(row.get("ingredient"))
        for row in rows
        if isinstance(row, dict) and not args.refresh_all and (not args.retry_unresolved or row.get("status") == "resolved")
    }
    def resolve(ingredient: str) -> dict:
        queries = search_queries(ingredient)
        if not queries:
            return {"id":f"unresolved:{ingredient}","ingredient":ingredient,"status":"unresolved"}
        food = None
        for query in queries:
            try:
                result=request("foods/search", {"query":query,"pageSize":25,"dataType":["Foundation","SR Legacy","Survey (FNDDS)"]})
            except (HTTPError, URLError, TimeoutError):
                continue
            food=best_food(ingredient, result.get("foods") or [])
            if food:
                break
        if not food:
            return {"id":f"unresolved:{ingredient}","ingredient":ingredient,"status":"unresolved"}
        def nutrient_value(name: str, unit: str):
            return next((n.get("value") for n in food.get("foodNutrients", []) if n.get("nutrientName") == name and str(n.get("unitName") or n.get("unit")) .upper() == unit), None)
        nutrition={key: nutrient_value(name, unit) for key,(name,unit) in NUTRIENTS.items()}
        if nutrition["salt_g"] is not None: nutrition["salt_g"] = round(float(nutrition["salt_g"]) * 2.5 / 1000, 6)
        return {"id":row_id(ingredient, int(food['fdcId'])),"ingredient":ingredient,"fdc_id":food["fdcId"],"name":food["description"],"data_type":food.get("dataType"),"source_url":f"https://fdc.nal.usda.gov/fdc-app.html#/food-details/{food['fdcId']}/nutrients","nutriments":nutrition,"status":"resolved"}
    pending = [] if args.rekey else [ingredient for ingredient in ingredients if ingredient not in completed]
    workers = min(8, max(1, args.workers))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index, row in enumerate(pool.map(resolve, pending), 1):
            rows = [existing for existing in rows if str(existing.get("ingredient")) != row["ingredient"]]
            rows.append(row)
            checkpoint.write_text(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
            print(f"{index}/{len(pending)} {row['ingredient']}", flush=True)
            if workers == 1: time.sleep(0.12)
    rows.sort(key=lambda row: row["ingredient"])
    payload=json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True) + "\n"; raw=payload.encode(); sha=hashlib.sha256(raw).hexdigest()
    manifest={"captured_at":datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"),"fixture":{"path":"data/usda_pantry/ingredients.json","record_count":len(rows),"sha256":sha,"bytes":len(raw)},"source":{"name":"USDA FoodData Central","api":"v1","data_types":["Foundation","SR Legacy"],"attribution":"USDA FoodData Central, public-domain data"},"selection":{"wikibooks_ingredient_count":len(ingredients)}}
    manifest["source"]["data_types"] = ["Foundation", "SR Legacy", "Survey (FNDDS)"]
    (args.output_dir/"ingredients.json").write_bytes(raw); (args.output_dir/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n"); checkpoint.unlink(missing_ok=True)
    print(f"wrote {len(rows)} USDA pantry ingredients ({sha[:12]})")
    return 0
if __name__ == "__main__": raise SystemExit(main())
