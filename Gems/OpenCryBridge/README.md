# OpenCryBridge

C# scripting with hot reload for Open 3D Engine, joined to the MIT-licensed s&box libraries.
O3DE owns the world. CryCommon, the CryEngine-derived layer that ships in O3DE, handles logging,
console commands and variables. LyShine, O3DE's CryEngine-derived UI layer, shows the C# panels.
Source 2, CryEngine itself and closed packages are not used.

## Install

You need O3DE and its compiler, Git, and the .NET 10 SDK or newer.

Copy the folders `OpenCryBridge`, `OpenCryBridgeUi` and `OpenCryCommunity` into the `Gems` folder of O3DE, or keep them
side by side anywhere else. No O3DE file is changed. Then build `ocb`, the tool of this Gem, and run its setup.

Linux:

```bash
cd ~/o3de/Gems/OpenCryBridge
cc Tools/*.c -lm -o ocb
./ocb setup --project ~/MyGame
```

Windows, in the "x64 Native Tools Command Prompt" of Visual Studio:

```bat
cd C:\o3de\Gems\OpenCryBridge
cl /nologo /Feocb.exe Tools\*.c
ocb setup --project C:\MyGame
```

This builds the C# side, writes the CMake files, adds the Gems to O3DE's list in `~/.o3de/o3de_manifest.json` and to
`project.json`, and copies the samples to `<project>/Scripts/CSharp`. Run it again on each computer, because the CMake files
and the built C# side are not in Git.

O3DE builds Gems with CMake and reads nothing else. The source of those files is the table in `Tools/gems.c`. After adding
or removing a C or C++ file, run `ocb cmake`. `ocb help` lists all commands. On Linux, write `./ocb`.

### Python

Nothing here is written in Python or needs it, and games do not load it. O3DE brings its own Python and uses it in two places:

- **Its build.** O3DE fetches that Python by itself. It cannot be switched off.
- **Its Editor**, which starts Python every time. For an Editor that does not, run
  `ocb setup --project <project> --without-python`. This writes one setting, `Registry/without_python.editor.setreg`, to the
  project. Delete that file to undo it. Without Python, the Editor's Python console and Gems with Python tools do not work.
  The library file of Python has to stay, because O3DE links its Editor to it. Separate programs such as the Material
  Editor still start Python.

Rebuild your project. In the Editor, add **C# Script** to an entity and set **Class** to one of:

| Class | What it shows |
|---|---|
| `Spinner`, `Door` | movement and input |
| `Guard` | walks to a target around obstacles (needs static PhysX colliders as ground) |
| `Hud` | s&box panel in Razor and SCSS: health bar, menu on Tab, text entry |

Save a script or stylesheet while the game runs and it reloads, keeping its state. If it does not
compile, the old version keeps running and the error is logged.

```csharp
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;
    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
```

```razor
@inherits PanelComponent
<root><button onclick=@(() => Clicks++)>Clicked @Clicks times</button></root>
@code { int Clicks { get; set; }  protected override int BuildHash() => Clicks; }
```

```csharp
var enemy = GameObject.Create("Enemy", new Vector3(100, 0, 0));   // inches, X forward, as in s&box
var navigation = new Navigation();
navigation.Build(BBox.FromPositionAndSize(WorldPosition, 4000));  // reads static PhysX colliders
var path = navigation.FindPath(WorldPosition, enemy.WorldPosition);
DebugDraw.Path(path, Color.Yellow);

[ConsoleCommand("hurt")] static void Hurt(int amount = 10) { }    // in the Editor's console and in the game's (key ~)
```

To start a script switched off, add the property `Enabled` with the value `false`.

Only want C#? `ocb setup --without-sbox` leaves the s&box libraries out. Scripts then derive from
`Behaviour`, mark members `[Exposed]`, and use O3DE units directly.

**Scripts are trusted code.** They run with the full rights of the game. Do not load scripts from
people you do not trust.

## What is inside

