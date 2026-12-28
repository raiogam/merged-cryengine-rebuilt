# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Themes for the O3DE Editor.

    import open_cry_themes
    open_cry_themes.names()
    open_cry_themes.apply("Darkeum")
    open_cry_themes.reset()

A theme lasts until the Editor closes. Any other .qss file in styles/ shows up too.
"""
from pathlib import Path

from PySide6 import QtWidgets

STYLES = Path(__file__).resolve().parent / "styles"
_original = None


def names():
    return sorted(path.stem for path in STYLES.glob("*.qss"))


def apply(name):
    """The theme goes after O3DE's own style, so that what it does not mention keeps its look."""
    global _original
    if name not in names():
        raise ValueError(f"No theme '{name}'. There are: {', '.join(names())}")
    app = QtWidgets.QApplication.instance()
    if _original is None:
        _original = app.styleSheet()
    app.setStyleSheet(_original + "\n" + (STYLES / f"{name}.qss").read_text(encoding="utf-8"))


def reset():
    global _original
    if _original is not None:
        QtWidgets.QApplication.instance().setStyleSheet(_original)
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
