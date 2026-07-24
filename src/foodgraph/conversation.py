"""Bounded, process-local conversation state and certified follow-up handling."""

from __future__ import annotations

import re
import secrets
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from threading import RLock
from typing import Any

from foodgraph.evidence import (
    AUDIT_TOOL,
    RunContract,
    SEARCH_TOOL,
    build_evidence_certificate,
    render_evidence_answer,
)


SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{16,64}$"
_SESSION_ID_RE = re.compile(SESSION_ID_PATTERN)
_SOURCE_FOLLOWUP_RE = re.compile(
    r"\b(?:source|sources|provenance|evidence|how do we know|where .* from|"
    r"surs[ăa]|surse|sursa|dovad[ăa]|de unde [șs]tim)\b",
    flags=re.IGNORECASE,
)
_COMPARE_FOLLOWUP_RE = re.compile(
    r"\b(?:compare|comparison|compar[ăa]|comparatie|comparație)\b",
    flags=re.IGNORECASE,
)
_SET_REFERENCE_RE = re.compile(
    r"\b(?:which|what|care|dintre|them|ele|acestea|declare|declares|"
    r"declar[ăa]|allergen|alergen)\b",
    flags=re.IGNORECASE,
)
_ALLERGEN_ALIASES = {
    "en:eggs": ("egg", "eggs", "ou", "ouă", "oua"),
    "en:fish": ("fish", "pește", "peste"),
    "en:gluten": ("gluten",),
    "en:lupin": ("lupin",),
    "en:milk": ("milk", "lapte", "lactate"),
    "en:mustard": ("mustard", "muștar", "mustar"),
    "en:nuts": ("nuts", "tree nuts", "nuci"),
    "en:peanuts": ("peanut", "peanuts", "arahide"),
    "en:sesame-seeds": ("sesame", "susan"),
    "en:soybeans": ("soy", "soybeans", "soia"),
    "en:sulphur-dioxide-and-sulphites": (
        "sulphites",
        "sulfites",
        "sulfiți",
        "sulfiti",
    ),
}


class ConversationError(RuntimeError):
    """Base class for public, actionable conversation failures."""


class ConversationNotFound(ConversationError):
    """Raised when a client references an unknown or expired session."""


class ConversationLimitReached(ConversationError):
    """Raised when a session reaches its explicit turn budget."""


class ConversationModeMismatch(ConversationError):
    """Raised when a live/replay session is reused in another mode."""


class ConversationBusy(ConversationError):
    """Raised when another turn is already running for the session."""


class UnsupportedReplayFollowup(ConversationError):
    """Raised when a canned replay cannot honestly answer a new request."""


@dataclass(slots=True)
class _ConversationSession:
    session_id: str
    mode: str
    owner_id: str | None = None
    private_call: bool = False
    in_flight: bool = False
    turns: list[dict[str, Any]] = field(default_factory=list)


