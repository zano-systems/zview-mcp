# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""The target this server is the frontend of."""

import argparse
import contextlib
import re
import time

from mcp.server.mcpserver.exceptions import ToolError
from zview.api import Core, Selection, add_target_arguments, target_from_args

from zview_mcp.pump import EventPump

# zview_open's arguments, and the flags zview live takes them as.
FLAGS = {
    "elf_file": "--elf-file",
    "build_dir": "--build-dir",
    "domain": "--domain",
    "runner": "--runner",
    "runner_target": "--runner-target",
    "jlink_ip": "--jlink-ip",
    "frequency": "--frequency",
    "recording": "--input",
    "period": "--period",
    "usage_window": "--usage-window",
    "match": "--match",
}

# zview's short flags, as its messages may name them alone.
_SHORT = {
    "-e": "--elf-file",
    "-d": "--build-dir",
    "-r": "--runner",
    "-t": "--runner-target",
    "-i": "--input",
}

# A flag as zview's messages write it: long, with its short form (-r/--runner), or short alone.
_FLAG_TEXT = re.compile(r"(?:-\w/)?(--[\w-]+)|(?<![\w-])(-[edrti])\b")
_NAMES = {flag: name for name, flag in FLAGS.items()}


def _translate(message: str) -> str:
    """``message`` naming zview_open's arguments where it names zview's flags."""
    message = re.sub(r"^(live|replay): ", "", message)
    return _FLAG_TEXT.sub(
        lambda m: _NAMES.get(m.group(1) or _SHORT[m.group(2)], m.group(0)), message
    )


class _ToolParser(argparse.ArgumentParser):
    """zview's target arguments, refused as a tool error naming zview_open's arguments."""

    def error(self, message: str):
        raise ToolError(_translate(message))


class Session:
    """The core, its event pump, and what every answer says about the session."""

    def __init__(self, core: Core, stack: contextlib.ExitStack | None = None):
        self.core = core
        self.pump = EventPump(core)
        self._stack = stack

    @classmethod
    def open(cls, arguments: dict) -> "Session":
        """
        Open the target zview_open's ``arguments`` name, as zview live does, and
        poll it if it is live. A recording starts paused.
        """
        argv = [
            part
            for name, value in arguments.items()
            if value is not None
            for part in (FLAGS[name], str(value))
        ]
        parser = _ToolParser(prog="zview_open", add_help=False)
        add_target_arguments(parser)
        args = parser.parse_args(argv)
        target, selection = target_from_args(parser, args)

        stack = contextlib.ExitStack()
        try:
            core = stack.enter_context(target.open(selection))
        except Exception as e:
            stack.close()
            raise ToolError(f"Could not open the target: {_translate(str(e))}") from e
        core.usage_window = args.usage_window
        session = cls(core, stack)
        session.pump.start()
        if core.is_live:
            core.start(args.period)
        return session

    def close(self) -> None:
        """Stop taking events, stop the poll and close the connection."""
        self.pump.stop()
        if self._stack is not None:
            self._stack.close()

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
