# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""The bounds a tool call's counts and timeouts are held to."""

from dataclasses import dataclass

from mcp.server.mcpserver.exceptions import ToolError


@dataclass(frozen=True)
class Limit:
    """
    A per-call argument's default and the range a caller may ask within.
    Counts are whole by their tool's input schema.
    """

    name: str
    default: float
    minimum: float
    maximum: float

    def apply(self, asked: float | None) -> tuple[float, bool]:
        """
        The value to use for ``asked``, and whether it was held to the maximum.
        Raises ``ToolError`` below the minimum.
        """
        if asked is None:
            return self.default, False
        if asked < self.minimum:
            raise ToolError(f"{self.name} must be at least {self.minimum}, got {asked}.")
        return min(asked, self.maximum), asked > self.maximum


ROWS = Limit("limit", default=200, minimum=1, maximum=1000)
HISTORY = Limit("last", default=32, minimum=1, maximum=256)
WAIT_S = Limit("timeout_s", default=10.0, minimum=0.0, maximum=60.0)
STEP = Limit("frames", default=1, minimum=1, maximum=256)
PERIOD_S = Limit("period_s", default=0.1, minimum=0.0, maximum=10.0)
USAGE_WINDOW = Limit("usage_window", default=1, minimum=1, maximum=64)
