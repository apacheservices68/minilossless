# Author: Banh Vinh (@apacheservices68)
"""12282026 A text can be turned to exactly 90 degrees, with the slider and with the number beside it."""
import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from app.ui.components.text_overlay_editor_widget import TextOverlayEditorWidget, half_turn, snapped


@pytest.fixture
def editor(app):
    widget = TextOverlayEditorWidget()
    widget.resize(420, 500)
    widget.show()
    app.processEvents()
    yield widget
    widget.close()


def test_dragging_the_slider_stops_at_the_straight_angles(editor):
    slider, seen = editor.slider_rotation, []
    slider.valueChanged.connect(seen.append)
    middle, end = QPoint(slider.width() // 2, slider.height() // 2), slider.width() - 8
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=middle)
    for x in range(middle.x(), end):
        QTest.mouseMove(slider, QPoint(x, middle.y()))
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=QPoint(end, middle.y()))
    assert {45, 90, 135} <= set(seen)
    assert seen == sorted(seen) and len(set(seen)) > 40  # the angles between them can be chosen too
    assert editor.spin_rotation.value() == slider.value()


def test_the_number_turns_the_text_too_and_tells_it_once(editor):
    told = []
    editor.properties_changed.connect(lambda: told.append(editor.get_properties()["angle"]))
    editor.spin_rotation.setValue(90)
    assert editor.slider_rotation.value() == 90 and told == [90.0]
    editor.spin_rotation.setValue(88)  # no pull when a number is typed
    assert editor.slider_rotation.value() == 88 and told == [90.0, 88.0]


def test_an_older_project_keeps_its_direction_and_nothing_is_sent(editor):
    told = []
    editor.properties_changed.connect(lambda: told.append(1))
    for angle, shown in ((270, -90), (-270, 90), (360, 0), (-180, 180), (180, 180), (15.0, 15)):
        editor.set_properties(angle=angle)
        assert editor.slider_rotation.value() == editor.spin_rotation.value() == shown == half_turn(angle)
    assert not told


def test_only_angles_near_a_straight_one_are_pulled():
    assert [snapped(angle) for angle in (86, 94, 85, 95, -88, 2, 20, 178)] == [90, 90, 85, 95, -90, 0, 20, 180]
