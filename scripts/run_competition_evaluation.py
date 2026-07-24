#!/usr/bin/env python3
"""Run the fixture-bound 32-case competition benchmark against local Neo4j."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from foodgraph.agent_tools import build_runtime_tools
from foodgraph.config import Settings
from foodgraph.data import load_fixture_bundle
from foodgraph.evaluation import (
    EVALUATOR_VERSION,
    load_benchmark,
    render_markdown_report,
    run_benchmark,
)
from foodgraph.graph import open_driver
from foodgraph.query import generate_cypher
from foodgraph.retrieval import format_embedding_input


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--settings-root",
        type=Path,
        default=ROOT,
        help="directory used to locate the local .env (default: repository root)",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=ROOT / "evaluation/reference_results.json",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=ROOT / "docs/11_EVALUATION_REPORT.md",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    settings = Settings.from_env(args.settings_root)
    products, manifest = load_fixture_bundle(ROOT / "data/fixtures")
    fixture_sha256 = manifest["fixture"]["sha256"]
    benchmark_path = ROOT / "data/evaluation/benchmark.json"
    evaluator_path = ROOT / "src/foodgraph/evaluation.py"
    cases = load_benchmark(
        benchmark_path,
        fixture_sha256=fixture_sha256,
    )
    driver = open_driver(settings)
    client = None
    try:
        if not settings.llm_endpoint:
            raise RuntimeError(
                "the honest competition benchmark requires a configured LLM endpoint"
            )
        from openai import OpenAI

        client = OpenAI(
            base_url=settings.llm_endpoint,
            api_key=settings.llm_api_key or "not-required",
            timeout=90,
            max_retries=0,
        )
        query_model = os.environ.get("FOODGRAPH_QUERY_MODEL", "gemma4:4b")

        def embed_question(question: str):
            response = client.embeddings.create(
                model=settings.embedding_model,
                input=format_embedding_input(
                    question, model=settings.embedding_model, task="query"
                ),
            )
            return response.data[0].embedding

        def generate_question_cypher(question: str) -> str:
            return generate_cypher(client, model=query_model, question=question)

        def tool_factory():
            return build_runtime_tools(
                driver=driver,
                database=settings.database,
                products=products,
                fixture_sha256=fixture_sha256,
                embedding_model=settings.embedding_model,
                fallback_path=ROOT / "data/fixtures/fallbacks.json",
                embed_question=lambda _question: (_ for _ in ()).throw(
                    ConnectionError("agent replay uses the committed query embedding")
                ),
                use_live_embeddings=False,
            )

        result = run_benchmark(
            driver,
            cases=cases,
            database=settings.database,
            root=ROOT,
            tool_factory=tool_factory,
            embed_question=embed_question,
            generate_cypher=generate_question_cypher,
        )
    finally:
        if client is not None:
            client.close()
        driver.close()

    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "query_model": query_model,
        "embedding_model": settings.embedding_model,
        "execution_mode": ("schema-guided-live-planner+live-embedding+replay-agent"),
        "benchmark_sha256": hashlib.sha256(benchmark_path.read_bytes()).hexdigest(),
        "evaluator_sha256": hashlib.sha256(evaluator_path.read_bytes()).hexdigest(),
        "evaluator_version": EVALUATOR_VERSION,
    }
    payload = {
        "benchmark_version": 1,
        "fixture_sha256": fixture_sha256,
        "metadata": metadata,
        **result,
    }
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown_output.write_text(
        render_markdown_report(
            result,
            fixture_sha256=fixture_sha256,
            metadata=metadata,
        ),
        encoding="utf-8",
    )
    print(
        f"FoodGraph competition evaluation: {result['summary']['passed']}/"
        f"{result['summary']['case_count']} passed; "
        f"report={args.markdown_output}"
    )
    return 0 if result["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
