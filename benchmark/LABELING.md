# Labeling the policy benchmark

The corpus is the three selectable-text PDFs in the sibling Campus Cite checkout's `data/heldout_pdfs` folder. This benchmark defines its own development and held-out splits over the same corpus. [The manifest](corpus.json) records the filenames, page counts, checksums, and provenance for these 2024 CFR documents.

## Write and verify a label

1. Ask one question that a reader might pose about the documents. Name the institution, scope, or condition when the answer depends on it. Use a single fact or rule that one cited page can support.
2. Find the controlling provision in the PDF and read it in context. Record the exact filename, the page position counted from 1 in the local PDF viewer, and the section or subsection. Use the local NARA extract's page positions.
3. Set `answerable` to true when the corpus supplies the requested detail. Add all pages that independently support the whole answer. Include a concise answer and, where useful, a complete sentence or clause from the page that an extractive system could return. Keep the rule's conditions, units, and scope. The scorer normalizes case, Unicode, and whitespace and compares the whole string, including punctuation.
4. For an absent answer, inspect related sections and search the corpus for plausible alternative wording. Set `answerable` to false and leave both acceptable arrays empty. Use `absence_note` to explain what related information exists and which requested detail is absent. The optional `section` and `kind` fields are review metadata and have no effect on scoring.
5. Have a reviewer check held-out wording, answers, and page positions against the PDFs before freezing the split. Resolve ambiguities and accept source-supported variants before reviewing held-out predictions.

## Split and tune

| Split | Questions | Answerable | Unanswerable | Status |
| --- | ---: | ---: | ---: | --- |
| Development | 18 | 15 | 3 | Available for tuning |
| Held-out | 12 | 9 | 3 | Owner-approved and frozen |

Both splits cover all three PDFs. They include paraphrases, exact details, look-alike rules, and absent answers. The Smithsonian set pairs similar clauses that apply to different premises, so the right-looking result can still cite the wrong page. The NARA copier questions distinguish different limits in the same provision.

Use development to choose retrieval settings before scoring held-out. [The held-out lock](heldout.lock.json) records the approved label checksum, and the [review sheet](HELDOUT_REVIEW.md) lists the questions, acceptable answers, and pages.

For a new held-out set, commit the reviewed labels, any required phrase groups, and the checksum before generating predictions. Include a run from the actual Campus Cite ranker alongside retrieval variants. This benchmark's [phrase groups](required-phrases.json) were added after reviewing the saved answers and live separately from the frozen labels.
