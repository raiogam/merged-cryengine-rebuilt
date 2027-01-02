/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * Converts an s&box .scene or .prefab source file into an O3DE .prefab.
 *
 * Kept: the object tree, names, transforms, which objects and scripts start disabled, and your own C#
 * components with their simple values. Built-in s&box components have no direct match here. They are
 * listed in <output>.report.json with their original data, so nothing is lost silently. Only convert
 * content that you may use.
 */
#include "ocb.h"

#include <math.h>
#include <stdlib.h>

#define INCH 0.0254
#define DEGREES (180.0 / 3.14159265358979323846)
#define TRANSFORM "{27F1E1A1-8D9D-4C3B-BD3A-AFB9762449C0} TransformComponent"

/* From s&box's GameObjectFlags. */
enum
{
    FLAG_EDITOR_ONLY = 2048,
    FLAG_ABSOLUTE = 4096
};

static const char* const editorComponents[] = {
    "EditorDisabledCompositionComponent", "EditorEntityIconComponent",          "EditorEntitySortComponent",
    "EditorInspectorComponent",           "EditorLockComponent",                "EditorOnlyEntityComponent",
    "EditorPendingCompositionComponent",  "EditorVisibilityComponent",
};
/* Fields that s&box adds to every component. */
static const char* const bookkeeping[] = {
    "Flags",
    "OnComponentDestroy",
    "OnComponentDisabled",
    "OnComponentEnabled",
    "OnComponentFixedUpdate",
    "OnComponentStart",
    "OnComponentUpdate",
};

typedef struct Converter
{
    const char* scriptType;
    Json* entities;
    Json* unmapped;
} Converter;

/* The same text always gives the same 63-bit id, so converting twice makes no spurious changes. */
static uint64_t StableId(const char* text)
{
    uint8_t digest[32];
    uint64_t id = 0;
    int i;
    Sha256(text, strlen(text), digest);
    for (i = 0; i < 8; ++i) id = id << 8 | digest[i];
    id >>= 1;
    return id ? id : 1;
}

static const char* EntityKey(const char* kind, const char* guid)
{
    return Format("Entity_[%s]", JsonId(StableId(Format("%s/%s", kind, guid)))->text);
}

/* The text, or NULL when it is missing, empty or something else. */
static const char* TextOf(const Json* value)
{
    return value && value->kind == JSON_STRING && *value->text ? value->text : NULL;
}

static bool IsSet(const Json* value)
{
    if (!value || value->kind == JSON_NULL || value->kind == JSON_FALSE) return false;
    if (value->kind == JSON_STRING) return *value->text != 0;
    if (value->kind == JSON_NUMBER) return strtod(value->text, NULL) != 0;
    return value->kind == JSON_TRUE || value->first;
}

static void Note(Converter* converter, const char* path, const char* what, const Json* data)
{
    Json* note = JsonAppend(converter->unmapped, JsonNew(JSON_OBJECT));
    JsonPut(note, "object", JsonString(path));
    JsonPut(note, "what", JsonString(what));
    JsonPut(note, "data", data ? data : JsonNew(JSON_NULL));
}

/* Numbers in a text, such as "1,0,2.5". The values stay as they are when the text has anything else. */
static bool ReadNumbers(const Json* value, double* values, int count)
{
    const char* at = TextOf(value);
    double read[4];
    int i;
    for (i = 0; at && i < count; ++i)
    {
        char* end;
        read[i] = strtod(at, &end);
        if (end == at || !isfinite(read[i]) || *end != (i + 1 < count ? ',' : 0)) return false;
        at = end + 1;
    }
    if (at) memcpy(values, read, (size_t)count * sizeof(double));
    return at || !IsSet(value);
}

static Json* Numbers(const double* values, int count)
{
    Json* array = JsonNew(JSON_ARRAY);
    int i;
    for (i = 0; i < count; ++i) JsonAppend(array, JsonNumber(values[i]));
    return array;
}

