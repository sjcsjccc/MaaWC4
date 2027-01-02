"""Multi-emulator ADB discovery and connection helper for MaaWC4.

Supports automatic discovery & optimal screencap/input configuration across:
  - MuMu Player 12 (with MaaFramework EmulatorExtras fast screencap)
  - LDPlayer 9 / 5 / 4 (with MaaFramework EmulatorExtras fast screencap)
  - BlueStacks 5 / NXT / Hyper-V / CN (including dynamic bluestacks.conf ports)
  - NoxPlayer (夜神)
  - MEmu (逍遥)
  - Generic ADB emulators & USB/Wireless Android devices
"""

from __future__ import annotations

import os
import re
import shutil
import socket
from concurrent.futures import ThreadPoolExecutor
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

DEFAULT_MUMU_ADB_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\Program Files\Netease\MuMu Player 12\shell\adb.exe"),
    Path(r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe"),
    Path(r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe"),
    Path(r"D:\Program Files\Netease\MuMu Player 12\shell\adb.exe"),
    Path(r"D:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe"),
    Path(r"D:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe"),
)

DEFAULT_LDPLAYER_ADB_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\LDPlayer\LDPlayer9\adb.exe"),
    Path(r"D:\LDPlayer\LDPlayer9\adb.exe"),
    Path(r"C:\leidian\LDPlayer9\adb.exe"),
    Path(r"D:\leidian\LDPlayer9\adb.exe"),
    Path(r"C:\LDPlayer\LDPlayer4.0\adb.exe"),
    Path(r"D:\LDPlayer\LDPlayer4.0\adb.exe"),
)

DEFAULT_NOX_ADB_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\Program Files (x86)\Nox\bin\nox_adb.exe"),
    Path(r"C:\Program Files\Nox\bin\nox_adb.exe"),
    Path(r"D:\Program Files\Nox\bin\nox_adb.exe"),
    Path(r"D:\Nox\bin\nox_adb.exe"),
)

DEFAULT_MEMU_ADB_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\Program Files\Microvirt\MEmu\adb.exe"),
    Path(r"D:\Program Files\Microvirt\MEmu\adb.exe"),
    Path(r"C:\Microvirt\MEmu\adb.exe"),
    Path(r"D:\Microvirt\MEmu\adb.exe"),
)


@dataclass(frozen=True)
class EmulatorProfile:
    """Static discovery metadata for a known desktop Android emulator."""

    key: str
    display_name: str
    adb_candidates: tuple[Path, ...]
    default_ports: tuple[int, ...]
    keywords: tuple[str, ...]


EMULATOR_PROFILES: tuple[EmulatorProfile, ...] = (
    EmulatorProfile(
        key="mumu",
        display_name="MuMu Player 12",
        adb_candidates=DEFAULT_MUMU_ADB_CANDIDATES,
        default_ports=(16384, 16416, 16448, 16480),
        keywords=("mumu", "netease", "nemu"),
    ),
    EmulatorProfile(
        key="ldplayer",
        display_name="LDPlayer",
        adb_candidates=DEFAULT_LDPLAYER_ADB_CANDIDATES,
        default_ports=(5555, 5557, 5559, 5561),
        keywords=("ldplayer", "leidian", "dnplayer", "ld"),
    ),
    EmulatorProfile(
        key="bluestacks",
        display_name="BlueStacks",
        adb_candidates=DEFAULT_BLUESTACKS_ADB_CANDIDATES,
        default_ports=(5555, 5565, 5575),
        keywords=("bluestacks", "hd-adb", "bst"),
    ),
    EmulatorProfile(
        key="nox",
        display_name="NoxPlayer",
        adb_candidates=DEFAULT_NOX_ADB_CANDIDATES,
        default_ports=(62001, 62025, 62026),
        keywords=("nox", "bignox"),
    ),
    EmulatorProfile(
        key="memu",
        display_name="MEmu",
        adb_candidates=DEFAULT_MEMU_ADB_CANDIDATES,
        default_ports=(21503, 21513, 21523),
        keywords=("memu", "microvirt"),
    ),
)

SUPPORTED_EMULATORS: tuple[str, ...] = tuple(p.key for p in EMULATOR_PROFILES)
_PROFILE_BY_KEY: dict[str, EmulatorProfile] = {p.key: p for p in EMULATOR_PROFILES}


@dataclass(frozen=True)
class EmulatorTarget:
    """Resolved ADB connection target across any supported emulator or Android device."""

    name: str
    adb_path: Path
    address: str
    emulator: str = "adb"
    screencap_methods: int = int(MaaAdbScreencapMethodEnum.Default)
    input_methods: int = int(MaaAdbInputMethodEnum.Default)
    config: dict | None = None

    @property
    def extras_summary(self) -> str:
        extras = (self.config or {}).get("extras")
        if not isinstance(extras, dict):
            return ""
        enabled = [
            k for k, v in extras.items() if isinstance(v, dict) and v.get("enable") is True
        ]
        return ",".join(enabled)


