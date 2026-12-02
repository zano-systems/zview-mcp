# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""A row trimmed to the fields asked for, dotted names reaching into nested ones."""

from mcp.server.mcpserver.exceptions import ToolError

MISSING = object()


def value_at(row: dict, field: str):
    """The value of ``field`` in ``row``, dotted for a nested one, or ``MISSING``."""
    value = row
    for key in field.split("."):
        if not isinstance(value, dict) or key not in value:
            return MISSING
        value = value[key]
    return value


def trim(row: dict, fields: list[str] | None) -> dict:
    """``row`` with only ``fields`` and its name, nested as it was. Every field without a list."""
    if fields is None:
        return row
    trimmed: dict = {"name": row["name"]}
    for field in fields:
        path = field.split(".")
        value = value_at(row, field)
        if value is MISSING:
            continue
        node = trimmed
        for key in path[:-1]:
            node = node.setdefault(key, {})
        node[path[-1]] = value
    return trimmed


def runs(chunks: list[dict]) -> list[list]:
    """
    A chunk map as ``[used, size, count]`` runs in address order: ``count``
    neighbouring chunks alike in use and size.
    """
    out: list[list] = []
    for chunk in chunks:
        if out and out[-1][0] == chunk["used"] and out[-1][1] == chunk["size"]:
            out[-1][2] += 1
        else:
            out.append([chunk["used"], chunk["size"], 1])
    return out


def check(fields: list[str] | None, names: set[str], group: str) -> None:
    """
    Raises ``ToolError`` for a field that is neither one of ``names`` nor a
    nested part holding some, as ``runtime`` holds ``runtime.cpu``.
    """
    if fields is None:
        return
    unknown = [
        field
        for field in fields
        if field not in names and not any(name.startswith(f"{field}.") for name in names)
    ]
    if unknown:
        raise ToolError(
            f"{group} rows have no field {', '.join(unknown)}. zview_catalog lists their fields."
        )
