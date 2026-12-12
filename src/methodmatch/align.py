"""Structural alignment of a study: objectives, questions, hypotheses, variables, methods,
analyses, findings.

MethodMatch checks the links you declared. A complete set of links does not mean the design,
sample, measures or analysis are appropriate; that needs a research reviewer.
"""

from __future__ import annotations

from typing import Any

from .core import InputError, coverage, finding, report, require

KINDS = ("questions", "objectives", "variables", "methods", "analyses", "findings")
STAGES = ("thesis", "proposal")
VARIABLE_TYPES = ("categorical", "binary", "ordinal", "continuous")
# Reasons a question or hypothesis could not have its links checked (coverage).
UNKNOWN_LINKS = "links to unknown records"
NO_METHOD_OR_ANALYSIS = "no method or analysis declared"


def _index(data: dict[str, Any], key: str, optional: bool = False) -> dict[str, dict[str, Any]]:
    if optional and data.get(key) is None:
        return {}
    rows = require(data, key, list)
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        ident = require(row, "id", str)
        if not ident or ident in result:
            raise InputError(f"{key}: ids must be non-empty and unique")
        result[ident] = row
    return result


def _links(row: dict[str, Any], field: str, where: str = "") -> list[str]:
    value = row.get(field, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        prefix = f"{where}: " if where else ""
        raise InputError(f"{prefix}'{field}' must be an array of ids")
    return value


def _ids(row: dict[str, Any], field: str, where: str) -> list[str]:
    """One id, or a list of ids, in `field`; absent means none."""
    value = row.get(field)
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list) and all(isinstance(v, str) and v for v in value):
        return list(value)
    raise InputError(
        f"{where}: '{field}' must be an id or a list of ids (got {type(value).__name__} {value!r})"
    )


def _named(key: str, ids: list[str]) -> dict[str, Any]:
    """`{"method": "M1"}` for one record, `{"methods": ["M1", "M2"]}` for several."""
    return {key: ids[0]} if len(ids) == 1 else {f"{key}s" if key != "analysis" else "analyses": ids}


def _label(key: str, ids: list[str]) -> str:
    plural = "analyses" if key == "analysis" else f"{key}s"
    return f"{key} {ids[0]}" if len(ids) == 1 else f"{plural} {', '.join(ids)}"


