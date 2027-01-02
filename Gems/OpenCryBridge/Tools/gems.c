/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * How O3DE builds the Gems. O3DE reads nothing but CMake files, so this writes them from the tables below.
 * Every C and C++ file in the folder of a target belongs to it. "ocb test" needs no CMake.
 */
#include "ocb.h"

#include <ctype.h>

typedef enum Type
{
    TYPE_HEADERS,
    TYPE_MODULE,
    TYPE_EDITOR_MODULE
} Type;

typedef struct Target
{
    const char* name;
    Type type;
    const char* folder;
    const char* includes;
    const char* uses;
    const char* loadedBy; /* the variants of O3DE: Clients, Servers, Unified, Tools, Builders */
} Target;

#define EVERYWHERE "Clients Servers Unified Tools Builders"
#define WITH_A_SCREEN "Clients Unified Tools"

static const struct
{
    const char* name;
    Target targets[3];
    const char* empty; /* a variant that loads nothing */
} gems[] = {
    { "OpenCryBridge",
      { { "OpenCryBridge.API", TYPE_HEADERS, "Code/Include", "INTERFACE Code/Include", "INTERFACE AZ::AzCore", EVERYWHERE },
        { "OpenCryBridge", TYPE_MODULE, "Code/Source", "PUBLIC Code/Include PRIVATE Code/Source",
          "PUBLIC Gem::OpenCryBridge.API PRIVATE AZ::AzFramework Legacy::CryCommon ${CMAKE_DL_LIBS}", EVERYWHERE } },
      "" },
    { "OpenCryBridgeUi",
      { { "OpenCryBridgeUi", TYPE_MODULE, "Code/Source", "PRIVATE Code/Source",
          "PRIVATE AZ::AzCore AZ::AzFramework Legacy::CryCommon Gem::Atom_RPI.Public Gem::LyShine.Clients.API Gem::OpenCryBridge.API",
          WITH_A_SCREEN } },
      "" },
    { "OpenCryCommunity",
      { { "OpenCryCommunity", TYPE_MODULE, "Code/Source", "PRIVATE Code/Source",
          "PRIVATE AZ::AzCore AZ::AzFramework Gem::Atom_RPI.Public", WITH_A_SCREEN },
        { "OpenCryCommunity.Editor", TYPE_EDITOR_MODULE, "Code/Editor", "PRIVATE Code/Editor", "PRIVATE AZ::AzToolsFramework", "Tools" } },
      "Builders" /* without it the asset builders skip the shaders and passes of this Gem */ },
};

/* These include system headers that must not be merged with other sources. */
static const char* const alone[] = { "Host/DotNetHost.cpp", "Cry/CryServices.cpp", "OpenHeaders/OpenHeaders.c" };

/* Writes the list of source files that ly_add_target wants, and returns its path inside the Gem. */
static const char* WriteSources(const char* gem, const Target* target)
{
    const char* folder = target->folder + strlen("Code/");
    char *name = Format("%s", target->name), *at;
    Names files = ListFiles(Format("%s/%s", gem, target->folder));
    Text list = { 0 }, separate = { 0 };
    size_t i;
    for (at = name; *at; ++at) *at = (char)(*at == '.' ? '_' : tolower((unsigned char)*at));
    name = Format("Code/%s_files.cmake", name);
    Add(&list, "# Written by \"ocb cmake\".\nset(FILES\n");
    for (i = 0; i < files.count; ++i)
    {
        const char* file = files.items[i];
        if (!EndsWith(file, ".cpp") && !EndsWith(file, ".c") && !EndsWith(file, ".h") && !EndsWith(file, ".inl")) continue;
        Add(&list, "    %s/%s\n", folder, file);
        if (HasName(alone, COUNT(alone), file)) Add(&separate, "    %s/%s\n", folder, file);
    }
    Add(&list, ")\n");
    if (separate.size) Add(&list, "set(SKIP_UNITY_BUILD_INCLUSION_FILES\n%s)\n", separate.data);
    Save(Format("%s/%s", gem, name), &list);
    return name;
}

static void AddTarget(Text* text, const char* gem, const Target* target)
{
    static const char* const types[] = { "INTERFACE", "${PAL_TRAIT_MONOLITHIC_DRIVEN_MODULE_TYPE}", "GEM_MODULE" };
    Add(text,
        "ly_add_target(\n    NAME %s %s\n    NAMESPACE Gem\n    FILES_CMAKE %s\n"
        "    INCLUDE_DIRECTORIES %s\n    BUILD_DEPENDENCIES %s\n)\n\n",
        target->name, types[target->type], WriteSources(gem, target), target->includes, target->uses);
}

/* Each variant is a name for what it loads. Headers get a name of their own, for Gems that build on this one. */
static void AddVariant(Text* text, const char* gem, const Target* targets, const char* empty, const char* variant)
{
    Text loaded = { 0 };
    const Target* target;
    for (target = targets; target->name; ++target)
    {
        if (!strstr(target->loadedBy, variant)) continue;
        if (target->type != TYPE_HEADERS) Add(&loaded, " Gem::%s", target->name);
        else Add(text, "ly_create_alias(NAME %s.%s.API NAMESPACE Gem TARGETS Gem::%s)\n", gem, variant, target->name);
    }
    if (loaded.size) Add(text, "ly_create_alias(NAME %s.%s NAMESPACE Gem TARGETS%s)\n", gem, variant, loaded.data);
    else if (strcmp(variant, empty) == 0) Add(text, "ly_create_alias(NAME %s.%s NAMESPACE Gem)\n", gem, variant);
}

void WriteCMake(void)
{
    size_t i;
    for (i = 0; i < COUNT(gems); ++i)
    {
        const char *name = gems[i].name, *empty = gems[i].empty, *gem = FolderOf(name);
        const Target *targets = gems[i].targets, *target;
        Text text = { 0 };
        if (!IsFolder(gem)) continue;
        Add(&text,
            "# Written by \"ocb cmake\", because O3DE builds Gems with CMake. To change it, edit OpenCryBridge/Tools/gems.c.\n"
            "o3de_gem_setup(\"%s\")\n"
            "if(NOT PAL_PLATFORM_NAME MATCHES \"^(Linux|Windows)$\")\n    return()\nendif()\n\n", name);
        for (target = targets; target->name; ++target)
        {
            if (target->type != TYPE_EDITOR_MODULE) AddTarget(&text, gem, target);
        }
        AddVariant(&text, name, targets, empty, "Clients");
        AddVariant(&text, name, targets, empty, "Servers");
        AddVariant(&text, name, targets, empty, "Unified");
        Add(&text, "\nif(PAL_TRAIT_BUILD_HOST_TOOLS)\n");
        for (target = targets; target->name; ++target)
        {
            if (target->type == TYPE_EDITOR_MODULE) AddTarget(&text, gem, target);
        }
        AddVariant(&text, name, targets, empty, "Tools");
        AddVariant(&text, name, targets, empty, "Builders");
        Add(&text, "endif()\n\no3de_add_variant_dependencies_for_gem_dependencies(GEM_NAME %s VARIANTS " EVERYWHERE ")\n", name);
        Save(Format("%s/CMakeLists.txt", gem), &text);
        printf("Wrote the CMake files of %s\n", name);
    }
}
