"""Tests for the December 2026 review: hypotheses, lists of methods and analyses, background
variables, proposal stage, the HTML table, design rules and the .docx skeleton reader."""

from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from methodmatch.align import methodmatch
from methodmatch.cli import main
from methodmatch.core import InputError
from methodmatch.runner import render_html

# A realistic LCU-style study: two univariate objectives answered by research questions,
# one hypothesis tested with chi-square, and age reported in the socio-demographic table.
STUDY: dict[str, Any] = {
    "objectives": [
        {"id": "O1", "text": "To assess knowledge of ANC", "question_ids": ["RQ1"]},
        {"id": "O2", "text": "To determine ANC utilisation", "question_ids": ["RQ2"]},
    ],
    "questions": [
        {
            "id": "RQ1",
            "variable_ids": ["knowledge"],
            "method_id": "survey",
            "analysis_id": "descriptive",
            "finding_ids": ["F1"],
        },
        {
            "id": "RQ2",
            "variable_ids": ["utilisation"],
            "method_id": "survey",
            "analysis_id": "descriptive",
            "finding_ids": ["F2"],
        },
    ],
    "hypotheses": [
        {
            "id": "H01",
            "text": "There is no significant association between education and ANC utilisation",
            "variable_ids": ["education", "utilisation"],
            "method_id": "survey",
            "analysis_id": ["descriptive", "chisq"],
            "finding_ids": ["F3"],
        }
    ],
    "variables": [
        {"id": "knowledge"},
        {"id": "utilisation"},
        {"id": "education"},
        {"id": "age"},
    ],
    "methods": [{"id": "survey", "variable_ids": ["knowledge", "utilisation", "education", "age"]}],
    "analyses": [
        {
            "id": "descriptive",
            "variable_ids": ["knowledge", "utilisation", "education", "age"],
            "method_ids": ["survey"],
        },
        {"id": "chisq", "variable_ids": ["education", "utilisation"], "method_ids": ["survey"]},
    ],
    "findings": [
        {"id": "F1", "question_ids": ["RQ1"], "analysis_id": "descriptive"},
        {"id": "F2", "question_ids": ["RQ2"], "analysis_id": "descriptive"},
        {"id": "F3", "hypothesis_ids": ["H01"], "analysis_id": "chisq"},
    ],
}


def study(**changes: Any) -> dict[str, Any]:
    data = copy.deepcopy(STUDY)
    data.update(changes)
    return data


def statuses(data: dict[str, Any], **kwargs: Any) -> list[str]:
    return [f["status"] for f in methodmatch(data, **kwargs)["findings"]]


# Bug 1: a list for analysis_id or method_id crashed with "unhashable type: 'list'".
def test_list_of_analyses_is_accepted() -> None:
    assert statuses(STUDY) == ["LINKS_COMPLETE"] * 3


def test_list_of_methods_is_accepted_on_a_question() -> None:
    data = study()
    data["methods"].append({"id": "fgd", "variable_ids": ["knowledge"]})
    data["analyses"][0]["method_ids"].append("fgd")
    data["questions"][0]["method_id"] = ["survey", "fgd"]
    assert statuses(data) == ["LINKS_COMPLETE"] * 3


def test_variables_may_be_covered_by_any_of_the_listed_analyses() -> None:
    data = study()
    data["questions"][0]["analysis_id"] = ["descriptive", "chisq"]  # chisq lacks knowledge
    data["findings"][0]["analysis_id"] = "descriptive"
    assert statuses(data)[0] == "LINKS_COMPLETE"


def test_unknown_analysis_in_a_list_is_named() -> None:
    data = study()
    data["hypotheses"][0]["analysis_id"] = ["chisq", "logit"]
    evidence = methodmatch(data)["findings"][2]["evidence"]
    assert {"problem": "unknown_analysis", "analysis": "logit"} in evidence["problems"]