/* A rotation, already in O3DE's axes, as the X, Y and Z degrees that O3DE stores: R = Rx * Ry * Rz. */
static void EulerDegrees(const double rotation[4], double degrees[3])
{
    double x = rotation[0], y = rotation[1], z = rotation[2], w = rotation[3], size = sqrt(x * x + y * y + z * z + w * w), sinY;
    if (size == 0) size = 1;
    x /= size;
    y /= size;
    z /= size;
    w /= size;
    sinY = fmax(-1, fmin(1, 2 * (x * z + w * y)));
    if (fabs(sinY) > 0.999999) /* looking straight along X: only the sum of the other two is defined */
    {
        degrees[0] = atan2(2 * (y * z + w * x), 1 - 2 * (x * x + z * z)) * DEGREES;
        degrees[1] = sinY < 0 ? -90 : 90;
        degrees[2] = 0;
        return;
    }
    degrees[0] = atan2(2 * (w * x - y * z), 1 - 2 * (x * x + y * y)) * DEGREES;
    degrees[1] = asin(sinY) * DEGREES;
    degrees[2] = atan2(2 * (w * z - x * y), 1 - 2 * (y * y + z * z)) * DEGREES;
}

static Json* ConvertTransform(Converter* converter, const Json* object, const char* path)
{
    static const char* const fields[] = { "Position", "Rotation", "Scale" };
    double values[3][4] = { { 0, 0, 0 }, { 0, 0, 0, 1 }, { 1, 1, 1 } };
    const double *position = values[0], *rotation = values[1], *scale = values[2];
    double metres[3], turned[4], degrees[3];
    Json* transform = JsonNew(JSON_OBJECT);
    int i;
    for (i = 0; i < 3; ++i)
    {
        const Json* value = JsonGet(object, fields[i]);
        if (!ReadNumbers(value, values[i], i == 1 ? 4 : 3)) Note(converter, path, Format("%s is not readable", fields[i]), value);
    }
    /* Inches, X forward, Y left -> metres, Y forward, X right. */
    metres[0] = (0 - position[1]) * INCH; /* unlike -x this never gives -0 */
    metres[1] = position[0] * INCH;
    metres[2] = position[2] * INCH;
    turned[0] = -rotation[1];
    turned[1] = rotation[0];
    turned[2] = rotation[2];
    turned[3] = rotation[3];
    EulerDegrees(turned, degrees);
    JsonPut(transform, "Translate", Numbers(metres, 3));
    JsonPut(transform, "Rotate", Numbers(degrees, 3));
    JsonPut(transform, "UniformScale", JsonNumber((scale[0] + scale[1] + scale[2]) / 3));
    if (fmax(scale[0], fmax(scale[1], scale[2])) - fmin(scale[0], fmin(scale[1], scale[2])) > 1e-4)
    {
        Note(converter, path, "non-uniform scale averaged", Numbers(scale, 3));
    }
    return transform;
}

typedef struct Components
{
    Json* json;
    const char* entity;
    int count;
} Components;

static Json* AddComponent(Components* components, const char* type)
{
    Json* id = JsonId(StableId(Format("%s/%s/%d", components->entity, type, components->count++)));
    Json* component = JsonPut(components->json, Format("Component_[%s]", id->text), JsonNew(JSON_OBJECT));
    JsonPut(component, "$type", JsonString(type));
    JsonPut(component, "Id", id);
    return component;
}

