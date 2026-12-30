# Review of saved answers

I read the question, approved answer, and required citation beside each distinct saved response before implementing the phrase check. This covers 31 distinct question/answer/citation combinations across the two held-out runs and the saved Campus Cite development run. Identical responses from both held-out runs were reviewed once. This was a single review with access to the labels and saved outputs.

A response counts as supported when it gives the requested fact and cites an accepted page. I marked the long FERPA response as supported because it states the requested 30-day limit and does not contradict it. Its extra lead-in makes it a poor concise answer.

## Held-out review

| Question | MiniLM | Keyword blend | Reason |
| --- | --- | --- | --- |
| ferpa-01 | Wrong | Wrong | Describes record custody and cites the wrong page. |
| ferpa-02 | Supported | Supported | States the 30-day maximum, after a long lead-in. |
| ferpa-03 | Supported | Supported | Says to disclose the statement with the relevant record portion. |
| ferpa-04 | Correct abstention | Correct abstention | No universal opt-out period is given. |
| nara-01 | Wrong | Supported | MiniLM gives a time per sheet. The blend gives the three-copy limit and cites page 11. |
| nara-02 | Supported | Supported | Gives the 60-day probationary period with a subsection marker. |
| nara-03 | Wrong | Wrong | Gives the storage fee policy and omits how lockers are allocated. |
| nara-04 | Wrong | Wrong | Gives a video-copying limit for an unsupported microfilm-reader question. |
| smithsonian-01 | Supported | Supported | Identifies the guards. |
| smithsonian-02 | Supported | Supported | Identifies the police. |
| smithsonian-03 | Supported | Supported | Prohibits holding children over barriers. |
| smithsonian-04 | Correct abstention | Correct abstention | The umbrella-check price is absent. |

## Campus Cite development review

| Question | Verdict | Reason |
| --- | --- | --- |
| ferpa-01 | Supported | Gives either parent's rights and the conditions for revocation. |
| ferpa-02 | Supported | Says to notify parents whose home language is another language. |
| ferpa-03 | Supported | Gives the 45-day limit. |
| ferpa-04 | Supported | Says the notice must be in writing. |
| ferpa-05 | Wrong | Gives a copier rule and cites NARA. |
| ferpa-06 | Correct abstention | No universal response deadline is given. |
| nara-01 | Supported | Requires registration in each room visited that day. |
| nara-02 | Supported | Requires an alternative copy when available. |
| nara-03 | Wrong | Discusses posted conduct instructions and omits who removes the staple. |
| nara-04 | Supported | Gives the five-minute limit. |
| nara-05 | Supported | Gives the three-working-day notice period. |
| nara-06 | Wrong | Says a fee may apply and omits the requested dollar amount. |
| smithsonian-01 | Supported | Identifies the police station with checking facilities. |
| smithsonian-02 | Wrong | Gives a general statement about scope and cites the wrong page. |
| smithsonian-03 | Supported | Restricts ball games to designated places. |
| smithsonian-04 | Supported | Gives the 60-day period and preserves the employee exception. |
| smithsonian-05 | Wrong | Quotes the animal-handling rule and omits the vehicle exception. |
| smithsonian-06 | Wrong | Gives the lost-property timeline and omits the requested address. |

## Agreement with the review

Among answerable predictions, the original exact check had 20 false fails and no false passes across the three runs (6 MiniLM held-out, 6 blend held-out, 8 Campus Cite development). The six shared held-out responses are counted in both run totals. The phrase check had no false passes or false fails against this review. I added the rules after reading these same saved responses, so this is agreement on reviewed examples rather than an independent accuracy estimate. The 817-character answer for `heldout-ferpa-02` earns phrase credit and carries a long-answer flag.
