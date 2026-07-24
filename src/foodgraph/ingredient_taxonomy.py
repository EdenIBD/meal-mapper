"""Offline, provenance-bound Open Food Facts ingredient taxonomy extensions."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


TAXONOMY_EXTENSION_PROJECT = "foodgraph-ingredient-taxonomy"
TAXONOMY_EXTENSION_VERSION = 1
TAXONOMY_SOURCE_ID = "openfoodfacts-ingredient-taxonomy-extension"
TAXONOMY_MATCHER_VERSION = "foodgraph-ingredient-matcher-v3"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class IngredientTaxonomyError(ValueError):
    """Raised when the taxonomy-extension contract is invalid."""


def _normalized_surface(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).casefold()
    ascii_value = "".join(
        character for character in normalized if not unicodedata.combining(character)
    )
    return " ".join(re.sub(r"[^a-z0-9]+", " ", ascii_value).split())


def _tag_for_label(label: str) -> str:
    return "en:" + _normalized_surface(label).replace(" ", "-")


def _split_taxonomy_labels(value: str) -> list[str]:
    return [
        item.replace(r"\,", ",").strip()
        for item in re.split(r"(?<!\\),", value)
        if item.strip()
    ]


def parse_off_ingredient_taxonomy(source_text: str) -> list[dict[str, Any]]:
    """Parse only English identity/synonym/parent fields from OFF's source file."""

    entries: dict[str, dict[str, Any]] = {}
    line_number = 1
    for block in re.split(r"\n\s*\n", source_text):
        english = [
            match.group(1).strip()
            for line in block.splitlines()
            if (match := re.fullmatch(r"en:\s*(.+?)\s*", line))
        ]
        parents = [
            _tag_for_label(match.group(1))
            for line in block.splitlines()
            if (match := re.fullmatch(r"<\s*en:\s*(.+?)\s*", line))
        ]
        if english:
            labels = _split_taxonomy_labels(english[0])
            if labels:
                tag = _tag_for_label(labels[0])
                entry = entries.setdefault(
                    tag,
                    {
                        "tag": tag,
                        "name_en": labels[0],
                        "synonyms_en": [],
                        "parents": [],
                        "source_line": line_number,
                    },
                )
                entry["synonyms_en"] = sorted(
                    set(entry["synonyms_en"]) | set(labels[1:]),
                    key=lambda value: (_normalized_surface(value), value),
                )
                entry["parents"] = sorted(set(entry["parents"]) | set(parents))
                entry["source_line"] = min(entry["source_line"], line_number)
        line_number += block.count("\n") + 2
    return sorted(entries.values(), key=lambda row: row["tag"])


