"""Cross-platform native builder & verifier for MaaWC4 export agent.

Supports:
  - `--target android` (default): NDK arm64-v8a `libwc4export.so` with dynamic
    `libc++_shared.so`, 16KB page alignment, and ELF symbol-export guards.
  - `--target windows`: native `wc4export.exe` (zero Python / zero PowerShell
    dependency, dynamically loading MFAAvalonia's `MaaAgentServer.dll`).

Shared by local packaging scripts and GitHub Actions (`.github/workflows/release.yml`).
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PREFERRED_NDK_VERSION = "28.2.13676358"
FORBIDDEN_SYMBOL_RE = re.compile(r"use_facet|__cxa_throw")


def _host_prebuilt_tag() -> str:
    sys_name = platform.system().lower()
    if sys_name == "windows":
        return "windows-x86_64"
    if sys_name == "darwin":
        return "darwin-x86_64"
    return "linux-x86_64"


def resolve_ndk_bin(android_home: Path, ndk_version: str | None = None) -> Path:
    ndk_root = android_home / "ndk"
    if not ndk_root.is_dir():
        raise FileNotFoundError(f"NDK directory not found under ANDROID_HOME: {ndk_root}")

    candidates: list[Path] = []
    if ndk_version:
        candidates.append(ndk_root / ndk_version)
    else:
        pref = ndk_root / PREFERRED_NDK_VERSION
        if pref.is_dir():
            candidates.append(pref)
        others = sorted(
            (p for p in ndk_root.iterdir() if p.is_dir() and p != pref),
            key=lambda p: p.name,
            reverse=True,
        )
        candidates.extend(others)

    tag = _host_prebuilt_tag()
    for cand in candidates:
        bin_dir = cand / "toolchains" / "llvm" / "prebuilt" / tag / "bin"
        if bin_dir.is_dir():
            return bin_dir
    raise FileNotFoundError(f"No LLVM prebuilt toolchain found under {ndk_root} for host {tag!r}")


def build_native_agent(
    *,
    android_home: Path,
    source_cpp: Path,
    so_dir: Path,
    out_so: Path,
    ndk_version: str | None = None,
) -> Path:
    ndk_bin = resolve_ndk_bin(android_home, ndk_version=ndk_version)
    is_win = platform.system().lower() == "windows"
    cxx = ndk_bin / ("aarch64-linux-android24-clang++.cmd" if is_win else "aarch64-linux-android24-clang++")
    readelf = ndk_bin / ("llvm-readelf.exe" if is_win else "llvm-readelf")
    nm = ndk_bin / ("llvm-nm.exe" if is_win else "llvm-nm")

    if not cxx.is_file():
        raise FileNotFoundError(f"NDK C++ compiler not found: {cxx}")
    if not (so_dir / "libMaaAgentServer.so").is_file():
        raise FileNotFoundError(f"libMaaAgentServer.so not found in: {so_dir}")

    out_so.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(cxx),
        "-std=c++17",
        "-O2",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fPIE",
        "-pie",
        "-Wl,-z,max-page-size=16384",
        "-Wl,--build-id=sha1",
        "-o",
        str(out_so),
        str(source_cpp),
        f"-L{so_dir}",
        "-lMaaAgentServer",
    ]
    print(f"[build-native-agent] Compiling {source_cpp} -> {out_so}")
    subprocess.run(cmd, check=True)

    # Verify dynamic library dependencies (must link libc++_shared.so dynamically, never static-libstdc++).
    readelf_out = subprocess.check_output([str(readelf), "-d", str(out_so)], text=True, encoding="utf-8", errors="replace")
    needed_lines = [ln.strip() for ln in readelf_out.splitlines() if "NEEDED" in ln]
    for ln in needed_lines:
        print(f"  {ln}")
    joined_needed = "\n".join(needed_lines)
    for req_lib in ("libMaaAgentServer.so", "libc++_shared.so"):
        if req_lib not in joined_needed:
            raise RuntimeError(f"{out_so.name} missing required NEEDED entry: {req_lib}")

    # Verify no libc++/libc++abi runtime symbols leaked into dynamic export table.
    exports = subprocess.check_output(
        [str(nm), "-D", "--defined-only", "-C", str(out_so)],
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if FORBIDDEN_SYMBOL_RE.search(exports):
        raise RuntimeError(f"{out_so.name} unexpectedly exports libc++/libc++abi runtime symbols!")

    size_kb = out_so.stat().st_size / 1024.0
    print(f"[build-native-agent] Verified {out_so} ({size_kb:.1f} KB)")
    return out_so


def _find_msvc_vcvars() -> Path | None:
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    vswhere = Path(pf86) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if vswhere.is_file():
        res = subprocess.run(
            [
                str(vswhere),
                "-latest",
                "-products",
                "*",
                "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                "-property",
                "installationPath",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        vs_root = res.stdout.strip()
        if vs_root:
            vcvars = Path(vs_root) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
            if vcvars.is_file():
                return vcvars
    return None


def resolve_windows_compiler() -> tuple[str, str]:
    """Return `(kind, path)` where `kind` is one of `'msvc'`, `'vcvars'`, `'gnu'`."""
    cl = shutil.which("cl")
    if cl:
        return ("msvc", cl)
    vcvars = _find_msvc_vcvars()
    if vcvars is not None:
        return ("vcvars", str(vcvars))
    for cand in ("g++", "x86_64-w64-mingw32-g++", "clang++"):
        found = shutil.which(cand)
        if found:
            return ("gnu", found)
    raise FileNotFoundError(
        "No Windows C++17 compiler found (expected MSVC cl.exe, Visual Studio C++ Build Tools, MinGW g++, or clang++)"
    )


def build_windows_agent(
    *,
    source_cpp: Path,
    out_exe: Path,
    cli_test: bool = False,
) -> Path:
    kind, tool = resolve_windows_compiler()
    source_abs = source_cpp.resolve()
    out_abs = out_exe.resolve()
    out_abs.parent.mkdir(parents=True, exist_ok=True)
    print(f"[build-native-agent] Compiling Windows ({kind}) {source_abs} -> {out_abs}")

    if kind in ("msvc", "vcvars"):
        obj_path = out_abs.with_suffix(".obj")
        cl_flags = [
            "cl",
            "/nologo",
            "/std:c++17",
            "/O2",
            "/EHsc",
            "/utf-8",
            "/MT",
            "/W4",
            "/WX",
            "/D_CRT_SECURE_NO_WARNINGS",
        ]
        if cli_test:
            cl_flags.append("/DWC4_EXPORT_CLI_TEST")
        cl_flags.extend([str(source_abs), f"/Fo:{obj_path}", f"/Fe:{out_abs}"])
        try:
            if kind == "msvc":
                subprocess.run(cl_flags, check=True)
            else:
                quoted_cl = " ".join(f'"{a}"' if " " in a else a for a in cl_flags)
                with tempfile.TemporaryDirectory(prefix="wc4_msvc_") as tmp_dir:
                    bat_file = Path(tmp_dir) / "build_msvc.cmd"
                    bat_file.write_text(
                        f'@echo off\r\nchcp 65001 >nul\r\ncall "{tool}" >nul || exit /b 1\r\n{quoted_cl}\r\n',
                        encoding="utf-8",
                    )
                    subprocess.run(["cmd.exe", "/d", "/c", str(bat_file)], check=True)
        finally:
            if obj_path.exists():
                obj_path.unlink(missing_ok=True)
    else:
        cmd = [
            tool,
            "-std=c++17",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-static",
            "-static-libgcc",
            "-static-libstdc++",
        ]
        if cli_test:
            cmd.append("-DWC4_EXPORT_CLI_TEST")
        cmd.extend([str(source_abs), "-o", str(out_abs)])
        subprocess.run(cmd, check=True)

    if not out_abs.is_file() or out_abs.stat().st_size == 0:
        raise RuntimeError(f"Expected non-empty Windows binary at {out_abs}")
    size_kb = out_abs.stat().st_size / 1024.0
    print(f"[build-native-agent] Verified {out_abs} ({size_kb:.1f} KB)")
    return out_abs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compile & verify MaaWC4 native export agent (Android libwc4export.so / Windows wc4export.exe)"
    )
    parser.add_argument(
        "--target",
        choices=("android", "windows"),
        default="android",
        help="Build target platform (default: android)",
    )
    parser.add_argument(
        "--android-home",
        type=Path,
        default=None,
        help="Android SDK root (defaults to ANDROID_HOME env var or android/sdk)",
    )
    parser.add_argument("--ndk-version", type=str, default=None, help="Specific NDK version under $ANDROID_HOME/ndk")
    parser.add_argument(
        "--source",
        type=Path,
        default=PROJECT_ROOT / "android" / "native_agent" / "wc4_export_agent.cpp",
        help="Path to wc4_export_agent.cpp",
    )
    parser.add_argument(
        "--so-dir",
        type=Path,
        default=PROJECT_ROOT / "android" / "MaaFwApp" / "app" / "src" / "main" / "jniLibs" / "arm64-v8a",
        help="Directory containing libMaaAgentServer.so (android target)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output binary path (defaults to libwc4export.so for android, gui/wc4export.exe for windows)",
    )
    parser.add_argument(
        "--cli-test",
        action="store_true",
        help="Build standalone CLI test binary (-DWC4_EXPORT_CLI_TEST) for windows target",
    )
    args = parser.parse_args()

    if args.target == "windows":
        out_exe = args.out or (PROJECT_ROOT / "gui" / "wc4export.exe")
        build_windows_agent(source_cpp=args.source, out_exe=out_exe, cli_test=args.cli_test)
        return 0

    android_home = args.android_home
    if android_home is None:
        env_home = os.environ.get("ANDROID_HOME")
        android_home = Path(env_home) if env_home else (PROJECT_ROOT / "android" / "sdk")

    out_so = args.out or (PROJECT_ROOT / "android" / "agent-dist" / "arm64-v8a" / "jniLibs" / "libwc4export.so")
    build_native_agent(
        android_home=android_home,
        source_cpp=args.source,
        so_dir=args.so_dir,
        out_so=out_so,
        ndk_version=args.ndk_version,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
