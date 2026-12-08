# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""A wait for a row of a group to meet a field comparison."""

import fnmatch
import operator
import time
from collections.abc import Callable
from dataclasses import dataclass

from zview.api import Status

from zview_mcp.fields import MISSING, value_at
from zview_mcp.session import Session

OPERATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}
_ORDERING = {"<", "<=", ">", ">="}

# The longest a live wait listens before it looks at the session's status again.
_LISTEN_S = 0.5


@dataclass(frozen=True)
class Condition:
    """``field`` compared by ``op`` against ``value``, on rows named as ``match`` globs."""

    match: str
    field: str
    op: str
    value: object

    def names(self, row: dict) -> bool:
        return fnmatch.fnmatchcase(row["name"], self.match)

    def holds(self, row: dict) -> bool:
        """A null or missing field never holds an ordering, and never holds for other types."""
        actual = value_at(row, self.field)
        if actual is MISSING or (self.op in _ORDERING and None in (actual, self.value)):
            return False
        try:
            return bool(OPERATORS[self.op](actual, self.value))
        except TypeError:
            return False


@dataclass(frozen=True)
class Outcome:
    """How a wait ended, its rows, the frames it checked and the seconds it took."""

    word: str
    rows: list[dict]
    frames_seen: int
    elapsed_s: float


def wait(
    session: Session, condition: Condition, rows: Callable[[], list[dict]], timeout: float
) -> Outcome:
    """
    ``matched`` with the rows meeting it on the first frame a named row meets
    ``condition``, else ``lost``, ``ended`` or ``timed_out`` with the named rows
    as last read. A paused recording is read forward, frame by frame.
    """
    core = session.core
    started = time.monotonic()
    deadline = started + timeout
    first = seen = session.pump.frames
    driven = 0
    while True:
        named = [row for row in rows() if condition.names(row)]
        matched = [row for row in named if condition.holds(row)]
        remaining = deadline - time.monotonic()
        outcome = next(
            word
            for applies, word in (
                (bool(matched), "matched"),
                (core.status is Status.LOST, "lost"),
                (core.status is Status.ENDED, "ended"),
                (remaining <= 0, "timed_out"),
                (True, None),
            )
            if applies
        )
        if outcome is not None:
            return Outcome(
                outcome,
                matched if outcome == "matched" else named,
                driven or seen - first,
                round(time.monotonic() - started, 3),
            )
        if not core.is_live and not core.is_polling:
            core.poll()
            driven += 1
        else:
            seen = session.pump.wait_for_frame(seen, min(remaining, _LISTEN_S))