def methodmatch(
    data: dict[str, Any], stage: str = "thesis", design_rules: bool = False
) -> dict[str, Any]:
    """Check the declared links.

    stage "proposal" is for Chapters One to Three: findings are not expected yet, so the
    `findings` list may be omitted and a question without findings is not broken.
    design_rules adds the optional checks reported as DESIGN_RULE.
    """
    if stage not in STAGES:
        raise InputError(f"stage must be one of {', '.join(STAGES)}")
    proposal = stage == "proposal"
    if not proposal and data.get("findings") is None:
        raise InputError(
            "'findings' must be list (for a proposal with no findings yet, use --stage proposal)"
        )
    tables = {kind: _index(data, kind, optional=proposal and kind == "findings") for kind in KINDS}
    hypotheses = _index(data, "hypotheses", optional=True)
    questions, objectives, variables = (tables[k] for k in ("questions", "objectives", "variables"))
    methods, analyses, findings = (tables[k] for k in ("methods", "analyses", "findings"))
    for ident in hypotheses:
        if ident in questions:
            raise InputError(f"'{ident}' is used as both a question id and a hypothesis id")
    items = [("question", q, row) for q, row in questions.items()]
    items += [("hypothesis", h, row) for h, row in hypotheses.items()]
    out: list[dict[str, Any]] = []
    alignment: list[dict[str, Any]] = []
    used: dict[str, set[str]] = {k: set() for k in KINDS}
    pointed_at: set[str] = set()  # objectives named by a hypothesis or question's objective_ids
    undecided: dict[str, int] = {}

    for kind, qid, question in items:
        where = f"{'questions' if kind == 'question' else 'hypotheses'}[{qid}]"
        missing: list[str] = []
        issues: list[str] = []
        problems: list[dict[str, Any]] = []  # the same issues, naming the records involved
        var_ids = _links(question, "variable_ids", where)
        method_ids = _ids(question, "method_id", where)
        analysis_ids = _ids(question, "analysis_id", where)
        finding_ids = _links(question, "finding_ids", where)
        objective_ids = [
            o
            for o, row in objectives.items()
            if qid in _links(row, "question_ids", f"objectives[{o}]")
        ]
        for oid in _links(question, "objective_ids", where):
            if oid not in objectives:
                issues.append(f"unknown objective: {oid}")
                problems.append({"problem": "unknown_objective", "objective": oid})
            else:
                pointed_at.add(oid)
                if oid not in objective_ids:
                    objective_ids.append(oid)
        # Hypotheses test relationships; they need not hang off an objective.
        if kind == "question" and not objective_ids:
            missing.append("objective")
        if not var_ids:
            missing.append("variables")
        for vid in var_ids:
            if vid in variables:
                used["variables"].add(vid)
            else:
                issues.append(f"unknown variable: {vid}")
                problems.append({"problem": "unknown_variable", "variable": vid})

        known_methods = []
        for mid in method_ids:
            if mid in methods:
                known_methods.append(mid)
            else:
                issues.append(f"unknown method: {mid}")
                problems.append({"problem": "unknown_method", "method": mid})
        if not method_ids:
            missing.append("method")
        if known_methods:
            used["methods"].update(known_methods)
            declared = {v for m in known_methods for v in _links(methods[m], "variable_ids")}
            lacking = [v for v in var_ids if v not in declared]
            if lacking:
                issues.append(
                    f"the method does not declare all of the {kind}'s variables "
                    f"({_label('method', known_methods)}; not declared: {', '.join(lacking)})"
                )
                problems.append(
                    {
                        "problem": "method_lacks_variables",
                        **_named("method", known_methods),
                        "variables": lacking,
                    }
                )

        known_analyses = []
        for aid in analysis_ids:
            if aid in analyses:
                known_analyses.append(aid)
            else:
                issues.append(f"unknown analysis: {aid}")
                problems.append({"problem": "unknown_analysis", "analysis": aid})
        if not analysis_ids:
            missing.append("analysis")
        if known_analyses:
            used["analyses"].update(known_analyses)
            declared = {v for a in known_analyses for v in _links(analyses[a], "variable_ids")}
            lacking = [v for v in var_ids if v not in declared]
            if lacking:
                issues.append(
                    f"the analysis does not declare all of the {kind}'s variables "
                    f"({_label('analysis', known_analyses)}; not declared: {', '.join(lacking)})"
                )
                problems.append(
                    {
                        "problem": "analysis_lacks_variables",
                        **_named("analysis", known_analyses),
                        "variables": lacking,
                    }
                )
            for aid in known_analyses:
                linked_methods = _links(analyses[aid], "method_ids")
                if known_methods and not any(m in linked_methods for m in known_methods):
                    issues.append(
                        f"the analysis is not linked to the {kind}'s method "
                        f"(analysis {aid}; {_label('method', known_methods)})"
                    )
                    problems.append(
                        {
                            "problem": "analysis_not_linked_to_method",
                            "analysis": aid,
                            **_named("method", known_methods),
                        }
                    )
        if not finding_ids and not proposal:
            missing.append("findings")
        for fid in finding_ids:
            if fid not in findings:
                issues.append(f"unknown finding: {fid}")
                problems.append({"problem": "unknown_finding", "finding": fid})
                continue
            used["findings"].add(fid)
            linked = findings[fid]
            fwhere = f"findings[{fid}]"
            links_back = qid in _links(linked, "question_ids", fwhere) or qid in _links(
                linked, "hypothesis_ids", fwhere
            )
            finding_analyses = _ids(linked, "analysis_id", fwhere)
            if not links_back or not any(a in analysis_ids for a in finding_analyses):
                issues.append(f"finding {fid} does not link back to this {kind} and analysis")
                problems.append(
                    {
                        "problem": "finding_not_linked_back",
                        "finding": fid,
                        "question_analysis": question.get("analysis_id"),
                        "finding_analysis": linked.get("analysis_id"),
                        "links_question": links_back,
                    }
                )
        used["objectives"].update(objective_ids)
        if any(p["problem"].startswith("unknown_") for p in problems):
            undecided[UNKNOWN_LINKS] = undecided.get(UNKNOWN_LINKS, 0) + 1
        elif not method_ids and not analysis_ids:
            undecided[NO_METHOD_OR_ANALYSIS] = undecided.get(NO_METHOD_OR_ANALYSIS, 0) + 1
        row = {
            f"{kind}_id": qid,
            "objective_ids": objective_ids,
            "variable_ids": var_ids,
            "method_id": question.get("method_id"),
            "analysis_id": question.get("analysis_id"),
            "finding_ids": finding_ids,
        }
        alignment.append(row)
        broken = bool(missing or issues)
        out.append(
            finding(
                "BROKEN_ALIGNMENT" if broken else "LINKS_COMPLETE",
                "A declared link is missing or inconsistent."
                if broken
                else "All declared links are present and consistent. Suitability is not assessed.",
                **row,
                missing=missing,
                issues=issues,
                problems=problems,
            )
        )

    # Links that point at questions or hypotheses which do not exist.
    known_items = set(questions) | set(hypotheses)
    for label, rows, fields in (
        ("objective", objectives, ("question_ids",)),
        ("finding", findings, ("question_ids", "hypothesis_ids")),
    ):
        for ident, row in rows.items():
            for field in fields:
                for qid in _links(row, field, f"{label}s[{ident}]"):
                    if qid not in known_items:
                        out.append(
                            finding(
                                "UNKNOWN_QUESTION",
                                f"This {label} points at a question or hypothesis that does "
                                "not exist.",
                                record_type=label,
                                record_id=ident,
                                question=qid,
                            )
                        )
    # Things that nothing links to.
    for ident, row in objectives.items():
        if not _links(row, "question_ids") and ident not in pointed_at:
            out.append(
                finding(
                    "ORPHAN_OBJECTIVE", "No question addresses this objective.", objective=ident
                )
            )
    # A variable reported in an analysis (a socio-demographic table, say) is in use even when
    # no question names it; so is one marked "role": "background".
    for ident, row in variables.items():
        role = row.get("role")
        if role is not None and not isinstance(role, str):
            raise InputError(f"variables[{ident}]: 'role' must be a string")
        if role == "background" or any(
            ident in _links(a, "variable_ids") for a in analyses.values()
        ):
            used["variables"].add(ident)
    for kind, label, message in (
        ("variables", "ORPHAN_VARIABLE", "No question, hypothesis or analysis uses this variable."),
        ("methods", "ORPHAN_METHOD", "No question uses this method."),
        ("analyses", "ORPHAN_ANALYSIS", "No question uses this analysis."),
        ("findings", "ORPHAN_FINDING", "No question uses this finding."),
    ):
        for ident in tables[kind]:
            if ident not in used[kind]:
                out.append(finding(label, message, record=ident))
    # Cross-references inside methods and analyses.
    for ident, row in methods.items():
        for vid in _links(row, "variable_ids", f"methods[{ident}]"):
            if vid not in variables:
                out.append(
                    finding(
                        "UNKNOWN_VARIABLE",
                        "A method names an unknown variable.",
                        method=ident,
                        variable=vid,
                    )
                )
    for ident, row in analyses.items():
        for vid in _links(row, "variable_ids", f"analyses[{ident}]"):
            if vid not in variables:
                out.append(
                    finding(
                        "UNKNOWN_VARIABLE",
                        "An analysis names an unknown variable.",
                        analysis=ident,
                        variable=vid,
                    )
                )
        for mid in _links(row, "method_ids", f"analyses[{ident}]"):
            if mid not in methods:
                out.append(
                    finding(
                        "UNKNOWN_METHOD",
                        "An analysis names an unknown method.",
                        analysis=ident,
                        method=mid,
                    )
                )
    out.extend(_test_mismatches(variables, analyses))
    out.extend(_instrument(data, objectives, questions, variables))
    if design_rules:
        out.extend(_design_rules(objectives, questions, hypotheses))
    if not questions:
        out.append(finding("NEEDS_REVIEW", "No research questions were supplied."))
    return report(
        "MethodMatch",
        out,
        coverage=coverage(
            "questions and hypotheses" if hypotheses else "questions",
            len(items),
            len(items) - sum(undecided.values()),
            reasons=undecided,
            notes=[
                "a question or hypothesis is decided when all its links could be followed; "
                "whether the design, sample and analysis suit it is not assessed"
            ],
        ),
        alignment=alignment,
        stage=stage,
        scope="declared links only; does not assess design, sampling, measures, causality or statistics",
    )


