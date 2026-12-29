"""Read and validate JSONL files, then score matched question IDs."""

import json
import math
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


class EvaluationError(ValueError):
    """Input cannot be scored as a complete run."""


@dataclass(frozen=True)
class Page:
    pdf: str
    page: int


@dataclass(frozen=True)
class Label:
    id: str
    question: str
    answerable: bool
    acceptable_pages: tuple[Page, ...]
    acceptable_answers: tuple[str, ...]


@dataclass(frozen=True)
class Prediction:
    id: str
    answer: str | None
    cited_page: Page | None
    retrieved_pages: tuple[Page, ...]
    latency_ms: int | float | None


@dataclass(frozen=True)
class Result:
    label: Label
    source_hit: bool
    answer_matches: bool
    citation_matches: bool
    abstained: bool

    @property
    def supported(self) -> bool:
        return self.answer_matches and self.citation_matches

    @property
    def description(self) -> str:
        if not self.label.answerable:
            return "correct abstention" if self.abstained else "answered an unanswerable question"
        retrieval = "source hit" if self.source_hit else "retrieval miss"
        if self.abstained:
            return f"{retrieval}, abstained"
        if self.supported:
            return f"{retrieval}, supported answer"
        failures = []
        if not self.answer_matches:
            failures.append("answer text mismatch")
        if not self.citation_matches:
            failures.append("citation mismatch")
        return ", ".join([retrieval, *failures])


def normalize_answer(answer: str) -> str:
    """Normalize Unicode, case, and whitespace while preserving punctuation."""
    return " ".join(unicodedata.normalize("NFKC", answer).casefold().split())


def _records(path: Path) -> Iterator[tuple[str, dict]]:
    seen = set()
    with path.open(encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            location = f"{path}:{line_number}"
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise EvaluationError("expected a JSON object")
                question_id = _required_text(record["id"], "id")
                if question_id in seen:
                    raise EvaluationError(f"duplicate ID {question_id!r}")
            except KeyError as error:
                raise EvaluationError(f"{location}: missing field {error.args[0]!r}") from error
            except ValueError as error:
                raise EvaluationError(f"{location}: {error}") from error
            seen.add(question_id)
            yield location, record


def _required_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvaluationError(f"{field} must be a nonblank string")
    return value


def _page(value: object) -> Page:
    if not isinstance(value, dict) or "pdf" not in value or "page" not in value:
        raise EvaluationError("a source page must have 'pdf' and 'page' fields")
    pdf = _required_text(value["pdf"], "pdf")
    page = value["page"]
    if type(page) is not int or page < 1:
        raise EvaluationError("page must be a positive integer")
    return Page(pdf, page)


def _array(record: dict, field: str) -> list:
    value = record[field]
    if not isinstance(value, list):
        raise EvaluationError(f"{field} must be an array")
    return value


def load_labels(path: Path) -> dict[str, Label]:
    labels = {}
    for location, record in _records(path):
        try:
            question = _required_text(record["question"], "question")
            answerable = record["answerable"]
            if not isinstance(answerable, bool):
                raise EvaluationError("answerable must be a boolean")
            pages = tuple(_page(value) for value in _array(record, "acceptable_pages"))
            answers = tuple(
                _required_text(value, "acceptable answer")
                for value in _array(record, "acceptable_answers")
            )
            if answerable and (not pages or not answers):
                raise EvaluationError("answerable questions require acceptable pages and answers")
            if not answerable and (pages or answers):
                raise EvaluationError("unanswerable questions require empty acceptable pages and answers")
        except KeyError as error:
            raise EvaluationError(f"{location}: missing field {error.args[0]!r}") from error
        except EvaluationError as error:
            raise EvaluationError(f"{location}: {error}") from error
        question_id = record["id"]
        labels[question_id] = Label(question_id, question, answerable, pages, answers)
    if not labels:
        raise EvaluationError(f"{path}: no labeled questions")
    return labels


def load_predictions(path: Path) -> dict[str, Prediction]:
    predictions = {}
    for location, record in _records(path):
        try:
            answer = record["answer"]
            if answer is not None:
                _required_text(answer, "answer")
            citation = record["cited_page"]
            cited_page = _page(citation) if citation is not None else None
            if answer is None and cited_page is not None:
                raise EvaluationError("an abstention must have a null cited_page")
            retrieved = _array(record, "retrieved_pages")
            if len(retrieved) > 3:
                raise EvaluationError("retrieved_pages can contain at most three pages")
            pages = tuple(_page(value) for value in retrieved)
            latency = record.get("latency_ms")
            if latency is not None and (
                type(latency) not in (int, float)
                or latency < 0
                or (isinstance(latency, float) and not math.isfinite(latency))
            ):
                raise EvaluationError("latency_ms must be a finite nonnegative number")
        except KeyError as error:
            raise EvaluationError(f"{location}: missing field {error.args[0]!r}") from error
        except EvaluationError as error:
            raise EvaluationError(f"{location}: {error}") from error
        question_id = record["id"]
        predictions[question_id] = Prediction(question_id, answer, cited_page, pages, latency)
    return predictions


def evaluate(labels: dict[str, Label], predictions: dict[str, Prediction]) -> list[Result]:
    missing = labels.keys() - predictions.keys()
    unexpected = predictions.keys() - labels.keys()
    if missing or unexpected:
        problems = []
        if missing:
            problems.append(f"missing prediction IDs: {', '.join(sorted(missing))}")
        if unexpected:
            problems.append(f"unexpected prediction IDs: {', '.join(sorted(unexpected))}")
        raise EvaluationError(". ".join(problems))

    results = []
    for question_id, label in labels.items():
        prediction = predictions[question_id]
        source_hit = any(page in label.acceptable_pages for page in prediction.retrieved_pages)
        answer_matches = prediction.answer is not None and normalize_answer(prediction.answer) in {
            normalize_answer(answer) for answer in label.acceptable_answers
        }
        results.append(Result(
            label=label,
            source_hit=source_hit,
            answer_matches=answer_matches,
            citation_matches=prediction.cited_page in label.acceptable_pages,
            abstained=prediction.answer is None,
        ))
    return results


# Each metric has a result field and the question type in its denominator.
METRICS = (
    ("Top-three source hit rate", "source_hit", True),
    ("Supported answer accuracy", "supported", True),
    ("Correct abstention rate", "abstained", False),
)


def summarize(results: list[Result]) -> dict[str, tuple[int, int]]:
    scores = {}
    for name, field, answerable in METRICS:
        eligible = [result for result in results if result.label.answerable == answerable]
        scores[name] = (sum(getattr(result, field) for result in eligible), len(eligible))
    return scores


def format_score(numerator: int, denominator: int) -> str:
    percentage = f"{numerator / denominator:.1%}" if denominator else "N/A"
    return f"{numerator}/{denominator} ({percentage})"
