from pathlib import Path
from PyQt6.QtGui import QFont

ASSETS = (Path(__file__).resolve().parent / "assets").as_posix()

BG = "#19191a"  # editor / terminal
BG_ALT = "#1e1e1e"  # sidebar
BG_CHROME = "#363636"  # window, tab bar
BG_PANEL = "#2a2a2e"  # dock titles, hover
BG_MENU = "#181825"
BG_DIFF = "#141415"
BG_BTN = "#242426"
BG_BTN_HOVER = "#2f2f33"
BG_BTN_PRESS = "#1c1c1e"
BORDER = "#313244"
BORDER_BTN = "#323236"
FG = "#D8DEE9"
FG_BRIGHT = "#cdd6f4"
FG_DIM = "#a6adc8"
FG_BTN = "#f2f2f5"
GUTTER = "#45475a"
GUTTER_HOVER = "#585b70"
SELECTION = "#2e3c64"
CURRENT_LINE = "#212125"
BRACKET = "#3b3b5c"
FIND_HIT = "#4a4420"
ACCENT = "#5400ba"
ACCENT_SOFT = "#8a79a3"
LINK = "#89b4fa"
ERROR = "#f38ba8"
CLOSE_HOVER = "#d6544b"
WARN = "#e5c07b"
OK = "#98c379"

SYNTAX = {
    "kw": "#c678dd",
    "const": "#d19a66",
    "builtin": "#e5c07b",
    "func": "#61afef",
    "defn": "#61afef",
    "cls": "#e5c07b",
    "str": "#98c379",
    "comment": "#5c6370",
    "num": "#d19a66",
    "deco": "#56b6c2",
    "self": "#e06c75",
}

MONO_FAMILIES = [
    "Consolas",
    "Cascadia Mono",
    "JetBrains Mono",
    "DejaVu Sans Mono",
    "Menlo",
    "Monospace",
]

_MENU_QSS = f"""
    QMenu {{
        background-color: {BG_MENU};
        color: {FG_BRIGHT};
        border: 1px solid {BORDER};
        padding: 3px;
    }}
    QMenu::item:selected {{
        background-color: {BORDER};
        color: #ffffff;
    }}
    QMenu::separator {{
        height: 1px;
        background-color: {LINK};
        margin: 4px 8px;
    }}
"""


def mono_font(size=13):
    f = QFont()
    f.setFamilies(MONO_FAMILIES)
    f.setPointSize(size)
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setFixedPitch(True)
    return f


tab_bar = f"""
    QTabWidget::pane {{
        border: none;
        background: {BG};
        border-bottom-left-radius: 15px;
        border-bottom-right-radius: 15px;
    }}
    QTabBar {{
        background: {BG_CHROME};
    }}
    QTabBar::tab {{
        background: {BG_CHROME};
        color: {FG_DIM};
        padding: 7px 7px;
        font-family: 'Consolas', 'Cantarell';
        font-size: 13px;
        border: none;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
    }}
    QTabBar::tab:selected {{
        background: {BG};
        color: {FG_BRIGHT};
    }}
    QTabBar::close-button {{
        image: none;
        subcontrol-position: right;
        width: 14px;
        height: 14px;
    }}
    QTabBar::tab:selected QTabBar::close-button,
    QTabBar::tab:hover QTabBar::close-button {{
        background: {ERROR};
        border-radius: 7px;
    }}
"""

