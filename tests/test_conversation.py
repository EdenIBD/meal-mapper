from __future__ import annotations

import unittest

from foodgraph.conversation import (
    ConversationBusy,
    ConversationLimitReached,
    ConversationModeMismatch,
    ConversationNotFound,
    ConversationSessionStore,
    compact_history_messages,
    resolve_contextual_followup,
)
from foodgraph.evidence import SEARCH_TOOL


PRODUCTS = [
    {
        "code": "12345678",
        "product_name": "First spread",
        "nutriscore_grade": "c",
        "allergens_tags": ["en:milk", "en:nuts"],
        "source_url": "https://example.test/12345678",
    },
    {
        "code": "87654321",
        "product_name": "Second spread",
        "nutriscore_grade": "d",
        "allergens_tags": ["en:nuts"],
        "source_url": "https://example.test/87654321",
    },
]


def previous_response() -> dict:
    return {
        "mode": "replay",
        "question": "Find spreads.",
        "content": "Certified result.",
        "steps": 3,
        "trace": [
            {
                "step": 1,
                "tool": SEARCH_TOOL,
                "result": {
                    "ok": True,
                    "product_ids": ["12345678", "87654321"],
                    "fact_ids": [],
                    "sources": [
                        {
                            "url": "https://example.test/12345678",
                            "captured_at": "2026-07-21T12:00:00Z",
                        },
                        {
                            "url": "https://example.test/87654321",
                            "captured_at": "2026-07-21T12:00:00Z",
                        },
                    ],
                    "fallback_used": False,
                },
            }
        ],
        "certificate": {
            "grounding_check": "passed",
            "answer_mode": "deterministic-tool-evidence",
            "tools_used": [SEARCH_TOOL],
            "product_ids": ["12345678", "87654321"],
            "fact_ids": [],
            "sources": [
                {
                    "url": "https://example.test/12345678",
                    "captured_at": "2026-07-21T12:00:00Z",
                },
                {
                    "url": "https://example.test/87654321",
                    "captured_at": "2026-07-21T12:00:00Z",
                },
            ],
            "fallback_used": False,
            "steps": 3,
        },
    }


def audit_claim(code: str, allergen_tag: str) -> dict:
    return {
        "answer": f"Product {code} declares {allergen_tag}.",
        "evidence": {
            "code": code,
            "fact_id": "a" * 64,
            "declared_allergen": allergen_tag,
            "source_field": "allergens_tags[]",
            "source_url": f"https://example.test/{code}",
            "captured_at": "2026-07-21T12:00:00Z",
            "source_agent": "fixture",
            "confidence": 1.0,
            "confidence_kind": "structured-copy",
        },
    }


