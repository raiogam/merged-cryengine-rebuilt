/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * Fetches the MIT-licensed s&box libraries and makes them build without Source 2.
 *
 * The sources come from the official repository at a pinned commit and land in External/sbox. Only the
 * projects below are taken. Native binaries, game content and the closed ActionGraphs package never
 * get into the result.
 */
#include "ocb.h"

#include <ctype.h>

#define UPSTREAM "https://github.com/Facepunch/sbox-public"
#define COMMIT "2f513945c3b74b7c268329a4bbd220e1c2edd93d"
#define STYLES "game/core/styles" /* default stylesheets of the panel system */
#define NOTICES "game/thirdpartylegalnotices"

/* Projects that build with no native engine, and what each one gives an O3DE project. */
static const char* const projects[][2] = {
    { "Sandbox.System", "math, time, attributes, diagnostics, utilities" },
    { "Sandbox.Bind", "property binding" },
    { "Sandbox.Filesystem", "virtual file system and file watching" },
    { "Sandbox.Reflection", "type library" },
    { "Sandbox.Hotload", "object migration between assembly versions" },
    { "Sandbox.Layout", "flexbox and grid layout" },
    { "Sandbox.Navigation", "navigation mesh, path queries, crowds" },
    { "Sandbox.Mounting", "content mounting interfaces" },
    { "Sandbox.Projects", "project file model" },
    { "Sandbox.CodeUpgrader", "Roslyn analyzers that migrate old API use" },
    { "Sandbox.Generator", "source generators" },
    { "Sandbox.Razor", "Razor UI compiler" },
    { "Sandbox.Compiling", "runtime C# compilation" },
    { "Sandbox.Services.Public", "service data models" },
    { "Microsoft.AspNetCore.Components", "Razor component contracts" },
    { "Sandbox.Services", "service clients and serializers" },
    { "Sandbox.SolutionGenerator", "IDE project files for scripts" },
    { "Sandbox.ContentBuild", "content dependency tracking" },
    { "ThirdParty/Topten.RichTextKit", "text shaping and layout" },
    { "Borealis", "managed scene renderer: visibility, lighting, frame recording" },
    { "Borealis.Vulkan", "Vulkan device layer" },
    { "Borealis.Content", "render content interfaces" },
    { "Borealis.Shaders", "shader descriptions" },
    { "Borealis.ShaderRuntime", "shader loading at run time" },
    { "Borealis.Drawing", "2D drawing" },
    { "Borealis.Sdl", "SDL windows and input" },
    { "Borealis.Slang", "Slang shader compilation" },
    { "Borealis.Source2", "file format readers" },
    { "Sandbox.Graphics", "images, text, SVG and 2D painting" },
    { "Sandbox.UI", "panels, stylesheets, Razor interface" },
    { "Sandbox.Desktop", "desktop windows for panels" },
    { "Borealis.Backend", "joins the renderer to the Vulkan device" },
};
static const char* const sharedFiles[] = { "Directory.Packages.props", "CompiledUI.Targets" };

static const char* const textFiles[] = {
    ".cs",    ".csproj", ".props",        ".targets", ".tt",        ".md",  ".txt",  ".json",
    ".razor", ".resx",   ".editorconfig", ".shipped", ".unshipped", ".xml", ".scss",
};

/* Edits to imported C#, needed because the code was written for a newer compiler. Each must match exactly once. */
static const struct
{
    const char *file, *old, *with;
} patches[] = {
    { "Borealis.Shaders/SpirvReflection.cs", "MemoryMarshal.Cast<byte, uint>( bytes );", "MemoryMarshal.Cast<byte, uint>( bytes.AsSpan() );" },
    /* .NET 10 has no incremental zlib decoder, so the chunks are joined and inflated at the end. */
    { "Borealis.Source2/Compression/Png.cs", "new ZLibDecoder()", "new DeferredZLibDecoder()" },
    { "Borealis.Source2/Compression/Png.cs",
      "status = inflater.Decompress( body, filtered.Span.Slice( inflated, expected + 1 - inflated ), out _, out var written );",
      "inflater.Append( body );" },
    { "Borealis.Source2/Compression/Png.cs", "inflated += written;", "" },
    { "Borealis.Source2/Compression/Png.cs",
      "if ( status == OperationStatus.InvalidData ) throw new InvalidDataException( \"PNG data is corrupt\" );", "" },
    { "Borealis.Source2/Compression/Png.cs", "if ( colorType == 3 && palette is null ) throw",
      "if ( !filtered.IsNull ) status = inflater.Finish( filtered.Span[..(expected + 1)], out inflated );\n"
      "\t\tif ( status == OperationStatus.InvalidData ) throw new InvalidDataException( \"PNG data is corrupt\" );\n"
      "\t\tif ( colorType == 3 && palette is null ) throw" },
};