window = f"""
    QMainWindow {{
        background-color: {BG_CHROME};
    }}
    QDockWidget {{
        color: {FG_BRIGHT};
        font-family: 'Consolas', 'Cantarell';
        font-size: 12px;
    }}
    QDockWidget::title {{
        background: {BG_PANEL};
        padding: 4px 8px;
        border-bottom: 1px solid {BG_ALT};
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
    }}
    QTreeView {{
        background-color: {BG_ALT};
        color: {FG_BRIGHT};
        border: none;
        font-family: 'Consolas', 'Cantarell';
        font-size: 12px;
    }}
    QTreeView::item:hover {{
        background-color: {BG_PANEL};
    }}
    QTreeView::item:selected {{
        background-color: {BORDER};
        color: #ffffff;
    }}
    QScrollBar:vertical {{
        background: {BG};
        width: 10px;
        margin: 0px;
        border: none;
    }}
    QScrollBar:horizontal {{
        background: {BG};
        height: 10px;
        margin: 0px;
        border: none;
    }}
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
        background: {GUTTER};
        border-radius: 4px;
        min-height: 20px;
        min-width: 20px;
        border: none;
    }}
    QScrollBar::handle:hover {{
        background: {GUTTER_HOVER};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
        border: none;
        width: 0px;
        height: 0px;
    }}
"""

context_menu = _MENU_QSS

menubar = f"""
    QMenuBar {{ background-color: {BG_CHROME}; color: {FG_BRIGHT}; }}
    QMenuBar::item:selected {{ background-color: {ACCENT}; }}
    {_MENU_QSS}
"""

close = f"""
    QPushButton {{
        background: transparent;
        color: #ffffff;
        border: none;
        font-weight: bold;
        font-size: 13px;
        margin-left: 0px;
    }}
    QPushButton:hover {{
        color: {CLOSE_HOVER};
    }}
"""

code = f"""
    QPlainTextEdit {{
        background-color: {BG};
        color: {FG};
        border: none;
        border-radius: 15px;
        selection-background-color: {SELECTION};
    }}
"""

findbar = f"""
    FindBar {{
        background: {BG};
        border-bottom: 3px solid {BORDER};
    }}
    QLineEdit {{
        background: {BG};
        color: {FG_BRIGHT};
        border-radius: 6px;
        padding: 4px 8px;
    }}
    QToolTip {{
        background-color: {BG_MENU};
        color: {FG_BRIGHT};
        border: 1px solid {BORDER};
        padding: 5px;
        font-size: 15px;
    }}
"""

popup = f"""
    QListWidget {{ background-color: {BG_MENU}; color: {FG_BRIGHT}; border: 1px solid {BORDER}; }}
    QListWidget::item:selected {{ background-color: {BORDER}; color: #ffffff; }}
"""

git_tab = f"""
    QTabWidget::pane {{ border: 1px solid {BORDER}; background: {BG}; border-radius: 6px; }}
    QTabBar::tab {{ background: {BG_PANEL}; color: {FG_DIM}; padding: 6px 14px; margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px; }}
    QTabBar::tab:selected {{ background: {BG}; color: {FG_BRIGHT}; border-bottom: 2px solid {LINK}; }}
"""

diff_browser = f"""
    background-color: {BG_DIFF}; color: {FG_BRIGHT};
    font-family: 'Consolas', 'Monospace';
    font-size: 11px; border-radius: 15px;
"""

finder = f"""
    background-color: {BG_DIFF}; color: {FG_BRIGHT};
    font-family: 'Consolas', 'Monospace';
    font-size: 13.5px; border-radius: 14px;
"""

table = f"""
    QTableWidget {{
        background-color: {BG};
        color: {FG_BRIGHT};
        gridline-color: {BORDER};
        border: 1px solid {BORDER};
        border-radius: 6px;
        font-family: 'Consolas', 'Monospace';
        font-size: 12px;
    }}
    QHeaderView::section {{
        background-color: {BG_PANEL};
        color: {FG_BRIGHT};
        padding: 5px;
        border: none;
        border-bottom: 1px solid {BORDER};
    }}
    QTableWidget::item {{
        padding: 4px;
    }}
    QTableWidget::item:selected {{
        background-color: {BORDER};
        color: #ffffff;
    }}
"""

issues = table

terminal = f"""
    QPlainTextEdit {{
        background-color: {BG_ALT};
        color: #d4d4d4;
        font-family: 'Consolas', 'Monospace';
        font-size: 11pt;
        border-radius: 15px;
    }}
"""

