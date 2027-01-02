/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Tests of the tool: the scene converter, adding Gems to a project, and the JSON and SHA-256 code below them. */
#include "../Tools/ocb.h"

#include <math.h>
#include <stdlib.h>

static int failures;

#define CHECK(condition) ((condition) ? (void)0 : (void)(++failures, printf("%s:%d: %s\n", __FILE__, __LINE__, #condition)))

static bool IsText(const Json* value, const char* text)
{
    return value && value->kind == JSON_STRING && strcmp(value->text, text) == 0;
}

static const char* Written(const Json* value)
{
    Text text = { 0 };
    if (!value) return "";
    WriteJson(&text, value, 2);
    return text.data;
}

static const Json* Read(const char* text)
{
    const char* error = "";
    const Json* value = ReadJson(text, &error);
    if (!value) printf("%s: %s\n", error, text);
    return value;
}

/* The same value, whatever the spaces. */
static bool Same(const Json* value, const char* expected)
{
    return strcmp(Written(value), Written(Read(expected))) == 0;
}

static const Json* At(const Json* value, int index)
{
    const Json* item = value ? value->first : NULL;
    while (item && index-- > 0) item = item->next;
    return item;
}

static double Number(const Json* value)
{
    return value && value->kind == JSON_NUMBER ? strtod(value->text, NULL) : NAN;
}

static bool Near(double left, double right, double distance)
{
    return fabs(left - right) < distance;
}

/* The component of an entity whose type ends like this. */
static const Json* Component(const Json* entity, const char* type, int index)
{
    const Json *components = JsonGet(entity, "Components"), *component = components ? components->first : NULL;
    for (; component; component = component->next)
    {
        if (EndsWith(JsonGet(component, "$type")->text, type) && index-- == 0) return component;
    }
    return NULL;
}

static const Json* Script(const Json* entity, int index)
{
    return JsonGet(Component(entity, "GenericComponentWrapper", index), "m_template");
}

static const Json* Convert(const char* scene, Json* unmapped)
{
    return ConvertScene(Read(scene), "Level", unmapped);
}

static void Multiply(const double a[4], const double b[4], double result[4])
{
    result[0] = a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1];
    result[1] = a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0];
    result[2] = a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3];
    result[3] = a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2];
}

/* Turns the degrees of the prefab back into a rotation, in the order O3DE uses for "Rotate": X, then Y, then Z. */
static void TestRotations(void)
{
    static const double rotations[][4] = {
        { 0, 0, 0, 1 },
        { 0.1, -0.2, 0.3, 0.9 },
        { 0.5, 0.5, -0.5, 0.5 },
        { 0, 0.70710678, 0, 0.70710678 },
        { 0.3, 0.6, 0.1, -0.7 },
        { 0, 0, 1, 0 },
        { 0.70710678, 0, 0, 0.70710678 },
        { -0.70710678, 0, 0, 0.70710678 },
    };
    size_t i;
    for (i = 0; i < COUNT(rotations); ++i)
    {
        const double *q = rotations[i], size = sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
        const char* text = Format("%.17g,%.17g,%.17g,%.17g", q[0], q[1], q[2], q[3]);
        const char* scene = Format("{\"GameObjects\": [{\"Name\": \"A\", \"Rotation\": \"%s\"}]}", text);
        const Json* entity = At(JsonGet(Convert(scene, JsonNew(JSON_ARRAY)), "Entities"), 0);
        const Json* rotate = JsonGet(JsonGet(Component(entity, "TransformComponent", 0), "Transform Data"), "Rotate");
        double turns[3][4] = { { 0 } }, both[4], all[4];
        int axis;
        for (axis = 0; axis < 3; ++axis)
        {
            double half = Number(At(rotate, axis)) * 3.14159265358979323846 / 360;
            turns[axis][axis] = sin(half);
            turns[axis][3] = cos(half);
        }
        Multiply(turns[0], turns[1], both);
        Multiply(both, turns[2], all);
        /* s&box looks along X with Y to the left, O3DE along Y with X to the right. */
        CHECK(Near(fabs((all[0] * -q[1] + all[1] * q[0] + all[2] * q[2] + all[3] * q[3]) / size), 1, 1e-5));
    }
}

