/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include "ocb.h"

static const char help[] =
    "The tool of OpenCryBridge.\n"
    "\n"
    "ocb setup [--project <project> [--without-python]] [--without-sbox] [--sbox-source <checkout>]\n"
    "    Build the C# side and write the CMake files that O3DE reads. With --project, also add the Gems to that O3DE\n"
    "    project and copy the sample scripts. With --without-python, O3DE's Editor no longer starts its Python for that\n"
    "    project. The s&box sources come with the Gem in External/sbox. When that folder is missing, they are fetched\n"
    "    from GitHub first. --sbox-source imports them again from a checkout of sbox-public, --without-sbox builds only\n"
    "    the C# scripting itself.\n"
    "\n"
    "ocb cmake\n"
    "    Only write the CMake files. Needed after adding or removing a C++ file.\n"
    "\n"
    "ocb convert-scene <file.scene or file.prefab> <new.prefab>\n"
    "    Convert an s&box scene or prefab into an O3DE prefab.\n"
    "\n"
    "ocb headers --list\n"
    "ocb headers <names> or --all, with --apt [--run] or --vcpkg, and [--include-gpl]\n"
    "    Show the header catalog, or install the libraries behind the headers. --apt prints the command for Ubuntu and\n"
    "    Debian and --run also runs it, --vcpkg prints a vcpkg.json. GPL and AGPL libraries are left out unless you ask.\n"
    "    Closed SDKs are never installed.\n"
    "ocb headers --generate\n"
    "    Write Detect.h and Catalog.inl after a change in Headers/catalog.txt.\n"
    "\n"
    "ocb test\n"
    "    Build and run the tests that need no O3DE. Run \"ocb setup\" first.\n"
    "\n"
    "ocb import-sbox [--source <checkout>] [--framework net10.0] [--no-build] [--build-only]\n"
    "    Fetch the s&box sources again and build all 32 projects, also those that the Gem does not use.\n"
    "\n"
    "ocb pack <new.c>\n"
    "    Write the Gems as one C file that unpacks itself.\n";

typedef struct Arguments
{
    char** items;
    int count;
} Arguments;

static void TakeOut(Arguments* arguments, int index)
{
    for (--arguments->count; index < arguments->count; ++index) arguments->items[index] = arguments->items[index + 1];
}

static bool Flag(Arguments* arguments, const char* name)
{
    int i;
    for (i = 0; i < arguments->count; ++i)
    {
        if (strcmp(arguments->items[i], name) != 0) continue;
        TakeOut(arguments, i);
        return true;
    }
    return false;
}

/* Accepts "--name value" and "--name=value". Returns NULL when it is not there. */
static const char* Option(Arguments* arguments, const char* name)
{
    size_t size = strlen(name);
    int i;
    for (i = 0; i < arguments->count; ++i)
    {
        const char* value = arguments->items[i];
        if (!StartsWith(value, name) || (value[size] && value[size] != '=')) continue;
        TakeOut(arguments, i);
        if (value[size]) return value + size + 1;
        if (i == arguments->count) Fail("%s needs a value.", name);
        value = arguments->items[i];
        TakeOut(arguments, i);
        return value;
    }
    return NULL;
}

/* Call this after taking the options out. */
static void Expect(const Arguments* arguments, int count, const char* what)
{
    int i;
    for (i = 0; i < arguments->count; ++i)
    {
        if (StartsWith(arguments->items[i], "-")) Fail("Unknown option %s. See \"ocb help\".", arguments->items[i]);
    }
    if (count >= 0 && arguments->count != count) Fail("This command needs %s. See \"ocb help\".", what);
}

static void HeadersCommand(Arguments* arguments)
{
    HeaderChoice choice = { 0 };
    bool generate = Flag(arguments, "--generate"), list = Flag(arguments, "--list");
    choice.all = Flag(arguments, "--all");
    choice.gpl = Flag(arguments, "--include-gpl");
    choice.apt = Flag(arguments, "--apt");
    choice.vcpkg = Flag(arguments, "--vcpkg");
    choice.run = Flag(arguments, "--run");
    Expect(arguments, -1, NULL);
    choice.names = (const char* const*)arguments->items;
    choice.count = (size_t)arguments->count;
    if (generate) GenerateHeaders();
    else if (list) PrintHeaders();
    else if ((!choice.count && !choice.all) || choice.apt == choice.vcpkg) Fail("Give header names or --all, and one of --apt or --vcpkg.");
    else InstallHeaders(&choice);
}

int main(int count, char** items)
{
    Arguments arguments;
    const char* command;
    StartProgram(&count, &items);
    command = count > 1 ? items[1] : "help";
    arguments.items = items + 2;
    arguments.count = count > 2 ? count - 2 : 0;

    if (strcmp(command, "setup") == 0)
    {
        bool withSbox = !Flag(&arguments, "--without-sbox"), withPython = !Flag(&arguments, "--without-python");
        const char *source = Option(&arguments, "--sbox-source"), *project = Option(&arguments, "--project");
        Option(&arguments, "--engine"); /* had to be there as long as this used the Python programs of O3DE */
        Expect(&arguments, 0, "only options");
        if (!withPython && !project) Fail("--without-python needs --project.");
        Setup(withSbox, source, project, withPython);
    }
    else if (strcmp(command, "cmake") == 0)
    {
        Expect(&arguments, 0, "nothing else");
        WriteCMake();
    }
    else if (strcmp(command, "convert-scene") == 0)
    {
        Expect(&arguments, 2, "the s&box file and the name of the new prefab");
        ConvertSceneFile(arguments.items[0], arguments.items[1]);
    }
    else if (strcmp(command, "headers") == 0)
    {
        HeadersCommand(&arguments);
    }
    else if (strcmp(command, "test") == 0)
    {
        Expect(&arguments, 0, "nothing else");
        RunTests();
    }
    else if (strcmp(command, "import-sbox") == 0)
    {
        bool importOnly = Flag(&arguments, "--no-build"), buildOnly = Flag(&arguments, "--build-only");
        const char *source = Option(&arguments, "--source"), *framework = Option(&arguments, "--framework");
        Expect(&arguments, 0, "only options");
        if (!buildOnly) ImportSbox(source, framework ? framework : "net10.0");
        if (!importOnly) BuildSbox();
    }
    else if (strcmp(command, "pack") == 0)
    {
        Expect(&arguments, 1, "the name of the new file");
        PackGems(arguments.items[0]);
    }
    else if (strcmp(command, "help") == 0 || strcmp(command, "--help") == 0 || strcmp(command, "-h") == 0)
    {
        fputs(help, stdout);
    }
    else
    {
        Fail("Unknown command %s. See \"ocb help\".", command);
    }
    return 0;
}
