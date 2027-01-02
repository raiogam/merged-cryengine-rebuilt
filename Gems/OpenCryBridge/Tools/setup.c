/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Builds the C# side of the Gem and makes the Gems ready for O3DE. */
#include "ocb.h"

#include <stdlib.h>

/* Where NuGet packages keep the native libraries for this computer. */
#if defined(__aarch64__) || defined(_M_ARM64)
#define MACHINE "arm64"
#else
#define MACHINE "x64"
#endif
#ifdef _WIN32
#define NATIVE "runtimes/win-" MACHINE "/native/"
#else
#define NATIVE "runtimes/linux-" MACHINE "/native/"
#endif

/* What a later project adds: its libraries and the files of its user interface. */
static bool IsAdded(const char* file)
{
    static const char* const libraries[] = { ".dll", ".pdb", ".so", ".dylib" };
    size_t i;
    for (i = 0; i < COUNT(libraries); ++i)
    {
        if (EndsWith(file, libraries[i])) return true;
    }
    return StartsWith(file, "ui/");
}

/* Builds one project and copies what it made into the folder that the .NET host reads. */
static void BuildManaged(const char* name, const char* runtime)
{
    const char *project = Format("%s/Managed/%s", GemFolder(), name), *output = Format("%s/bin/Release/net10.0", project);
    bool first = strcmp(name, "OpenCry.Managed") == 0;
    Names files;
    size_t i;
    MustRun(NULL, ARGUMENTS("dotnet", "build", project, "-c", "Release", "-v", "q", "-nologo", "-clp:ErrorsOnly"));
    files = ListFiles(output);
    for (i = 0; i < files.count; ++i)
    {
        const char *file = files.items[i], *target = file;
        if (StartsWith(file, "runtimes/"))
        {
            /* .NET looks for native libraries beside the assembly that uses them. */
            if (!StartsWith(file, NATIVE)) continue;
            target = strrchr(file, '/') + 1;
        }
        target = Format("%s/%s", runtime, target);
        /* OpenCry.Managed comes first and owns the runtime configuration. Nothing replaces a file of it. */
        if (!IsFile(target) && (first || IsAdded(file))) Copy(Format("%s/%s", output, file), target);
    }
}

static void CopySamples(const char* project)
{
    const char *from = Format("%s/Samples/Scripts", GemFolder()), *to = Format("%s/Scripts/CSharp", project);
    Names files;
    size_t i;
    if (IsFolder(to)) return;
    files = ListFiles(from);
    for (i = 0; i < files.count; ++i) Copy(Format("%s/%s", from, files.items[i]), Format("%s/%s", to, files.items[i]));
    printf("Sample scripts are in %s\n", to);
}

void Setup(bool withSbox, const char* sboxSource, const char* project, bool withPython)
{
    const char* runtime = Format("%s/Managed/bin/runtime", GemFolder());
    Text version = { 0 };
    if (Run(NULL, &version, ARGUMENTS("dotnet", "--version")) != 0 || atoi(version.data) < 10)
    {
        Fail("The .NET SDK (10 or newer) is not installed. On Ubuntu: sudo apt install dotnet-sdk-10.0");
    }
    if (project) CheckProject(project);

    if (withSbox && (sboxSource || !HasSbox())) ImportSbox(sboxSource, "net10.0");
    Remove(runtime);
    BuildManaged("OpenCry.Managed", runtime);
    if (withSbox)
    {
        BuildManaged("OpenCry.Sandbox", runtime);
        BuildManaged("OpenCry.UI", runtime);
    }
    WriteCMake();

    if (project && withSbox)
    {
        AddToProject(project, ARGUMENTS("OpenCryBridge", "OpenCryBridgeUi", "OpenCryCommunity"));
        CopySamples(project);
    }
    else if (project)
    {
        /* OpenCryBridgeUi and the samples need the s&box libraries. */
        AddToProject(project, ARGUMENTS("OpenCryBridge", "OpenCryCommunity"));
    }
    if (project && !withPython) StopPython(project);
    printf("Done. Build your O3DE project, then add a 'C# Script' component to an entity.\n");
}