| Part | Where | State |
|---|---|---|
| C interface between engine and C# | `Code/Include/OpenCryBridge/BridgeAbi.h` | works |
| .NET host, no link-time dependency | `Code/Source/Host` | works |
| Logging, console commands, variables through CryCommon | `Code/Source/Cry` | works in O3DE |
| Creating entities, debug lines, collision geometry | `Code/Source/World` | works in O3DE |
| O3DE system component and C# Script component | `Code/Source/Clients` | works in O3DE |
| Lifecycle, properties, Roslyn builds, hot reload | `Managed/OpenCry.Managed` | works |
| s&box style `Component` and `GameObject`, unit conversion | `Managed/OpenCry.Sandbox` | works |
| `Navigation` on the s&box navigation library | `Managed/OpenCry.Sandbox` | works |
| s&box panels: Razor, SCSS, layout, input, text | `Managed/OpenCry.UI` | works, painted on the CPU with Skia |
| Showing the panels through LyShine | `../OpenCryBridgeUi` | works in O3DE |
| Open stand-in for the closed ActionGraphs metadata | `Managed/OpenGraph.Metadata` | works; graphs do not run |
| s&box sources, pinned commit | `External/sbox` | works |
| `ocb`, in C99: setup, CMake files, s&box importer, scene converter, tests | `Tools` | works; converted prefabs open in the Editor |
| Header catalog, detection and installer | `Headers`, `Code/Include/OpenHeaders` | works |

"Works" means covered by the tests in `Tests`, which run the real .NET runtime against a small fake
world. "Works in O3DE" means tried in O3DE itself, **on Linux only** (clang, profile, Vulkan in software):

- **Game launcher:** scripts created and removed objects, hit the ground with a PhysX ray, found their way and drew debug
  lines. A Razor panel took mouse, keyboard and typed text. Commands ran from the console.
- **Editor:** adding scripts, changing their properties with undo, saving and opening again, playing twice, changing code
  while playing, the same panel and commands, and prefabs converted from s&box.

**Not tried yet:** O3DE built on Windows. The .NET host, the C# side, the panels and `ocb` pass their tests as Windows
programs, but under Wine and built with MinGW, not with Visual Studio.

### Panels

Drawn: colors, gradients, images, borders, rounded corners, shadows, outlines, opacity, transforms,
clipping, transitions, text with shadows and outlines, text entry. Not drawn: filters, masks, border images,
`background-clip: text`, gradients on text, and panels that paint themselves with `OnDraw`. Scrollbars are
untested. Images load from the script folder only, never from the web.

Fonts are binary files, so none are included. Put `.ttf` or `.otf` files in
`Scripts/CSharp/fonts`. Otherwise a system font is used.

As in s&box, `position: absolute` panels are painted over their siblings that have no position.

Input also follows s&box. The cursor shows while a panel takes clicks, and the mouse then no longer turns the player. A click
goes to the panel under the cursor, or to the game when there is none. While a text field is in use, keys do not reach the
game. This holds for scripts and for O3DE's own components.

### Scenes and prefabs from s&box

```bash
ocb convert-scene start.scene ~/MyGame/Prefabs/Start.prefab
```

This keeps the object tree, names, transforms, what starts switched off, and your own C# components with their simple values.
Everything else, such as models and lights, is listed in `Start.report.json`. Copy the game's C# files to
`Scripts/CSharp` too: O3DE logs an error for each class that it does not find.

### Known problems in O3DE

- On Linux, O3DE misses a key that goes down and up within one frame.
- O3DE's Python call `BuildComponentPropertyTreeEditor` crashes the Editor for components that exist only in the game, such as
  C# Script. Use `GetComponentProperty` and `SetComponentProperty` instead.

### s&box libraries

`External/sbox` holds the C# sources of these 32 projects at s&box commit `2f513945c3b7`, moved from .NET 11 to
.NET 10. All of them build without Source 2 and without ActionGraphs. System, Layout, UI, Razor, Filesystem,
Reflection, Compiling and Navigation are in use by the Gem. The rest is there to use and is **not connected to O3DE**.
That includes Borealis, the s&box renderer: it does not draw O3DE scenes.

