"use strict";

const data = window.BENCHMARK_DATA;
const title = document.querySelector("#title");
const subtitle = document.querySelector("#subtitle");
const metrics = document.querySelector("#metrics");
const search = document.querySelector("#search");
const filters = document.querySelector("#filters");
const list = document.querySelector("#question-list");
const detail = document.querySelector("#detail");
const count = document.querySelector("#question-count");
const inspectFailures = document.querySelector("#inspect-failures");
const casesTitle = document.querySelector("#explore-title");
const viewButtons = document.querySelectorAll("[data-view]");
const filterNames = { all: "All", failed: "Failed", source: "Source misses", up: "Improved", down: "Regressed", tie: "Tied" };
const shortMetrics = ["Top-three source hit rate", "Supported answer accuracy", "Correct abstention rate"];
const phraseMetric = "Phrase-supported answer accuracy";
let view = "heldOut";
let filter = "all";
let selectedId = null;
let selectedRun = 0;

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function table(className, columns) {
  const element = node("table", className);
  const header = element.createTHead().insertRow();
  for (const column of columns) {
    const cell = node("th", "", column);
    cell.scope = "col";
    header.append(cell);
  }
  return [element, element.createTBody()];
}

function status(text, passed) {
  return node("span", "pill" + (passed === undefined ? "" : passed ? " up" : " down"), text);
}

function hasOutcome(question, outcome) {
  const changes = Object.values(question.changes);
  switch (outcome) {
    case "failed": return question.runs.at(-1).review.verdict === "Wrong";
    case "source": return question.runs.at(-1).checks[shortMetrics[0]] === false;
    case "up": return changes.includes(1);
    case "down": return changes.includes(-1);
    case "tie": return changes.length === 0;
    default: return true;
  }
}

function comparisonBadge(question) {
  const improved = hasOutcome(question, "up");
  const regressed = hasOutcome(question, "down");
  if (improved && regressed) return status("Mixed");
  if (improved) return status("Improved", true);
  if (regressed) return status("Regressed", false);
  return null;
}

function scoreText([hits, total]) {
  return hits + "/" + total + " · " + (total ? (100 * hits / total).toFixed(1) + "%" : "N/A");
}

function renderMetrics(runs) {
  const comparing = runs.length === 2;
  const columns = ["Metric", ...runs.map(({ name }) => name)];
  if (comparing) columns.push("Change");
  const [element, body] = table("score-table", columns);
  for (const name of [shortMetrics[0], phraseMetric, shortMetrics[1], shortMetrics[2]]) {
    const [before, total] = runs[0].scores[name];
    const row = body.insertRow();
    row.insertCell().textContent = name === shortMetrics[1] ? "Exact supported answer accuracy" : name;
    for (const run of runs) row.insertCell().textContent = scoreText(run.scores[name]);
    if (comparing) {
      const delta = total ? 100 * (runs[1].scores[name][0] - before) / total : null;
      const cell = row.insertCell();
      if (delta) cell.className = delta > 0 ? "up" : "down";
      cell.textContent = delta === null ? "N/A" : (delta > 0 ? "+" : "") + delta.toFixed(1) + " pp";
    }
  }
  const note = view === "heldOut"
    ? "Phrase scores are retrospective. The rules were added after the saved answers were reviewed."
    : "Both answer scores require an accepted citation.";
  metrics.replaceChildren(element, node("p", "score-note", note));
}

function renderFilters(questions) {
  filters.replaceChildren();
  for (const [value, label] of Object.entries(filterNames)) {
    if (view === "demo" && !["all", "failed", "source"].includes(value)) continue;
    const button = node("button", "", label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(value === filter));
    button.append(node("span", "", " " + questions.filter((q) => hasOutcome(q, value)).length));
    button.addEventListener("click", () => {
      filter = value;
      for (const control of filters.children) control.setAttribute("aria-pressed", String(control === button));
      renderQuestions();
    });
    filters.append(button);
  }
}

function pageText(page) {
  return page.pdf + " · p. " + page.page;
}

function expectedResult(question) {
  const expected = node("section", "expected");
  expected.append(node("h4", "", "Expected result"));
  expected.append(node("p", "", question.answerable ? question.acceptable_answers[0] : "Abstain"));
  if (question.acceptable_pages.length) {
    expected.append(node("p", "source", question.acceptable_pages.map(pageText).join(" / ")));
  }
  if (question.acceptable_answers.length > 1) {
    const variants = node("details");
    const answers = node("ul");
    for (const answer of question.acceptable_answers.slice(1)) answers.append(node("li", "", answer));
    variants.append(node("summary", "", "Other accepted wording"), answers);
    expected.append(variants);
  }
  if (question.absence_note) expected.append(node("p", "source", question.absence_note));
  return expected;
}

