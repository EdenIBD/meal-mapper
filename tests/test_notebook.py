from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/foodgraph_demo.ipynb"


class NotebookContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        cls.sources = [
            "".join(cell.get("source", [])) for cell in cls.notebook["cells"]
        ]
        cls.all_source = "\n".join(cls.sources)

    def test_expected_demo_sections_are_present_in_order(self) -> None:
        headings = [
            "# FoodGraph — grounded, queryable, auditable",
            "## 0. Setup and contract checks",
            "## 1. Ground it",
            "## 2. Query it",
            "## 3. Audit it",
            "## 4. Evidence Agent",
            "## 5. Measured competition evaluation",
            "## 6. Three visible release checks",
            "## What this demo proves",
        ]
        positions = [self.all_source.index(heading) for heading in headings]
        self.assertEqual(positions, sorted(positions))

    def test_environment_kernel_is_explicit(self) -> None:
        kernel = self.notebook["metadata"]["kernelspec"]
        self.assertEqual(kernel["name"], "environment")
        self.assertEqual(kernel["display_name"], "Python (environment)")

    def test_committed_notebook_has_no_outputs_or_execution_counts(self) -> None:
        for cell in self.notebook["cells"]:
            if cell.get("cell_type") == "code":
                self.assertEqual(cell.get("outputs", []), [])
                self.assertIsNone(cell.get("execution_count"))

    def test_notebook_does_not_refresh_data_or_embeddings(self) -> None:
        self.assertNotIn("fetch_off", self.all_source)
        self.assertNotIn("generate_embeddings.py", self.all_source)
        self.assertIn("load_fixture_bundle", self.all_source)

    def test_notebook_discovers_project_root_from_nested_directories(self) -> None:
        self.assertIn("def find_project_root(start: Path)", self.all_source)
        self.assertIn("for candidate in (current, *current.parents)", self.all_source)
        self.assertIn('candidate / "data/fixtures/products.json"', self.all_source)
        self.assertNotIn('if ROOT.name == "notebooks"', self.all_source)

    def test_text2cypher_uses_pre_execution_display_callback(self) -> None:
        self.assertIn("def show_cypher_before_execution", self.all_source)
        self.assertIn("display=show_cypher_before_execution", self.all_source)
        self.assertNotIn("display=None", self.all_source)
        self.assertIn('print("VALIDATOR RESULT:", t2c["validation"])', self.all_source)
        self.assertIn('print("EXPLAIN RESULT:", t2c["explain"])', self.all_source)
        self.assertIn(
            'print("FALLBACK REASON:", t2c["fallback_reason"])', self.all_source
        )
        self.assertIn(
            'os.environ.get("FOODGRAPH_QUERY_MODEL", "gemma3:4b")', self.all_source
        )

    def test_grounded_results_display_source_url_and_capture_time(self) -> None:
        self.assertIn("EVIDENCE SOURCES (URL + capture time)", self.all_source)
        self.assertIn("source['source_url']", self.all_source)
        self.assertIn("source['captured_at']", self.all_source)

    def test_agent_replays_and_certificate_are_visible(self) -> None:
        self.assertIn("search_audit_replay.json", self.all_source)
        self.assertIn("query_repair_replay.json", self.all_source)
        self.assertIn("EVIDENCE CERTIFICATE", self.all_source)
        self.assertIn("RunContract", self.all_source)
        self.assertIn("max_steps=4", self.all_source)
        self.assertIn("GROUNDING:", self.all_source)

    def test_measured_evaluation_is_fixture_bound(self) -> None:
        self.assertIn("evaluation/reference_results.json", self.all_source)
        self.assertIn('assert summary["case_count"] == 32', self.all_source)
        self.assertIn(
            'assert summary["by_kind"]["unsafe"]["passed"] == 10',
            self.all_source,
        )
        self.assertIn(
            'assert retrieval_metrics["mean_graph_source_coverage"] == 1.0',
            self.all_source,
        )
        self.assertIn(
            'assert reference["fixture_sha256"] == fixture_hash', self.all_source
        )

    def test_notebook_contains_safety_language_and_no_machine_path(self) -> None:
        self.assertIn("not dietary, allergy, medical", self.all_source)
        self.assertIn("no declared palm-oil marker", self.all_source)
        self.assertNotIn("/Users/", self.all_source)
        self.assertNotIn("NEO4J_PASSWORD=", self.all_source)
        self.assertNotIn("LLM_API_KEY=", self.all_source)


if __name__ == "__main__":
    unittest.main()
