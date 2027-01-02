/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* What the themes of the Editor need, in plain C99. EditorThemes.cpp joins it to Qt, which has no C interface. */
#include "ThemeText.h"

#include <ctype.h>
#include <stdlib.h>
#include <string.h>

/* One rule, such as "QLabel, QFrame:hover { color: red }". The names start right behind the rule before it. */
typedef struct Rule
{
    const char *names, *namesEnd, *body, *bodyEnd;
} Rule;

static bool NextRule(const char** at, Rule* rule)
{
    rule->names = *at;
    rule->namesEnd = strchr(*at, '{');
    rule->bodyEnd = rule->namesEnd ? strchr(rule->namesEnd, '}') : NULL;
    if (!rule->bodyEnd) return false;
    rule->body = rule->namesEnd + 1;
    *at = rule->bodyEnd + 1;
    return true;
}

static bool IsInName(char character)
{
    return isalnum((unsigned char)character) || character == '_' || character == '-';
}

static const char* SkipSpace(const char* at)
{
    while (isspace((unsigned char)*at)) ++at;
    return at;
}

/* Finds a whole word: not "color" in "background-color". */
static const char* FindWord(const char* at, const char* end, const char* word)
{
    const size_t size = strlen(word);
    const char* start = at;
    for (; (size_t)(end - at) >= size; ++at)
    {
        if (strncmp(at, word, size) == 0 && (at == start || !IsInName(at[-1])) && !IsInName(at[size])) return at;
    }
    return NULL;
}

/* Is it a rule for the widget itself, and not for a part of it such as "QLabel:hover"? */
static bool IsFor(const Rule* rule, const char* widget)
{
    const char* at = rule->names;
    while ((at = FindWord(at, rule->namesEnd, widget)) != NULL)
    {
        at += strlen(widget);
        if (SkipSpace(at) == rule->namesEnd) return true;
    }
    return false;
}

static char* CopyPiece(const char* start, const char* end)
{
    char* piece = calloc((size_t)(end - start) + 1, 1);
    if (piece) memcpy(piece, start, (size_t)(end - start));
    return piece;
}

/* The color that the labels have, or NULL. */
static char* LabelColor(const char* theme)
{
    Rule rule;
    while (NextRule(&theme, &rule))
    {
        const char* at = IsFor(&rule, "QLabel") ? rule.body : NULL;
        while (at && (at = FindWord(at, rule.bodyEnd, "color")) != NULL)
        {
            at = SkipSpace(at + strlen("color"));
            if (*at != ':') continue;
            at = SkipSpace(at + 1);
            return CopyPiece(at, at + strcspn(at, ";}"));
        }
    }
    return NULL;
}

/* Is it "image: url(x.png)", "border-image: url('x.png') 4" or the like, with a picture that did not come with the theme? */
static bool IsLostPicture(const char* start, const char* end, bool (*isFile)(const char* path))
{
    const char *colon = memchr(start, ':', (size_t)(end - start)), *name = colon;
    char* path;
    bool lost;
    if (!colon) return false;
    while (name > start && isspace((unsigned char)name[-1])) --name;
    if (name - start < 5 || strncmp(name - 5, "image", 5) != 0) return false;
    start = SkipSpace(colon + 1);
    if (strncmp(start, "url(", 4) != 0) return false;
    start = SkipSpace(start + 4);
    end = start + strcspn(start, ")}");
    if (*start == '"' || *start == '\'') ++start;
    while (end > start && (isspace((unsigned char)end[-1]) || end[-1] == '"' || end[-1] == '\'')) --end;
    path = CopyPiece(start, end);
    lost = path && !isFile(path);
    free(path);
    return lost;
}

static char* AddPiece(char* out, const char* start, const char* end)
{
    memcpy(out, start, (size_t)(end - start));
    return out + (end - start);
}

/* Adds what stands between the { and the } of a rule. Without the lost pictures, the Editor keeps its own arrows. */
static char* AddBody(char* out, const Rule* rule, bool (*isFile)(const char* path))
{
    const char *at = rule->body, *next;
    for (; at < rule->bodyEnd; at = next)
    {
        next = at + strcspn(at, ";}");
        if (*next == ';') ++next;
        if (!IsLostPicture(at, next, isFile)) out = AddPiece(out, at, next);
        else out = AddPiece(out, at, SkipSpace(at));
    }
    return out;
}

static void RemoveComments(char* text)
{
    char *start, *end;
    while ((start = strstr(text, "/*")) != NULL && (end = strstr(start + 2, "*/")) != NULL)
    {
        memmove(start, end + 2, strlen(end + 2) + 1);
        text = start;
    }
}

char* FitTheme(const char* theme, bool (*isFile)(const char* path), bool (*isDark)(const char* color))
{
    /* Tool buttons and check boxes are the Editor's icons: arrows, eyes, locks and switches. The icons and the names in the
       lists are always white. In a light theme, what is behind them stays dark. */
    static const char* const spoiled[] = { "QToolButton", "QCheckBox", "QWidget", "QLabel", "QToolBar", "QStatusBar" };
    static const char start[] = "; color: ", end[] = " ", last[] = "\nQToolButton, QCheckBox { background-color: transparent }";
    char *text = CopyPiece(theme, theme + strlen(theme)), *color, *result, *out;
    const char* at = text;
    bool light;
    Rule rule;
    if (!text) return NULL;
    RemoveComments(text);
    color = LabelColor(text);
    light = color && isDark(color);
    result = malloc(strlen(text) * 2 + sizeof(start) + sizeof(end) + sizeof(last));
    for (out = result; result && NextRule(&at, &rule);)
    {
        size_t i, count = light ? 6 : 2;
        for (i = 0; i < count && !FindWord(rule.names, rule.namesEnd, spoiled[i]);) ++i;
        if (i < count) continue;
        out = AddPiece(out, rule.names, rule.body);
        out = AddBody(out, &rule, isFile);
        if (color && !light && IsFor(&rule, "QWidget"))
        {
            /* What has no color of its own is written in the one of the labels. */
            out = AddPiece(out, start, start + strlen(start));
            out = AddPiece(out, color, color + strlen(color));
            out = AddPiece(out, end, end + strlen(end));
            free(color);
            color = NULL;
        }
        *out++ = '}';
    }
    if (result)
    {
        out = AddPiece(out, at, at + strlen(at));
        AddPiece(out, last, last + sizeof(last));
    }
    free(color);
    free(text);
    return result;
}
