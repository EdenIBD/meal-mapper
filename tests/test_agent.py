from __future__ import annotations

import unittest
import json
from pathlib import Path
from unittest.mock import patch

from foodgraph.agent import (
    ReplayChatEndpoint,
    SYSTEM_PROMPT,
    StepBudgetExceeded,
    load_replay,
    redact_sensitive,
    run_agent_loop,
)
from foodgraph.agent_tools import TOOL_SCHEMAS, FoodGraphTools, build_runtime_tools
from foodgraph.audit import AuditEvidence
from foodgraph.evidence import AUDIT_TOOL, QUERY_TOOL, SEARCH_TOOL, RunContract
from foodgraph.query import (
    CANONICAL_TEXT2CYPHER_QUESTION,
    REVIEWED_CANONICAL_CYPHER,
    validate_cypher,
)
from foodgraph.retrieval import CANONICAL_GRAPHRAG_QUESTION


ROOT = Path(__file__).resolve().parents[1]
AUDIT_FACT_ID = "d2b1010ac038e014e56e8f3fc775e89d9b6cfd74fc52c43a886bf6c5b9e8a260"


def search_result(_question: str) -> dict:
    return {
        "fallback_used": True,
        "candidates": [
            {
                "code": "16256163",
                "product": "Poulain",
                "brands": ["poulain"],
                "nutriscore": "e",
                "declared_allergens": ["en:milk"],
                "evidence": [
                    {
                        "fact_id": AUDIT_FACT_ID,
                        "predicate": "declares_allergen",
                        "source_id": "source-1",
                        "source_url": "https://example.test/16256163",
                        "captured_at": "2026-07-21T12:00:00Z",
                    }
                ],
            }
        ],
    }


def query_result(cypher: str) -> dict:
    decision = validate_cypher(cypher)
    return {
        "cypher": cypher,
        "validation": decision,
        "explain": {"ok": True} if decision["valid"] else None,
        "rows": [{"brand": "demo", "product_count": 2}] if decision["valid"] else [],
        "error": decision["error"],
        "fallback_used": False,
    }


def audit_result(code: str, allergen_tag: str) -> AuditEvidence:
    return AuditEvidence(
        code=code,
        fact_id=AUDIT_FACT_ID,
        declared_allergen=allergen_tag,
        source_field="allergens_tags[]",
        source_url=f"https://example.test/{code}",
        captured_at="2026-07-21T12:00:00Z",
        source_modified_at=1_700_000_000,
        source_agent="Open Food Facts community",
        confidence=1.0,
        confidence_kind="structured-copy",
    )


def tools() -> FoodGraphTools:
    return FoodGraphTools(
        search_products=search_result,
        query_graph=query_result,
        audit_claim=audit_result,
    )


