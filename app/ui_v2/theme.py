# Author: Banh Vinh (@apacheservices68)
"""12212026 Dark theme of the v2 interface, as one Qt style sheet. Only v2 windows use it."""

# 12212026 Colours of the mockup (docs/UI-V2.md); text on panels has a contrast of at least 4.5:1
COLORS = {
    "bg": "#101114",
    "bar": "#16181b",
    "panel": "#1b1d21",
    "panel_alt": "#1f2227",
    "field": "#121316",
    "border": "#2b2e34",
    "border_field": "#32363d",
    "button": "#262a30",
    "button_border": "#363b43",
    "button_hover": "#2e333a",
    "text": "#e6e8eb",
    "muted": "#a3aab5",
    "dim": "#8b929d",
    "accent": "#2f81f7",
    "accent_hover": "#4793ff",
    "selection": "#1f3a63",
    "danger": "#ff4d4f",
    "ok": "#56d364",
    "warn": "#ffb020",
}

FONT_FAMILY = '"Inter", "Segoe UI", "Ubuntu", "Helvetica Neue", "DejaVu Sans", sans-serif'
MONO_FAMILY = '"JetBrains Mono", "Consolas", "DejaVu Sans Mono", monospace'


def stylesheet() -> str:
    c = COLORS
    return f"""
QWidget {{ background: {c['bg']}; color: {c['text']}; font-family: {FONT_FAMILY}; font-size: 12px; }}
QMainWindow, QDialog {{ background: {c['bg']}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: #0d0e10; color: {c['text']}; border: 1px solid {c['button_border']}; padding: 4px 6px; }}

QMenuBar {{ background: {c['bar']}; border-bottom: 1px solid {c['border']}; padding: 2px 6px; }}
QMenuBar::item {{ background: transparent; padding: 4px 10px; border-radius: 4px; }}
QMenuBar::item:selected {{ background: {c['button_hover']}; }}
QMenu {{ background: {c['panel']}; border: 1px solid {c['button_border']}; padding: 4px; }}
QMenu::item {{ padding: 5px 24px 5px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {c['selection']}; }}
QMenu::item:disabled {{ color: {c['dim']}; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 6px; }}

QGroupBox {{ background: {c['panel']}; border: 1px solid {c['border']}; border-radius: 6px; margin-top: 18px; padding-top: 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {c['muted']};
    font-weight: 600; }}
QFrame#panel QGroupBox {{ border: none; margin-top: 0; padding-top: 0; background: transparent; }}
QFrame#panel QGroupBox::title {{ height: 0; width: 0; padding: 0; margin: 0; }}
QFrame#panel {{ background: {c['panel']}; border: 1px solid {c['border']}; border-radius: 6px; }}
QLabel#panelTitle {{ color: {c['muted']}; font-weight: 600; font-size: 11px; padding: 0 12px; }}
QLabel#muted {{ color: {c['muted']}; font-size: 11px; }}
QLabel#mono {{ font-family: {MONO_FAMILY}; }}

QPushButton {{ background: {c['button']}; border: 1px solid {c['button_border']}; border-radius: 5px;
    padding: 5px 10px; min-height: 18px; }}
QPushButton:hover {{ background: {c['button_hover']}; }}
QPushButton:pressed {{ background: {c['selection']}; }}
QPushButton:disabled {{ color: {c['dim']}; background: {c['panel']}; }}
QPushButton:checked {{ background: {c['selection']}; border-color: {c['accent']}; }}
QPushButton[accent="true"] {{ background: {c['accent']}; border-color: {c['accent']}; color: white; font-weight: 600; }}
QPushButton[accent="true"]:hover {{ background: {c['accent_hover']}; }}
QPushButton[accent="true"]:disabled {{ background: {c['selection']}; border-color: {c['selection']}; color: {c['muted']}; }}
QPushButton[flat="true"] {{ background: transparent; border-color: transparent; }}

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {c['field']};
    border: 1px solid {c['border_field']}; border-radius: 5px; padding: 3px 7px; selection-background-color: {c['accent']}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {c['dim']}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['button_border']};
    selection-background-color: {c['selection']}; outline: 0; }}
QTextEdit#log {{ font-family: {MONO_FAMILY}; font-size: 11px; color: #c3c9d1; background: #0d0e10; }}

QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 14px; height: 14px; border: 1px solid {c['button_border']};
    background: {c['field']}; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {c['dim']}; }}

QSlider::groove:horizontal {{ height: 4px; background: {c['button_border']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; background: white; }}

QTableWidget, QListWidget, QTreeWidget {{ background: {c['field']}; border: 1px solid {c['border']}; border-radius: 5px;
    gridline-color: {c['border']}; alternate-background-color: {c['panel']}; outline: 0; }}
QTableWidget {{ font-size: 11px; }}
QTableWidget::item {{ padding: 0 4px; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {c['selection']}; color: {c['text']}; }}
QHeaderView::section {{ background: #16181b; color: {c['dim']}; border: none; border-bottom: 1px solid {c['border']};
    padding: 4px 8px; font-weight: 500; }}

QProgressBar {{ background: {c['field']}; border: 1px solid {c['border_field']}; border-radius: 4px; text-align: center; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['button_border']}; border-radius: 5px; min-height: 24px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {c['button_border']}; border-radius: 5px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QStatusBar {{ background: #0d0e10; border-top: 1px solid {c['border']}; color: {c['muted']}; font-size: 11px; }}
QStatusBar::item {{ border: none; }}
QSplitter::handle {{ background: {c['bg']}; }}
"""
