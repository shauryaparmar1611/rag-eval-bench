# RAG Eval Bench

[Open the live dashboard](https://shauryaparmar1611.github.io/rag-eval-bench/)

RAG Eval Bench is a local Python evaluator for document question-answering systems. It scores saved responses to show whether search found the right PDF page, whether the answer and citation match a human label, and whether the system appropriately abstained. Its comparison command shows which questions improved, regressed, or tied after a retrieval change.

The project includes a browser dashboard, a synthetic demo, and a 30-question benchmark built from real policy PDFs. The dashboard and CLI work offline with the bundled results and Python's standard library.

[Campus Cite](https://github.com/shauryaparmar1611/campus-cite) is the companion question-answering app. RAG Eval Bench measures its answers and citations and compares retrieval changes using saved runs.

## Quick start on Windows

With Python 3.10 or later, double-click [Start.cmd](Start.cmd) in the project folder. It starts a localhost server and opens the dashboard in your default browser. Keep the launcher window open while browsing. Press Ctrl+C in that window to stop the server.

The dashboard opens on the real held-out comparison. **Failed** shows wrong or unsupported answers and missed abstentions under the phrase review. **Source misses** shows questions where no accepted page appeared in the blend's recorded top three. Select a case and switch between runs to compare the answer, citation, ranked pages, and verdicts. **Synthetic demo** opens four fictional cases.

From the repository root in PowerShell, you can also launch the dashboard and run the automated checks:

```powershell
python -m rag_eval_bench.dashboard --open-browser
```

Run the following in another PowerShell window or after stopping the dashboard:

```powershell
python -m unittest discover -s tests -v
python -m rag_eval_bench score --labels .\demo\labels.jsonl --predictions .\demo\predictions.jsonl
```

The expected test result is `Ran 18 tests` followed by `OK`. The tests cover exact and phrase scoring, input validation, reporting, and agreement between the saved runs and the bundled dashboard data. A clean environment is optional. To check that the evaluator has no third-party dependencies, create an empty virtual environment and use its Python directly:

```powershell
python -m venv --without-pip .venv
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -m rag_eval_bench score --labels .\demo\labels.jsonl --predictions .\demo\predictions.jsonl
```

### Synthetic demo output

```text
Scored 4 questions
Top-three source hit rate: 2/3 (66.7%)
Supported answer accuracy: 1/3 (33.3%)
Correct abstention rate: 1/1 (100.0%)

Per-question results:
  demo-01: source hit, supported answer
  demo-02: retrieval miss, answer text mismatch, citation mismatch
  demo-03: source hit, answer text mismatch
  demo-04: correct abstention
```

In `demo-03`, the system found and cited the correct residence policy page, but said three guests when the label allows two. Search gets credit and the answer fails. These fixtures are synthetic.

## How it works

The evaluator reads a set of human labels and one or more saved prediction files. It joins rows by question ID and rejects missing, duplicate, or unexpected predictions before scoring. You can reproduce both commands with saved files and a standard Python installation.

| Metric | What counts | Denominator |
| --- | --- | --- |
| Top-three source hit rate | At least one of the up to three retrieved pages matches an acceptable PDF filename and page number. | All answerable questions |
| Phrase-supported answer accuracy | The original exact check passes, or the answer contains a whole-token phrase from each required group, cites an accepted page, and is within the non-exact length limit. | All answerable questions |
| Exact supported answer accuracy | The full normalized answer matches an accepted answer and its cited page matches an accepted source. | All answerable questions |
| Correct abstention rate | The prediction explicitly gives a null answer. | All unanswerable questions |

The CLI prints the numerator and denominator for each metric. When a metric has no eligible questions, it reports `0/0 (N/A)`.

## Campus Cite benchmark

The benchmark uses three selectable-text 2024 policy PDFs from Campus Cite. The 18 development questions were used to choose a keyword weight. The 12 held-out questions were reviewed and frozen before the comparison. The initial GitHub commit bundled the labels, checksum, and predictions, so the public history does not independently establish that order. See the [corpus manifest](benchmark/corpus.json), [labeling guide](benchmark/LABELING.md), and [held-out review sheet](benchmark/HELDOUT_REVIEW.md).

Campus Cite's own benchmark reports 24/24 supported answers on the same PDFs using different questions and a required-phrase matcher. Its policy rules and synonym list were developed on these documents, and the blend reuses that list. These results measure performance on new questions over a familiar corpus. [Campus Cite's reported results](https://github.com/shauryaparmar1611/campus-cite#readme)

### Saved app development results

To reproduce the development scores from the saved app predictions, run:

```powershell
python -m rag_eval_bench score --labels .\benchmark\development.jsonl --predictions .\benchmark\runs\campus-current.development.jsonl --phrases .\benchmark\required-phrases.json
```

| Metric | Saved Campus Cite run |
| --- | ---: |
| Top-three source hit rate | 14/15 (93.3%) |
| Phrase-supported answer accuracy (retrospective) | 11/15 (73.3%) |
| Exact supported answer accuracy (original) | 3/15 (20.0%) |
| Correct abstention rate | 1/3 (33.3%) |

The [saved run](benchmark/runs/campus-current.development.jsonl) was exported from Campus Cite commit `171060bd1266134277b47ac50be469a786a05578` using its pinned MiniLM model on CPU. The policy path combines MiniLM, keyword scores, and section references, and can promote the answer's cited passage into the displayed top three. The retrieval score includes this promotion and measures what the user sees.

On `dev-ferpa-05`, the app retrieved the right FERPA page but answered a question about extending a complaint deadline with NARA's five-minute copier rule. On `dev-nara-04`, it found the correct five-minute limit, but the returned text had a leading `(a)` so the strict answer matcher counted it as a mismatch. The development score uses the answer variants written before the export.

### Held-out comparison of MiniLM and a keyword blend

The experiment compares pure MiniLM cosine similarity with MiniLM plus a weighted BM25-style keyword score. Both use the same embeddings, PDF chunks, questions, and Campus Cite answer selector. Each sends 24 ranked passages to the selector and records the first three for retrieval scoring. On `heldout-smithsonian-01`, both systems cited an accepted page that was outside the recorded top three. The full Campus Cite policy ranker was run only on development.

The [development sweep](benchmark/runs/comparison/tuning.json) tested weights of 0.20, 0.40, 0.80, and 1.60. MiniLM, 0.20, and 0.40 tied at 14/15 source hits, 3/15 exact supported answers, and 1/3 correct abstentions. The two larger weights dropped to 0/3 abstentions. The smaller-weight tie-break selected 0.20 from the blend variants before held-out scoring. The experiment did not collect comparable warm-query timings.

| Held-out metric | MiniLM | MiniLM + keywords (0.20) | Change |
| --- | ---: | ---: | ---: |
| Top-three source hit rate | 6/9 (66.7%) | 7/9 (77.8%) | +11.1 pp |
| Phrase-supported answer accuracy (retrospective) | 6/9 (66.7%) | 7/9 (77.8%) | +11.1 pp |
| Exact supported answer accuracy (original) | 0/9 (0.0%) | 1/9 (11.1%) | +11.1 pp |
| Correct abstention rate | 2/3 (66.7%) | 2/3 (66.7%) | 0.0 pp |

The blend changed one answer. On `heldout-nara-01`, it replaced an unrelated 30-second copying rule with the three-copy limit and cited page 11. The other improvement was retrieval-only. On `heldout-smithsonian-02`, the blend moved the accepted page into the top three, and both runs returned the same answer and citation.

### Retrospective answer review

I reviewed the distinct saved responses before implementing the [required phrase groups](benchmark/required-phrases.json). The [answer audit](benchmark/ANSWER_REVIEW.md) records the judgments and false passes and fails. Because I added the rule after reviewing these outputs, it measures agreement on the reviewed examples. The original scores and [original comparison report](benchmark/runs/comparison/heldout-comparison.md) remain reproducible.

The phrase review reports **Exact match**, **Correct but not exact**, or **Wrong** for answerable questions. It requires an accepted citation for either passing verdict. It also flags answers over 100 words and withholds phrase credit from non-exact answers over 160 words. The long 30-day extract in `heldout-ferpa-02` earns credit and is flagged for its extra context.

To reproduce both answer scores on held-out:

```powershell
python -m rag_eval_bench score --labels .\benchmark\heldout.jsonl --predictions .\benchmark\runs\comparison\minilm.heldout.jsonl --phrases .\benchmark\required-phrases.json
python -m rag_eval_bench score --labels .\benchmark\heldout.jsonl --predictions .\benchmark\runs\comparison\blend.heldout.jsonl --phrases .\benchmark\required-phrases.json
```

From the benchmark root in PowerShell, regenerate the Markdown report directly from the two saved held-out outputs:

```powershell
python -m rag_eval_bench compare --labels .\benchmark\heldout.jsonl --baseline .\benchmark\runs\comparison\minilm.heldout.jsonl --candidate .\benchmark\runs\comparison\blend.heldout.jsonl --output .\benchmark\runs\comparison\heldout-comparison.md
```

### Regenerate predictions from the model

This optional step uses a sibling clone of [Campus Cite](https://github.com/shauryaparmar1611/campus-cite), its existing Python environment, and its cached MiniLM model. The exporter verifies the PDF checksums, calls `CampusSearch.ask`, and writes the index cache and JSONL files inside RAG Eval Bench. Set `$CampusCite` to your clone's folder if it differs.

From the benchmark root, regenerate the app predictions, tune the candidate on development, and export the two held-out runs in this order. The model runs on CPU and may take several minutes.

```powershell
$CampusCite = Resolve-Path ..\campus-cite
$CampusPython = Join-Path $CampusCite '.venv\Scripts\python.exe'
& $CampusPython -B -m rag_eval_bench.export_campus --campus-repo $CampusCite --labels .\benchmark\development.jsonl --output .\benchmark\runs\campus-current.development.jsonl
& $CampusPython -B -m rag_eval_bench.experiment tune --campus-repo $CampusCite
& $CampusPython -B -m rag_eval_bench.experiment heldout --campus-repo $CampusCite
python -m rag_eval_bench.dashboard --export
```

The last command refreshes the static dashboard data from the saved runs. Reload the browser to see the update.

## Saved-run format

Write one JSON object per line in UTF-8. Use exact, case-sensitive PDF filenames and 1-based PDF page numbers throughout. Rows may appear in any order. Each labeled ID must have exactly one prediction, and IDs outside the label file cause the run to fail.

A label records the question, whether the corpus answers it, and the acceptable pages and answers. Use empty arrays for both acceptable fields on an unanswerable question.

```json
{"id":"demo-01","question":"How long can students borrow a laptop?","answerable":true,"acceptable_pages":[{"pdf":"equipment-loans.pdf","page":2}],"acceptable_answers":["7 days","Seven days"]}
```

A prediction records an answer and nullable citation, and zero to three retrieved pages in rank order, best first. To abstain, set both `answer` and `cited_page` to `null`. An answer with a null citation receives no supported-answer credit. The optional `latency_ms` field accepts a finite nonnegative number. This version does not report latency.

```json
{"id":"demo-01","answer":"Seven days","cited_page":{"pdf":"equipment-loans.pdf","page":2},"retrieved_pages":[{"pdf":"equipment-loans.pdf","page":2}],"latency_ms":12.5}
```

## Limitations

- Exact matching can miss valid paraphrases or extra source text. Phrase matching can also miss paraphrases and accept contradictions beyond its simple local negation guard. A short page dump can still pass if it includes the required phrases and citation.
- The citation check trusts the human labels. Its unit of evidence is a PDF page.
- Both splits share three PDFs. This measures generalization to new questions over a known collection. With nine answerable and three unanswerable held-out questions, a single outcome has a large effect on each percentage.

## 60-second walkthrough

1. **0–15 seconds** — Open the dashboard and point out the original exact and retrospective phrase scores.
2. **15–30 seconds** — Open `heldout-ferpa-01`. Retrieval found the labeled page, but both runs answered about record custody and cited a different page.
3. **30–45 seconds** — Open `heldout-nara-02`. The 60-day answer includes a leading `(e)`, so the phrase review passes where exact matching fails.
4. **45–60 seconds** — Open `heldout-nara-04`. Both runs cited a video-copying time limit. The microfilm reader question should have produced an abstention.