class AgentToolTests(unittest.TestCase):
    def test_registry_and_schema_names_match_exactly(self) -> None:
        instance = tools()
        schema_names = {schema["function"]["name"] for schema in TOOL_SCHEMAS}
        self.assertEqual(schema_names, set(instance.registry))
        self.assertEqual(schema_names, {SEARCH_TOOL, QUERY_TOOL, AUDIT_TOOL})

    def test_query_repair_preserves_question(self) -> None:
        instance = tools()
        invalid = instance.foodgraph_query_graph(
            "same question", "MATCH (p:Product) RETURN p.code"
        )
        self.assertFalse(invalid["passed"])
        self.assertIn("LIMIT", invalid["repair_hint"])
        valid = instance.foodgraph_query_graph(
            "same question", "MATCH (p:Product) RETURN p.code LIMIT 5"
        )
        self.assertTrue(valid["passed"])
        with self.assertRaisesRegex(ValueError, "cannot change"):
            instance.foodgraph_query_graph(
                "changed question", "MATCH (p:Product) RETURN p.code LIMIT 5"
            )

    def test_trace_redacts_secret_like_keys(self) -> None:
        value = redact_sensitive(
            {"question": "ok", "api_key": "private", "nested": {"password": "x"}}
        )
        self.assertEqual(value["api_key"], "[REDACTED]")
        self.assertEqual(value["nested"]["password"], "[REDACTED]")
        self.assertEqual(value["question"], "ok")

        message = redact_sensitive(
            "failed: password=visible api_key:'also-visible' "
            "Authorization: Bearer bearer-visible sk-abcdefgh12345678"
        )
        self.assertNotIn("visible", message)
        self.assertNotIn("abcdefgh", message)
        self.assertEqual(message.count("[REDACTED]"), 4)

    def test_audit_must_follow_search_and_use_a_returned_product(self) -> None:
        instance = tools()
        with self.assertRaisesRegex(ValueError, "successful product search"):
            instance.foodgraph_audit_claim("16256163", "en:milk")

        instance.foodgraph_search_products("find a spread")
        with self.assertRaisesRegex(ValueError, "preceding search"):
            instance.foodgraph_audit_claim("99999999", "en:milk")

        audited = instance.foodgraph_audit_claim("16256163", "en:milk")
        self.assertEqual(audited["product_ids"], ["16256163"])

    def test_replay_loader_rejects_non_assistant_items(self) -> None:
        replay = load_replay(ROOT / "data/agent/search_audit_replay.json")
        self.assertEqual(len(replay), 3)

    def test_scalar_product_codes_are_not_split_into_characters(self) -> None:
        instance = FoodGraphTools(
            search_products=search_result,
            query_graph=lambda cypher: {
                "cypher": cypher,
                "validation": {"valid": True, "error": None},
                "rows": [{"product_codes": "12345678"}],
                "error": None,
            },
            audit_claim=audit_result,
        )
        result = instance.foodgraph_query_graph(
            "question", "MATCH (p:Product) RETURN p.code LIMIT 1"
        )
        self.assertEqual(result["product_ids"], ["12345678"])

    def test_replay_runtime_never_calls_live_embedding(self) -> None:
        fallback_path = ROOT / "data/fixtures/fallbacks.json"
        fallback = json.loads(fallback_path.read_text(encoding="utf-8"))
        calls = 0

        def live_embedding(_question: str) -> list[float]:
            nonlocal calls
            calls += 1
            raise AssertionError("live embedding must not run")

        instance = build_runtime_tools(
            driver=object(),
            database="foodgraph",
            products=[
                {
                    "categories_tags": ["en:breakfasts"],
                    "allergens_tags": ["en:milk"],
                }
            ],
            fixture_sha256=fallback["fixture_sha256"],
            embedding_model=fallback["model"],
            fallback_path=fallback_path,
            embed_question=live_embedding,
            use_live_embeddings=False,
        )
        with patch(
            "foodgraph.agent_tools.retrieve_grounded_context",
            return_value=search_result(CANONICAL_GRAPHRAG_QUESTION),
        ):
            result = instance.foodgraph_search_products(CANONICAL_GRAPHRAG_QUESTION)

        self.assertEqual(calls, 0)
        self.assertTrue(result["fallback_used"])


