"""Command line for MethodMatch."""

from __future__ import annotations

import argparse
from typing import Any

from .align import STAGES, methodmatch
from .docx import skeleton
from .runner import Command, main_wrapper, run


def _check(args: argparse.Namespace, data: Any) -> dict[str, Any]:
    return methodmatch(data, stage=args.stage, design_rules=args.design_rules)


def _skeleton(args: argparse.Namespace, data: Any) -> dict[str, Any]:
    return skeleton(args.docx)


COMMANDS = {
    "check": Command(
        _check,
        "Check the links between objectives, questions, methods and findings",
        frozenset({"LINKS_COMPLETE"}),
        options=[
            (
                ("--stage",),
                {
                    "choices": STAGES,
                    "default": "thesis",
                    "help": "proposal: Chapters One to Three, findings not expected yet",
                },
            ),
            (
                ("--design-rules",),
                {
                    "action": "store_true",
                    "help": "also check: one research question per objective, univariate "
                    "objectives, hypotheses that relate two or more variables and do not "
                    "restate a research question",
                },
            ),
        ],
    ),
    "skeleton": Command(
        _skeleton,
        "Build a study file from the objectives, research questions and hypotheses in a .docx",
        takes_input=False,
        options=[(("docx",), {"help": "thesis or proposal (.docx); it is only read"})],
        protect=("docx",),
    ),
}


def main(argv: list[str] | None = None) -> int:
    return run("methodmatch", "Check that a study's parts line up.", COMMANDS, argv)


if __name__ == "__main__":
    main_wrapper(main)
