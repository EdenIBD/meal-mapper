from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from foodgraph.agent import StepBudgetExceeded
from foodgraph.api import (
    FoodGraphRuntime,
    _configured_models,
    _same_question,
    create_app,
    load_public_evaluation_report,
)
from foodgraph.audit import AuditEvidence, EvidenceNotFound
from foodgraph.config import Settings
from foodgraph.identity import OwnershipRequired
from foodgraph.recipes import RecipeIngredientUnavailable


class FakeRuntime:
    def __init__(self) -> None:
        self.closed = False
        self.password = "must-never-reach-the-browser"
        self.calls: list[tuple] = []

    def close(self) -> None:
        self.closed = True

    def meta(self) -> dict:
        return {
            "database": "foodgraph",
            "mode": "offline",
            "models": {"query": "demo", "embedding": "demo-embedding"},
        }

    def questions(self) -> dict:
        return {
            "search": "canonical search",
            "text2cypher": "canonical query",
            "audit": {"code": "12345678", "allergen_tag": "en:milk"},
        }

    def evaluation_report(self) -> dict:
        self.calls.append(("evaluation_report",))
        return {
            "benchmark_version": 1,
            "fixture_sha256": "fixture",
            "generated_at": "2026-07-23T10:36:02Z",
            "query_model": "demo",
            "embedding_model": "demo-embedding",
            "execution_mode": "test",
            "summary": {
                "case_count": 32,
                "passed": 30,
                "failed": 2,
                "pass_rate": 0.9375,
                "by_kind": {"retrieval": {"cases": 5, "passed": 3, "pass_rate": 0.6}},
                "retrieval": {
                    "mean_vector_constraint_precision": 0.92,
                    "mean_graph_constraint_precision": 1.0,
                    "mean_graph_source_coverage": 1.0,
                },
            },
            "failed_cases": [{"id": "R01", "kind": "retrieval"}],
        }

    def recipe_catalog(self) -> dict:
        self.calls.append(("recipe_catalog",))
        return {
            "recipes": [
                {
                    "id": "demo-bowl",
                    "name": "Demo bowl",
                    "description": "Fixture-backed demo.",
                    "base_servings": 1,
                    "total_time_minutes": 8,
                    "ingredient_count": 2,
                    "step_count": 2,
                    "image_url": None,
                }
            ],
            "recipe_fixture_sha256": "recipe-fixture",
            "product_fixture_sha256": "fixture",
        }

    def external_recipe_catalog(
        self, *, query: str, diet: str, limit: int, offset: int
    ) -> dict:
        self.calls.append(("external_recipe_catalog", query, diet, limit, offset))
        return {
            "recipes": [
                {
                    "id": "external:wikibooks-cookbook-en:42",
                    "title": "Apple bowl",
                    "url": "https://en.wikibooks.org/wiki/Cookbook:Apple_bowl",
                    "diet_tags": ["vegetarian"],
                    "composable": False,
                }
            ],
            "total": 1,
            "corpus_total": 320,
            "offset": offset,
            "limit": limit,
            "has_more": False,
            "query": query,
            "diet": diet,
        }

    def compose_recipe(
        self,
        recipe_id: str,
        *,
        servings: int,
        selections: dict[str, str],
        excluded_declared_allergens: list[str],
    ) -> dict:
        self.calls.append(
            (
                "compose_recipe",
                recipe_id,
                servings,
                selections,
                excluded_declared_allergens,
            )
        )
        return {
            "recipe": {
                "id": recipe_id,
                "name": "Demo bowl",
                "requested_servings": servings,
            },
            "feasible": True,
            "ingredients": [],
            "steps": [],
            "nutrition": {
                "total": {"energy_kcal": 100.0},
                "per_serving": {"energy_kcal": 100.0 / servings},
                "coverage": {},
                "method": "quantity_g / 100 × product_value_100g",
            },
            "graph": {"nodes": [], "edges": []},
            "evidence": [],
            "conflicts": [],
            "warnings": [],
        }

    def generate_recipe(
        self,
        *,
        prompt: str,
        diet: str,
        servings: int,
        excluded_declared_allergens: list[str],
    ) -> dict:
        if "broccoli" in prompt.lower():
            raise RecipeIngredientUnavailable(
                "no reviewed FoodGraph recipe template contains the requested ingredient: broccoli"
            )
        self.calls.append(
            (
                "generate_recipe",
                prompt,
                diet,
                servings,
                excluded_declared_allergens,
            )
        )
        return {
            "recipe": {"id": "generated-demo", "name": "Generated demo"},
            "generation": {"mode": "reviewed-fallback", "diet": diet, "prompt": prompt},
        }

    def search(self, question: str) -> dict:
        self.calls.append(("search", question))
        if question == "explode":
            raise RuntimeError("private backend detail")
        return {
            "question": question,
            "mode": "reviewed-fallback",
            "candidates": [{"code": "12345678", "captured_at": TemporalValue()}],
        }

    def text2cypher(self, question: str) -> dict:
        self.calls.append(("text2cypher", question))
        return {
            "generated_cypher": "MATCH (p:Product) RETURN p.code",
            "executed_cypher": "MATCH (p:Product) RETURN p.code LIMIT 1",
            "fallback_used": True,
        }

    def execute_cypher(self, cypher: str) -> dict:
        self.calls.append(("execute_cypher", cypher))
        return {
            "question": cypher,
            "input_mode": "cypher",
            "generated_cypher": cypher,
            "executed_cypher": cypher,
            "validation": {"valid": True, "error": None, "cypher": cypher},
            "explain": {"ok": True},
            "rows": [{"code": "12345678"}],
            "error": None,
            "fallback_used": False,
        }

    def audit(self, code: str, allergen_tag: str) -> dict:
        self.calls.append(("audit", code, allergen_tag))
        return {
            "status": "verified",
            "target": {"code": code, "allergen_tag": allergen_tag},
            "answer": "Fixture claim verified.",
            "evidence": {"code": code, "declared_allergen": allergen_tag},
            "candidate": {"code": code, "evidence": []},
            "traversal": {"cypher": "MATCH (p:Product) RETURN p", "read_only": True, "executed": True},
        }

    def agent(self, scenario: str, mode: str, question: str | None = None) -> dict:
        self.calls.append(("agent", scenario, mode, question))
        return {
            "scenario": scenario,
            "mode": mode,
            "content": "Grounded replay answer.",
            "trace": [{"step": 1, "tool": "foodgraph_search_products"}],
            "steps": 3,
            "certificate": {"grounding_check": "passed"},
        }

    def conversation_turn(self, *, mode: str, question: str, turns: tuple) -> dict:
        self.calls.append(("conversation_turn", mode, question, len(turns)))
        return {
            "scenario": "search-audit",
            "mode": mode,
            "question": question,
            "content": f"Grounded turn {len(turns) + 1}.",
            "trace": [{"step": 1, "tool": "foodgraph_search_products"}],
            "steps": 1,
            "certificate": {
                "grounding_check": "passed",
                "tools_used": ["foodgraph_search_products"],
                "product_ids": ["12345678"],
                "fact_ids": [],
                "sources": [],
                "fallback_used": False,
                "steps": 1,
            },
        }

    def neighborhood(self, code: str) -> dict:
        self.calls.append(("neighborhood", code))
        return {
            "code": code,
            "nodes": [{"id": f"Product:{code}", "label": "Product"}],
            "edges": [],
        }

    def explorer_products(self, query: str, *, entity_type: str, limit: int, offset: int = 0) -> dict:
        self.calls.append(("explorer_products", query, entity_type, limit, offset))
        return {
            "query": query,
            "entity_type": entity_type,
            "results": [{"code": "12345678", "product": "Fixture product", "brands": [], "declared_allergens": []}],
            "total": 1,
            "offset": offset,
            "has_more": False,
        }


