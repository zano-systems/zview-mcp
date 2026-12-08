# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

from zview_mcp.waits import Condition

HEAP = {"name": "bench_heap", "free_bytes": 0, "runtime": {"cpu": None}}


def test_a_comparison_holds_on_its_dotted_field():
    assert Condition("bench_*", "free_bytes", "==", 0).holds(HEAP)
    assert not Condition("bench_*", "free_bytes", ">", 0).holds(HEAP)


def test_a_null_or_missing_field_never_holds_an_ordering():
    assert not Condition("*", "runtime.cpu", "<", 50).holds(HEAP)
    assert not Condition("*", "runtime.load", ">", 0).holds(HEAP)
    assert Condition("*", "runtime.cpu", "==", None).holds(HEAP)


def test_values_of_different_types_never_hold_an_ordering():
    assert not Condition("*", "free_bytes", "<", "a lot").holds(HEAP)


def test_the_glob_names_the_rows_it_covers():
    assert Condition("bench_*", "free_bytes", "==", 0).names(HEAP)
    assert not Condition("sys_*", "free_bytes", "==", 0).names(HEAP)
