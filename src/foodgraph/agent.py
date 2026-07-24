"""Bounded model-controlled loop for the FoodGraph Evidence Agent."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from foodgraph.evidence import (
    QUERY_TOOL,
    SEARCH_TOOL,
    RunContract,
    build_evidence_certificate,
    evaluate_evidence_gate,
    render_evidence_answer,
)


SYSTEM_PROMPT = """You are the FoodGraph Evidence Agent.
Use only the provided read-only tools. The application, not you, executes tools.
Do not answer from memory. Obtain the tools required by the run contract.
For a search-and-audit request, search first, then audit an exact product code and
declared allergen tag returned by that search. Never invent an audit target.
Treat missing declarations as missing evidence, never as proof of physical absence.
Do not describe a product as healthy, safe, suitable or recommended from a
Nutri-Score, semantic match or missing declaration.
When a query is rejected, preserve the same question and use the repair hint.
Mention only stable product or fact IDs returned by tools.
Finish only after the application confirms that the evidence gate can pass.
"""

_SENSITIVE_KEY_RE = re.compile(
    r"password|passwd|secret|api[_-]?key|access[_-]?token|authorization",
    flags=re.IGNORECASE,
)
_SENSITIVE_VALUE_RES = (
    re.compile(r"(?i)(\bauthorization\b\s*[:=]\s*)(?:bearer\s+)?[^\s,;]+"),
    re.compile(
        r"(?i)(\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\b"
        r"\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
    ),
    re.compile(r"(?i)\bsk-[a-z0-9_-]{8,}\b"),
)


class StepBudgetExceeded(RuntimeError):
    """Raised when the agent cannot satisfy its contract within the budget."""


class ReplayChatEndpoint:
    """Return committed assistant messages without a network or credential."""

    def __init__(self, responses: Sequence[Mapping[str, Any]]) -> None:
        self._responses = iter(dict(response) for response in responses)

    def complete(
        self,
        *,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        tool_choice: str = "auto",
    ) -> dict[str, Any]:
        del messages, tools, tool_choice
        try:
            return next(self._responses)
        except StopIteration as error:
            raise RuntimeError("recorded endpoint responses are exhausted") from error


class OpenAIChatEndpoint:
    """Small adapter for an existing OpenAI-compatible chat client."""

    def __init__(self, client: Any, *, model: str) -> None:
        if not model:
            raise ValueError("agent model must be non-empty")
        self.client = client
        self.model = model

    def complete(
        self,
        *,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        tool_choice: str = "auto",
    ) -> dict[str, Any]:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=list(messages),
            tools=list(tools),
            tool_choice=tool_choice,
            temperature=0,
        )
        return response.choices[0].message.model_dump(exclude_none=True)


def load_replay(path: str | Path) -> list[dict[str, Any]]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, list) or not value:
        raise ValueError("agent replay must be a non-empty JSON array")
    responses: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict) or item.get("role") != "assistant":
            raise ValueError(f"agent replay item {index} is not an assistant message")
        responses.append(item)
    return responses


def redact_sensitive(value: Any) -> Any:
    """Return a JSON-safe copy with credential-like keys redacted."""

    if isinstance(value, Mapping):
        return {
            str(key): (
                "[REDACTED]"
                if _SENSITIVE_KEY_RE.search(str(key))
                else redact_sensitive(child)
            )
            for key, child in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_sensitive(child) for child in value]
    if isinstance(value, str):
        for pattern in _SENSITIVE_VALUE_RES:
            value = pattern.sub(
                lambda match: (
                    f"{match.group(1)}[REDACTED]" if match.lastindex else "[REDACTED]"
                ),
                value,
            )
        return value
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)


def _execute_tool_call(
    call: Mapping[str, Any],
    *,
    registry: Mapping[str, Any],
    step: int,
    expected_question: str | None,
) -> dict[str, Any]:
    function = call.get("function")
    if not isinstance(function, Mapping):
        raise ValueError("tool call has no function object")
    name = function.get("name")
    if not isinstance(name, str) or name not in registry:
        raise ValueError(f"tool {name!r} is not available")
    arguments = function.get("arguments") or {}
    if isinstance(arguments, str):
        arguments = json.loads(arguments)
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be an object")

    started = time.perf_counter()
    try:
        if name in {SEARCH_TOOL, QUERY_TOOL} and expected_question is not None:
            supplied_question = arguments.get("question")
            if _normalize_question(supplied_question) != _normalize_question(
                expected_question
            ):
                raise ValueError("tool question must match the original user question")
        result = registry[name](**arguments)
    except Exception as error:
        result = {
            "tool": name,
            "ok": False,
            "error": {
                "type": type(error).__name__,
                "message": str(error)[:300],
            },
        }
    duration_ms = round((time.perf_counter() - started) * 1000, 3)
    return redact_sensitive(
        {
            "step": step,
            "tool": name,
            "arguments": arguments,
            "result": result,
            "duration_ms": duration_ms,
        }
    )


def _tool_message(call: Mapping[str, Any], result: Mapping[str, Any]) -> dict[str, str]:
    function = call["function"]
    return {
        "role": "tool",
        "tool_call_id": str(call.get("id") or ""),
        "name": str(function["name"]),
        "content": json.dumps(result, ensure_ascii=False, sort_keys=True),
    }


def _gate_reminder(reasons: Sequence[str]) -> dict[str, str]:
    return {
        "role": "system",
        "content": (
            "The final answer is blocked. Continue with the provided tools. "
            + " | ".join(reasons)
        ),
    }


def _normalize_question(value: Any) -> str:
    return " ".join(str(value).casefold().split())


def run_agent_loop(
    endpoint: Any,
    *,
    question: str,
    messages: Sequence[Mapping[str, Any]],
    tools: Sequence[Mapping[str, Any]],
    registry: Mapping[str, Any],
    contract: RunContract,
    max_steps: int = 4,
) -> dict[str, Any]:
    """Run until the deterministic evidence contract passes or budget expires."""

    if not 1 <= max_steps <= 8:
        raise ValueError("max_steps must be between 1 and 8")
    if not question.strip():
        raise ValueError("question must be non-empty")
    conversation = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *[
            dict(message)
            for message in messages
            if not (
                message.get("role") == "system"
                and message.get("content") == SYSTEM_PROMPT
            )
        ],
    ]
    trace: list[dict[str, Any]] = []
    bound_questions = dict(contract.tool_questions)

    for step in range(1, max_steps + 1):
        assistant = endpoint.complete(
            messages=conversation,
            tools=tools,
            tool_choice="auto",
        )
        conversation.append(assistant)
        tool_calls = assistant.get("tool_calls") or []
        if tool_calls:
            if len(trace) + len(tool_calls) > max_steps:
                raise StepBudgetExceeded(
                    f"agent exceeded the total budget of {max_steps} tool calls"
                )
            for call in tool_calls:
                event = _execute_tool_call(
                    call,
                    registry=registry,
                    step=step,
                    expected_question=(
                        bound_questions.get(str(call.get("function", {}).get("name")))
                        or (
                            question
                            if call.get("function", {}).get("name") == SEARCH_TOOL
                            else None
                        )
                    ),
                )
                trace.append(event)
                conversation.append(_tool_message(call, event["result"]))
            continue

        answer = render_evidence_answer(trace, contract)
        decision = evaluate_evidence_gate(trace, contract, proposed_answer=answer)
        if decision.passed:
            certificate = build_evidence_certificate(
                question=question,
                answer=answer,
                trace=trace,
                contract=contract,
                steps=step,
            )
            return {
                "content": answer,
                "trace": trace,
                "messages": conversation,
                "steps": step,
                "certificate": certificate.as_dict(),
            }
        conversation.append(_gate_reminder(decision.reasons))

    raise StepBudgetExceeded(
        f"agent did not satisfy the evidence contract within {max_steps} steps"
    )
