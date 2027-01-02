/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * Writes the Gems as one C file that can be pasted anywhere and unpacks itself. Tools/onefile/unpack.c is the program in it.
 * External/sbox is left out for its size. "ocb setup" fetches it on the other machine.
 */
#include "ocb.h"

/* One C string per line, so the text stays readable and no string is too long for a compiler. */
static void AddLines(Text* rows, const char* name, const Text* file)
{
    size_t i, length = 0;
    for (i = 0; i < file->size; ++i)
    {
        unsigned char character = (unsigned char)file->data[i];
        bool end = character == '\n' || i + 1 == file->size;
        if (!character) Fail("%s is no text file.", name);
        if (length++ == 0) Add(rows, "\"");
        if (character == '\n') Add(rows, "\\n");
        else if (character == '\t') Add(rows, "\\t");
        else if (character == '"' || character == '\\') Add(rows, "\\%c", character);
        else if (character == '?' && i > 0 && file->data[i - 1] == '?') Add(rows, "\\?"); /* ??= and the like mean something in C */
        else if (character < ' ' || character > '~') Add(rows, "\\%03o", character);
        else Add(rows, "%c", character);
        if (end || length == 2000)
        {
            Add(rows, "\",\n");
            length = 0;
        }
    }
}

void PackGems(const char* output)
{
    static const char marker[] = "    /* the files go here */\n";
    Text program = Load(Format("%s/Tools/onefile/unpack.c", GemFolder())), names = { 0 }, rows = { 0 };
    const char *folder = Format("%s/..", GemFolder()), *name;
    int count = 0;
    if (Run(folder, &names,
            ARGUMENTS("git", "ls-files", "-co", "--exclude-standard", "-z", "OpenCryBridge", "OpenCryBridgeUi", "OpenCryCommunity")) != 0)
    {
        Fail("Git could not list the files of the Gems.");
    }
    for (name = names.data; name < names.data + names.size; name += strlen(name) + 1)
    {
        const char* path = Format("%s/%s", folder, name);
        Text file;
        /* Git also lists files that were just deleted. */
        if (StartsWith(name, "OpenCryBridge/External/") || !IsFile(path)) continue;
        file = Load(path);
        Add(&rows, "\n    0, \"%s\",\n", name);
        AddLines(&rows, name, &file);
        ++count;
    }
    if (Replace(&program, marker, rows.data) != 1) Fail("Tools/onefile/unpack.c has no place for the files.");
    Save(output, &program);
    printf("Wrote %d files into %s\n", count, output);
}
