"""Retrospective evidence-phrase checks alongside the original exact score."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .evaluator import EvaluationError, Label, Prediction, Result, normalize_answer


LONG_ANSWER_WORDS = 100
MAX_PHRASE_WORDS = 160
WORD = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+(?:'[^\W\d_]+)*")
NEGATIONS = {"no", "not", "never", "cannot", "without"}
COPULAS = {"is", "are", "was", "were"}
PHRASE_METRIC = "Phrase-supported answer accuracy"


@dataclass(frozen=True)
class AnswerReview:
    verdict: str
    long_answer: bool
    over_limit: bool
    evidence_matched: bool

    @property
    def supported(self) -> bool:
        return self.verdict in {"Exact match", "Correct but not exact"}


def tokens(text: str) -> list[str]:
    return WORD.findall(normalize_answer(text).replace("’", "'"))


def load_phrases(path: Path, labels: dict[str, Label]) -> dict[str, list[list[str]]]:
    catalog = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(catalog, dict):
        raise EvaluationError(f"{path}: expected an object keyed by question ID")
    phrases = {}
    for question_id, label in labels.items():
        if not label.answerable:
            continue
        groups = catalog.get(question_id)
        if not isinstance(groups, list) or not groups or any(
            not isinstance(group, list) or not group or any(
                not isinstance(phrase, str) or not tokens(phrase) for phrase in group
            )
            for group in groups
        ):
            raise EvaluationError(f"{path}: invalid or missing required phrases for {question_id}")
        phrases[question_id] = groups
    return phrases


def contains_phrase(words: list[str], phrase: str) -> bool:
    target = tokens(phrase)
    for start in range(len(words) - len(target) + 1):
        end = start + len(target)
        if words[start:end] != target:
            continue
        # Reject common local negations. Required phrases may themselves express a negative rule.
        preceding = words[max(0, start - 4):start]
        following = words[end:end + 2]
        if any(word in NEGATIONS or word.endswith("n't") for word in preceding):
            continue
        if len(following) == 2 and following[0] in COPULAS and following[1] in NEGATIONS:
            continue
        return True
    return False


def review_answer(result: Result, prediction: Prediction, groups: list[list[str]]) -> AnswerReview:
    words = tokens(prediction.answer or "")
    long_answer = len(words) > LONG_ANSWER_WORDS
    over_limit = len(words) > MAX_PHRASE_WORDS
    if not result.label.answerable:
        verdict = "Correct abstention" if result.abstained else "Wrong"
        return AnswerReview(verdict, long_answer, over_limit, False)

    matches = bool(groups) and all(
        any(contains_phrase(words, phrase) for phrase in group)
        for group in groups
    )
    if result.supported:
        return AnswerReview("Exact match", long_answer, over_limit, matches)
    if matches and result.citation_matches and not over_limit:
        return AnswerReview("Correct but not exact", long_answer, False, True)
    return AnswerReview("Wrong", long_answer, over_limit, matches)
