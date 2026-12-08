# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import MagicMock

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from zview.api import Selection, Status

from zview_mcp.session import Session, _translate


def _session() -> Session:
    core = MagicMock()
    core.selection = Selection()
    core.is_live = True
    core.status = Status.POLLING
    core.last_fault = None
    core.check.return_value = ()
    core.frames.latest_at.return_value = None
    return Session(core)


def test_a_line_naming_an_unknown_group_keeps_the_selection():
    session = _session()
    session.core.check.side_effect = ValueError("Unknown group thread")

    with pytest.raises(ToolError, match="Unknown group thread"):
        session.select("thread:main")

    session.core.select.assert_not_called()


def test_a_refused_open_names_zview_opens_arguments():
    with pytest.raises(ToolError) as refused:
        Session.open({"elf_file": "app.elf", "runner": "gdb"})
    assert str(refused.value) == "requires runner and runner_target, or build_dir."

    with pytest.raises(ToolError, match="^argument runner: invalid choice: 'stlink'"):
        Session.open({"elf_file": "app.elf", "runner": "stlink"})


def test_an_open_failure_names_zview_opens_arguments_where_zview_names_a_short_flag():
    message = "Flash the build you are inspecting, or point -e at the image the target runs."

    assert _translate(message).endswith("or point elf_file at the image the target runs.")


def test_a_group_never_read_has_no_age():
    answer = _session().answer(("heaps",), rows=[])

    assert answer["session"]["frame_last_read_s"] == {"heaps": None}
    assert "clamped" not in answer