# Bug 2: a non-string method_id was read as "missing method" instead of an input error.
@pytest.mark.parametrize("bad", [1, True, {"id": "survey"}, [1], ["survey", ""]])
def test_non_string_method_id_is_an_input_error_naming_the_record(bad: Any) -> None:
    data = study()
    data["hypotheses"][0]["method_id"] = bad
    with pytest.raises(InputError, match=r"H01.*method_id"):
        methodmatch(data)


def test_non_string_analysis_id_on_a_question_names_the_question() -> None:
    data = study()
    data["questions"][1]["analysis_id"] = 7
    with pytest.raises(InputError, match=r"RQ2.*analysis_id"):
        methodmatch(data)


def test_cli_reports_bad_method_id_without_a_python_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = study()
    data["hypotheses"][0]["method_id"] = 1
    src = tmp_path / "study.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    assert main(["check", str(src), "-o", str(tmp_path / "r.json")]) == 2
    err = capsys.readouterr().err
    assert "H01" in err and "method_id" in err and "unhashable" not in err


# Bug 3: hypotheses were forced to hang off an objective.
def test_hypothesis_needs_no_objective() -> None:
    evidence = methodmatch(STUDY)["findings"][2]["evidence"]
    assert evidence["hypothesis_id"] == "H01" and evidence["missing"] == []


def test_hypothesis_may_name_its_objective() -> None:
    data = study()
    data["hypotheses"][0]["objective_ids"] = ["O2"]
    evidence = methodmatch(data)["findings"][2]["evidence"]
    assert evidence["objective_ids"] == ["O2"] and evidence["issues"] == []


def test_hypothesis_naming_an_unknown_objective_is_flagged() -> None:
    data = study()
    data["hypotheses"][0]["objective_ids"] = ["O9"]
    evidence = methodmatch(data)["findings"][2]["evidence"]
    assert {"problem": "unknown_objective", "objective": "O9"} in evidence["problems"]


def test_finding_may_link_to_a_hypothesis_through_question_ids_too() -> None:
    data = study()
    data["findings"][2] = {"id": "F3", "question_ids": ["H01"], "analysis_id": "chisq"}
    assert statuses(data) == ["LINKS_COMPLETE"] * 3


def test_question_and_hypothesis_ids_must_not_clash() -> None:
    data = study()
    data["hypotheses"][0]["id"] = "RQ1"
    with pytest.raises(InputError, match="RQ1"):
        methodmatch(data)


def test_strict_passes_on_a_correct_lcu_study(tmp_path: Path) -> None:
    src = tmp_path / "study.json"
    src.write_text(json.dumps(STUDY), encoding="utf-8")
    assert main(["check", str(src), "--strict", "-o", str(tmp_path / "r.json")]) == 0


def test_coverage_counts_hypotheses() -> None:
    block = methodmatch(STUDY)["coverage"]
    assert (block["unit"], block["items"], block["decided"]) == ("questions and hypotheses", 3, 3)


# Bug 4: demographic variables were always orphans.
def test_variable_used_only_by_an_analysis_is_not_an_orphan() -> None:
    assert "ORPHAN_VARIABLE" not in statuses(STUDY)


def test_background_variable_is_not_an_orphan() -> None:
    data = study()
    data["variables"].append({"id": "ward", "role": "background"})
    data["methods"][0]["variable_ids"].append("ward")  # used for sampling only
    assert "ORPHAN_VARIABLE" not in statuses(data)


def test_variable_measured_but_never_analysed_is_still_an_orphan() -> None:
    data = study()
    data["variables"].append({"id": "parity"})
    data["methods"][0]["variable_ids"].append("parity")
    orphans = [f for f in methodmatch(data)["findings"] if f["status"] == "ORPHAN_VARIABLE"]
    assert [f["evidence"]["record"] for f in orphans] == ["parity"]


# Bug 5: the HTML table did not say which question was broken or what was missing.
def test_html_names_the_item_and_what_is_missing() -> None:
    data = study()
    data["questions"][1]["finding_ids"] = []
    data["findings"] = [f for f in data["findings"] if f["id"] != "F2"]
    page = render_html(methodmatch(data))
    assert "<th>Item</th>" in page and "<th>Details</th>" in page
    row = next(r for r in page.split("<tr>") if "RQ2" in r and "BROKEN_ALIGNMENT" in r)
    assert "missing: findings" in row


