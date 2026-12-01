# Copyright (c) 2026 Paulo Santos (@wkhadgar)
#
# SPDX-License-Identifier: Apache-2.0

"""The one consumer of the core's events."""

import os
import queue
import sys
import threading
import traceback
from collections import deque

from zview.api import Core, Fatal, Frame, Notice

# Fault texts kept for the status tool, newest last.
NOTICES_KEPT = 8


class EventPump:
    """
    Takes the core's events on a thread of its own, counts the frames, and
    keeps the latest fault texts. A failure of the pump itself ends the process.
    """

    def __init__(self, core: Core):
        self._core = core
        self._frames = 0
        self._new_frame = threading.Condition()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="event-pump", daemon=True)
        self.notices: deque[str] = deque(maxlen=NOTICES_KEPT)

    @property
    def frames(self) -> int:
        """The frames taken so far."""
        with self._new_frame:
            return self._frames

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join()

    def wait_for_frame(self, after: int, timeout: float) -> int:
        """
        Block until more than ``after`` frames were taken or ``timeout`` seconds
        pass, and return the frames taken.
        """
        with self._new_frame:
            self._new_frame.wait_for(lambda: self._frames > after, timeout)
            return self._frames

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                try:
                    event = self._core.events.get(timeout=0.1)
                except queue.Empty:
                    continue
                self._take(event)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            print("zview-mcp: the event pump failed, exiting.", file=sys.stderr)
            os._exit(1)

    def _take(self, event) -> None:
        match event:
            case Frame():
                with self._new_frame:
                    self._frames += 1
                    self._new_frame.notify_all()
            case Notice(text) | Fatal(text):
                self.notices.append(text)
