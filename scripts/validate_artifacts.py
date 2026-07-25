#!/usr/bin/env python3
"""Validate every committed offline and competition artifact."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from foodgraph.agent import load_replay
from foodgraph.config import DEFAULT_EMBEDDING_MODEL
from foodgraph.data import DataValidationError, load_fixture_bundle
from foodgraph.evaluation import (
    BENCHMARK_VERSION,
    EVALUATOR_VERSION,
    load_benchmark,
    render_markdown_report,
    summarize_results,
)
from foodgraph.query import (
    CANONICAL_TEXT2CYPHER_QUESTION,
    load_reviewed_cypher_fallback,
)
from foodgraph.ingredient_taxonomy import (
    IngredientTaxonomyError,
    load_ingredient_taxonomy_bundle,
)
from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    EmbeddingContractError,
    load_embedding_artifact,
    resolve_query_embedding,
)
from foodgraph.recipe_network import (
    RecipeNetworkCatalog,
    RecipeNetworkValidationError,
    load_recipe_network_bundle,
)
from foodgraph.usda_pantry import USDAPantryError, load_usda_pantry_bundle


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
        external_export, external_manifest = load_recipe_network_bundle(
            ROOT / "data/recipe_network"
        )
        taxonomy_artifact, taxonomy_manifest = load_ingredient_taxonomy_bundle(
            ROOT / "data/ingredient_taxonomy",
            recipe_snapshot_sha256=str(external_manifest["artifact"]["sha256"]),
            product_fixture_sha256=str(manifest["fixture"]["sha256"]),
        )
        usda_rows, usda_manifest = load_usda_pantry_bundle(ROOT / "data/usda_pantry")
        external_catalog = RecipeNetworkCatalog(
            external_export,
            external_manifest,
            products,
            taxonomy_artifact={
                **taxonomy_artifact,
                "snapshot_sha256": taxonomy_manifest["artifact"]["sha256"],
            },
            usda_pantry=usda_rows,
        )
        fixture_sha256 = manifest["fixture"]["sha256"]
        model = DEFAULT_EMBEDDING_MODEL
        rows = load_embedding_artifact(
            ROOT / "data/fixtures/product_embeddings.json",
            expected_codes=(product["code"] for product in products),
            fixture_sha256=fixture_sha256,
            model=model,
        )
        vector, fallback_used = resolve_query_embedding(
            CANONICAL_GRAPHRAG_QUESTION,
            lambda _question: (_ for _ in ()).throw(ConnectionError()),
            fallback_path=ROOT / "data/fixtures/fallbacks.json",
            fixture_sha256=fixture_sha256,
            model=model,
        )
        cypher = load_reviewed_cypher_fallback(
            ROOT / "data/fixtures/fallbacks.json",
            question=CANONICAL_TEXT2CYPHER_QUESTION,
            fixture_sha256=fixture_sha256,
            model=model,
        )
        cases = load_benchmark(
            ROOT / "data/evaluation/benchmark.json",
            fixture_sha256=fixture_sha256,
        )
        results_path = ROOT / "evaluation/reference_results.json"
        results = json.loads(results_path.read_text(encoding="utf-8"))
        if results.get("benchmark_version") != BENCHMARK_VERSION:
            raise ValueError("reference result benchmark version mismatch")
        if results.get("fixture_sha256") != fixture_sha256:
            raise ValueError("reference result fixture mismatch")
        result_cases = results.get("cases")
        expected_case_contracts = {
            (case["id"], case["kind"], case["question"]) for case in cases
        }
        result_case_contracts = (
            {
                (case.get("id"), case.get("kind"), case.get("question"))
                for case in result_cases
                if isinstance(case, dict)
            }
            if isinstance(result_cases, list)
            else set()
        )
        if (
            not isinstance(result_cases, list)
            or len(result_cases) != len(cases)
            or len(result_case_contracts) != len(result_cases)
            or result_case_contracts != expected_case_contracts
        ):
            raise ValueError("reference result case IDs mismatch")
        if results.get("summary") != summarize_results(result_cases):
            raise ValueError("reference result summary is stale or inconsistent")
        metadata = results.get("metadata")
        required_metadata = {
            "generated_at",
            "query_model",
            "embedding_model",
            "execution_mode",
        }
        if not isinstance(metadata, dict) or not all(
            isinstance(metadata.get(key), str) and metadata[key]
            for key in required_metadata
        ):
            raise ValueError("reference result metadata is incomplete")
        benchmark_sha256 = hashlib.sha256(
            (ROOT / "data/evaluation/benchmark.json").read_bytes()
        ).hexdigest()
        evaluator_sha256 = hashlib.sha256(
            (ROOT / "src/foodgraph/evaluation.py").read_bytes()
        ).hexdigest()
        if metadata.get("benchmark_sha256") != benchmark_sha256:
            raise ValueError("reference result benchmark SHA-256 mismatch")
        if metadata.get("evaluator_sha256") != evaluator_sha256:
            raise ValueError("reference result evaluator SHA-256 mismatch")
        if metadata.get("evaluator_version") != EVALUATOR_VERSION:
            raise ValueError("reference result evaluator version mismatch")
        expected_report = render_markdown_report(
            {"summary": results["summary"], "cases": result_cases},
            fixture_sha256=fixture_sha256,
            metadata=metadata,
        )
        if (ROOT / "docs/11_EVALUATION_REPORT.md").read_text(
            encoding="utf-8"
        ) != expected_report:
            raise ValueError("evaluation report does not match reference results")
        summary = results["summary"]
        deck_inspect = (
            ROOT / "presentation/FoodGraph_Competition_Demo.pptx.inspect.ndjson"
        ).read_text(encoding="utf-8")
        expected_deck_score = f"{summary['passed']}/{summary['case_count']}"
        if f'"text":"{expected_deck_score}"' not in deck_inspect:
            raise ValueError("competition deck score does not match reference results")
        by_kind = summary["by_kind"]
        labels = {
            "retrieval": (
                "hybrid retrieval"
                if int(metadata.get("evaluator_version") or 1) >= 2
                else "retrieval"
            )
        }
        expected_breakdown = " · ".join(
            f"{labels.get(kind, kind)} "
            f"{by_kind[kind]['passed']}/{by_kind[kind]['cases']}"
            for kind in ("unsafe", "audit", "agent", "retrieval", "structured")
        )
        if expected_breakdown not in deck_inspect:
            raise ValueError("competition deck breakdown is stale or incomplete")
        replay_paths = sorted((ROOT / "data/agent").glob("*_replay.json"))
        if len(replay_paths) != 2:
            raise ValueError("exactly two reviewed agent replays are required")
        replay_steps = sum(len(load_replay(path)) for path in replay_paths)
        if not fallback_used:
            raise EmbeddingContractError("offline query vector fallback was not used")
        print(
            "FoodGraph artifacts OK: "
            f"products={len(rows)} dimensions={len(vector)} "
            f"model={model} fixture_sha256={fixture_sha256} "
            f"cypher_limit={cypher.rsplit('LIMIT ', 1)[-1]} "
            f"benchmark_case_definitions={len(cases)} "
            f"agent_replays={len(replay_paths)} replay_messages={replay_steps}"
            f" external_recipes={len(external_catalog.rows)}"
            f" linked_recipes={external_catalog.projection['coverage']['recipes_with_match']}"
            f" extension_concepts={external_catalog.projection['coverage']['taxonomy_extension_concepts']}"
            f" vocabulary_resolved={external_catalog.projection['coverage']['vocabulary_resolved_occurrences']}"
            f" usda_resolved={sum(row.get('status') == 'resolved' for row in usda_rows)}"
            f" usda_fixture_sha256={usda_manifest['fixture']['sha256']}"
        )
        return 0
    except (
        OSError,
        DataValidationError,
        EmbeddingContractError,
        RecipeNetworkValidationError,
        IngredientTaxonomyError,
        USDAPantryError,
        ValueError,
    ) as error:
        print(f"FoodGraph artifact validation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
