/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Tests of what happens to a theme before the Editor gets it. "ocb test" of OpenCryBridge runs them. */
#include "../Code/Editor/ThemeText.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LAST "\nQToolButton, QCheckBox { background-color: transparent }"

/* Instead of Qt: only this picture exists, and only this color is dark. */
static bool IsFile(const char* path)
{
    return strcmp(path, "here.png") == 0;
}

static bool IsDark(const char* color)
{
    return strncmp(color, "black", 5) == 0;
}

int main(void)
{
    static const struct
    {
        const char* theme;
        const char* fitted;
    } examples[] = {
        { "", LAST },
        { "QFrame { margin: 1px }", "QFrame { margin: 1px }" LAST },
        /* Comments, also such that look like a rule. */
        { "/* A { } */QFrame/**/ {/* } */ margin: 1px }/* open", "QFrame { margin: 1px }/* open" LAST },
        /* The icons of the Editor. */
        { "QToolButton:hover { x: y }\nQFrame, QCheckBox::indicator { x: y }\nQMyToolButton { }", "\nQMyToolButton { }" LAST },
        /* Only pictures that exist. */
        { "A { image: url(here.png); image:url( 'here.png' ) }", "A { image: url(here.png); image:url( 'here.png' ) }" LAST },
        { "A { border-image : url(\"gone.png\") ; x: y; image: url(gone.png) }", "A {  x: y; }" LAST },
        { "A { image: none; my: image(1) }", "A { image: none; my: image(1) }" LAST },
        /* Light text: what has no color of its own gets the one of the labels. */
        { "QWidget { x: y }\nQLabel { background-color: red; color : white; }\nQWidget { }",
          "QWidget { x: y ; color: white }\nQLabel { background-color: red; color : white; }\nQWidget { }" LAST },
        { "QLabel:hover { color: white } QWidget { }", "QLabel:hover { color: white } QWidget { }" LAST },
        { "QCheckBox, QWidget { } QWidget{} QLabel { color: white }", " QWidget{; color: white  } QLabel { color: white }" LAST },
        /* Dark text: what is behind the white names and icons of the Editor stays dark. */
        { "QWidget { x: y } QFrame { x: y } QLabel { color: black } QToolBar { } QStatusBar::item { } QWidgetX { }",
          " QFrame { x: y } QWidgetX { }" LAST },
        /* Broken ones. */
        { "QLabel { color: white", "QLabel { color: white" LAST },
        { "} QLabel { color: white; { } }", "} QLabel { color: white; { } }" LAST },
        { "A { image: url(gone.png }", "A { }" LAST },
    };
    int failures = 0;
    size_t i;
    for (i = 0; i < sizeof(examples) / sizeof(examples[0]); ++i)
    {
        char* fitted = FitTheme(examples[i].theme, IsFile, IsDark);
        if (!fitted || strcmp(fitted, examples[i].fitted) != 0)
        {
            ++failures;
            printf("%s\n  gives    %s\n  and not  %s\n", examples[i].theme, fitted ? fitted : "nothing", examples[i].fitted);
        }
        free(fitted);
    }
    printf("%d theme tests failed\n", failures);
    return failures != 0;
}
