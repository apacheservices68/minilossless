# Author: Banh Vinh (@apacheservices68)
"""
12212026 A click on a time slider jumps to that point.

A plain QSlider moves one page step toward the click, so a click at 38 s while the video is at 12 s only nudges it.
This makes a left click set the handle where the mouse is and tell the page (sliderMoved), and the drag that follows
works as usual. The pages already connect sliderMoved to the player.
"""
from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QApplication, QProxyStyle, QSlider, QStyle, QStyleOptionSlider


class _AbsoluteStyle(QProxyStyle):
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_Slider_AbsoluteSetButtons:
            return int(Qt.MouseButton.LeftButton.value)
        return super().styleHint(hint, option, widget, returnData)


class _ClickSeek(QObject):
    """Emits sliderMoved for the jump, because Qt only does that while a drag is going."""

    def eventFilter(self, slider, event):
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            option = QStyleOptionSlider()
            slider.initStyleOption(option)
            groove = slider.style().subControlRect(
                QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderGroove, slider)
            handle = slider.style().subControlRect(
                QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, slider)
            span = max(1, groove.width() - handle.width())
            x = int(event.position().x()) - groove.x() - handle.width() // 2
            value = QStyle.sliderValueFromPosition(slider.minimum(), slider.maximum(), x, span)
            if slider.maximum() > slider.minimum():
                slider.setValue(value)
                slider.sliderMoved.emit(value)
        return False


def click_to_seek(slider: QSlider):
    """Make a click on this horizontal slider jump to the clicked point."""
    if getattr(slider, "_click_seek", None) is not None:
        return
    slider._click_seek = _ClickSeek(slider)
    # By name: a QProxyStyle owns (and deletes) its base style, which must not be the shared application style
    slider._absolute_style = _AbsoluteStyle(QApplication.style().objectName())
    slider.setStyle(slider._absolute_style)
    slider.installEventFilter(slider._click_seek)
