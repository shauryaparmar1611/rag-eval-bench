"""Render differences between two runs of the same labeled questions."""

from .evaluator import METRICS, Result, format_score, summarize


def metric_changes(before: Result, after: Result) -> dict[str, int]:
    changes = {}
    for name, field, answerable in METRICS:
        if before.label.answerable == answerable:
            delta = getattr(after, field) - getattr(before, field)
            if delta:
                changes[name] = delta
    return changes


def compare(baseline: list[Result], candidate: list[Result]) -> str:
    baseline_scores = summarize(baseline)
    candidate_scores = summarize(candidate)
    lines = [
        "# Saved-run comparison",
        "",
        f"Scored {len(baseline)} questions.",
        "",
        "| Metric | Baseline | Candidate | Change |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, (before, denominator) in baseline_scores.items():
        after, _ = candidate_scores[name]
        if not denominator:
            delta = "N/A"
        elif after == before:
            delta = "0.0 pp"
        else:
            delta = f"{100 * (after - before) / denominator:+.1f} pp"
        lines.append(
            f"| {name} | {format_score(before, denominator)} | "
            f"{format_score(after, denominator)} | {delta} |"
        )

    improvements = []
    regressions = []
    unchanged = 0
    for before, after in zip(baseline, candidate):
        changes = metric_changes(before, after)
        if not changes:
            unchanged += 1
        for name, delta in changes.items():
            entries = improvements if delta > 0 else regressions
            entries.append(f"- `{before.label.id}` · {name}. {before.label.question}")

    lines.extend(["", "## Improvements", "", *(improvements or ["None."])])
    lines.extend(["", "## Regressions", "", *(regressions or ["None."])])
    lines.extend([
        "",
        f"All applicable metrics stayed the same for {unchanged}/{len(baseline)} questions.",
        "",
    ])
    return "\n".join(lines)
