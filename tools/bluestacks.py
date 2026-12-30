"""BlueStacks emulator ADB discovery and connection helper."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from maa.controller import AdbController
from maa.define import MaaAdbInputMethodEnum, MaaAdbScreencapMethodEnum
from maa.toolkit import AdbDevice, Toolkit

DEFAULT_BLUESTACKS_ADB_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe"),
    Path(r"C:\Program Files\BlueStacks_bgp64_hyperv\HD-Adb.exe"),
    Path(r"C:\Program Files\BlueStacks_nxt_cn\HD-Adb.exe"),
    Path(r"C:\Program Files (x86)\BlueStacks_nxt\HD-Adb.exe"),
)

DEFAULT_BLUESTACKS_CONF_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\ProgramData\BlueStacks_nxt\bluestacks.conf"),
    Path(r"C:\ProgramData\BlueStacks_bgp64_hyperv\bluestacks.conf"),
    Path(r"C:\ProgramData\BlueStacks_nxt_cn\bluestacks.conf"),
)


@dataclass(frozen=True)
class BlueStacksTarget:
    """Resolved BlueStacks ADB connection target."""

    name: str
    adb_path: Path
    address: str
    screencap_methods: int = int(MaaAdbScreencapMethodEnum.Default)
    input_methods: int = int(MaaAdbInputMethodEnum.Default)
    config: dict | None = None


def find_bluestacks_adb(explicit_adb: Optional[str] = None) -> Optional[Path]:
    """Locate BlueStacks HD-Adb.exe or fall back to system adb in PATH."""
    if explicit_adb:
        p = Path(explicit_adb)
        return p if p.exists() else None

    env_adb = os.environ.get("MAAWC4_ADB_PATH")
    if env_adb and Path(env_adb).exists():
        return Path(env_adb)

    for candidate in DEFAULT_BLUESTACKS_ADB_CANDIDATES:
        if candidate.exists():
            return candidate

    sys_adb = shutil.which("adb")
    return Path(sys_adb) if sys_adb else None


def parse_bluestacks_ports(conf_path: Optional[Path] = None) -> list[tuple[str, int]]:
    """Extract (instance_name, adb_port) pairs from bluestacks.conf."""
    paths = [conf_path] if conf_path else list(DEFAULT_BLUESTACKS_CONF_CANDIDATES)
    results: list[tuple[str, int]] = []
    pattern = re.compile(r'^bst\.instance\.([^.]+)\.status\.adb_port="?(\d+)"?\s*$')

    for path in paths:
        if not path or not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line in text.splitlines():
            match = pattern.match(line.strip())
            if match:
                instance_name, port_str = match.groups()
                port = int(port_str)
                if 1024 <= port <= 65535:
                    results.append((instance_name, port))
        if results:
            break
    return results


def discover_targets(
    explicit_adb: Optional[str] = None,
    explicit_address: Optional[str] = None,
) -> list[BlueStacksTarget]:
    """Discover BlueStacks ADB targets via MaaFramework Toolkit + bluestacks.conf fallback."""
    adb_path = find_bluestacks_adb(explicit_adb)

    if explicit_address and adb_path:
        return [
            BlueStacksTarget(
                name="BlueStacks (Manual)",
                adb_path=adb_path,
                address=explicit_address,
                input_methods=int(MaaAdbInputMethodEnum.AdbShell),
                config={},
            )
        ]

    targets: list[BlueStacksTarget] = []
    seen: set[str] = set()

    # 1. Preferred: MaaFramework built-in emulator discovery (auto-detects optimal screencap/input).
    devices: list[AdbDevice] = Toolkit.find_adb_devices(adb_path) if adb_path else Toolkit.find_adb_devices()
    for dev in devices:
        if dev.address in seen:
            continue
        seen.add(dev.address)
        targets.append(
            BlueStacksTarget(
                name=dev.name,
                adb_path=dev.adb_path,
                address=dev.address,
                screencap_methods=dev.screencap_methods,
                input_methods=dev.input_methods,
                config=dev.config,
            )
        )

    # 2. Fallback: Parse bluestacks.conf for dynamic ADB ports (e.g., 5555, 5565, 5575).
    if adb_path:
        for instance_name, port in parse_bluestacks_ports():
            addr = f"127.0.0.1:{port}"
            if addr in seen:
                continue
            seen.add(addr)
            targets.append(
                BlueStacksTarget(
                    name=f"BlueStacks ({instance_name})",
                    adb_path=adb_path,
                    address=addr,
                    config={},
                )
            )

    return targets


def connect_bluestacks(
    adb_path: Optional[str] = None,
    address: Optional[str] = None,
    index: int = 0,
) -> tuple[AdbController, BlueStacksTarget]:
    """Connect to a BlueStacks instance and return (AdbController, BlueStacksTarget)."""
    targets = discover_targets(explicit_adb=adb_path, explicit_address=address)
    if not targets:
        raise RuntimeError(
            "未检测到蓝叠模拟器 ADB 设备。\n"
            "请确认：\n"
            "1. 蓝叠模拟器已启动；\n"
            "2. 在蓝叠【设置 -> 高级】中已开启 Android 调试桥 (ADB)；\n"
            "3. 或通过 --adb 与 --address 手动指定 HD-Adb.exe 路径及端口（默认 127.0.0.1:5555）。"
        )

    if index < 0 or index >= len(targets):
        raise IndexError(f"设备索引越界: index={index}, 共发现 {len(targets)} 个设备")

    target = targets[index]
    controller = AdbController(
        adb_path=target.adb_path,
        address=target.address,
        screencap_methods=target.screencap_methods,
        input_methods=target.input_methods,
        config=target.config or {},
    )
    # Align CLI controller coordinate space with interface.json (`display_short_side: 720`).
    controller.set_screenshot_target_short_side(720)
    job = controller.post_connection().wait()
    if not job.succeeded or not controller.connected:
        raise RuntimeError(f"连接蓝叠失败: adb={target.adb_path}, address={target.address}")
    return controller, target
