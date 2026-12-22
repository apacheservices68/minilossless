# Author: Banh Vinh (@apacheservices68)
"""12222026 The earlier states of something that can be saved as plain data, for Undo and Redo. No Qt here."""
import time

MAX_STEPS = 100
MERGE_SECONDS = 1.0  # changes of the same thing this close together are one step (typing, a held arrow)


class UndoHistory:
    def __init__(self, state, clock=time.monotonic):
        self._clock = clock
        self.reset(state)

    def reset(self, state) -> None:
        """Start again from `state`: nothing to undo (another project was opened)."""
        self._current = state
        self._earlier = []
        self._undone = []
        self._last_key, self._last_time = None, 0.0

    @property
    def current(self):
        """12222026 The state the last step led to."""
        return self._current

    def record(self, state, merge_key=None) -> None:
        """The state after a change. Changes that follow each other quickly with the same `merge_key` are one step."""
        if state == self._current:
            return
        now = self._clock()
        merged = merge_key is not None and merge_key == self._last_key and now - self._last_time <= MERGE_SECONDS
        if not merged:
            self._earlier = (self._earlier + [self._current])[-MAX_STEPS:]
        self._undone = []  # a new change: what was undone cannot come back
        self._current = state
        self._last_key, self._last_time = merge_key, now

    def undo(self):
        """The state before the last step, which is now the current one; None when there is none."""
        if not self._earlier:
            return None
        self._undone.append(self._current)
        self._current = self._earlier.pop()
        self._last_key = None
        return self._current

    def redo(self):
        """The state that the last undo() left; None when there is none, or when something was changed since."""
        if not self._undone:
            return None
        self._earlier.append(self._current)
        self._current = self._undone.pop()
        self._last_key = None
        return self._current
