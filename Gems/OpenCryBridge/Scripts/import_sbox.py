#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Fetch the MIT-licensed s&box libraries and build them without Source 2.

The sources come from the official repository at a pinned commit and land in
External/sbox, which git ignores. Only the projects in PROJECTS are taken. Native
binaries, game content, and the closed ActionGraphs package are never fetched into
the result.

    python3 Scripts/import_sbox.py                 # clone, adapt, build
    python3 Scripts/import_sbox.py --source DIR    # use an existing checkout
    python3 Scripts/import_sbox.py --no-build
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

UPSTREAM = "https://github.com/Facepunch/sbox-public"
COMMIT = "2f513945c3b74b7c268329a4bbd220e1c2edd93d"
GEM = Path(__file__).resolve().parent.parent
DEST = GEM / "External" / "sbox"

# Projects that build with no native engine, and what each one gives an O3DE project.
PROJECTS = {
    "Sandbox.System": "math, time, attributes, diagnostics, utilities",
    "Sandbox.Bind": "property binding",
    "Sandbox.Filesystem": "virtual file system and file watching",
    "Sandbox.Reflection": "type library",
    "Sandbox.Hotload": "object migration between assembly versions",
    "Sandbox.Layout": "flexbox and grid layout",
    "Sandbox.Navigation": "navigation mesh, path queries, crowds",
    "Sandbox.Mounting": "content mounting interfaces",
    "Sandbox.Projects": "project file model",
    "Sandbox.CodeUpgrader": "Roslyn analyzers that migrate old API use",
    "Sandbox.Generator": "source generators",
    "Sandbox.Razor": "Razor UI compiler",
    "Sandbox.Compiling": "runtime C# compilation",
    "Sandbox.Services.Public": "service data models",
    "Microsoft.AspNetCore.Components": "Razor component contracts",
    "Sandbox.Services": "service clients and serializers",
    "Sandbox.SolutionGenerator": "IDE project files for scripts",
    "Sandbox.ContentBuild": "content dependency tracking",
    "ThirdParty/Topten.RichTextKit": "text shaping and layout",
    "Borealis": "managed scene renderer: visibility, lighting, frame recording",
    "Borealis.Vulkan": "Vulkan device layer",
    "Borealis.Content": "render content interfaces",
    "Borealis.Shaders": "shader descriptions",
    "Borealis.ShaderRuntime": "shader loading at run time",
    "Borealis.Drawing": "2D drawing",
    "Borealis.Sdl": "SDL windows and input",
    "Borealis.Slang": "Slang shader compilation",
    "Borealis.Source2": "file format readers",
    "Sandbox.Graphics": "images, text, SVG and 2D painting",
    "Sandbox.UI": "panels, stylesheets, Razor interface",
    "Sandbox.Desktop": "desktop windows for panels",
    "Borealis.Backend": "joins the renderer to the Vulkan device",
}
# Binary files that are needed and have a known open origin: Unicode tables of RichTextKit (Apache-2.0).
BINARY_ALLOWED = re.compile(r"^ThirdParty/Topten\.RichTextKit/Resources/\w+\.trie$")
# Embedded files left out because their origin is not documented. Readers that need one report an error.
UNVERIFIED = re.compile(r'^.*<EmbeddedResource Include="[^"]*\.zdict".*$\r?\n?', re.M)
# Edits to imported C#, needed because the code was written for a newer compiler. Each must match exactly once.
PATCHES = {
    "Borealis.Shaders/SpirvReflection.cs": [
        ("MemoryMarshal.Cast<byte, uint>( bytes );", "MemoryMarshal.Cast<byte, uint>( bytes.AsSpan() );"),
    ],
    # .NET 10 has no incremental zlib decoder, so the chunks are joined and inflated at the end.
    "Borealis.Source2/Compression/Png.cs": [
        ("new ZLibDecoder()", "new DeferredZLibDecoder()"),
        ("status = inflater.Decompress( body, filtered.Span.Slice( inflated, expected + 1 - inflated ), out _, out var written );",
         "inflater.Append( body );"),
        ("inflated += written;", ""),
        ("if ( status == OperationStatus.InvalidData ) throw new InvalidDataException( \"PNG data is corrupt\" );", ""),
        ("if ( colorType == 3 && palette is null ) throw",
         "if ( !filtered.IsNull ) status = inflater.Finish( filtered.Span[..(expected + 1)], out inflated );\n"
         "\t\tif ( status == OperationStatus.InvalidData ) throw new InvalidDataException( \"PNG data is corrupt\" );\n"
         "\t\tif ( colorType == 3 && palette is null ) throw"),
    ],
}
STYLES = "game/core/styles"  # default stylesheets of the panel system
SHARED_FILES = ["Directory.Packages.props", "CompiledUI.Targets"]