# Backwards-compatible alias
BlueStacksTarget = EmulatorTarget


def detect_emulator_kind(
    name: str = "",
    adb_path: Optional[Path] = None,
    address: str = "",
    config: Optional[dict] = None,
) -> str:
    """Classify an ADB device into a known emulator key (`mumu`, `ldplayer`, `bluestacks`, `nox`, `memu`, or `adb`)."""
    extras = (config or {}).get("extras")
    if isinstance(extras, dict):
        if isinstance(extras.get("mumu"), dict) and extras["mumu"].get("enable"):
            return "mumu"
        if isinstance(extras.get("ld"), dict) and extras["ld"].get("enable"):
            return "ldplayer"

    haystack = f"{name} {adb_path or ''}".lower()
    for profile in EMULATOR_PROFILES:
        if any(kw in haystack for kw in profile.keywords):
            return profile.key

    # Port-based heuristic only for unambiguous emulator port ranges.
    m = re.search(r":(\d+)$", address.strip())
    if m:
        port = int(m.group(1))
        if 16384 <= port <= 17408 and (port - 16384) % 32 == 0:
            return "mumu"
        if 62001 <= port <= 62100:
            return "nox"
        if 21503 <= port <= 21603 and (port - 21503) % 10 == 0:
            return "memu"
    return "adb"


def find_adb_for_emulator(
    emulator: Optional[str] = None,
    explicit_adb: Optional[str] = None,
) -> Optional[Path]:
    """Locate an ADB binary: explicit flag > MAAWC4_ADB_PATH > requested emulator > installed emulators > PATH."""
    if explicit_adb:
        p = Path(explicit_adb)
        return p if p.exists() else None

    env_adb = os.environ.get("MAAWC4_ADB_PATH")
    if env_adb and Path(env_adb).exists():
        return Path(env_adb)

    if emulator:
        profile = _PROFILE_BY_KEY.get(emulator.lower())
        if profile:
            for cand in profile.adb_candidates:
                if cand.exists():
                    return cand

    for profile in EMULATOR_PROFILES:
        for cand in profile.adb_candidates:
            if cand.exists():
                return cand

    sys_adb = shutil.which("adb")
    return Path(sys_adb) if sys_adb else None


def find_bluestacks_adb(explicit_adb: Optional[str] = None) -> Optional[Path]:
    """Locate BlueStacks HD-Adb.exe (or MAAWC4_ADB_PATH / system adb fallback)."""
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


def _is_local_port_open(port: int, timeout: float = 0.05) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _filter_by_emulator(targets: list[EmulatorTarget], emulator: Optional[str]) -> list[EmulatorTarget]:
    if not emulator:
        return targets
    wanted = emulator.strip().lower()
    return [
        t for t in targets if t.emulator.lower() == wanted or wanted in t.name.lower()
    ]