close_btn = f"""
    QPushButton {{
        background-color: #1f1f1f;
        color: {FG_BRIGHT};
        border: none;
        padding: 6px 12px;
        border-radius: 4px;
    }}
    QPushButton:hover {{
        background-color: {GUTTER};
    }}
"""

btn = f"""
    QPushButton {{
        background-color: {BG_BTN};
        color: {FG_BTN};
        border: 1px solid {BORDER_BTN};
        padding: 6px 12px;
        border-radius: 14px;
    }}
    QPushButton:hover {{
        background-color: {BG_BTN_HOVER};
    }}
    QPushButton:pressed {{
        background-color: {BG_BTN_PRESS};
    }}
"""

settings = f"""
    QDialog {{ background: {BG_ALT}; }}
    QGroupBox {{
        color: {LINK}; border: 1px solid {BORDER}; border-radius: 6px;
        margin-top: 12px; padding: 10px; font-weight: bold;
    }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
    QLabel, QCheckBox {{ color: {FG_BRIGHT}; }}

    QSpinBox, QFontComboBox, QComboBox {{
        background: {BG}; color: {FG_BRIGHT}; border: 1px solid {BORDER};
        border-radius: 4px; padding: 3px 6px; min-height: 22px;
    }}
    QSpinBox:focus, QFontComboBox:focus, QComboBox:focus {{ border: 1px solid {ACCENT}; }}

    QSpinBox::up-button, QSpinBox::down-button {{
        subcontrol-origin: border; width: 18px; border: none; background: {BORDER};
    }}
    QSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 4px; }}
    QSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 4px; }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {GUTTER}; }}
    QSpinBox::up-arrow {{ image: url(__ASSETS__/chevron-up.svg); width: 10px; height: 6px; }}
    QSpinBox::down-arrow {{ image: url(__ASSETS__/chevron-down.svg); width: 10px; height: 6px; }}

    QComboBox::drop-down, QFontComboBox::drop-down {{
        subcontrol-origin: padding; subcontrol-position: top right;
        width: 24px; border: none; background: transparent;
    }}
    QComboBox::down-arrow, QFontComboBox::down-arrow {{
        image: url(__ASSETS__/chevron-down.svg); width: 10px; height: 6px;
    }}

    QComboBox QAbstractItemView, QFontComboBox QAbstractItemView {{
        background: {BG_MENU}; color: {FG_BRIGHT}; border: 1px solid {BORDER};
        selection-background-color: {BORDER}; selection-color: #ffffff; outline: 0;
    }}
    QComboBox QAbstractItemView::item, QFontComboBox QAbstractItemView::item {{
        padding: 5px 8px; min-height: 20px;
    }}

    QPushButton {{
        background: {BORDER}; color: {FG_BRIGHT}; border: none;
        padding: 6px 14px; border-radius: 4px;
    }}
    QPushButton:hover {{ background: {GUTTER}; }}
""".replace("__ASSETS__", ASSETS)

flat_button_style = f"""
    QToolButton {{
        background-color: transparent;
        color: {FG_BRIGHT};
        border: none;
        outline: none;
        padding: 8px 8px;
        border-radius: 14px;
    }}
    QToolButton:hover {{
        background-color: {BG_PANEL};
        border: none;
    }}
    QToolButton:pressed, QToolButton:checked {{
        background-color: {ACCENT};
        color: #ffffff;
        border: none;
    }}
"""
progress_bar = f"""
    QProgressBar {{
        background-color: {BG};
        color: {FG_BRIGHT};
        border: 1px solid {BORDER};
        border-radius: 10px;
        text-align: center;
        min-height: 20px;
        font-family: 'Consolas', 'Monospace';
        font-size: 11px;
    }}
    QProgressBar::chunk {{
        background-color: {LINK};
        border-radius: 9px;
    }}
"""
    