| Project | What |
|---|---|
| `Sandbox.System` | math, time, attributes, diagnostics, utilities |
| `Sandbox.Bind` | property binding |
| `Sandbox.Filesystem` | virtual file system and file watching |
| `Sandbox.Reflection` | type library |
| `Sandbox.Hotload` | object migration between assembly versions |
| `Sandbox.Layout` | flexbox and grid layout |
| `Sandbox.Navigation` | navigation mesh, path queries, crowds |
| `Sandbox.Mounting` | content mounting interfaces |
| `Sandbox.Projects` | project file model |
| `Sandbox.CodeUpgrader` | Roslyn analyzers that migrate old API use |
| `Sandbox.Generator` | source generators |
| `Sandbox.Razor` | Razor UI compiler |
| `Sandbox.Compiling` | runtime C# compilation |
| `Sandbox.Services.Public` | service data models |
| `Microsoft.AspNetCore.Components` | Razor component contracts |
| `Sandbox.Services` | service clients and serializers |
| `Sandbox.SolutionGenerator` | IDE project files for scripts |
| `Sandbox.ContentBuild` | content dependency tracking |
| `ThirdParty/Topten.RichTextKit` | text shaping and layout |
| `Borealis` | managed scene renderer: visibility, lighting, frame recording |
| `Borealis.Vulkan` | Vulkan device layer |
| `Borealis.Content` | render content interfaces |
| `Borealis.Shaders` | shader descriptions |
| `Borealis.ShaderRuntime` | shader loading at run time |
| `Borealis.Drawing` | 2D drawing |
| `Borealis.Sdl` | SDL windows and input |
| `Borealis.Slang` | Slang shader compilation |
| `Borealis.Source2` | file format readers |
| `Sandbox.Graphics` | images, text, SVG and 2D painting |
| `Sandbox.UI` | panels, stylesheets, Razor interface |
| `Sandbox.Desktop` | desktop windows for panels |
| `Borealis.Backend` | joins the renderer to the Vulkan device |

Upstream's own tests pass on this version for Borealis (389, 1 skipped by them), Navigation (336) and text (28).
`IMPORT.json` lists every file with its original hash and the 2 source files that were patched. Project files
were adapted too, and `NodeLibrary.cs`, the adapter for the closed graph runtime, is left out.
`Sandbox.Compiling` and `Sandbox.System` reference the MIT-licensed Sentry package. Nothing in this
Gem starts it, so no reports are sent.

### Not included, and why

- Source 2 binaries, the ActionGraphs package, and the generated calls into them: closed.
- `Sandbox.Engine` and the editor: open C#, but they call native Source 2 in hundreds of files. Each call needs an
  O3DE replacement.
- Models, sounds, textures and fonts: this is a text-only copy, and their licenses vary.

Suggested order for what comes next:

1. Build and try it on Windows with Visual Studio. Fix what that shows.
2. Inspector: list classes and typed properties using `DescribeScripts`.
3. Audio, animation, and spawning prefabs from C#.
4. Networked properties over the Multiplayer Gem.
5. Borealis as an optional renderer.

## Header library

`Headers/catalog.txt` lists every header you may look for, with its real name, license and package.

```c
#include <OpenHeaders/StandardC.h>  /* all of ISO C */
#include <OpenHeaders/Posix.h>      /* all Unix headers present */
#include <OpenHeaders/WindowsApi.h> /* Windows headers, in a working order */
#include <OpenHeaders/Detect.h>
#if OPENHEADERS_HAS_PNG_H
#include <png.h>
#endif
```

```bash
ocb headers --list
ocb headers --all --apt --run   # Ubuntu and Debian
ocb headers png.h --vcpkg       # any platform
```

Libraries come from package managers because a header is useless without its matching library. GPL
libraries are skipped unless you ask, since linking them affects the license of your game. Closed SDKs
are detected but never fetched. Names that are programs or protocols, such as Tor or IPFS, have a note
on how to reach them. License and package columns are a guide: check them before you ship.

## One-file text version

`ocb pack OpenCryBridge.onefile.c` writes all three Gems, without `External/sbox`, as one C file. Paste it anywhere and save
it. `cc OpenCryBridge.onefile.c -o unpack` builds it, and `./unpack ~/o3de/Gems` creates the folders. `ocb setup` then
fetches the s&box sources from GitHub.

## Tests

```bash
ocb setup
ocb test
```

They need a C and a C++ compiler and .NET, but not O3DE, CMake or Python.

## License

Apache-2.0 or MIT, like O3DE. See `LICENSE.txt`. The sources in `External/sbox` are MIT, copyright Facepunch Studios.
Keep `External/sbox/LICENSE.md` and `External/sbox/thirdpartylegalnotices` when you copy them.
