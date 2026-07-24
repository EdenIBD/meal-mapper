from __future__ import annotations

import unittest
import json

from foodgraph.identity import (
    IdentityError,
    IdentityStore,
    OwnershipRequired,
    hash_password,
    normalize_email,
    validate_password,
    verify_password,
)


class _Counters:
    nodes_deleted = 1


class _Result:
    counters = _Counters()

    def __init__(self, rows=()):
        self.rows = list(rows)

    def __iter__(self):
        return iter(self.rows)

    def consume(self):
        return self

    def single(self, strict=False):
        del strict
        return self.rows[0] if self.rows else None


class _Session:
    def __init__(self, calls):
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def run(self, query, **params):
        self.calls.append((query, params))
        if "RETURN c {" in query:
            return _Result([{"item": {"id": "conversation-1", "title": "Question", "turns_json": "[]"}}])
        return _Result()


class _Driver:
    def __init__(self):
        self.calls = []

    def session(self, *, database):
        self.database = database
        return _Session(self.calls)


class IdentityPrimitiveTests(unittest.TestCase):
    def test_password_verifier_is_salted_and_never_contains_password(self) -> None:
        first = hash_password("correct horse battery staple")
        second = hash_password("correct horse battery staple")
        self.assertNotEqual(first, second)
        self.assertNotIn("correct horse", first)
        self.assertTrue(verify_password("correct horse battery staple", first))
        self.assertFalse(verify_password("wrong password", first))

    def test_password_and_email_boundaries_are_public_and_actionable(self) -> None:
        self.assertEqual(normalize_email("  Teo@Example.TEST  "), "teo@example.test")
        with self.assertRaisesRegex(IdentityError, "valid email"):
            normalize_email("not-an-email")
        with self.assertRaisesRegex(IdentityError, "at least 10"):
            validate_password("short")

    def test_local_demo_user_is_seeded_with_a_verifier_without_weakening_registration(self) -> None:
        driver = _Driver()
        store = IdentityStore(driver, "foodgraph")

        store.ensure_local_demo_user()

        query, params = driver.calls[0]
        self.assertIn("MERGE (u:FoodGraphUser", query)
        self.assertEqual(params["email"], "admin@foodgraph.local")
        self.assertNotEqual(params["password_verifier"], "admin")
        self.assertTrue(verify_password("admin", params["password_verifier"]))
        with self.assertRaisesRegex(IdentityError, "at least 10"):
            hash_password("admin")

    def test_empty_activity_journal_does_not_reuse_the_driver_query_argument(self) -> None:
        driver = _Driver()
        store = IdentityStore(driver, "foodgraph")

        self.assertEqual(store.activity(user_id="user-1", query="milk"), [])

        _, params = driver.calls[0]
        self.assertEqual(params["search_query"], "milk")
        self.assertNotIn("query", params)

    def test_activity_snapshot_is_immutable_json_on_the_owner_scoped_entry(self) -> None:
        driver = _Driver()
        store = IdentityStore(driver, "foodgraph")
        snapshot = {
            "version": 1,
            "kind": "ground",
            "status": "completed",
            "result": {"answer": "Saved answer", "rows": [1]},
        }

        store.record_activity(
            user_id="user-1",
            kind="ground",
            prompt="Question",
            summary="Saved answer",
            snapshot=snapshot,
        )
        snapshot["result"]["answer"] = "Changed later"

        query, params = driver.calls[0]
        saved = json.loads(params["snapshot"])
        self.assertIn("CREATE (i:FoodGraphInteraction", query)
        self.assertEqual(saved["result"]["answer"], "Saved answer")
        self.assertIn("snapshot_json: $snapshot", query)
        self.assertIn("snapshot_origin: $snapshot_origin", query)
        self.assertEqual(params["snapshot_origin"], "captured")

    def test_activity_detail_cannot_match_without_the_owner_relationship(self) -> None:
        driver = _Driver()
        store = IdentityStore(driver, "foodgraph")

        with self.assertRaisesRegex(OwnershipRequired, "History item was not found"):
            store.activity_item(
                user_id="other-user",
                activity_id="act_00000000000000000000000000000001",
            )

        query, params = driver.calls[0]
        self.assertIn(
            "(:FoodGraphUser {id: $user_id})-[:PERFORMED]->",
            query,
        )
        self.assertEqual(params["user_id"], "other-user")

    def test_conversations_are_compact_owner_scoped_and_capped(self) -> None:
        driver = _Driver()
        store = IdentityStore(driver, "foodgraph")
        store.save_conversation(
            user_id="user-1",
            conversation_id="conversation-1",
            mode="replay",
            language="ro",
            turns=[
                {
                    "question": "Ce conține produsul?",
                    "response": {
                        "content": "Produsul declară lapte.",
                        "mode": "replay",
                        "trace": [{"sensitive": "not retained"}],
                        "certificate": {
                            "grounding_check": "passed",
                            "product_ids": ["p1"],
                            "fact_ids": ["f1"],
                            "sources": [{"url": "https://example.test"}],
                            "tools_used": ["search"],
                        },
                    },
                }
            ],
        )
        self.assertEqual(len(driver.calls), 1)
        save_query, save_params = driver.calls[0]
        retained = json.loads(save_params["turns_json"])
        self.assertIn("OWNS", save_query)
        self.assertNotIn("trace", retained[0]["response"])
        self.assertEqual(retained[0]["response"]["certificate"]["fact_ids"], ["f1"])
        self.assertNotIn("DETACH DELETE", save_query)

        self.assertEqual(store.conversations(user_id="user-1")[0]["turns"], [])
        self.assertEqual(
            store.conversation(
                user_id="user-1",
                conversation_id="conversation-1",
            )["id"],
            "conversation-1",
        )
        self.assertTrue(store.delete_conversation(user_id="user-1", conversation_id="conversation-1"))
        self.assertIn("PERFORMED", driver.calls[-2][0])
        self.assertEqual(driver.calls[-2][1]["conversation_id"], "conversation-1")
        self.assertIn("OWNS", driver.calls[-1][0])


if __name__ == "__main__":
    unittest.main()
