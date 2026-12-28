# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Adds Tools > Other > Editor Themes. The Editor runs this file when it starts. Needs the QtForPython Gem."""
try:
    import az_qt_helpers
    from open_cry_themes import ThemeDialog
    az_qt_helpers.register_view_pane("Editor Themes", ThemeDialog)
except ImportError as error:
    print(f"Editor Themes are off: enable the QtForPython Gem ({error})")
