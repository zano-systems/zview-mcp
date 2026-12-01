# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""The target this server is the frontend of."""

import time

from mcp.server.mcpserver.exceptions import ToolError
from zview.api import Core, Selection

from zview_mcp.pump import EventPump


class Session:
    """The core, its event pump, and what every answer says about the session."""

    def __init__(self, core: Core):
        self.core = core
        self.pump = EventPump(core)

    def select(self, line: str) -> tuple[str, ...]:
        """
        Read what ``line`` matches, and return a warning per pattern no row
        matches. A malformed line or an unknown group leaves the selection as it was.
        """
        try:
            selection = Selection().with_pattern_line(line)
            warnings = self.core.check(selection)
        except ValueError as e:
            raise ToolError(str(e)) from e
        self.core.select(selection)
        return warnings

    def answer(self, groups: tuple[str, ...], clamped: dict | None = None, /, **payload) -> dict:
        """
        ``payload`` under the session's state, with the age of each of ``groups``
        and the arguments held to their maximum.
        """
        now = time.time()
        ages = {}
        for group in groups:
            at = self.core.frames.latest_at(group)
            ages[group] = None if at is None else round(now - at, 3)
        session = {
            "is_live": self.core.is_live,
            "status": self.core.status.value,
            "last_fault": self.core.last_fault,
            "frame_last_read_s": ages,
            "selection": self.core.selection.pattern_line(),
        }
        held = {"clamped": clamped} if clamped else {}
        return {"session": session, **payload, **held}
