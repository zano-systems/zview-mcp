# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""The shape of each tool's answer, published as its output schema."""

from typing import Annotated, Any, Literal

from pydantic import Field
from typing_extensions import NotRequired, TypedDict


class SessionState(TypedDict):
    """How fresh an answer is, and whether the target is still reachable."""

    is_live: Annotated[bool, Field(description="A target is read, not a recording.")]
    status: Annotated[
        Literal["idle", "polling", "lost", "ended"],
        Field(description="lost: the target stopped answering. ended: the recording ran out."),
    ]
    last_fault: Annotated[str | None, Field(description="The poll's latest fault, if any.")]
    frame_last_read_s: Annotated[
        dict[str, float | None],
        Field(
            description="Per group in the answer, seconds since its latest frame was read, "
            "null if never read. It keeps growing once the target is lost."
        ),
    ]
    selection: Annotated[str, Field(description="The pattern line in force.")]


class StatusAnswer(TypedDict):
    session: SessionState
    groups: list[str]
    missing: list[str]
    recent_faults: list[str]
    frames_read: int
    period_s: float | None
    usage_window: Annotated[
        int,
        Field(
            description="The polls runtime.cpu and runtime.cpu_normalized sum their cycles "
            "over. 1 on a recording made before zview summed them."
        ),
    ]
    detail_fields: Annotated[
        dict[str, list[str]],
        Field(description="The groups zview_detail takes, and the fields its full read fills."),
    ]
    clamped: NotRequired[dict[str, float]]


class SelectAnswer(TypedDict):
    session: SessionState
    warnings: list[str]


class RowsAnswer(TypedDict):
    session: SessionState
    group: str
    rows: list[dict[str, Any]]
    total: int
    clamped: NotRequired[dict[str, float]]


class CatalogEntry(TypedDict):
    name: Annotated[str, Field(description="The field, dotted for a nested one.")]
    type: str
    unit: Annotated[
        Literal["bytes", "percent", "ticks", "count", "address", "seconds"] | None,
        Field(description="What the number counts, or null."),
    ]
    meaning: str


class CatalogAnswer(TypedDict):
    groups: Annotated[dict[str, list[CatalogEntry]], Field(description="Each group's fields.")]


class DetailAnswer(TypedDict):
    session: SessionState
    group: str
    name: Annotated[str | None, Field(description="The row read in full, or null for none.")]


class WaitAnswer(TypedDict):
    session: SessionState
    group: str
    outcome: Annotated[
        Literal["matched", "timed_out", "lost", "ended"],
        Field(
            description="matched: rows are the ones meeting it. Otherwise rows are the named "
            "rows as last read."
        ),
    ]
    rows: list[dict[str, Any]]
    frames_seen: Annotated[
        int,
        Field(
            description="New frames checked. 0 on a timeout means no frame came in, so the "
            "condition was never looked at."
        ),
    ]
    elapsed_s: Annotated[float, Field(description="How long the wait took.")]
    clamped: NotRequired[dict[str, float]]


class StepAnswer(TypedDict):
    session: SessionState
    frames_read: Annotated[int, Field(description="The frames this step read.")]
    clamped: NotRequired[dict[str, float]]


class SymbolAnswer(TypedDict):
    session: SessionState
    name: str
    address: int
    size: Annotated[int, Field(description="Its size in bytes.")]
    type: Annotated[str, Field(description="Its type as C names it.")]
    site: Annotated[list | None, Field(description="The source path and line it is declared at.")]
    value: Annotated[
        Any,
        Field(
            description="Decoded from its type: numbers, {value, name} for an enum, an address "
            "for a pointer, objects for structs and unions, lists for arrays, text for char arrays."
        ),
    ]


class HistoryAnswer(TypedDict):
    session: SessionState
    group: str
    name: str
    samples: list[dict[str, Any]]
    clamped: NotRequired[dict[str, float]]