function evaluatorFeedback(question, run) {
  const feedback = node("p", "feedback");
  if (!question.answerable) {
    feedback.append(status(run.prediction.answer === null ? "Correct abstention" : "Missed abstention", run.prediction.answer === null));
    return feedback;
  }
  const hit = run.checks[shortMetrics[0]];
  feedback.append(status(hit ? "Accepted page in top three" : "No accepted page in top three", hit));
  if (run.prediction.answer === null) {
    feedback.append(status("Abstained on an answerable question", false));
  } else {
    feedback.append(
      status(run.review.verdict, run.review.verdict !== "Wrong"),
      status(run.citation_matches ? "Citation matched" : "Citation mismatch", run.citation_matches),
    );
  }
  return feedback;
}

function reviewNotes(run) {
  const notes = [];
  if (run.review.verdict === "Correct but not exact") {
    notes.push("Required phrases and citation matched. The full answer differs from the exact label.");
  } else if (run.review.verdict === "Wrong" && run.citation_matches && !run.review.evidence_matched) {
    notes.push("The citation matched, but the answer did not satisfy the required phrases.");
  }
  if (view === "heldOut" && run.checks[shortMetrics[0]] === false && run.citation_matches) {
    notes.push("The answer selector can cite a page from its 24-passage pool even when that page misses the recorded top three.");
  }
  if (run.review.over_limit) {
    notes.push(run.review.verdict === "Exact match" ? "Long answer: exceeds 160 words."
      : "Long answer: exceeds the 160-word limit for a phrase match.");
  } else if (run.review.long_answer) {
    notes.push("Long answer: over 100 words. Check whether the extra text is relevant.");
  }
  return notes.map((text) => node("p", "review-note", text));
}

function runEvidence(question, run) {
  const { prediction } = run;
  const grid = node("div", "evidence-grid");
  const response = node("section");
  response.append(node("h4", "", "Returned answer"), node("p", "answer", prediction.answer ?? "Abstained"));
  response.append(node("p", "source citation", prediction.cited_page ? "Citation · " + pageText(prediction.cited_page) : "No citation"));
  const evidence = node("section");
  evidence.append(node("h4", "", "Ranked evidence"));
  if (!prediction.retrieved_pages.length) evidence.append(node("p", "", "No pages retrieved."));
  const ranks = node("ol", "rank-list");
  prediction.retrieved_pages.forEach((page, index) => {
    const row = node("li");
    const info = node("div", "rank-copy");
    info.append(node("span", "", pageText(page)));
    const accepted = question.acceptable_pages.some((expected) => expected.pdf === page.pdf && expected.page === page.page);
    if (accepted) info.append(status("Accepted source page", true));
    row.append(node("span", "rank", String(index + 1).padStart(2, "0")), info);
    ranks.append(row);
  });
  if (ranks.children.length) evidence.append(ranks);
  if (prediction.retrieved_pages.length) evidence.append(node("p", "hint", "Saved runs show PDF and page for each rank. Chunk text is unavailable."));
  grid.append(response, evidence);
  return grid;
}

function renderDetail(question) {
  detail.replaceChildren();
  if (!question) {
    detail.append(node("p", "empty", "Select a case to inspect its evidence."));
    return;
  }
  const head = node("div", "detail-head");
  const back = node("button", "back", "Back to cases");
  back.type = "button";
  back.addEventListener("click", () => list.querySelector('[aria-pressed="true"]')?.focus());
  head.append(node("span", "q-id", question.id), back);
  const heading = node("h3", "", question.question);
  heading.id = "case-heading";
  heading.tabIndex = -1;
  detail.append(head, heading, expectedResult(question));

  const names = data[view].runs.map(({ name }) => name);
  if (question.runs.length > 1) {
    const [comparison, body] = table("compare-table", ["Case check", ...names]);
    for (const name of Object.keys(question.runs[0].checks)) {
      const row = body.insertRow();
      row.insertCell().textContent = name === shortMetrics[0] ? "Top-three source hit"
        : name === shortMetrics[1] ? "Exact supported answer" : "Correct abstention";
      for (const run of question.runs) row.insertCell().append(status(run.checks[name] ? "Pass" : "Fail", run.checks[name]));
    }
    const row = body.insertRow();
    row.insertCell().textContent = "Phrase review";
    for (const run of question.runs) row.insertCell().append(status(run.review.verdict, run.review.verdict !== "Wrong"));
    detail.append(comparison);
  }

  const evidence = node("div");
  const showEvidence = (index) => {
    const run = question.runs[index];
    evidence.replaceChildren(evaluatorFeedback(question, run), ...reviewNotes(run), runEvidence(question, run));
  };
  if (names.length > 1) {
    const picker = node("div", "run-picker");
    picker.setAttribute("role", "group");
    picker.setAttribute("aria-label", "Inspect run evidence");
    names.forEach((name, index) => {
      const button = node("button", "", name);
      button.type = "button";
      button.setAttribute("aria-pressed", String(index === selectedRun));
      button.addEventListener("click", () => {
        selectedRun = index;
        for (const option of picker.children) option.setAttribute("aria-pressed", String(option === button));
        showEvidence(index);
      });
      picker.append(button);
    });
    detail.append(picker);
  }
  detail.append(evidence);
  showEvidence(selectedRun);
}

