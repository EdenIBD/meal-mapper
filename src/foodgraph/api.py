"""Local, secret-safe HTTP adapter for the FoodGraph demo contracts."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Path as APIPath, Query as APIQuery, Request, Response, UploadFile, File, Form
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool

from foodgraph.agent import (
    OpenAIChatEndpoint,
    ReplayChatEndpoint,
    StepBudgetExceeded,
    load_replay,
    run_agent_loop,
)
from foodgraph.agent_tools import TOOL_SCHEMAS, build_runtime_tools
from foodgraph.activity_history import activity_snapshot_result, json_safe
from foodgraph.audit import (
    AUDIT_QUERY,
    EvidenceNotFound,
    fetch_allergen_evidence,
    render_direct_audit,
)
from foodgraph.config import Settings
from foodgraph.conversation import (
    SESSION_ID_PATTERN,
    ConversationError,
    ConversationSessionStore,
    UnsupportedReplayFollowup,
    compact_history_messages,
    resolve_contextual_followup,
)
from foodgraph.data import load_fixture_bundle
from foodgraph.evidence import AUDIT_TOOL, SEARCH_TOOL, RunContract
from foodgraph.graph import (
    count_mismatches,
    expected_recipe_counts,
    graph_counts,
    load_named_queries,
    open_driver,
    recipe_graph_counts,
    schema_status,
    vector_dimensions,
    verify_runtime,
)
from foodgraph.identity import (
    AuthenticationRequired,
    IdentityConflict,
    IdentityError,
    IdentityStore,
    OwnershipRequired,
)
from foodgraph.query import (
    CANONICAL_TEXT2CYPHER_QUESTION,
    generate_cypher,
    load_reviewed_cypher_fallback,
    run_text2cypher,
)
from foodgraph.retrieval import (
    CANONICAL_GRAPHRAG_QUESTION,
    format_embedding_input,
    render_grounded_answer,
    resolve_query_embedding,
    retrieve_grounded_context,
    retrieve_lexical_context,
    retrieve_semantic_context,
    normalize_direct_product_search,
)
from foodgraph.recipes import (
    RecipeIngredientUnavailable,
    RecipeService,
    load_recipe_bundle,
)
from foodgraph.recipe_network import (
    MATCHER_VERSION,
    RecipeNetworkCatalog,
    expected_recipe_network_counts,
    load_recipe_network_bundle,
    recipe_network_graph_counts,
)
from foodgraph.ingredient_taxonomy import (
    ingredient_taxonomy_graph_counts,
    load_ingredient_taxonomy_bundle,
)
from foodgraph.usda_pantry import load_usda_pantry_bundle, usda_pantry_graph_counts
from foodgraph.voice import ElevenLabsVoiceProvider, VoiceAnswerFormatter, VoiceProviderError, voice_settings


ROOT = Path(__file__).resolve().parents[2]
DISCLAIMER = (
    "FoodGraph uses a captured, crowdsourced Open Food Facts snapshot. Missing "
    "declarations do not prove physical absence; this is not medical or allergy advice."
)
_BREAKFAST_TERMS = ("breakfast", "cereal", "porridge", "muesli", "granola", "spread")
DEFAULT_AGENT_QUESTION = (
    "Find a relevant chocolate spread and prove one declared-allergen claim."
)

_AUDIT_WITHHELD_MESSAGES = {
    "product_not_found": "This product is not present in the active snapshot, so FoodGraph cannot verify the claim.",
    "allergen_not_declared": "This snapshot has no declared marker for that allergen on this product. Missing declarations do not prove physical absence.",
    "provenance_missing": "FoodGraph found the declared marker but cannot complete its source-and-time provenance trail.",
}


def _withheld_audit(code: str, allergen_tag: str, reason: str) -> dict[str, Any]:
    return {
        "status": "withheld",
        "target": {"code": code, "allergen_tag": allergen_tag},
        "reason": {"code": reason, "message": _AUDIT_WITHHELD_MESSAGES[reason]},
        "traversal": {"cypher": AUDIT_QUERY, "read_only": True, "executed": False},
        "disclaimer": DISCLAIMER,
    }


def _configured_models(
    settings: Settings, environ: Mapping[str, str]
) -> tuple[str, str]:
    query_model = environ.get("FOODGRAPH_QUERY_MODEL") or "gemma4:4b"
    agent_model = (
        environ.get("FOODGRAPH_AGENT_MODEL") or settings.llm_model or query_model
    )
    return query_model, agent_model


def _needs_live_clarification(question: str) -> bool:
    """Keep a vague Romanian request conversational without inventing evidence."""

    normalized = " ".join(question.casefold().split()).rstrip(".?!")
    return (
        len(normalized.split()) <= 4
        and normalized.startswith(("vreau ", "doresc ", "as vrea ", "aș vrea "))
    )


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1_000)


class QueryRequest(QuestionRequest):
    model_config = ConfigDict(extra="forbid")


class AuditRequest(BaseModel):
    code: str = Field(pattern=r"^[0-9]{8,14}$")
    allergen_tag: str = Field(min_length=4, max_length=100, pattern=r"^en:")


class AgentRequest(BaseModel):
    scenario: Literal["search-audit"]
    mode: Literal["replay", "live"]
    question: str | None = Field(default=None, min_length=1, max_length=1_000)

    @model_validator(mode="after")
    def require_live_question(self) -> AgentRequest:
        if self.mode == "live" and not (self.question and self.question.strip()):
            raise ValueError("live agent question is required")
        return self


class ConversationTurnRequest(BaseModel):
    session_id: str | None = Field(
        default=None,
        min_length=16,
        max_length=64,
        pattern=SESSION_ID_PATTERN,
    )
    mode: Literal["replay", "live"]
    question: str = Field(min_length=1, max_length=1_000)
    channel: Literal["text", "voice"] = "text"
    language: str = Field(default="en", min_length=2, max_length=16)
    private_call: bool = False

    @model_validator(mode="after")
    def validate_private_call(self) -> ConversationTurnRequest:
        if self.private_call and self.channel != "voice":
            raise ValueError("private_call is only available for voice turns")
        return self


class RecipeComposeRequest(BaseModel):
    servings: int = Field(default=1, ge=1, le=12)
    selections: dict[str, str] = Field(default_factory=dict)
    excluded_declared_allergens: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    @model_validator(mode="after")
    def validate_recipe_controls(self) -> RecipeComposeRequest:
        if len(self.selections) > 20:
            raise ValueError("too many recipe selections")
        if any(not value.replace("-", "").isalnum() for value in self.selections):
            raise ValueError("invalid recipe slot id")
        if any(
            not code.isdigit() or not 8 <= len(code) <= 14
            for code in self.selections.values()
        ):
            raise ValueError("invalid recipe product code")
        return self


class RecipeGenerateRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=500)
    diet: Literal[
        "balanced",
        "high-protein",
        "high-fibre",
        "low-sugar",
        "plant-based",
        "vegetarian",
        "quick",
    ] = "balanced"
    servings: int = Field(default=1, ge=1, le=12)
    excluded_declared_allergens: list[str] = Field(
        default_factory=list,
        max_length=20,
    )


class RegistrationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=256)
    display_name: str = Field(min_length=2, max_length=80)
    remember: bool = True


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    remember: bool = True


class SettingsRequest(BaseModel):
    preferences: dict[str, Any] = Field(default_factory=dict)


class UserRecipeRequest(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(default="", max_length=1_000)
    body: dict[str, Any] = Field(default_factory=dict)
    source: dict[str, Any] = Field(default_factory=dict)


def _clean_question(question: str) -> str:
    value = question.strip()
    if not value:
        raise ValueError("question must not be blank")
    return value


def _same_question(question: str, expected: str) -> bool:
    normalized = " ".join(question.split()).casefold()
    reviewed = " ".join(expected.split()).casefold()
    return normalized == reviewed


def _public_fallback_reason(reason: str | None) -> str | None:
    if not reason:
        return None
    if reason.startswith("generation unavailable"):
        return "Live generation was unavailable; the reviewed fallback was used."
    if reason.startswith("generated query rejected"):
        return "The generated query failed the read-only validator; the reviewed fallback was used."
    return "The generated query failed a safety gate; the reviewed fallback was used."


def load_public_evaluation_report(
    root: Path,
    *,
    fixture_sha256: str,
) -> dict[str, Any]:
    """Load the versioned benchmark through a small, browser-safe contract."""

    path = root / "evaluation/reference_results.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, Mapping):
        raise ValueError("evaluation report must be an object")
    if document.get("fixture_sha256") != fixture_sha256:
        raise ValueError("evaluation report does not match the active fixture")

    summary = document.get("summary")
    metadata = document.get("metadata")
    cases = document.get("cases")
    if not isinstance(summary, Mapping):
        raise ValueError("evaluation report is missing its summary")
    if not isinstance(metadata, Mapping):
        raise ValueError("evaluation report is missing its metadata")
    if not isinstance(cases, list):
        raise ValueError("evaluation report is missing its cases")

    by_kind = summary.get("by_kind")
    retrieval = summary.get("retrieval")
    if not isinstance(by_kind, Mapping) or not isinstance(retrieval, Mapping):
        raise ValueError("evaluation report summary is incomplete")

    public_kinds: dict[str, dict[str, Any]] = {}
    for kind, result in by_kind.items():
        if not isinstance(result, Mapping):
            continue
        public_kinds[str(kind)] = {
            "cases": int(result.get("cases", 0)),
            "passed": int(result.get("passed", 0)),
            "pass_rate": float(result.get("pass_rate", 0.0)),
        }

    retrieval_diagnostics: list[dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, Mapping) or case.get("kind") != "retrieval":
            continue
        retrieval_diagnostics.append(
            {
                "id": str(case.get("id", "")),
                "anchor_code": str(case.get("anchor_code", "")),
                "anchor_in_vector": case.get("anchor_in_vector"),
                "anchor_vector_rank": case.get("anchor_vector_rank"),
                "anchor_vector_score": case.get("anchor_vector_score"),
                "anchor_hybrid_rank": case.get("anchor_hybrid_rank"),
                "anchor_semantic_score": case.get("anchor_semantic_score"),
                "anchor_lexical_score": case.get("anchor_lexical_score"),
                "anchor_combined_score": case.get("anchor_combined_score"),
            }
        )

    failed_cases: list[dict[str, Any]] = []
    public_failure_reasons = {
        "embedding_generation_failed",
        "no_graph_results",
        "graph_precision_regressed",
        "source_coverage_incomplete",
        "anchor_missing_vector",
        "anchor_missing_graph",
    }
    for case in cases:
        if not isinstance(case, Mapping) or case.get("passed") is not False:
            continue
        reasons = case.get("failure_reasons")
        safe_reasons = (
            [
                str(reason)
                for reason in reasons
                if isinstance(reason, str) and reason in public_failure_reasons
            ]
            if isinstance(reasons, list)
            else []
        )
        failed_cases.append(
            {
                "id": str(case.get("id", "")),
                "kind": str(case.get("kind", "")),
                "question": str(case.get("question", "")),
                "anchor_code": case.get("anchor_code"),
                "category_tag": case.get("category_tag"),
                "vector_constraint_precision": case.get("vector_constraint_precision"),
                "graph_constraint_precision": case.get("graph_constraint_precision"),
                "graph_source_coverage": case.get("graph_source_coverage"),
                "anchor_in_vector": case.get("anchor_in_vector"),
                "anchor_in_graph": case.get("anchor_in_graph"),
                "vector_result_count": case.get("vector_result_count"),
                "graph_result_count": case.get("graph_result_count"),
                "failure_reasons": safe_reasons or ["anchor_requirement_not_met"],
            }
        )

    return {
        "benchmark_version": int(document.get("benchmark_version", 0)),
        "fixture_sha256": fixture_sha256,
        "generated_at": str(metadata.get("generated_at", "")),
        "query_model": str(metadata.get("query_model", "")),
        "embedding_model": str(metadata.get("embedding_model", "")),
        "execution_mode": str(metadata.get("execution_mode", "")),
        "benchmark_sha256": str(metadata.get("benchmark_sha256", "")),
        "evaluator_sha256": str(metadata.get("evaluator_sha256", "")),
        "evaluator_version": int(metadata.get("evaluator_version", 1)),
        "summary": {
            "case_count": int(summary.get("case_count", 0)),
            "passed": int(summary.get("passed", 0)),
            "failed": int(summary.get("failed", 0)),
            "pass_rate": float(summary.get("pass_rate", 0.0)),
            "by_kind": public_kinds,
            "retrieval": {
                "mean_vector_constraint_precision": float(
                    retrieval.get("mean_vector_constraint_precision", 0.0)
                ),
                "mean_graph_constraint_precision": float(
                    retrieval.get("mean_graph_constraint_precision", 0.0)
                ),
                "mean_graph_source_coverage": float(
                    retrieval.get("mean_graph_source_coverage", 0.0)
                ),
            },
        },
        "retrieval_diagnostics": retrieval_diagnostics,
        "failed_cases": failed_cases,
    }


class FoodGraphRuntime:
    """One process-local driver/client bundle shared by synchronous handlers."""

    def __init__(self, root: Path = ROOT) -> None:
        from openai import OpenAI

        self.root = root
        self.settings = Settings.from_env(root)
        self.products, self.manifest = load_fixture_bundle(root / "data/fixtures")
        self.recipes, self.recipe_manifest = load_recipe_bundle(
            root / "data/recipes",
            products=self.products,
            product_fixture_sha256=str(self.manifest["fixture"]["sha256"]),
        )
        self.recipe_service = RecipeService(
            recipes=self.recipes,
            recipe_manifest=self.recipe_manifest,
            products=self.products,
            product_manifest=self.manifest,
        )
        recipe_network_export, self.recipe_network_manifest = (
            load_recipe_network_bundle(root / "data/recipe_network")
        )
        self.taxonomy_artifact, self.taxonomy_manifest = (
            load_ingredient_taxonomy_bundle(
                root / "data/ingredient_taxonomy",
                recipe_snapshot_sha256=str(
                    self.recipe_network_manifest["artifact"]["sha256"]
                ),
                product_fixture_sha256=str(self.manifest["fixture"]["sha256"]),
            )
        )
        catalog_taxonomy = {
            **self.taxonomy_artifact,
            "snapshot_sha256": self.taxonomy_manifest["artifact"]["sha256"],
        }
        self.usda_pantry, self.usda_pantry_manifest = load_usda_pantry_bundle(
            root / "data/usda_pantry"
        )
        recipe_image_manifest_path = (
            root / "data/recipe_network/recipe-images.json"
        )
        recipe_image_manifest = (
            json.loads(recipe_image_manifest_path.read_text(encoding="utf-8"))
            if recipe_image_manifest_path.exists()
            else {}
        )
        self.recipe_network_catalog = RecipeNetworkCatalog(
            recipe_network_export,
            self.recipe_network_manifest,
            self.products,
            recipe_image_manifest,
            catalog_taxonomy,
            self.usda_pantry,
        )
        self.driver = open_driver(self.settings)
        self.client = None
        try:
            self.neo4j = verify_runtime(self.driver, self.settings.database)
            self.schema = schema_status(self.driver, self.settings.database)
            lexical_index = self.schema.get("lexical_index")
            if lexical_index is None or lexical_index.get("state") != "ONLINE":
                raise ValueError("product lexical index is not ONLINE")
            self.counts = graph_counts(self.driver, self.settings.database)
            self.recipe_counts = recipe_graph_counts(
                self.driver,
                self.settings.database,
            )
            recipe_mismatches = count_mismatches(
                self.recipe_counts,
                expected_recipe_counts(self.recipes),
            )
            if recipe_mismatches:
                raise ValueError(
                    "recipe graph does not match the committed fixture: "
                    + "; ".join(recipe_mismatches)
                )
            self.external_recipe_counts = recipe_network_graph_counts(
                self.driver,
                self.settings.database,
            )
            self.usda_pantry_counts = usda_pantry_graph_counts(
                self.driver, self.settings.database
            )
            expected_usda_resolved = sum(
                row.get("status") == "resolved" for row in self.usda_pantry
            )
            if (
                self.usda_pantry_counts["sources"] != 1
                or self.usda_pantry_counts["ingredients"] != expected_usda_resolved
                or self.usda_pantry_counts["concept_links"] != expected_usda_resolved
            ):
                raise ValueError("USDA pantry graph does not match the committed fixture")
            self.taxonomy_counts = ingredient_taxonomy_graph_counts(
                self.driver,
                self.settings.database,
            )
            external_mismatches = count_mismatches(
                self.external_recipe_counts,
                expected_recipe_network_counts(
                    self.recipe_network_catalog.projection
                ),
            )
            expected_external_sha = str(
                self.recipe_network_manifest["artifact"]["sha256"]
            )
            if self.external_recipe_counts["snapshot_sha256"] != expected_external_sha:
                external_mismatches.append(
                    "RecipeNetworkSource snapshot SHA-256 does not match the committed fixture"
                )
            if external_mismatches:
                raise ValueError(
                    "Wikibooks graph does not match the committed fixture: "
                    + "; ".join(external_mismatches)
                )
            expected_taxons = len(self.taxonomy_artifact["entries"])
            expected_parent_edges = sum(
                len(entry["parents"]) for entry in self.taxonomy_artifact["entries"]
            )
            expected_taxonomy_sha = str(
                self.taxonomy_manifest["artifact"]["sha256"]
            )
            if self.taxonomy_counts != {
                "taxons": expected_taxons,
                "parent_edges": expected_parent_edges,
                "snapshot_sha256": expected_taxonomy_sha,
                "invalid_taxons": 0,
                "unscoped_extension_taxons": 0,
                "invalid_extension_links": 0,
                "product_to_taxon": 0,
                "contains_taxon": 0,
                "extension_facts": 0,
            }:
                raise ValueError(
                    "ingredient taxonomy extension graph does not match "
                    "the committed snapshot"
                )
            self.offline = os.environ.get("FOODGRAPH_OFFLINE", "0") == "1"
            self.query_model, self.agent_model = _configured_models(
                self.settings, os.environ
            )
            if not self.offline and self.settings.llm_endpoint:
                self.client = OpenAI(
                    base_url=self.settings.llm_endpoint,
                    api_key=self.settings.llm_api_key or "not-required",
                    timeout=90,
                    max_retries=0,
                )

            self.fixture_hash = str(self.manifest["fixture"]["sha256"])
            self.fallback_path = root / "data/fixtures/fallbacks.json"
            self.reviewed_cypher = load_reviewed_cypher_fallback(
                self.fallback_path,
                question=CANONICAL_TEXT2CYPHER_QUESTION,
                fixture_sha256=self.fixture_hash,
                model=self.settings.embedding_model,
            )
            self.neighborhood_query = load_named_queries()["product_neighborhood"]
            self.breakfast_tags = sorted(
                {
                    str(tag)
                    for product in self.products
                    for tag in product["categories_tags"]
                    if any(term in str(tag) for term in _BREAKFAST_TERMS)
                }
            )
            if not self.breakfast_tags:
                raise ValueError("fixture has no reviewed breakfast category tags")
            self.allergen_tags = sorted(
                {
                    str(tag)
                    for product in self.products
                    for tag in product["allergens_tags"]
                }
            )
            self.category_tags = sorted(
                {
                    str(tag)
                    for product in self.products
                    for tag in product["categories_tags"]
                }
            )
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
        self.driver.close()

    def _embed_question(self, question: str) -> Sequence[float]:
        if self.client is None:
            raise ConnectionError("live embedding is unavailable")
        response = self.client.embeddings.create(
            model=self.settings.embedding_model,
            input=format_embedding_input(
                question, model=self.settings.embedding_model, task="query"
            ),
        )
        return response.data[0].embedding

    def meta(self) -> dict[str, Any]:
        vector = self.schema.get("vector_index")
        lexical = self.schema.get("lexical_index")
        graph_nodes = (
            sum(self.counts["nodes"].values())
            + sum(self.recipe_counts["nodes"].values())
            + sum(self.external_recipe_counts["nodes"].values())
            + self.taxonomy_counts["taxons"]
            + self.usda_pantry_counts["ingredients"]
            + self.usda_pantry_counts["sources"]
            + 1
        )
        graph_relationships = (
            sum(self.counts["relationships"].values())
            + sum(self.recipe_counts["relationships"].values())
            + sum(self.external_recipe_counts["relationships"].values())
            + self.taxonomy_counts["taxons"]
            + self.taxonomy_counts["parent_edges"]
            + self.usda_pantry_counts["concept_links"]
            + self.usda_pantry_counts["ingredients"]
        )
        bridge_rows = self.recipe_network_catalog.projection["matches"]
        return {
            "database": self.settings.database,
            "neo4j": self.neo4j,
            "fixture": {
                "snapshot_id": self.manifest["snapshot_id"],
                "captured_at": self.manifest["captured_at"],
                "sha256": self.fixture_hash,
                "product_count": len(self.products),
            },
            "graph": {
                "nodes": graph_nodes,
                "relationships": graph_relationships,
                "vector_index": None
                if vector is None
                else {
                    "name": vector.get("name"),
                    "state": vector.get("state"),
                    "dimensions": vector_dimensions(vector),
                },
                "recipes": self.recipe_counts["nodes"]["Recipe"],
            },
            "recipe_fixture": {
                "sha256": self.recipe_manifest["fixture"]["sha256"],
                "recipe_count": len(self.recipes),
            },
            "external_recipe_fixture": {
                "sha256": self.recipe_network_manifest["artifact"]["sha256"],
                "recipe_count": len(self.recipe_network_catalog.rows),
                "source": {
                    key: self.recipe_network_catalog.projection["source"][key]
                    for key in ("name", "url", "license", "retrieved_at")
                },
                "coverage": dict(self.recipe_network_catalog.projection["coverage"]),
                "taxonomy_extension": {
                    "explicit_extension": True,
                    "product_observed": False,
                    "sha256": self.taxonomy_manifest["artifact"]["sha256"],
                    "source": dict(self.taxonomy_artifact["source"]),
                    "binding": dict(self.taxonomy_artifact["binding"]),
                    "taxon_count": self.taxonomy_counts["taxons"],
                    "relationship": "MATCHES_OFF_TAXON",
                },
                "bridge": {
                    "mode": "audited lexical + reviewed semantic",
                    "matcher_version": MATCHER_VERSION,
                    "lexical_links": sum(
                        row["channel"] == "lexical" for row in bridge_rows
                    ),
                    "semantic_links": sum(
                        row["channel"] == "semantic" for row in bridge_rows
                    ),
                    "reviewed_links": sum(bool(row["reviewed"]) for row in bridge_rows),
                },
            },
            "usda_pantry_fixture": {
                "sha256": self.usda_pantry_manifest["fixture"]["sha256"],
                "ingredient_count": len(self.usda_pantry),
                "resolved_count": self.usda_pantry_counts["ingredients"],
                "unresolved_count": len(self.usda_pantry) - self.usda_pantry_counts["ingredients"],
                "source": dict(self.usda_pantry_manifest["source"]),
            },
            "retrieval": {
                "mode": "hybrid lexical + semantic + graph",
                "lexical_index": (
                    "unavailable" if lexical is None else str(lexical.get("state"))
                ),
                "semantic_index": (
                    "unavailable" if vector is None else str(vector.get("state"))
                ),
                "lexical_weight": 0.25,
                "semantic_weight": 1.0,
            },
            "models": {
                "query": self.query_model,
                "embedding": self.settings.embedding_model,
                "agent": self.agent_model,
            },
            "live_model_configured": self.client is not None and bool(self.agent_model),
            "mode": "offline" if self.offline else "live-with-safe-fallbacks",
            "disclaimer": DISCLAIMER,
        }

    def questions(self) -> dict[str, Any]:
        audit_product = next(
            product for product in self.products if product["allergens_tags"]
        )
        allergen_tag = str(audit_product["allergens_tags"][0])
        return {
            "search": CANONICAL_GRAPHRAG_QUESTION,
            "text2cypher": CANONICAL_TEXT2CYPHER_QUESTION,
            "audit": {
                "question": "How do we know this allergen claim, and when was it captured?",
                "code": str(audit_product["code"]),
                "allergen_tag": allergen_tag,
            },
            "agent": DEFAULT_AGENT_QUESTION,
        }

    def evaluation_report(self) -> dict[str, Any]:
        return load_public_evaluation_report(
            self.root,
            fixture_sha256=self.fixture_hash,
        )

    def recipe_catalog(self) -> dict[str, Any]:
        return self.recipe_service.catalog()

    def external_recipe_catalog(
        self,
        *,
        query: str = "",
        diet: str = "",
        limit: int = 24,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self.recipe_network_catalog.search(
            query=query,
            diet=diet,
            limit=limit,
            offset=offset,
        )

    def compose_recipe(
        self,
        recipe_id: str,
        *,
        servings: int,
        selections: Mapping[str, str],
        excluded_declared_allergens: Sequence[str],
    ) -> dict[str, Any]:
        return self.recipe_service.compose(
            recipe_id,
            servings=servings,
            selections=selections,
            excluded_declared_allergens=excluded_declared_allergens,
        )

    def generate_recipe(
        self,
        *,
        prompt: str,
        diet: str,
        servings: int,
        excluded_declared_allergens: Sequence[str],
    ) -> dict[str, Any]:
        return self.recipe_service.generate(
            prompt=prompt,
            diet=diet,
            servings=servings,
            excluded_declared_allergens=excluded_declared_allergens,
            client=self.client,
            model=self.agent_model,
        )

    def search(self, question: str) -> dict[str, Any]:
        question = _clean_question(question)
        retrieval_question = normalize_direct_product_search(question)
        try:
            vector, fallback_used = resolve_query_embedding(
                retrieval_question,
                self._embed_question,
                fallback_path=self.fallback_path,
                fixture_sha256=self.fixture_hash,
                model=self.settings.embedding_model,
            )
        except RuntimeError:
            vector = None
            fallback_used = True
        if vector is None:
            context = retrieve_lexical_context(
                self.driver,
                question=retrieval_question,
                database=self.settings.database,
                available_allergen_tags=self.allergen_tags,
                available_category_tags=self.category_tags,
            )
            mode = "offline-lexical"
        elif _same_question(retrieval_question, CANONICAL_GRAPHRAG_QUESTION):
            context = retrieve_grounded_context(
                self.driver,
                question=retrieval_question,
                query_embedding=vector,
                breakfast_category_tags=self.breakfast_tags,
                database=self.settings.database,
                fallback_used=fallback_used,
            )
            mode = "reviewed-fallback" if fallback_used else "live"
        else:
            context = retrieve_semantic_context(
                self.driver,
                question=retrieval_question,
                query_embedding=vector,
                database=self.settings.database,
                available_allergen_tags=self.allergen_tags,
                available_category_tags=self.category_tags,
            )
            mode = "live"
        grounded = render_grounded_answer(context)
        return {
            "question": question,
            "mode": mode,
            "fallback_used": fallback_used,
            "answer": grounded["answer"],
            "candidates": context["candidates"],
            "citations": {
                "product_codes": grounded["cited_product_codes"],
                "fact_ids": grounded["cited_fact_ids"],
                "sources": grounded["sources"],
            },
            "applied_filters": context["applied_filters"],
            "retrieval_mode": str(
                context.get("applied_filters", {}).get(
                    "retrieval_mode",
                    "reviewed-constraints"
                    if _same_question(question, CANONICAL_GRAPHRAG_QUESTION)
                    else "hybrid-exploration",
                )
            ),
            "disclaimer": DISCLAIMER,
        }

    def explorer_products(
        self,
        query: str,
        *,
        entity_type: Literal["product", "brand", "ingredient", "allergen"],
        limit: int,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Bounded fixture search for manual graph exploration; no free-form Cypher."""
        term = query.strip().casefold()
        if entity_type == "product":
            matching_products = [
                product for product in self.products
                if not term or term in str(product["code"]).casefold() or term in str(product.get("product_name") or "").casefold()
            ]
            entries = [
                {
                    "code": str(product["code"]),
                    "product": str(product.get("product_name") or product["code"]),
                    "brands": [str(tag) for tag in product.get("brands_tags") or []],
                    "declared_allergens": [str(tag) for tag in product.get("allergens_tags") or []],
                    "nutriscore": product.get("nutriscore_grade"),
                    "image_url": product.get("image_front_url"),
                    "entity_label": "Product",
                    "product_count": 1,
                }
                for product in matching_products
            ]
        else:
            field = {"brand": "brands_tags", "ingredient": "ingredients_tags", "allergen": "allergens_tags"}[entity_type]
            grouped: dict[str, list[Mapping[str, Any]]] = {}
            for product in self.products:
                for value in product.get(field) or []:
                    key = str(value).replace("-", " ").casefold()
                    if not term or term in key.casefold():
                        grouped.setdefault(key, []).append(product)
            entries = []
            for value, products in grouped.items():
                representative = sorted(products, key=lambda item: str(item.get("product_name") or item["code"]).casefold())[0]
                entries.append(
                    {
                        "code": str(representative["code"]),
                        "product": value,
                        "brands": [f"{len(products)} linked product{'s' if len(products) != 1 else ''}"],
                        "declared_allergens": [],
                        "nutriscore": None,
                        "image_url": representative.get("image_front_url"),
                        "entity_label": entity_type.title(),
                        "product_count": len(products),
                    }
                )
            entries.sort(key=lambda item: str(item["product"]).casefold())
        results = entries[offset : offset + limit]
        return {
            "query": query,
            "entity_type": entity_type,
            "results": results,
            "total": len(entries),
            "offset": offset,
            "has_more": offset + len(results) < len(entries),
        }

    def text2cypher(self, question: str) -> dict[str, Any]:
        question = _clean_question(question)
        model = self.query_model

        def generator(value: str) -> str:
            if self.client is None:
                raise ConnectionError("live generation is unavailable")
            return generate_cypher(self.client, model=model, question=value)

        result = run_text2cypher(
            self.driver,
            question=question,
            generator=generator,
            database=self.settings.database,
            reviewed_fallback=self.reviewed_cypher,
            display=None,
        )
        rejected = bool(result.get("error"))
        validation_error = (result.get("validation") or {}).get("error")
        return {
            "question": question,
            "mode": "reviewed-fallback" if result["fallback_used"] else "live",
            "model": model,
            "generation_mode": "schema-guided-plan-with-strict-direct-fallback",
            "generated_cypher": result.get("generated_cypher"),
            "executed_cypher": None if rejected else result["cypher"],
            "validation": result["validation"],
            "explain": result["explain"],
            "rows": result["rows"],
            "error": "No query was executed because the generated candidate failed a safety gate."
            if rejected
            else None,
            "fallback_used": result["fallback_used"],
            "fallback_reason": _public_fallback_reason(result.get("fallback_reason")),
            "rejection_reason": str(validation_error)
            if rejected and validation_error
            else "Generation or EXPLAIN failed; nothing was executed."
            if rejected
            else None,
        }

    def audit(self, code: str, allergen_tag: str) -> dict[str, Any]:
        product = next(
            (item for item in self.products if str(item["code"]) == code), None
        )
        if product is None:
            return _withheld_audit(code, allergen_tag, "product_not_found")
        declared_allergens = list(product.get("allergens_tags") or [])
        if allergen_tag not in declared_allergens:
            return _withheld_audit(code, allergen_tag, "allergen_not_declared")
        try:
            evidence = fetch_allergen_evidence(
                self.driver,
                code=code,
                allergen_tag=allergen_tag,
                database=self.settings.database,
            )
        except EvidenceNotFound:
            return _withheld_audit(code, allergen_tag, "provenance_missing")
        shaped = evidence.as_dict()
        return {
            "status": "verified",
            "target": {"code": code, "allergen_tag": allergen_tag},
            "answer": render_direct_audit(evidence),
            "evidence": shaped,
            "candidate": {
                "code": code,
                "product": str(product["product_name"]),
                "nutriscore": product.get("nutriscore_grade"),
                "image_url": product.get("image_front_url"),
                "score": None,
                "brands": list(product.get("brands_tags") or []),
                "declared_allergens": list(product.get("allergens_tags") or []),
                "evidence": [
                    {
                        "fact_id": shaped["fact_id"],
                        "predicate": "declares_allergen",
                        "value": shaped["declared_allergen"],
                        "source_id": f"off:{code}@{shaped['source_modified_at']}",
                        "source_field": shaped["source_field"],
                        "source_url": shaped["source_url"],
                        "captured_at": shaped["captured_at"],
                        "source_agent": shaped["source_agent"],
                        "confidence": shaped["confidence"],
                        "confidence_kind": shaped["confidence_kind"],
                    }
                ],
            },
            "traversal": {"cypher": AUDIT_QUERY, "read_only": True, "executed": True},
            "disclaimer": DISCLAIMER,
        }

    def agent(
        self,
        scenario: str,
        mode: str,
        question: str | None = None,
        *,
        messages: Sequence[Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if scenario != "search-audit" or mode not in {"replay", "live"}:
            raise ValueError("unsupported agent scenario")

        if mode == "live":
            if self.client is None:
                raise RuntimeError("live agent model is unavailable")
            if question is None:
                raise ValueError("live agent question is required")
            question = _clean_question(question)
            endpoint = OpenAIChatEndpoint(self.client, model=self.agent_model)
        else:
            question = DEFAULT_AGENT_QUESTION
            endpoint = ReplayChatEndpoint(
                load_replay(self.root / "data/agent/search_audit_replay.json")
            )
        tools = build_runtime_tools(
            driver=self.driver,
            database=self.settings.database,
            products=self.products,
            fixture_sha256=self.fixture_hash,
            embedding_model=self.settings.embedding_model,
            fallback_path=self.fallback_path,
            embed_question=self._embed_question,
            use_live_embeddings=mode == "live",
        )
        run = run_agent_loop(
            endpoint,
            question=question,
            messages=[
                *(dict(message) for message in (messages or ())),
                {"role": "user", "content": question},
            ],
            tools=TOOL_SCHEMAS,
            registry=tools.registry,
            contract=RunContract(
                required_tools=(SEARCH_TOOL, AUDIT_TOOL),
                require_source=True,
                tool_questions=(
                    ((SEARCH_TOOL, CANONICAL_GRAPHRAG_QUESTION),)
                    if mode == "replay"
                    else ()
                ),
            ),
            max_steps=6,
        )
        return {
            "scenario": scenario,
            "mode": mode,
            "question": question,
            "content": run["content"],
            "trace": run["trace"],
            "steps": run["steps"],
            "certificate": run["certificate"],
        }

    def conversation_turn(
        self,
        *,
        mode: str,
        question: str,
        turns: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        """Run one contextual turn without granting the model new authority."""

        question = _clean_question(question)
        catalog_response = self._offline_catalog_response(question)
        if catalog_response is not None:
            return catalog_response
        contextual = resolve_contextual_followup(
            question=question,
            turns=turns,
            products=self.products,
            audit_claim=lambda code, allergen: self.audit(code, allergen),
        )
        if contextual is not None:
            return contextual
        if mode == "replay" and turns:
            raise UnsupportedReplayFollowup(
                "This follow-up is not part of the deterministic replay. "
                "Use a source, allergen-filter or first-two comparison follow-up, "
                "or start a Live model conversation."
            )
        if mode == "replay" and not _same_question(question, DEFAULT_AGENT_QUESTION):
            raise UnsupportedReplayFollowup(
                "The offline demo starts with the reviewed question shown in the "
                "composer. Restore that question; arbitrary first questions require "
                "a configured local model."
            )
        if mode == "live" and _needs_live_clarification(question):
            if self.client is None:
                raise RuntimeError("live agent model is unavailable")
            response = self.client.chat.completions.create(
                model=self.agent_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Reply in Romanian with one short clarification "
                            "question. Do not make any factual, nutrition, "
                            "allergen, safety, or product-availability claim."
                        ),
                    },
                    {"role": "user", "content": question},
                ],
                temperature=0,
            )
            content = str(response.choices[0].message.content or "").strip()
            if len(content) < 30 or "?" not in content or len(content) > 400:
                content = (
                    "Ce fel de produs cu lapte cauți sau ce informație vrei să "
                    "verific în datele locale?"
                )
            return {
                "scenario": "search-audit",
                "mode": mode,
                "question": question,
                "content": content,
                "trace": [],
                "steps": 1,
                "certificate": {
                    "grounding_check": "clarification requested; no factual claim",
                    "answer_mode": "clarification",
                    "audited_claims": [],
                    "tools_used": [],
                    "product_ids": [],
                    "fact_ids": [],
                    "sources": [],
                    "fallback_used": False,
                    "steps": 1,
                    "cypher": None,
                },
                "context_resolution": "live-clarification",
            }
        history = compact_history_messages(turns) if mode == "live" else []
        response = self.agent(
            "search-audit",
            mode,
            question,
            messages=history,
        )
        response["context_resolution"] = (
            "bounded-live-history" if history else "new-search-audit"
        )
        return response

    def _offline_catalog_response(self, question: str) -> dict[str, Any] | None:
        """Answer small catalog questions without pretending an offline replay is a live LLM."""

        normalized = " ".join(question.casefold().split())
        # Romanian diacritics are optional in the speech transcript.
        simplified = (
            normalized.replace("ă", "a").replace("â", "a").replace("î", "i")
            .replace("ș", "s").replace("ş", "s").replace("ț", "t").replace("ţ", "t")
        )
        source = {
            "url": str(self.manifest.get("source_url") or "https://world.openfoodfacts.org/"),
            "captured_at": str(self.manifest.get("captured_at") or ""),
        }
        certificate = {
            "grounding_check": "passed",
            "tools_used": ["snapshot_catalog"],
            "product_ids": [],
            "fact_ids": [],
            "sources": [source],
            "fallback_used": True,
            "steps": 1,
        }
        if re.search(r"\b(tipuri|categorii|ce produse|ce fel de produse|produse aveti|produse avem)\b", simplified):
            counts: Counter[str] = Counter()
            for product in self.products:
                for tag in product.get("categories_tags") or ():
                    label = str(tag).removeprefix("en:").replace("-", " ")
                    if label:
                        counts[label] += 1
            categories = [f"{label} ({count})" for label, count in counts.most_common(8)]
            return {
                "scenario": "snapshot-product-categories",
                "mode": "replay",
                "question": question,
                "content": (
                    f"FoodGraph are {len(self.products)} produse în snapshotul verificat. "
                    "Tipurile cele mai frecvente sunt: " + ", ".join(categories) + ". "
                    "Pot căuta apoi un tip sau un ingredient concret."
                ),
                "trace": [],
                "steps": 1,
                "certificate": certificate,
                "context_resolution": "snapshot-product-categories",
            }
        if re.search(r"\b(retet\w*|recipe\w*|gat\w*|cook\w*|meal\w*)\b", simplified):
            recipes = self.recipe_network_catalog.search(
                query="", diet="", limit=5, offset=0
            )["recipes"]
            titles = [str(recipe.get("title") or "Rețetă") for recipe in recipes][:5]
            return {
                "scenario": "recipe-catalog-five",
                "mode": "replay",
                "question": question,
                "content": (
                    f"Iată {len(titles)} idei din catalogul Wikibooks legat de FoodGraph: "
                    + "; ".join(f"{index}. {title}" for index, title in enumerate(titles, start=1))
                    + ". Le-am afișat ca opțiuni; alegerea deschide detaliile în Recipe Studio."
                ),
                "trace": [],
                "steps": 1,
                "certificate": certificate,
                "context_resolution": "recipe-catalog-five",
            }
        return None

    def neighborhood(self, code: str) -> dict[str, Any]:
        from neo4j import unit_of_work

        @unit_of_work(timeout=5.0)
        def read(tx: Any) -> list[dict[str, Any]]:
            return [
                record.data() for record in tx.run(self.neighborhood_query, code=code)
            ]

        with self.driver.session(database=self.settings.database) as session:
            rows = session.execute_read(read)
        if not rows:
            raise EvidenceNotFound("product neighborhood not found")

        product_id = f"Product:{code}"
        nodes: dict[str, dict[str, Any]] = {
            product_id: {"id": product_id, "label": "Product", "value": code}
        }
        edges: list[dict[str, str]] = []
        seen_edges: set[tuple[str, str, str]] = set()
        for row in rows:
            labels = [str(value) for value in row.get("labels") or []]
            label = labels[0] if labels else "Entity"
            value = str(row["neighbor"])
            target = f"{label}:{value}"
            node: dict[str, Any] = {"id": target, "label": label, "value": value}
            if label == "Fact":
                predicate = str(row.get("predicate") or "recorded fact")
                fact_value = row.get("fact_value")
                node["value"] = (
                    f"{predicate.replace('_', ' ')}: {fact_value}"
                    if fact_value is not None
                    else predicate.replace("_", " ")
                )
                node["predicate"] = predicate
                node["source_field"] = row.get("source_field")
            nodes[target] = node
            relationship = str(row["relationship"])
            edge_key = (product_id, target, relationship)
            if edge_key not in seen_edges:
                seen_edges.add(edge_key)
                edges.append(
                    {"source": product_id, "target": target, "type": relationship}
                )
        return {"code": code, "nodes": list(nodes.values()), "edges": edges}


