<p align="center">
  <img src="assets/logo.png" alt="MethodMatch logo" width="420">
</p>

# MethodMatch

Check that a study hangs together: every objective has a question, every question has variables, a method, an analysis and findings, and nothing is left dangling.

Theses and proposals often fail at the joins: an objective no question answers, a finding that does not trace back to an analysis, a variable that is measured but never analysed. MethodMatch checks the links you declare, in both directions. It uses only the Python standard library and makes no network requests.

## Install

Requires Python 3.10 or newer.

```bash
pip install git+https://github.com/seun-john/methodmatch.git
```

## Use

```bash
methodmatch check study.json -o report.json --html report.html --strict
```

`study.json` has six required lists and one optional list. Every record has a unique string `id` (question and hypothesis ids share one namespace).

| List | Fields |
| --- | --- |
| `objectives` | `text`, `question_ids` |
| `questions` | `text`, `variable_ids`, `method_id`, `analysis_id`, `finding_ids` |
| `hypotheses` (optional) | `text`, `variable_ids`, `method_id`, `analysis_id`, `finding_ids`, `objective_ids` (optional) |
| `variables` | `name`, `role` (optional; `"background"` for a variable that is measured but answers no question) |
| `methods` | `name`, `variable_ids` |
| `analyses` | `name`, `variable_ids`, `method_ids` |
| `findings` | `text`, `question_ids` and/or `hypothesis_ids`, `analysis_id` |

`method_id` and `analysis_id` take one id or a list of ids, for example `"analysis_id": ["descriptive", "chisq"]` for a hypothesis reported as a cross-tab and a χ² test. A question's variables must each be declared by at least one of its methods and one of its analyses, and each analysis must be linked to one of its methods. A list field that is left out counts as empty. Anything else (a number, `true`, an object) is an input error that names the record and the field.

**Hypotheses** go in `hypotheses`, not `questions`. A hypothesis does not need an objective; it may name one with `objective_ids`. A finding links back to a hypothesis through `hypothesis_ids` (or `question_ids`).

**Socio-demographic variables** reported in a descriptive table are in use as long as an analysis declares them; they are not orphans. Mark a variable `"role": "background"` when it is only measured (for sampling, say). A variable that is measured by a method but used by no question, hypothesis or analysis is reported as `ORPHAN_VARIABLE`.

**Proposals.** Run `methodmatch check proposal.json --stage proposal` for Chapters One to Three: findings are not expected yet, so `findings` may be left out and a question with no findings is not broken.

**Variable types and tests.** Give a variable `"type"` (`categorical`, `binary`, `ordinal` or `continuous`) and an analysis `"test"` (`chi_square`, `t_test`, `anova`, `correlation` or `logistic_regression`) and MethodMatch reports `TEST_MISMATCH` when the test cannot be run on those types: χ² on a continuous score, a t-test without a continuous outcome and a two-group variable, ANOVA without a continuous outcome and a grouping variable, correlation on a categorical variable, logistic regression without a binary outcome. An analysis is judged only when it names a test and all its variables have a type; other test names are not judged.

**Questionnaire coverage.** Add an optional `instrument` list of questionnaire sections, each with `id`, `name` and `variable_ids`. Each objective whose questions' variables no section measures is reported as `UNMEASURED_OBJECTIVE`, and a section naming an unknown variable as `UNKNOWN_VARIABLE`.

**Design rules.** `--design-rules` adds `DESIGN_RULE` findings when the number of objectives differs from the number of research questions, when an objective does not have exactly one research question, when a research question under an objective has more than one variable, when a hypothesis has fewer than two variables, and when a hypothesis covers the same variables as a research question.

**Start from the thesis.** `methodmatch skeleton thesis.docx -o study.json` reads the numbered items under the headings containing "Objectives", "Research Questions" and "Hypotheses" and writes a study file with `O1…`, `RQ1…`, `H01…` and their text, linking objectives to questions one to one when the counts match. The `.docx` is only read and is never overwritten. Fill in the variables, methods, analyses and findings, then run `check`.

A small complete example:

