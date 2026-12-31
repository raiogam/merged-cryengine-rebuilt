# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Themes for the O3DE Editor.

    import open_cry_themes
    open_cry_themes.names()
    open_cry_themes.apply("Darkeum")
    open_cry_themes.reset()

A theme lasts until the Editor closes. Any other .qss file in styles/ shows up too.
"""
import re
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

STYLES = Path(__file__).resolve().parent / "styles"
_original = None


def names():
    return sorted(path.stem for path in STYLES.glob("*.qss"))


def _fit(theme):
    """The themes were made for plain Qt programs. This takes out what spoils the Editor and returns the rest."""
    theme = re.sub(r"/\*.*?\*/", "", theme, flags=re.S)
    # Pictures that did not come with the theme. Without this, the arrows of the Editor vanish.
    theme = re.sub(r"[\w-]*image\s*:\s*url\(\s*[\"']?(.*?)[\"']?\s*\)\s*;?",
                   lambda found: found[0] if QtCore.QFile.exists(found[1]) else "", theme)

    text = re.search(r"\bQLabel\s*\{[^{}]*?(?<![\w-])color\s*:\s*([^;}]*)", theme)
    color = QtGui.QColor(text[1].strip()) if text else QtGui.QColor()
    # Tool buttons and check boxes are the Editor's icons: arrows, eyes, locks and switches.
    drop = "QToolButton|QCheckBox"
    if color.isValid() and color.lightness() < 128:
        # The icons and the names in the lists are always white. In a light theme, what is behind them stays dark.
        drop += "|QWidget|QLabel|QToolBar|QStatusBar"
    elif text:
        # What has no colour of its own is written in the one of the labels.
        theme = re.sub(r"(\bQWidget\s*\{[^{}]*)\}", rf"\1; color: {text[1]} }}", theme, count=1)
    theme = re.sub(rf"[^{{}}]*\b({drop})\b[^{{}}]*\{{[^{{}}]*\}}", "", theme)
    return theme + "\nQToolButton, QCheckBox { background-color: transparent }"


def _show(sheet):
    app = QtWidgets.QApplication.instance()
    app.setStyleSheet(sheet)
    # The cards in the Inspector do not notice by themselves that their rows now have another height.
    QtCore.QTimer.singleShot(100, lambda: [widget.updateGeometry() for widget in app.allWidgets()])


def apply(name):
    """The theme goes after O3DE's own style, so that what it does not mention keeps its look."""
    global _original
    if name not in names():
        raise ValueError(f"No theme '{name}'. There are: {', '.join(names())}")
    if _original is None:
        _original = QtWidgets.QApplication.instance().styleSheet()
    _show(_original + "\n" + _fit((STYLES / f"{name}.qss").read_text(encoding="utf-8")))


def reset():
    global _original
    if _original is not None:
        _show(_original)
        _original = None


class ThemeDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor Themes")
        layout = QtWidgets.QVBoxLayout(self)
        choice = QtWidgets.QListWidget()
        choice.addItem("O3DE")
        choice.addItems(names())
        choice.currentRowChanged.connect(lambda row: apply(choice.item(row).text()) if row > 0 else reset())
        layout.addWidget(choice)
