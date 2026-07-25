"""Validated recipe templates and deterministic product-backed calculations."""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any


class RecipeValidationError(ValueError):
    """Raised when the committed recipe bundle violates its local contract."""


class RecipeIngredientUnavailable(RecipeValidationError):
    """Raised when an explicit ingredient has no reviewed recipe template."""


_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_BARCODE_RE = re.compile(r"[0-9]{8,14}\Z")
_ALLERGEN_RE = re.compile(r"[a-z]{2}:[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_NUTRIENTS = {
    "energy_kcal": "energy_kcal_100g",
    "fat_g": "fat_100g",
    "saturated_fat_g": "saturated_fat_100g",
    "carbohydrates_g": "carbohydrates_100g",
    "sugars_g": "sugars_100g",
    "fiber_g": "fiber_100g",
    "proteins_g": "proteins_100g",
    "salt_g": "salt_100g",
}
RECIPE_DIETS = {
    "balanced",
    "high-protein",
    "high-fibre",
    "low-sugar",
    "plant-based",
    "vegetarian",
    "quick",
}
_DIET_TEMPLATE = {
    "balanced": "tomato-couscous-bowl",
    "high-protein": "warm-couscous-protein-bowl",
    "high-fibre": "warm-couscous-protein-bowl",
    "low-sugar": "tomato-couscous-bowl",
    "plant-based": "tomato-couscous-bowl",
    "vegetarian": "tomato-couscous-bowl",
    "quick": "quick-cocoa-oat-cup",
}
_PROMPT_TEMPLATE_RULES = (
    (
        re.compile(r"\b(?:oat|oats|oatmeal|ovaz|avena)\b"),
        "chocolate-apple-oat-bowl",
    ),
    (
        re.compile(r"\b(?:apple|apples|mar|mere)\b"),
        "chocolate-apple-oat-bowl",
    ),
    (
        re.compile(r"\b(?:couscous|cuscus)\b"),
        "tomato-couscous-bowl",
    ),
    (
        re.compile(r"\b(?:tomato|tomatoes|rosie|rosii)\b"),
        "tomato-couscous-bowl",
    ),
)
_EXPLICIT_INGREDIENT_RE = re.compile(r"\b(?:cu|with|using)\b(?P<value>.+)")
_NON_INGREDIENT_WORDS = {
    "a",
    "an",
    "and",
    "balanced",
    "create",
    "de",
    "din",
    "everyday",
    "faci",
    "fac",
    "fie",
    "foodgraph",
    "from",
    "high",
    "imi",
    "in",
    "ingredient",
    "ingredients",
    "lots",
    "lunch",
    "meal",
    "mapper",
    "my",
    "mult",
    "multa",
    "of",
    "plenty",
    "practical",
    "products",
    "protein",
    "proteina",
    "proteine",
    "recipe",
    "reteta",
    "sa",
    "snapshot",
    "style",
    "the",
    "vreau",
    "your",
}
_RECIPE_KEYS = {
    "base_servings",
    "description",
    "id",
    "ingredient_slots",
    "name",
    "steps",
    "tools",
    "total_time_minutes",
}
_SLOT_KEYS = {"candidate_product_codes", "grams", "id", "name"}
_STEP_KEYS = {
    "duration_minutes",
    "id",
    "instruction",
    "position",
    "slot_ids",
    "tool_ids",
}
_TOOL_KEYS = {"id", "name"}


def _fail(message: str) -> None:
    raise RecipeValidationError(message)


def _normalize_recipe_prompt(value: str) -> str:
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        unicodedata.normalize("NFD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower(),
    ).strip()


def _template_for_prompt(prompt: str, diet: str) -> str:
    normalized = _normalize_recipe_prompt(prompt)
    for pattern, template_id in _PROMPT_TEMPLATE_RULES:
        if pattern.search(normalized):
            return template_id

    explicit = _EXPLICIT_INGREDIENT_RE.search(normalized)
    if explicit:
        requested_words = [
            word
            for word in explicit.group("value").split()
            if word not in _NON_INGREDIENT_WORDS and len(word) > 2
        ]
        if requested_words:
            raise RecipeIngredientUnavailable(
                "no reviewed FoodGraph recipe template contains the requested "
                f"ingredient: {' '.join(requested_words[:4])}"
            )
    return _DIET_TEMPLATE[diet]


def _canonical_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RecipeValidationError(f"cannot read recipe fixture: {path}") from error


def _require_exact_keys(
    value: Mapping[str, Any], expected: set[str], label: str
) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        _fail(f"{label} keys differ: missing={missing}, extra={extra}")


