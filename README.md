# RAG Eval Bench

[Open the live dashboard](https://shauryaparmar1611.github.io/rag-eval-bench/)

RAG Eval Bench is a local Python evaluator for document question-answering systems. It scores saved responses to show whether search found the right PDF page, whether the answer and citation match a human label, and whether the system appropriately abstained. Its comparison command shows which questions improved, regressed, or tied after a retrieval change.

The project includes a browser dashboard, a synthetic demo, and a 30-question benchmark built from real policy PDFs. The dashboard and CLI work offline with the bundled results and Python's standard library.

[Campus Cite](https://github.com/shauryaparmar1611/campus-cite) is the companion question-answering app. RAG Eval Bench measures its answers and citations and compares retrieval changes using saved runs.

## Quick start on Windows

With Python 3.10 or later, double-click [Start.cmd](Start.cmd) in the project folder. It starts a localhost server and opens the dashboard in your default browser. Keep the launcher window open while browsing. Press Ctrl+C in that window to stop the server.

The dashboard opens on the real held-out comparison. Use **Failed** to see questions where the keyword blend missed at least one applicable check, or **Regressed** to see where any check got worse than MiniLM. Choosing a case moves focus to its evidence inspector. Switch between runs to read the returned answer alongside ranked PDF pages and separate feedback for source hits, answer text, and citations. The saved runs record each rank's filename and page number. Select **Synthetic demo** to explore the four fictional cases.

From the repository root in PowerShell, you can also launch the dashboard and run the automated checks:

```powershell
python -m rag_eval_bench.dashboard --open-browser
```

Run the following in another PowerShell window or after stopping the dashboard:

```powershell
python -m unittest discover -s tests -v
python -m rag_eval_bench score --labels .\demo\labels.jsonl --predictions .\demo\predictions.jsonl
```

The expected test result is `Ran 11 tests` followed by `OK`. The tests cover scoring, input validation, the comparison report, and agreement between the saved runs and the bundled dashboard data. A clean environment is optional. To check that the evaluator has no third-party dependencies, create an empty virtual environment and use its Python directly:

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
| Supported answer accuracy | The answer text matches an acceptable answer and its cited page matches an acceptable source. | All answerable questions |
| Correct abstention rate | The prediction explicitly gives a null answer. | All unanswerable questions |

The CLI prints the numerator and denominator for each metric. When a metric has no eligible questions, it reports `0/0 (N/A)`.

## Campus Docs RAG benchmark

The benchmark uses three selectable-text 2024 policy PDFs from the sibling Campus Docs RAG project. It includes paraphrases, exact-detail questions, look-alike rules, and questions whose answers are absent from the corpus. The 18 development questions were used to choose a keyword weight. The 12 held-out questions were reviewed and frozen before the comparison. See the [corpus manifest](benchmark/corpus.json), [labeling guide](benchmark/LABELING.md), and [held-out review sheet](benchmark/HELDOUT_REVIEW.md).

### Saved app development results

To reproduce the development scores from the saved app predictions, run:

```powershell
python -m rag_eval_bench score --labels .\benchmark\development.jsonl --predictions .\benchmark\runs\campus-current.development.jsonl
```

| Metric | Current Campus Docs RAG |
| --- | ---: |
| Top-three source hit rate | 14/15 (93.3%) |
| Supported answer accuracy | 3/15 (20.0%) |
| Correct abstention rate | 1/3 (33.3%) |

The [saved run](benchmark/runs/campus-current.development.jsonl) was exported from Campus Docs RAG commit `171060bd1266134277b47ac50be469a786a05578` using its pinned MiniLM model on CPU. The policy path combines MiniLM, keyword scores, and section references, and can promote the answer's cited passage into the displayed top three. The retrieval score includes this promotion and measures what the user sees.

On `dev-ferpa-05`, the app retrieved the right FERPA page but answered a question about extending a complaint deadline with NARA's five-minute copier rule. On `dev-nara-04`, it found the correct five-minute limit, but the returned text had a leading `(a)` so the strict answer matcher counted it as a mismatch. The development score uses the answer variants written before the export.

### Held-out comparison of MiniLM and a keyword blend

The experiment baseline ranks passages by MiniLM cosine similarity. The candidate adds the Campus Docs RAG BM25-style keyword score multiplied by a single tuned weight. Both use the same embeddings, PDF chunks, question text, and Campus Docs RAG answer selector. Each sends 24 ranked passages to the selector and exports the raw first three passages for the retrieval metric. The selector can cite a page found later in its pool. This experiment measures raw retrieval separately from the earlier saved app run, which measures the passages displayed by Campus Docs RAG.

The [development sweep](benchmark/runs/comparison/tuning.json) tested weights of 0.20, 0.40, 0.80, and 1.60. Selection prioritized supported answers, then source hits, then correct abstentions, and finally the smaller weight if tied. Both 0.20 and 0.40 tied MiniLM at 14/15 source hits, 3/15 supported answers, and 1/3 correct abstentions. The two larger weights dropped to 0/3 abstentions. The experiment locked 0.20 before held-out scoring. The comparison omits latency because it did not collect comparable warm-query timings.

| Held-out metric | MiniLM | MiniLM + keywords (0.20) | Change |
| --- | ---: | ---: | ---: |
| Top-three source hit rate | 6/9 (66.7%) | 7/9 (77.8%) | +11.1 pp |
| Supported answer accuracy | 0/9 (0.0%) | 1/9 (11.1%) | +11.1 pp |
| Correct abstention rate | 2/3 (66.7%) | 2/3 (66.7%) | 0.0 pp |

The [held-out report](benchmark/runs/comparison/heldout-comparison.md) shows two question-level improvements, no regressions, and ten ties on the scored metrics. On `heldout-nara-01`, MiniLM returned a 30-second copying rule from page 17. The blend answered three copies and cited page 11, which the selector found in its larger pool even though page 11 missed the raw top three. On `heldout-nara-04`, both systems supplied a 90-minute limit for a video copying station when asked for a universal time limit on regional microfilm-reader reservations. The regional rule leaves time limits to local directors, so the app should have abstained.

I'd keep the 0.20 blend as the next retrieval baseline for this benchmark. It gained one source hit and one supported answer with the same abstention score. Each gain comes from a single question.

From the benchmark root in PowerShell, regenerate the Markdown report directly from the two saved held-out outputs:

```powershell
python -m rag_eval_bench compare --labels .\benchmark\heldout.jsonl --baseline .\benchmark\runs\comparison\minilm.heldout.jsonl --candidate .\benchmark\runs\comparison\blend.heldout.jsonl --output .\benchmark\runs\comparison\heldout-comparison.md
```

### Regenerate predictions from the model

This optional step uses the existing Python environment and cached MiniLM model in the sibling `campus-docs-rag` project. That project supplies the policy PDFs under `data/heldout_pdfs`. The exporter verifies their checksums, calls `CampusSearch.ask`, and maps the returned answer, citation, and displayed passages to JSONL. The experiment uses the same model and answer selector with separate retrieval rankings. The index cache and exports are written inside RAG Eval Bench, with Campus Docs RAG used read-only.

From the benchmark root, regenerate the app predictions, tune the candidate on development, and export the two held-out runs in this order. The model runs on CPU and may take several minutes.

```powershell
& ..\campus-docs-rag\.venv\Scripts\python.exe -B -m rag_eval_bench.export_campus --campus-repo ..\campus-docs-rag --labels .\benchmark\development.jsonl --output .\benchmark\runs\campus-current.development.jsonl
& ..\campus-docs-rag\.venv\Scripts\python.exe -B -m rag_eval_bench.experiment tune --campus-repo ..\campus-docs-rag
& ..\campus-docs-rag\.venv\Scripts\python.exe -B -m rag_eval_bench.experiment heldout --campus-repo ..\campus-docs-rag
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

- Matching compares the entire answer after Unicode normalization, case folding, and whitespace cleanup. Paraphrases, punctuation, and extra source text can cause false misses. The correct 60-day answer in `heldout-nara-02` failed exact matching because the extraction included a leading `(e)`.
- The citation check trusts the human labels. Its unit of evidence is a PDF page.
- Both splits share three PDFs. This measures generalization to new questions over a known collection. With nine answerable and three unanswerable held-out questions, a single outcome has a large effect on each percentage.

## 60-second walkthrough

1. **0–15 seconds** — Open `Start.cmd` and show the held-out comparison. The keyword blend gained one source hit and one supported answer.
2. **15–30 seconds** — Filter to **Improved** and open `heldout-nara-01`. Read both answers and show the expected source.
3. **30–45 seconds** — Search for `heldout-nara-04` with **All** selected. Show why both answers should have been abstentions.
4. **45–60 seconds** — Switch to **Synthetic demo** and select `demo-03`. The right page was retrieved, but the answer gave the wrong number of guests.
