# OpenCryCommunity

The parts of [CRYENGINE Community Edition](https://github.com/raiogam/-CRYENGINE-Community-Edition-) (commit `d0407b4`)
that are really open source, ported to O3DE. No Crytek code, no FMOD, no Oculus SDK, no CryEngine install.

| Part | How to use it |
|---|---|
| Comics effect: ink outlines, brightness steps, hatching | `r_comics 1` in the console. `r_comicsBlend`, `r_comicsLevels`, `r_comicsSaturation`, `r_comicsHatching`, `r_comicsOutline`, `r_comicsOutlineWidth`, `r_comicsEdgeThreshold` and `r_comicsTint` adjust it |
| Simplex noise in 2D, 3D and 4D for shaders | `#include <OpenCryCommunity/SimplexNoise.azsli>`, then `SimplexNoise(p)` |
| Editor themes: Darkeum, ManjaroMix, Medize, MyWatch, VisualScript | Open the **Editor Themes** pane from the Tools menu, or write `ed_theme Darkeum` in the console. `ed_theme` alone brings back O3DE's look |

Copy the folder into the `Gems` folder of O3DE, beside `OpenCryBridge`, and follow the README there. Its tool writes the
CMake files of this Gem too, and adds it to your project. The effect adds its passes after `PostProcessPass` in every main pipeline
that has one. No pipeline file changes. The effect limits colors to 0 to 1, so it is not for HDR displays.

On a test picture the ported shader gives the same pixels as the original without CryEngine's voxel lighting. The default
edge threshold is lower, because the original one draws hardly any outlines: set `r_comicsEdgeThreshold 0.6` for that look.
Tried on Linux: the effect in O3DE's game launcher and in the Editor, and the themes in the Editor. Tool buttons and check
boxes keep O3DE's look, because the themes would hide their icons. Medize is a light theme, but O3DE's icons are white, so
its panels stay dark.

## What was left out, and why

The MIT license in that repository covers what its authors wrote. Its own README says the engine stays under Crytek's
CRYENGINE license. That license does not allow the code to be copied into another engine, so a file stays out when
Crytek's notice is in it, or when it is a changed copy of a Crytek file.

| Files | Reason |
|---|---|
| 187 source, shader and config files | carry Crytek's name or notice, also where the community changed them |
| `CrySpatial` audio plugin | "Crytek GmbH. All rights reserved", and it needs the closed FMOD SDK |
| `Reflection.cfi`, `Total_Illumination_Shading.cfi`, `DeviceCommandListImpl.h`, `SkyHDR.ext`, CMake files | no notice, but built on Crytek's own shader and renderer code, so their origin is not clear |
| `RayTracing.cfx` | community work, but unfinished: it calls functions that do not exist, and its `.cpp` and `.h` are empty. O3DE has its own ray tracing |
| Oculus and NVIDIA files | their own SDK licenses |
| `GpuSNoise.cfi` | a Crytek conversion. The noise here comes straight from the MIT original by Ashima Arts instead |
| Blender, Light Kims, Pro Blue, `stylesheet*`, `vsstyle` themes | largely the same text as Crytek's own style sheet |
| `Dark.qss` | says nothing about its author |
| Textures, icons, models, particles, the `.dll` files | Crytek assets or binaries |

## Licenses

New code: Apache-2.0 or MIT. Ported parts keep their MIT licenses, in `Licenses` and at the top of the theme files.
