# Changelog

## Unreleased

- The report has a `coverage` block (questions checked), a one-line summary on stderr and in the HTML report, and a note that suitability is not assessed.
- `--min-coverage PCT`: exit 3 when fewer than PCT percent of items were decided and nothing else failed.
- `BROKEN_ALIGNMENT` findings carry `problems`: each inconsistency with the variable, method, analysis or finding it concerns. The sentences in `issues` now also name the method or analysis and the variables not declared.
- Fixed "No question uses this analyse" (now "analysis").

## 0.1.0

First release.

- Checks the declared links objective -> question -> variables / method / analysis -> findings, in both directions.
- Flags unknown references, missing links and orphaned objectives, variables, methods, analyses and findings.
