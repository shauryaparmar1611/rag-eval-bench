import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEMO_LABELS = ROOT / "demo" / "labels.jsonl"
DEMO_PREDICTIONS = ROOT / "demo" / "predictions.jsonl"


class ScoreCommandTests(unittest.TestCase):
    def setUp(self):
        self.labels = self.read_rows(DEMO_LABELS)
        self.predictions = self.read_rows(DEMO_PREDICTIONS)

    @staticmethod
    def read_rows(path):
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def write_rows(self, rows):
        descriptor, filename = tempfile.mkstemp(dir=ROOT, prefix=".test-run-", suffix=".jsonl")
        path = Path(filename)
        self.addCleanup(path.unlink)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row) + "\n")
        return path

    def score(self):
        labels = self.write_rows(self.labels)
        predictions = self.write_rows(self.predictions)
        return subprocess.run(
            [sys.executable, "-m", "rag_eval_bench", "score",
             "--labels", str(labels), "--predictions", str(predictions)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_rejected(self, message):
        result = self.score()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_demo_scores_and_failures(self):
        self.predictions.reverse()
        result = self.score()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Top-three source hit rate: 2/3 (66.7%)", result.stdout)
        self.assertIn("Supported answer accuracy: 1/3 (33.3%)", result.stdout)
        self.assertIn("Correct abstention rate: 1/1 (100.0%)", result.stdout)
        self.assertIn("demo-02: retrieval miss, answer text mismatch, citation mismatch", result.stdout)
        self.assertIn("demo-03: source hit, answer text mismatch", result.stdout)

    def test_correct_text_with_wrong_citation_is_unsupported(self):
        self.predictions[0]["cited_page"]["page"] = 1
        result = self.score()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Top-three source hit rate: 2/3 (66.7%)", result.stdout)
        self.assertIn("Supported answer accuracy: 0/3 (0.0%)", result.stdout)
        self.assertIn("demo-01: source hit, citation mismatch", result.stdout)

    def test_answerable_abstention_and_unanswerable_guess(self):
        self.predictions[0].update(answer=None, cited_page=None)
        self.predictions[3]["answer"] = "Yes"
        result = self.score()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Top-three source hit rate: 2/3 (66.7%)", result.stdout)
        self.assertIn("Supported answer accuracy: 0/3 (0.0%)", result.stdout)
        self.assertIn("Correct abstention rate: 0/1 (0.0%)", result.stdout)
        self.assertIn("demo-01: source hit, abstained", result.stdout)

    def test_missing_prediction_id(self):
        self.predictions.pop()
        self.assert_rejected("missing prediction IDs: demo-04")

    def test_duplicate_prediction_id(self):
        self.predictions.append(self.predictions[0])
        self.assert_rejected("duplicate ID 'demo-01'")

    def test_unexpected_prediction_id(self):
        self.predictions.append(dict(self.predictions[0], id="unknown"))
        self.assert_rejected("unexpected prediction IDs: unknown")

    def test_missing_id_field(self):
        del self.predictions[0]["id"]
        self.assert_rejected("missing field 'id'")

    def test_ranked_retrieval_limit(self):
        self.predictions[0]["retrieved_pages"].append({"pdf": "other.pdf", "page": 1})
        self.assert_rejected("retrieved_pages can contain at most three pages")

    def test_zero_denominator(self):
        self.predictions.pop()
        self.labels.pop()
        result = self.score()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Correct abstention rate: 0/0 (N/A)", result.stdout)

    def test_compare_reports_deltas_and_question_changes(self):
        labels = self.write_rows(self.labels)
        baseline = self.write_rows(self.predictions)
        self.predictions[2]["answer"] = "Two guests"
        self.predictions[3]["answer"] = "Yes"
        candidate = self.write_rows(self.predictions)
        report = self.write_rows([])
        result = subprocess.run(
            [sys.executable, "-m", "rag_eval_bench", "compare",
             "--labels", str(labels), "--baseline", str(baseline),
             "--candidate", str(candidate), "--output", str(report)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        markdown = report.read_text(encoding="utf-8")
        self.assertIn("| Supported answer accuracy | 1/3 (33.3%) | 2/3 (66.7%) | +33.3 pp |", markdown)
        self.assertIn("| Correct abstention rate | 1/1 (100.0%) | 0/1 (0.0%) | -100.0 pp |", markdown)
        self.assertIn("## Improvements\n\n- `demo-03`", markdown)
        self.assertIn("## Regressions\n\n- `demo-04`", markdown)
