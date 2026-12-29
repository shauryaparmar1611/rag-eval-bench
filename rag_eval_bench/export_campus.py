"""Export CampusSearch.ask results without writing to the Campus Docs RAG repo."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from .evaluator import EvaluationError, load_labels


ROOT = Path(__file__).resolve().parents[1]


def verify_corpus(docs: Path) -> None:
    manifest = json.loads((ROOT / "benchmark" / "corpus.json").read_text(encoding="utf-8"))
    expected = {document["filename"]: document["sha256"] for document in manifest["documents"]}
    actual = {path.name: path for path in docs.iterdir() if path.suffix.lower() == ".pdf"}
    if actual.keys() != expected.keys():
        raise EvaluationError(f"PDF filenames in {docs} do not match benchmark/corpus.json")
    for filename, path in actual.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected[filename]:
            raise EvaluationError(f"PDF checksum mismatch: {path}")


def page_record(passage) -> dict:
    return {"pdf": passage.filename, "page": passage.page}


def connect(campus: Path, output_paths):
    campus = campus.resolve()
    cache = (ROOT / ".campus-cache").resolve()
    if any(path.resolve().is_relative_to(campus) for path in (*output_paths, cache)):
        raise EvaluationError("output and index cache must be outside the Campus Docs RAG repo")
    if not (campus / "rag.py").is_file():
        raise EvaluationError(f"Campus Docs RAG entry point not found in {campus}")
    docs = campus / "data" / "heldout_pdfs"
    verify_corpus(docs)

    sys.dont_write_bytecode = True
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    sys.path.insert(0, str(campus))
    import rag

    return rag, rag.CampusSearch(docs, cache_dir=cache)


def prediction_record(question_id, answer_and_source, passages) -> dict:
    answer, source = answer_and_source if answer_and_source is not None else (None, None)
    return {
        "id": question_id,
        "answer": answer,
        "cited_page": page_record(source) if source is not None else None,
        "retrieved_pages": [page_record(passage) for passage in passages],
    }


def save_predictions(output: Path, predictions: list[dict]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in predictions),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campus-repo", required=True, type=Path)
    parser.add_argument("--labels", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    try:
        output = args.output.resolve()
        labels = load_labels(args.labels)
        if output == args.labels.resolve():
            raise EvaluationError("output must be separate from the labels file")
        _, search = connect(args.campus_repo, [output])
        predictions = []
        for label in labels.values():
            result = search.ask(label.question)
            predictions.append(prediction_record(label.id, result.answer, result.passages))
        save_predictions(output, predictions)
    except (OSError, ImportError, ValueError) as error:
        parser.exit(2, f"Export failed: {error}\n")

    print(f"Exported {len(predictions)} Campus Docs RAG predictions to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
