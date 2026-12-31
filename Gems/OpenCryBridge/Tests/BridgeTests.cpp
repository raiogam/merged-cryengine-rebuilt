// SPDX-License-Identifier: Apache-2.0 OR MIT
// Runs the real .NET runtime against a small fake world. No O3DE needed.
// Usage: BridgeTests <runtime directory> <sample scripts directory> [picture of the panel test, .pam]
#include "../Code/Source/Host/DotNetHost.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using OpenCryBridge::DotNetHost;

#if defined(__linux__)
// Qt and O3DE export the OpenSSL built into them, which must not replace the system's inside .NET. This program does the same.
#define OCB_FOREIGN(name) \
    extern "C" __attribute__((visibility("default"))) void name() { std::printf("FAIL: .NET called the program's " #name "\n"); std::fflush(stdout); std::abort(); }
OCB_FOREIGN(EVP_MD_CTX_new)
OCB_FOREIGN(EVP_MD_CTX_free)
OCB_FOREIGN(EVP_DigestInit_ex)
OCB_FOREIGN(EVP_sha256)
OCB_FOREIGN(BrotliDecoderCreateInstance)
#endif

static int g_failures = 0;
#define CHECK(condition) \
    do { if (!(condition)) { ++g_failures; std::printf("FAIL line %d: %s\n", __LINE__, #condition); } } while (0)

struct World
{
    struct Item { std::string name; OcbTransform transform; OcbVec3 velocity{}; OcbEntity parent = 0; };
    std::map<OcbEntity, Item> items;
    std::map<std::string, float> input;
    std::vector<std::string> errors, infos;
    int transformCalls = 0;
    std::vector<OcbVec3> lines, triangles;
    std::vector<std::string> commands;
    std::vector<uint8_t> overlay;
    OcbScreen screen{};
    int overlays = 0, captured = 0;
};
static World& W(void* context) { return *static_cast<World*>(context); }

static int32_t CopyOut(const std::string& text, char* buffer, int32_t capacity)
{
    if (buffer && capacity > 0)
    {
        const size_t count = std::min<size_t>(text.size(), capacity - 1);
        std::memcpy(buffer, text.data(), count);
        buffer[count] = 0;
    }
    return static_cast<int32_t>(text.size());
}

static OcbHostApi MakeHost(World& world)
{
    OcbHostApi api{};
    api.version = OCB_ABI_VERSION;
    api.size = sizeof(api);
    api.context = &world;
    api.log = [](void* c, int32_t level, const char* text) { (level == OCB_LOG_ERROR ? W(c).errors : W(c).infos).push_back(text); };
    api.execute_command = [](void*, const char*) { return 1; };
    api.get_cvar = [](void*, const char* name, char* b, int32_t n) { return std::string(name) == "long" ? CopyOut(std::string(1000, 'x'), b, n) : -1; };
    api.entity_exists = [](void* c, OcbEntity e) { return static_cast<int32_t>(W(c).items.count(e)); };
    api.entity_name = [](void* c, OcbEntity e, char* b, int32_t n) { auto i = W(c).items.find(e); return i == W(c).items.end() ? -1 : CopyOut(i->second.name, b, n); };
    api.entity_find = [](void* c, const char* name) -> OcbEntity { for (auto& [id, item] : W(c).items) if (item.name == name) return id; return 0; };
    api.entity_parent = [](void* c, OcbEntity e) -> OcbEntity { auto i = W(c).items.find(e); return i == W(c).items.end() ? 0 : i->second.parent; };
    api.get_transforms = [](void* c, const OcbEntity* e, OcbTransform* out, int32_t n) {
        ++W(c).transformCalls; int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { out[k] = i->second.transform; ++done; }
        return done; };
    api.set_transforms = [](void* c, const OcbEntity* e, const OcbTransform* in, int32_t n) {
        int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { i->second.transform = in[k]; ++done; }
        return done; };
    api.raycast = [](void*, OcbVec3 s, OcbVec3 d, float distance, OcbEntity ignore, OcbRayHit* hit) {
        *hit = { ignore + 1, { s.x + d.x * 2, s.y + d.y * 2, s.z + d.z * 2 }, { -d.x, -d.y, -d.z }, 2.0f };
        return distance > 2.0f ? 1 : 0; };
    api.get_velocity = [](void* c, OcbEntity e, OcbVec3* v) { *v = W(c).items[e].velocity; return 1; };
    api.set_velocity = [](void* c, OcbEntity e, OcbVec3 v) { W(c).items[e].velocity = v; return 1; };
    api.apply_impulse = [](void*, OcbEntity, OcbVec3) { return 1; };
    api.entity_create = [](void* c, const char* name, const OcbTransform* t) -> OcbEntity {
        const OcbEntity id = 1000 + W(c).items.size(); W(c).items[id] = { name, *t }; return id; };
    api.entity_destroy = [](void* c, OcbEntity e) { return static_cast<int32_t>(W(c).items.erase(e)); };
    api.entity_set_parent = [](void* c, OcbEntity e, OcbEntity parent) { W(c).items[e].parent = parent; return 1; };
    api.draw_lines = [](void* c, const OcbVec3* p, int32_t n, float, float, float, float) { W(c).lines.insert(W(c).lines.end(), p, p + n); };
    api.collect_triangles = [](void* c, OcbVec3, OcbVec3, OcbVec3* out, int32_t n) {
        const auto& all = W(c).triangles;
        std::copy_n(all.begin(), std::min<size_t>(n, all.size()), out); return static_cast<int32_t>(all.size()); };
    api.register_command = [](void* c, const char* name, const char*) { W(c).commands.push_back(name); return 1; };
    api.get_screen = [](void* c, OcbScreen* out) { *out = W(c).screen; return W(c).screen.width > 0 ? 1 : 0; };
    api.show_overlay = [](void* c, const uint8_t* p, int32_t w, int32_t h) {
        W(c).overlay.assign(p, p + (p ? size_t(w) * h * 4 : 0)); ++W(c).overlays; return 1; };
    api.capture_input = [](void* c, int32_t devices) { W(c).captured = devices; };
    api.get_input = [](void* c, const char* name) { return W(c).input[name]; };
    return api;
}

static void Write(const fs::path& file, const std::string& text) { std::ofstream(file, std::ios::binary) << text; }

static std::string Property(const OcbManagedApi& api, OcbInstance id, const char* name)
{
    char buffer[256] = "";
    return api.get_property(id, name, buffer, sizeof(buffer)) < 0 ? "<none>" : buffer;
}

static bool TickUntil(const OcbManagedApi& api, const std::function<bool()>& done)
{
    const auto limit = std::chrono::steady_clock::now() + std::chrono::seconds(20);
    while (std::chrono::steady_clock::now() < limit)
    {
        api.tick(0, 0);
        if (done()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    return false;
}

static const char* ProbeV1 = R"(
public enum Mode { Slow, Fast }
public class Probe : Component
{
    [Property] public int Version { get; set; } = 1;
    [Property] public int Awakes, Starts, Updates, Fixed, Reloads, Disables;
    [Property] public Vector3 Offset { get; set; }
    [Property] public Mode Mode { get; set; }
    [Property] public string Text { get; set; } = "";
    [Property] public bool Boom { get; set; }
    [Property] public string Result { get; set; } = "";
    private Probe _friend;
    private List<Probe> _old = new();
    protected override void OnAwake() { Awakes++; _old.Add(this); }
    protected override void OnStart() { Starts++; }
    protected override void OnUpdate()
    {
        Updates++;
        _friend = GameObject.Find("Friend").GetComponent<Probe>();
        if (Boom) throw new Exception("boom");
        if (Text == "move") { WorldPosition = new Vector3(100, 0, 0); WorldRotation = Rotation.FromYaw(90); Text = ""; }
        if (Text == "trace") { var hit = Trace(0, new Vector3(1000, 0, 0)); Result = $"{hit?.Position.x:0.0} {hit?.Normal.x:0}"; Text = ""; }
        if (Text == "cvar") { Result = (OpenCry.Engine.GetCVar("long")?.Length ?? -1) + " " + (OpenCry.Engine.GetCVar("none") == null); Text = ""; }
        if (Text == "velocity") { Velocity = new Vector3(100, 0, 0); Text = ""; }
        if (Text == "destroyfriend") { Result = _friend == null ? "null" : "found"; Text = ""; }
    }
    protected override void OnFixedUpdate() { Fixed++; Result = Time.Delta.ToString("0.000"); }
    protected override void OnDisabled() { Disables++; }
    protected override void OnReloaded() { Reloads++; Result = _friend == null ? "lost" : "friend v" + _friend.Code; }
    public int Code => 1;
}
)";

static std::string Replace(std::string text, const std::string& from, const std::string& to)
{
    const size_t at = text.find(from);
    return at == std::string::npos ? text : text.replace(at, from.size(), to);
}

static const char* Extras = R"(
public class Extras : Component
{
    [Property] public string Text { get; set; } = "";
    [Property] public string Result { get; set; } = "";
    [ConsoleCommand("spawn", Help = "Makes things")] static void Spawn(string name, int count = 1, string note = "") { for (var i = 0; i < count; i++) GameObject.Create(name + note); }
    [ConVar("speed")] public static float Speed { get; set; } = 3;
    protected override void OnUpdate()
    {
        if (Text == "spawn")
        {
            var made = GameObject.Create("Made", new Transform(new Vector3(100, 0, 0)));
            made.SetParent(GameObject);
            made.AddComponent<Extras>(false).Result = "child";
            Result = $"{made.GetComponent<Extras>() == null} ";
            made.GetOrAddComponent<Extras>().Enabled = true;
            Result += made.GetComponent<Extras>().Result + " " + made.Parent.Name;
        }
        if (Text == "remove") { var made = GameObject.Find("Made"); var script = made.GetComponent<Extras>(); made.Destroy(); Result = $"{made.IsValid} {script.IsAlive}"; }
        if (Text == "path")
        {
            var navigation = new Navigation();
            var built = navigation.Build(new BBox(new Vector3(-1000), new Vector3(1000)));
            var path = navigation.FindPath(new Vector3(-150, 0, 0), new Vector3(150, 0, 0), out var complete);
            DebugDraw.Path(path, Color.Red);
            Result = $"{built} {complete} {path.Max(p => MathF.Abs(p.y)) > 90}";
        }
        Text = "";
    }
}
)";

// A 400 x 400 inch floor with a wall across the middle that leaves room at both ends. Written in metres.
static std::vector<OcbVec3> WalledFloor()
{
    const float f = 200 * 0.0254f, w = 100 * 0.0254f, h = 100 * 0.0254f;
    return { { -f, -f, 0 }, { f, -f, 0 }, { f, f, 0 }, { -f, -f, 0 }, { f, f, 0 }, { -f, f, 0 },
             { -w, 0, 0 }, { w, 0, 0 }, { w, 0, h }, { -w, 0, 0 }, { w, 0, h }, { -w, 0, h } };
}

struct Pixel { int r, g, b, a; };
static Pixel At(const World& world, int x, int y)
{
    const uint8_t* p = &world.overlay.at((size_t(y) * world.screen.width + x) * 4);
    return { p[0], p[1], p[2], p[3] };
}
static bool Near(Pixel p, Pixel q) { return std::abs(p.r - q.r) + std::abs(p.g - q.g) + std::abs(p.b - q.b) + std::abs(p.a - q.a) <= 12; }

static const char* PanelV1 = R"(@inherits PanelComponent
<root>
  <div class="button" onclick=@(() => Clicks++)>@Clicks clicks</div>
  <TextEntry @ref="Entry" class="entry" />
  <div class="moved"></div>
  <div class="clip"><div class="wide"></div></div>
  <div class="fade"></div>
</root>
@code {
  [Property] public int Clicks { get; set; }
  [Property] public string Typed { get; set; } = "";
  [Property] public string Version { get; set; } = "";
  TextEntry Entry { get; set; }
  protected override void OnUpdate() { Typed = Entry?.Text ?? ""; Version = "one"; }
  protected override int BuildHash() => Clicks;
}
)";
static const char* PanelStyle = R"(
Screen
{
  position: absolute; width: 100%; height: 100%;
  .button { position: absolute; left: 100px; top: 100px; width: 200px; height: 100px; background-color: #ff0000; border-radius: 40px; pointer-events: all; font-size: 24px; }
  .entry { position: absolute; left: 100px; top: 300px; width: 200px; height: 40px; background-color: #000000; pointer-events: all; color: white; }
  .moved { position: absolute; left: 500px; top: 100px; width: 100px; height: 100px; background-color: #00ff00; transform: translateX(200px); }
  .clip { position: absolute; left: 500px; top: 300px; width: 50px; height: 50px; overflow: hidden; }
  .wide { width: 200px; height: 50px; background-color: #0000ff; flex-shrink: 0; }
  .fade { position: absolute; left: 500px; top: 500px; width: 200px; height: 200px; opacity: 0.5; background: linear-gradient(to right, #000000, #ffffff); }
}
)";

// PAM is raw pixels behind a short text header. Most image viewers open it.
static void WritePicture(const char* file, const World& world)
{
    std::ofstream out(file, std::ios::binary);
    out << "P7\nWIDTH " << world.screen.width << "\nHEIGHT " << world.screen.height << "\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n";
    out.write(reinterpret_cast<const char*>(world.overlay.data()), static_cast<std::streamsize>(world.overlay.size()));
}

int main(int argc, char** argv)
{
    if (argc < 3) return 2;
    World world;
    world.items[1] = { "Main", { {}, 0, 0, 0, 1, 1 } };
    world.items[2] = { "Friend", { {}, 0, 0, 0, 1, 1 } };

    DotNetHost missing;
    CHECK(!missing.Start("/nonexistent", MakeHost(world)));
    CHECK(!missing.Error().empty());

    OcbHostApi wrong = MakeHost(world);
    wrong.version = 99;
    DotNetHost mismatched;
    CHECK(!mismatched.Start(argv[1], wrong));
    CHECK(mismatched.Error().find("different versions") != std::string::npos);

    DotNetHost host;
    if (!host.Start(argv[1], MakeHost(world))) { std::printf("FAIL start: %s\n", host.Error().c_str()); return 1; }
    const OcbManagedApi& api = host.Api();

    const fs::path scripts = fs::temp_directory_path() / ("ocb_" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(scripts);
    Write(scripts / "Probe.cs", ProbeV1);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    for (auto& error : world.errors) std::printf("  log: %s\n", error.c_str());

    // Unknown types and bad values are reported, not fatal.
    world.errors.clear();
    CHECK(api.create(1, "Nope", nullptr) == 0);
    CHECK(world.errors.size() == 1);

    // Lifecycle and properties.
    const OcbInstance a = api.create(1, "Probe", R"({"Offset":"1,2.5,3","Mode":"Fast","Text":"caf\u00e9"})");
    const OcbInstance b = api.create(2, "Probe", nullptr);
    CHECK(a && b && a != b);
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Text") == "caf\xc3\xa9");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "0");
    api.tick(1.0, 0.5f);
    api.tick(1.5, 0.5f);
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Updates") == "2");
    api.fixed_tick(0.02f);
    CHECK(Property(api, a, "Fixed") == "1");
    CHECK(Property(api, a, "Result") == "0.020");
    CHECK(api.set_property(a, "Version", "abc") == 0);
    CHECK(api.set_property(a, "Missing", "1") == 0);
    CHECK(api.set_property(999, "Version", "1") == 0);

    // Units: 100 inches forward is 2.54 m along O3DE Y. A yaw of 90 degrees stays about Z.
    api.set_property(a, "Text", "move");
    api.tick(2, 0.5f);
    const OcbTransform moved = world.items[1].transform;
    CHECK(std::fabs(moved.position.y - 2.54f) < 1e-4f && std::fabs(moved.position.x) < 1e-4f);
    CHECK(std::fabs(moved.qz - 0.70710678f) < 1e-4f && std::fabs(moved.qw - 0.70710678f) < 1e-4f);
    api.set_property(a, "Text", "velocity");
    api.tick(2, 0.5f);
    CHECK(std::fabs(world.items[1].velocity.y - 2.54f) < 1e-4f);
    api.set_property(a, "Text", "trace");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "78.7 -1");
    api.set_property(a, "Text", "cvar");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "1000 True");

    // Editor description.
    std::string description(api.describe_types(nullptr, 0) + 1, '\0');
    api.describe_types(description.data(), static_cast<int32_t>(description.size()));
    CHECK(description.find("\"Offset\"") != std::string::npos);

    // Broken code keeps the old version alive.
    const std::string before = Property(api, a, "Updates");
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Probe : Component { broken");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Version") == "1");

    // Good code replaces it, keeping handles, state and links between scripts.
    std::string v2 = Replace(ProbeV1, "Code => 1", "Code => 2");
    v2 = Replace(v2, "[Property] public string Text", "[Property] public int Added { get; set; } = 7;\n    [Property] public string Text");
    Write(scripts / "Probe.cs", v2);
    CHECK(TickUntil(api, [&] { return Property(api, a, "Reloads") == "1"; }));
    CHECK(Property(api, a, "Result") == "friend v2");
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Added") == "7");
    CHECK(std::stoi(Property(api, a, "Updates")) > std::stoi(before));

    // Removing a class that is in use is refused.
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Other : Component { }");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Reloads") == "1");

    // A script that throws is paused, and the other one carries on.
    world.errors.clear();
    api.set_property(a, "Boom", "true");
    api.tick(3, 0.5f);
    const std::string stopped = Property(api, a, "Updates"), running = Property(api, b, "Updates");
    api.tick(3, 0.5f);
    CHECK(world.errors.size() == 1);
    CHECK(Property(api, a, "Updates") == stopped);
    CHECK(Property(api, b, "Updates") != running);

    CHECK(api.set_enabled(b, 0) == 1);
    CHECK(Property(api, b, "Disables") == "1");

    // A script can start switched off. It wakes up, but does not run or answer a lookup until it is switched on.
    const OcbInstance off = api.create(3, "Probe", R"({"Enabled":"false"})");
    api.tick(3, 0.5f);
    CHECK(Property(api, off, "Awakes") == "1" && Property(api, off, "Starts") == "0" && Property(api, off, "Enabled") == "False");
    CHECK(api.set_property(off, "Enabled", "true") == 1);
    api.tick(3, 0.5f);
    CHECK(Property(api, off, "Starts") == "1" && Property(api, off, "Updates") == "1" && Property(api, off, "Enabled") == "True");
    api.destroy(off);
    api.destroy(b);
    api.destroy(b);
    CHECK(Property(api, b, "Version") == "<none>");
    api.destroy(a);

    // Objects, console commands, debug lines and navigation.
    world.errors.clear();
    Write(scripts / "Probe.cs", Extras);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    world.items[1] = { "Main", { {}, 0, 0, 0, 1, 1 } };
    const OcbInstance extras = api.create(1, "Extras", nullptr);
    const auto run = [&](const char* text) { api.set_property(extras, "Text", text); api.tick(3, 0.1f); return Property(api, extras, "Result"); };
    CHECK(run("spawn") == "True child Main");
    CHECK(run("remove") == "False False");
    CHECK(std::count(world.commands.begin(), world.commands.end(), "spawn") == 1);
    CHECK(api.run_command("spawn \"Big Box\" 2 far away") == 1);
    CHECK(std::count_if(world.items.begin(), world.items.end(), [](auto& i) { return i.second.name == "Big Boxfar away"; }) == 2);
    CHECK(api.run_command("speed 4.5") == 1);
    CHECK(!world.infos.empty() && world.infos.back() == "speed = 4.5");
    CHECK(world.errors.empty());
    CHECK(api.run_command("spawn") == 0);
    CHECK(api.run_command("spawn a b") == 0);
    CHECK(api.run_command("nothing") == 0);
    CHECK(world.errors.size() == 2);
    world.triangles = WalledFloor();
    const std::string path = run("path");
    CHECK(path == "True True True");
    if (path != "True True True") std::printf("  path: %s\n", path.c_str());
    CHECK(world.lines.size() >= 6 && world.lines.size() % 2 == 0);
    api.destroy(extras);

    // Panels: markup, styles, input, reload.
    world.errors.clear();
    fs::remove(scripts / "Probe.cs");
    Write(scripts / "Screen.razor", PanelV1);
    Write(scripts / "Screen.razor.scss", PanelStyle);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    OcbInstance panel = api.create(1, "Screen", nullptr); // no screen yet, so no panel and no error
    api.tick(4, 0.1f);
    CHECK(panel && world.overlays == 0 && world.errors.empty());

    world.screen = { 1920, 1080, 0, 0 }; // the renderer is ready later than the script, and the panel follows
    double now = 5;
    const auto frames = [&](int count) { for (int i = 0; i < count; ++i) api.tick(now += 0.05, 0.05f); };
    const auto point = [&](float x, float y) { world.screen.cursor_x = x / 1920; world.screen.cursor_y = y / 1080; frames(1); };
    const auto press = [&](const char* channel) { api.input_event(channel, 1); frames(1); api.input_event(channel, 0); frames(3); };
    frames(3);
    for (auto& error : world.errors) std::printf("  log: %s\n", error.c_str());
    CHECK(world.overlays > 0);
    if (world.overlay.empty()) { std::printf("no picture\n"); return 1; }
    CHECK(Near(At(world, 120, 180), { 255, 0, 0, 255 })); // inside the button
    CHECK(At(world, 297, 197).a == 0); // its round corner, on the side that the text does not reach in any font
    CHECK(At(world, 550, 150).a == 0 && Near(At(world, 750, 150), { 0, 255, 0, 255 })); // moved by its transform
    CHECK(Near(At(world, 525, 325), { 0, 0, 255, 255 }) && At(world, 600, 325).a == 0); // clipped
    CHECK(std::abs(At(world, 600, 600).a - 128) < 4 && std::abs(At(world, 600, 600).r - 128) < 12 && At(world, 510, 600).r < 30); // half see-through
    bool text = false;
    for (int x = 100; x < 300; ++x) for (int y = 100; y < 200; ++y) text |= At(world, x, y).g > 200;
    CHECK(text);
    CHECK(world.captured == OCB_CAPTURE_CURSOR); // clicks beside the panels still belong to the game

    const int still = world.overlays;
    frames(5);
    CHECK(world.overlays == still); // nothing changed, nothing sent

    point(200, 150);
    CHECK(world.captured == (OCB_CAPTURE_CURSOR | OCB_CAPTURE_MOUSE));
    press("mouse_button_left");
    CHECK(Property(api, panel, "Clicks") == "1");
    CHECK(world.overlays > still);
    point(700, 700);
    press("mouse_button_left");
    CHECK(Property(api, panel, "Clicks") == "1");
    point(200, 320);
    api.text_input("a"); // no field has the keyboard
    api.input_event("keyboard_key_alphanumeric_A", 1);
    press("mouse_button_left");
    api.text_input("a"); // the key is down since before the click
    frames(1);
    api.input_event("keyboard_key_alphanumeric_A", 0);
    api.text_input("h\xc3\xa9y");
    frames(2);
    press("keyboard_key_edit_backspace");
    CHECK(Property(api, panel, "Typed") == "h\xc3\xa9");
    CHECK(world.captured == (OCB_CAPTURE_CURSOR | OCB_CAPTURE_MOUSE | OCB_CAPTURE_KEYBOARD));
    point(700, 700);
    press("mouse_button_left");
    CHECK(world.captured == OCB_CAPTURE_CURSOR); // a click elsewhere gives the keyboard back
    if (argc > 3) WritePicture(argv[3], world);

    Write(scripts / "Screen.razor.scss", Replace(PanelStyle, "#ff0000", "#ff00ff"));
    CHECK(TickUntil(api, [&] { now += 0.05; api.tick(now, 0.05f); return Near(At(world, 120, 180), { 255, 0, 255, 255 }); }));
    Write(scripts / "Screen.razor", Replace(PanelV1, "\"one\"", "\"two\""));
    CHECK(TickUntil(api, [&] { now += 0.05; api.tick(now, 0.05f); return Property(api, panel, "Version") == "two"; }));
    frames(3);
    CHECK(Property(api, panel, "Clicks") == "1");
    CHECK(Near(At(world, 120, 180), { 255, 0, 255, 255 }));
    api.set_enabled(panel, 0);
    frames(3);
    CHECK(world.overlay.empty() && world.captured == 0);
    api.destroy(panel);
    for (auto& error : world.errors) std::printf("  log: %s\n", error.c_str());
    CHECK(world.errors.empty());
    world.items.clear();

    // The shipped samples, copied so the test never writes to them.
    world.errors.clear();
    CHECK(api.load_scripts(argv[2]) == 1);
    world.items[1] = { "Player", { { 0, 1, 0 }, 0, 0, 0, 1, 1 } };
    world.items[3] = { "Frame", { { 5, 0, 0 }, 0, 0, 0.70710678f, 0.70710678f, 1 } };
    world.items[2] = { "DoorA", { {}, 0, 0, 0, 1, 1 } };
    world.items[4] = { "DoorB", { { 50, 0, 0 }, 0, 0, 0, 1, 1 }, {}, 3 };
    const OcbInstance door = api.create(2, "Door", nullptr), far = api.create(4, "Door", nullptr);
    CHECK(door && far);
    api.tick(4, 0.1f);
    world.input["keyboard_key_alphanumeric_E"] = 1;
    for (int i = 0; i < 20; ++i) api.tick(4 + i * 0.1, 0.1f);
    CHECK(std::fabs(world.items[2].transform.qz - 0.70710678f) < 1e-3f); // open
    CHECK(std::fabs(world.items[4].transform.qz) < 1e-3f); // out of reach, still closed
    for (auto& error : world.errors) std::printf("  log: %s\n", error.c_str());
    CHECK(world.errors.empty());

    // The guard goes around the wall, and the sample panel opens, takes text and closes.
    world.triangles = WalledFloor();
    world.items[1].transform.position = { 0, 3.5f, 0 };
    world.items[5] = { "Guard", { { 0, -3.5f, 0 }, 0, 0, 0, 1, 1 } };
    const OcbInstance guard = api.create(5, "Guard", nullptr);
    float detour = 0;
    now += 1;
    for (int i = 0; i < 200; ++i) { frames(1); detour = std::max(detour, std::fabs(world.items[5].transform.position.x)); }
    CHECK(guard && detour > 2.5f);
    CHECK(std::fabs(world.items[5].transform.position.y - 3.5f) < 0.3f && std::fabs(world.items[5].transform.position.x) < 0.3f);

    const OcbInstance hud = api.create(1, "Hud", nullptr);
    frames(20);
    const auto bar = At(world, 150, 1022); // the filled part, red to orange
    CHECK(hud && bar.r > 180 && bar.b < 80 && bar.a == 255);
    CHECK(world.captured == 0);
    CHECK(api.run_command("hurt 30") == 1);
    frames(20);
    CHECK(Property(api, hud, "Health") == "50");
    const auto key = [&](const char* name) { world.input[name] = 1; press(name); world.input[name] = 0; frames(2); };
    for (const int open : { OCB_CAPTURE_CURSOR, 0, OCB_CAPTURE_CURSOR })
    {
        key("keyboard_key_edit_tab");
        frames(4);
        CHECK(world.captured == open);
    }
    CHECK(Near(At(world, 960, 540 - 130), { 29, 36, 48, 255 }));
    if (argc > 4) WritePicture(argv[4], world);
    point(900, 513);
    press("mouse_button_left");
    CHECK(world.captured == (OCB_CAPTURE_CURSOR | OCB_CAPTURE_MOUSE | OCB_CAPTURE_KEYBOARD));
    point(960, 630); // Resume closes the menu with the text field still in use
    press("mouse_button_left");
    CHECK(world.captured == 0);

    host.Stop();
    CHECK(!host.IsRunning());
    fs::remove_all(scripts);
    std::printf(g_failures ? "%d checks failed\n" : "All bridge checks passed\n", g_failures);
    return g_failures != 0;
}
