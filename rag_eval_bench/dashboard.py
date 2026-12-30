"""Export benchmark data and serve the standalone dashboard on localhost."""

import argparse
import json
import webbrowser
from dataclasses import asdict
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .comparison import metric_changes
from .evaluator import METRICS, Result, evaluate, load_labels, load_predictions, summarize
from .phrase_scoring import PHRASE_METRIC, load_phrases, review_answer


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def export_run(labels_path: Path, run_specs: list[tuple[str, Path]]) -> dict:
    labels = load_labels(labels_path)
    phrases = load_phrases(ROOT / "benchmark" / "required-phrases.json", labels)
    runs = [(name, load_predictions(path)) for name, path in run_specs]
    results = [evaluate(labels, predictions) for _, predictions in runs]
    reviews = [
        {result.label.id: review_answer(result, predictions[result.label.id], phrases.get(result.label.id, []))
         for result in scored}
        for (_, predictions), scored in zip(runs, results)
    ]
    summaries = [
        {"name": name, "scores": {
            **summarize(scored),
            PHRASE_METRIC: (sum(review.supported for review in reviewed.values()),
                            sum(label.answerable for label in labels.values())),
        }}
        for (name, _), scored, reviewed in zip(runs, results, reviews)
    ]
    notes = {}
    for line in labels_path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            record = json.loads(line)
            if "absence_note" in record:
                notes[record["id"]] = record["absence_note"]

    def question_result(result: Result, run_index: int) -> dict:
        _, predictions = runs[run_index]
        return {
            "prediction": asdict(predictions[result.label.id]),
            "checks": {
                name: getattr(result, field)
                for name, field, answerable in METRICS
                if result.label.answerable == answerable
            },
            "description": result.description,
            "answer_matches": result.answer_matches,
            "citation_matches": result.citation_matches,
            "review": asdict(reviews[run_index][result.label.id]),
        }

    questions = []
    for scored in zip(*results):
        label = scored[0].label
        changes = metric_changes(*scored) if len(scored) == 2 else {}
        if len(scored) == 2:
            delta = reviews[1][label.id].supported - reviews[0][label.id].supported
            if delta:
                changes[PHRASE_METRIC] = delta
        questions.append({
            **asdict(label),
            "absence_note": notes.get(label.id),
            "runs": [question_result(result, index) for index, result in enumerate(scored)],
            "changes": changes,
        })
    return {"runs": summaries, "questions": questions}


def dashboard_data() -> dict:
    benchmark = ROOT / "benchmark"
    comparison = benchmark / "runs" / "comparison"
    tuning = json.loads((comparison / "tuning.json").read_text(encoding="utf-8"))
    weight = tuning["selected_weight"]
    return {
        "heldOut": export_run(benchmark / "heldout.jsonl", [
            ("MiniLM", comparison / "minilm.heldout.jsonl"),
            (f"Keyword blend ({weight:.2f})", comparison / "blend.heldout.jsonl"),
        ]),
        "demo": export_run(ROOT / "demo" / "labels.jsonl", [
            ("Demo system", ROOT / "demo" / "predictions.jsonl"),
        ]),
    }


def export_dashboard() -> None:
    payload = json.dumps(dashboard_data(), separators=(",", ":"))
    (WEB / "data.js").write_text(f"window.BENCHMARK_DATA = {payload};\n", encoding="utf-8")
    print("Updated web/data.js from the saved benchmark runs.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true", help="Refresh the bundled dashboard data")
    parser.add_argument("--port", type=int, default=0, help="Local port (default: an available port)")
    parser.add_argument("--open-browser", action="store_true", help="Open the dashboard in the default browser")
    args = parser.parse_args()
    try:
        if args.export:
            export_dashboard()
            return 0

        handler = partial(SimpleHTTPRequestHandler, directory=str(WEB))
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(f"RAG Eval Bench is running at {url} Press Ctrl+C to stop.", flush=True)
            if args.open_browser:
                webbrowser.open(url)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as error:
        parser.exit(2, f"Dashboard failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