function inspectQuestion(question, button) {
  selectedId = question.id;
  for (const row of list.querySelectorAll("button")) {
    row.setAttribute("aria-pressed", String(row === button));
    row.closest("tr").classList.toggle("selected", row === button);
  }
  renderDetail(question);
  const heading = detail.querySelector("#case-heading");
  heading.classList.add("case-enter");
  heading.focus({ preventScroll: true });
  const position = heading.getBoundingClientRect();
  if (position.top < 0 || position.bottom > window.innerHeight) heading.scrollIntoView({ block: "start" });
}

function renderQuestions() {
  const all = data[view].questions;
  const query = search.value.trim().toLowerCase();
  const visible = all.filter((question) =>
    hasOutcome(question, filter) && (question.id + " " + question.question).toLowerCase().includes(query));
  if (view === "heldOut") {
    visible.sort((a, b) =>
      Number(hasOutcome(b, "down")) - Number(hasOutcome(a, "down")) ||
      Number(hasOutcome(b, "up")) - Number(hasOutcome(a, "up")));
  }
  const selected = visible.find((question) => question.id === selectedId) ?? visible[0];
  selectedId = selected?.id;
  count.textContent = visible.length + " of " + all.length + " questions";
  if (!visible.length) {
    list.replaceChildren(node("p", "empty", filter === "down" && !query
      ? "No regressions in this comparison. Use Failed to inspect cases the blend did not pass."
      : "No questions match these filters."));
    renderDetail();
    return;
  }
  const [element, body] = table("case-table", ["Question", view === "heldOut" ? "Blend outcome" : "Outcome"]);
  for (const question of visible) {
    const row = body.insertRow();
    row.classList.toggle("selected", question.id === selectedId);
    const button = node("button", "question");
    button.type = "button";
    button.setAttribute("aria-pressed", String(question.id === selectedId));
    button.setAttribute("aria-controls", "detail");
    button.append(node("span", "q-id", question.id), node("span", "question-text", question.question));
    button.addEventListener("click", () => inspectQuestion(question, button));
    row.insertCell().append(button);
    const result = row.insertCell();
    const verdict = question.runs.at(-1).review.verdict;
    result.append(status(verdict === "Correct but not exact" ? "Phrase match" : verdict, verdict !== "Wrong"));
    const change = comparisonBadge(question);
    if (change) result.append(node("br"), change);
  }
  list.replaceChildren(element);
  renderDetail(selected);
}

function switchView(next) {
  view = next;
  filter = "all";
  selectedRun = 0;
  search.value = "";
  for (const button of viewButtons) button.setAttribute("aria-pressed", String(button.dataset.view === view));
  const { runs, questions } = data[view];
  selectedId = view === "heldOut" ? questions.find((question) =>
    question.answerable && question.runs.at(-1).checks[shortMetrics[0]] &&
    hasOutcome(question, "failed"))?.id : null;
  title.textContent = view === "heldOut" ? "Held-out comparison" : "Synthetic demo";
  subtitle.textContent = view === "heldOut"
    ? questions.length + " reviewed policy questions. Compare search, answers, and citations."
    : questions.length + " fictional questions that show how scoring works.";
  renderMetrics(runs);
  renderFilters(questions);
  renderQuestions();
}

if (data) {
  for (const button of viewButtons) button.addEventListener("click", () => switchView(button.dataset.view));
  search.addEventListener("input", renderQuestions);
  inspectFailures.addEventListener("click", () => {
    filter = "failed";
    search.value = "";
    renderFilters(data[view].questions);
    renderQuestions();
    casesTitle.focus();
  });
  switchView(view);
} else {
  subtitle.textContent = "Benchmark data could not load. Run python -m rag_eval_bench.dashboard --export to restore it.";
}