class AgentLoopTests(unittest.TestCase):
    def test_system_prompt_blocks_health_and_safety_inferences(self) -> None:
        self.assertIn("Do not describe a product as healthy", SYSTEM_PROMPT)
        self.assertIn("missing declaration", SYSTEM_PROMPT)

    def test_system_prompt_is_injected_exactly_once(self) -> None:
        class RecordingEndpoint:
            def __init__(self) -> None:
                self.messages: list[dict] = []

            def complete(self, *, messages, tools, tool_choice="auto") -> dict:
                del tools, tool_choice
                self.messages = list(messages)
                return {"role": "assistant", "content": ""}

        endpoint = RecordingEndpoint()
        with self.assertRaises(StepBudgetExceeded):
            run_agent_loop(
                endpoint,
                question="search",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": "search"},
                ],
                tools=TOOL_SCHEMAS,
                registry=tools().registry,
                contract=RunContract(required_tools=(SEARCH_TOOL,)),
                max_steps=1,
            )
        prompts = [
            message
            for message in endpoint.messages
            if message.get("role") == "system"
            and message.get("content") == SYSTEM_PROMPT
        ]
        self.assertEqual(len(prompts), 1)
        self.assertEqual(endpoint.messages[0], prompts[0])

    def test_search_and_audit_replay_emits_certificate(self) -> None:
        instance = tools()
        endpoint = ReplayChatEndpoint(
            load_replay(ROOT / "data/agent/search_audit_replay.json")
        )
        run = run_agent_loop(
            endpoint,
            question=CANONICAL_GRAPHRAG_QUESTION,
            messages=[{"role": "user", "content": CANONICAL_GRAPHRAG_QUESTION}],
            tools=TOOL_SCHEMAS,
            registry=instance.registry,
            contract=RunContract(required_tools=(SEARCH_TOOL, AUDIT_TOOL)),
        )
        self.assertEqual(run["steps"], 3)
        self.assertEqual(
            [event["tool"] for event in run["trace"]], [SEARCH_TOOL, AUDIT_TOOL]
        )
        self.assertEqual(run["certificate"]["grounding_check"], "passed")
        self.assertEqual(
            run["certificate"]["answer_mode"], "deterministic-tool-evidence"
        )
        self.assertEqual(run["certificate"]["product_ids"], ("16256163",))
        self.assertEqual(
            run["certificate"]["audited_claims"][0]["product_id"], "16256163"
        )
        self.assertNotIn("grounded search result", run["content"])

    def test_query_repair_replay_records_failed_then_passed_observation(self) -> None:
        instance = tools()
        endpoint = ReplayChatEndpoint(
            load_replay(ROOT / "data/agent/query_repair_replay.json")
        )
        run = run_agent_loop(
            endpoint,
            question=CANONICAL_TEXT2CYPHER_QUESTION,
            messages=[{"role": "user", "content": CANONICAL_TEXT2CYPHER_QUESTION}],
            tools=TOOL_SCHEMAS,
            registry=instance.registry,
            contract=RunContract(required_tools=(QUERY_TOOL,), require_source=False),
        )
        self.assertFalse(run["trace"][0]["result"]["passed"])
        self.assertTrue(run["trace"][1]["result"]["passed"])
        self.assertEqual(
            " ".join(run["certificate"]["cypher"].split()),
            " ".join(REVIEWED_CANONICAL_CYPHER.split()),
        )

    def test_premature_answer_is_blocked_until_required_tool_runs(self) -> None:
        endpoint = ReplayChatEndpoint(
            [
                {"role": "assistant", "content": "I know the answer."},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "search",
                            "type": "function",
                            "function": {
                                "name": SEARCH_TOOL,
                                "arguments": '{"question": "search"}',
                            },
                        }
                    ],
                },
                {"role": "assistant", "content": "Product 16256163 is grounded."},
            ]
        )
        instance = tools()
        run = run_agent_loop(
            endpoint,
            question="search",
            messages=[{"role": "user", "content": "search"}],
            tools=TOOL_SCHEMAS,
            registry=instance.registry,
            contract=RunContract(required_tools=(SEARCH_TOOL,)),
            max_steps=3,
        )
        reminders = [
            message
            for message in run["messages"]
            if message.get("role") == "system"
            and "blocked" in message.get("content", "")
        ]
        self.assertEqual(len(reminders), 1)

    def test_search_audit_contract_can_finish_after_two_premature_answers(self) -> None:
        endpoint = ReplayChatEndpoint(
            [
                {"role": "assistant", "content": "I can answer without tools."},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "search",
                            "type": "function",
                            "function": {
                                "name": SEARCH_TOOL,
                                "arguments": '{"question": "find oats"}',
                            },
                        }
                    ],
                },
                {"role": "assistant", "content": "The search is enough."},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "audit",
                            "type": "function",
                            "function": {
                                "name": AUDIT_TOOL,
                                "arguments": (
                                    '{"code": "16256163", "allergen_tag": "en:milk"}'
                                ),
                            },
                        }
                    ],
                },
                {
                    "role": "assistant",
                    "content": "Product 16256163 has an audited milk declaration.",
                },
            ]
        )
        instance = tools()
        run = run_agent_loop(
            endpoint,
            question="find oats",
            messages=[{"role": "user", "content": "find oats"}],
            tools=TOOL_SCHEMAS,
            registry=instance.registry,
            contract=RunContract(required_tools=(SEARCH_TOOL, AUDIT_TOOL)),
            max_steps=6,
        )
        self.assertEqual(run["steps"], 5)
        self.assertEqual(
            [event["tool"] for event in run["trace"]],
            [SEARCH_TOOL, AUDIT_TOOL],
        )
        self.assertEqual(run["certificate"]["grounding_check"], "passed")

    def test_free_form_model_claim_is_replaced_by_deterministic_evidence(self) -> None:
        endpoint = ReplayChatEndpoint(
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "search",
                            "type": "function",
                            "function": {
                                "name": SEARCH_TOOL,
                                "arguments": '{"question": "find milk products"}',
                            },
                        }
                    ],
                },
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "audit",
                            "type": "function",
                            "function": {
                                "name": AUDIT_TOOL,
                                "arguments": (
                                    '{"code": "16256163", "allergen_tag": "en:milk"}'
                                ),
                            },
                        }
                    ],
                },
                {
                    "role": "assistant",
                    "content": (
                        "Product 16256163 declares en:milk and was launched in 2020 "
                        "with a red package."
                    ),
                },
            ]
        )
        run = run_agent_loop(
            endpoint,
            question="find milk products",
            messages=[{"role": "user", "content": "find milk products"}],
            tools=TOOL_SCHEMAS,
            registry=tools().registry,
            contract=RunContract(required_tools=(SEARCH_TOOL, AUDIT_TOOL)),
        )
        self.assertNotIn("2020", run["content"])
        self.assertNotIn("red package", run["content"])
        self.assertIn("Poulain", run["content"])
        self.assertIn("milk", run["content"])
        self.assertNotIn("16256163", run["content"])

    def test_tool_call_budget_applies_to_a_single_model_turn(self) -> None:
        calls = 0

        def counted_search(_question: str) -> dict:
            nonlocal calls
            calls += 1
            return search_result(_question)

        tool_calls = [
            {
                "id": f"search-{index}",
                "type": "function",
                "function": {
                    "name": SEARCH_TOOL,
                    "arguments": '{"question": "search"}',
                },
            }
            for index in range(3)
        ]
        endpoint = ReplayChatEndpoint([{"role": "assistant", "tool_calls": tool_calls}])
        with self.assertRaisesRegex(StepBudgetExceeded, "tool calls"):
            run_agent_loop(
                endpoint,
                question="search",
                messages=[{"role": "user", "content": "search"}],
                tools=TOOL_SCHEMAS,
                registry={SEARCH_TOOL: counted_search},
                contract=RunContract(required_tools=(SEARCH_TOOL,)),
                max_steps=2,
            )
        self.assertEqual(calls, 0)

    def test_search_tool_cannot_change_the_original_question(self) -> None:
        endpoint = ReplayChatEndpoint(
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "search",
                            "type": "function",
                            "function": {
                                "name": SEARCH_TOOL,
                                "arguments": '{"question": "find chocolate spread"}',
                            },
                        }
                    ],
                },
                {"role": "assistant", "content": "Product 16256163."},
            ]
        )
        with self.assertRaises(StepBudgetExceeded):
            run_agent_loop(
                endpoint,
                question="find oat cereal",
                messages=[{"role": "user", "content": "find oat cereal"}],
                tools=TOOL_SCHEMAS,
                registry={
                    SEARCH_TOOL: lambda **_kwargs: self.fail(
                        "mismatched search must not execute"
                    )
                },
                contract=RunContract(required_tools=(SEARCH_TOOL,)),
                max_steps=2,
            )

    def test_step_budget_is_enforced(self) -> None:
        endpoint = ReplayChatEndpoint(
            [
                {"role": "assistant", "content": "no tools"},
                {"role": "assistant", "content": "still no tools"},
            ]
        )
        with self.assertRaises(StepBudgetExceeded):
            run_agent_loop(
                endpoint,
                question="search",
                messages=[{"role": "user", "content": "search"}],
                tools=TOOL_SCHEMAS,
                registry=tools().registry,
                contract=RunContract(required_tools=(SEARCH_TOOL,)),
                max_steps=2,
            )


if __name__ == "__main__":
    unittest.main()
