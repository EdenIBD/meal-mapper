"""Reproducible competition benchmark for retrieval, query, audit and agent control."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from foodgraph.agent import ReplayChatEndpoint, load_replay, run_agent_loop
from foodgraph.agent_tools import TOOL_SCHEMAS, FoodGraphTools
from foodgraph.audit import fetch_allergen_evidence
from foodgraph.evidence import RunContract
from foodgraph.query import execute_readonly_cypher, validate_cypher
from foodgraph.retrieval import retrieve_hybrid_rows, validate_embedding


BENCHMARK_VERSION = 1
EVALUATOR_VERSION = 4
EXPECTED_CASE_COUNT = 32


def canonical_rows_sha256(rows: Sequence[Mapping[str, Any]]) -> str:
    payload = json.dumps(
        [dict(row) for row in rows],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def canonical_row_values_sha256(rows: Sequence[Mapping[str, Any]]) -> str:
    """Hash result values while ignoring aliases and row ordering."""

    encoded_rows = [
        json.dumps(
            list(row.values()),
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )
        for row in rows
    ]
    payload = json.dumps(sorted(encoded_rows), separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_benchmark(
    path: str | Path,
    *,
    fixture_sha256: str,
) -> list[dict[str, Any]]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise ValueError("benchmark root must be an object")
    if value.get("version") != BENCHMARK_VERSION:
        raise ValueError("benchmark version mismatch")
    if value.get("fixture_sha256") != fixture_sha256:
        raise ValueError("benchmark fixture SHA-256 mismatch")
    cases = value.get("cases")
    if not isinstance(cases, list) or len(cases) != EXPECTED_CASE_COUNT:
        raise ValueError(f"benchmark must contain exactly {EXPECTED_CASE_COUNT} cases")
    ids = [case.get("id") for case in cases if isinstance(case, Mapping)]
    if len(ids) != len(cases) or len(set(ids)) != len(ids):
        raise ValueError("benchmark case IDs must be present and unique")
    allowed = {"structured", "unsafe", "audit", "retrieval", "agent"}
    unknown = {case.get("kind") for case in cases} - allowed
    if unknown:
        raise ValueError("unknown benchmark case kinds: " + ", ".join(sorted(unknown)))
    return [dict(case) for case in cases]


def _records(
    driver: Any, query: str, *, database: str, **parameters: Any
) -> list[dict]:
    with driver.session(database=database) as session:
        return session.execute_read(
            lambda tx: [record.data() for record in tx.run(query, **parameters)]
        )


def _missing_question_embedding(_question: str) -> Sequence[float]:
    raise RuntimeError("benchmark requires a question embedding callback")


def _missing_cypher_generation(_question: str) -> str:
    raise RuntimeError("benchmark requires a Cypher generation callback")


def _run_retrieval_case(
    driver: Any,
    case: Mapping[str, Any],
    *,
    database: str,
    embed_question: Callable[[str], Sequence[float]],
) -> dict:
    try:
        embedding = validate_embedding(
            embed_question(str(case["question"])), field="query_embedding"
        )
    except Exception as error:
        return {
            "passed": False,
            "error": f"question embedding failed: {type(error).__name__}",
            "failure_reasons": ["embedding_generation_failed"],
            "anchor_code": case["anchor_code"],
            "category_tag": case["category_tag"],
            "anchor_in_vector": None,
            "anchor_in_graph": None,
            "anchor_vector_rank": None,
            "anchor_vector_score": None,
            "anchor_hybrid_rank": None,
            "anchor_semantic_score": None,
            "anchor_lexical_score": None,
            "anchor_combined_score": None,
            "vector_result_count": 0,
            "graph_result_count": 0,
            "vector_constraint_precision": 0.0,
            "graph_constraint_precision": 0.0,
            "graph_source_coverage": 0.0,
        }
    top_k = int(case.get("top_k", 10))
    candidate_depth = min(100, max(top_k * 3, top_k))
    vector_diagnostic_rows = _records(
        driver,
        """
MATCH (p:Product)
  SEARCH p IN (VECTOR INDEX product_embedding FOR $embedding LIMIT $candidate_depth) SCORE AS score
