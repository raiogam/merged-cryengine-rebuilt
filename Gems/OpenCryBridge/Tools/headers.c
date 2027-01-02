/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* The header catalog: turns Headers/catalog.txt into Detect.h and Catalog.inl, and installs the libraries behind the headers. */
#include "ocb.h"

#include <ctype.h>
#include <stdlib.h>

enum
{
    REQUESTED,
    HEADER,
    LICENSE,
    VCPKG,
    APT,
    NOTE,
    FIELDS
};

typedef struct Row
{
    const char* kind;
    const char* fields[FIELDS];
    const char* macro; /* OPENHEADERS_HAS_X, or NULL without a header */
} Row;

static const char* const kinds[] = { "std", "posix", "win", "open", "gpl", "vendor", "none" };
static const char notice[] = "/* SPDX-License-Identifier: Apache-2.0 OR MIT */\n"
                             "/* Written by \"ocb headers --generate\" from Headers/catalog.txt. */\n";

static Row rows[1000];
static size_t rowCount;

/* Cuts the spaces at both ends. */
static char* Trim(char* text)
{
    char* end = text + strlen(text);
    while (isspace((unsigned char)*text)) ++text;
    while (end > text && isspace((unsigned char)end[-1])) *--end = 0;
    return text;
}

static char* Upper(const char* text)
{
    char *upper = Format("%s", text), *at;
    for (at = upper; *at; ++at) *at = (char)toupper((unsigned char)*at);
    return upper;
}

static const char* Macro(const char* header)
{
    char *macro = Format("OPENHEADERS_HAS_%s", Upper(header)), *at;
    for (at = macro; *at; ++at)
    {
        if (!isalnum((unsigned char)*at)) *at = '_';
    }
    return macro;
}

static void ReadCatalog(void)
{
    char *line = Load(Format("%s/Headers/catalog.txt", GemFolder())).data, *next, *bar;
    const char* kind = NULL;
    int number = 1;
    for (; line; line = next, ++number)
    {
        Row* row = &rows[rowCount];
        size_t field = 0, other;
        next = strchr(line, '\n');
        if (next) *next++ = 0;
        line = Trim(line);
        if (!*line || *line == '#') continue;
        if (*line == '[')
        {
            kind = line + 1;
            line[strlen(line) - 1] = 0;
            if (!HasName(kinds, COUNT(kinds), kind)) Fail("catalog.txt:%d: unknown section %s", number, kind);
            continue;
        }
        if (!kind || rowCount == COUNT(rows)) Fail("catalog.txt:%d: no section yet, or too many lines", number);
        row->kind = kind;
        for (; line && field < FIELDS; line = bar, ++field)
        {
            bar = strchr(line, '|');
            if (bar) *bar++ = 0;
            row->fields[field] = Trim(line);
        }
        if (line) Fail("catalog.txt:%d: too many fields", number);
        for (; field < FIELDS; ++field) row->fields[field] = "";
        if (strcmp(row->fields[HEADER], "-") == 0) row->fields[HEADER] = "";
        else if (!*row->fields[HEADER]) row->fields[HEADER] = row->fields[REQUESTED];
        for (other = 0; other < rowCount; ++other)
        {
            if (strcmp(rows[other].fields[REQUESTED], row->fields[REQUESTED]) == 0) Fail("catalog.txt:%d: repeated name", number);
        }
        if (*row->fields[HEADER]) row->macro = Macro(row->fields[HEADER]);
        ++rowCount;
    }
}

static int CompareMacros(const void* a, const void* b)
{
    return strcmp((*(const Row* const*)a)->macro, (*(const Row* const*)b)->macro);
}

void GenerateHeaders(void)
{
    const Row* found[COUNT(rows)];
    Text detect = { 0 }, catalog = { 0 };
    size_t count = 0, headers = 0, i, j;
    ReadCatalog();
    Add(&detect, "%s\n/* OPENHEADERS_HAS_X is 1 when the compiler can find X, else 0. Nothing is included here. */\n", notice);
    Add(&detect, "#pragma once\n\n");
    Add(&catalog, "%s\n", notice);
    for (i = 0; i < rowCount; ++i)
    {
        Add(&catalog, "{ ");
        for (j = 0; j < FIELDS; ++j) Add(&catalog, "\"%s\", ", rows[i].fields[j]);
        Add(&catalog, "OPENHEADERS_KIND_%s, %s },\n", Upper(rows[i].kind), rows[i].macro ? rows[i].macro : "0");
        if (rows[i].macro) found[count++] = &rows[i];
    }
    qsort((void*)found, count, sizeof(found[0]), CompareMacros);
    for (i = 0; i < count; ++i)
    {
        const char *macro = found[i]->macro, *header = found[i]->fields[HEADER];
        if (i > 0 && strcmp(macro, found[i - 1]->macro) == 0)
        {
            const char* other = found[i - 1]->fields[HEADER];
            if (strcmp(header, other) != 0) Fail("%s and %s need different macro names", other, header);
            continue;
        }
        Add(&detect, "#if __has_include(<%s>)\n#define %s 1\n#else\n#define %s 0\n#endif\n", header, macro, macro);
        ++headers;
    }
    Save(Format("%s/Code/Include/OpenHeaders/Detect.h", GemFolder()), &detect);
    Save(Format("%s/Code/Source/OpenHeaders/Catalog.inl", GemFolder()), &catalog);
    printf("%u names, %u distinct headers\n", (unsigned)rowCount, (unsigned)headers);
}

