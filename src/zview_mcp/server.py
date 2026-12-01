# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""An MCP server that lets an agent observe a Zephyr target through zview."""

import argparse
import sys

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from zview.api import BY_KEY, Selection, add_target_arguments, target_from_args

from zview_mcp import __version__, limits
from zview_mcp import fields as row_fields
from zview_mcp.answers import HistoryAnswer, RowsAnswer, SelectAnswer, StatusAnswer
from zview_mcp.session import Session

server = MCPServer(
    "zview",
    version=__version__,
    instructions=(
        "Observes a running Zephyr target, or a zview recording of one: its threads and "
        "kernel objects as zview reads them. Start with zview_status. Every answer says "
        "how fresh it is under 'session': trust rows only while status is polling."
    ),
)

session: Session


def _kind(group: str):
    if group not in BY_KEY:
        raise ToolError(f"Unknown group {group}. Groups: {', '.join(BY_KEY)}.")
    return BY_KEY[group]


def _rows(group: str) -> list:
    """The group's latest rows the selection reads, as zview lists them."""
    kind = _kind(group)
    return [i for i in session.core.frames.latest(group, session.core.selection) if kind.listed(i)]


@server.tool()
def zview_status() -> StatusAnswer:
    """
    The session: a live target or a recording, the poll's status and last fault,
    the groups found, what the build's Kconfig leaves out, and recent faults.
    """
    core = session.core
    return session.answer(
        core.groups,
        groups=list(core.groups),
        missing=list(core.build.missing),
        recent_faults=list(session.pump.notices),
        frames_read=session.pump.frames,
        period_s=core.period,
    )


@server.tool()
def zview_select(match: str) -> SelectAnswer:
    """
    Read only the rows a pattern line matches, as zview's --match and / take it:
    GLOB for every group, GROUP:GLOB for one group in their place, !GLOB or
    GROUP:!GLOB to skip, comma separated. '*' reads every row, 'heaps:*' only the
    heaps, '*, heaps:!*' all but them. A bad line leaves the selection as it was.
    """
    warnings = session.select(match)
    return session.answer((), warnings=list(warnings))


@server.tool()
def zview_rows(
    group: str,
    match: str | None = None,
    fields: list[str] | None = None,
    limit: int | None = None,
) -> RowsAnswer:
    """
    The latest rows of one group (threads, heaps, semaphores, mutexes, msgqs,
    mem_slabs, workqs, timers) as zview reads them. 'match' narrows them with a
    pattern line without changing what is read. 'fields' keeps only those fields,
    dotted for nested ones such as runtime.cpu, and 'line' and 'glance' for
    zview's summary. Rows the selection does not read are not listed.
    """
    kind = _kind(group)
    count, clamped = limits.ROWS.apply(limit)
    narrowed = None if match is None else Selection().with_pattern_line(match)
    rows = [
        kind.to_json(info)
        for info in _rows(group)
        if narrowed is None or narrowed.reads(group, info.name)
    ]
    row_fields.check(rows, fields)
    shown = [row_fields.trim(row, fields) for row in rows[: int(count)]]
    held = {"limit": int(count)} if clamped else None
    return session.answer((group,), held, group=group, rows=shown, total=len(rows))


@server.tool()
def zview_history(
    group: str,
    name: str,
    fields: list[str] | None = None,
    last: int | None = None,
) -> HistoryAnswer:
    """
    One row's samples over its last frames, oldest first, from the frames the
    poll read. 'fields' as in zview_rows.
    """
    kind = _kind(group)
    count, clamped = limits.HISTORY.apply(last)
    row = next((info for info in _rows(group) if info.name == name), None)
    if row is None:
        raise ToolError(f"No row {name} in {group} that the selection reads.")
    samples = [kind.to_json(info) for info in session.core.frames.of(group, row.address)]
    row_fields.check(samples, fields)
    shown = [row_fields.trim(sample, fields) for sample in samples[-int(count) :]]
    held = {"last": int(count)} if clamped else None
    return session.answer((group,), held, group=group, name=name, samples=shown)


def main(argv: list[str] | None = None) -> int:
    global session
    parser = argparse.ArgumentParser(prog="zview-mcp", description=__doc__)
    add_target_arguments(parser)
    args = parser.parse_args(argv)
    target, selection = target_from_args(parser, args)

    try:
        with target.open(selection) as core:
            core.usage_window = args.usage_window
            session = Session(core)
            session.pump.start()
            # A recording starts paused, and the agent moves it.
            if core.is_live:
                core.start(args.period)
            try:
                server.run("stdio")
            finally:
                session.pump.stop()
    except Exception as e:
        print(f"zview-mcp: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