```json
{
  "objectives": [{"id": "O1", "text": "To assess knowledge of ANC", "question_ids": ["RQ1"]}],
  "questions": [{"id": "RQ1", "variable_ids": ["knowledge"], "method_id": "survey",
                 "analysis_id": "descriptive", "finding_ids": ["F1"]}],
  "hypotheses": [{"id": "H01", "variable_ids": ["education", "knowledge"], "method_id": "survey",
                  "analysis_id": ["descriptive", "chisq"], "finding_ids": ["F2"]}],
  "variables": [{"id": "knowledge"}, {"id": "education"}, {"id": "age"}],
  "methods": [{"id": "survey", "variable_ids": ["knowledge", "education", "age"]}],
  "analyses": [
    {"id": "descriptive", "variable_ids": ["knowledge", "education", "age"], "method_ids": ["survey"]},
    {"id": "chisq", "variable_ids": ["education", "knowledge"], "method_ids": ["survey"]}
  ],
  "findings": [
    {"id": "F1", "question_ids": ["RQ1"], "analysis_id": "descriptive"},
    {"id": "F2", "hypothesis_ids": ["H01"], "analysis_id": "chisq"}
  ]
}
```

Per question and hypothesis you get `LINKS_COMPLETE` or `BROKEN_ALIGNMENT` with the objective, variables, method, analysis and findings that were found, and lists of what is `missing` and what is inconsistent:

- the question has no objective (hypotheses need none), variables, method, analysis or findings;
- the method or analysis does not declare all of the question's variables;
- the analysis is not linked to the question's method;
- a finding does not link back to the question and the analysis;
- an id points at something that does not exist.

Each inconsistency is listed twice: as a sentence in `issues`, and as an entry in `problems` that names the records involved, so a script can tell which variable, method, analysis or finding to look at:

| `problem` | Keys naming the records |
| --- | --- |
| `unknown_variable`, `unknown_method`, `unknown_analysis`, `unknown_finding`, `unknown_objective` | `variable`, `method`, `analysis`, `finding` or `objective` (the id that does not exist) |
| `method_lacks_variables` | `method` (or `methods` when the question lists several), `variables` (the question's variables none of them declares) |
| `analysis_lacks_variables` | `analysis` (or `analyses`), `variables` |
| `analysis_not_linked_to_method` | `analysis`, `method` (or `methods`) |
| `finding_not_linked_back` | `finding`; `question_analysis`, `finding_analysis` and `links_question` say why |

`question_analysis` is the analysis the question names. It is context, not the faulty record, so it is not under the key `analysis`.

Across the whole study you also get `UNKNOWN_QUESTION`, `UNKNOWN_VARIABLE`, `UNKNOWN_METHOD`, and `ORPHAN_OBJECTIVE`, `ORPHAN_VARIABLE`, `ORPHAN_METHOD`, `ORPHAN_ANALYSIS`, `ORPHAN_FINDING` for things nothing links to.

The HTML report has a row per finding with the item (question, hypothesis or record id) and the details: what is missing and each inconsistency.

All commands take `-o report.json`, `--html report.html` and `--strict`. Exit codes: 0 completed, 1 `--strict` and any finding other than `LINKS_COMPLETE`, 2 unusable input, 3 `--min-coverage` was not met.

**Coverage.** The report has a `coverage` object and a line on stderr, for example `coverage: decided 12 of 12 questions` ("questions and hypotheses" when there are hypotheses). A question or hypothesis is decided when all its links can be followed. It is undecided when it points at a method, analysis, variable, finding or objective that does not exist (`links to unknown records`) or names neither a method nor an analysis (`no method or analysis declared`), so `--min-coverage` now fails on a study file with dangling links. The `notes` say that suitability of the design, sample and analysis is not assessed. With no questions there are no items, `NEEDS_REVIEW` is reported, and `--min-coverage PCT` exits 3.

## Limits

`LINKS_COMPLETE` means the structure is complete. It says nothing about whether the sample, measures, design, causal claims or statistical assumptions are appropriate. A research reviewer has to judge those. The links are only as good as what you declared.

## Develop

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && pytest -q
```

MIT licence.


## Research paper

This tool was evaluated, with and without each tool, in an open preprint: Oluwawalemi, O. J. (2026). Do Verification Tools Improve on an AI Reader? A With-and-Without Evaluation of Fifteen Open-Source Tools for AI-Assisted Research. Zenodo. https://doi.org/10.5281/zenodo.23404947

The test corpora, truth labels, verdicts and scripts are in the same Zenodo record. Independent replication and testing are welcome. Please open an issue to share results.