/* What every entity has in a prefab. */
static Components StandardComponents(const char* entity, const char* parent, const Json* transform, const Json* children, bool editorOnly)
{
    Components components = { 0 };
    Json* component;
    size_t i;
    components.json = JsonNew(JSON_OBJECT);
    components.entity = entity;
    for (i = 0; i < COUNT(editorComponents); ++i)
    {
        const char* type = editorComponents[i];
        component = AddComponent(&components, type);
        if (children->first && strcmp(type, "EditorEntitySortComponent") == 0) JsonPut(component, "Child Entity Order", children);
        if (editorOnly && strcmp(type, "EditorOnlyEntityComponent") == 0) JsonPut(component, "IsEditorOnly", JsonNew(JSON_TRUE));
    }
    component = AddComponent(&components, TRANSFORM);
    JsonPut(component, "Parent Entity", JsonString(parent));
    if (transform) JsonPut(component, "Transform Data", transform);
    return components;
}

static void ConvertComponent(Converter* converter, const Json* source, const char* path, Components* components)
{
    const char* type = TextOf(JsonGet(source, "__type"));
    const Json *enabled = JsonGet(source, "__enabled"), *field;
    Json *values, *script;
    if (!type || StartsWith(type, "Sandbox.") || StartsWith(type, "Editor."))
    {
        Note(converter, path, Format("component %s", type ? type : "without a type"), source);
        return;
    }
    values = JsonNew(JSON_OBJECT);
    if (enabled && enabled->kind == JSON_FALSE) JsonPut(values, "Enabled", JsonString("false"));
    for (field = source->first; field; field = field->next)
    {
        if (StartsWith(field->key, "__") || HasName(bookkeeping, COUNT(bookkeeping), field->key)) continue;
        switch (field->kind)
        {
        case JSON_NULL: break;
        case JSON_TRUE: JsonPut(values, field->key, JsonString("true")); break;
        case JSON_FALSE: JsonPut(values, field->key, JsonString("false")); break;
        case JSON_NUMBER:
        case JSON_STRING: JsonPut(values, field->key, JsonString(field->text)); break;
        default: Note(converter, path, Format("%s.%s", type, field->key), field); break;
        }
    }
    /* The Editor stores runtime-only components inside this wrapper. */
    script = JsonPut(AddComponent(components, "GenericComponentWrapper"), "m_template", JsonNew(JSON_OBJECT));
    JsonPut(script, "$type", JsonString(converter->scriptType));
    JsonPut(script, "Class", JsonString(type));
    JsonPut(script, "Properties", values);
}

/* Returns the key of the new entity. */
static const char* ConvertObject(Converter* converter, const Json* object, const char* parent, const char* path, bool active)
{
    const Json *source = JsonGet(object, "__Prefab"), *tags = JsonGet(object, "Tags"), *flag = JsonGet(object, "Flags"), *item;
    const char* name = TextOf(JsonGet(object, "Name"));
    const char* prefab = TextOf(source && source->kind == JSON_OBJECT ? JsonGet(source, "Path") : source);
    const char *guid = TextOf(JsonGet(object, "__guid")), *key;
    long flags = flag && flag->kind == JSON_NUMBER ? strtol(flag->text, NULL, 10) : 0;
    Json *children = JsonNew(JSON_ARRAY), *transform, *entity;
    Components components;

    if (!name) name = Stem(prefab ? prefab : "Object");
    path = Format("%s/%s", path, name);
    if (!guid) guid = path;
    key = EntityKey("entity", guid);
    if (JsonGet(converter->entities, key)) key = EntityKey("entity", Format("%s#%d", guid, JsonCount(converter->entities)));

    transform = ConvertTransform(converter, object, path);
    if (IsSet(source))
    {
        const Json* changes = JsonGet(object, "__PrefabInstancePatch");
        Json* data = JsonNew(JSON_OBJECT);
        JsonPut(data, "prefab", source);
        JsonPut(data, "changes", changes ? changes : JsonNew(JSON_NULL));
        Note(converter, path, "nested prefab instance", data);
    }
    if (IsSet(tags)) Note(converter, path, "tags", tags);
    if (flags & FLAG_ABSOLUTE) Note(converter, path, "ignored the transform of its parent", NULL);
    item = JsonGet(object, "Enabled");
    if (item && item->kind == JSON_FALSE)
    {
        active = false;
        Note(converter, path, "starts inactive, with its children", NULL);
    }

    entity = JsonPut(converter->entities, key, JsonNew(JSON_OBJECT)); /* parents stay ahead of children */
    item = JsonGet(object, "Children");
    for (item = item ? item->first : NULL; item; item = item->next)
    {
        JsonAppend(children, JsonString(ConvertObject(converter, item, key, path, active)));
    }
    components = StandardComponents(key, parent, transform, children, (flags & FLAG_EDITOR_ONLY) != 0);
    item = JsonGet(object, "Components");
    for (item = item ? item->first : NULL; item; item = item->next) ConvertComponent(converter, item, path, &components);

    JsonPut(entity, "Id", JsonString(key));
    JsonPut(entity, "Name", JsonString(name));
    if (!active) JsonPut(entity, "IsRuntimeActive", JsonNew(JSON_FALSE));
    JsonPut(entity, "Components", components.json);
    return key;
}

