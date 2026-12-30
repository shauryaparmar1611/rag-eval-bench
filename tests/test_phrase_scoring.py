import unittest
from pathlib import Path

from rag_eval_bench.evaluator import Label, Page, Prediction, evaluate, load_labels, load_predictions
from rag_eval_bench.phrase_scoring import load_phrases, review_answer


BENCHMARK = Path(__file__).resolve().parents[1] / "benchmark"


class PhraseScoringTests(unittest.TestCase):
    def review(self, text, cited_page=1, phrases=None):
        page = Page("policy.pdf", 1)
        label = Label("q1", "How long does the card last?", True, (page,), ("60 days.",))
        prediction = Prediction("q1", text, Page("policy.pdf", cited_page), (page,), None)
        result, = evaluate({"q1": label}, {"q1": prediction})
        return review_answer(result, prediction, phrases or [["60 days"]])

    def test_accepts_extract_with_leading_clause_marker(self):
        self.assertEqual(self.review("60 days.").verdict, "Exact match")
        self.assertEqual(self.review("(e) The card is valid for 60 days.").verdict, "Correct but not exact")

    def test_does_not_match_larger_numbers_or_decimals(self):
        for number in ("160", "1,060", "1.60"):
            with self.subTest(number=number):
                self.assertEqual(self.review(f"The card lasts {number} days.").verdict, "Wrong")

    def test_rejects_common_negations_but_accepts_labeled_negative_rule(self):
        for answer in ("The card does not last 60 days.", "60 days is not the limit."):
            with self.subTest(answer=answer):
                self.assertEqual(self.review(answer).verdict, "Wrong")
        self.assertTrue(self.review("The duration must not exceed 60 days.", phrases=[["not exceed 60 days"]]).supported)

    def test_matching_text_on_the_wrong_page_is_wrong(self):
        review = self.review("(e) The card is valid for 60 days.", cited_page=2)
        self.assertTrue(review.evidence_matched)
        self.assertEqual(review.verdict, "Wrong")

    def test_whole_page_dump_does_not_earn_phrase_credit(self):
        review = self.review("The card is valid for 60 days. " + "General policy background. " * 80)
        self.assertTrue(review.evidence_matched)
        self.assertTrue(review.over_limit)
        self.assertEqual(review.verdict, "Wrong")

    def test_long_extract_is_flagged_even_when_supported(self):
        review = self.review("The card is valid for 60 days. " + "Policy background. " * 55)
        self.assertTrue(review.long_answer)
        self.assertFalse(review.over_limit)
        self.assertTrue(review.supported)

    def test_saved_runs_agree_with_documented_answer_review(self):
        runs = (
            ("heldout", "comparison/minilm.heldout.jsonl", {
                "heldout-ferpa-01", "heldout-nara-01", "heldout-nara-03", "heldout-nara-04",
            }),
            ("heldout", "comparison/blend.heldout.jsonl", {
                "heldout-ferpa-01", "heldout-nara-03", "heldout-nara-04",
            }),
            ("development", "campus-current.development.jsonl", {
                "dev-ferpa-05", "dev-nara-03", "dev-nara-06", "dev-smithsonian-02",
                "dev-smithsonian-05", "dev-smithsonian-06",
            }),
        )
        for split, filename, expected_wrong in runs:
            with self.subTest(run=filename):
                labels = load_labels(BENCHMARK / f"{split}.jsonl")
                predictions = load_predictions(BENCHMARK / "runs" / filename)
                phrases = load_phrases(BENCHMARK / "required-phrases.json", labels)
                wrong = {
                    result.label.id for result in evaluate(labels, predictions)
                    if review_answer(result, predictions[result.label.id],
                                     phrases.get(result.label.id, [])).verdict == "Wrong"
                }
                self.assertEqual(wrong, expected_wrong)
