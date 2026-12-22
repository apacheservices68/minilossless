# Author: Banh Vinh (@apacheservices68)
from app.services import undo_history
from app.services.undo_history import UndoHistory


def test_steps_come_back_in_reverse_order():
    history = UndoHistory([0])
    history.record([1])
    history.record([1])  # nothing changed: no step
    history.record([2])
    assert [history.undo(), history.undo(), history.undo()] == [[1], [0], None]
    history.record([3])
    history.reset([9])
    assert history.undo() is None


def test_redo_until_something_new_is_done():
    history = UndoHistory(0)
    history.record(1)
    history.record(2)
    assert history.redo() is None
    assert [history.undo(), history.undo()] == [1, 0]
    assert [history.redo(), history.redo(), history.redo()] == [1, 2, None]
    assert history.undo() == 1
    history.record(5)
    assert history.redo() is None and history.undo() == 1


def test_quick_changes_of_one_thing_are_one_step():
    now = [0.0]
    history = UndoHistory("", clock=lambda: now[0])
    for text in ("a", "ab", "abc"):
        now[0] += 0.3
        history.record(text, "text")
    history.record("abc!", "other")
    now[0] += 5
    history.record("abc!?", "other")
    assert [history.undo(), history.undo(), history.undo()] == ["abc!", "abc", ""]


def test_the_number_of_steps_is_limited():
    history = UndoHistory(0)
    for value in range(1, 500):
        history.record(value)
    count = 0
    while history.undo() is not None:
        count += 1
    assert count == undo_history.MAX_STEPS