class ConversationSessionStore:
    """Small LRU session store; state disappears when the API process stops."""

    def __init__(self, *, max_sessions: int = 64, max_turns: int = 8) -> None:
        if not 1 <= max_sessions <= 1_024:
            raise ValueError("max_sessions must be between 1 and 1024")
        if not 1 <= max_turns <= 32:
            raise ValueError("max_turns must be between 1 and 32")
        self.max_sessions = max_sessions
        self.max_turns = max_turns
        self._sessions: OrderedDict[str, _ConversationSession] = OrderedDict()
        self._lock = RLock()

    def prepare(
        self,
        *,
        session_id: str | None,
        mode: str,
        owner_id: str | None = None,
        private_call: bool = False,
    ) -> tuple[str, tuple[dict[str, Any], ...]]:
        if mode not in {"live", "replay"}:
            raise ValueError("unsupported conversation mode")
        with self._lock:
            if session_id is None:
                while True:
                    candidate = secrets.token_urlsafe(18)
                    if candidate not in self._sessions:
                        session_id = candidate
                        break
                if len(self._sessions) >= self.max_sessions:
                    idle_session_id = next(
                        (
                            existing_id
                            for existing_id, existing in self._sessions.items()
                            if not existing.in_flight
                        ),
                        None,
                    )
                    if idle_session_id is None:
                        raise ConversationBusy(
                            "FoodGraph is still checking the previous turn."
                        )
                    self._sessions.pop(idle_session_id)
                self._sessions[session_id] = _ConversationSession(
                    session_id=session_id,
                    mode=mode,
                    owner_id=owner_id,
                    private_call=private_call,
                )
            else:
                if not _SESSION_ID_RE.fullmatch(session_id):
                    raise ConversationNotFound("Conversation expired or not found.")
                session = self._sessions.get(session_id)
                if session is None:
                    raise ConversationNotFound("Conversation expired or not found.")
                if session.owner_id != owner_id:
                    raise ConversationNotFound("Conversation expired or not found.")
                if session.mode != mode:
                    raise ConversationModeMismatch(
                        "Start a new conversation before changing execution mode."
                    )
                if session.private_call != private_call:
                    raise ConversationModeMismatch(
                        "Start a new conversation before changing its privacy mode."
                    )
                self._sessions.move_to_end(session_id)

            session = self._sessions[session_id]
            if len(session.turns) >= self.max_turns:
                raise ConversationLimitReached(
                    f"This conversation reached its {self.max_turns}-turn limit."
                )
            if session.in_flight:
                raise ConversationBusy(
                    "FoodGraph is still checking the previous turn."
                )
            session.in_flight = True
            return session_id, tuple(deepcopy(session.turns))

    def restore(
        self,
        *,
        session_id: str,
        mode: str,
        turns: Sequence[Mapping[str, Any]],
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        """Restore an owner-scoped durable thread into the bounded process cache."""

        if not _SESSION_ID_RE.fullmatch(session_id):
            raise ConversationNotFound("Conversation expired or not found.")
        if mode not in {"live", "replay"}:
            raise ConversationModeMismatch("The saved conversation mode is invalid.")
        restored: list[dict[str, Any]] = []
        for index, turn in enumerate(turns[: self.max_turns], start=1):
            response = turn.get("response")
            if not isinstance(response, Mapping):
                continue
            restored.append(
                {
                    "index": index,
                    "question": str(turn.get("question") or ""),
                    "response": deepcopy(dict(response)),
                }
            )
        with self._lock:
            existing = self._sessions.get(session_id)
            if existing is not None and existing.in_flight:
                raise ConversationBusy(
                    "FoodGraph is still checking the previous turn."
                )
            self._sessions[session_id] = _ConversationSession(
                session_id=session_id,
                mode=mode,
                owner_id=owner_id,
                turns=restored,
            )
            self._sessions.move_to_end(session_id)
            while len(self._sessions) > self.max_sessions:
                removable = next(
                    (
                        existing_id
                        for existing_id, existing in self._sessions.items()
                        if existing_id != session_id and not existing.in_flight
                    ),
                    None,
                )
                if removable is None:
                    break
                self._sessions.pop(removable)
            return self.snapshot(session_id, owner_id=owner_id)

    def append(
        self,
        *,
        session_id: str,
        question: str,
        response: Mapping[str, Any],
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                raise ConversationNotFound("Conversation expired or not found.")
            turn = {
                "index": len(session.turns) + 1,
                "question": question,
                "response": deepcopy(dict(response)),
            }
            session.turns.append(turn)
            session.in_flight = False
            self._sessions.move_to_end(session_id)
            return self.snapshot(session_id, owner_id=owner_id)

    def release(self, session_id: str, *, owner_id: str | None = None) -> None:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is not None and session.owner_id == owner_id:
                session.in_flight = False

    def snapshot(
        self, session_id: str, *, owner_id: str | None = None
    ) -> dict[str, Any]:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                raise ConversationNotFound("Conversation expired or not found.")
            turn_count = len(session.turns)
            return {
                "session_id": session.session_id,
                "mode": session.mode,
                "turn_count": turn_count,
                "max_turns": self.max_turns,
                "can_continue": turn_count < self.max_turns,
                "turns": deepcopy(session.turns),
            }

    def turn_response(
        self,
        session_id: str,
        turn_index: int,
        *,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                raise ConversationNotFound("Conversation expired or not found.")
            if not 1 <= turn_index <= len(session.turns):
                raise ConversationNotFound("Conversation turn was not found.")
            return deepcopy(session.turns[turn_index - 1]["response"])

    def is_private(
        self, session_id: str, *, owner_id: str | None = None
    ) -> bool:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                raise ConversationNotFound("Conversation expired or not found.")
            return session.private_call

    def clear(self, session_id: str, *, owner_id: str | None = None) -> bool:
        if not _SESSION_ID_RE.fullmatch(session_id):
            return False
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                return False
            self._sessions.pop(session_id)
            return True


def compact_history_messages(
    turns: Sequence[Mapping[str, Any]],
) -> list[dict[str, str]]:
    """Return only deterministic text and certified IDs for live model context."""

    messages: list[dict[str, str]] = []
    for turn in turns[-6:]:
        question = str(turn.get("question") or "").strip()
        response = turn.get("response")
        if not question or not isinstance(response, Mapping):
            continue
        content = str(response.get("content") or "").strip()[:1_200]
        certificate = response.get("certificate")
        product_ids: list[str] = []
        fact_ids: list[str] = []
        if isinstance(certificate, Mapping):
            product_ids = [str(value) for value in certificate.get("product_ids", ())]
            fact_ids = [str(value) for value in certificate.get("fact_ids", ())]
        messages.append({"role": "user", "content": question})
        messages.append(
            {
                "role": "assistant",
                "content": (
                    f"{content}\nCertified product IDs: {', '.join(product_ids) or 'none'}."
                    f"\nCertified fact IDs: {', '.join(fact_ids) or 'none'}."
                ),
            }
        )
    return messages


def resolve_contextual_followup(
    *,
    question: str,
    turns: Sequence[Mapping[str, Any]],
    products: Sequence[Mapping[str, Any]],
    audit_claim: Callable[[str, str], Mapping[str, Any]],
) -> dict[str, Any] | None:
    """Resolve narrow references using only the previous certified result."""

    if not turns:
        return None
    previous = turns[-1].get("response")
    if not isinstance(previous, Mapping):
        return None
    normalized = " ".join(question.casefold().split())

    if _SOURCE_FOLLOWUP_RE.search(normalized):
        return _reuse_previous_certificate(question, previous)

    allergen_tag = _allergen_from_question(normalized)
    if allergen_tag and _SET_REFERENCE_RE.search(normalized):
        return _filter_previous_allergen(
            question=question,
            allergen_tag=allergen_tag,
            previous=previous,
            products=products,
            audit_claim=audit_claim,
        )

    if _COMPARE_FOLLOWUP_RE.search(normalized):
        return _compare_previous_products(question, previous, products)

    return None


def _previous_product_ids(previous: Mapping[str, Any]) -> list[str]:
    trace = previous.get("trace")
    if isinstance(trace, Sequence) and not isinstance(trace, (str, bytes)):
        for event in trace:
            if not isinstance(event, Mapping):
                continue
            if event.get("tool") != SEARCH_TOOL:
                continue
            result = event.get("result")
            if not isinstance(result, Mapping):
                continue
            values = result.get("product_ids")
            if isinstance(values, Sequence) and not isinstance(values, (str, bytes)):
                result_ids = [str(value) for value in values if str(value)]
                if result_ids:
                    return list(dict.fromkeys(result_ids))
    certificate = previous.get("certificate")
    if isinstance(certificate, Mapping):
        values = certificate.get("product_ids")
        if isinstance(values, Sequence) and not isinstance(values, (str, bytes)):
            return list(dict.fromkeys(str(value) for value in values if str(value)))
    return []


def _reuse_previous_certificate(
    question: str, previous: Mapping[str, Any]
) -> dict[str, Any]:
    certificate = previous.get("certificate")
    if not isinstance(certificate, Mapping) or not certificate.get("sources"):
        raise ConversationError("The previous turn has no reusable source certificate.")
    source_lines = []
    for index, source in enumerate(certificate.get("sources", ()), start=1):
        if not isinstance(source, Mapping):
            continue
        url = str(source.get("url") or "")
        captured_at = str(source.get("captured_at") or "")
        if url and captured_at:
            source_lines.append(
                f"- [Open Food Facts source {index}]({url}), captured {captured_at}"
            )
    if not source_lines:
        raise ConversationError("The previous turn has no reusable source certificate.")
    return {
        **deepcopy(dict(previous)),
        "question": question,
        "content": (
            "The previous certified answer is supported by the following captured "
            "source record(s):\n" + "\n".join(source_lines)
        ),
        "steps": 0,
        "context_resolution": "certificate-reuse",
    }


def _allergen_from_question(question: str) -> str | None:
    for tag, aliases in _ALLERGEN_ALIASES.items():
        for alias in aliases:
            if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", question):
                return tag
    return None


def _filter_previous_allergen(
    *,
    question: str,
    allergen_tag: str,
    previous: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    audit_claim: Callable[[str, str], Mapping[str, Any]],
) -> dict[str, Any]:
    previous_ids = _previous_product_ids(previous)
    if not previous_ids:
        raise ConversationError("The previous turn has no certified product set.")
    products_by_code = {str(product.get("code")): product for product in products}
    matching_codes = [
        code
        for code in previous_ids
        if allergen_tag
        in {
            str(value).casefold()
            for value in products_by_code.get(code, {}).get("allergens_tags", ())
        }
    ][:3]
    if not matching_codes:
        response = _reuse_previous_certificate(question, previous)
        response["content"] = (
            f"None of the {len(previous_ids)} product(s) in the previous certified "
            f"result set has a captured label declaration for {allergen_tag}. "
            "A missing declaration is not proof of physical absence."
        )
        response["context_resolution"] = "previous-set-allergen-filter"
        return response

    trace: list[dict[str, Any]] = []
    for step, code in enumerate(matching_codes, start=1):
        audit = dict(audit_claim(code, allergen_tag))
        evidence = audit.get("evidence")
        if not isinstance(evidence, Mapping):
            raise ConversationError("The contextual audit returned no evidence.")
        trace.append(
            {
                "step": step,
                "tool": AUDIT_TOOL,
                "arguments": {"code": code, "allergen_tag": allergen_tag},
                "result": {
                    "tool": AUDIT_TOOL,
                    "ok": True,
                    "answer": str(audit.get("answer") or ""),
                    "products": [
                        {
                            "code": code,
                            "name": str(
                                products_by_code.get(code, {}).get("product_name")
                                or "Unnamed product"
                            ),
                        }
                    ],
                    "product_ids": [code],
                    "fact_ids": [str(evidence["fact_id"])],
                    "sources": [
                        {
                            "url": str(evidence["source_url"]),
                            "captured_at": str(evidence["captured_at"]),
                        }
                    ],
                    "evidence": dict(evidence),
                    "fallback_used": False,
                },
                "duration_ms": 0.0,
            }
        )
    contract = RunContract(required_tools=(AUDIT_TOOL,), require_source=True)
    answer = render_evidence_answer(trace, contract)
    certificate = build_evidence_certificate(
        question=question,
        answer=answer,
        trace=trace,
        contract=contract,
        steps=len(trace),
    )
    return {
        "scenario": "contextual-allergen-filter",
        "mode": str(previous.get("mode") or "replay"),
        "question": question,
        "content": (
            f"Within the previous certified result set: {answer} "
            "This describes captured label declarations, not physical absence or safety."
        ),
        "trace": trace,
        "steps": len(trace),
        "certificate": certificate.as_dict(),
        "context_resolution": "previous-set-allergen-filter",
    }


def _compare_previous_products(
    question: str,
    previous: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    previous_ids = _previous_product_ids(previous)
    if len(previous_ids) < 2:
        raise ConversationError(
            "The previous certified result does not contain two products to compare."
        )
    products_by_code = {str(product.get("code")): product for product in products}
    selected = [
        products_by_code[code]
        for code in previous_ids
        if code in products_by_code
    ][:2]
    if len(selected) < 2:
        raise ConversationError(
            "The first two certified products are unavailable in the active snapshot."
        )
    rows = []
    for product in selected:
        code = str(product["code"])
        name = str(product.get("product_name") or "Unnamed product")
        nutriscore = str(product.get("nutriscore_grade") or "not recorded").upper()
        allergens = ", ".join(
            str(value) for value in product.get("allergens_tags", ())
        ) or "none recorded"
        source_url = str(product.get("source_url") or "")
        rows.append(
            f"- **{name}** (`{code}`): Nutri-Score {nutriscore}; declared label "
            f"allergens: {allergens}; [captured source]({source_url})"
        )
    return {
        **deepcopy(dict(previous)),
        "question": question,
        "content": (
            "Comparison of the first two products from the previous certified "
            "result set:\n"
            + "\n".join(rows)
            + "\n\nThis is a label-data comparison, not a health or safety ranking."
        ),
        "steps": 0,
        "context_resolution": "previous-set-comparison",
    }
