import json
import unittest

from rag_eval_bench.dashboard import WEB, dashboard_data


class DashboardTests(unittest.TestCase):
    def test_bundled_dashboard_matches_saved_runs(self):
        script = (WEB / "data.js").read_text(encoding="utf-8").strip()
        bundled = json.loads(script.removeprefix("window.BENCHMARK_DATA = ").removesuffix(";"))
        self.assertEqual(bundled, json.loads(json.dumps(dashboard_data())))