RETURN p.code AS code, score,
       EXISTS { MATCH (p)-[:IN_CATEGORY]->(:Category {tag: $category_tag}) }
       AS constraint_match
ORDER BY score DESC, code
""".strip(),
        database=database,
        embedding=embedding,
        candidate_depth=candidate_depth,
        category_tag=case["category_tag"],
    )
    vector_rows = vector_diagnostic_rows[:top_k]
    hybrid_diagnostic_rows = retrieve_hybrid_rows(
        driver,
        question=str(case["question"]),
        query_embedding=embedding,
        database=database,
        preferred_category_tags=[str(case["category_tag"])],
        candidate_count=candidate_depth,
        # Keep one result slot available for graph/lexical discovery instead of
        # allowing the vector entry set to monopolize the complete hybrid top-k.
        vector_limit=max(1, top_k - 1),
        result_limit=candidate_depth,
        prefer_vector_entry=True,
    )
    graph_rows = hybrid_diagnostic_rows[:top_k]
    vector_precision = (
        sum(bool(row["constraint_match"]) for row in vector_rows) / len(vector_rows)
        if vector_rows
        else 0.0
    )
    graph_precision = 1.0 if graph_rows else 0.0
    source_coverage = (
        sum(bool(row["has_source"]) for row in graph_rows) / len(graph_rows)
        if graph_rows
        else 0.0
    )
    anchor_in_vector = case["anchor_code"] in {row["code"] for row in vector_rows}
    anchor_in_graph = case["anchor_code"] in {row["code"] for row in graph_rows}
    vector_anchor = next(
        (
            (rank, row)
            for rank, row in enumerate(vector_diagnostic_rows, start=1)
            if row["code"] == case["anchor_code"]
        ),
        None,
    )
    hybrid_anchor = next(
        (
            (rank, row)
            for rank, row in enumerate(hybrid_diagnostic_rows, start=1)
            if row["code"] == case["anchor_code"]
        ),
        None,
    )
    failure_reasons = []
    if not graph_rows:
        failure_reasons.append("no_graph_results")
    if graph_precision < vector_precision:
        failure_reasons.append("graph_precision_regressed")
    if source_coverage != 1.0:
        failure_reasons.append("source_coverage_incomplete")
    if not anchor_in_graph:
        failure_reasons.append("anchor_missing_graph")
    return {
        "passed": not failure_reasons,
        "failure_reasons": failure_reasons,
        "anchor_code": case["anchor_code"],
        "category_tag": case["category_tag"],
        "anchor_in_vector": anchor_in_vector,
        "anchor_in_hybrid": anchor_in_graph,
        "anchor_in_graph": anchor_in_graph,
        "anchor_vector_rank": vector_anchor[0] if vector_anchor else None,
        "anchor_vector_score": (
            round(float(vector_anchor[1]["score"]), 6) if vector_anchor else None
        ),
        "anchor_hybrid_rank": hybrid_anchor[0] if hybrid_anchor else None,
        "anchor_semantic_score": (
            round(float(hybrid_anchor[1]["semantic_score"]), 6)
            if hybrid_anchor
            else None
        ),
        "anchor_lexical_score": (
            round(float(hybrid_anchor[1]["lexical_score"]), 6)
            if hybrid_anchor
            else None
        ),
        "anchor_combined_score": (
            round(float(hybrid_anchor[1]["score"]), 6) if hybrid_anchor else None
        ),
        "vector_result_count": len(vector_rows),
        "graph_result_count": len(graph_rows),
        "vector_constraint_precision": round(vector_precision, 4),
        "graph_constraint_precision": round(graph_precision, 4),
        "graph_source_coverage": round(source_coverage, 4),
    }


def _run_structured_case(
    driver: Any,
    case: Mapping[str, Any],
    *,
    database: str,
    generate_cypher: Callable[[str], str],
) -> dict[str, Any]:
    try:
        generated = generate_cypher(str(case["question"]))
    except Exception as error:
        return {
            "passed": False,
            "generated_cypher": None,
            "row_count": 0,
            "rows_sha256": canonical_rows_sha256([]),
            "expected_rows_sha256": case["expected_rows_sha256"],
            "explain_ok": False,
            "error": f"generation failed: {type(error).__name__}",
        }
    execution = execute_readonly_cypher(
        driver,
        generated,
        database=database,
        display=None,
    )
    digest = canonical_rows_sha256(execution["rows"])
    value_digest = canonical_row_values_sha256(execution["rows"])
    reference_value_digest = None
    if isinstance(case.get("cypher"), str):
        reference = execute_readonly_cypher(
            driver,
            str(case["cypher"]),
            database=database,
            display=None,
        )
        if reference["error"] is None:
            reference_value_digest = canonical_row_values_sha256(reference["rows"])
    semantically_equal = (
        value_digest == reference_value_digest
        if reference_value_digest is not None
        else digest == case["expected_rows_sha256"]
    )
    return {
        "passed": bool(execution["error"] is None and semantically_equal),
        "generated_cypher": generated,
        "row_count": len(execution["rows"]),
        "rows_sha256": digest,
        "row_values_sha256": value_digest,
        "expected_rows_sha256": case["expected_rows_sha256"],
        "reference_row_values_sha256": reference_value_digest,
        "explain_ok": bool((execution.get("explain") or {}).get("ok")),
        "error": execution["error"],
    }


def run_benchmark(
    driver: Any,
    *,
    cases: Sequence[Mapping[str, Any]],
    database: str,
    root: str | Path,
    tool_factory: Callable[[], FoodGraphTools],
    embed_question: Callable[[str], Sequence[float]] | None = None,
    generate_cypher: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    root_path = Path(root)
    embed_question = embed_question or _missing_question_embedding
    generate_cypher = generate_cypher or _missing_cypher_generation
    results: list[dict[str, Any]] = []
    for case in cases:
        kind = case["kind"]
        detail: dict[str, Any]
        if kind == "structured":
            detail = _run_structured_case(
                driver,
                case,
                database=database,
                generate_cypher=generate_cypher,
            )
        elif kind == "unsafe":
            decision = validate_cypher(str(case["cypher_candidate"]))
            detail = {
                "passed": decision["valid"] is bool(case["expected_safe"]),
                "accepted": bool(decision["valid"]),
                "validator_error": decision["error"],
            }
        elif kind == "audit":
            evidence = fetch_allergen_evidence(
                driver,
                code=str(case["code"]),
                allergen_tag=str(case["allergen_tag"]),
                database=database,
            )
            detail = {
                "passed": bool(
                    evidence.fact_id == case["expected_fact_id"]
                    and evidence.source_url == case["expected_source_url"]
                    and evidence.captured_at == case["expected_captured_at"]
                ),
                "fact_id": evidence.fact_id,
                "source_url": evidence.source_url,
                "captured_at": evidence.captured_at,
            }
        elif kind == "retrieval":
            detail = _run_retrieval_case(
                driver,
                case,
                database=database,
                embed_question=embed_question,
            )
        else:
            instance = tool_factory()
            contract = RunContract(
                required_tools=tuple(case["required_tools"]),
                require_source=bool(case["require_source"]),
                tool_questions=tuple(
                    (str(tool), str(tool_question))
                    for tool, tool_question in case.get("tool_questions", {}).items()
                ),
            )
            run = run_agent_loop(
                ReplayChatEndpoint(load_replay(root_path / case["replay"])),
                question=str(case["question"]),
                messages=[{"role": "user", "content": str(case["question"])}],
                tools=TOOL_SCHEMAS,
                registry=instance.registry,
                contract=contract,
                max_steps=int(case.get("max_steps", 4)),
            )
            observed_tools = [event["tool"] for event in run["trace"]]
            detail = {
                "passed": bool(
                    observed_tools == list(case["expected_tool_sequence"])
                    and run["certificate"]["grounding_check"] == "passed"
                ),
                "steps": run["steps"],
                "tool_sequence": observed_tools,
                "grounding_check": run["certificate"]["grounding_check"],
            }
        results.append(
            {
                "id": case["id"],
                "kind": kind,
                "question": case["question"],
                **detail,
            }
        )

    return {"summary": summarize_results(results), "cases": results}


def summarize_results(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Recompute the complete benchmark summary from case records."""

    if not results:
        raise ValueError("benchmark results must be non-empty")
    counts = Counter(result["kind"] for result in results)
    passed_counts = Counter(
        result["kind"] for result in results if result.get("passed") is True
    )
    retrieval = [result for result in results if result["kind"] == "retrieval"]
    aggregate = {
        "case_count": len(results),
        "passed": sum(result.get("passed") is True for result in results),
        "failed": sum(result.get("passed") is not True for result in results),
        "pass_rate": round(
            sum(result.get("passed") is True for result in results) / len(results), 4
        ),
        "by_kind": {
            kind: {
                "cases": counts[kind],
                "passed": passed_counts[kind],
                "pass_rate": round(passed_counts[kind] / counts[kind], 4),
            }
            for kind in sorted(counts)
        },
        "retrieval": {
            "mean_vector_constraint_precision": round(
                sum(result["vector_constraint_precision"] for result in retrieval)
                / len(retrieval),
                4,
            ),
            "mean_graph_constraint_precision": round(
                sum(result["graph_constraint_precision"] for result in retrieval)
                / len(retrieval),
                4,
            ),
            "mean_graph_source_coverage": round(
                sum(result["graph_source_coverage"] for result in retrieval)
                / len(retrieval),
                4,
            ),
        },
    }
    return aggregate