def discover_targets(
    explicit_adb: Optional[str] = None,
    explicit_address: Optional[str] = None,
    *,
    emulator: Optional[str] = None,
    probe_local_ports: bool = True,
) -> list[EmulatorTarget]:
    """Discover ADB targets across MuMu 12, LDPlayer, BlueStacks, Nox, MEmu, and generic ADB."""
    adb_path = find_adb_for_emulator(emulator=emulator, explicit_adb=explicit_adb)

    if explicit_address and adb_path:
        kind = emulator.lower() if emulator else detect_emulator_kind(adb_path=adb_path, address=explicit_address)
        display = _PROFILE_BY_KEY[kind].display_name if kind in _PROFILE_BY_KEY else "ADB"
        return [
            EmulatorTarget(
                name=f"{display} (Manual)",
                adb_path=adb_path,
                address=explicit_address,
                emulator=kind,
                screencap_methods=int(MaaAdbScreencapMethodEnum.Default),
                input_methods=int(MaaAdbInputMethodEnum.Default),
                config={},
            )
        ]

    targets: list[EmulatorTarget] = []
    seen: set[str] = set()

    def _add_devices(devices: list[AdbDevice]) -> None:
        for dev in devices:
            if dev.address in seen:
                continue
            seen.add(dev.address)
            kind = detect_emulator_kind(dev.name, dev.adb_path, dev.address, dev.config)
            targets.append(
                EmulatorTarget(
                    name=dev.name,
                    adb_path=dev.adb_path,
                    address=dev.address,
                    emulator=kind,
                    screencap_methods=dev.screencap_methods,
                    input_methods=dev.input_methods,
                    config=dev.config,
                )
            )

    # 1. Preferred: MaaFramework built-in multi-emulator discovery (auto-enables MuMu/LD EmulatorExtras).
    # Only pass an explicit adb_path if the caller explicitly requested one; otherwise let Toolkit scan all emulators.
    if explicit_adb and adb_path:
        _add_devices(Toolkit.find_adb_devices(adb_path))
    else:
        _add_devices(Toolkit.find_adb_devices())
        # Supplement with any installed emulator ADBs that Toolkit didn't probe on its own.
        probed_adbs: set[Path] = {t.adb_path for t in targets}
        for profile in EMULATOR_PROFILES:
            for cand in profile.adb_candidates:
                if cand.exists() and cand not in probed_adbs:
                    probed_adbs.add(cand)
                    _add_devices(Toolkit.find_adb_devices(cand))
                    break

    # 2. Fallback: Parse bluestacks.conf for dynamic BlueStacks ADB ports (e.g., 5555, 5565, 5575).
    bs_adb = find_bluestacks_adb(explicit_adb)
    if bs_adb:
        for instance_name, port in parse_bluestacks_ports():
            addr = f"127.0.0.1:{port}"
            if addr in seen:
                continue
            seen.add(addr)
            targets.append(
                EmulatorTarget(
                    name=f"BlueStacks ({instance_name})",
                    adb_path=bs_adb,
                    address=addr,
                    emulator="bluestacks",
                    config={},
                )
            )

    # 3. Fallback: Probe listening localhost ports concurrently (Windows TCP SYN timeout
    # would otherwise serialize 16 x 50ms = ~800ms on closed ports), preserving deterministic order.
    if probe_local_ports:
        probe_candidates: list[tuple[EmulatorProfile, Path, int, int, str]] = []
        probe_ports: list[int] = []
        probe_port_set: set[int] = set()
        for profile in EMULATOR_PROFILES:
            if profile.key == "bluestacks":
                continue
            prof_adb = next((c for c in profile.adb_candidates if c.exists()), None) or adb_path
            if not prof_adb:
                continue
            for idx, port in enumerate(profile.default_ports):
                addr = f"127.0.0.1:{port}"
                if addr in seen:
                    continue
                probe_candidates.append((profile, prof_adb, idx, port, addr))
                if port not in probe_port_set:
                    probe_port_set.add(port)
                    probe_ports.append(port)

        if probe_ports:
            if len(probe_ports) == 1:
                open_ports = {probe_ports[0]} if _is_local_port_open(probe_ports[0]) else set()
            else:
                with ThreadPoolExecutor(max_workers=min(16, len(probe_ports))) as pool:
                    open_ports = {
                        port for port, is_open in zip(probe_ports, pool.map(_is_local_port_open, probe_ports)) if is_open
                    }
            for profile, prof_adb, idx, port, addr in probe_candidates:
                if port in open_ports and addr not in seen:
                    seen.add(addr)
                    targets.append(
                        EmulatorTarget(
                            name=f"{profile.display_name} (#{idx})",
                            adb_path=prof_adb,
                            address=addr,
                            emulator=profile.key,
                            config={},
                        )
                    )

    return _filter_by_emulator(targets, emulator)


def connect_emulator(
    adb_path: Optional[str] = None,
    address: Optional[str] = None,
    index: int = 0,
    *,
    emulator: Optional[str] = None,
) -> tuple[AdbController, EmulatorTarget]:
    """Connect to any supported Android emulator or device and return (AdbController, EmulatorTarget)."""
    targets = discover_targets(explicit_adb=adb_path, explicit_address=address, emulator=emulator)
    if not targets:
        filter_hint = f"（筛选模拟器: {emulator}）" if emulator else ""
        raise RuntimeError(
            f"未检测到可用的安卓模拟器或 ADB 设备{filter_hint}。\n"
            "请确认：\n"
            "1. 模拟器已启动（支持 MuMu 12 / 雷电 / 蓝叠 / 夜神 / 逍遥 或安卓真机）；\n"
            "2. 已开启 ADB 调试（蓝叠：设置→高级→ADB；雷电：设置→其他→开启ADB；MuMu 12 默认开启 16384 端口）；\n"
            "3. 或通过 --adb 与 --address 手动指定 adb.exe 路径及端口（如 MuMu: 127.0.0.1:16384，蓝叠/雷电: 127.0.0.1:5555）。"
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
        raise RuntimeError(
            f"连接模拟器失败: name={target.name}, adb={target.adb_path}, address={target.address}"
        )
    return controller, target


# Backwards-compatible alias
connect_bluestacks = connect_emulator
