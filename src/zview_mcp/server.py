# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""An MCP server that lets an agent observe a Zephyr target through zview."""

import sys
import threading
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from zview.api import BY_KEY, Selection, Status, SymbolError

from zview_mcp import __version__, limits
from zview_mcp import fields as row_fields
from zview_mcp.answers import (
    CatalogAnswer,
    DetailAnswer,
    HistoryAnswer,
    RowsAnswer,
    SelectAnswer,
    StatusAnswer,
    StepAnswer,
    SymbolAnswer,
    WaitAnswer,
)
from zview_mcp.session import Session
from zview_mcp.waits import Condition, wait

server = MCPServer(
    "zview",
    version=__version__,
    instructions=(
        "Observes a running Zephyr target, or a zview recording of one: its threads and "
        "kernel objects as zview reads them. Start with zview_open. Every answer says "
        "how fresh it is under 'session': trust rows only while status is polling."
    ),
)

# The target open now, if any, and the lock an open replaces it under.
_open: Session | None = None
_opening = threading.Lock()


def _session() -> Session:
    if _open is None:
        raise ToolError(
            "No target is open: the server starts with none, and a restart closes it. "
            "Call zview_open first."
        )
    return _open


def _kind(group: str):
    if group not in BY_KEY:
        raise ToolError(f"Unknown group {group}. Groups: {', '.join(BY_KEY)}.")
    return BY_KEY[group]


def _rows(session: Session, group: str) -> list:
    """The group's latest rows the selection reads, as zview lists them."""
    kind = _kind(group)
    latest = session.core.frames.latest(group, session.core.selection)
    return [info for info in latest if kind.listed(info)]


def _catalog(group: str) -> list[dict]:
    """zview's fields for ``group``, with a chunk map as this server folds it."""
    entries = _kind(group).catalog()
    for entry in entries:
        if entry["name"] == "chunks":
            entry["type"] = "list[list] | None"
            entry["meaning"] = (
                "The chunk map in address order as [used, size, count] runs of neighbouring "
                "chunks alike, each size in bytes with its header. Null unless zview_detail "
                "reads the row in full."
            )
    return entries


def _check(group: str, fields: list[str] | None) -> None:
    row_fields.check(fields, {entry["name"] for entry in _catalog(group)}, group)


def _json(kind, info) -> dict:
    """A row as zview writes it, with a chunk map folded into runs."""
    row = kind.to_json(info)
    if row.get("chunks"):
        row["chunks"] = row_fields.runs(row["chunks"])
    return row


def _named_row(session: Session, group: str, name: str):
    """
    The latest row of ``group`` named ``name``, after the first frame of a live
    poll just started, or ``ToolError`` if the selection reads none.
    """
    core = session.core
    if core.is_live and core.is_polling and session.pump.frames == 0:
        session.pump.wait_for_frame(0, timeout=2.0)
    row = next((info for info in _rows(session, group) if info.name == name), None)
    if row is None:
        raise ToolError(f"No row {name} in {group} that the selection reads.")
    return row


def _status(session: Session) -> StatusAnswer:
    core = session.core
    return session.answer(
        core.groups,
        groups=list(core.groups),
        missing=list(core.build.missing),
        recent_faults=list(session.pump.notices),
        frames_read=session.pump.frames,
        period_s=core.period,
        usage_window=core.usage_window,
        detail_fields={key: list(fields) for key, fields in core.detail_fields.items()},
    )


@server.tool()
def zview_open(
    elf_file: str | None = None,
    build_dir: str | None = None,
    domain: str | None = None,
    runner: str | None = None,
    runner_target: str | None = None,
    jlink_ip: str | None = None,
    frequency: str | None = None,
    recording: str | None = None,
    period: float | None = None,
    usage_window: int | None = None,
    match: str | None = None,
) -> StatusAnswer:
    """
    Open a target, as zview live takes it: the ELF and the probe (runner gdb,
    jlink, nrfutil or pyocd, with its runner_target), or a build directory to
    read them from, or a zview recording to replay. A live target is polled
    every 'period' seconds (default 0.1). A recording starts paused. Opening
    again closes the target open before. Answers as zview_status.
    """
    global _open
    arguments = {
        "elf_file": elf_file,
        "build_dir": build_dir,
        "domain": domain,
        "runner": runner,
        "runner_target": runner_target,
        "jlink_ip": jlink_ip,
        "frequency": frequency,
        "recording": recording,
        "period": period,
        "usage_window": usage_window,
        "match": match,
    }
    with _opening:
        if _open is not None:
            _open.close()
            _open = None
        _open = Session.open(arguments)
        return _status(_open)


