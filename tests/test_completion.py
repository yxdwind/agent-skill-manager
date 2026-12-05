"""Every command must appear in every user-facing surface.

The command tree is assembled in ``src/controllers/parsers/``; the shell
completions and the usage block are hand-written copies of it.  They
drifted once - six commands were missing from the completions and five
from the usage text, so a new user typing ``skillshuttle <TAB>`` never
saw half the tool.  This test turns the next drift into a build failure
instead of a support question.
"""

import argparse
import re
from pathlib import Path

import pytest
from agent_skill_manager.controllers.cli import USAGE, _build_parser

REPO = Path(__file__).resolve().parents[1]

COMPLETION_FILES = [
    REPO / "completion" / "_askill",
    REPO / "completion" / "askill.bash",
    REPO / "completion" / "askill.fish",
]

PACKAGED_COPIES = [
    REPO / "src" / "agent_skill_manager" / "completion" / "_askill",
    REPO / "src" / "agent_skill_manager" / "completion" / "askill.bash",
    REPO / "src" / "agent_skill_manager" / "completion" / "askill.fish",
]


def _commands() -> set[str]:
    """The subcommands the parser actually registers."""
    parser = _build_parser()
    action = next(
        a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
    )
    return set(action.choices)


def _mentions(text: str, word: str) -> bool:
    """Whole-word containment - 'get' must not match 'target'."""
    return re.search(rf"\b{re.escape(word)}\b", text) is not None


@pytest.mark.parametrize("path", COMPLETION_FILES + PACKAGED_COPIES)
def test_every_command_is_in_the_completion_scripts(path):
    text = path.read_text(encoding="utf-8")
    missing = sorted(c for c in _commands() if not _mentions(text, c))
    assert not missing, f"{path.name} does not mention: {missing}"


def test_every_command_is_in_the_usage_text():
    missing = sorted(c for c in _commands() if f"skillshuttle {c}" not in USAGE)
    assert not missing, f"the usage block does not mention: {missing}"


@pytest.mark.parametrize("name", ["_askill", "askill.bash", "askill.fish"])
def test_the_packaged_copies_match_the_repo_copies(name):
    """The pip-installed copy must be the same file as the repo one."""
    root = (REPO / "completion" / name).read_bytes()
    packaged = (REPO / "src" / "agent_skill_manager" / "completion" / name).read_bytes()
    assert root == packaged, f"completion/{name} and its packaged copy differ"


def test_the_completion_scripts_have_no_escaped_newline_literals():
    """A literal ``\\n`` inside a command list breaks the whole file.

    The one legitimate occurrence is ``tr '\\n' ' '`` (newline -> space);
    everything else is a line continuation that got flattened by a bad
    edit - that is exactly how the fish command list broke once.
    """
    for path in COMPLETION_FILES + PACKAGED_COPIES:
        text = path.read_text(encoding="utf-8")
        without_tr = text.replace(r"tr '\n' ' '", "")
        assert "\\n" not in without_tr, f"{path.name} contains a literal \\n"
