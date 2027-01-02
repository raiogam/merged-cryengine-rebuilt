# merged-cryengine-rebuilt

Open source parts of [s&box](https://github.com/Facepunch/sbox-public) for
[Open 3D Engine](https://github.com/o3de/o3de), as text sources that you copy into O3DE.

| Folder | What |
|---|---|
| `Gems/OpenCryBridge` | C# scripting with hot reload, the s&box libraries, navigation, console commands, header catalog |
| `Gems/OpenCryBridgeUi` | shows s&box Razor panels on screen through LyShine |
| `Gems/OpenCryCommunity` | comics post effect, shader noise and Editor themes from the open parts of [CRYENGINE Community Edition](https://github.com/raiogam/-CRYENGINE-Community-Edition-) |

O3DE owns the world. Its own CryEngine-derived layers, CryCommon and LyShine, are the middle. No O3DE file is changed.

There is no Python and no CMake file here. `ocb`, a tool in C99, does that work. O3DE has both of its own: it can only read
CMake files, so `ocb setup` writes them on your computer, and its build and its Editor use the Python that comes with O3DE.
Games run without Python. So does the Editor, if you add `--without-python` to the setup command below.

## Copy and paste into O3DE

1. Copy the folders in `Gems` into the `Gems` folder of O3DE. For a single text file instead, use `OpenCryBridge.onefile.c`.
2. Install the .NET 10 SDK or newer.
3. Go to `Gems/OpenCryBridge` in O3DE. Build the tool with the compiler that you use for O3DE, and run it:

   ```bash
   # Linux
   cc Tools/*.c -lm -o ocb
   ./ocb setup --project <your project>
   ```

   ```bat
   rem Windows, in the "x64 Native Tools Command Prompt" of Visual Studio
   cl /nologo /Feocb.exe Tools\*.c
   ocb setup --project <your project>
   ```

4. Rebuild the project.

Details, limits and what is still untested: [Gems/OpenCryBridge/README.md](Gems/OpenCryBridge/README.md).
The Gems work in O3DE's Editor and game launcher on Linux: C# scripts, Razor panels, the comics effect and the Editor themes.
A build of O3DE on Windows is **not tested yet**.

![The same level in O3DE without and with the comics effect. A C# script turns the shapes, and the health bar is a Razor panel.](Docs/o3de-comics-off-on.jpg)
