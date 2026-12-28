#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Build the C# side of the Gem, and add the Gem to a project.

    python3 Scripts/setup.py                                   # C# with the s&box libraries
    python3 Scripts/setup.py --without-sbox                    # only the C# scripting itself
    python3 Scripts/setup.py --engine ~/o3de --project ~/Game  # also register and enable the Gems

The s&box sources come with the Gem in External/sbox. When that folder is missing, as after unpacking the one-file text
version, they are fetched from GitHub first.
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
RUNTIME = GEM / "Managed" / "bin" / "runtime"


def run(*args):
    print("+", *args)
    subprocess.run([str(a) for a in args], check=True)


def native_folder():
    """Where NuGet packages keep native libraries for this computer."""
    system = {"Windows": "win", "Darwin": "osx"}.get(platform.system(), "linux")
    machine = platform.machine().lower()
    folder = f"{system}-{'arm64' if machine in ('arm64', 'aarch64') else 'x64'}"
    return ("osx", "native") if system == "osx" else (folder, "native")


def build_managed(with_sbox: bool):
    projects = ["OpenCry.Managed"] + (["OpenCry.Sandbox", "OpenCry.UI"] if with_sbox else [])
    shutil.rmtree(RUNTIME, ignore_errors=True)
    RUNTIME.mkdir(parents=True)
    # The later project adds files. Files from OpenCry.Managed, which owns the runtime config, win.
    for name in projects:
        run("dotnet", "build", GEM / "Managed" / name, "-c", "Release", "-v", "q", "-nologo", "-clp:ErrorsOnly")
        output = GEM / "Managed" / name / "bin" / "Release" / "net10.0"
        for item in output.rglob("*"):
            relative = item.relative_to(output)
            if relative.parts[0] == "runtimes":
                # .NET looks for native libraries beside the assembly that uses them.
                if relative.parts[1:3] != native_folder():
                    continue
                relative = Path(item.name)
            target = RUNTIME / relative
            wanted = name == "OpenCry.Managed" or item.suffix in (".dll", ".pdb", ".so", ".dylib") or relative.parts[0] == "ui"
            if item.is_file() and not target.exists() and wanted:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(item, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--without-sbox", action="store_true")
    parser.add_argument("--sbox-source", type=Path, help="sbox-public checkout to import again, in place of the sources in External/sbox")
    parser.add_argument("--engine", type=Path, help="O3DE engine folder")
    parser.add_argument("--project", type=Path, help="O3DE project folder")
    args = parser.parse_args()

    if not shutil.which("dotnet"):
        sys.exit("The .NET SDK (10 or newer) is not installed. On Ubuntu: sudo apt install dotnet-sdk-10.0")
    if bool(args.engine) != bool(args.project):
        parser.error("--engine and --project go together")

    if not args.without_sbox:
        if args.sbox_source:
            run(sys.executable, GEM / "Scripts" / "import_sbox.py", "--no-build", "--source", args.sbox_source)
        elif not (GEM / "External" / "sbox" / "IMPORT.json").exists():
            run(sys.executable, GEM / "Scripts" / "import_sbox.py", "--no-build")
    build_managed(not args.without_sbox)

    if args.engine:
        cli = args.engine / "scripts" / ("o3de.bat" if os.name == "nt" else "o3de.sh")
        gems = [GEM]
        # Shows the panels. It lies next to this Gem and has no use without the s&box libraries.
        if not args.without_sbox and (GEM.parent / "OpenCryBridgeUi").exists():
            gems.append(GEM.parent / "OpenCryBridgeUi")
        # Effects and themes that work on their own.
        if (GEM.parent / "OpenCryCommunity").exists():
            gems.append(GEM.parent / "OpenCryCommunity")
        for gem in gems:
            run(cli, "register", "--gem-path", gem)
            run(cli, "enable-gem", "--gem-name", gem.name, "--project-path", args.project)
        scripts = args.project / "Scripts" / "CSharp"
        if not args.without_sbox and not scripts.exists():
            shutil.copytree(GEM / "Samples" / "Scripts", scripts)
            print(f"Sample scripts are in {scripts}")
    print("Done. Build your O3DE project, then add a 'C# Script' component to an entity.")


if __name__ == "__main__":
    main()
