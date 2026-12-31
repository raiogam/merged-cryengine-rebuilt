# merged-cryengine-rebuilt

Open source parts of [s&box](https://github.com/Facepunch/sbox-public) for
[Open 3D Engine](https://github.com/o3de/o3de), as text sources that you copy into O3DE.

| Folder | What |
|---|---|
| `Gems/OpenCryBridge` | C# scripting with hot reload, the s&box libraries, navigation, console commands, header catalog |
| `Gems/OpenCryBridgeUi` | shows s&box Razor panels on screen through LyShine |
| `Gems/OpenCryCommunity` | comics post effect, shader noise and Editor themes from the open parts of [CRYENGINE Community Edition](https://github.com/raiogam/-CRYENGINE-Community-Edition-) |

O3DE owns the world. Its own CryEngine-derived layers, CryCommon and LyShine, are the middle. No O3DE file is changed.

## Copy and paste into O3DE

1. Copy the folders in `Gems` into the `Gems` folder of O3DE. For a single text file instead, use `OpenCryBridge.onefile.py`.
2. Install the .NET 10 SDK or newer.
3. Run `python3 Gems/OpenCryBridge/Scripts/setup.py --engine <o3de> --project <your project>`.
4. Rebuild the project.

Details, limits and what is still untested: [Gems/OpenCryBridge/README.md](Gems/OpenCryBridge/README.md).
The Gems work in O3DE's Editor and game launcher on Linux: C# scripts, Razor panels, the comics effect and the Editor themes.
A build of O3DE on Windows is **not tested yet**.

![The same level in O3DE without and with the comics effect. A C# script turns the shapes, and the health bar is a Razor panel.](Docs/o3de-comics-off-on.jpg)
