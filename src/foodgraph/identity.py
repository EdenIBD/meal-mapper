"""Local-first accounts, private recipe drafts and concise activity history.

The API intentionally uses an opaque session cookie instead of placing user
data or a signed identity payload in the browser.  All writes are scoped to the
local FoodGraph Neo4j database by the caller's existing runtime boundary.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4


EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PASSWORD_ITERATIONS = 600_000
SESSION_DAYS = 14
DEMO_LOGIN_ALIAS = "admin"
DEMO_LOGIN_EMAIL = "admin@foodgraph.local"


class IdentityError(RuntimeError):
    """Base class for public, actionable identity errors."""


class IdentityConflict(IdentityError):
    """Raised when an email is already registered."""


class AuthenticationRequired(IdentityError):
    """Raised when a protected route has no valid local session."""


class OwnershipRequired(IdentityError):
    """Raised when a local user attempts to access someone else's draft."""


class RecipeStateError(IdentityError):
    """Raised when a recipe state transition is not valid."""


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _future(days: int) -> str:
    return (
        (datetime.now(UTC) + timedelta(days=days))
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def normalize_email(email: str) -> str:
    value = email.strip().casefold()
    if not EMAIL_RE.fullmatch(value) or len(value) > 254:
        raise IdentityError("Enter a valid email address.")
    return value


def validate_password(password: str) -> str:
    if len(password) < 10:
        raise IdentityError("Use a password with at least 10 characters.")
    if len(password) > 256:
        raise IdentityError("Password is too long.")
    return password


def _password_verifier(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "$".join(
        (
            "pbkdf2_sha256",
            str(PASSWORD_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(derived).decode("ascii"),
        )
    )


def hash_password(password: str) -> str:
    return _password_verifier(validate_password(password))


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, raw_iterations, raw_salt, raw_hash = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(raw_iterations)
        if iterations < 100_000 or iterations > 2_000_000:
            return False
        salt = base64.urlsafe_b64decode(raw_salt.encode("ascii"))
        expected = base64.urlsafe_b64decode(raw_hash.encode("ascii"))
    except (TypeError, ValueError):
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual, expected)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _json(value: Mapping[str, Any] | Sequence[Any] | None) -> str:
    return json.dumps(value or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _load_json(value: Any, fallback: Any) -> Any:
    if not isinstance(value, str):
        return fallback
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return fallback
    return parsed


class IdentityStore:
    """Neo4j-backed local account boundary with no browser-visible secret."""

    def __init__(self, driver: Any, database: str) -> None:
        self.driver = driver
        self.database = database

    def ensure_local_demo_user(self) -> None:
        """Idempotently seed the intentionally weak localhost-only demo login."""

        created_at = utc_now()
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MERGE (u:FoodGraphUser {email: $email})
                ON CREATE SET
                  u.id = $id,
                  u.display_name = 'Admin',
                  u.created_at = $created_at,
                  u.project = 'foodgraph-user-data'
                SET u.password_verifier = $password_verifier,
                    u.updated_at = $created_at
                MERGE (u)-[:HAS_SETTINGS]->(s:FoodGraphUserSettings)
                ON CREATE SET
                  s.id = $settings_id,
                  s.preferences_json = '{}',
                  s.updated_at = $created_at,
                  s.project = 'foodgraph-user-data'
                RETURN u.id AS id
                """,
                id="usr_local_demo_admin",
                email=DEMO_LOGIN_EMAIL,
                password_verifier=_password_verifier(DEMO_LOGIN_ALIAS),
                settings_id="settings_local_demo_admin",
                created_at=created_at,
            ).consume()

    def register(self, *, email: str, password: str, display_name: str) -> tuple[dict[str, Any], str]:
        normalized = normalize_email(email)
        name = display_name.strip()
        if not 2 <= len(name) <= 80:
            raise IdentityError("Display name must be between 2 and 80 characters.")
        verifier = hash_password(password)
        user_id = f"usr_{uuid4().hex}"
        created_at = utc_now()
        query = """
        CREATE (u:FoodGraphUser {
          id: $id, email: $email, display_name: $display_name,
          password_verifier: $password_verifier, created_at: $created_at,
          updated_at: $created_at, project: 'foodgraph-user-data'
        })
        CREATE (s:FoodGraphUserSettings {
          id: $settings_id, preferences_json: '{}', updated_at: $created_at,
          project: 'foodgraph-user-data'
        })
        CREATE (u)-[:HAS_SETTINGS]->(s)
        RETURN u { .id, .email, .display_name, .created_at } AS user
        """
        try:
            with self.driver.session(database=self.database) as session:
                record = session.run(
                    query,
                    id=user_id,
                    email=normalized,
                    display_name=name,
                    password_verifier=verifier,
                    settings_id=f"settings_{uuid4().hex}",
                    created_at=created_at,
                ).single(strict=True)
        except Exception as error:
            if "Constraint" in type(error).__name__ or "already exists" in str(error):
                raise IdentityConflict("An account already exists for this email.") from error
            raise
        return dict(record["user"]), self.create_session(user_id)

    def login(self, *, email: str, password: str) -> tuple[dict[str, Any], str]:
        # The locally seeded presentation account is intentionally reachable
        # with the short demo username, while normal accounts still require an
        # email address and go through the same verifier/session boundary.
        normalized = (
            DEMO_LOGIN_EMAIL
            if email.strip().casefold() == DEMO_LOGIN_ALIAS
            else normalize_email(email)
        )
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """
                MATCH (u:FoodGraphUser {email: $email})
                RETURN u { .id, .email, .display_name, .created_at,
                  password_verifier: u.password_verifier } AS user
                """,
                email=normalized,
            ).single()
        if record is None or not verify_password(password, str(record["user"].get("password_verifier", ""))):
            raise AuthenticationRequired("Email or password is incorrect.")
        user = dict(record["user"])
        user.pop("password_verifier", None)
        return user, self.create_session(str(user["id"]))

    def create_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = utc_now()
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MATCH (u:FoodGraphUser {id: $user_id})
                CREATE (s:FoodGraphAuthSession {
                  id: $id, token_hash: $token_hash, created_at: $now,
                  expires_at: $expires_at, project: 'foodgraph-user-data'
                })
                CREATE (u)-[:HAS_SESSION]->(s)
                RETURN s.id AS id
                """,
                user_id=user_id,
                id=f"ses_{uuid4().hex}",
                token_hash=_token_hash(token),
                now=now,
                expires_at=_future(SESSION_DAYS),
            ).consume()
        return token

    def user_for_token(self, token: str | None) -> dict[str, Any] | None:
        if not token or len(token) > 256:
            return None
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """
                MATCH (u:FoodGraphUser)-[:HAS_SESSION]->(s:FoodGraphAuthSession {
                  token_hash: $token_hash
                })
                WHERE s.expires_at > $now
                OPTIONAL MATCH (u)-[:HAS_SETTINGS]->(settings:FoodGraphUserSettings)
                RETURN u { .id, .email, .display_name, .created_at } AS user,
                       coalesce(settings.preferences_json, '{}') AS preferences
                """,
                token_hash=_token_hash(token),
                now=utc_now(),
            ).single()
        if record is None:
            return None
        user = dict(record["user"])
        user["settings"] = _load_json(record["preferences"], {})
        return user

    def revoke_session(self, token: str | None) -> bool:
        if not token:
            return False
        with self.driver.session(database=self.database) as session:
            result = session.run(
                "MATCH (s:FoodGraphAuthSession {token_hash: $token_hash}) DETACH DELETE s",
                token_hash=_token_hash(token),
            ).consume()
        return result.counters.nodes_deleted > 0

    def update_settings(self, *, user_id: str, preferences: Mapping[str, Any]) -> dict[str, Any]:
        clean = {str(key): value for key, value in preferences.items() if str(key) in {"default_agent_mode", "voice_provider", "locale", "reduced_motion"}}
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """
                MATCH (u:FoodGraphUser {id: $user_id})-[:HAS_SETTINGS]->(s:FoodGraphUserSettings)
                SET s.preferences_json = $preferences, s.updated_at = $updated_at
                RETURN s.preferences_json AS preferences
                """,
                user_id=user_id,
                preferences=_json(clean),
                updated_at=utc_now(),
            ).single(strict=True)
        return _load_json(record["preferences"], {})

    def record_activity(
        self,
        *,
        user_id: str,
        kind: str,
        prompt: str,
        summary: str,
        context: Mapping[str, Any] | None = None,
        snapshot: Mapping[str, Any] | None = None,
    ) -> None:
        if kind not in {"ground", "explorer", "query", "audit", "agent", "recipe", "voice"}:
            raise ValueError("unsupported activity kind")
        activity_context = dict(context or {})
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MATCH (u:FoodGraphUser {id: $user_id})
                CREATE (i:FoodGraphInteraction {
                  id: $id, kind: $kind, prompt: $prompt, summary: $summary,
                  context_json: $context, session_id: $session_id,
                  snapshot_json: $snapshot, snapshot_origin: $snapshot_origin,
                  created_at: $created_at,
                  project: 'foodgraph-user-data'
                })
                CREATE (u)-[:PERFORMED]->(i)
                """,
                user_id=user_id,
                id=f"act_{uuid4().hex}",
                kind=kind,
                prompt=prompt.strip()[:4_000],
                summary=summary.strip()[:4_000],
                context=_json(activity_context),
                snapshot=_json(snapshot),
                snapshot_origin="captured" if snapshot is not None else "",
                session_id=str(activity_context.get("session_id") or ""),
                created_at=utc_now(),
            ).consume()

    def activity(
        self,
        *,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
        query: str = "",
        kind: str = "",
    ) -> list[dict[str, Any]]:
        clean_query = query.strip().lower()
        with self.driver.session(database=self.database) as session:
            rows = session.run(
                """
                MATCH (:FoodGraphUser {id: $user_id})-[:PERFORMED]->(i:FoodGraphInteraction)
                WHERE ($kind = '' OR i.kind = $kind)
                  AND ($search_query = '' OR toLower(i.prompt) CONTAINS $search_query
                    OR toLower(i.summary) CONTAINS $search_query)
                RETURN i { .id, .kind, .prompt, .summary, .created_at,
                  has_snapshot: coalesce(i.snapshot_json, '') <> '',
                  .snapshot_origin,
                  context: i.context_json } AS item
                ORDER BY i.created_at DESC, i.id DESC
                SKIP $offset
                LIMIT $limit
                """,
                user_id=user_id,
                limit=max(1, min(limit, 101)),
                offset=max(0, offset),
                search_query=clean_query,
                kind=kind,
            )
            items = [dict(record["item"]) for record in rows]
        for item in items:
            item["context"] = _load_json(item.get("context"), {})
        return items

    def activity_item(self, *, user_id: str, activity_id: str) -> dict[str, Any]:
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """
                MATCH (:FoodGraphUser {id: $user_id})-[:PERFORMED]->(i:FoodGraphInteraction {id: $activity_id})
                RETURN i { .id, .kind, .prompt, .summary, .created_at,
                  has_snapshot: coalesce(i.snapshot_json, '') <> '',
                  .snapshot_origin,
                  context: i.context_json, snapshot: i.snapshot_json } AS item
                """,
                user_id=user_id,
                activity_id=activity_id,
            ).single()
        if record is None:
            raise OwnershipRequired("History item was not found.")
        item = dict(record["item"])
        item["context"] = _load_json(item.get("context"), {})
        item["snapshot"] = _load_json(item.get("snapshot"), None)
        return item

    def list_recipes(self, *, user_id: str) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            rows = session.run(
                """
                MATCH (:FoodGraphUser {id: $user_id})-[:OWNS]->(r:FoodGraphUserRecipe)
                OPTIONAL MATCH (r)-[:HAS_VERSION]->(v:FoodGraphUserRecipeVersion)
                WITH r, v ORDER BY v.number DESC
                WITH r, collect(v { .id, .number, .status, .title, .summary, .body_json,
                  .source_json, .created_at, .updated_at })[0] AS latest
                RETURN r { .id, .created_at, .updated_at, latest: latest } AS recipe
                ORDER BY r.updated_at DESC
                """,
                user_id=user_id,
            )
            recipes = [dict(record["recipe"]) for record in rows]
        for recipe in recipes:
            latest = recipe.get("latest")
            if isinstance(latest, Mapping):
                latest = dict(latest)
                latest["body"] = _load_json(latest.pop("body_json", "{}"), {})
                latest["source"] = _load_json(latest.pop("source_json", "{}"), {})
                recipe["latest"] = latest
        return recipes

    def save_conversation(self, *, user_id: str, conversation_id: str, mode: str, language: str, turns: Sequence[Mapping[str, Any]]) -> None:
        now = utc_now()
        title = str(turns[0].get("question") if turns else "Conversation").strip()[:120]
        compact_turns = []
        for turn in turns:
            response = turn.get("response")
            response = response if isinstance(response, Mapping) else {}
            certificate = response.get("certificate")
            certificate = certificate if isinstance(certificate, Mapping) else {}
            compact_turns.append(
                {
                    "question": str(turn.get("question", "")),
                    "response": {
                        "content": str(response.get("content", "")),
                        "mode": str(response.get("mode", mode)),
                        "certificate": {
                            key: certificate.get(key)
                            for key in (
                                "grounding_check",
                                "answer_mode",
                                "audited_claims",
                                "product_ids",
                                "fact_ids",
                                "sources",
                                "tools_used",
                                "fallback_used",
                                "fallback_reason",
                                "cypher",
                            )
                            if key in certificate
                        },
                    },
                }
            )
        with self.driver.session(database=self.database) as session:
            session.run(
                """MATCH (u:FoodGraphUser {id: $user_id})
                MERGE (c:FoodGraphConversation {id: $conversation_id})
                ON CREATE SET c.created_at = $now, c.project = 'foodgraph-user-data'
                SET c.title = $title, c.mode = $mode, c.language = $language,
                    c.updated_at = $now, c.turns_json = $turns_json
                MERGE (u)-[:OWNS]->(c)""",
                user_id=user_id, conversation_id=conversation_id, title=title,
                mode=mode, language=language, now=now,
                turns_json=json.dumps(compact_turns, ensure_ascii=False, separators=(",", ":")),
            ).consume()

    def conversations(self, *, user_id: str, limit: int = 30) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            rows = session.run(
                """MATCH (:FoodGraphUser {id: $user_id})-[:OWNS]->(c:FoodGraphConversation)
                RETURN c { .id, .title, .mode, .language, .created_at, .updated_at, .turns_json } AS item
                ORDER BY c.updated_at DESC LIMIT $limit""", user_id=user_id, limit=max(1, min(limit, 30)),
            )
            items = [dict(row["item"]) for row in rows]
        for item in items:
            item["turns"] = _load_json(item.pop("turns_json", "[]"), [])
        return items

    def conversation(
        self, *, user_id: str, conversation_id: str
    ) -> dict[str, Any] | None:
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """MATCH (:FoodGraphUser {id: $user_id})-[:OWNS]->
                         (c:FoodGraphConversation {id: $conversation_id})
                RETURN c { .id, .title, .mode, .language, .created_at,
                           .updated_at, .turns_json } AS item
                LIMIT 1""",
                user_id=user_id,
                conversation_id=conversation_id,
            ).single(strict=False)
        if record is None:
            return None
        item = dict(record["item"])
        item["turns"] = _load_json(item.pop("turns_json", "[]"), [])
        return item

    def delete_conversation(self, *, user_id: str, conversation_id: str) -> bool:
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MATCH (:FoodGraphUser {id: $user_id})-[:PERFORMED]->(i:FoodGraphInteraction)
                WHERE i.kind = 'agent' AND (
                  i.session_id = $conversation_id
                  OR i.context_json CONTAINS $legacy_session_id
                )
                DETACH DELETE i
                """,
                user_id=user_id,
                conversation_id=conversation_id,
                legacy_session_id=f'"session_id":"{conversation_id}"',
            ).consume()
            result = session.run(
                "MATCH (:FoodGraphUser {id: $user_id})-[:OWNS]->(c:FoodGraphConversation {id: $conversation_id}) DETACH DELETE c",
                user_id=user_id, conversation_id=conversation_id,
            ).consume()
        return result.counters.nodes_deleted > 0

    def create_recipe(
        self,
        *,
        user_id: str,
        title: str,
        summary: str,
        body: Mapping[str, Any],
        source: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._write_recipe(
            user_id=user_id,
            recipe_id=f"usr_recipe_{uuid4().hex}",
            title=title,
            summary=summary,
            body=body,
            source=source,
            expected_recipe_id=None,
        )

    def update_recipe(
        self,
        *,
        user_id: str,
        recipe_id: str,
        title: str,
        summary: str,
        body: Mapping[str, Any],
        source: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._write_recipe(
            user_id=user_id,
            recipe_id=recipe_id,
            title=title,
            summary=summary,
            body=body,
            source=source,
            expected_recipe_id=recipe_id,
        )

    def _write_recipe(
        self,
        *,
        user_id: str,
        recipe_id: str,
        title: str,
        summary: str,
        body: Mapping[str, Any],
        source: Mapping[str, Any] | None,
        expected_recipe_id: str | None,
    ) -> dict[str, Any]:
        title = title.strip()
        summary = summary.strip()
        if not 3 <= len(title) <= 160:
            raise IdentityError("Recipe title must be between 3 and 160 characters.")
        if len(summary) > 1_000:
            raise IdentityError("Recipe summary is too long.")
        if not isinstance(body, Mapping):
            raise IdentityError("Recipe body must be an object.")
        now = utc_now()
        version_id = f"usr_recipe_version_{uuid4().hex}"
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """
                MATCH (u:FoodGraphUser {id: $user_id})
                OPTIONAL MATCH (u)-[:OWNS]->(existing:FoodGraphUserRecipe {id: $recipe_id})
                WITH u, existing
                WHERE $expected_recipe_id IS NULL OR existing IS NOT NULL
                MERGE (r:FoodGraphUserRecipe {id: $recipe_id})
                ON CREATE SET r.created_at = $now, r.project = 'foodgraph-user-data'
                SET r.updated_at = $now
                MERGE (u)-[:OWNS]->(r)
                OPTIONAL MATCH (r)-[:HAS_VERSION]->(previous:FoodGraphUserRecipeVersion)
                WITH r, coalesce(max(previous.number), 0) AS next_number
                CREATE (v:FoodGraphUserRecipeVersion {
                  id: $version_id, number: next_number + 1, status: 'draft',
                  title: $title, summary: $summary, body_json: $body_json,
                  source_json: $source_json, created_at: $now, updated_at: $now,
                  project: 'foodgraph-user-data'
                })
                CREATE (r)-[:HAS_VERSION]->(v)
                RETURN r { .id, .created_at, .updated_at } AS recipe,
                  v { .id, .number, .status, .title, .summary,
                    .body_json, .source_json, .created_at, .updated_at } AS version
                """,
                user_id=user_id,
                recipe_id=recipe_id,
                expected_recipe_id=expected_recipe_id,
                version_id=version_id,
                title=title,
                summary=summary,
                body_json=_json(body),
                source_json=_json(source),
                now=now,
            ).single()
        if record is None:
            raise OwnershipRequired("You can only update recipes saved in this local account.")
        version = dict(record["version"])
        version["body"] = _load_json(version.pop("body_json"), {})
        version["source"] = _load_json(version.pop("source_json"), {})
        recipe = dict(record["recipe"])
        recipe["latest"] = version
        return recipe

    def publish_recipe(self, *, user_id: str, recipe_id: str) -> dict[str, Any]:
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """
                MATCH (:FoodGraphUser {id: $user_id})-[:OWNS]->(r:FoodGraphUserRecipe {id: $recipe_id})
                MATCH (r)-[:HAS_VERSION]->(v:FoodGraphUserRecipeVersion)
                WITH r, v ORDER BY v.number DESC LIMIT 1
                SET v.status = 'published', v.updated_at = $now, r.updated_at = $now
                RETURN r { .id, .created_at, .updated_at } AS recipe,
                  v { .id, .number, .status, .title, .summary,
                    .body_json, .source_json, .created_at, .updated_at } AS version
                """,
                user_id=user_id,
                recipe_id=recipe_id,
                now=utc_now(),
            ).single()
        if record is None:
            raise OwnershipRequired("You can only publish recipes saved in this local account.")
        version = dict(record["version"])
        version["body"] = _load_json(version.pop("body_json"), {})
        version["source"] = _load_json(version.pop("source_json"), {})
        recipe = dict(record["recipe"])
        recipe["latest"] = version
        return recipe
