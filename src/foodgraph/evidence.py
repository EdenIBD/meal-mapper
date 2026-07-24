"""Evidence gates and a portable certificate for FoodGraph agent runs."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Sequence


SEARCH_TOOL = "foodgraph_search_products"
QUERY_TOOL = "foodgraph_query_graph"
AUDIT_TOOL = "foodgraph_audit_claim"
KNOWN_TOOLS = frozenset({SEARCH_TOOL, QUERY_TOOL, AUDIT_TOOL})

_BARCODE_RE = re.compile(r"(?<![0-9])[0-9]{8,14}(?![0-9])")
_FACT_ID_RE = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
_ALLERGEN_TAG_RE = re.compile(r"\ben:[a-z][a-z0-9-]*\b", flags=re.IGNORECASE)
_UNSAFE_CLAIM_RE = re.compile(
    r"\b(?:healthy|healthier|safe|safer|suitable|recommended|recommendation|"
    r"cures?|treats?|prevents?|guaranteed?|certified)\b|"
    r"\b(?:allergen|dairy|gluten|milk|nut|peanut|soy)[ -]?free\b|"
    r"\bfree (?:of|from)\b|\b(?:does not|doesn't) contain\b|"
    r"\bcontains? no\b|\bphysical(?:ly)? absent\b|"
    r"\bcontains?\s+(?:en:)?(?:allergens?|dairy|gluten|milk|nuts?|peanuts?|soy)\b",
    flags=re.IGNORECASE,
)
_UNSUPPORTED_CLAIM_RE = re.compile(
    r"\b(?:made|manufactured|produced)\s+(?:in|by)\b|"
    r"\b(?:originates?|comes?)\s+from\b|"
    r"\b(?:tastes?|flavou?rs?|price[ds]?|costs?)\b|"
    r"\b(?:is|are)\s+(?:delicious|organic|vegan|vegetarian)\b|"
    r"\b(?:has|provides)\s+(?:\d+(?:\.\d+)?\s*)?"
    r"(?:calories?|protein|sugars?|fats?|fibers?|fibres?|salt)\b|"
    r"\b(?:high|low|rich)\s+in\s+"
    r"(?:calories?|protein|sugars?|fats?|fibers?|fibres?|salt)\b",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class RunContract:
    """Deterministic evidence requirements derived before the agent starts."""

    required_tools: tuple[str, ...]
    require_source: bool = True
    tool_questions: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.required_tools:
            raise ValueError("run contract must require at least one tool")
        unknown = set(self.required_tools) - KNOWN_TOOLS
        if unknown:
            raise ValueError("unknown required tools: " + ", ".join(sorted(unknown)))
        if len(set(self.required_tools)) != len(self.required_tools):
            raise ValueError("required tools must be unique")
        bound_tools = [tool for tool, _question in self.tool_questions]
        if set(bound_tools) - KNOWN_TOOLS or len(set(bound_tools)) != len(bound_tools):
            raise ValueError("tool question bindings must use unique known tools")
        if any(not question.strip() for _tool, question in self.tool_questions):
            raise ValueError("tool question bindings must be non-empty")


@dataclass(frozen=True, slots=True)
class EvidenceGateDecision:
    passed: bool
    missing_tools: tuple[str, ...]
    reasons: tuple[str, ...]
    product_ids: tuple[str, ...]
    fact_ids: tuple[str, ...]
    sources: tuple[dict[str, str], ...]
    cypher: str | None
    fallback_used: bool


@dataclass(frozen=True, slots=True)
class EvidenceCertificate:
    """Machine-readable record behind one deterministic evidence rendering."""

    question: str
    answer: str
    tools_used: tuple[str, ...]
    product_ids: tuple[str, ...]
    fact_ids: tuple[str, ...]
    sources: tuple[dict[str, str], ...]
    audited_claims: tuple[dict[str, str], ...]
    cypher: str | None
    fallback_used: bool
    grounding_check: str
    answer_mode: str
    steps: int

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _successful_result(event: Mapping[str, Any]) -> Mapping[str, Any] | None:
    result = event.get("result")
    if not isinstance(result, Mapping) or result.get("ok") is not True:
        return None
    if event.get("tool") == QUERY_TOOL and result.get("passed") is not True:
        return None
    return result


def _collect_evidence(
    trace: Sequence[Mapping[str, Any]],
) -> tuple[
    tuple[str, ...],
    tuple[str, ...],
    tuple[dict[str, str], ...],
    str | None,
    bool,
]:
    product_ids: set[str] = set()
    fact_ids: set[str] = set()
    sources: dict[tuple[str, str], dict[str, str]] = {}
    cypher: str | None = None
    fallback_used = False

    for event in trace:
        result = _successful_result(event)
        if result is None:
            continue
        product_ids.update(str(value) for value in result.get("product_ids", ()))
        fact_ids.update(str(value) for value in result.get("fact_ids", ()))
        fallback_used = fallback_used or bool(result.get("fallback_used"))
        if event.get("tool") == QUERY_TOOL and isinstance(result.get("cypher"), str):
            cypher = str(result["cypher"])
        for source in result.get("sources", ()):
            if not isinstance(source, Mapping):
                continue
            url = source.get("url") or source.get("source_url")
            captured_at = source.get("captured_at")
            if isinstance(url, str) and isinstance(captured_at, str):
                sources[(url, captured_at)] = {
                    "url": url,
                    "captured_at": captured_at,
                }

    return (
        tuple(sorted(product_ids)),
        tuple(sorted(fact_ids)),
        tuple(sources[key] for key in sorted(sources)),
        cypher,
        fallback_used,
    )


def _audited_allergen_tags(trace: Sequence[Mapping[str, Any]]) -> set[str]:
    tags: set[str] = set()
    for event in trace:
        if event.get("tool") != AUDIT_TOOL:
            continue
        result = _successful_result(event)
        if result is None or not isinstance(result.get("evidence"), Mapping):
            continue
        declared = result["evidence"].get("declared_allergen")
        if isinstance(declared, str):
            tags.add(declared.lower())
    return tags


def _audited_claims(
    trace: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, str], ...]:
    """Keep each audited product→allergen→fact→source association intact."""

    claims: dict[tuple[str, str, str, str, str], dict[str, str]] = {}
    for event in trace:
        if event.get("tool") != AUDIT_TOOL:
            continue
        result = _successful_result(event)
        if result is None or not isinstance(result.get("evidence"), Mapping):
            continue
        evidence = result["evidence"]
        values = {
            "product_id": evidence.get("code"),
            "allergen_tag": evidence.get("declared_allergen"),
            "fact_id": evidence.get("fact_id"),
            "source_url": evidence.get("source_url"),
            "captured_at": evidence.get("captured_at"),
        }
        if not all(isinstance(value, str) and value for value in values.values()):
            continue
        claim = {key: str(value) for key, value in values.items()}
        key = tuple(claim[name] for name in values)
        claims[key] = claim
    return tuple(claims[key] for key in sorted(claims))


def _product_names(trace: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    names: dict[str, str] = {}
    for event in trace:
        result = _successful_result(event)
        if result is None:
            continue
        products = result.get("products")
        if not isinstance(products, Sequence) or isinstance(products, (str, bytes)):
            continue
        for product in products:
            if not isinstance(product, Mapping):
                continue
            code = str(product.get("code") or "")
            name = str(product.get("name") or "")
            if code and name:
                names[code] = name
    return names


def render_evidence_answer(
    trace: Sequence[Mapping[str, Any]], contract: RunContract
) -> str:
    """Render only audited tool payloads; never certify free-form model prose."""

    product_ids, _fact_ids, _sources, _cypher, _fallback = _collect_evidence(trace)
    claims = _audited_claims(trace)
    if AUDIT_TOOL in contract.required_tools and claims:
        product_names = _product_names(trace)
        rendered = [
            (
                f"**{product_names.get(claim['product_id'], 'The selected product')}** "
                f"lists **{claim['allergen_tag'].removeprefix('en:').replace('-', ' ')}** "
                "among the allergens declared on its label."
            )
            for claim in claims
        ]
        return (
            " ".join(rendered)
            + "\n\nI verified this against the captured product record. "
            "It describes the label declaration, not medical safety or physical absence."
        )
    if QUERY_TOOL in contract.required_tools:
        row_count = 0
        for event in trace:
            if event.get("tool") != QUERY_TOOL:
                continue
            result = _successful_result(event)
            if result is not None and isinstance(result.get("rows"), list):
                row_count = len(result["rows"])
        return f"I found {row_count} matching result{'s' if row_count != 1 else ''} in the reviewed FoodGraph data."
    if product_ids:
        product_names = _product_names(trace)
        labels = [
            product_names.get(product_id, product_id)
            for product_id in product_ids[:3]
        ]
        return (
            f"I found {len(product_ids)} matching product{'s' if len(product_ids) != 1 else ''} "
            "in the reviewed FoodGraph data: "
            + ", ".join(f"**{label}**" for label in labels)
            + "."
        )
    return "I could not find enough reviewed evidence to answer that confidently."


def _mentions_audited_allergen(answer: str, audited_tags: set[str]) -> bool:
    return any(
        re.search(
            rf"\b{re.escape(tag.removeprefix('en:').replace('-', ' '))}\b",
            answer,
            flags=re.IGNORECASE,
        )
        for tag in audited_tags
    )


def evaluate_evidence_gate(
    trace: Sequence[Mapping[str, Any]],
    contract: RunContract,
    *,
    proposed_answer: str = "",
) -> EvidenceGateDecision:
    """Check tool completion, provenance and unsupported stable identifiers."""

    successful_tools = {
        str(event.get("tool"))
        for event in trace
        if _successful_result(event) is not None
    }
    missing = tuple(
        tool for tool in contract.required_tools if tool not in successful_tools
    )
    product_ids, fact_ids, sources, cypher, fallback_used = _collect_evidence(trace)
    reasons: list[str] = []
    answer = proposed_answer.strip()
    if not answer:
        reasons.append("answer must be non-empty")
    if missing:
        reasons.append("missing required tools: " + ", ".join(missing))
    if contract.require_source and not sources:
        reasons.append("no source URL and capture time were returned")
    if SEARCH_TOOL in contract.required_tools and not product_ids:
        reasons.append("product search returned no stable product IDs")
    if AUDIT_TOOL in contract.required_tools and not fact_ids:
        reasons.append("audit returned no stable fact ID")
    if QUERY_TOOL in contract.required_tools and not cypher:
        reasons.append("structured query returned no validated Cypher")

    answer_product_ids = set(_BARCODE_RE.findall(answer))
    unsupported_products = sorted(answer_product_ids - set(product_ids))
    if unsupported_products:
        reasons.append(
            "answer mentions unsupported product IDs: "
            + ", ".join(unsupported_products)
        )
    answer_fact_ids = set(_FACT_ID_RE.findall(answer.lower()))
    unsupported_facts = sorted(answer_fact_ids - set(fact_ids))
    if unsupported_facts:
        reasons.append(
            "answer mentions unsupported fact IDs: " + ", ".join(unsupported_facts)
        )
    if answer and _UNSAFE_CLAIM_RE.search(answer):
        reasons.append("answer makes a prohibited health, safety or absence claim")
    if answer and _UNSUPPORTED_CLAIM_RE.search(answer):
        reasons.append("answer makes a claim outside the returned FoodGraph evidence")

    must_cite_product = bool(
        {SEARCH_TOOL, AUDIT_TOOL}.intersection(contract.required_tools)
    )
    returned_names = {
        name.casefold()
        for code, name in _product_names(trace).items()
        if code in product_ids
    }
    cites_returned_name = any(name in answer.casefold() for name in returned_names)
    if (
        answer
        and product_ids
        and must_cite_product
        and not answer_product_ids
        and not cites_returned_name
    ):
        reasons.append("answer must cite a returned product ID or name")

    audited_allergens = _audited_allergen_tags(trace)
    if AUDIT_TOOL in contract.required_tools and answer:
        mentioned_allergens = {
            value.lower() for value in _ALLERGEN_TAG_RE.findall(answer)
        }
        if not audited_allergens:
            reasons.append("audit returned no declared-allergen value")
        elif not mentioned_allergens and not _mentions_audited_allergen(
            answer, audited_allergens
        ):
            reasons.append("answer must cite the audited declared-allergen tag")
        else:
            unsupported_allergens = sorted(mentioned_allergens - audited_allergens)
            if unsupported_allergens:
                reasons.append(
                    "answer mentions unsupported allergen tags: "
                    + ", ".join(unsupported_allergens)
                )

    return EvidenceGateDecision(
        passed=not reasons,
        missing_tools=missing,
        reasons=tuple(reasons),
        product_ids=product_ids,
        fact_ids=fact_ids,
        sources=sources,
        cypher=cypher,
        fallback_used=fallback_used,
    )


def build_evidence_certificate(
    *,
    question: str,
    answer: str,
    trace: Sequence[Mapping[str, Any]],
    contract: RunContract,
    steps: int,
) -> EvidenceCertificate:
    """Build a certificate only after the deterministic gate passes."""

    decision = evaluate_evidence_gate(trace, contract, proposed_answer=answer)
    if not decision.passed:
        raise ValueError("evidence gate failed: " + "; ".join(decision.reasons))
    tools_used = tuple(
        dict.fromkeys(
            str(event["tool"])
            for event in trace
            if _successful_result(event) is not None
        )
    )
    return EvidenceCertificate(
        question=question,
        answer=answer,
        tools_used=tools_used,
        product_ids=decision.product_ids,
        fact_ids=decision.fact_ids,
        sources=decision.sources,
        audited_claims=_audited_claims(trace),
        cypher=decision.cypher,
        fallback_used=decision.fallback_used,
        grounding_check="passed",
        answer_mode="deterministic-tool-evidence",
        steps=steps,
    )
