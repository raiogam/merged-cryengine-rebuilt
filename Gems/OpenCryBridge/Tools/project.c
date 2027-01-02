/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * Adds the Gems to an O3DE project, as "o3de register" and "o3de enable-gem" do. Those are Python programs.
 * Two things differ. A Gem inside the folder of O3DE also goes into the list of the user and not into engine.json: no file
 * of O3DE changes, and projects without the Gems never see them. And the other names in project.json keep their order.
 */
#include "ocb.h"

#ifdef _WIN32
#define O3DE "scripts\\o3de.bat"
#else
#define O3DE "scripts/o3de.sh"
#endif

void AddFolder(Json* manifest, const char* folder)
{
    const Json *old = JsonGet(manifest, "external_subdirectories"), *item;
    Json* folders = JsonNew(JSON_ARRAY);
    JsonAppend(folders, JsonString(folder));
    for (item = old ? old->first : NULL; item; item = item->next)
    {
        if (item->kind != JSON_STRING || !SamePath(item->text, folder)) JsonAppend(folders, item);
    }
    JsonPut(manifest, "external_subdirectories", folders);
}

/* The list has names, and objects such as {"name": "Atom", "optional": true}. */
static const char* NameOf(const Json* item)
{
    if (item->kind == JSON_OBJECT) item = JsonGet(item, "name");
    return item && item->kind == JSON_STRING ? item->text : "";
}

/* A version can follow the name, as in "Atom>=1.2". */
static bool IsGem(const Json* item, const char* gem)
{
    const char* name = NameOf(item);
    size_t size = strcspn(name, " ~=!<>");
    return size == strlen(gem) && strncmp(name, gem, size) == 0;
}

void AddGem(Json* project, const char* gem)
{
    const Json *old = JsonGet(project, "gem_names"), *item;
    Json* names = JsonNew(JSON_ARRAY);
    bool listed = false, added = false;
    for (item = old ? old->first : NULL; item; item = item->next) listed = listed || IsGem(item, gem);
    for (item = old ? old->first : NULL; item; item = item->next)
    {
        if (!added && (listed ? IsGem(item, gem) : strcmp(NameOf(item), gem) > 0))
        {
            JsonAppend(names, JsonString(gem));
            added = true;
        }
        if (!IsGem(item, gem)) JsonAppend(names, item);
    }
    if (!added) JsonAppend(names, JsonString(gem));
    JsonPut(project, "gem_names", names);
}

static const char* ProjectPath(const char* project)
{
    return Format("%s/project.json", project);
}

static const char* ManifestPath(void)
{
    return Format("%s/.o3de/o3de_manifest.json", HomeFolder());
}

static Json* LoadObject(const char* path)
{
    const char* error = "it is no JSON object";
    Json* value = ReadJson(WithoutMark(Load(path).data), &error);
    if (!value || value->kind != JSON_OBJECT) Fail("%s: %s", path, error);
    return value;
}

/* A file without changes is left alone, so that O3DE does not configure the project again for nothing. */
static void SaveObject(const char* path, const Json* value)
{
    Text text = { 0 }, old = Load(path);
    WriteJson(&text, value, 4);
    Add(&text, "\n");
    if (strstr(old.data, "\r\n")) Replace(&text, "\n", "\r\n");
    if (strcmp(text.data, old.data) == 0) return;
    Save(path, &text);
    printf("Updated %s\n", path);
}

void CheckProject(const char* project)
{
    if (!IsFile(ProjectPath(project))) Fail("%s is no O3DE project: it has no project.json.", project);
    if (!IsFile(ManifestPath()))
    {
        Fail("%s does not exist. Run \"" O3DE " register --this-engine\" in the folder of O3DE first.", ManifestPath());
    }
    LoadObject(ProjectPath(project));
    LoadObject(ManifestPath());
}

void AddToProject(const char* project, const char* const* gems)
{
    Json *manifest = LoadObject(ManifestPath()), *settings = LoadObject(ProjectPath(project));
    for (; *gems; ++gems)
    {
        if (!IsFolder(FolderOf(*gems))) continue;
        AddFolder(manifest, FolderOf(*gems));
        AddGem(settings, *gems);
    }
    SaveObject(ManifestPath(), manifest);
    SaveObject(ProjectPath(project), settings);
}

void StopPython(const char* project)
{
    /* O3DE has a file like this for a program of its own: Registry/gem_autoload.serializecontexttools.setreg. */
    static const char setting[] =
        "// The Editor of O3DE does not start Python for this project. Delete this file to change that.\n"
        "{\n"
        "    \"O3DE\": {\n"
        "        \"Gems\": {\n"
        "            \"EditorPythonBindings\": { \"Targets\": { \"EditorPythonBindings.Editor\": { \"AutoLoad\": false } } },\n"
        "            \"PythonAssetBuilder\": { \"Targets\": { \"PythonAssetBuilder.Editor\": { \"AutoLoad\": false } } },\n"
        "            \"QtForPython\": { \"Targets\": { \"QtForPython.Editor\": { \"AutoLoad\": false } } }\n"
        "        }\n"
        "    }\n"
        "}\n";
    const char* path = Format("%s/Registry/without_python.editor.setreg", project);
    Text text = { 0 };
    Add(&text, "%s", setting);
    Save(path, &text);
    printf("Wrote %s\n", path);
}
