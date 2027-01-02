/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Builds and runs the tests of everything that works without O3DE, with the compiler alone. */
#include "ocb.h"

#include <stdlib.h>

static const struct
{
    const char* name;
    const char* sources[8];
} tests[] = {
    { "HeadersTests", { "Tests/HeadersTests.c", "Tests/PosixCpp.cpp", "Code/Source/OpenHeaders/OpenHeaders.c" } },
    { "ToolTests", { "Tests/ToolTests.c", "Tools/scene.c", "Tools/project.c", "Tools/json.c", "Tools/sha256.c",
                     "Tools/system.c" } },
    { "ThemeTests", { "../OpenCryCommunity/Tests/ThemeTests.c", "../OpenCryCommunity/Code/Editor/ThemeText.c" } },
    { "BridgeTests", { "Tests/BridgeTests.cpp", "Code/Source/Host/DotNetHost.cpp" } },
};

#ifdef _WIN32
#define EXE ".exe"
#else
#define EXE ""
#endif
#ifdef _MSC_VER
#define OBJECT "-Fo"
#define PROGRAM "-Fe"
#else
#define OBJECT "-o"
#define PROGRAM "-o"
#endif

/* The start of every command. CC and CXX choose another compiler than the usual one. */
static Names Compiler(bool cpp)
{
    Names command = { 0 };
#ifdef _MSC_VER
    AddName(&command, "cl");
    AddName(&command, "-nologo");
    if (cpp) AddName(&command, "-std:c++17");
    if (cpp) AddName(&command, "-EHsc");
#else
    const char* chosen = getenv(cpp ? "CXX" : "CC");
    AddName(&command, chosen && *chosen ? chosen : cpp ? "c++" : "cc");
    if (cpp) AddName(&command, "-std=c++17");
#endif
    return command;
}

/* Everything runs in the folder of the Gem, with short paths that have no spaces or accents. */
static void Build(const char* program, const char* const* sources)
{
    Names link = Compiler(true);
    AddName(&link, Format(PROGRAM "%s", program));
    for (; *sources; ++sources)
    {
        const char* object = Format("%s.%s.obj", program, Stem(*sources));
        Names compile = Compiler(EndsWith(*sources, ".cpp"));
        AddName(&compile, "-c");
        AddName(&compile, "-ICode/Include");
        AddName(&compile, *sources);
        AddName(&compile, Format(OBJECT "%s", object));
        AddName(&compile, NULL);
        MustRun(GemFolder(), compile.items);
        AddName(&link, object);
    }
#ifndef _WIN32
    AddName(&link, "-rdynamic"); /* so .NET can see the functions that a program must not lend it */
    AddName(&link, "-ldl");
    AddName(&link, "-lm");
#endif
    AddName(&link, NULL);
    MustRun(GemFolder(), link.items);
}

void RunTests(void)
{
    const char* results[COUNT(tests)];
    unsigned failures = 0;
    size_t i;
    if (!IsFolder(Format("%s/Managed/bin/runtime", GemFolder()))) Fail("Run \"ocb setup\" first. The tests need the C# side.");
    for (i = 0; i < COUNT(tests); ++i)
    {
        const char *program = Format("build/%s" EXE, tests[i].name), *path = Format("%s/%s", GemFolder(), program);
        results[i] = "not there";
        if (!IsFile(Format("%s/%s", GemFolder(), tests[i].sources[0]))) continue; /* OpenCryCommunity was not copied */
        MakeFoldersAbove(path);
        Build(program, tests[i].sources);
        results[i] = "passed";
        if (Run(GemFolder(), NULL, ARGUMENTS(path, "Managed/bin/runtime", "Samples/Scripts")) == 0) continue;
        results[i] = "FAILED";
        ++failures;
    }
    printf("\n");
    for (i = 0; i < COUNT(tests); ++i) printf("%-14s%s\n", tests[i].name, results[i]);
    if (failures) Fail("%u of %u test programs failed.", failures, (unsigned)COUNT(tests));
}