def match_ingredient_taxon(
    name: str,
    entries: Sequence[Mapping[str, Any]],
    *,
    reviewed_aliases: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Return one unambiguous taxonomy-extension identity match."""

    surfaces: dict[str, set[str]] = defaultdict(set)
    tags = {str(entry["tag"]) for entry in entries}
    for entry in entries:
        tag = str(entry["tag"])
        for label in [entry["name_en"], *entry.get("synonyms_en", [])]:
            surface = _normalized_surface(str(label))
            if surface:
                surfaces[surface].add(tag)
    normalized = _normalized_surface(name)
    variants = [normalized]
    if normalized.endswith("ies"):
        variants.append(normalized[:-3] + "y")
    if normalized.endswith("es"):
        variants.append(normalized[:-2])
    if normalized.endswith("s"):
        variants.append(normalized[:-1])
    candidates = {
        tag
        for variant in variants
        for tag in surfaces.get(variant, set())
    }
    if len(candidates) == 1:
        return {
            "ingredient_tag": next(iter(candidates)),
            "method": "taxonomy-extension-exact",
            "channel": "extension",
            "score": 1.0,
            "reviewed": True,
        }
    alias = (reviewed_aliases or {}).get(normalized)
    if alias in tags:
        return {
            "ingredient_tag": alias,
            "method": "taxonomy-extension-reviewed-alias",
            "channel": "extension",
            "score": 0.95,
            "reviewed": True,
        }
    return None


def select_taxonomy_extension_entries(
    all_entries: Sequence[Mapping[str, Any]],
    *,
    ingredient_names: Sequence[str],
    reviewed_aliases: Mapping[str, str],
    excluded_tags: Sequence[str],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Select matched targets plus their complete available ancestor closure."""

    excluded = set(excluded_tags)
    entry_by_tag = {str(entry["tag"]): dict(entry) for entry in all_entries}
    matches: dict[str, dict[str, Any]] = {}
    selected: set[str] = set()
    for name in sorted(set(ingredient_names), key=_normalized_surface):
        match = match_ingredient_taxon(
            name,
            all_entries,
            reviewed_aliases=reviewed_aliases,
        )
        if match and match["ingredient_tag"] not in excluded:
            normalized = _normalized_surface(name)
            matches[normalized] = match
            selected.add(str(match["ingredient_tag"]))
    targets = set(selected)
    pending = list(selected)
    while pending:
        tag = pending.pop()
        entry = entry_by_tag.get(tag)
        if not entry:
            continue
        for parent in entry.get("parents", []):
            if parent in entry_by_tag and parent not in selected and parent not in excluded:
                selected.add(parent)
                pending.append(parent)
    rows = []
    for tag in sorted(selected):
        entry = entry_by_tag[tag]
        rows.append(
            {
                "tag": tag,
                "name_en": str(entry["name_en"]),
                "synonyms_en": sorted(set(entry.get("synonyms_en", []))),
                "parents": sorted(
                    parent
                    for parent in set(entry.get("parents", []))
                    if parent in selected
                ),
                "selection_reason": (
                    "recipe-unmatched-target" if tag in targets else "ancestor"
                ),
                "source_line": int(entry["source_line"]),
                "extension": True,
            }
        )
    return rows, matches


def canonical_taxonomy_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def load_ingredient_taxonomy_bundle(
    directory: str | Path,
    *,
    recipe_snapshot_sha256: str | None = None,
    product_fixture_sha256: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    root = Path(directory)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    artifact_meta = manifest.get("artifact") if isinstance(manifest, Mapping) else None
    if not isinstance(artifact_meta, Mapping):
        raise IngredientTaxonomyError("taxonomy extension manifest is incomplete")
    artifact_path = root / "off-ingredient-extensions.json"
    payload = artifact_path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != artifact_meta.get("sha256"):
        raise IngredientTaxonomyError("taxonomy extension artifact hash mismatch")
    if len(payload) != artifact_meta.get("byte_count"):
        raise IngredientTaxonomyError("taxonomy extension artifact byte count mismatch")
    artifact = json.loads(payload)
    if (
        not isinstance(artifact, Mapping)
        or artifact.get("schema_version") != TAXONOMY_EXTENSION_VERSION
        or artifact.get("scope") != "explicit-recipe-vocabulary-extension"
    ):
        raise IngredientTaxonomyError("taxonomy extension artifact contract mismatch")
    source = artifact.get("source")
    binding = artifact.get("binding")
    entries = artifact.get("entries")
    if not isinstance(source, Mapping) or not isinstance(binding, Mapping):
        raise IngredientTaxonomyError("taxonomy extension provenance is incomplete")
    if not isinstance(entries, list) or not entries:
        raise IngredientTaxonomyError("taxonomy extension entries are missing")
    if artifact_meta.get("entry_count") != len(entries):
        raise IngredientTaxonomyError("taxonomy extension entry count mismatch")
    if binding.get("matcher_version") != TAXONOMY_MATCHER_VERSION:
        raise IngredientTaxonomyError("taxonomy extension matcher binding mismatch")
    tags = [entry.get("tag") for entry in entries if isinstance(entry, Mapping)]
    if (
        len(tags) != len(entries)
        or tags != sorted(tags)
        or len(tags) != len(set(tags))
        or any(not isinstance(tag, str) or not tag.startswith("en:") for tag in tags)
    ):
        raise IngredientTaxonomyError("taxonomy extension tags are invalid")
    tag_set = set(tags)
    target_count = 0
    for index, entry in enumerate(entries):
        if not isinstance(entry, Mapping):
            raise IngredientTaxonomyError(
                f"taxonomy extension entries[{index}] must be an object"
            )
        reason = entry.get("selection_reason")
        if reason not in {"recipe-unmatched-target", "ancestor"}:
            raise IngredientTaxonomyError(
                f"taxonomy extension entries[{index}] selection is invalid"
            )
        target_count += reason == "recipe-unmatched-target"
        if (
            entry.get("extension") is not True
            or not isinstance(entry.get("name_en"), str)
            or not entry["name_en"].strip()
            or not isinstance(entry.get("source_line"), int)
            or entry["source_line"] <= 0
        ):
            raise IngredientTaxonomyError(
                f"taxonomy extension entries[{index}] metadata is invalid"
            )
        synonyms = entry.get("synonyms_en")
        parents = entry.get("parents")
        if (
            not isinstance(synonyms, list)
            or any(not isinstance(value, str) or not value for value in synonyms)
            or synonyms != sorted(set(synonyms))
            or not isinstance(parents, list)
            or any(parent not in tag_set for parent in parents)
            or parents != sorted(set(parents))
        ):
            raise IngredientTaxonomyError(
                f"taxonomy extension entries[{index}] hierarchy is invalid"
            )
    if artifact_meta.get("target_count") != target_count:
        raise IngredientTaxonomyError("taxonomy extension target count mismatch")
    if not isinstance(source.get("source_sha256"), str) or not _SHA256_RE.fullmatch(
        source["source_sha256"]
    ):
        raise IngredientTaxonomyError("taxonomy extension source_sha256 is invalid")
    if not isinstance(source.get("source_commit"), str) or not re.fullmatch(
        r"[0-9a-f]{40}", source["source_commit"]
    ):
        raise IngredientTaxonomyError("taxonomy extension source_commit is invalid")
    if recipe_snapshot_sha256 and binding.get("recipe_snapshot_sha256") != recipe_snapshot_sha256:
        raise IngredientTaxonomyError("taxonomy extension recipe binding mismatch")
    if product_fixture_sha256 and binding.get("product_fixture_sha256") != product_fixture_sha256:
        raise IngredientTaxonomyError("taxonomy extension product binding mismatch")
    return dict(artifact), dict(manifest)


def import_ingredient_taxonomy_extensions(
    driver: Any,
    *,
    database: str,
    artifact: Mapping[str, Any],
) -> dict[str, int]:
    """Replace only the dedicated taxonomy-extension subgraph."""

    if database != "foodgraph":
        raise IngredientTaxonomyError(
            "taxonomy extension import is restricted to database 'foodgraph'"
        )
    entries = [dict(entry) for entry in artifact["entries"]]
    source = dict(artifact["source"])
    binding = dict(artifact["binding"])
    snapshot_sha256 = hashlib.sha256(canonical_taxonomy_bytes(artifact)).hexdigest()
    parent_rows = [
        {"child": entry["tag"], "parent": parent}
        for entry in entries
        for parent in entry["parents"]
    ]

    def replace(tx: Any) -> None:
        tx.run(
            "MATCH (n) WHERE n.foodgraph_project = $project DETACH DELETE n",
            project=TAXONOMY_EXTENSION_PROJECT,
        ).consume()
        tx.run(
            """
            CREATE (s:IngredientTaxonomySnapshot {
              id: $id, taxonomy: 'ingredients', scope: 'recipe-extension',
              source_url: $source_url, source_commit: $source_commit,
              source_sha256: $source_sha256, retrieved_at: $retrieved_at,
              license: $license, attribution: $attribution,
              snapshot_sha256: $snapshot_sha256,
              recipe_snapshot_sha256: $recipe_snapshot_sha256,
              product_fixture_sha256: $product_fixture_sha256,
              foodgraph_project: $project
            })
            """,
            id=TAXONOMY_SOURCE_ID,
            snapshot_sha256=snapshot_sha256,
            project=TAXONOMY_EXTENSION_PROJECT,
            recipe_snapshot_sha256=binding["recipe_snapshot_sha256"],
            product_fixture_sha256=binding["product_fixture_sha256"],
            **source,
        ).consume()
        tx.run(
            """
            UNWIND $rows AS row
            CREATE (t:IngredientTaxon {
              tag: row.tag, name_en: row.name_en, synonyms_en: row.synonyms_en,
              selection_reason: row.selection_reason, source_line: row.source_line,
              extension: true, product_observed: false,
              foodgraph_project: $project
            })
            WITH t
            MATCH (s:IngredientTaxonomySnapshot {id: $source_id})
            CREATE (t)-[:DEFINED_IN]->(s)
            """,
            rows=entries,
            project=TAXONOMY_EXTENSION_PROJECT,
            source_id=TAXONOMY_SOURCE_ID,
        ).consume()
        tx.run(
            """
            UNWIND $rows AS row
            MATCH (child:IngredientTaxon {tag: row.child})
            MATCH (parent:IngredientTaxon {tag: row.parent})
            CREATE (child)-[:IS_A]->(parent)
            """,
            rows=parent_rows,
        ).consume()

    with driver.session(database=database) as session:
        session.execute_write(replace)
    return {
        "snapshots": 1,
        "taxons": len(entries),
        "defined_in": len(entries),
        "is_a": len(parent_rows),
    }


def ingredient_taxonomy_graph_counts(driver: Any, database: str) -> dict[str, Any]:
    with driver.session(database=database) as session:
        row = session.run(
            """
            MATCH (s:IngredientTaxonomySnapshot {id: $id})
            OPTIONAL MATCH (t:IngredientTaxon)-[:DEFINED_IN]->(s)
            WITH s, count(DISTINCT t) AS taxons
            OPTIONAL MATCH (:IngredientTaxon)-[parent:IS_A]->(:IngredientTaxon)
            WHERE startNode(parent).foodgraph_project = $project
            RETURN taxons, count(parent) AS parent_edges,
                   s.snapshot_sha256 AS snapshot_sha256
            """,
            id=TAXONOMY_SOURCE_ID,
            project=TAXONOMY_EXTENSION_PROJECT,
        ).single()
        audit = session.run(
            """
            MATCH (s:IngredientTaxonomySnapshot {id: $id})
            CALL (s) {
              MATCH (t:IngredientTaxon)
              WHERE t.foodgraph_project = $project
                AND (coalesce(t.extension, false) <> true
                  OR coalesce(t.product_observed, true) <> false)
              RETURN count(t) AS invalid_taxons
            }
            CALL (s) {
              MATCH (t:IngredientTaxon {extension: true})
              WHERE t.foodgraph_project IS NULL OR t.foodgraph_project <> $project
              RETURN count(t) AS unscoped_extension_taxons
            }
            CALL (s) {
              MATCH (c:IngredientConcept)-[r:MATCHES_OFF_TAXON]->(t:IngredientTaxon)
              WHERE coalesce(c.foodgraph_project, '') <> 'foodgraph-recipe-network'
                 OR coalesce(t.foodgraph_project, '') <> $project
                 OR coalesce(r.extension, false) <> true
                 OR coalesce(r.product_observed, true) <> false
                 OR coalesce(r.taxonomy_snapshot_sha256, '') <> s.snapshot_sha256
              RETURN count(r) AS invalid_extension_links
            }
            CALL (s) {
              MATCH (:Product)-[r]->(:IngredientTaxon)
              RETURN count(r) AS product_to_taxon
            }
            CALL (s) {
              MATCH ()-[r:CONTAINS]->(:IngredientTaxon)
              RETURN count(r) AS contains_taxon
            }
            CALL (s) {
              MATCH (:Fact)-[r:VALUE_NODE]->(:IngredientTaxon)
              RETURN count(r) AS extension_facts
            }
            RETURN invalid_taxons, unscoped_extension_taxons,
                   invalid_extension_links, product_to_taxon,
                   contains_taxon, extension_facts
            """,
            id=TAXONOMY_SOURCE_ID,
            project=TAXONOMY_EXTENSION_PROJECT,
        ).single()
    return {
        "taxons": 0 if row is None else row["taxons"],
        "parent_edges": 0 if row is None else row["parent_edges"],
        "snapshot_sha256": None if row is None else row["snapshot_sha256"],
        "invalid_taxons": 0 if audit is None else audit["invalid_taxons"],
        "unscoped_extension_taxons": (
            0 if audit is None else audit["unscoped_extension_taxons"]
        ),
        "invalid_extension_links": (
            0 if audit is None else audit["invalid_extension_links"]
        ),
        "product_to_taxon": 0 if audit is None else audit["product_to_taxon"],
        "contains_taxon": 0 if audit is None else audit["contains_taxon"],
        "extension_facts": 0 if audit is None else audit["extension_facts"],
    }
