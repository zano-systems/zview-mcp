# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

import queue
import threading
from types import SimpleNamespace

from zview.api import Frame, Notice

from zview_mcp.pump import NOTICES_KEPT, EventPump


def _pump() -> tuple[EventPump, queue.Queue]:
    events: queue.Queue = queue.Queue()
    pump = EventPump(SimpleNamespace(events=events))
    pump.start()
    return pump, events


def test_a_wait_wakes_on_the_next_frame():
    pump, events = _pump()
    woken: list[int] = []
    waiter = threading.Thread(target=lambda: woken.append(pump.wait_for_frame(0, 5.0)))
    waiter.start()

    events.put(Frame({}))
    waiter.join(timeout=5.0)
    pump.stop()

    assert woken == [1]


def test_only_the_latest_faults_are_kept():
    pump, events = _pump()
    for n in range(NOTICES_KEPT + 3):
        events.put(Notice(f"fault {n}"))
    events.put(Frame({}))
    pump.wait_for_frame(0, 5.0)
    pump.stop()

    assert list(pump.notices) == [f"fault {n}" for n in range(3, NOTICES_KEPT + 3)]
