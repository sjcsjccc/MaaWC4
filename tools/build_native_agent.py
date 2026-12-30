"""Cross-platform NDK builder & ELF symbol verifier for Android `libwc4export.so`.

Shared by both local Windows packaging (`build_android_apk.bat`) and GitHub Actions
(`.github/workflows/release.yml`) so compiler flags, dynamic libc++_shared linkage,
16KB page-size alignment, and symbol-export guards never drift.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import subprocess
import sys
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile & verify Android arm64-v8a libwc4export.so")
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
        help="Directory containing libMaaAgentServer.so",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=PROJECT_ROOT / "android" / "agent-dist" / "arm64-v8a" / "jniLibs" / "libwc4export.so",
        help="Output path for libwc4export.so",
    )
    args = parser.parse_args()

    android_home = args.android_home
    if android_home is None:
        env_home = os.environ.get("ANDROID_HOME")
        android_home = Path(env_home) if env_home else (PROJECT_ROOT / "android" / "sdk")

    build_native_agent(
        android_home=android_home,
        source_cpp=args.source,
        so_dir=args.so_dir,
        out_so=args.out,
        ndk_version=args.ndk_version,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