def _variable_types(variables: dict[str, dict[str, Any]]) -> dict[str, str]:
    types = {}
    for ident, row in variables.items():
        kind = row.get("type")
        if kind is None:
            continue
        if kind not in VARIABLE_TYPES:
            raise InputError(
                f"variables[{ident}]: 'type' must be one of {', '.join(VARIABLE_TYPES)}"
            )
        types[ident] = kind
    return types


def _test_problem(test: str, kinds: list[tuple[str, str]]) -> str | None:
    """Why `test` does not suit variables of these types, or None. Unknown tests are not judged."""
    of = {k: [v for v, t in kinds if t == k] for k in VARIABLE_TYPES}
    continuous = of["continuous"]
    grouping = of["binary"] + of["categorical"]
    if test == "chi_square":
        if continuous:
            return f"chi-square needs categorical variables; {', '.join(continuous)} is continuous"
        if len(kinds) < 2:
            return "chi-square needs two categorical variables"
    elif test == "t_test":
        if not continuous or not of["binary"]:
            return "a t-test needs a continuous outcome and a two-group (binary) variable"
    elif test == "anova":
        if not continuous or not grouping:
            return "ANOVA needs a continuous outcome and a grouping variable"
    elif test == "correlation":
        if len(kinds) < 2 or grouping:
            return "correlation needs two continuous or ordinal variables" + (
                f"; {', '.join(grouping)} is categorical" if grouping else ""
            )
    elif test == "logistic_regression":
        if not of["binary"]:
            return "logistic regression needs a binary outcome"
    return None


