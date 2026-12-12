# Changelog

## Unreleased

- Hypotheses are a list of their own (`hypotheses`). They do not need an objective and may name one with `objective_ids`; findings link back with `hypothesis_ids` or `question_ids`.
- `method_id` and `analysis_id` accept a list of ids. A number, boolean or object in either is now an input error that names the record and field, instead of a crash (`unhashable type: 'list'`) or a false "missing method".
- Unknown method, analysis and objective ids are named in `problems` (`unknown_method`, `unknown_analysis`, `unknown_objective`).
- A variable declared by an analysis (a socio-demographic table) or marked `"role": "background"` is no longer an orphan. The message is now "No question, hypothesis or analysis uses this variable."
- `--stage proposal`: findings are not expected, and the `findings` list may be left out.
- `--design-rules`: optional checks for one research question per objective, univariate objectives and bivariate hypotheses that do not restate a research question.
- `skeleton thesis.docx`: builds a study file from the objectives, research questions and hypotheses in a Word document.
- The HTML report shows the item and the details (what is missing, each inconsistency) for every finding.
- A deeply nested JSON file is an input error (exit 2) rather than a crash.
- Coverage counts a question or hypothesis as undecided when its links point at unknown records or it names neither a method nor an analysis, so `--min-coverage` means something.
- Optional variable `type` and analysis `test`: `TEST_MISMATCH` when, for example, χ² is run on a continuous score.
- Optional `instrument` list of questionnaire sections: `UNMEASURED_OBJECTIVE` when no section measures an objective's variables.
- The report has a `coverage` block (questions checked), a one-line summary on stderr and in the HTML report, and a note that suitability is not assessed.
- `--min-coverage PCT`: exit 3 when fewer than PCT percent of items were decided and nothing else failed.
- `BROKEN_ALIGNMENT` findings carry `problems`: each inconsistency with the variable, method, analysis or finding it concerns. The sentences in `issues` now also name the method or analysis and the variables not declared.
- Fixed "No question uses this analyse" (now "analysis").

## 0.1.0

First release.

- Checks the declared links objective -> question -> variables / method / analysis -> findings, in both directions.
- Flags unknown references, missing links and orphaned objectives, variables, methods, analyses and findings.