@server.tool()
def zview_catalog(group: str | None = None) -> CatalogAnswer:
    """
    Every field a row carries, per group or for one group: its type, its unit
    (bytes, percent, ticks, count, address, seconds) and what it means. Read
    the meaning before comparing numbers: runtime.cpu, for one, is a share of
    the non-idle cycles, not of all cycles. Needs no open target.
    """
    groups = list(BY_KEY) if group is None else [_kind(group).key]
    return {"groups": {key: _catalog(key) for key in groups}}


@server.tool()
def zview_status() -> StatusAnswer:
    """
    The session: a live target or a recording, the poll's status and last fault,
    the groups found, what the build's Kconfig leaves out, and recent faults.
    """
    return _status(_session())


@server.tool()
def zview_select(match: str) -> SelectAnswer:
    """
    Read only the rows a pattern line matches, as zview's --match and / take it:
    GLOB for every group, GROUP:GLOB for one group in their place, !GLOB or
    GROUP:!GLOB to skip, comma separated. '*' reads every row, 'heaps:*' only the
    heaps, '*, heaps:!*' all but them. A bad line leaves the selection as it was.
    """
    session = _session()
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
    zview's summary. Rows the selection does not read are not listed. Fields a
    full read fills, which zview_status lists, are null until zview_detail
    reads the row.
    """
    session = _session()
    kind = _kind(group)
    _check(group, fields)
    count, clamped = limits.ROWS.apply(limit)
    narrowed = None if match is None else Selection().with_pattern_line(match)
    rows = [
        _json(kind, info)
        for info in _rows(session, group)
        if narrowed is None or narrowed.reads(group, info.name)
    ]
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
    session = _session()
    kind = _kind(group)
    _check(group, fields)
    count, clamped = limits.HISTORY.apply(last)
    row = _named_row(session, group, name)
    samples = [_json(kind, info) for info in session.core.frames.of(group, row.address)]
    shown = [row_fields.trim(sample, fields) for sample in samples[-int(count) :]]
    held = {"last": int(count)} if clamped else None
    return session.answer((group,), held, group=group, name=name, samples=shown)


@server.tool()
def zview_wait(
    group: str,
    field: str,
    op: Literal["==", "!=", "<", "<=", ">", ">="],
    value: int | float | bool | str | None,
    match: str = "*",
    fields: list[str] | None = None,
    timeout_s: float | None = None,
) -> WaitAnswer:
    """
    Block until a row of 'group' whose name the 'match' glob matches has 'field'
    'op' 'value', checked on every frame the poll reads, or 'timeout_s' passes
    (default 10, at most 60). Live, it listens to the poll. On a paused recording
    it reads forward frame by frame, so it searches the capture. A null field
    never meets an ordering. 'fields' as in zview_rows.
    """
    session = _session()
    kind = _kind(group)
    _check(group, [field, *(fields or [])])
    timeout, clamped = limits.WAIT_S.apply(timeout_s)
    condition = Condition(match, field, op, value)
    outcome = wait(
        session, condition, lambda: [_json(kind, i) for i in _rows(session, group)], timeout
    )
    held = {"timeout_s": timeout} if clamped else None
    return session.answer(
        (group,),
        held,
        group=group,
        outcome=outcome.word,
        rows=[row_fields.trim(row, fields) for row in outcome.rows],
        frames_seen=outcome.frames_seen,
        elapsed_s=outcome.elapsed_s,
    )


@server.tool()
def zview_step(frames: int | None = None) -> StepAnswer:
    """
    Read the next 'frames' frames of a paused recording (default 1, at most 256),
    or fewer if it ends. Live targets poll on their own.
    """
    session = _session()
    core = session.core
    if core.is_live:
        raise ToolError("A live target polls on its own. zview_step moves a recording.")
    if core.is_polling:
        raise ToolError("The recording is playing. zview_poll(running=false) pauses it.")
    count, clamped = limits.STEP.apply(frames)
    read = 0
    while read < count and core.status is not Status.ENDED:
        core.poll()
        read += 1
    held = {"frames": int(count)} if clamped else None
    return session.answer(core.groups, held, frames_read=read)


@server.tool()
def zview_poll(
    running: bool | None = None,
    period_s: float | None = None,
    usage_window: int | None = None,
) -> StatusAnswer:
    """
    Start or stop the poll, change its period, or the polls the CPU shares are
    summed over. Live, it reads a frame every 'period_s' seconds (default the
    period it was opened with, 0 to 10). A recording plays to its end as fast
    as it can, or pauses. 'usage_window' sums runtime.cpu and
    runtime.cpu_normalized over that many polls, 1 to 64, weighted by cycles:
    wider smooths a thread that runs in bursts. Left out, each stays as it is.
    """
    session = _session()
    core = session.core
    clamped = {}
    if usage_window is not None:
        polls, was_clamped = limits.USAGE_WINDOW.apply(usage_window)
        core.usage_window = int(polls)
        if was_clamped:
            clamped["usage_window"] = polls
    if running is not None or period_s is not None:
        period, was_clamped = limits.PERIOD_S.apply(period_s)
        if was_clamped:
            clamped["period_s"] = period
        if period_s is None and core.period is not None:
            period = core.period
        if not core.is_live:
            period = 0.0
        keep_running = core.is_polling if running is None else running
        core.stop()
        if keep_running:
            core.start(period)
    status = _status(session)
    if clamped:
        status["clamped"] = clamped
    return status


def _live(session: Session, action: str) -> None:
    if not session.core.is_live:
        raise ToolError(f"A recording holds only the reads it was made with: it cannot {action}.")


@server.tool()
def zview_refresh() -> StatusAnswer:
    """
    Find the threads and kernel objects again, as the TUI's r does: zview walks
    the threads found at discovery, so a thread created since appears only after
    this. Live targets only.
    """
    session = _session()
    _live(session, "refresh")
    session.core.refresh()
    return _status(session)


@server.tool()
def zview_reattach() -> StatusAnswer:
    """
    Reload the ELF and reconnect, as the TUI's R does, after a reflash or a lost
    target. The history starts over, the poll restarts at its period, and no row
    is read in full until zview_detail asks again. Live targets only.
    """
    session = _session()
    _live(session, "reattach")
    core = session.core
    period = core.period
    core.stop()
    try:
        core.reattach()
    except Exception as e:
        raise ToolError(f"Could not reattach: {e}") from e
    if period is not None:
        core.start(period)
    return _status(session)


# The most bytes one symbol read may cover.
SYMBOL_BYTES = 4096


@server.tool()
def zview_read_symbol(name: str) -> SymbolAnswer:
    """
    Read one global variable of the firmware once, now, decoded from its DWARF
    type, beside the kernel objects zview tracks. 'name' is its symbol, or
    FILE:NAME, such as 'sensor.c:state', for one of several statics sharing a
    name. Up to 4096 bytes. Live targets only: a recording holds no such read.
    It is read on the call, not each frame, so it has no history and no wait.
    """
    session = _session()
    try:
        symbol = session.core.read_symbol(name, SYMBOL_BYTES)
    except SymbolError as e:
        raise ToolError(str(e)) from e
    return session.answer((), **symbol)


@server.tool()
def zview_detail(group: str, name: str | None = None) -> DetailAnswer:
    """
    Read one row of a group in full from the next frame on, as zview's detail
    views do, or none of the group with no name. zview_status lists the groups
    that have a full read and the fields it fills, and zview_catalog says what
    those fields mean. A full read costs one large read per frame, so one row
    at a time. A live target answers once a frame carrying it is in, so the
    rows read next already have it. A recording reads every row in full anyway.
    """
    session = _session()
    detailed = session.core.detail_fields
    if group not in detailed:
        found = ", ".join(detailed) or "none of this build's groups"
        raise ToolError(f"{group} has no full read. Groups with one: {found}.")
    address = None if name is None else _named_row(session, group, name).address

    taken = session.pump.frames
    session.core.detail(group, address)
    # The frame in flight when the detail was set reads without it.
    if session.core.is_live and session.core.is_polling:
        session.pump.wait_for_frame(taken + 1, timeout=2.0)
    return session.answer((group,), group=group, name=name)


def main() -> int:
    try:
        server.run("stdio")
    finally:
        if _open is not None:
            _open.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