def _runtime(request: Request) -> Any:
    return request.app.state.runtime


SESSION_COOKIE = "foodgraph_session"


def _identity(request: Request) -> IdentityStore | None:
    return getattr(request.app.state, "identity", None)


def _current_user(request: Request, *, required: bool = False) -> dict[str, Any] | None:
    store = _identity(request)
    user = None if store is None else store.user_for_token(request.cookies.get(SESSION_COOKIE))
    if required and user is None:
        raise HTTPException(status_code=401, detail="Sign in to use this local workspace feature.")
    return user


def _set_session_cookie(response: Response, token: str, *, remember: bool) -> None:
    cookie: dict[str, Any] = {
        "key": SESSION_COOKIE,
        "value": token,
        "httponly": True,
        "samesite": "lax",
        "secure": False,
        "path": "/",
    }
    if remember:
        cookie["max_age"] = 14 * 24 * 60 * 60
    response.set_cookie(**cookie)


def _activity_summary(value: Any) -> str:
    if isinstance(value, Mapping):
        latest = value.get("latest")
        if isinstance(latest, Mapping) and isinstance(latest.get("title"), str):
            status = str(latest.get("status") or "draft")
            return f"Recipe {status}: {latest['title']}"
        for key in ("answer", "content", "error"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()[:1_000]
        rows = value.get("rows")
        if isinstance(rows, list):
            return f"Validated read-only query returned {len(rows)} row{'' if len(rows) == 1 else 's'}."
        results = value.get("results")
        if isinstance(results, list):
            total = value.get("total", len(results))
            entity_type = str(value.get("entity_type") or "result")
            return f"{total} {entity_type}{'' if total == 1 else 's'} matched the snapshot."
        status = value.get("status")
        if status in {"verified", "withheld"}:
            return f"Evidence trace {status}."
        return "FoodGraph action completed."
    return "FoodGraph action completed."


def _record_activity(
    request: Request,
    *,
    kind: str,
    prompt: str,
    result: Any,
    context: Mapping[str, Any] | None = None,
) -> None:
    user = _current_user(request)
    store = _identity(request)
    if user is None or store is None:
        return
    store.record_activity(
        user_id=str(user["id"]),
        kind=kind,
        prompt=prompt,
        summary=_activity_summary(result),
        context=context,
        snapshot={
            "version": 1,
            "kind": kind,
            "status": (
                "failed"
                if context and context.get("status") == "failed"
                else "completed"
            ),
            "result": activity_snapshot_result(kind, result),
        },
    )


def _recorded_call(
    request: Request,
    *,
    kind: str,
    prompt: str,
    call: Callable[[], Any],
    context: Mapping[str, Any] | Callable[[Any], Mapping[str, Any]] | None = None,
) -> Any:
    try:
        result = _safe_call(call)
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, str) else "Request was rejected."
        failed_context = dict(context if isinstance(context, Mapping) else {})
        failed_context["status"] = "failed"
        _record_activity(
            request,
            kind=kind,
            prompt=prompt,
            result={"error": detail},
            context=failed_context,
        )
        raise
    resolved_context = context(result) if callable(context) else context
    _record_activity(
        request,
        kind=kind,
        prompt=prompt,
        result=result,
        context=resolved_context,
    )
    return result