/* The panel system takes its host services through internal hooks, which OpenCry.UI fills in. */
static const char* const openToHost[] = { "Sandbox.System", "Sandbox.Filesystem", "Sandbox.Reflection", "Sandbox.Graphics", "Sandbox.UI" };
static const char* const needsNet11[] = { "Borealis.Slang", "Borealis.Source2" };

static const char* Target(void)
{
    return Format("%s/External/sbox", GemFolder());
}

/* "ThirdParty/Topten.RichTextKit" gives "Topten.RichTextKit". */
static const char* ShortName(const char* project)
{
    const char* slash = strrchr(project, '/');
    return slash ? slash + 1 : project;
}

static const char* ProjectFile(const char* project)
{
    return Format("%s/%s.csproj", project, ShortName(project));
}

bool HasSbox(void)
{
    return IsFile(Format("%s/IMPORT.json", Target()));
}

/* ---------- taking the sources ---------- */

static void Fetch(const char* into)
{
    Names checkout = { 0 };
    size_t i;
    printf("Fetching %s at %.12s\n", UPSTREAM, COMMIT);
    MustRun(NULL, ARGUMENTS("git", "init", "-q", into));
    MustRun(into, ARGUMENTS("git", "remote", "add", "origin", UPSTREAM));
    AddName(&checkout, "git");
    AddName(&checkout, "sparse-checkout");
    AddName(&checkout, "set");
    AddName(&checkout, "--no-cone");
    for (i = 0; i < COUNT(projects); ++i) AddName(&checkout, Format("/engine/%s/", projects[i][0]));
    for (i = 0; i < COUNT(sharedFiles); ++i) AddName(&checkout, Format("/engine/%s", sharedFiles[i]));
    AddName(&checkout, "/LICENSE.md");
    AddName(&checkout, "/" NOTICES "/");
    AddName(&checkout, "/" STYLES "/");
    AddName(&checkout, NULL);
    MustRun(into, checkout.items);
    MustRun(into, ARGUMENTS("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT));
    /* Git for Windows would change the line ends. */
    MustRun(into, ARGUMENTS("git", "-c", "core.autocrlf=false", "checkout", "-q", "FETCH_HEAD"));
}

/* Binary files that are needed and have a known open origin: Unicode tables of RichTextKit (Apache-2.0). */
static bool IsUnicodeTable(const char* path)
{
    static const char folder[] = "ThirdParty/Topten.RichTextKit/Resources/";
    return StartsWith(path, folder) && !strchr(path + strlen(folder), '/') && EndsWith(path, ".trie");
}

static bool IsText(const char* path, const Text* data)
{
    const char *name = strrchr(path, '/'), *end;
    char *lower, *at;
    if (memchr(data->data, 0, data->size)) return false;
    name = name ? name + 1 : path;
    end = strrchr(name, '.');
    if (!end) return false;
    lower = Format("%s", end);
    for (at = lower; *at; ++at) *at = (char)tolower((unsigned char)*at);
    return HasName(textFiles, COUNT(textFiles), lower);
}

/* Copies a file, or the files of a folder, from below root to below into. */
static void Take(const char* root, const char* item, const char* into, Json* hashes, Json* skipped)
{
    Names files = { 0 };
    size_t i;
    bool folder = IsFolder(Format("%s/%s", root, item));
    if (folder) files = ListFiles(Format("%s/%s", root, item));
    else AddName(&files, "");
    for (i = 0; i < files.count; ++i)
    {
        const char* path = folder ? Format("%s/%s", item, files.items[i]) : item;
        const char* inside = Format("/%s", path);
        Text data, hex = { 0 };
        uint8_t digest[32];
        int j;
        if (strstr(inside, "/bin/") || strstr(inside, "/obj/")) continue;
        data = Load(Format("%s/%s", root, path));
        if (!IsText(path, &data) && !IsUnicodeTable(path))
        {
            JsonAppend(skipped, JsonString(path));
            continue;
        }
        Save(Format("%s/%s", into, path), &data);
        Sha256(data.data, data.size, digest);
        for (j = 0; j < 32; ++j) Add(&hex, "%02x", digest[j]);
        JsonPut(hashes, path, JsonString(hex.data));
    }
}

/* ---------- changing the projects ---------- */

/* Takes out every line that has both texts, the second one behind the first. */
static void RemoveLines(Text* text, const char* first, const char* second)
{
    Text result = { 0 };
    char *line = text->data, *next;
    for (; *line; line = next)
    {
        char end, *found;
        next = strchr(line, '\n');
        next = next ? next + 1 : line + strlen(line);
        end = *next;
        *next = 0;
        found = strstr(line, first);
        if (!found || !strstr(found + strlen(first), second)) AddBytes(&result, line, (size_t)(next - line));
        *next = end;
    }
    *text = result;
}

/* Takes out <name>...</name>. */
static void RemoveElement(Text* text, const char* name)
{
    const char *open = Format("<%s>", name), *close = Format("</%s>", name);
    char* start;
    while ((start = strstr(text->data, open)) != NULL)
    {
        char* end = strstr(start, close);
        if (!end) return;
        end += strlen(close);
        memmove(start, end, strlen(end) + 1);
        text->size -= (size_t)(end - start);
    }
}

/* Moves the projects to this .NET version and cuts the closed dependency. */
static void Adapt(const char* engine, const char* framework)
{
    static const char gemProject[] = "    <ProjectReference Include=\"$(OpenCryGem)/Managed/%s/%s.csproj\" />\n";
    Text shared = { 0 };
    size_t i;
    for (i = 0; i < COUNT(patches); ++i)
    {
        const char *file = patches[i].file, *old = patches[i].old, *path = Format("%s/%s", engine, file);
        Text text = Load(path);
        if (Replace(&text, old, patches[i].with) != 1) Fail("%s no longer matches the patch for: %s", file, old);
        Save(path, &text);
    }
    for (i = 0; i < COUNT(projects); ++i)
    {
        const char *name = projects[i][0], *path = Format("%s/%s", engine, ProjectFile(name));
        Text text = { 0 }, extra = { 0 }, result = { 0 };
        char *last = NULL, *found;
        bool usesGraphs;
        Add(&text, "%s", WithoutMark(Load(path).data));
        usesGraphs = strstr(text.data, "Facepunch.ActionGraphs") != NULL;
        Replace(&text, "\r\n", "\n");
        RemoveLines(&text, "PackageReference Include=\"Facepunch.", "\"");
        /* Embedded files left out because their origin is not documented. Readers that need one report an error. */
        RemoveLines(&text, "<EmbeddedResource Include=\"", ".zdict\"");
        Replace(&text, "net11.0", framework);
        Replace(&text, "<LangVersion>latest</LangVersion>", "<LangVersion>preview</LangVersion>");
        Replace(&text, "<LangVersion>15</LangVersion>", "<LangVersion>preview</LangVersion>");
        /* Compiler warnings differ between SDK versions, so they must not stop the import. */
        RemoveElement(&text, "TreatWarningsAsErrors");
        /* The interop code generator is a separate tool; these projects do not need its output. */
        RemoveLines(&text, "<Import Project=\"", "CodeGen.Targets\"");
        /* Keep every output inside the project folder. */
        RemoveElement(&text, "OutputPath");

        if (usesGraphs) Add(&extra, gemProject, "OpenGraph.Metadata", "OpenGraph.Metadata");
        if (HasName(needsNet11, COUNT(needsNet11), name) && strcmp(framework, "net10.0") == 0)
        {
            Add(&extra, gemProject, "OpenCry.Net11", "OpenCry.Net11");
        }
        /* The adapter for the closed graph runtime. Script Canvas fills that role here. */
        if (strcmp(name, "Sandbox.Reflection") == 0) Add(&extra, "    <Compile Remove=\"TypeLibrary/NodeLibrary.cs\" />\n");
        if (HasName(openToHost, COUNT(openToHost), name)) Add(&extra, "    <InternalsVisibleTo Include=\"OpenCry.UI\" />\n");
        if (extra.size)
        {
            for (found = text.data; (found = strstr(found, "</Project>")) != NULL; ++found) last = found;
            if (!last) Fail("%s has no end.", path);
            AddBytes(&result, text.data, (size_t)(last - text.data));
            Add(&result, "  <ItemGroup>\n%s  </ItemGroup>\n%s", extra.data, last);
            text = result;
        }
        Save(path, &text);
    }
    Add(&shared, "<Project>\n  <PropertyGroup>\n"
                 "    <OpenCryGem>$([MSBuild]::NormalizeDirectory('$(MSBuildThisFileDirectory)../../..'))</OpenCryGem>\n"
                 "  </PropertyGroup>\n</Project>\n");
    Save(Format("%s/Directory.Build.props", engine), &shared);
}

void ImportSbox(const char* source, const char* framework)
{
    const char *target = Target(), *engine = Format("%s/engine", target), *download = Format("%s/External/download", GemFolder());
    Json *hashes = JsonNew(JSON_OBJECT), *skipped = JsonNew(JSON_ARRAY), *record = JsonNew(JSON_OBJECT), *list;
    Text commit = { 0 }, text = { 0 };
    Names notices;
    size_t i;
    if (IsFolder(target) && !HasSbox()) Fail("%s exists and was not made by this program. Move it first.", target);
    if (!source)
    {
        Remove(download);
        Fetch(download);
        source = download;
    }
    if (!strstr(Load(Format("%s/LICENSE.md", source)).data, "Permission is hereby granted, free of charge"))
    {
        Fail("LICENSE.md is not the expected MIT text. Review it before importing.");
    }
    if (Run(source, &commit, ARGUMENTS("git", "rev-parse", "HEAD")) != 0) Fail("%s is no Git checkout.", source);

    Remove(target);
    for (i = 0; i < COUNT(projects); ++i) Take(Format("%s/engine", source), projects[i][0], engine, hashes, skipped);
    for (i = 0; i < COUNT(sharedFiles); ++i) Take(Format("%s/engine", source), sharedFiles[i], engine, hashes, skipped);
    Take(source, STYLES, target, hashes, skipped);
    Copy(Format("%s/LICENSE.md", source), Format("%s/LICENSE.md", target));
    notices = ListFiles(Format("%s/" NOTICES, source));
    for (i = 0; i < notices.count; ++i)
    {
        Copy(Format("%s/" NOTICES "/%s", source, notices.items[i]), Format("%s/thirdpartylegalnotices/%s", target, notices.items[i]));
    }
    Adapt(engine, framework);

    JsonPut(record, "upstream", JsonString(UPSTREAM));
    JsonPut(record, "commit", JsonString(Format("%.*s", (int)strcspn(commit.data, "\r\n"), commit.data)));
    JsonPut(record, "license", JsonString("MIT"));
    JsonPut(record, "framework", JsonString(framework));
    list = JsonPut(record, "projects", JsonNew(JSON_OBJECT));
    for (i = 0; i < COUNT(projects); ++i) JsonPut(list, projects[i][0], JsonString(projects[i][1]));
    JsonPut(record, "skipped_non_text", skipped);
    list = JsonPut(record, "patched", JsonNew(JSON_ARRAY));
    for (i = 0; i < COUNT(patches); ++i)
    {
        if (i == 0 || strcmp(patches[i].file, patches[i - 1].file) != 0) JsonAppend(list, JsonString(patches[i].file));
    }
    JsonPut(record, "original_sha256", hashes);
    WriteJson(&text, record, 1);
    Save(Format("%s/IMPORT.json", target), &text); /* last, because it says that the import is complete */
    Remove(download);
    printf("Imported %d files, skipped %d others\n", JsonCount(hashes), JsonCount(skipped));
}

/* ---------- building all of them ---------- */

static bool IsWord(char character)
{
    return isalnum((unsigned char)character) || character == '_';
}

/* Finds the project and the message in a line such as "File.cs(1,2): error CS0103: No such name [/folder/Name.csproj]". */
static bool ReadError(const char* line, const char** project, const char** message)
{
    const char *error = strstr(line, "error "), *code = error ? error + 6 : NULL, *end = code, *bracket, *file, *name;
    while (end && IsWord(*end)) ++end;
    if (!error || end == code || !StartsWith(end, ": ")) return false;
    bracket = strstr(end, " [");
    file = bracket ? strstr(bracket, ".csproj") : NULL;
    if (!file) return false;
    for (name = file; name > bracket && (IsWord(name[-1]) || name[-1] == '.'); --name) {}
    *project = Format("%.*s", (int)(file - name), name);
    *message = Format("%.*s", (int)(bracket - code), code);
    return true;
}

static bool HasLibrary(const char* folder, const char* name)
{
    Names files = { 0 };
    size_t i;
    if (IsFolder(folder)) files = ListFiles(folder);
    for (i = 0; i < files.count; ++i)
    {
        if (strcmp(ShortName(files.items[i]), Format("%s.dll", name)) == 0) return true;
    }
    return false;
}

void BuildSbox(void)
{
    const char *engine = Format("%s/engine", Target()), *all = Format("%s/Imported.proj", engine), *log = Format("%s/build.log", engine);
    Text text = { 0 }, output = { 0 };
    Json* failed = JsonNew(JSON_OBJECT);
    char *line, *next;
    unsigned failures = 0;
    size_t i;
    if (!HasSbox()) Fail("The s&box sources are not here. Run \"ocb import-sbox\" first.");
    Add(&text, "<Project>\n  <ItemGroup>\n");
    for (i = 0; i < COUNT(projects); ++i) Add(&text, "    <P Include=\"%s\" />\n", ProjectFile(projects[i][0]));
    Add(&text, "  </ItemGroup>\n"
               "  <Target Name=\"Restore\"><MSBuild Projects=\"@(P)\" Targets=\"Restore\" /></Target>\n"
               "  <Target Name=\"Build\"><MSBuild Projects=\"@(P)\" Targets=\"Build\" BuildInParallel=\"true\""
               " Properties=\"Configuration=Release\" ContinueOnError=\"true\" /></Target>\n</Project>\n");
    Save(all, &text);
    MustRun(NULL, ARGUMENTS("dotnet", "msbuild", all, "-t:Restore", "-v:q", "-nologo"));
    Run(NULL, &output, ARGUMENTS("dotnet", "msbuild", all, "-t:Build", "-v:q", "-nologo", "-m"));
    Save(log, &output);

    for (line = output.data; *line; line = next)
    {
        const char *project, *message;
        next = strchr(line, '\n');
        if (next) *next++ = 0;
        else next = line + strlen(line);
        if (ReadError(line, &project, &message) && !JsonGet(failed, project)) JsonPut(failed, project, JsonString(message));
    }
    for (i = 0; i < COUNT(projects); ++i)
    {
        /* MSBuild skips a project silently when something it depends on failed. */
        const char *name = projects[i][0], *message = "";
        const Json* error = JsonGet(failed, ShortName(name));
        if (error) message = error->text;
        else if (!HasLibrary(Format("%s/%s/bin", engine, name), ShortName(name))) message = Format("no output, see %s", log);
        printf("  %-7s%s%s%s\n", *message ? "FAILED" : "ok", name, *message ? "  " : "", message);
        failures += *message != 0;
    }
    if (failures) Fail("%u of %u projects failed.", failures, (unsigned)COUNT(projects));
}