def _test_mismatches(
    variables: dict[str, dict[str, Any]], analyses: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Analyses whose declared `test` cannot be run on their variables' declared types.

    Only judged when the analysis names a test and every one of its variables has a type."""
    types = _variable_types(variables)
    out = []
    for ident, row in analyses.items():
        test = row.get("test")
        if test is None:
            continue
        if not isinstance(test, str):
            raise InputError(f"analyses[{ident}]: 'test' must be a string")
        var_ids = [v for v in _links(row, "variable_ids") if v in variables]
        if not var_ids or any(v not in types for v in var_ids):
            continue
        reason = _test_problem(test, [(v, types[v]) for v in var_ids])
        if reason:
            out.append(
                finding(
                    "TEST_MISMATCH",
                    "The analysis's test does not suit the types of its variables.",
                    analysis=ident,
                    test=test,
                    variables={v: types[v] for v in var_ids},
                    reason=reason,
                )
            )
    return out


def _instrument(
    data: dict[str, Any],
    objectives: dict[str, dict[str, Any]],
    questions: dict[str, dict[str, Any]],
    variables: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """With an `instrument` list (questionnaire sections and the variables they measure),
    report each objective whose questions' variables no section measures."""
    sections = _index(data, "instrument", optional=True)
    if not sections:
        return []
    out = []
    measured: set[str] = set()
    for ident, row in sections.items():
        for vid in _links(row, "variable_ids", f"instrument[{ident}]"):
            if vid in variables:
                measured.add(vid)
            else:
                out.append(
                    finding(
                        "UNKNOWN_VARIABLE",
                        "A questionnaire section names an unknown variable.",
                        section=ident,
                        variable=vid,
                    )
                )
    for ident, row in objectives.items():
        needed: list[str] = []
        for qid in _links(row, "question_ids"):
            for vid in _links(questions.get(qid, {}), "variable_ids"):
                if vid in variables and vid not in measured and vid not in needed:
                    needed.append(vid)
        if needed:
            out.append(
                finding(
                    "UNMEASURED_OBJECTIVE",
                    "No questionnaire section measures this objective's variables.",
                    objective=ident,
                    variables=needed,
                )
            )
    return out


def _design_rules(
    objectives: dict[str, dict[str, Any]],
    questions: dict[str, dict[str, Any]],
    hypotheses: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Optional house rules: objectives map 1:1 to research questions and are univariate;
    hypotheses relate at least two variables and do not restate a research question."""
    out: list[dict[str, Any]] = []
    if objectives and len(objectives) != len(questions):
        out.append(
            finding(
                "DESIGN_RULE",
                "The number of objectives differs from the number of research questions.",
                rule="objective_count_differs",
                objectives=len(objectives),
                questions=len(questions),
            )
        )
    for ident, row in objectives.items():
        own = [q for q in _links(row, "question_ids") if q in questions]
        if len(own) != 1:
            out.append(
                finding(
                    "DESIGN_RULE",
                    "Each objective should have exactly one research question.",
                    rule="objective_question_count",
                    objective=ident,
                    questions=own,
                )
            )
    answered = {q for row in objectives.values() for q in _links(row, "question_ids")}
    for ident, row in questions.items():
        var_ids = _links(row, "variable_ids")
        if ident in answered and len(var_ids) > 1:
            out.append(
                finding(
                    "DESIGN_RULE",
                    "A research question under an objective should be univariate; "
                    "relationships belong in hypotheses.",
                    rule="question_not_univariate",
                    question=ident,
                    variables=var_ids,
                )
            )
    for ident, row in hypotheses.items():
        var_ids = _links(row, "variable_ids")
        if len(var_ids) < 2:
            out.append(
                finding(
                    "DESIGN_RULE",
                    "A hypothesis should relate at least two variables.",
                    rule="hypothesis_not_bivariate",
                    hypothesis=ident,
                    variables=var_ids,
                )
            )
        for qid, qrow in questions.items():
            if var_ids and set(var_ids) == set(_links(qrow, "variable_ids")):
                out.append(
                    finding(
                        "DESIGN_RULE",
                        "This hypothesis covers the same variables as a research question.",
                        rule="hypothesis_repeats_question",
                        hypothesis=ident,
                        question=qid,
                    )
                )
    return out