def test_html_escapes_details() -> None:
    data = study()
    data["questions"][0]["variable_ids"] = ["knowledge", "<b>x</b>"]
    page = render_html(methodmatch(data))
    assert "<b>x</b>" not in page and "&lt;b&gt;x&lt;/b&gt;" in page


# Real-use failure: proposals (Chapters 1-3) have no findings yet.
def test_proposal_stage_needs_no_findings() -> None:
    data = study()
    del data["findings"]
    for item in (*data["questions"], *data["hypotheses"]):
        item.pop("finding_ids")
    assert statuses(data, stage="proposal") == ["LINKS_COMPLETE"] * 3


def test_proposal_stage_accepts_an_empty_findings_list(tmp_path: Path) -> None:
    data = study(findings=[])
    for item in (*data["questions"], *data["hypotheses"]):
        item["finding_ids"] = []
    src = tmp_path / "proposal.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "r.json"
    assert main(["check", str(src), "--strict", "-o", str(out)]) == 1
    assert main(["check", str(src), "--stage", "proposal", "--strict", "-o", str(out)]) == 0


def test_thesis_stage_still_requires_findings() -> None:
    data = study()
    del data["findings"]
    with pytest.raises(InputError, match="findings"):
        methodmatch(data)


def test_unknown_stage_is_rejected() -> None:
    with pytest.raises(InputError):
        methodmatch(STUDY, stage="draft")


# Optional design rules (objectives 1:1 with questions, univariate objectives,
# bivariate hypotheses that do not restate a research question).
def test_design_rules_pass_on_a_correct_study() -> None:
    assert "DESIGN_RULE" not in statuses(STUDY, design_rules=True)


def test_design_rules_are_off_by_default() -> None:
    data = study()
    data["hypotheses"][0]["variable_ids"] = ["education"]
    assert "DESIGN_RULE" not in statuses(data)


def test_design_rules_flag_a_univariate_hypothesis_and_a_restated_question() -> None:
    data = study()
    data["hypotheses"][0]["variable_ids"] = ["utilisation"]
    rules = {
        f["evidence"]["rule"]
        for f in methodmatch(data, design_rules=True)["findings"]
        if f["status"] == "DESIGN_RULE"
    }
    assert rules == {"hypothesis_not_bivariate", "hypothesis_repeats_question"}


def test_design_rules_flag_objective_question_mismatch() -> None:
    data = study()
    data["objectives"].append({"id": "O3", "question_ids": []})
    data["objectives"][0]["question_ids"] = ["RQ1", "RQ2"]
    found = [
        f["evidence"]
        for f in methodmatch(data, design_rules=True)["findings"]
        if f["status"] == "DESIGN_RULE"
    ]
    rules = {(e["rule"], e.get("objective")) for e in found}
    assert ("objective_count_differs", None) in rules
    assert ("objective_question_count", "O1") in rules
    assert ("objective_question_count", "O3") in rules


def test_design_rules_flag_a_multivariate_objective_question() -> None:
    data = study()
    data["questions"][0]["variable_ids"] = ["knowledge", "education"]
    found = [
        f["evidence"]
        for f in methodmatch(data, design_rules=True)["findings"]
        if f["status"] == "DESIGN_RULE"
    ]
    assert {"rule": "question_not_univariate", "question": "RQ1"} in [
        {k: e[k] for k in ("rule", "question")} for e in found if "question" in e
    ]


# Missing feature: build the study skeleton from Chapter One of a .docx.
def _docx(path: Path, paragraphs: list[tuple[str, str, bool]]) -> Path:
    """Write a minimal .docx: (style, text, numbered) per paragraph."""
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body = ""
    for style, text, numbered in paragraphs:
        ppr = f'<w:pStyle w:val="{style}"/>' if style else ""
        if numbered:
            ppr += '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr>'
        body += f"<w:p><w:pPr>{ppr}</w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>"
    xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document {ns}><w:body>{body}</w:body></w:document>'
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return path