class ConversationStoreTests(unittest.TestCase):
    def test_store_binds_private_call_policy_to_session(self) -> None:
        store = ConversationSessionStore(max_sessions=2, max_turns=2)
        session_id, _ = store.prepare(
            session_id=None,
            mode="replay",
            owner_id="user-a",
            private_call=True,
        )
        self.assertTrue(store.is_private(session_id, owner_id="user-a"))
        store.release(session_id, owner_id="user-a")
        with self.assertRaises(ConversationModeMismatch):
            store.prepare(
                session_id=session_id,
                mode="replay",
                owner_id="user-a",
                private_call=False,
            )

    def test_store_enforces_turn_limit_and_returns_copies(self) -> None:
        store = ConversationSessionStore(max_sessions=2, max_turns=1)
        session_id, history = store.prepare(session_id=None, mode="live")
        self.assertEqual(history, ())
        snapshot = store.append(
            session_id=session_id,
            question="Question",
            response=previous_response(),
        )
        self.assertFalse(snapshot["can_continue"])
        snapshot["turns"][0]["question"] = "mutated copy"
        self.assertEqual(store.snapshot(session_id)["turns"][0]["question"], "Question")
        with self.assertRaises(ConversationLimitReached):
            store.prepare(session_id=session_id, mode="live")

    def test_store_evicts_least_recently_used_session(self) -> None:
        store = ConversationSessionStore(max_sessions=1, max_turns=2)
        first, _ = store.prepare(session_id=None, mode="replay")
        store.release(first)
        second, _ = store.prepare(session_id=None, mode="replay")
        self.assertNotEqual(first, second)
        with self.assertRaises(ConversationNotFound):
            store.prepare(session_id=first, mode="replay")
        store.release(second)
        self.assertEqual(store.prepare(session_id=second, mode="replay")[0], second)

    def test_store_binds_turns_to_owner_and_serializes_requests(self) -> None:
        store = ConversationSessionStore(max_sessions=2, max_turns=2)
        session_id, _ = store.prepare(
            session_id=None,
            mode="live",
            owner_id="user-a",
        )
        with self.assertRaises(ConversationBusy):
            store.prepare(
                session_id=session_id,
                mode="live",
                owner_id="user-a",
            )
        with self.assertRaises(ConversationNotFound):
            store.snapshot(session_id, owner_id="user-b")
        store.append(
            session_id=session_id,
            question="Question",
            response=previous_response(),
            owner_id="user-a",
        )
        self.assertEqual(
            store.turn_response(session_id, 1, owner_id="user-a")["content"],
            previous_response()["content"],
        )

    def test_store_restores_a_saved_owner_scoped_thread(self) -> None:
        store = ConversationSessionStore(max_sessions=2, max_turns=3)
        snapshot = store.restore(
            session_id="saved-conversation-1",
            mode="live",
            turns=[
                {
                    "question": "Saved question",
                    "response": previous_response(),
                }
            ],
            owner_id="user-a",
        )
        self.assertEqual(snapshot["turn_count"], 1)
        self.assertEqual(snapshot["turns"][0]["index"], 1)
        self.assertEqual(
            store.prepare(
                session_id="saved-conversation-1",
                mode="live",
                owner_id="user-a",
            )[1][0]["question"],
            "Saved question",
        )
        with self.assertRaises(ConversationNotFound):
            store.snapshot("saved-conversation-1", owner_id="user-b")

    def test_store_does_not_restore_over_an_in_flight_turn(self) -> None:
        store = ConversationSessionStore(max_sessions=2, max_turns=3)
        session_id, _ = store.prepare(
            session_id=None,
            mode="live",
            owner_id="user-a",
        )
        with self.assertRaises(ConversationBusy):
            store.restore(
                session_id=session_id,
                mode="live",
                turns=[],
                owner_id="user-a",
            )


class ContextualFollowupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.turns = [
            {
                "index": 1,
                "question": "Find spreads.",
                "response": previous_response(),
            }
        ]

    def test_source_followup_reuses_previous_certificate_without_new_steps(self) -> None:
        response = resolve_contextual_followup(
            question="De unde știm? Arată-mi sursa.",
            turns=self.turns,
            products=PRODUCTS,
            audit_claim=audit_claim,
        )
        assert response is not None
        self.assertEqual(response["context_resolution"], "certificate-reuse")
        self.assertEqual(response["steps"], 0)
        self.assertIn("https://example.test/12345678", response["content"])

    def test_allergen_followup_filters_previous_ids_and_audits_positive_claims(
        self,
    ) -> None:
        response = resolve_contextual_followup(
            question="Care dintre ele declară lapte?",
            turns=self.turns,
            products=PRODUCTS,
            audit_claim=audit_claim,
        )
        assert response is not None
        self.assertEqual(
            response["context_resolution"], "previous-set-allergen-filter"
        )
        self.assertEqual(response["certificate"]["product_ids"], ("12345678",))
        self.assertEqual(response["certificate"]["grounding_check"], "passed")
        self.assertIn("First spread", response["content"])
        self.assertIn("milk", response["content"])
        self.assertNotIn("12345678", response["content"])

    def test_first_two_comparison_uses_fixture_fields(self) -> None:
        response = resolve_contextual_followup(
            question="Compară primele două.",
            turns=self.turns,
            products=PRODUCTS,
            audit_claim=audit_claim,
        )
        assert response is not None
        self.assertEqual(
            response["context_resolution"], "previous-set-comparison"
        )
        self.assertIn("First spread", response["content"])
        self.assertIn("Second spread", response["content"])
        self.assertIn("not a health or safety ranking", response["content"])

    def test_compact_history_contains_certified_ids_not_raw_trace(self) -> None:
        messages = compact_history_messages(self.turns)
        self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
        self.assertIn("12345678", messages[1]["content"])
        self.assertNotIn("duration_ms", messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
