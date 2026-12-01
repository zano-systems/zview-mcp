# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from zview_mcp.fields import check, trim

ROW = {"name": "load_id", "stack_size": 1024, "runtime": {"cpu": 63.6, "is_active": True}}


def test_a_nested_field_keeps_its_place_and_the_rest_go():
    assert trim(ROW, ["runtime.cpu", "stack_size"]) == {
        "name": "load_id",
        "stack_size": 1024,
        "runtime": {"cpu": 63.6},
    }


def test_no_field_list_keeps_every_field():
    assert trim(ROW, None) == ROW


def test_a_field_no_row_has_is_refused_by_name():
    with pytest.raises(ToolError, match="runtime.load"):
        check([ROW], ["runtime.cpu", "runtime.load"])