static void TestScene(void)
{
    static const char scene[] =
        "{\"GameObjects\": [{"
        " \"__guid\": \"a\", \"Name\": \"Door\","
        " \"Position\": \"100,0,0\", \"Rotation\": \"0,0,0.70710678,0.70710678\", \"Scale\": \"1,1,4\","
        " \"Components\": ["
        "  {\"__type\": \"Door\", \"__guid\": \"c\", \"OpenAngle\": 90, \"Locked\": true,"
        "   \"OnComponentStart\": null, \"Sounds\": [\"x\"]},"
        "  {\"__type\": \"Sandbox.ModelRenderer\", \"Model\": \"door.vmdl\"}],"
        " \"Children\": [{\"__guid\": \"b\", \"Name\": \"Handle\", \"Position\": \"0,10,0\"}]}]}";
    Json* unmapped = JsonNew(JSON_ARRAY);
    const Json* prefab = Convert(scene, unmapped);
    const Json *door = At(JsonGet(prefab, "Entities"), 0), *handle = At(JsonGet(prefab, "Entities"), 1);
    const Json *placed = Component(door, "TransformComponent", 0), *data = JsonGet(placed, "Transform Data");
    const Json* order = JsonGet(Component(door, "EditorEntitySortComponent", 0), "Child Entity Order");
    CHECK(JsonCount(JsonGet(prefab, "Entities")) == 2);
    CHECK(IsText(JsonGet(door, "Name"), "Door") && IsText(JsonGet(handle, "Name"), "Handle"));
    CHECK(Near(Number(At(JsonGet(data, "Translate"), 0)), 0, 1e-7));
    CHECK(Near(Number(At(JsonGet(data, "Translate"), 1)), 2.54, 1e-7));
    CHECK(Near(Number(At(JsonGet(data, "Rotate"), 2)), 90, 1e-3));
    CHECK(Near(Number(JsonGet(data, "UniformScale")), 2, 1e-7));
    CHECK(IsText(JsonGet(placed, "Parent Entity"), JsonGet(JsonGet(prefab, "ContainerEntity"), "Id")->text));
    CHECK(IsText(JsonGet(Component(handle, "TransformComponent", 0), "Parent Entity"), JsonGet(door, "Id")->text));
    CHECK(Same(order, Format("[\"%s\"]", JsonGet(handle, "Id")->text)));
    CHECK(IsText(JsonGet(Script(door, 0), "Class"), "Door"));
    CHECK(Same(JsonGet(Script(door, 0), "Properties"), "{\"OpenAngle\": \"90\", \"Locked\": \"true\"}"));
    CHECK(JsonCount(unmapped) == 3);
    CHECK(IsText(JsonGet(At(unmapped, 0), "what"), "non-uniform scale averaged"));
    CHECK(IsText(JsonGet(At(unmapped, 1), "what"), "Door.Sounds"));
    CHECK(IsText(JsonGet(At(unmapped, 2), "what"), "component Sandbox.ModelRenderer"));
    /* Converting again changes nothing. */
    CHECK(strcmp(Written(prefab), Written(Convert(scene, JsonNew(JSON_ARRAY)))) == 0);
}

static void TestDisabled(void)
{
    static const char* const notes[] = { "tags", "starts inactive, with its children", "nested prefab instance" };
    Json* unmapped = JsonNew(JSON_ARRAY);
    const Json* entities = JsonGet(Convert(
        "{\"GameObjects\": ["
        " {\"__guid\": \"a\", \"Name\": \"Off\", \"Enabled\": false, \"Tags\": \"player\","
        "  \"Children\": [{\"__guid\": \"b\", \"Name\": \"Child\", \"Enabled\": true}]},"
        " {\"__guid\": \"c\", \"Name\": \"On\", \"Flags\": 2048,"
        "  \"Components\": [{\"__type\": \"A\", \"__enabled\": false}, {\"__type\": \"B\", \"__enabled\": true}]},"
        " {\"__guid\": \"d\", \"__Prefab\": \"prefabs/box.prefab\"}]}", unmapped), "Entities");
    const Json *off = At(entities, 0), *child = At(entities, 1), *on = At(entities, 2), *box = At(entities, 3);
    int i;
    CHECK(Same(JsonGet(off, "IsRuntimeActive"), "false") && Same(JsonGet(child, "IsRuntimeActive"), "false"));
    CHECK(!JsonGet(on, "IsRuntimeActive") && box && !JsonGet(box, "IsRuntimeActive"));
    CHECK(!JsonGet(Component(off, "EditorOnlyEntityComponent", 0), "IsEditorOnly"));
    CHECK(Same(JsonGet(Component(on, "EditorOnlyEntityComponent", 0), "IsEditorOnly"), "true"));
    CHECK(IsText(JsonGet(Script(on, 0), "Class"), "A") && Same(JsonGet(Script(on, 0), "Properties"), "{\"Enabled\": \"false\"}"));
    CHECK(IsText(JsonGet(Script(on, 1), "Class"), "B") && Same(JsonGet(Script(on, 1), "Properties"), "{}"));
    CHECK(IsText(JsonGet(box, "Name"), "box"));
    CHECK(JsonCount(unmapped) == (int)COUNT(notes));
    for (i = 0; i < (int)COUNT(notes); ++i) CHECK(IsText(JsonGet(At(unmapped, i), "what"), notes[i]));
}

static void TestOtherFiles(void)
{
    CHECK(Same(JsonGet(Convert("{\"GameObjects\": null}", JsonNew(JSON_ARRAY)), "Entities"), "{}"));
    CHECK(!Convert("{\"x\": 1}", JsonNew(JSON_ARRAY)));
    CHECK(!Convert("[1]", JsonNew(JSON_ARRAY)));
}