def _positive_number(value: object, label: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        _fail(f"{label} must be a finite positive number")
    return float(value)


def _positive_integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        _fail(f"{label} must be a positive integer")
    return value


def load_recipe_bundle(
    directory: Path,
    *,
    products: Sequence[Mapping[str, Any]],
    product_fixture_sha256: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load and validate recipe templates bound to one product fixture."""

    recipes_path = directory / "recipes.json"
    manifest_path = directory / "manifest.json"
    recipes_raw = _read_json(recipes_path)
    manifest_raw = _read_json(manifest_path)
    if not isinstance(recipes_raw, list) or not recipes_raw:
        _fail("recipes.json must contain a non-empty array")
    if not isinstance(manifest_raw, Mapping):
        _fail("recipe manifest must be an object")
    if manifest_raw.get("schema_version") != 1:
        _fail("unsupported recipe schema version")
    if manifest_raw.get("product_fixture_sha256") != product_fixture_sha256:
        _fail("recipe bundle does not match the active product fixture")

    fixture = manifest_raw.get("fixture")
    if not isinstance(fixture, Mapping):
        _fail("recipe manifest is missing fixture metadata")
    raw_bytes = recipes_path.read_bytes()
    expected_hash = hashlib.sha256(raw_bytes).hexdigest()
    if fixture.get("sha256") != expected_hash:
        _fail("recipe fixture hash does not match recipes.json")
    if fixture.get("bytes") != len(raw_bytes):
        _fail("recipe fixture byte count does not match recipes.json")
    if fixture.get("recipe_count") != len(recipes_raw):
        _fail("recipe fixture recipe count does not match recipes.json")
    if raw_bytes != _canonical_bytes(recipes_raw):
        _fail("recipes.json must use canonical sorted-key JSON formatting")

    product_codes = {str(product["code"]) for product in products}
    recipe_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []
    counts = {
        "recipes": len(recipes_raw),
        "ingredient_slots": 0,
        "candidate_mappings": 0,
        "steps": 0,
        "tools": set(),
    }
    for index, raw_recipe in enumerate(recipes_raw):
        label = f"recipe[{index}]"
        if not isinstance(raw_recipe, Mapping):
            _fail(f"{label} must be an object")
        _require_exact_keys(raw_recipe, _RECIPE_KEYS, label)
        recipe_id = raw_recipe.get("id")
        if not isinstance(recipe_id, str) or not _ID_RE.fullmatch(recipe_id):
            _fail(f"{label}.id must be a lowercase kebab-case identifier")
        if recipe_id in recipe_ids:
            _fail(f"duplicate recipe id: {recipe_id}")
        recipe_ids.add(recipe_id)
        for field in ("name", "description"):
            value = raw_recipe.get(field)
            if not isinstance(value, str) or not value.strip():
                _fail(f"{label}.{field} must be non-empty")

        base_servings = _positive_integer(
            raw_recipe.get("base_servings"), f"{label}.base_servings"
        )
        total_time = _positive_integer(
            raw_recipe.get("total_time_minutes"), f"{label}.total_time_minutes"
        )
        raw_slots = raw_recipe.get("ingredient_slots")
        raw_steps = raw_recipe.get("steps")
        raw_tools = raw_recipe.get("tools")
        if not isinstance(raw_slots, list) or not raw_slots:
            _fail(f"{label}.ingredient_slots must be a non-empty array")
        if not isinstance(raw_steps, list) or not raw_steps:
            _fail(f"{label}.steps must be a non-empty array")
        if not isinstance(raw_tools, list) or not raw_tools:
            _fail(f"{label}.tools must be a non-empty array")

        slot_ids: set[str] = set()
        slots: list[dict[str, Any]] = []
        for slot_index, raw_slot in enumerate(raw_slots):
            slot_label = f"{label}.ingredient_slots[{slot_index}]"
            if not isinstance(raw_slot, Mapping):
                _fail(f"{slot_label} must be an object")
            _require_exact_keys(raw_slot, _SLOT_KEYS, slot_label)
            slot_id = raw_slot.get("id")
            if not isinstance(slot_id, str) or not _ID_RE.fullmatch(slot_id):
                _fail(f"{slot_label}.id must be a lowercase kebab-case identifier")
            if slot_id in slot_ids:
                _fail(f"{label} has duplicate ingredient slot: {slot_id}")
            slot_ids.add(slot_id)
            name = raw_slot.get("name")
            if not isinstance(name, str) or not name.strip():
                _fail(f"{slot_label}.name must be non-empty")
            grams = _positive_number(raw_slot.get("grams"), f"{slot_label}.grams")
            codes = raw_slot.get("candidate_product_codes")
            if (
                not isinstance(codes, list)
                or not codes
                or any(not isinstance(code, str) for code in codes)
            ):
                _fail(f"{slot_label}.candidate_product_codes must be non-empty")
            if len(codes) != len(set(codes)):
                _fail(f"{slot_label} has duplicate product candidates")
            for code in codes:
                if not _BARCODE_RE.fullmatch(code):
                    _fail(f"{slot_label} contains an invalid product code")
                if code not in product_codes:
                    _fail(f"{slot_label} references product {code} outside the fixture")
            slots.append(
                {
                    "id": slot_id,
                    "name": name.strip(),
                    "grams": grams,
                    "candidate_product_codes": list(codes),
                }
            )

        tool_ids: set[str] = set()
        tools: list[dict[str, str]] = []
        for tool_index, raw_tool in enumerate(raw_tools):
            tool_label = f"{label}.tools[{tool_index}]"
            if not isinstance(raw_tool, Mapping):
                _fail(f"{tool_label} must be an object")
            _require_exact_keys(raw_tool, _TOOL_KEYS, tool_label)
            tool_id = raw_tool.get("id")
            name = raw_tool.get("name")
            if not isinstance(tool_id, str) or not _ID_RE.fullmatch(tool_id):
                _fail(f"{tool_label}.id must be a lowercase kebab-case identifier")
            if tool_id in tool_ids:
                _fail(f"{label} has duplicate tool: {tool_id}")
            if not isinstance(name, str) or not name.strip():
                _fail(f"{tool_label}.name must be non-empty")
            tool_ids.add(tool_id)
            counts["tools"].add(tool_id)
            tools.append({"id": tool_id, "name": name.strip()})

        steps: list[dict[str, Any]] = []
        step_ids: set[str] = set()
        positions: list[int] = []
        for step_index, raw_step in enumerate(raw_steps):
            step_label = f"{label}.steps[{step_index}]"
            if not isinstance(raw_step, Mapping):
                _fail(f"{step_label} must be an object")
            _require_exact_keys(raw_step, _STEP_KEYS, step_label)
            step_id = raw_step.get("id")
            if not isinstance(step_id, str) or not _ID_RE.fullmatch(step_id):
                _fail(f"{step_label}.id must be a lowercase kebab-case identifier")
            if step_id in step_ids:
                _fail(f"{label} has duplicate step: {step_id}")
            step_ids.add(step_id)
            position = _positive_integer(
                raw_step.get("position"), f"{step_label}.position"
            )
            duration = _positive_integer(
                raw_step.get("duration_minutes"), f"{step_label}.duration_minutes"
            )
            instruction = raw_step.get("instruction")
            if not isinstance(instruction, str) or not instruction.strip():
                _fail(f"{step_label}.instruction must be non-empty")
            used_slots = raw_step.get("slot_ids")
            used_tools = raw_step.get("tool_ids")
            if (
                not isinstance(used_slots, list)
                or not used_slots
                or any(slot not in slot_ids for slot in used_slots)
            ):
                _fail(f"{step_label}.slot_ids must reference known ingredient slots")
            if (
                not isinstance(used_tools, list)
                or not used_tools
                or any(tool not in tool_ids for tool in used_tools)
            ):
                _fail(f"{step_label}.tool_ids must reference known tools")
            positions.append(position)
            steps.append(
                {
                    "id": step_id,
                    "position": position,
                    "instruction": instruction.strip(),
                    "duration_minutes": duration,
                    "slot_ids": list(used_slots),
                    "tool_ids": list(used_tools),
                }
            )
        if sorted(positions) != list(range(1, len(steps) + 1)):
            _fail(f"{label}.steps positions must be contiguous from 1")
        steps.sort(key=lambda step: int(step["position"]))

        counts["ingredient_slots"] += len(slots)
        counts["candidate_mappings"] += sum(
            len(slot["candidate_product_codes"]) for slot in slots
        )
        counts["steps"] += len(steps)
        normalized.append(
            {
                "id": recipe_id,
                "name": raw_recipe["name"].strip(),
                "description": raw_recipe["description"].strip(),
                "base_servings": base_servings,
                "total_time_minutes": total_time,
                "ingredient_slots": slots,
                "tools": tools,
                "steps": steps,
            }
        )

    manifest_counts = manifest_raw.get("validation_counts")
    expected_counts = {
        "recipes": counts["recipes"],
        "ingredient_slots": counts["ingredient_slots"],
        "candidate_mappings": counts["candidate_mappings"],
        "steps": counts["steps"],
        "tools": len(counts["tools"]),
    }
    if manifest_counts != expected_counts:
        _fail("recipe manifest validation counts do not match recipes.json")
    return normalized, dict(manifest_raw)


def _round(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _product_summary(product: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "code": str(product["code"]),
        "name": str(product["product_name"]),
        "brand": ", ".join(str(value) for value in product.get("brands_tags") or []),
        "image_url": product.get("image_front_url"),
        "source_url": str(product["source_url"]),
        "nutriscore": product.get("nutriscore_grade"),
        "declared_allergens": list(product.get("allergens_tags") or []),
    }


def _extract_json_object(value: str) -> dict[str, Any]:
    cleaned = value.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise RecipeValidationError("the local model did not return a recipe object")
    parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict):
        raise RecipeValidationError("the local model recipe must be an object")
    return parsed


class RecipeService:
    """Pure recipe catalog composed against one immutable product snapshot."""

    def __init__(
        self,
        *,
        recipes: Sequence[Mapping[str, Any]],
        recipe_manifest: Mapping[str, Any],
        products: Sequence[Mapping[str, Any]],
        product_manifest: Mapping[str, Any],
    ) -> None:
        self.recipes = {str(recipe["id"]): dict(recipe) for recipe in recipes}
        self.products = {str(product["code"]): dict(product) for product in products}
        self.recipe_manifest = dict(recipe_manifest)
        self.product_manifest = dict(product_manifest)

    def catalog(self) -> dict[str, Any]:
        items = []
        for recipe in self.recipes.values():
            first_slot = recipe["ingredient_slots"][0]
            first_product = self.products[first_slot["candidate_product_codes"][0]]
            items.append(
                {
                    "id": recipe["id"],
                    "name": recipe["name"],
                    "description": recipe["description"],
                    "base_servings": recipe["base_servings"],
                    "total_time_minutes": recipe["total_time_minutes"],
                    "ingredient_count": len(recipe["ingredient_slots"]),
                    "step_count": len(recipe["steps"]),
                    "image_url": first_product.get("image_front_url"),
                }
            )
        return {
            "recipes": sorted(items, key=lambda item: str(item["id"])),
            "recipe_fixture_sha256": self.recipe_manifest["fixture"]["sha256"],
            "product_fixture_sha256": self.product_manifest["fixture"]["sha256"],
        }

    def generate(
        self,
        *,
        prompt: str,
        diet: str,
        servings: int,
        excluded_declared_allergens: Sequence[str] = (),
        client: Any = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Generate a bounded recipe plan, then calculate it deterministically."""

        clean_prompt = " ".join(prompt.split())
        if not 3 <= len(clean_prompt) <= 500:
            raise RecipeValidationError("recipe brief must contain 3–500 characters")
        if diet not in RECIPE_DIETS:
            raise RecipeValidationError("unsupported recipe style")
        recipe_id = _template_for_prompt(clean_prompt, diet)
        recipe = self.recipes[recipe_id]
        exclusions = {
            str(value).strip().lower() for value in excluded_declared_allergens
        }
        candidate_rows = []
        for slot in recipe["ingredient_slots"]:
            options = []
            for code in slot["candidate_product_codes"]:
                product = self.products[str(code)]
                allergens = set(product.get("allergens_tags") or [])
                options.append(
                    {
                        "code": str(code),
                        "name": str(product["product_name"]),
                        "declared_allergens": sorted(allergens),
                        "conflicts": bool(allergens.intersection(exclusions)),
                        "protein_g_100g": product["nutriments"].get("proteins_100g"),
                        "fibre_g_100g": product["nutriments"].get("fiber_100g"),
                        "sugars_g_100g": product["nutriments"].get("sugars_100g"),
                        "nutriscore": product.get("nutriscore_grade"),
                    }
                )
            candidate_rows.append(
                {
                    "slot_id": slot["id"],
                    "ingredient": slot["name"],
                    "grams": slot["grams"],
                    "options": options,
                }
            )

        plan: dict[str, Any] | None = None
        generation_mode = "reviewed-fallback"
        if client is not None and model:
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Create one practical recipe using only the supplied product "
                                "codes and slot IDs. A diet style is a preference, not a medical "
                                "or allergen-safety claim. Never invent a product. Return JSON "
                                "only with: name, description, total_time_minutes, selections "
                                "(slot_id to product code), and steps (instruction, "
                                "duration_minutes, slot_ids). Use 2–5 concise steps."
                            ),
                        },
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "brief": clean_prompt,
                                    "diet_style": diet,
                                    "servings": servings,
                                    "excluded_declared_allergens": sorted(exclusions),
                                    "ingredient_slots": candidate_rows,
                                },
                                ensure_ascii=False,
                            ),
                        },
                    ],
                    temperature=0.2,
                )
                plan = _extract_json_object(
                    str(response.choices[0].message.content or "")
                )
                generation_mode = "local-model"
            except Exception:
                plan = None

        if plan is None:
            plan = self._fallback_plan(
                recipe,
                diet=diet,
                prompt=clean_prompt,
                exclusions=exclusions,
            )
        name, description, total_time, selections, steps = self._validate_plan(
            recipe, plan
        )
        result = self.compose(
            recipe_id,
            servings=servings,
            selections=selections,
            excluded_declared_allergens=sorted(exclusions),
        )

        generated_id = "generated-" + hashlib.sha256(
            json.dumps(plan, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]
        result["recipe"].update(
            {
                "id": generated_id,
                "name": name,
                "description": description,
                "total_time_minutes": total_time,
            }
        )
        result["steps"] = self._generated_steps(
            steps, result["ingredients"], recipe["tools"]
        )
        generated_recipe = {
            **recipe,
            "id": generated_id,
            "name": name,
            "description": description,
            "total_time_minutes": total_time,
        }
        result["graph"] = self._graph(
            generated_recipe, result["ingredients"], result["steps"]
        )
        result["evidence"][0] = {
            "kind": "recipe",
            "id": generated_id,
            "label": (
                "Local model recipe plan"
                if generation_mode == "local-model"
                else "Reviewed FoodGraph fallback plan"
            ),
            "source": (
                f"local-model:{model}"
                if generation_mode == "local-model"
                else "data/recipes/recipes.json"
            ),
            "captured_at": self.product_manifest["captured_at"],
            "fixture_sha256": self.product_manifest["fixture"]["sha256"],
        }
        result["gates"][0] = {
            "id": "template",
            "label": "Recipe generated",
            "state": "passed",
        }
        result["recipe_fixture_sha256"] = hashlib.sha256(
            json.dumps(plan, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        result["warnings"].insert(
            0,
            "Diet styles guide recipe generation only; they are not verified suitability claims.",
        )
        result["generation"] = {
            "mode": generation_mode,
            "model": model if generation_mode == "local-model" else None,
            "diet": diet,
            "prompt": clean_prompt,
        }
        return result

    def _fallback_plan(
        self,
        recipe: Mapping[str, Any],
        *,
        diet: str,
        prompt: str,
        exclusions: set[str],
    ) -> dict[str, Any]:
        selections: dict[str, str] = {}
        metric = {
            "high-protein": "proteins_100g",
            "high-fibre": "fiber_100g",
            "low-sugar": "sugars_100g",
        }.get(diet)
        for slot in recipe["ingredient_slots"]:
            codes = [str(code) for code in slot["candidate_product_codes"]]
            codes.sort(
                key=lambda code: bool(
                    set(self.products[code].get("allergens_tags") or [])
                    .intersection(exclusions)
                )
            )
            if metric:
                if diet == "low-sugar":
                    codes.sort(
                        key=lambda code: (
                            bool(
                                set(
                                    self.products[code].get("allergens_tags") or []
                                ).intersection(exclusions)
                            ),
                            self.products[code]["nutriments"].get(metric) is None,
                            self.products[code]["nutriments"].get(metric)
                            if self.products[code]["nutriments"].get(metric) is not None
                            else float("inf"),
                        )
                    )
                else:
                    codes.sort(
                        key=lambda code: (
                            not bool(
                                set(
                                    self.products[code].get("allergens_tags") or []
                                ).intersection(exclusions)
                            ),
                            self.products[code]["nutriments"].get(metric) is not None,
                            self.products[code]["nutriments"].get(metric) or 0,
                        ),
                        reverse=True,
                    )
            selections[str(slot["id"])] = codes[0]
        label = diet.replace("-", " ")
        return {
            "name": f"{label.title()} {recipe['name'].lower()}",
            "description": (
                f"A {label} recipe built from products in the reviewed FoodGraph "
                f"snapshot for this brief: {prompt}"
            ),
            "total_time_minutes": recipe["total_time_minutes"],
            "selections": selections,
            "steps": [
                {
                    "instruction": step["instruction"],
                    "duration_minutes": step["duration_minutes"],
                    "slot_ids": step["slot_ids"],
                }
                for step in recipe["steps"]
            ],
        }

    def _validate_plan(
        self, recipe: Mapping[str, Any], plan: Mapping[str, Any]
    ) -> tuple[str, str, int, dict[str, str], list[dict[str, Any]]]:
        name = str(plan.get("name") or "").strip()
        description = str(plan.get("description") or "").strip()
        total_time = plan.get("total_time_minutes")
        selections = plan.get("selections")
        steps = plan.get("steps")
        if not 3 <= len(name) <= 120 or not 10 <= len(description) <= 500:
            raise RecipeValidationError("generated recipe text is invalid")
        if isinstance(total_time, bool) or not isinstance(total_time, int) or not 2 <= total_time <= 120:
            raise RecipeValidationError("generated recipe time is invalid")
        if not isinstance(selections, Mapping):
            raise RecipeValidationError("generated product selections are invalid")
        allowed = {
            str(slot["id"]): {str(code) for code in slot["candidate_product_codes"]}
            for slot in recipe["ingredient_slots"]
        }
        clean_selections = {
            str(slot): str(code) for slot, code in selections.items()
        }
        if set(clean_selections) - set(allowed) or any(
            code not in allowed[slot] for slot, code in clean_selections.items()
        ):
            raise RecipeValidationError("the local model selected an unknown product")
        if not isinstance(steps, list) or not 2 <= len(steps) <= 5:
            raise RecipeValidationError("generated recipe steps are invalid")
        clean_steps = []
        for step in steps:
            if not isinstance(step, Mapping):
                raise RecipeValidationError("generated recipe step is invalid")
            instruction = str(step.get("instruction") or "").strip()
            duration = step.get("duration_minutes")
            slot_ids = step.get("slot_ids")
            if (
                not 5 <= len(instruction) <= 300
                or isinstance(duration, bool)
                or not isinstance(duration, int)
                or not 1 <= duration <= 60
                or not isinstance(slot_ids, list)
                or not slot_ids
                or any(str(slot) not in allowed for slot in slot_ids)
            ):
                raise RecipeValidationError("generated recipe step is invalid")
            clean_steps.append(
                {
                    "instruction": instruction,
                    "duration_minutes": duration,
                    "slot_ids": [str(slot) for slot in slot_ids],
                }
            )
        return name, description, total_time, clean_selections, clean_steps

    def _generated_steps(
        self,
        steps: Sequence[Mapping[str, Any]],
        ingredients: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
    ) -> list[dict[str, Any]]:
        result = []
        for index, step in enumerate(steps):
            slot_ids = set(step["slot_ids"])
            result.append(
                {
                    "id": f"generated-step-{index + 1}",
                    "position": index + 1,
                    "instruction": step["instruction"],
                    "duration_minutes": step["duration_minutes"],
                    "ingredients": [
                        {
                            "slot_id": ingredient["slot_id"],
                            "name": ingredient["name"],
                            "grams": ingredient["grams"],
                            "product_code": ingredient["product"]["code"],
                        }
                        for ingredient in ingredients
                        if ingredient["slot_id"] in slot_ids
                    ],
                    "tools": list(tools[:2]),
                    "next_step_id": (
                        f"generated-step-{index + 2}"
                        if index + 1 < len(steps)
                        else None
                    ),
                }
            )
        return result

    def compose(
        self,
        recipe_id: str,
        *,
        servings: int,
        selections: Mapping[str, str] | None = None,
        excluded_declared_allergens: Sequence[str] = (),
    ) -> dict[str, Any]:
        if recipe_id not in self.recipes:
            raise RecipeValidationError("unknown recipe id")
        if (
            isinstance(servings, bool)
            or not isinstance(servings, int)
            or not 1 <= servings <= 12
        ):
            raise RecipeValidationError("servings must be between 1 and 12")
        selections = dict(selections or {})
        exclusions = sorted(
            {str(value).strip().lower() for value in excluded_declared_allergens}
        )
        if any(not _ALLERGEN_RE.fullmatch(value) for value in exclusions):
            raise RecipeValidationError(
                "excluded allergens must use normalized language tags"
            )

        recipe = self.recipes[recipe_id]
        slot_ids = {str(slot["id"]) for slot in recipe["ingredient_slots"]}
        if set(selections) - slot_ids:
            raise RecipeValidationError(
                "selection references an unknown ingredient slot"
            )
        factor = Decimal(servings) / Decimal(int(recipe["base_servings"]))
        ingredients: list[dict[str, Any]] = []
        raw_contributions: list[dict[str, Decimal | None]] = []
        conflicts: list[dict[str, Any]] = []

        for slot in recipe["ingredient_slots"]:
            slot_id = str(slot["id"])
            candidate_codes = [str(code) for code in slot["candidate_product_codes"]]
            requested = selections.get(slot_id)
            if requested is not None and requested not in candidate_codes:
                raise RecipeValidationError(
                    f"product {requested} is not a candidate for slot {slot_id}"
                )
            if requested is None:
                requested = next(
                    (
                        code
                        for code in candidate_codes
                        if not set(
                            self.products[code].get("allergens_tags") or []
                        ).intersection(exclusions)
                    ),
                    candidate_codes[0],
                )
            product = self.products[requested]
            product_allergens = sorted(
                str(value) for value in product.get("allergens_tags") or []
            )
            blocked = sorted(set(product_allergens).intersection(exclusions))
            if blocked:
                conflicts.append(
                    {
                        "slot_id": slot_id,
                        "product_code": requested,
                        "declared_allergens": blocked,
                        "message": (
                            f"{product['product_name']} declares "
                            f"{', '.join(blocked)} in the active snapshot."
                        ),
                    }
                )
            grams_decimal = Decimal(str(slot["grams"])) * factor
            contribution: dict[str, float | None] = {}
            raw_contribution: dict[str, Decimal | None] = {}
            for public_key, source_key in _NUTRIENTS.items():
                value = product["nutriments"].get(source_key)
                calculated = (
                    None
                    if value is None
                    else grams_decimal * Decimal(str(value)) / Decimal(100)
                )
                raw_contribution[public_key] = calculated
                contribution[public_key] = (
                    None if calculated is None else _round(calculated)
                )
            raw_contributions.append(raw_contribution)
            candidates = []
            for code in candidate_codes:
                candidate = self.products[code]
                candidate_allergens = set(candidate.get("allergens_tags") or [])
                candidates.append(
                    {
                        **_product_summary(candidate),
                        "matches_exclusions": not bool(
                            candidate_allergens.intersection(exclusions)
                        ),
                    }
                )
            ingredients.append(
                {
                    "slot_id": slot_id,
                    "name": slot["name"],
                    "grams": _round(grams_decimal),
                    "base_grams": slot["grams"],
                    "automatically_substituted": requested != candidate_codes[0],
                    "product": _product_summary(product),
                    "candidates": candidates,
                    "nutrition_contribution": contribution,
                    "declared_allergens": product_allergens,
                }
            )

        totals: dict[str, float | None] = {}
        per_serving: dict[str, float | None] = {}
        coverage: dict[str, dict[str, int | bool]] = {}
        for public_key in _NUTRIENTS:
            values = [contribution[public_key] for contribution in raw_contributions]
            present = [value for value in values if value is not None]
            complete = len(present) == len(values)
            raw_total = sum(present, Decimal(0)) if complete else None
            total = None if raw_total is None else _round(raw_total)
            totals[public_key] = total
            per_serving[public_key] = (
                None if raw_total is None else _round(raw_total / Decimal(servings))
            )
            coverage[public_key] = {
                "present": len(present),
                "required": len(values),
                "complete": complete,
            }

        declared_allergens = sorted(
            {
                allergen
                for ingredient in ingredients
                for allergen in ingredient["declared_allergens"]
            }
        )
        steps = []
        for index, step in enumerate(recipe["steps"]):
            scaled_slots = [
                {
                    "slot_id": ingredient["slot_id"],
                    "name": ingredient["name"],
                    "grams": ingredient["grams"],
                    "product_code": ingredient["product"]["code"],
                }
                for ingredient in ingredients
                if ingredient["slot_id"] in step["slot_ids"]
            ]
            steps.append(
                {
                    "id": str(step["id"]),
                    "position": int(step["position"]),
                    "instruction": str(step["instruction"]),
                    "duration_minutes": int(step["duration_minutes"]),
                    "ingredients": scaled_slots,
                    "tools": [
                        tool
                        for tool in recipe["tools"]
                        if tool["id"] in step["tool_ids"]
                    ],
                    "next_step_id": (
                        str(recipe["steps"][index + 1]["id"])
                        if index + 1 < len(recipe["steps"])
                        else None
                    ),
                }
            )

        graph = self._graph(recipe, ingredients, steps)
        complete_metrics = sum(1 for metric in coverage.values() if metric["complete"])
        source_rows = [
            {
                "kind": "recipe",
                "id": f"recipe-fixture:{recipe_id}",
                "label": "FoodGraph original recipe fixture",
                "source": "data/recipes/recipes.json",
                "captured_at": self.recipe_manifest["authored_at"],
                "fixture_sha256": self.recipe_manifest["fixture"]["sha256"],
            }
        ]
        source_rows.extend(
            {
                "kind": "product",
                "id": f"off:{ingredient['product']['code']}",
                "label": ingredient["product"]["name"],
                "source": ingredient["product"]["source_url"],
                "captured_at": self.product_manifest["captured_at"],
                "product_code": ingredient["product"]["code"],
            }
            for ingredient in ingredients
        )
        return {
            "recipe": {
                "id": recipe["id"],
                "name": recipe["name"],
                "description": recipe["description"],
                "base_servings": recipe["base_servings"],
                "requested_servings": servings,
                "total_time_minutes": recipe["total_time_minutes"],
            },
            "feasible": not conflicts,
            "excluded_declared_allergens": exclusions,
            "declared_allergens": declared_allergens,
            "conflicts": conflicts,
            "ingredients": ingredients,
            "steps": steps,
            "nutrition": {
                "total": totals,
                "per_serving": per_serving,
                "coverage": coverage,
                "complete_metrics": complete_metrics,
                "metric_count": len(_NUTRIENTS),
                "method": "quantity_g / 100 × product_value_100g; sum before rounding",
            },
            "graph": graph,
            "evidence": source_rows,
            "gates": [
                {"id": "template", "label": "Template resolved", "state": "passed"},
                {"id": "products", "label": "Products matched", "state": "passed"},
                {
                    "id": "nutrition",
                    "label": "Nutrition calculated",
                    "state": "passed"
                    if complete_metrics == len(_NUTRIENTS)
                    else "partial",
                },
                {
                    "id": "constraints",
                    "label": "Declaration filters",
                    "state": "passed" if not conflicts else "rejected",
                },
                {"id": "sources", "label": "Sources attached", "state": "passed"},
            ],
            "warnings": [
                (
                    "Declared-allergen filters use the captured labels only. "
                    "Missing declarations do not prove physical absence or safety."
                ),
                (
                    "Nutrition totals are deterministic label-data calculations, "
                    "not laboratory measurements or medical advice."
                ),
                (
                    "Product options are explicit recipe mappings, not claims of "
                    "culinary or nutritional equivalence."
                ),
            ],
            "snapshot_id": self.product_manifest["snapshot_id"],
            "recipe_fixture_sha256": self.recipe_manifest["fixture"]["sha256"],
            "product_fixture_sha256": self.product_manifest["fixture"]["sha256"],
        }

    def _graph(
        self,
        recipe: Mapping[str, Any],
        ingredients: Sequence[Mapping[str, Any]],
        steps: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        recipe_node = f"Recipe:{recipe['id']}"
        nodes: list[dict[str, Any]] = [
            {
                "id": recipe_node,
                "kind": "Recipe",
                "label": str(recipe["name"]),
                "meta": f"{recipe['base_servings']} base servings",
            }
        ]
        edges: list[dict[str, Any]] = []
        seen_nodes = {recipe_node}
        for ingredient in ingredients:
            slot_node = f"IngredientSlot:{recipe['id']}:{ingredient['slot_id']}"
            product = ingredient["product"]
            product_node = f"Product:{product['code']}"
            nodes.extend(
                [
                    {
                        "id": slot_node,
                        "kind": "IngredientSlot",
                        "label": ingredient["name"],
                        "meta": f"{ingredient['grams']:g} g",
                    },
                    {
                        "id": product_node,
                        "kind": "Product",
                        "label": product["name"],
                        "meta": product["code"],
                        "image_url": product.get("image_url"),
                    },
                ]
            )
            seen_nodes.update((slot_node, product_node))
            edges.extend(
                [
                    {
                        "source": recipe_node,
                        "target": slot_node,
                        "type": "REQUIRES",
                    },
                    {
                        "source": slot_node,
                        "target": product_node,
                        "type": "SELECTED_PRODUCT",
                    },
                ]
            )
            for allergen in ingredient["declared_allergens"]:
                allergen_node = f"Allergen:{allergen}"
                if allergen_node not in seen_nodes:
                    seen_nodes.add(allergen_node)
                    nodes.append(
                        {
                            "id": allergen_node,
                            "kind": "Allergen",
                            "label": allergen,
                            "meta": "Declared in snapshot",
                        }
                    )
                edges.append(
                    {
                        "source": product_node,
                        "target": allergen_node,
                        "type": "DECLARES_ALLERGEN",
                    }
                )
        for step in steps:
            step_node = f"RecipeStep:{recipe['id']}:{step['id']}"
            nodes.append(
                {
                    "id": step_node,
                    "kind": "RecipeStep",
                    "label": f"Step {step['position']}",
                    "meta": f"{step['duration_minutes']} min",
                }
            )
            edges.append(
                {"source": recipe_node, "target": step_node, "type": "HAS_STEP"}
            )
            if step["next_step_id"]:
                edges.append(
                    {
                        "source": step_node,
                        "target": (f"RecipeStep:{recipe['id']}:{step['next_step_id']}"),
                        "type": "NEXT",
                    }
                )
            for ingredient in step["ingredients"]:
                edges.append(
                    {
                        "source": step_node,
                        "target": (
                            f"IngredientSlot:{recipe['id']}:{ingredient['slot_id']}"
                        ),
                        "type": "USES_INGREDIENT",
                    }
                )
        return {"nodes": nodes, "edges": edges}