TEXT_SUFFIXES = {
    ".cs", ".csproj", ".props", ".targets", ".tt", ".md", ".txt", ".json", ".razor", ".resx",
    ".editorconfig", ".shipped", ".unshipped", ".xml", ".scss",
}
CLOSED_PACKAGES = re.compile(r'^.*PackageReference Include="Facepunch\.[^"]*".*$\r?\n?', re.M)
NET11_REF = "$(OpenCryGem)/Managed/OpenCry.Net11/OpenCry.Net11.csproj"
# The panel system takes its host services through internal hooks, which OpenCry.UI fills in.
OPEN_TO_HOST = {"Sandbox.System", "Sandbox.Filesystem", "Sandbox.Reflection", "Sandbox.Graphics", "Sandbox.UI"}
NEEDS_NET11 = {"Borealis.Slang", "Borealis.Source2"}
METADATA_REF = "$(OpenCryGem)/Managed/OpenGraph.Metadata/OpenGraph.Metadata.csproj"


def project_file(name: str) -> str:
    return f"{name}/{name.split('/')[-1]}.csproj"


def run(*args, cwd=None):
    subprocess.run([str(a) for a in args], cwd=cwd, check=True)


def fetch(into: Path):
    run("git", "init", "-q", into)
    run("git", "remote", "add", "origin", UPSTREAM, cwd=into)
    paths = [f"/engine/{p}/" for p in PROJECTS]
    paths += [f"/engine/{p}" for p in SHARED_FILES]
    paths += ["/LICENSE.md", "/game/thirdpartylegalnotices/", f"/{STYLES}/"]
    run("git", "sparse-checkout", "set", "--no-cone", *paths, cwd=into)
    run("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT, cwd=into)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=into)


def copy_text(src: Path, dst: Path, manifest: dict, skipped: list, root: Path):
    for path in sorted(src.rglob("*")) if src.is_dir() else [src]:
        parts = path.relative_to(root).parts
        if not path.is_file() or path.is_symlink() or {"bin", "obj"} & set(parts):
            continue
        rel = "/".join(parts)
        data = path.read_bytes()
        named = path.name == ".editorconfig"
        text = b"\0" not in data and (named or path.suffix.lower() in TEXT_SUFFIXES)
        if not text and not BINARY_ALLOWED.match(rel):
            skipped.append(rel)
            continue
        target = dst / Path(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest[rel] = hashlib.sha256(data).hexdigest()


def adapt(engine: Path, framework: str):
    """Retarget project files, cut the closed dependency and apply PATCHES."""
    for name, edits in PATCHES.items():
        source = engine / name
        text = source.read_bytes().decode("utf-8")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{name} no longer matches the patch for: {old}")
            text = text.replace(old, new)
        source.write_bytes(text.encode("utf-8"))
    for name in PROJECTS:
        project = engine / project_file(name)
        text = project.read_text(encoding="utf-8-sig")
        uses_graphs = "Facepunch.ActionGraphs" in text
        text = CLOSED_PACKAGES.sub("", text)
        text = UNVERIFIED.sub("", text)
        text = re.sub(r"net11\.0", framework, text)
        text = re.sub(r"<LangVersion>(latest|15)</LangVersion>", "<LangVersion>preview</LangVersion>", text)
        # Compiler warnings differ between SDK versions, so they must not stop the import.
        text = re.sub(r"<TreatWarningsAsErrors>\s*true\s*</TreatWarningsAsErrors>", "", text, flags=re.I)
        # The interop code generator is a separate tool; these projects do not need its output.
        text = re.sub(r'^.*<Import Project="[^"]*CodeGen\.Targets"\s*/>.*$\r?\n?', "", text, flags=re.M)
        # Keep every output inside the project folder.
        text = re.sub(r"<OutputPath>[^<]*</OutputPath>", "", text)
        extra = ""
        if uses_graphs:
            extra += f'    <ProjectReference Include="{METADATA_REF}" />\n'
        if name in NEEDS_NET11 and framework == "net10.0":
            extra += f'    <ProjectReference Include="{NET11_REF}" />\n'
        if name == "Sandbox.Reflection":
            # The adapter for the closed graph runtime. Script Canvas fills that role here.
            extra += '    <Compile Remove="TypeLibrary/NodeLibrary.cs" />\n'
        if name in OPEN_TO_HOST:
            extra += '    <InternalsVisibleTo Include="OpenCry.UI" />\n'
        if extra:
            head, tail = text.rsplit("</Project>", 1)
            text = f"{head}  <ItemGroup>\n{extra}  </ItemGroup>\n</Project>{tail}"
        project.write_text(text, encoding="utf-8")
    (engine / "Directory.Build.props").write_text(
        "<Project>\n  <PropertyGroup>\n"
        "    <OpenCryGem>$([MSBuild]::NormalizeDirectory('$(MSBuildThisFileDirectory)../../..'))</OpenCryGem>\n"
        "  </PropertyGroup>\n</Project>\n"
    )


def build(engine: Path) -> dict:
    solution = engine / "Imported.proj"
    refs = "".join(f'    <P Include="{project_file(n)}" />\n' for n in PROJECTS)
    solution.write_text(
        f"<Project>\n  <ItemGroup>\n{refs}  </ItemGroup>\n"
        '  <Target Name="Restore"><MSBuild Projects="@(P)" Targets="Restore" /></Target>\n'
        '  <Target Name="Build"><MSBuild Projects="@(P)" Targets="Build" BuildInParallel="true"'
        ' Properties="Configuration=Release" ContinueOnError="true" /></Target>\n</Project>\n'
    )
    run("dotnet", "msbuild", solution, "-t:Restore", "-v:q", "-nologo")
    result = subprocess.run(
        ["dotnet", "msbuild", str(solution), "-t:Build", "-v:q", "-nologo", "-m"],
        capture_output=True, text=True,
    )
    log = engine / "build.log"
    log.write_text(result.stdout + result.stderr)
    failed = {}
    for line in log.read_text().splitlines():
        found = re.search(r"error (\w+): (.*?) \[.*?([\w.]+)\.csproj", line)
        if found:
            failed.setdefault(found[3], f"{found[1]}: {found[2]}")
    for name in PROJECTS:
        # MSBuild skips a project silently when something it depends on failed.
        short = name.split("/")[-1]
        if short in failed:
            failed[name] = failed[short]
        elif not list((engine / name / "bin").rglob(f"{short}.dll")):
            failed[name] = f"no output, see {log}"
    return failed


def report(failed: dict):
    for name in PROJECTS:
        print(f"  {'FAILED' if name in failed else 'ok':7}{name}" + (f"  {failed[name]}" if name in failed else ""))
    if failed:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, help="existing sbox-public checkout")
    parser.add_argument("--framework", default="net10.0", help="target framework (default: net10.0)")
    parser.add_argument("--no-build", action="store_true")
    parser.add_argument("--build-only", action="store_true", help="build the sources that are already imported")
    args = parser.parse_args()

    if args.build_only:
        report(build(DEST / "engine"))
        return

    with tempfile.TemporaryDirectory() as tmp:
        source = args.source.resolve() if args.source else Path(tmp) / "sbox"
        if not args.source:
            print(f"Fetching {UPSTREAM} at {COMMIT[:12]}")
            fetch(source)
        license_text = (source / "LICENSE.md").read_text(encoding="utf-8")
        if "Permission is hereby granted, free of charge" not in license_text:
            sys.exit("LICENSE.md is not the expected MIT text. Review it before importing.")
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, capture_output=True, text=True).stdout.strip()

        if DEST.exists():
            if not (DEST / "IMPORT.json").exists():
                sys.exit(f"{DEST} exists and was not made by this script. Move it first.")
            shutil.rmtree(DEST)
        engine = DEST / "engine"
        manifest, skipped = {}, []
        for item in [*PROJECTS, *SHARED_FILES]:
            copy_text(source / "engine" / item, engine, manifest, skipped, source / "engine")
        copy_text(source / STYLES, DEST, manifest, skipped, source)
        shutil.copy(source / "LICENSE.md", DEST / "LICENSE.md")
        notices = source / "game" / "thirdpartylegalnotices"
        shutil.copytree(notices, DEST / "thirdpartylegalnotices")

    record = {
        "upstream": UPSTREAM, "commit": commit, "license": "MIT", "framework": args.framework,
        "projects": PROJECTS, "skipped_non_text": skipped, "patched": sorted(PATCHES), "original_sha256": manifest,
    }
    (DEST / "IMPORT.json").write_text(json.dumps(record, indent=1))
    adapt(engine, args.framework)
    print(f"Imported {len(manifest)} files, skipped {len(skipped)} others")
    if args.no_build:
        return
    report(build(engine))


if __name__ == "__main__":
    main()
