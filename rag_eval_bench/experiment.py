"""Tune a keyword blend on development and evaluate it on frozen held-out labels."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from .evaluator import EvaluationError, evaluate, load_labels, load_predictions, summarize
from .export_campus import ROOT, connect, prediction_record, save_predictions


BENCHMARK = ROOT / "benchmark"
RUNS = BENCHMARK / "runs" / "comparison"
TUNING = RUNS / "tuning.json"
WEIGHTS = (0.20, 0.40, 0.80, 1.60)
ANSWER_POOL_SIZE = 24


def checksum(path: Path) -> str:
    # Compare JSONL content consistently across LF and CRLF Git checkouts.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def run_queries(campus: Path, labels, weights, paths):
    rag, search = connect(campus, paths)
    index = search.refresh_index()
    keywords = rag.KeywordIndex(
        f"{passage.filename} {passage.topic} {passage.heading} {passage.text}"
        for passage in index.passages
    )
    predictions = {weight: [] for weight in weights}
    for position, label in enumerate(labels.values(), start=1):
        vector = rag.embed(search.model, label.question)
        semantic = index.vectors @ vector
        lexical = keywords.scores(label.question)
        for weight in weights:
            scores = semantic if weight == 0 else semantic + weight * lexical
            ranked_ids = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
            passages = [index.passages[i] for i in ranked_ids[:ANSWER_POOL_SIZE]]
            answer = rag.find_answer(search.model, label.question, vector, passages)
            predictions[weight].append(prediction_record(label.id, answer, passages[:3]))
        if position % 6 == 0 or position == len(labels):
            print(f"Processed {position}/{len(labels)} questions", flush=True)
    return predictions


def tune(campus: Path) -> None:
    labels_path = BENCHMARK / "development.jsonl"
    labels = load_labels(labels_path)
    weights = (0.0, *WEIGHTS)
    paths = {0.0: RUNS / "minilm.development.jsonl"}
    paths.update({weight: RUNS / f"blend-{weight:.2f}.development.jsonl" for weight in WEIGHTS})
    print(f"Running {len(weights)} rankings on {len(labels)} development questions", flush=True)
    runs = run_queries(campus, labels, weights, [*paths.values(), TUNING])
    trials = []
    for weight in weights:
        path = paths[weight]
        save_predictions(path, runs[weight])
        scores = summarize(evaluate(labels, load_predictions(path)))
        trials.append({"weight": weight, "predictions": path.name, "scores": scores})

    def selection_key(trial):
        scores = trial["scores"]
        return (
            scores["Supported answer accuracy"][0],
            scores["Top-three source hit rate"][0],
            scores["Correct abstention rate"][0],
            -trial["weight"],
        )

    # The zero-weight run is the control. Pick the best nonzero candidate for held-out.
    selected = max(trials[1:], key=selection_key)
    decision = {
        "development_sha256": checksum(labels_path),
        "answer_pool_size": ANSWER_POOL_SIZE,
        "selection_order": [
            "Supported answer accuracy",
            "Top-three source hit rate",
            "Correct abstention rate",
            "Smaller nonzero weight",
        ],
        "selected_weight": selected["weight"],
        "trials": trials,
    }
    TUNING.write_text(json.dumps(decision, indent=2) + "\n", encoding="utf-8")
    print(f"Selected development weight {selected['weight']:.2f}. Wrote {TUNING}")


def heldout(campus: Path) -> None:
    if not TUNING.is_file():
        raise EvaluationError("Run development tuning before evaluating held-out")
    decision = json.loads(TUNING.read_text(encoding="utf-8"))
    if (
        decision["development_sha256"] != checksum(BENCHMARK / "development.jsonl")
        or decision["answer_pool_size"] != ANSWER_POOL_SIZE
        or decision["selected_weight"] not in WEIGHTS
    ):
        raise EvaluationError("Development tuning does not match the current experiment")
    lock = json.loads((BENCHMARK / "heldout.lock.json").read_text(encoding="utf-8"))
    labels_path = BENCHMARK / lock["file"]
    if checksum(labels_path) != lock["sha256"]:
        raise EvaluationError("Held-out labels differ from the approved file")
    labels = load_labels(labels_path)
    if len(labels) != lock["question_count"]:
        raise EvaluationError("Held-out label count differs from the approved count")

    weight = decision["selected_weight"]
    paths = {0.0: RUNS / "minilm.heldout.jsonl", weight: RUNS / "blend.heldout.jsonl"}
    print(f"Running MiniLM and weight {weight:.2f} on {len(labels)} held-out questions", flush=True)
    predictions = run_queries(campus, labels, paths, paths.values())
    for setting, path in paths.items():
        save_predictions(path, predictions[setting])
    print(f"Exported both held-out runs using the locked development weight {weight:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("tune", "heldout"))
    parser.add_argument("--campus-repo", type=Path, required=True)
    args = parser.parse_args()
    os.environ["OMP_NUM_THREADS"] = "2"
    os.environ["MKL_NUM_THREADS"] = "2"
    try:
        if args.split == "tune":
            tune(args.campus_repo)
        else:
            heldout(args.campus_repo)
    except (OSError, ImportError, ValueError) as error:
        parser.exit(2, f"Experiment failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
