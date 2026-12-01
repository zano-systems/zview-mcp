# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from zview_mcp.limits import Limit

WAIT = Limit("timeout_s", default=10.0, minimum=0.0, maximum=60.0)


def test_a_value_left_out_takes_the_default_unclamped():
    assert WAIT.apply(None) == (10.0, False)


def test_a_value_past_the_maximum_is_held_to_it_and_flagged():
    assert WAIT.apply(600.0) == (60.0, True)
    assert WAIT.apply(60.0) == (60.0, False)


def test_a_value_below_the_minimum_is_refused_by_name():
    with pytest.raises(ToolError, match="timeout_s must be at least 0.0"):
        WAIT.apply(-1.0)