def _safe_call(call: Callable[[], Any]) -> Any:
    try:
        return json_safe(call())
    except HTTPException:
        raise
    except EvidenceNotFound as error:
        raise HTTPException(
            status_code=404, detail="Requested evidence was not found."
        ) from error
    except StepBudgetExceeded as error:
        raise HTTPException(
            status_code=422,
            detail=(
                "The bounded agent could not find enough matching evidence in "
                "this snapshot. Try Ground first or ask for an allergen returned "
                "by the search."
            ),
        ) from error
    except ConversationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except VoiceProviderError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except IdentityConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except AuthenticationRequired as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    except OwnershipRequired as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except IdentityError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except RecipeIngredientUnavailable as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(
            status_code=400, detail="The request is invalid for this demo."
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=503, detail="FoodGraph is temporarily unavailable."
        ) from error


def create_app(
    runtime_factory: Callable[[], Any] = FoodGraphRuntime,
) -> FastAPI:
    """Create an app without touching configuration until its lifespan starts."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        runtime = runtime_factory()
        app.state.runtime = runtime
        driver = getattr(runtime, "driver", None)
        settings = getattr(runtime, "settings", None)
        app.state.identity = (
            IdentityStore(driver, settings.database)
            if driver is not None and settings is not None
            else None
        )
        if app.state.identity is not None and os.environ.get("FOODGRAPH_DEMO_LOGIN") == "1":
            app.state.identity.ensure_local_demo_user()
        app.state.conversations = ConversationSessionStore(
            max_sessions=64,
            max_turns=8,
        )
        try:
            yield
        finally:
            close = getattr(runtime, "close", None)
            if callable(close):
                close()

    api = FastAPI(
        title="FoodGraph local API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @api.post("/api/auth/register", status_code=201)
    def register(body: RegistrationRequest, request: Request, response: Response) -> Any:
        store = _identity(request)
        if store is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        user, token = _safe_call(
            lambda: store.register(
                email=body.email,
                password=body.password,
                display_name=body.display_name,
            )
        )
        _set_session_cookie(response, token, remember=body.remember)
        return {"user": user}

    @api.post("/api/auth/login")
    def login(body: LoginRequest, request: Request, response: Response) -> Any:
        store = _identity(request)
        if store is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        user, token = _safe_call(
            lambda: store.login(email=body.email, password=body.password)
        )
        _set_session_cookie(response, token, remember=body.remember)
        return {"user": user}

    @api.post("/api/auth/logout")
    def logout(request: Request, response: Response) -> Any:
        store = _identity(request)
        cleared = bool(store and store.revoke_session(request.cookies.get(SESSION_COOKIE)))
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"cleared": cleared}

    @api.get("/api/auth/me")
    def me(request: Request) -> Any:
        return {"user": _current_user(request)}

    @api.put("/api/auth/settings")
    def update_settings(body: SettingsRequest, request: Request) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        settings = _safe_call(
            lambda: store.update_settings(
                user_id=str(user["id"]), preferences=body.preferences
            )
        )
        return {"settings": settings}

    @api.get("/api/me/activity")
    def activity(
        request: Request,
        limit: int = APIQuery(default=50, ge=1, le=100),
        offset: int = APIQuery(default=0, ge=0),
        q: str = APIQuery(default="", max_length=160),
        kind: Literal[
            "all", "ground", "explorer", "query", "audit", "agent", "recipe", "voice"
        ] = "all",
    ) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        items = _safe_call(
            lambda: store.activity(
                user_id=str(user["id"]),
                limit=limit + 1,
                offset=offset,
                query=q,
                kind="" if kind == "all" else kind,
            )
        )
        return {"items": items[:limit], "has_more": len(items) > limit}

    @api.get("/api/me/activity/{activity_id}")
    def activity_item(
        request: Request,
        response: Response,
        activity_id: str = APIPath(pattern=r"^act_[a-f0-9]{32}$"),
    ) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        response.headers["Cache-Control"] = "private, no-store"
        return _safe_call(
            lambda: store.activity_item(
                user_id=str(user["id"]),
                activity_id=activity_id,
            )
        )

    @api.get("/api/me/recipes")
    def user_recipes(request: Request) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        return {"recipes": _safe_call(lambda: store.list_recipes(user_id=str(user["id"]))) }

    @api.post("/api/me/recipes", status_code=201)
    def create_user_recipe(body: UserRecipeRequest, request: Request) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        result = _safe_call(
            lambda: store.create_recipe(
                user_id=str(user["id"]),
                title=body.title,
                summary=body.summary,
                body=body.body,
                source=body.source,
            )
        )
        _record_activity(
            request,
            kind="recipe",
            prompt=body.title,
            result=result,
            context={"action": "created_draft", "recipe_id": result["id"]},
        )
        return result

    @api.put("/api/me/recipes/{recipe_id}")
    def update_user_recipe(
        body: UserRecipeRequest,
        request: Request,
        recipe_id: str = APIPath(pattern=r"^usr_recipe_[a-f0-9]{32}$"),
    ) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        result = _safe_call(
            lambda: store.update_recipe(
                user_id=str(user["id"]), recipe_id=recipe_id, title=body.title,
                summary=body.summary, body=body.body, source=body.source,
            )
        )
        _record_activity(request, kind="recipe", prompt=body.title, result=result, context={"action": "updated_draft", "recipe_id": recipe_id})
        return result

    @api.post("/api/me/recipes/{recipe_id}/publish")
    def publish_user_recipe(
        request: Request,
        recipe_id: str = APIPath(pattern=r"^usr_recipe_[a-f0-9]{32}$"),
    ) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(status_code=503, detail="Local identity storage is unavailable.")
        result = _safe_call(
            lambda: store.publish_recipe(user_id=str(user["id"]), recipe_id=recipe_id)
        )
        _record_activity(
            request,
            kind="recipe",
            prompt=str((result.get("latest") or {}).get("title") or "Published recipe"),
            result=result,
            context={"action": "published", "recipe_id": recipe_id},
        )
        return result

    @api.get("/api/meta")
    def meta(runtime: Any = Depends(_runtime)) -> Any:
        result = _safe_call(runtime.meta)
        settings = voice_settings(os.environ)
        result["voice"] = {
            "provider": settings.provider,
            "agent_configured": settings.agent_configured,
            "realtime_stt_configured": settings.realtime_stt_configured,
            "tts_configured": settings.tts_configured,
            "language": settings.language,
            "max_session_seconds": settings.max_session_seconds,
            "vad_silence_threshold_secs": settings.vad_silence_threshold_secs,
        }
        return result

    @api.get("/api/questions")
    def questions(runtime: Any = Depends(_runtime)) -> Any:
        return _safe_call(runtime.questions)

    @api.get("/api/evaluation")
    def evaluation(runtime: Any = Depends(_runtime)) -> Any:
        return _safe_call(runtime.evaluation_report)

    @api.get("/api/recipes")
    def recipes(runtime: Any = Depends(_runtime)) -> Any:
        return _safe_call(runtime.recipe_catalog)

    @api.get("/api/external-recipes")
    def external_recipes(
        q: str = APIQuery(default="", max_length=160),
        diet: str = APIQuery(default="", max_length=40),
        limit: int = APIQuery(default=24, ge=1, le=50),
        offset: int = APIQuery(default=0, ge=0, le=10_000),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        return _safe_call(
            lambda: runtime.external_recipe_catalog(
                query=q.strip(),
                diet=diet.strip(),
                limit=limit,
                offset=offset,
            )
        )

    @api.post("/api/recipes/{recipe_id}/compose")
    def compose_recipe(
        body: RecipeComposeRequest,
        request: Request,
        record_history: bool = APIQuery(default=True),
        recipe_id: str = APIPath(
            min_length=3,
            max_length=80,
            pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        ),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        result = _safe_call(
            lambda: runtime.compose_recipe(
                recipe_id,
                servings=body.servings,
                selections=body.selections,
                excluded_declared_allergens=body.excluded_declared_allergens,
            )
        )
        if record_history:
            _record_activity(
                request,
                kind="recipe",
                prompt=recipe_id,
                result=result,
                context={
                    "action": "composed_fixture_recipe",
                    "recipe_id": recipe_id,
                    "servings": body.servings,
                    "selections": body.selections,
                    "excluded_declared_allergens": body.excluded_declared_allergens,
                },
            )
        return result

    @api.post("/api/recipes/generate")
    def generate_recipe(
        body: RecipeGenerateRequest,
        request: Request,
        record_history: bool = APIQuery(default=True),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        result = _safe_call(
            lambda: runtime.generate_recipe(
                prompt=body.prompt.strip(),
                diet=body.diet,
                servings=body.servings,
                excluded_declared_allergens=body.excluded_declared_allergens,
            )
        )
        if record_history:
            _record_activity(
                request,
                kind="recipe",
                prompt=body.prompt,
                result=result,
                context={
                    "action": "generated_recipe",
                    "diet": body.diet,
                    "servings": body.servings,
                    "excluded_declared_allergens": body.excluded_declared_allergens,
                },
            )
        return result

    @api.post("/api/search")
    def search(
        body: QuestionRequest,
        request: Request,
        record_history: bool = APIQuery(default=True),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        if not record_history:
            return _safe_call(lambda: runtime.search(_clean_question(body.question)))
        return _recorded_call(
            request,
            kind="ground",
            prompt=body.question,
            call=lambda: runtime.search(_clean_question(body.question)),
            context={"workspace": "ask"},
        )

    @api.get("/api/explorer/products")
    def explorer_products(
        request: Request,
        q: str = APIQuery(default="", max_length=120),
        entity_type: Literal["product", "brand", "ingredient", "allergen"] = "product",
        limit: int = APIQuery(default=12, ge=1, le=24),
        offset: int = APIQuery(default=0, ge=0),
        record_history: bool = APIQuery(default=False),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        def call() -> Any:
            return runtime.explorer_products(
                q, entity_type=entity_type, limit=limit, offset=offset
            )

        if record_history:
            return _recorded_call(
                request,
                kind="explorer",
                prompt=q.strip() or f"Browse {entity_type}s",
                call=call,
                context={"workspace": "graph", "entity_type": entity_type},
            )
        return _safe_call(call)

    @api.post("/api/text2cypher")
    def text2cypher(
        body: QueryRequest,
        request: Request,
        record_history: bool = APIQuery(default=True),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        def call() -> Any:
            return runtime.text2cypher(_clean_question(body.question))

        if not record_history:
            _current_user(request, required=True)
            return _safe_call(call)
        return _recorded_call(
            request, kind="query", prompt=body.question, call=call,
            context={"workspace": "query", "input_mode": "natural_language"},
        )

    @api.post("/api/audit")
    def audit(
        body: AuditRequest,
        request: Request,
        record_history: bool = APIQuery(default=True),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        _current_user(request, required=True)

        def call() -> Any:
            return runtime.audit(body.code, body.allergen_tag)

        if not record_history:
            return _safe_call(call)
        return _recorded_call(
            request, kind="audit", prompt=f"{body.code} · {body.allergen_tag}",
            call=call,
            context=lambda result: {
                "code": body.code,
                "allergen": body.allergen_tag,
                "status": result.get("status", "verified"),
                "reason": (result.get("reason") or {}).get("code"),
            },
        )

    @api.post("/api/agent")
    def agent(
        body: AgentRequest, request: Request, runtime: Any = Depends(_runtime)
    ) -> Any:
        return _recorded_call(
            request,
            kind="agent",
            prompt=body.question or body.scenario,
            call=lambda: runtime.agent(body.scenario, body.mode, body.question),
            context={"mode": body.mode, "scenario": body.scenario},
        )

    @api.post("/api/conversations/turn")
    def conversation_turn(
        body: ConversationTurnRequest,
        request: Request,
        runtime: Any = Depends(_runtime),
    ) -> Any:
        identity = _identity(request)
        user = _current_user(request, required=identity is not None)
        owner_id = str(user["id"]) if user is not None else None
        question = _clean_question(body.question)
        store: ConversationSessionStore = request.app.state.conversations
        attempted_session_id: str | None = None

        def run() -> dict[str, Any]:
            nonlocal attempted_session_id
            session_id, turns = store.prepare(
                session_id=body.session_id,
                mode=body.mode,
                owner_id=owner_id,
                private_call=body.private_call,
            )
            attempted_session_id = session_id
            try:
                response = runtime.conversation_turn(
                    mode=body.mode,
                    question=question,
                    turns=turns,
                )
                snapshot = store.append(
                    session_id=session_id,
                    question=question,
                    response=response,
                    owner_id=owner_id,
                )
                return {**snapshot, "latest": response}
            except Exception:
                store.release(session_id, owner_id=owner_id)
                raise

        try:
            result = _safe_call(run)
        except HTTPException as error:
            if not body.private_call:
                detail = (
                    error.detail
                    if isinstance(error.detail, str)
                    else "Request was rejected."
                )
                _record_activity(
                    request,
                    kind="agent",
                    prompt=question,
                    result={"error": detail},
                    context={
                        "mode": body.mode,
                        "session_id": attempted_session_id or body.session_id,
                        "status": "failed",
                    },
                )
            raise
        save_voice = voice_settings(os.environ).save_transcripts
        if (
            not body.private_call
            and identity is not None
            and user is not None
            and (body.channel == "text" or save_voice)
        ):
            _safe_call(lambda: identity.save_conversation(user_id=str(user["id"]), conversation_id=str(result["session_id"]), mode=body.mode, language=body.language, turns=result["turns"]))
        if not body.private_call:
            _record_activity(
                request,
                kind="agent",
                prompt=question,
                result=result.get("latest", result),
                context={
                    "mode": body.mode,
                    "session_id": result.get("session_id"),
                    "turn_index": result.get("turn_count"),
                },
            )
        return result

    @api.get("/api/me/conversations")
    def saved_conversations(request: Request) -> Any:
        store = _identity(request)
        user = _current_user(request, required=True)
        if store is None or user is None:
            raise HTTPException(
                status_code=503,
                detail="Local identity storage is unavailable.",
            )
        return {
            "conversations": _safe_call(
                lambda: store.conversations(user_id=str(user["id"]))
            )
        }

    @api.get("/api/conversations/{session_id}")
    def resume_conversation(
        request: Request,
        session_id: str = APIPath(
            min_length=16,
            max_length=64,
            pattern=SESSION_ID_PATTERN,
        ),
    ) -> Any:
        identity = _identity(request)
        user = _current_user(request, required=True)
        if identity is None or user is None:
            raise HTTPException(
                status_code=503,
                detail="Local identity storage is unavailable.",
            )
        saved = _safe_call(
            lambda: identity.conversation(
                user_id=str(user["id"]),
                conversation_id=session_id,
            )
        )
        if saved is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        store: ConversationSessionStore = request.app.state.conversations
        snapshot = _safe_call(
            lambda: store.restore(
                session_id=session_id,
                mode=str(saved.get("mode") or "live"),
                turns=saved.get("turns") or (),
                owner_id=str(user["id"]),
            )
        )
        latest = snapshot["turns"][-1]["response"] if snapshot["turns"] else None
        return {**snapshot, "latest": latest}

    @api.get("/api/voice/realtime-token")
    def voice_realtime_token(request: Request) -> Any:
        """Mint one short-lived Scribe token after authenticated user intent."""
        _current_user(request, required=True)
        settings = voice_settings(os.environ)
        provider = ElevenLabsVoiceProvider(settings)
        result = _safe_call(
            lambda: {
                "provider": "elevenlabs",
                "token": provider.realtime_token(),
                "model": "scribe_v2_realtime",
                "language": settings.language,
                "max_session_seconds": settings.max_session_seconds,
                "vad_silence_threshold_secs": settings.vad_silence_threshold_secs,
            }
        )
        return JSONResponse(content=result, headers={"Cache-Control": "no-store"})

    @api.get("/api/voice/conversation-url")
    def voice_conversation_url(request: Request) -> Any:
        """Mint one short-lived URL for an authenticated ElevenLabs agent call."""

        _current_user(request, required=True)
        provider = ElevenLabsVoiceProvider(voice_settings(os.environ))
        result = _safe_call(
            lambda: {
                "provider": "elevenlabs",
                "signed_url": provider.conversation_signed_url(),
            }
        )
        return JSONResponse(content=result, headers={"Cache-Control": "no-store"})

    @api.get("/api/voice/speak/{session_id}/{turn_index}")
    def voice_speak(
        request: Request,
        session_id: str = APIPath(
            min_length=16,
            max_length=64,
            pattern=SESSION_ID_PATTERN,
        ),
        turn_index: int = APIPath(ge=1, le=32),
    ) -> StreamingResponse:
        """Stream only a response that the server already certified."""
        user = _current_user(request, required=True)
        owner_id = str(user["id"]) if user is not None else None
        store: ConversationSessionStore = request.app.state.conversations
        response = _safe_call(
            lambda: store.turn_response(
                session_id,
                turn_index,
                owner_id=owner_id,
            )
        )
        private_call = _safe_call(
            lambda: store.is_private(session_id, owner_id=owner_id)
        )
        spoken_text = _safe_call(lambda: VoiceAnswerFormatter.format(response))
        provider = ElevenLabsVoiceProvider(voice_settings(os.environ))
        try:
            audio = provider.speech_chunks(spoken_text)
        except VoiceProviderError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        if not private_call:
            _record_activity(
                request,
                kind="voice",
                prompt="voice playback",
                result={"content": spoken_text},
                context={
                    "provider": "elevenlabs",
                    "audio_stored": False,
                    "session_id": session_id,
                    "turn_index": turn_index,
                },
            )
        return StreamingResponse(
            audio,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )

    @api.get("/api/voice/greeting")
    def voice_greeting(request: Request) -> StreamingResponse:
        """Speak a short, fixed greeting when a hands-free call connects."""
        _current_user(request, required=True)
        provider = ElevenLabsVoiceProvider(voice_settings(os.environ))
        try:
            audio = provider.speech_chunks(
                "Salut. Sunt Meal Mapper. Spune-mi ce vrei să afli despre produsele sau rețetele din FoodGraph."
            )
        except VoiceProviderError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        return StreamingResponse(
            audio,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )

    @api.post("/api/voice/transcribe")
    async def voice_transcribe(request: Request, file: UploadFile = File(...), language: str | None = Form(default=None)) -> Any:
        _current_user(request, required=True)
        if language and not re.fullmatch(r"[A-Za-z]{2,3}", language):
            raise HTTPException(status_code=400, detail="Use a supported language code.")
        content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
        if content_type not in {"audio/webm", "audio/ogg", "audio/wav", "audio/mpeg", "audio/mp4"}:
            raise HTTPException(status_code=400, detail="Use a supported audio recording format.")
        audio = await file.read(10 * 1024 * 1024 + 1)
        if len(audio) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Voice recording is too large.")
        provider = ElevenLabsVoiceProvider(voice_settings(os.environ))
        return await run_in_threadpool(
            lambda: _safe_call(
                lambda: provider.transcribe(
                    audio,
                    content_type=content_type,
                    language=language,
                )
            )
        )

    @api.delete("/api/conversations/{session_id}")
    def clear_conversation(
        request: Request,
        session_id: str = APIPath(
            min_length=16,
            max_length=64,
            pattern=SESSION_ID_PATTERN,
        ),
    ) -> Any:
        store: ConversationSessionStore = request.app.state.conversations
        identity = _identity(request)
        user = _current_user(request, required=identity is not None)
        owner_id = str(user["id"]) if user is not None else None
        durable = bool(
            identity
            and user
            and _safe_call(
                lambda: identity.delete_conversation(
                    user_id=str(user["id"]),
                    conversation_id=session_id,
                )
            )
        )
        return {"cleared": store.clear(session_id, owner_id=owner_id) or durable}

    @api.get("/api/products/{code}/neighborhood")
    def neighborhood(
        code: str = APIPath(pattern=r"^[0-9]{8,14}$"),
        runtime: Any = Depends(_runtime),
    ) -> Any:
        return _safe_call(lambda: runtime.neighborhood(code))

    return api


app = create_app()
