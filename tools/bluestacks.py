"""Backwards-compatible shim re-exporting multi-emulator ADB helpers from `tools.emulator`."""

from __future__ import annotations

from tools.emulator import (
    DEFAULT_BLUESTACKS_ADB_CANDIDATES,
    DEFAULT_BLUESTACKS_CONF_CANDIDATES,
    BlueStacksTarget,
    EmulatorTarget,
    connect_bluestacks,
    connect_emulator,
    discover_targets,
    find_adb_for_emulator,
    find_bluestacks_adb,
    parse_bluestacks_ports,
)

__all__ = [
    "DEFAULT_BLUESTACKS_ADB_CANDIDATES",
    "DEFAULT_BLUESTACKS_CONF_CANDIDATES",
    "BlueStacksTarget",
    "EmulatorTarget",
    "connect_bluestacks",
    "connect_emulator",
    "discover_targets",
    "find_adb_for_emulator",
    "find_bluestacks_adb",
    "parse_bluestacks_ports",
]
