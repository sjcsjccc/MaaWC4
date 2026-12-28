"""Apply MaaWC4's update defaults before compiling the two pinned GUI clients.

Change the fallback, not the stored preference. Existing profiles without a
source inherit GitHub on upgrade. A saved source wins, including MirrorChyan.
"""

from __future__ import annotations

import argparse
from pathlib import Path

PC_DEFAULT = "GetValue(ConfigurationKeys.DownloadSourceIndex, 1)"
ANDROID_SETTINGS = "app/src/main/java/com/aliothmoon/maafw/settings/"
PATCHES = {
    "windows": {
        # Initial load and profile switching must use the same fallback.
        path: (PC_DEFAULT, PC_DEFAULT.replace(", 1)", ", 0)"))
        for path in (
            "MFAAvalonia/ViewModels/UsersControls/Settings/VersionUpdateSettingsUserControlModel.cs",
            "MFAAvalonia/Helper/Instances.cs",
        )
    },
    "android": {
        # The generated DataStore schema and the Kotlin constructor both have defaults.
        ANDROID_SETTINGS + "AppSettings.kt": (
            '@PrefKey(default = "MIRRORCHYAN")\n    val updateSource: String = "MIRRORCHYAN",',
            '@PrefKey(default = "GITHUB")\n    val updateSource: String = "GITHUB",',
        ),
        ANDROID_SETTINGS + "AppSettingsManager.kt": (
            "UpdateSource.valueOf(raw) }.getOrDefault(UpdateSource.MIRRORCHYAN)",
            "UpdateSource.valueOf(raw) }.getOrDefault(UpdateSource.GITHUB)",
        ),
    },
}


def apply_defaults(platform: str, root: Path) -> None:
    pending = {}
    for name, (old, new) in PATCHES[platform].items():
        path = root / name
        data = path.read_bytes()
        newline = b"\r\n" if b"\r\n" in data else b"\n"
        before, after = (s.encode().replace(b"\n", newline) for s in (old, new))
        if data.count(before) + data.count(after) != 1:
            raise ValueError(f"Unexpected update source in {path}. Check upstream defaults.")
        if before in data:
            pending[path] = data.replace(before, after)
    for path, data in pending.items():
        path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=PATCHES)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    apply_defaults(args.platform, args.root)