static void TestProject(void)
{
    /* What "ocb setup" does to the lists of O3DE, in the same way as O3DE's own programs. */
    static const struct
    {
        const char* before;
        const char* after;
    } folders[] = {
        { "{}", "{\"external_subdirectories\": [\"/Gems/Cry\"]}" },
        { "{\"x\": 1, \"external_subdirectories\": [\"/a\", \"/Gems/Cry\", \"/Gems/Cry2\"], \"y\": 2}",
          "{\"x\": 1, \"external_subdirectories\": [\"/Gems/Cry\", \"/a\", \"/Gems/Cry2\"], \"y\": 2}" },
    }, gems[] = {
        { "{\"project_name\": \"x\"}", "{\"project_name\": \"x\", \"gem_names\": [\"Cry\"]}" },
        { "{\"gem_names\": [\"Atom\", \"CryX\", \"Zeta\"], \"y\": 2}", "{\"gem_names\": [\"Atom\", \"Cry\", \"CryX\", \"Zeta\"], \"y\": 2}" },
        { "{\"gem_names\": [\"Cry\", \"Cry>=1.0\", {\"name\": \"Cry\", \"optional\": true}]}", "{\"gem_names\": [\"Cry\"]}" },
        { "{\"gem_names\": [{\"name\": \"Atom\", \"optional\": true}, {\"name\": \"Zeta\"}]}",
          "{\"gem_names\": [{\"name\": \"Atom\", \"optional\": true}, \"Cry\", {\"name\": \"Zeta\"}]}" },
        { "{\"gem_names\": [\"Zeta\", \"Atom\", \"Cry~=2.0\", \"B\", \"Cry\"]}", "{\"gem_names\": [\"Zeta\", \"Atom\", \"Cry\", \"B\"]}" },
    };
    size_t i;
    for (i = 0; i < COUNT(folders); ++i)
    {
        const char* error;
        Json* manifest = ReadJson(folders[i].before, &error);
        AddFolder(manifest, "/Gems/Cry");
        CHECK(Same(manifest, folders[i].after));
    }
    for (i = 0; i < COUNT(gems); ++i)
    {
        const char* error;
        Json* project = ReadJson(gems[i].before, &error);
        AddGem(project, "Cry");
        CHECK(Same(project, gems[i].after));
        AddGem(project, "Cry");
        CHECK(Same(project, gems[i].after));
    }
}

static void TestJson(void)
{
    /* What is written stays as it was: the order, the numbers and the characters. */
    static const char* const kept[] = {
        "{\n  \"b\": 1,\n  \"a\": [\n    -0.5,\n    1e-07,\n    123456789012345678901234567890,\n    null,\n    {},\n    []\n  ]\n}",
        "\"\\\"\\\\\\n\\t\\u0001\\u00e9\\u6f22\\ud83d\\ude00\"",
    };
    static const char* const broken[] = {
        "", "{", "[1,]", "{\"a\" 1}", "{'a': 1}", "[1] 2", "\"a", "\"\\x\"", "01", "1.", "+1", "tru", "\"\t\"",
    };
    static const struct
    {
        double value;
        const char* text;
    } numbers[] = {
        { 0.1, "0.1" },
        { 1, "1.0" },
        { -2.54, "-2.54" },
        { 1e16, "1e+16" },
        { 123456789.125, "123456789.125" },
        { 1.0 / 3, "0.3333333333333333" },
    };
    const char* error;
    size_t i;
    for (i = 0; i < COUNT(kept); ++i) CHECK(strcmp(Written(Read(kept[i])), kept[i]) == 0);
    for (i = 0; i < COUNT(broken); ++i)
    {
        error = NULL;
        CHECK(!ReadJson(broken[i], &error) && error);
    }
    for (i = 0; i < COUNT(numbers); ++i) CHECK(strcmp(JsonNumber(numbers[i].value)->text, numbers[i].text) == 0);
}

static void TestSha256(void)
{
    /* From FIPS 180-4, and one that ends where the length needs another block. */
    static const struct
    {
        const char* text;
        const char* digest;
    } examples[] = {
        { "", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" },
        { "abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" },
        { "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq", "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1" },
    };
    size_t i;
    int k;
    for (i = 0; i < COUNT(examples); ++i)
    {
        uint8_t digest[32];
        Text written = { 0 };
        Sha256(examples[i].text, strlen(examples[i].text), digest);
        for (k = 0; k < 32; ++k) Add(&written, "%02x", digest[k]);
        CHECK(strcmp(written.data, examples[i].digest) == 0);
    }
}

int main(int count, char** arguments)
{
    StartProgram(&count, &arguments);
    TestRotations();
    TestScene();
    TestDisabled();
    TestOtherFiles();
    TestProject();
    TestJson();
    TestSha256();
    printf("%d tool tests failed\n", failures);
    return failures != 0;
}