class TemporalValue:
    def __str__(self) -> str:
        return "2026-07-21T14:40:46Z"


class FakeIdentityStore:
    def __init__(self) -> None:
        self.activities: list[dict] = []
        self.saved_conversations: list[dict] = []

    def user_for_token(self, token: str | None) -> dict | None:
        if token != "approved-local-session":
            return None
        return {"id": "local-user", "email": "approved@example.test"}

    def record_activity(self, **activity: object) -> None:
        self.activities.append(
            {
                "id": f"act_{len(self.activities) + 1:032x}",
                **dict(activity),
            }
        )

    def activity(
        self,
        *,
        user_id: str,
        limit: int,
        offset: int = 0,
        query: str = "",
        kind: str = "",
    ) -> list[dict]:
        del user_id
        matching = [
            item
            for item in reversed(self.activities)
            if (not kind or item.get("kind") == kind)
            and (
                not query
                or query.casefold() in str(item.get("prompt", "")).casefold()
                or query.casefold() in str(item.get("summary", "")).casefold()
            )
        ]
        recent = matching[offset : offset + limit]
        return [
            {
                "id": item["id"],
                "created_at": "2026-07-24T12:00:00Z",
                "kind": item["kind"],
                "prompt": item["prompt"],
                "summary": item["summary"],
                "context": item.get("context", {}),
                "has_snapshot": bool(item.get("snapshot")),
                "snapshot_origin": "captured" if item.get("snapshot") else "",
            }
            for item in recent
        ]

    def activity_item(self, *, user_id: str, activity_id: str) -> dict:
        del user_id
        item = next(
            (entry for entry in self.activities if entry["id"] == activity_id),
            None,
        )
        if item is None:
            raise OwnershipRequired("History item was not found.")
        return {
            "created_at": "2026-07-24T12:00:00Z",
            "has_snapshot": bool(item.get("snapshot")),
            "snapshot_origin": "captured" if item.get("snapshot") else "",
            **item,
        }

    def save_conversation(self, **conversation: object) -> None:
        self.saved_conversations.append(dict(conversation))

    def delete_conversation(self, **_conversation: object) -> bool:
        return False

    def conversation(self, **_conversation: object) -> dict:
        return {
            "id": "saved-conversation-1",
            "mode": "live",
            "turns": [
                {
                    "question": "Saved question.",
                    "response": {
                        "mode": "live",
                        "content": "Saved grounded answer.",
                        "trace": [],
                        "steps": 1,
                        "certificate": {
                            "grounding_check": "passed",
                            "tools_used": [],
                            "product_ids": [],
                            "fact_ids": [],
                            "sources": [],
                            "fallback_used": False,
                            "steps": 1,
                        },
                    },
                }
            ],
        }


class FoodGraphAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.runtime = FakeRuntime()
        self.app = create_app(lambda: self.runtime)

    def authenticate(self, client: TestClient) -> FakeIdentityStore:
        identity = FakeIdentityStore()
        client.app.state.identity = identity
        client.cookies.set("foodgraph_session", "approved-local-session")
        return identity

    def test_reviewed_question_matching_is_whitespace_and_case_insensitive(
        self,
    ) -> None:
        reviewed = "Find breakfast products with no declared palm-oil marker."
        self.assertTrue(
            _same_question(
                "  FIND breakfast products with no declared palm-oil marker.  ",
                reviewed,
            )
        )
        self.assertFalse(_same_question("Which products contain palm oil?", reviewed))

    def test_model_resolution_uses_configured_model_unless_explicitly_overridden(
        self,
    ) -> None:
        settings = Settings(
            neo4j_uri="neo4j://localhost:7687",
            neo4j_user="neo4j",
            neo4j_password="secret",
            llm_model="served-model",
        )
        self.assertEqual(
            _configured_models(settings, {}),
            ("gemma4:4b", "served-model"),
        )
        self.assertEqual(
            _configured_models(
                settings,
                {
                    "FOODGRAPH_QUERY_MODEL": "fast-model",
                    "FOODGRAPH_AGENT_MODEL": "agent-model",
                },
            ),
            ("fast-model", "agent-model"),
        )

    def test_meta_is_secret_safe_and_runtime_closes(self) -> None:
        with TestClient(self.app) as client:
            response = client.get("/api/meta")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["database"], "foodgraph")
            self.assertNotIn(self.runtime.password, response.text)
        self.assertTrue(self.runtime.closed)

    def test_evaluation_endpoint_returns_measured_public_contract(self) -> None:
        with TestClient(self.app) as client:
            response = client.get("/api/evaluation")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["summary"]["passed"], 30)
        self.assertEqual(response.json()["failed_cases"][0]["id"], "R01")
        self.assertNotIn(self.runtime.password, response.text)
        self.assertEqual(self.runtime.calls, [("evaluation_report",)])

    def test_recipe_catalog_and_compose_are_bounded_and_secret_safe(self) -> None:
        with TestClient(self.app) as client:
            catalog = client.get("/api/recipes")
            composed = client.post(
                "/api/recipes/demo-bowl/compose",
                json={
                    "servings": 2,
                    "selections": {"base": "12345678"},
                    "excluded_declared_allergens": ["en:milk"],
                },
            )
            invalid = client.post(
                "/api/recipes/../secret/compose",
                json={"servings": 1},
            )

        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.json()["recipes"][0]["id"], "demo-bowl")
        self.assertEqual(composed.status_code, 200)
        self.assertEqual(
            composed.json()["nutrition"]["per_serving"]["energy_kcal"],
            50.0,
        )
        self.assertIn(invalid.status_code, {404, 422})
        self.assertNotIn(self.runtime.password, catalog.text + composed.text)
        self.assertEqual(
            self.runtime.calls,
            [
                ("recipe_catalog",),
                (
                    "compose_recipe",
                    "demo-bowl",
                    2,
                    {"base": "12345678"},
                    ["en:milk"],
                ),
            ],
        )

    def test_external_recipe_search_is_paginated_and_bounded(self) -> None:
        with TestClient(self.app) as client:
            response = client.get(
                "/api/external-recipes?q=apple&diet=vegetarian&limit=12&offset=24"
            )
            oversized = client.get("/api/external-recipes?limit=51")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["corpus_total"], 320)
        self.assertFalse(response.json()["recipes"][0]["composable"])
        self.assertEqual(oversized.status_code, 422)
        self.assertEqual(
            self.runtime.calls,
            [("external_recipe_catalog", "apple", "vegetarian", 12, 24)],
        )

    def test_recipe_generation_is_bounded_to_supported_controls(self) -> None:
        with TestClient(self.app) as client:
            response = client.post(
                "/api/recipes/generate",
                json={
                    "prompt": "A fast balanced lunch",
                    "diet": "balanced",
                    "servings": 2,
                    "excluded_declared_allergens": ["en:milk"],
                },
            )
            invalid = client.post(
                "/api/recipes/generate",
                json={"prompt": "Lunch", "diet": "medical-detox", "servings": 20},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["recipe"]["id"], "generated-demo")
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(
            self.runtime.calls,
            [
                (
                    "generate_recipe",
                    "A fast balanced lunch",
                    "balanced",
                    2,
                    ["en:milk"],
                )
            ],
        )

    def test_recipe_generation_reports_an_unavailable_explicit_ingredient(self) -> None:
        with TestClient(self.app) as client:
            response = client.post(
                "/api/recipes/generate?record_history=false",
                json={
                    "prompt": "Create a recipe with broccoli",
                    "diet": "balanced",
                    "servings": 1,
                    "excluded_declared_allergens": [],
                },
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["detail"],
            "no reviewed FoodGraph recipe template contains the requested ingredient: broccoli",
        )

    def test_public_evaluation_loader_checks_fixture_and_filters_raw_outputs(
        self,
    ) -> None:
        report = {
            "benchmark_version": 1,
            "fixture_sha256": "fixture-a",
            "metadata": {
                "generated_at": "2026-07-23T10:36:02Z",
                "query_model": "query-model",
                "embedding_model": "embedding-model",
                "execution_mode": "live",
                "benchmark_sha256": "b" * 64,
                "evaluator_sha256": "e" * 64,
                "evaluator_version": 2,
            },
            "summary": {
                "case_count": 1,
                "passed": 0,
                "failed": 1,
                "pass_rate": 0.0,
                "by_kind": {"retrieval": {"cases": 1, "passed": 0, "pass_rate": 0.0}},
                "retrieval": {
                    "mean_vector_constraint_precision": 0.5,
                    "mean_graph_constraint_precision": 1.0,
                    "mean_graph_source_coverage": 1.0,
                },
            },
            "cases": [
                {
                    "id": "R01",
                    "kind": "retrieval",
                    "passed": False,
                    "question": "Find the anchor.",
                    "anchor_code": "12345678",
                    "category_tag": "en:test",
                    "generated_cypher": "MATCH secret",
                    "private_trace": "must not be public",
                    "vector_constraint_precision": 0.5,
                    "graph_constraint_precision": 1.0,
                    "graph_source_coverage": 1.0,
                    "anchor_in_vector": True,
                    "anchor_in_graph": False,
                    "anchor_vector_rank": 14,
                    "anchor_vector_score": 0.81,
                    "anchor_hybrid_rank": None,
                    "anchor_semantic_score": None,
                    "anchor_lexical_score": None,
                    "anchor_combined_score": None,
                    "vector_result_count": 10,
                    "graph_result_count": 9,
                    "failure_reasons": ["anchor_missing_graph"],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "evaluation").mkdir()
            (root / "evaluation/reference_results.json").write_text(
                json.dumps(report),
                encoding="utf-8",
            )
            public = load_public_evaluation_report(
                root,
                fixture_sha256="fixture-a",
            )
            with self.assertRaisesRegex(ValueError, "active fixture"):
                load_public_evaluation_report(
                    root,
                    fixture_sha256="fixture-b",
                )

        serialized = json.dumps(public)
        self.assertEqual(public["summary"]["failed"], 1)
        self.assertEqual(public["evaluator_version"], 2)
        self.assertEqual(
            public["failed_cases"][0]["failure_reasons"],
            ["anchor_missing_graph"],
        )
        self.assertFalse(public["failed_cases"][0]["anchor_in_graph"])
        self.assertEqual(public["retrieval_diagnostics"][0]["anchor_vector_rank"], 14)
        self.assertIsNone(public["retrieval_diagnostics"][0]["anchor_hybrid_rank"])
        self.assertNotIn("generated_cypher", serialized)
        self.assertNotIn("private_trace", serialized)

    def test_questions_and_all_three_demo_flows(self) -> None:
        with TestClient(self.app) as client:
            identity = self.authenticate(client)
            questions = client.get("/api/questions")
            search = client.post("/api/search", json={"question": "  breakfast  "})
            query = client.post(
                "/api/text2cypher", json={"question": "  qualifying brands  "}
            )
            audit = client.post(
                "/api/audit",
                json={"code": "12345678", "allergen_tag": "en:milk"},
            )

        self.assertEqual(questions.status_code, 200)
        self.assertEqual(search.status_code, 200)
        self.assertEqual(
            search.json()["candidates"][0]["captured_at"],
            "2026-07-21T14:40:46Z",
        )
        self.assertEqual(query.status_code, 200)
        self.assertNotEqual(
            query.json()["generated_cypher"], query.json()["executed_cypher"]
        )
        self.assertEqual(audit.status_code, 200)
        self.assertEqual(audit.json()["status"], "verified")
        audit_activity = next(
            activity for activity in identity.activities if activity["kind"] == "audit"
        )
        self.assertEqual(
            audit_activity["context"],
            {
                "code": "12345678",
                "allergen": "en:milk",
                "status": "verified",
                "reason": None,
            },
        )
        self.assertEqual(
            self.runtime.calls,
            [
                ("search", "breakfast"),
                ("text2cypher", "qualifying brands"),
                ("audit", "12345678", "en:milk"),
            ],
        )

    def test_explorer_history_is_explicit_and_activity_is_paginated(self) -> None:
        with TestClient(self.app) as client:
            identity = self.authenticate(client)
            client.get("/api/explorer/products?q=milk&entity_type=allergen")
            client.post(
                "/api/search?record_history=false",
                json={"question": "Bootstrap preview"},
            )
            recorded = client.get(
                "/api/explorer/products"
                "?q=milk&entity_type=allergen&record_history=true"
            )
            client.post("/api/search", json={"question": "Find milk products"})
            first_page = client.get("/api/me/activity?limit=1")
            second_page = client.get("/api/me/activity?limit=1&offset=1")
            filtered = client.get(
                "/api/me/activity?limit=10&q=milk&kind=explorer"
            )
            detail = client.get(
                f"/api/me/activity/{second_page.json()['items'][0]['id']}"
            )

        explorer_items = [
            activity for activity in identity.activities
            if activity["kind"] == "explorer"
        ]
        self.assertEqual(recorded.status_code, 200)
        self.assertEqual(len(explorer_items), 1)
        self.assertEqual(explorer_items[0]["prompt"], "milk")
        self.assertEqual(
            explorer_items[0]["context"],
            {"workspace": "graph", "entity_type": "allergen"},
        )
        self.assertEqual(first_page.status_code, 200)
        self.assertTrue(first_page.json()["has_more"])
        self.assertEqual(first_page.json()["items"][0]["kind"], "ground")
        self.assertFalse(second_page.json()["has_more"])
        self.assertEqual(second_page.json()["items"][0]["kind"], "explorer")
        self.assertTrue(second_page.json()["items"][0]["has_snapshot"])
        self.assertNotIn("snapshot", second_page.json()["items"][0])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.headers["cache-control"], "private, no-store")
        self.assertEqual(detail.json()["snapshot"]["version"], 1)
        self.assertEqual(detail.json()["snapshot"]["kind"], "explorer")
        self.assertEqual(detail.json()["snapshot"]["result"], recorded.json())
        self.assertEqual(
            [item["kind"] for item in filtered.json()["items"]],
            ["explorer"],
        )
        self.assertEqual(len(identity.activities), 2)

    def test_history_replay_runs_without_creating_duplicate_activity(self) -> None:
        with TestClient(self.app) as client:
            identity = self.authenticate(client)
            search = client.post(
                "/api/search?record_history=false",
                json={"question": "Find milk products"},
            )
            query = client.post(
                "/api/text2cypher?record_history=false",
                json={"question": "qualifying brands"},
            )
            audit = client.post(
                "/api/audit?record_history=false",
                json={"code": "12345678", "allergen_tag": "en:milk"},
            )
            recipe = client.post(
                "/api/recipes/generate?record_history=false",
                json={
                    "prompt": "Quick lunch",
                    "diet": "balanced",
                    "servings": 2,
                    "excluded_declared_allergens": ["en:milk"],
                },
            )

        self.assertEqual(search.status_code, 200)
        self.assertEqual(query.status_code, 200)
        self.assertEqual(audit.status_code, 200)
        self.assertEqual(recipe.status_code, 200)
        self.assertEqual(identity.activities, [])

    def test_failed_search_attempt_is_recorded_without_private_error_detail(self) -> None:
        with TestClient(self.app) as client:
            identity = self.authenticate(client)
            response = client.post("/api/search", json={"question": "explode"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(len(identity.activities), 1)
        activity = identity.activities[0]
        self.assertEqual(activity["kind"], "ground")
        self.assertEqual(activity["context"], {"workspace": "ask", "status": "failed"})
        self.assertEqual(activity["summary"], "FoodGraph is temporarily unavailable.")
        self.assertNotIn("private backend detail", str(activity))

    def test_input_contracts_reject_blank_oversized_and_invalid_ids(self) -> None:
        with TestClient(self.app) as client:
            blank = client.post("/api/search", json={"question": "   "})
            oversized = client.post("/api/search", json={"question": "x" * 1_001})
            invalid_audit = client.post(
                "/api/audit",
                json={"code": "../secret", "allergen_tag": "milk"},
            )
            invalid_path = client.get("/api/products/not-a-code/neighborhood")

        self.assertEqual(blank.status_code, 400)
        self.assertEqual(oversized.status_code, 422)
        self.assertEqual(invalid_audit.status_code, 422)
        self.assertEqual(invalid_path.status_code, 422)
        self.assertEqual(self.runtime.calls, [])

    def test_query_endpoint_rejects_explicit_direct_cypher_mode(self) -> None:
        cypher = "MATCH (p:Product) RETURN p.code AS code LIMIT 1"
        with TestClient(self.app) as client:
            response = client.post(
                "/api/text2cypher",
                json={"question": cypher, "input_mode": "cypher"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.runtime.calls, [])

    def test_neighborhood_is_fixed_route_and_no_raw_cypher_route_exists(self) -> None:
        paths = {route.path for route in self.app.routes}
        self.assertIn("/api/products/{code}/neighborhood", paths)
        self.assertNotIn("/api/query", paths)
        self.assertNotIn("/api/cypher", paths)

        with TestClient(self.app) as client:
            response = client.get("/api/products/12345678/neighborhood")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["nodes"][0]["label"], "Product")

    def test_explorer_search_is_bounded_and_not_a_raw_cypher_route(self) -> None:
        paths = {route.path for route in self.app.routes}
        self.assertIn("/api/explorer/products", paths)
        self.assertNotIn("/api/explorer/cypher", paths)
        with TestClient(self.app) as client:
            response = client.get("/api/explorer/products?q=milk&entity_type=allergen&limit=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["code"], "12345678")
        self.assertEqual(self.runtime.calls, [("explorer_products", "milk", "allergen", 2, 0)])

    def test_agent_accepts_replay_and_question_bound_live_mode(self) -> None:
        with TestClient(self.app) as client:
            first = client.post(
                "/api/agent",
                json={"scenario": "search-audit", "mode": "replay"},
            )
            second = client.post(
                "/api/agent",
                json={"scenario": "search-audit", "mode": "replay"},
            )
            live = client.post(
                "/api/agent", json={"scenario": "search-audit", "mode": "live"}
            )
            live_with_question = client.post(
                "/api/agent",
                json={
                    "scenario": "search-audit",
                    "mode": "live",
                    "question": "Find a spread and prove an allergen claim.",
                },
            )
            another = client.post(
                "/api/agent", json={"scenario": "query-repair", "mode": "replay"}
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["certificate"]["grounding_check"], "passed")
        self.assertEqual(first.json()["steps"], 3)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(live.status_code, 422)
        self.assertEqual(live_with_question.status_code, 200)
        self.assertEqual(another.status_code, 422)
        self.assertEqual(
            self.runtime.calls,
            [
                ("agent", "search-audit", "replay", None),
                ("agent", "search-audit", "replay", None),
                (
                    "agent",
                    "search-audit",
                    "live",
                    "Find a spread and prove an allergen claim.",
                ),
            ],
        )

    def test_errors_are_mapped_without_leaking_internal_messages(self) -> None:
        def unavailable(_question: str) -> dict:
            raise RuntimeError("password=hunter2 endpoint=https://private.example")

        self.runtime.search = unavailable  # type: ignore[method-assign]
        with TestClient(self.app) as client:
            response = client.post("/api/search", json={"question": "test"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(), {"detail": "FoodGraph is temporarily unavailable."}
        )
        self.assertNotIn("hunter2", response.text)
        self.assertNotIn("private.example", response.text)

    def test_exhausted_agent_returns_an_actionable_bounded_failure(self) -> None:
        def exhausted(_scenario: str, _mode: str, _question: str | None) -> dict:
            raise StepBudgetExceeded("private model trace")

        self.runtime.agent = exhausted  # type: ignore[method-assign]
        with TestClient(self.app) as client:
            response = client.post(
                "/api/agent",
                json={
                    "scenario": "search-audit",
                    "mode": "live",
                    "question": "Find evidence.",
                },
            )
        self.assertEqual(response.status_code, 422)
        self.assertIn("bounded agent", response.json()["detail"])
        self.assertNotIn("private model trace", response.text)

    def test_conversation_endpoint_keeps_bounded_server_side_history(self) -> None:
        with TestClient(self.app) as client:
            first = client.post(
                "/api/conversations/turn",
                json={"mode": "live", "question": "Find spreads."},
            )
            session_id = first.json()["session_id"]
            second = client.post(
                "/api/conversations/turn",
                json={
                    "session_id": session_id,
                    "mode": "live",
                    "question": "Show the source.",
                },
            )
            wrong_mode = client.post(
                "/api/conversations/turn",
                json={
                    "session_id": session_id,
                    "mode": "replay",
                    "question": "Show the source.",
                },
            )
            cleared = client.delete(f"/api/conversations/{session_id}")
            expired = client.post(
                "/api/conversations/turn",
                json={
                    "session_id": session_id,
                    "mode": "live",
                    "question": "Another turn.",
                },
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["turn_count"], 1)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["turn_count"], 2)
        self.assertEqual(len(second.json()["turns"]), 2)
        self.assertEqual(wrong_mode.status_code, 422)
        self.assertIn("changing execution mode", wrong_mode.json()["detail"])
        self.assertEqual(cleared.json(), {"cleared": True})
        self.assertEqual(expired.status_code, 422)
        self.assertIn("expired", expired.json()["detail"])
        self.assertEqual(
            self.runtime.calls,
            [
                ("conversation_turn", "live", "Find spreads.", 0),
                ("conversation_turn", "live", "Show the source.", 1),
            ],
        )

    def test_saved_conversation_can_be_reopened_and_continued(self) -> None:
        with TestClient(self.app) as client:
            identity = self.authenticate(client)
            restored = client.get("/api/conversations/saved-conversation-1")
            continued = client.post(
                "/api/conversations/turn",
                json={
                    "session_id": "saved-conversation-1",
                    "mode": "live",
                    "question": "Continue from there.",
                },
            )

        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.json()["turn_count"], 1)
        self.assertEqual(restored.json()["turns"][0]["index"], 1)
        self.assertEqual(continued.status_code, 200)
        self.assertEqual(continued.json()["turn_count"], 2)
        self.assertIn(
            ("conversation_turn", "live", "Continue from there.", 1),
            self.runtime.calls,
        )
        continued_activity = next(
            activity for activity in reversed(identity.activities)
            if activity["kind"] == "agent"
        )
        self.assertEqual(
            continued_activity["context"],
            {
                "mode": "live",
                "session_id": "saved-conversation-1",
                "turn_index": 2,
            },
        )
        self.assertNotIn("trace", continued_activity["snapshot"]["result"])
        self.assertIn("certificate", continued_activity["snapshot"]["result"])

    def test_voice_uses_short_lived_stt_token_and_server_certified_turn(self) -> None:
        with (
            patch.dict(
                "os.environ",
                {
                    "ELEVENLABS_API_KEY": "server-only-key",
                    "ELEVENLABS_VOICE_ID": "voice-id",
                },
                clear=False,
            ),
            patch(
                "foodgraph.api.ElevenLabsVoiceProvider.realtime_token",
                return_value="sutkn_short_lived",
            ),
            patch(
                "foodgraph.api.ElevenLabsVoiceProvider.speech_chunks",
                return_value=iter([b"audio-", b"stream"]),
            ),
            TestClient(self.app) as client,
        ):
            identity = self.authenticate(client)
            turn = client.post(
                "/api/conversations/turn",
                json={
                    "mode": "live",
                    "question": "Find a spread.",
                    "channel": "voice",
                },
            )
            session_id = turn.json()["session_id"]
            token = client.get("/api/voice/realtime-token")
            audio = client.get(f"/api/voice/speak/{session_id}/1")
            fabricated = client.post(
                "/api/voice/speak",
                json={"content": "Invented answer"},
            )
            old_agent_session = client.get("/api/voice/session")

        self.assertEqual(turn.status_code, 200)
        self.assertEqual(token.status_code, 200)
        self.assertEqual(token.json()["token"], "sutkn_short_lived")
        self.assertEqual(token.headers["cache-control"], "no-store")
        self.assertEqual(audio.status_code, 200)
        self.assertEqual(audio.content, b"audio-stream")
        self.assertEqual(audio.headers["cache-control"], "no-store")
        voice_activity = next(
            activity for activity in identity.activities
            if activity["kind"] == "voice"
        )
        self.assertEqual(
            voice_activity["context"],
            {
                "provider": "elevenlabs",
                "audio_stored": False,
                "session_id": session_id,
                "turn_index": 1,
            },
        )
        self.assertEqual(fabricated.status_code, 404)
        self.assertEqual(old_agent_session.status_code, 404)

    def test_voice_agent_url_is_short_lived_and_authenticated(self) -> None:
        with (
            patch.dict(
                "os.environ",
                {
                    "ELEVENLABS_API_KEY": "server-only-key",
                    "ELEVENLABS_AGENT_ID": "agent_foodgraph",
                },
                clear=False,
            ),
            patch(
                "foodgraph.api.ElevenLabsVoiceProvider.conversation_signed_url",
                return_value="wss://api.elevenlabs.io/v1/convai/conversation?signed=1",
            ),
            TestClient(self.app) as client,
        ):
            unauthenticated = client.get("/api/voice/conversation-url")
            self.authenticate(client)
            signed = client.get("/api/voice/conversation-url")

        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(signed.status_code, 200)
        self.assertTrue(signed.json()["signed_url"].startswith("wss://"))
        self.assertEqual(signed.headers["cache-control"], "no-store")

    def test_private_call_is_ephemeral_and_voice_only(self) -> None:
        with (
            patch.dict(
                "os.environ",
                {
                    "ELEVENLABS_API_KEY": "server-only-key",
                    "ELEVENLABS_VOICE_ID": "voice-id",
                },
                clear=False,
            ),
            patch(
                "foodgraph.api.ElevenLabsVoiceProvider.speech_chunks",
                return_value=iter([b"private-audio"]),
            ),
            TestClient(self.app) as client,
        ):
            identity = self.authenticate(client)
            turn = client.post(
                "/api/conversations/turn",
                json={
                    "mode": "live",
                    "question": "Private spoken question.",
                    "channel": "voice",
                    "private_call": True,
                },
            )
            invalid = client.post(
                "/api/conversations/turn",
                json={
                    "mode": "live",
                    "question": "Text must not claim private call mode.",
                    "channel": "text",
                    "private_call": True,
                },
            )
            audio = client.get(
                f"/api/voice/speak/{turn.json()['session_id']}/1"
            )
            cleared = client.delete(
                f"/api/conversations/{turn.json()['session_id']}"
            )

        self.assertEqual(turn.status_code, 200)
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(audio.status_code, 200)
        self.assertEqual(audio.content, b"private-audio")
        self.assertEqual(cleared.json(), {"cleared": True})
        self.assertEqual(identity.saved_conversations, [])
        self.assertEqual(identity.activities, [])

    def test_audit_requires_an_authenticated_local_session(self) -> None:
        with TestClient(self.app) as client:
            response = client.post(
                "/api/audit",
                json={"code": "12345678", "allergen_tag": "en:milk"},
            )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.runtime.calls, [])

    def test_audit_withheld_results_are_public_and_record_safe_metadata(self) -> None:
        for reason in ("product_not_found", "allergen_not_declared", "provenance_missing"):
            with self.subTest(reason=reason):
                self.runtime.calls.clear()
                self.runtime.audit = lambda code, allergen, reason=reason: {
                    "status": "withheld",
                    "target": {"code": code, "allergen_tag": allergen},
                    "reason": {"code": reason, "message": "Safe public explanation."},
                    "traversal": {"cypher": "MATCH (p:Product) RETURN p", "read_only": True, "executed": False},
                }  # type: ignore[method-assign]
                with TestClient(self.app) as client:
                    identity = self.authenticate(client)
                    response = client.post(
                        "/api/audit",
                        json={"code": "12345678", "allergen_tag": "en:milk"},
                    )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["reason"]["code"], reason)
                self.assertNotIn("private", response.text.casefold())
                self.assertEqual(identity.activities[0]["context"], {
                    "code": "12345678",
                    "allergen": "en:milk",
                    "status": "withheld",
                    "reason": reason,
                })

    def test_audit_candidate_uses_the_graph_source_identifier(self) -> None:
        runtime = FoodGraphRuntime.__new__(FoodGraphRuntime)
        runtime.driver = object()
        runtime.settings = type("Settings", (), {"database": "foodgraph"})()
        runtime.products = [
            {
                "code": "12345678",
                "product_name": "Demo",
                "brands_tags": [],
                "allergens_tags": ["en:milk"],
            }
        ]
        evidence = AuditEvidence(
            code="12345678",
            fact_id="a" * 64,
            declared_allergen="en:milk",
            source_field="allergens_tags[]",
            source_url="https://example.test/product/12345678",
            captured_at="2026-07-21T12:00:00Z",
            source_modified_at=1773235398,
            source_agent="openfoodfacts-community",
            confidence=1.0,
            confidence_kind="structured-copy",
        )
        with patch("foodgraph.api.fetch_allergen_evidence", return_value=evidence):
            result = runtime.audit("12345678", "en:milk")
        self.assertEqual(
            result["candidate"]["evidence"][0]["source_id"],
            "off:12345678@1773235398",
        )
        self.assertEqual(result["status"], "verified")
        self.assertTrue(result["traversal"]["executed"])

    def test_runtime_audit_withholds_each_missing_proof_stage(self) -> None:
        runtime = FoodGraphRuntime.__new__(FoodGraphRuntime)
        runtime.driver = object()
        runtime.settings = type("Settings", (), {"database": "foodgraph"})()
        runtime.products = [{"code": "12345678", "product_name": "Demo", "allergens_tags": ["en:milk"]}]
        self.assertEqual(
            runtime.audit("99999999", "en:milk")["reason"]["code"],
            "product_not_found",
        )
        self.assertEqual(
            runtime.audit("12345678", "en:peanuts")["reason"]["code"],
            "allergen_not_declared",
        )
        with patch("foodgraph.api.fetch_allergen_evidence", side_effect=EvidenceNotFound("private database detail")):
            withheld = runtime.audit("12345678", "en:milk")
        self.assertEqual(withheld["status"], "withheld")
        self.assertEqual(withheld["reason"]["code"], "provenance_missing")
        self.assertNotIn("private database detail", json.dumps(withheld))


if __name__ == "__main__":
    unittest.main()