CHAPTER_ONE = [
    ("TOC1", "1.4 Objectives of the Study", False),
    ("TOC1", "1.5 Research Questions", False),
    ("Heading2", "1.4 Objectives of the Study", False),
    ("", "The general objective is to assess ANC. The specific objectives are to:", False),
    ("ListParagraph", "assess knowledge of ANC;", True),
    ("", "ii. determine ANC utilisation.", False),
    ("Heading2", "1.5 Research Questions", False),
    ("", "1. What is the level of knowledge of ANC?", False),
    ("", "2. What is the level of ANC utilisation?", False),
    ("Heading2", "1.6 Research Hypotheses", False),
    ("", "H01: There is no significant association between education and utilisation.", False),
    ("Heading2", "1.7 Significance of the Study", False),
    ("", "1. This study will help nurses.", False),
]


def test_skeleton_reads_objectives_questions_and_hypotheses(tmp_path: Path) -> None:
    from methodmatch.docx import skeleton

    data = skeleton(_docx(tmp_path / "thesis.docx", CHAPTER_ONE))
    assert [o["text"] for o in data["objectives"]] == [
        "assess knowledge of ANC;",
        "determine ANC utilisation.",
    ]
    assert [q["text"] for q in data["questions"]] == [
        "What is the level of knowledge of ANC?",
        "What is the level of ANC utilisation?",
    ]
    assert [h["text"] for h in data["hypotheses"]] == [
        "There is no significant association between education and utilisation."
    ]
    assert [o["question_ids"] for o in data["objectives"]] == [["RQ1"], ["RQ2"]]
    assert [h["id"] for h in data["hypotheses"]] == ["H01"]


