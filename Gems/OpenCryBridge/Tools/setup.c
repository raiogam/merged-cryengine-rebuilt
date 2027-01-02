/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Builds the C# side of the Gem, and adds the Gems to a project. */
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
#define O3DE "scripts/o3de.bat"
#else
#define NATIVE "runtimes/linux-" MACHINE "/native/"
#define O3DE "scripts/o3de.sh"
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

static void AddToProject(const char* gem, const char* engine, const char* project)
{
    const char* cli = Format("%s/" O3DE, engine);
    if (!IsFolder(FolderOf(gem))) return;
    MustRun(NULL, ARGUMENTS(cli, "register", "--gem-path", FolderOf(gem)));
    MustRun(NULL, ARGUMENTS(cli, "enable-gem", "--gem-name", gem, "--project-path", project));
}

void Setup(bool withSbox, const char* sboxSource, const char* engine, const char* project)
{
    const char* runtime = Format("%s/Managed/bin/runtime", GemFolder());
    Text version = { 0 };
    if (Run(NULL, &version, ARGUMENTS("dotnet", "--version")) != 0 || atoi(version.data) < 10)
    {
        Fail("The .NET SDK (10 or newer) is not installed. On Ubuntu: sudo apt install dotnet-sdk-10.0");
    }
    if (engine && !IsFile(Format("%s/" O3DE, engine))) Fail("%s is no O3DE folder: it has no " O3DE ".", engine);
    if (project && !IsFile(Format("%s/project.json", project))) Fail("%s is no O3DE project: it has no project.json.", project);

    if (withSbox && (sboxSource || !HasSbox())) ImportSbox(sboxSource, "net10.0");
    Remove(runtime);
    BuildManaged("OpenCry.Managed", runtime);
    if (withSbox)
    {
        BuildManaged("OpenCry.Sandbox", runtime);
        BuildManaged("OpenCry.UI", runtime);
    }
    WriteCMake();

    if (engine)
    {
        const char *samples = Format("%s/Samples/Scripts", GemFolder()), *scripts = Format("%s/Scripts/CSharp", project);
        AddToProject("OpenCryBridge", engine, project);
        /* Shows the panels, so it has no use without the s&box libraries. */
        if (withSbox) AddToProject("OpenCryBridgeUi", engine, project);
        AddToProject("OpenCryCommunity", engine, project);
        if (withSbox && !IsFolder(scripts))
        {
            Names files = ListFiles(samples);
            size_t i;
            for (i = 0; i < files.count; ++i) Copy(Format("%s/%s", samples, files.items[i]), Format("%s/%s", scripts, files.items[i]));
            printf("Sample scripts are in %s\n", scripts);
        }
    }
    printf("Done. Build your O3DE project, then add a 'C# Script' component to an entity.\n");
}
