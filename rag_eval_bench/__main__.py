"""Command-line entry point for the offline evaluator."""

import argparse
from pathlib import Path

from .comparison import compare
from .evaluator import EvaluationError, evaluate, format_score, load_labels, load_predictions, summarize
from .phrase_scoring import PHRASE_METRIC, load_phrases, review_answer


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m rag_eval_bench")
    commands = parser.add_subparsers(dest="command", required=True)
    score = commands.add_parser("score", help="Score one saved JSONL run")
    score.add_argument("--labels", type=Path, required=True)
    score.add_argument("--predictions", type=Path, required=True)
    score.add_argument("--phrases", type=Path, help="Add retrospective evidence-phrase scores")
    comparison = commands.add_parser("compare", help="Compare two saved runs and write Markdown")
    comparison.add_argument("--labels", type=Path, required=True)
    comparison.add_argument("--baseline", type=Path, required=True)
    comparison.add_argument("--candidate", type=Path, required=True)
    comparison.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        labels = load_labels(args.labels)
        if args.command == "compare":
            inputs = (args.labels, args.baseline, args.candidate)
            if args.output.resolve() in {path.resolve() for path in inputs}:
                raise EvaluationError("report output must be separate from the input files")
            baseline = evaluate(labels, load_predictions(args.baseline))
            candidate = evaluate(labels, load_predictions(args.candidate))
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(compare(baseline, candidate), encoding="utf-8")
            print(f"Wrote comparison to {args.output}")
            return 0
        predictions = load_predictions(args.predictions)
        results = evaluate(labels, predictions)
        reviews = []
        if args.phrases:
            phrases = load_phrases(args.phrases, labels)
            reviews = [
                review_answer(result, predictions[result.label.id], phrases.get(result.label.id, []))
                for result in results
            ]
    except (ValueError, OSError) as error:
        parser.exit(2, f"Error: {error}\n")

    print(f"Scored {len(results)} questions")
    for name, counts in summarize(results).items():
        print(f"{name}: {format_score(*counts)}")
    if reviews:
        counts = sum(review.supported for review in reviews), sum(label.answerable for label in labels.values())
        print(f"{PHRASE_METRIC} (retrospective): {format_score(*counts)}")

    print("\nPer-question results:")
    for index, result in enumerate(results):
        line = f"  {result.label.id}: {result.description}"
        if reviews:
            review = reviews[index]
            line += f" | Phrase review: {review.verdict}"
            if review.long_answer:
                line += " (long answer)"
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