def test_skeleton_cli_writes_a_study_file_that_checks(tmp_path: Path) -> None:
    doc = _docx(tmp_path / "thesis.docx", CHAPTER_ONE)
    out = tmp_path / "study.json"
    assert main(["skeleton", str(doc), "-o", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    report = methodmatch(data, stage="proposal")
    assert {f["status"] for f in report["findings"]} == {"BROKEN_ALIGNMENT"}  # links to fill in
    assert main(["skeleton", str(doc), "-o", str(doc)]) == 2  # never overwrites the thesis


def test_skeleton_rejects_a_file_that_is_not_a_docx(tmp_path: Path) -> None:
    bad = tmp_path / "thesis.docx"
    bad.write_text("not a zip", encoding="utf-8")
    assert main(["skeleton", str(bad), "-o", str(tmp_path / "s.json")]) == 2


def test_skeleton_refuses_an_oversized_document(tmp_path: Path) -> None:
    from methodmatch import docx

    path = _docx(tmp_path / "thesis.docx", CHAPTER_ONE)
    with pytest.raises(InputError, match="too large"):
        docx.skeleton(path, limit=100)


# Security pass: a deeply nested input file crashed with a Python traceback.
def test_deeply_nested_input_is_an_input_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "study.json"
    src.write_text("[" * 200_000 + "]" * 200_000, encoding="utf-8")
    assert main(["check", str(src), "-o", str(tmp_path / "r.json")]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_skeleton_refuses_a_document_with_a_dtd(tmp_path: Path) -> None:
    from methodmatch import docx

    path = tmp_path / "bomb.docx"
    xml = (
        '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa">'
        '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><d>&b;</d>'
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)
    with pytest.raises(InputError, match="DTD"):
        docx.skeleton(path)


# Coverage: "decided" always equalled the number of questions, so --min-coverage could only
# fail with no questions. A question whose links point at records that do not exist, or that
# names neither a method nor an analysis, cannot have its consistency checked.
def test_coverage_leaves_out_items_whose_links_cannot_be_checked() -> None:
    data = study()
    data["questions"][0]["analysis_id"] = "regression"  # no such analysis
    del data["questions"][1]["method_id"]
    del data["questions"][1]["analysis_id"]
    block = methodmatch(data)["coverage"]
    assert (block["items"], block["decided"], block["undecided"]) == (3, 1, 2)
    assert block["reasons"] == {"no method or analysis declared": 1, "links to unknown records": 1}


def test_cli_min_coverage_fails_when_links_cannot_be_checked(tmp_path: Path) -> None:
    data = study()
    data["questions"][0]["analysis_id"] = "regression"
    src = tmp_path / "s.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    assert main(["check", str(src), "-o", str(tmp_path / "r.json"), "--min-coverage", "90"]) == 3


# Missing feature 3: variable types and a simple test/variable compatibility check.
def typed(**tests: str) -> dict[str, Any]:
    data = study()
    kinds = {
        "knowledge": "continuous",
        "utilisation": "binary",
        "education": "categorical",
        "age": "continuous",
    }
    for row in data["variables"]:
        row["type"] = kinds[row["id"]]
    for row in data["analyses"]:
        if row["id"] in tests:
            row["test"] = tests[row["id"]]
    return data


def mismatches(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [f["evidence"] for f in methodmatch(data)["findings"] if f["status"] == "TEST_MISMATCH"]


def test_chi_square_on_categorical_variables_is_fine() -> None:
    assert mismatches(typed(chisq="chi_square")) == []


def test_chi_square_on_a_raw_score_is_flagged() -> None:
    data = typed(chisq="chi_square")
    data["analyses"][1]["variable_ids"] = ["education", "knowledge"]
    found = mismatches(data)
    assert len(found) == 1 and found[0]["analysis"] == "chisq"
    assert "knowledge" in found[0]["reason"]


@pytest.mark.parametrize(
    ("test", "variables", "ok"),
    [
        ("t_test", ["knowledge", "utilisation"], True),
        ("t_test", ["education", "utilisation"], False),
        ("anova", ["knowledge", "education"], True),
        ("correlation", ["knowledge", "age"], True),
        ("correlation", ["knowledge", "education"], False),
        ("logistic_regression", ["utilisation", "education", "age"], True),
        ("logistic_regression", ["knowledge", "education"], False),
    ],
)
def test_test_compatibility(test: str, variables: list[str], ok: bool) -> None:
    data = typed(chisq=test)
    data["analyses"][1]["variable_ids"] = variables
    assert (mismatches(data) == []) is ok


def test_untyped_variables_are_not_judged() -> None:
    data = study()
    data["analyses"][1]["test"] = "chi_square"
    data["analyses"][1]["variable_ids"] = ["education", "knowledge"]
    assert mismatches(data) == []


def test_bad_variable_type_is_an_input_error() -> None:
    data = study()
    data["variables"][0]["type"] = "numeric-ish"
    with pytest.raises(InputError, match=r"variables\[knowledge\]"):
        methodmatch(data)


# Missing feature 5: the questionnaire should cover every objective.
def test_instrument_that_misses_an_objective_is_flagged() -> None:
    data = study(
        instrument=[
            {"id": "A", "name": "Socio-demographics", "variable_ids": ["age", "education"]},
            {"id": "B", "name": "Knowledge", "variable_ids": ["knowledge"]},
        ]
    )
    found = [
        f["evidence"]
        for f in methodmatch(data)["findings"]
        if f["status"] == "UNMEASURED_OBJECTIVE"
    ]
    assert found == [{"objective": "O2", "variables": ["utilisation"]}]


def test_instrument_covering_every_objective_passes(tmp_path: Path) -> None:
    data = study(
        instrument=[
            {"id": "A", "variable_ids": ["age", "education"]},
            {"id": "B", "variable_ids": ["knowledge", "utilisation"]},
        ]
    )
    src = tmp_path / "s.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    assert main(["check", str(src), "--strict", "-o", str(tmp_path / "r.json")]) == 0


def test_instrument_naming_an_unknown_variable_is_flagged() -> None:
    data = study(instrument=[{"id": "A", "variable_ids": ["knowledge", "utilisation", "iq"]}])
    found = [
        f["evidence"] for f in methodmatch(data)["findings"] if f["status"] == "UNKNOWN_VARIABLE"
    ]
    assert found == [{"section": "A", "variable": "iq"}]
