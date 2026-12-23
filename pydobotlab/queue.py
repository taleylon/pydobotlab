"""Firmware-queue helpers.

The Dobot Magician has an on-board command queue. Most "set" commands accept
an ``isQueued`` flag in the control byte: when set, the firmware enqueues the
command and returns its position in the queue (a uint64 index) instead of
acting immediately. A separate set of control commands starts/stops/clears
the execution of that queue.

This module exposes that mechanism as a Python context manager:

    with dobot.batch():
        for x, y in path:
            dobot.ptp(PTPMode.MOVL_XYZ, x, y, 0, 0)

Inside the ``with`` block, queue execution is paused and commands are only
queued. On exit, the arm runs them and the block waits until they finish.
If the block raises, the queued commands are discarded instead.

A block can have more commands than the arm's queue holds. Those that do not
fit wait in Python, and are sent while the arm runs the ones before them, only
as many at a time as the queue has free slots.
"""

from __future__ import annotations

import threading
from collections import deque
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .device import Dobot


class BatchState:
    """Per-Dobot state for nested batches.

    A counter rather than a boolean so that nested ``with dobot.batch():``
    blocks DTRT - only the outermost block actually pauses/resumes the queue.

    The queue does not run inside a batch, so its free space only shrinks:
    ``free_slots`` is read from the arm at the first queued command of the
    outermost block and counted down. ``waiting`` holds the commands that did
    not fit, as ``(command_id, params)``. ``sent`` counts the commands sent and
    ``last_index`` is the queue index of the last one.
    """

    __slots__ = ("depth", "free_slots", "last_index", "lock", "sent", "waiting")

    def __init__(self) -> None:
        self.depth = 0
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        """Forget the commands of the previous batch."""
        self.free_slots: int | None = None
        self.waiting: deque[tuple[int, bytes]] = deque()
        self.sent = 0
        self.last_index = -1


@contextmanager
def batch_context(dobot: Dobot):
    """Implementation of ``Dobot.batch()`` - see :class:`pydobotlab.Dobot`.

    Paused → enqueue commands → resumed and waited for. The outer block also
    clears the queue on entry, so callers never inherit leftover state from a
    previous run.
    """
    state = dobot._batch_state  # noqa: SLF001 (intentional internal access)
    with state.lock:
        if state.depth == 0:
            dobot.stop_queue()
            dobot.clear_queue()
            state.reset()
        state.depth += 1
    try:
        yield dobot
    except BaseException:
        with state.lock:
            state.depth -= 1
            is_outermost = state.depth == 0
        if is_outermost:
            dobot.clear_queue()
            dobot.start_queue()
        raise
    with state.lock:
        state.depth -= 1
        is_outermost = state.depth == 0
    if is_outermost:
        dobot.start_queue()
        dobot._send_waiting_commands()  # noqa: SLF001
        dobot.wait_idle()