void PrintHeaders(void)
{
    size_t i;
    ReadCatalog();
    for (i = 0; i < rowCount; ++i)
    {
        const char* const* fields = rows[i].fields;
        printf("%-7s%-40s%-16s%-24s%s\n", rows[i].kind, fields[REQUESTED], fields[LICENSE], *fields[VCPKG] ? fields[VCPKG] : fields[APT],
            fields[NOTE]);
    }
}

/* NULL when the library is taken, else why not. */
static const char* WhyNot(const Row* row, int column, bool gpl)
{
    bool system = strcmp(row->kind, "std") == 0 || strcmp(row->kind, "win") == 0, closed = strcmp(row->kind, "vendor") == 0;
    if (strcmp(row->kind, "gpl") == 0 && !gpl)
    {
        return Format("%s: add --include-gpl if your project can accept that", row->fields[LICENSE]);
    }
    if (*row->fields[column] && !system && !closed) return NULL;
    if (*row->fields[NOTE]) return row->fields[NOTE];
    return system || strcmp(row->kind, "posix") == 0 ? "part of the system" : Format("no %s package", column == APT ? "apt" : "vcpkg");
}

static const Row* FindRow(const char* name)
{
    size_t i;
    for (i = rowCount; i-- > 0;)
    {
        if (strcmp(rows[i].fields[HEADER], name) == 0 || strcmp(rows[i].fields[REQUESTED], name) == 0) return &rows[i];
    }
    return NULL;
}

void InstallHeaders(const HeaderChoice* choice)
{
    int column = choice->apt ? APT : VCPKG;
    Names packages = { 0 }, command = { 0 };
    Text unknown = { 0 };
    size_t i;
    ReadCatalog();
    for (i = 0; i < choice->count; ++i)
    {
        if (!FindRow(choice->names[i])) Add(&unknown, "%s%s", unknown.size ? ", " : "", choice->names[i]);
    }
    if (unknown.size) Fail("Not in the catalog: %s", unknown.data);

    for (i = 0; i < (choice->all ? rowCount : choice->count); ++i)
    {
        const Row* row = choice->all ? &rows[i] : FindRow(choice->names[i]);
        const char* reason = WhyNot(row, column, choice->gpl);
        if (reason && !choice->all) fprintf(stderr, "skipped %s: %s\n", row->fields[REQUESTED], reason);
        if (!reason && !HasName(packages.items, packages.count, row->fields[column])) AddName(&packages, row->fields[column]);
    }
    SortNames(&packages);

    if (choice->vcpkg)
    {
        Text text = { 0 };
        Json *list = JsonNew(JSON_OBJECT), *dependencies;
        JsonPut(list, "name", JsonString("opencrybridge-headers"));
        JsonPut(list, "version", JsonString("0.1.0"));
        dependencies = JsonPut(list, "dependencies", JsonNew(JSON_ARRAY));
        for (i = 0; i < packages.count; ++i) JsonAppend(dependencies, JsonString(packages.items[i]));
        WriteJson(&text, list, 2);
        puts(text.data);
        return;
    }
    if (!packages.count) return;
    AddName(&command, "sudo");
    AddName(&command, "apt-get");
    AddName(&command, "install");
    if (!choice->run)
    {
        printf("sudo apt-get install");
        for (i = 0; i < packages.count; ++i) printf(" %s", packages.items[i]);
        printf("\n");
        return;
    }
    AddName(&command, "-y");
    for (i = 0; i < packages.count; ++i)
    {
        /* Names differ between releases, so a missing package must not block the rest. */
        const char* find = "apt-cache show --no-all-versions \"$0\" >/dev/null 2>&1";
        if (Run(NULL, NULL, ARGUMENTS("sh", "-c", find, packages.items[i])) == 0) AddName(&command, packages.items[i]);
        else fprintf(stderr, "not in this release: %s\n", packages.items[i]);
    }
    AddName(&command, NULL);
    MustRun(NULL, command.items);
}