static const char* ScriptType(void)
{
    Text header = Load(Format("%s/Code/Include/OpenCryBridge/OpenCryBridgeTypeIds.h", GemFolder()));
    const char* id = strstr(header.data, "CSharpScriptComponentTypeId = \"{");
    if (!id) Fail("OpenCryBridgeTypeIds.h has no id for the C# Script component.");
    return Format("%.38s CSharpScriptComponent", strchr(id, '{'));
}

Json* ConvertScene(const Json* scene, const char* name, Json* unmapped)
{
    Converter converter = { 0 };
    const Json *objects = JsonGet(scene, "GameObjects"), *root = JsonGet(scene, "RootObject"), *object;
    const char *guid = TextOf(JsonGet(scene, "__guid")), *key;
    Json *children = JsonNew(JSON_ARRAY), *prefab, *container;
    Components components;
    if (!objects && !root) return NULL;

    converter.scriptType = ScriptType();
    converter.entities = JsonNew(JSON_OBJECT);
    converter.unmapped = unmapped;
    key = EntityKey("container", guid ? guid : name);
    if (objects)
    {
        for (object = objects->first; object; object = object->next)
        {
            JsonAppend(children, JsonString(ConvertObject(&converter, object, key, "", true)));
        }
    }
    else
    {
        JsonAppend(children, JsonString(ConvertObject(&converter, root, key, "", true)));
    }
    components = StandardComponents(key, "", NULL, children, false);
    AddComponent(&components, "EditorPrefabComponent");

    prefab = JsonNew(JSON_OBJECT);
    container = JsonPut(prefab, "ContainerEntity", JsonNew(JSON_OBJECT));
    JsonPut(container, "Id", JsonString(key));
    JsonPut(container, "Name", JsonString(name));
    JsonPut(container, "Components", components.json);
    JsonPut(prefab, "Entities", converter.entities);
    return prefab;
}

void ConvertSceneFile(const char* source, const char* output)
{
    Text text = Load(source), written = { 0 }, notes = { 0 };
    const char *error = "it is no s&box scene or prefab: it has neither GameObjects nor RootObject", *slash = strrchr(output, '/');
    Json *unmapped = JsonNew(JSON_ARRAY), *scene, *prefab = NULL;
    char* report = Format("%.*s%s.report.json", slash ? (int)(slash - output + 1) : 0, output, Stem(output));
    if (IsFile(output) || IsFolder(output)) Fail("%s already exists.", output);
    scene = ReadJson(WithoutMark(text.data), &error);
    if (scene) prefab = ConvertScene(scene, Stem(output), unmapped);
    if (!prefab) Fail("%s: %s", source, error);
    WriteJson(&written, prefab, 4);
    Save(output, &written);
    WriteJson(&notes, unmapped, 2);
    Save(report, &notes);
    printf("%d entities written. %d items need attention: %s\n", JsonCount(JsonGet(prefab, "Entities")), JsonCount(unmapped), report);
}
