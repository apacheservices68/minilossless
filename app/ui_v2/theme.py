# Author: Banh Vinh (@apacheservices68)
"""12212026 Dark theme of the v2 interface, as one Qt style sheet. Only v2 windows use it."""
import os

from app.core.constants import BASE_DIR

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

ICON_DIR = os.path.join(BASE_DIR, "assets", "icons")


def icon_url(name: str) -> str:
    """12222026 A bundled icon for a style sheet: quoted (the folder may have spaces), "/" on every system."""
    path = os.path.join(ICON_DIR, name + ".png").replace("\\", "/")
    return f'url("{path}")'


def stylesheet() -> str:
    c = COLORS
    return f"""
QWidget {{ background: {c['bg']}; color: {c['text']}; font-family: {FONT_FAMILY}; font-size: 12px; }}
QMainWindow, QDialog {{ background: {c['bg']}; }}
QLabel, QSlider {{ background: transparent; }}
QWidget#clear {{ background: transparent; }}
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
QGroupBox#logGroup {{ margin-top: 0; padding-top: 0; }}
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
QFrame#actionBar {{ background: {c['panel']}; border: 1px solid {c['border']}; border-radius: 6px; }}
QFrame#actionBar QPushButton {{ font-size: 13px; min-height: 28px; }}
QToolButton#sectionHeader {{ border: none; border-top: 1px solid {c['border']}; padding: 8px 12px; font-weight: 600;
    text-align: left; background: {c['panel_alt']}; }}
QToolButton#sectionHeader:hover {{ background: {c['button_hover']}; }}
QToolButton#sectionHeader[tool="true"] {{ border-left: 3px solid transparent; color: {c['muted']}; }}
QToolButton#sectionHeader[tool="true"]:checked {{ color: {c['text']}; }}
QToolButton#sectionHeader[tool="true"][current="true"] {{ border-left-color: {c['accent']}; color: {c['text']}; }}
QPushButton[small="true"] {{ padding: 4px 2px; }}
QPushButton[tool="true"] {{ padding: 3px 4px; min-width: 32px; color: {c['muted']}; }}
QPushButton[tool="true"][active="true"] {{ color: {c['text']}; border-color: {c['accent']}; background: {c['selection']}; }}
QPushButton[flat="true"] {{ background: transparent; border-color: transparent; }}

QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox {{ background: {c['field']};
    border: 1px solid {c['border_field']}; border-radius: 5px; padding: 3px 7px; selection-background-color: {c['accent']}; }}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {{ color: {c['dim']}; }}
QComboBox {{ background: {c['button']}; padding-right: 4px; }}
QComboBox:hover {{ background: {c['button_hover']}; }}
QComboBox:disabled {{ background: {c['panel']}; }}
QComboBox::drop-down {{ subcontrol-origin: border; subcontrol-position: center right; border: none; width: 22px; }}
QComboBox::down-arrow {{ image: {icon_url("arrow_down")}; width: 10px; height: 7px; }}
QComboBox::down-arrow:disabled {{ image: {icon_url("arrow_down_dim")}; }}
QAbstractSpinBox {{ padding-right: 2px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin: border; width: 18px;
    background: {c['button']}; border: none; border-left: 1px solid {c['border_field']}; margin: 1px 1px 0 0; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 4px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 4px; margin: 0 1px 1px 0; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {c['button_border']}; }}
QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed {{ background: {c['selection']}; }}
QAbstractSpinBox::up-arrow {{ image: {icon_url("spin_up")}; width: 8px; height: 6px; }}
QAbstractSpinBox::down-arrow {{ image: {icon_url("spin_down")}; width: 8px; height: 6px; }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{ image: {icon_url("spin_up_dim")}; }}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: {icon_url("spin_down_dim")}; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['button_border']};
    selection-background-color: {c['selection']}; outline: 0; }}
QTextEdit#log {{ font-family: {MONO_FAMILY}; font-size: 11px; color: #c3c9d1; background: #0d0e10; }}

QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 14px; height: 14px; border: 1px solid {c['button_border']};
    background: {c['field']}; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {c['accent']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: {icon_url("tick")}; }}
QRadioButton::indicator:checked {{ width: 6px; height: 6px; border: 5px solid {c['accent']}; background: white; }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {c['panel']}; border-color: {c['border']}; }}
QCheckBox::indicator:checked:disabled {{ background: {c['button']}; border-color: {c['button_border']};
    image: {icon_url("tick_dim")}; }}
QRadioButton::indicator:checked:disabled {{ border-color: {c['button_border']}; background: {c['dim']}; }}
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

QDialog QTabWidget::pane {{ border: none; border-top: 1px solid {c['border']}; }}
QDialog QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 7px 14px; border-bottom: 2px solid transparent; }}
QDialog QTabBar::tab:hover {{ color: {c['text']}; }}
QDialog QTabBar::tab:selected {{ color: {c['text']}; border-bottom-color: {c['accent']}; }}
QListWidget#render::item, QTreeWidget#render::item {{ padding: 4px 6px; }}
QListWidget#render::item:disabled {{ color: {c['dim']}; }}
QTreeWidget::item:selected {{ background: {c['selection']}; color: {c['text']}; }}
QListWidget#render::indicator {{ width: 14px; height: 14px; border: 1px solid {c['button_border']}; border-radius: 3px;
    background: {c['field']}; }}
QListWidget#render::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: {icon_url("tick")}; }}
QListWidget#render::indicator:disabled {{ background: {c['panel']}; border-color: {c['border']}; image: none; }}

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