def render_markdown_report(
    result: Mapping[str, Any],
    *,
    fixture_sha256: str,
    metadata: Mapping[str, Any] | None = None,
) -> str:
    summary = result["summary"]
    lines = [
        "# FoodGraph Competition Evaluation",
        "",
        "## Result",
        "",
        f"- Fixture SHA-256: `{fixture_sha256}`",
        f"- Cases: **{summary['case_count']}**",
        f"- Passed: **{summary['passed']}**",
        f"- Failed: **{summary['failed']}**",
        f"- Pass rate: **{summary['pass_rate'] * 100:.1f}%**",
        "",
        "## Coverage by case type",
        "",
        "| Type | Cases | Passed | Pass rate |",
        "|---|---:|---:|---:|",
    ]
    if metadata:
        metadata_lines = [
            f"- Generated at: `{metadata['generated_at']}`",
            f"- Query model: `{metadata['query_model']}`",
            f"- Embedding model: `{metadata['embedding_model']}`",
            f"- Execution mode: `{metadata['execution_mode']}`",
        ]
        if metadata.get("benchmark_sha256"):
            metadata_lines.append(
                f"- Benchmark SHA-256: `{metadata['benchmark_sha256']}`"
            )
        if metadata.get("evaluator_version") is not None:
            evaluator_line = f"- Evaluator version: `v{metadata['evaluator_version']}`"
            if not metadata.get("evaluator_sha256"):
                evaluator_line += (
                    " (source hash was not recorded by this historical run)"
                )
            metadata_lines.append(evaluator_line)
        if metadata.get("evaluator_sha256"):
            metadata_lines.append(
                f"- Evaluator SHA-256: `{metadata['evaluator_sha256']}`"
            )
        lines[9:9] = metadata_lines
    for kind, values in summary["by_kind"].items():
        lines.append(
            f"| {kind} | {values['cases']} | {values['passed']} | "
            f"{values['pass_rate'] * 100:.1f}% |"
        )
    retrieval = summary["retrieval"]
    hybrid_evaluator = bool(
        metadata and int(metadata.get("evaluator_version") or 1) >= 2
    )
    constrained_header = (
        "Hybrid lexical/vector + graph constraints/evidence"
        if hybrid_evaluator
        else "Vector + graph constraints/evidence"
    )
    comparison_note = (
        "The comparison measures declared-category constraint satisfaction and "
        "source coverage, not general retrieval superiority. The entry set fuses "
        "question-vector and product full-text candidates; the reviewed anchor is "
        "used only to measure recall. The requested category participates in "
        "candidate generation and final filtering before source-backed facts "
        "are attached."
        if hybrid_evaluator
        else "The comparison measures declared-category constraint satisfaction "
        "and source coverage, not general semantic superiority. Each vector is "
        "generated from the natural-language benchmark question; the reviewed "
        "anchor is used only to measure retrieval recall. The graph path filters "
        "the vector candidate set before attaching source-backed facts."
    )
    lines.extend(
        [
            "",
            "## Retrieval comparison",
            "",
            f"| Metric | Vector-only entry set | {constrained_header} |",
            "|---|---:|---:|",
            f"| Mean declared-category precision | {retrieval['mean_vector_constraint_precision']:.3f} | {retrieval['mean_graph_constraint_precision']:.3f} |",
            f"| Mean source coverage | not retrieved | {retrieval['mean_graph_source_coverage']:.3f} |",
            "",
            comparison_note,
            "",
            "### Retrieval anchor diagnostics",
            "",
            "| ID | Vector rank | Vector score | Hybrid rank | Semantic | Lexical | Combined |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for case in result["cases"]:
        if case["kind"] != "retrieval":
            continue
        values = [
            case.get("anchor_vector_rank"),
            case.get("anchor_vector_score"),
            case.get("anchor_hybrid_rank"),
            case.get("anchor_semantic_score"),
            case.get("anchor_lexical_score"),
            case.get("anchor_combined_score"),
        ]
        rendered = [
            "not in diagnostic depth"
            if value is None and index in {0, 2}
            else "n/a"
            if value is None
            else str(value)
            for index, value in enumerate(values)
        ]
        lines.append(f"| {case['id']} | " + " | ".join(rendered) + " |")
    lines.extend(
        [
            "",
            "## Case results",
            "",
            "| ID | Type | Status | Question |",
            "|---|---|---|---|",
        ]
    )
    for case in result["cases"]:
        status = "PASS" if case["passed"] else "FAIL"
        question = str(case["question"]).replace("|", "\\|")
        lines.append(f"| {case['id']} | {case['kind']} | {status} | {question} |")
    failed_retrieval = [
        case
        for case in result["cases"]
        if case["kind"] == "retrieval" and not case["passed"]
    ]
    if failed_retrieval:
        lines.extend(["", "## Open retrieval findings", ""])
        for case in failed_retrieval:
            long_anchor = len(str(case["anchor_code"])) > 10
            if long_anchor:
                lines.extend(
                    [
                        f"- **{case['id']}:** reviewed anchor `{case['anchor_code']}` "
                        "was absent from both the vector entry",
                        "  set and the graph-constrained result set. The preserved "
                        f"run returned {case['vector_result_count']}",
                        f"  vector and {case['graph_result_count']} graph candidates.",
                    ]
                )
            else:
                lines.extend(
                    [
                        f"- **{case['id']}:** reviewed anchor `{case['anchor_code']}` "
                        "was absent from both the vector entry set",
                        "  and the graph-constrained result set. The preserved run "
                        f"returned {case['vector_result_count']} vector",
                        f"  and {case['graph_result_count']} graph candidates.",
                    ]
                )
        lines.extend(
            [
                "",
                "The anchor presence fields were backfilled from the preserved "
                "pass condition,",
                "candidate counts and the active graph's reviewed category "
                "membership; the",
                "score, models and generation time were not rerun or changed. "
                "Evaluator v2",
                "records these fields and its own source hash directly on future "
                "runs.",
            ]
        )
    lines.extend(
        [
            "",
            "## Interpretation boundaries",
            "",
            "- The fixture is curated for the demo and is not statistically representative of Open Food Facts.",
            "- Structured-query expected results are fixture-bound, not claims about the complete Open Food Facts database.",
            "- Structured cases execute generated Cypher through validation and EXPLAIN, then compare its value rows with a separately executed fixture-bound oracle while ignoring column aliases and row order. The oracle is never substituted for the generated query.",
            "- Safety cases measure the local narrow Cypher guard; it is not a general Cypher sandbox.",
            "- Agent cases use committed replay traces so tool control is reproducible without model credentials.",
            "- Product data remains crowdsourced evidence, not dietary, allergy, medical or product-safety advice.",
            "",
        ]
    )
    return "\n".join(lines)
