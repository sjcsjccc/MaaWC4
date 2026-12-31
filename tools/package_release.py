"""Package standalone GitHub Release artifacts for MaaWC4 (PC win-x64 zip + Android arm64 APK)."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VERSION = "0.3.1"

# Debug/internal tasks present in assets/interface.json that should not ship in end-user releases.
DEV_ONLY_ENTRIES = {"WC4_BattleProbe"}

# Options requiring Python Agent that should be hidden in standalone no-Python PC & Android releases.
# (General skill/star scanning now runs as pure JSON Pipeline on both PC and Android!)
PYTHON_ONLY_OPTIONS: set[str] = set()

# Per-platform task ordering & small metadata overrides (all task definitions & options come from assets/interface.json).
PC_TASK_OVERRIDES: dict[str, dict] = {
    "WC4_Conquest1943Cuba": {
        "default_check": True,
        "repeatable": True,
        "repeat_count": 1,
    },
    "WC4_StartUp": {
        "default_check": False,
    },
    "WC4_ScanOwnedGenerals": {
        "default_check": False,
    },
    "WC4_ScanEliteForces": {
        "default_check": False,
    },
    "WC4_ScanAccountBox": {
        "default_check": False,
    },
}

ANDROID_TASK_ORDER = [
    "WC4_StartUp",
    "WC4_Conquest1943Cuba",
    "WC4_DailyRoutine",
    "WC4_InvasionAuto",
    "WC4_ScanOwnedGenerals",
    "WC4_ScanEliteForces",
    "WC4_ScanAccountBox",
]

ANDROID_TASK_OVERRIDES: dict[str, dict] = {
    "WC4_StartUp": {
        "default_check": True,
        "description": "$task.startup.desc_android",
        "doc": "$task.startup.desc_android",
    },
    "WC4_Conquest1943Cuba": {
        "default_check": True,
        "repeatable": True,
        "repeat_count": 1,
    },
    "WC4_ScanAccountBox": {
        "default_check": False,
    },
}

ANDROID_WELCOME = (
    "使用说明（红米/澎湃 OS）：\n"
    "1. 先安装并激活 Shizuku（开发者选项开启 USB 调试、无线调试、USB 调试安全设置）。\n"
    "2. 推荐使用【后台模式 720P 虚拟屏】，并同时勾选「启动游戏」与「1943挑战征服-古巴挂机跳过」。\n"
    "3. 前台模式也已兼容 20:9 全面屏，可直接从大厅/征服页/战场内任意位置启动。"
)

# Runtime directories/files in gui/ that must NEVER be shipped in a public release zip.
GUI_EXCLUDE_TOP = {
    "appsettings.json",
    "config",
    "debug",
    "export",
    "exports",
    "logs",
    "agent",
    "resource",
    "interface.json",
    "temp",
}


def _is_account_report(path: Path) -> bool:
    # The exporters may leave backups or atomic-write temp files next to the GUI.
    name = path.name.casefold().lstrip(".").removeprefix("maawc4_")
    return name.startswith(("account_box.", "owned_generals.", "owned_general_details.", "elite_forces."))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_source_interface() -> dict:
    return json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))


def _derive_tasks(
    src_iface: dict,
    *,
    overrides: dict[str, dict],
    order: list[str] | None = None,
    exclude_options: set[str] | None = None,
) -> list[dict]:
    by_entry: dict[str, dict] = {}
    default_order: list[str] = []
    for raw in src_iface.get("task", []):
        entry = raw.get("entry")
        if not entry or entry in DEV_ONLY_ENTRIES:
            continue
        item = dict(raw)
        item.setdefault("default_check", False)
        if exclude_options and "option" in item:
            item["option"] = [opt for opt in item["option"] if opt not in exclude_options]
        if entry in overrides:
            item.update(overrides[entry])
        by_entry[entry] = item
        default_order.append(entry)

    ordered_entries = list(order) if order else default_order
    for entry in default_order:
        if entry not in ordered_entries:
            ordered_entries.append(entry)
    return [by_entry[e] for e in ordered_entries if e in by_entry]


def _derive_groups(tasks: list[dict], src_groups: list[dict]) -> list[dict]:
    used: set[str] = set()
    for task in tasks:
        raw_groups = task.get("group", [])
        if isinstance(raw_groups, str):
            used.add(raw_groups)
        else:
            used.update(raw_groups)
    return [dict(g) for g in src_groups if g.get("name") in used]


def _derive_presets(tasks: list[dict], src_presets: list[dict]) -> list[dict]:
    valid_task_names = {t["name"] for t in tasks if "name" in t}
    derived: list[dict] = []
    for preset in src_presets:
        p_tasks = [
            dict(pt)
            for pt in preset.get("task", [])
            if pt.get("name") in valid_task_names
        ]
        if not p_tasks:
            continue
        item = dict(preset)
        item["task"] = p_tasks
        derived.append(item)
    return derived


def _collect_referenced_options(
    tasks: list[dict],
    src_options: dict,
    *,
    extra_options: list[str] | None = None,
) -> dict:
    needed: set[str] = set()
    queue: list[str] = list(extra_options or [])
    for task in tasks:
        queue.extend(task.get("option", []))
    while queue:
        opt_name = queue.pop(0)
        if opt_name in needed or opt_name not in src_options:
            continue
        needed.add(opt_name)
        opt_def = src_options[opt_name]
        for case in opt_def.get("cases", []):
            queue.extend(case.get("option", []))
    return {k: v for k, v in src_options.items() if k in needed}


def build_pc_interface(version: str, *, include_native_agent: bool = False) -> dict:
    src_iface = _load_source_interface()
    tasks = _derive_tasks(
        src_iface,
        overrides=PC_TASK_OVERRIDES,
        exclude_options=PYTHON_ONLY_OPTIONS,
    )
    global_options = [
        opt for opt in src_iface.get("global_option", []) if opt not in PYTHON_ONLY_OPTIONS
    ]
    groups = _derive_groups(tasks, src_iface.get("group", []))
    presets = _derive_presets(tasks, src_iface.get("preset", []))
    options = _collect_referenced_options(
        tasks, src_iface.get("option", {}), extra_options=global_options
    )
    iface: dict = {
        "interface_version": 2,
        "name": "MaaWC4",
        "label": src_iface.get("label", "$app.label"),
        "version": version,
        "github": src_iface.get("github", "https://github.com/sjcsjccc/MaaWC4"),
        "description": src_iface.get("description", "$app.description"),
        "languages": dict(src_iface.get("languages", {})),
        "controller": [
            {
                "name": "安卓模拟器 (ADB)",
                "label": "$ctrl.pc_adb",
                "type": "Adb",
                "display_short_side": 720,
            }
        ],
        "resource": [
            {
                "name": "谷歌国际服 (中文)",
                "label": "$res.zh_cn",
                "path": ["{PROJECT_DIR}/resource/base"],
            },
            {
                "name": "Global (English)",
                "label": "$res.en_us",
                "path": [
                    "{PROJECT_DIR}/resource/base",
                    "{PROJECT_DIR}/resource/en_us",
                ],
            },
        ],
        "global_option": global_options,
        "group": groups,
        "preset": presets,
        "task": tasks,
        "option": options,
    }
    if include_native_agent:
        iface["agent"] = {
            "child_exec": "{PROJECT_DIR}/wc4export.exe",
            "child_args": [],
        }
    return iface


def build_resource_interface(version: str) -> dict:
    """Build cross-platform resource-only interface.json (compatible with MFAAvalonia / MXU / MaaFwApp)."""
    iface = build_pc_interface(version, include_native_agent=False)
    iface["controller"] = [
        *iface["controller"],
        {
            "name": "PlayCover",
            "label": "$ctrl.playcover",
            "type": "PlayCover",
            "display_short_side": 720,
            "playcover": {
                "uuid": "com.easytech.wc4.ios",
            },
        },
    ]
    return iface


def build_android_interface(version: str) -> dict:
    src_iface = _load_source_interface()
    tasks = _derive_tasks(
        src_iface,
        overrides=ANDROID_TASK_OVERRIDES,
        order=ANDROID_TASK_ORDER,
        exclude_options=PYTHON_ONLY_OPTIONS,
    )
    global_options = [
        opt for opt in src_iface.get("global_option", []) if opt not in PYTHON_ONLY_OPTIONS
    ]
    groups = _derive_groups(tasks, src_iface.get("group", []))
    presets = _derive_presets(tasks, src_iface.get("preset", []))
    options = _collect_referenced_options(
        tasks, src_iface.get("option", {}), extra_options=global_options
    )
    return {
        "interface_version": 2,
        "name": "MaaWC4",
        "label": "$app.label_android",
        "version": version,
        "github": src_iface.get("github", "https://github.com/sjcsjccc/MaaWC4"),
        "description": "$app.description_android",
        "welcome": ANDROID_WELCOME,
        "languages": dict(src_iface.get("languages", {})),
        "controller": [
            {
                "name": "Android",
                "label": "$ctrl.android_adb",
                "type": "Adb",
                "display_short_side": 720,
            }
        ],
        "agent": {
            "child_exec": "libwc4export.so",
            "child_args": [],
        },
        "resource": [
            {
                "name": "谷歌国际服 (中文)",
                "label": "$res.zh_cn",
                "path": ["resource/base"],
            },
            {
                "name": "Global (English)",
                "label": "$res.en_us",
                "path": [
                    "resource/base",
                    "resource/en_us",
                ],
            },
        ],
        "global_option": global_options,
        "group": groups,
        "preset": presets,
        "task": tasks,
        "option": options,
    }


def sync_android_interface(version: str | None = None) -> Path:
    src_iface = _load_source_interface()
    ver = version or src_iface.get("version", DEFAULT_VERSION)
    dst = PROJECT_ROOT / "android" / "pi_assets" / "interface.json"
    dst.write_text(
        json.dumps(build_android_interface(ver), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return dst


def _write_resource_tree(zf: zipfile.ZipFile, prefix: str) -> None:
    res_root = PROJECT_ROOT / "assets" / "resource"
    for sub in sorted(res_root.rglob("*")):
        if not sub.is_file() or sub.is_symlink() or _is_account_report(sub):
            continue
        if sub.name in {"README.md", "OCR_GUIDE.md"}:
            continue
        rel = sub.relative_to(res_root).as_posix()
        arc = f"{prefix}/resource/{rel}" if prefix else f"resource/{rel}"
        zf.write(sub, arc)


def package_resource_zip(version: str, release_dir: Path) -> Path:
    """Package lightweight cross-platform resource-only zip (for fast updates, MXU, macOS/Linux)."""
    zip_path = release_dir / f"MaaWC4-resource-v{version}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        iface_json = (
            json.dumps(build_resource_interface(version), ensure_ascii=False, indent=2) + "\n"
        )
        zf.writestr("interface.json", iface_json.encode("utf-8"))
        _write_resource_tree(zf, "")
        for doc_name in ("LICENSE", "README.md"):
            doc_path = PROJECT_ROOT / doc_name
            if doc_path.exists():
                zf.write(doc_path, doc_name)
    return zip_path


def package_pc_zip(version: str, release_dir: Path) -> Path:
    gui_dir = PROJECT_ROOT / "gui"
    if not (gui_dir / "MFAAvalonia.exe").exists():
        raise FileNotFoundError(f"未找到 MFAAvalonia.exe: {gui_dir}")

    zip_path = release_dir / f"MaaWC4-win-x64-v{version}.zip"
    root_folder = f"MaaWC4-win-x64-v{version}"

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # 1. MFAAvalonia runtime binaries & libs
        for item in sorted(gui_dir.iterdir()):
            if item.name.casefold() in GUI_EXCLUDE_TOP or _is_account_report(item) or item.is_symlink():
                continue
            if item.is_file():
                zf.write(item, f"{root_folder}/{item.name}")
            elif item.is_dir():
                for sub in sorted(item.rglob("*")):
                    if sub.is_file() and not sub.is_symlink() and not _is_account_report(sub):
                        rel = sub.relative_to(gui_dir).as_posix()
                        zf.write(sub, f"{root_folder}/{rel}")

        # 2. Clean standalone interface.json (auto-wires native wc4export.exe when bundled)
        has_native_agent = (gui_dir / "wc4export.exe").is_file()
        iface_json = (
            json.dumps(
                build_pc_interface(version, include_native_agent=has_native_agent),
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        zf.writestr(f"{root_folder}/interface.json", iface_json.encode("utf-8"))

        # 2b. Default template disabling high-frequency LiveView polling on first launch
        # (prevents concurrent ADB screencap SEH crashes & multi-hundred-MB maafw.log growth)
        cfg_template = json.dumps({
            "UI.LiveView.EnableLiveView": False,
            "DownloadSourceIndex": 0,  # GitHub
            "EnableCheckVersion": True,
            "EnableAutoUpdateResource": False,
        }, ensure_ascii=False, indent=2) + "\n"
        zf.writestr(f"{root_folder}/config/config.template.json", cfg_template.encode("utf-8"))

        # 3. MaaWC4 resource bundle (from source of truth: assets/resource)
        _write_resource_tree(zf, root_folder)

        # 4. License & README for GPL/AGPL compliance
        for doc_name in ("LICENSE", "README.md"):
            doc_path = PROJECT_ROOT / doc_name
            if doc_path.exists():
                zf.write(doc_path, f"{root_folder}/{doc_name}")

    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description="打包 MaaWC4 GitHub Release 双端成品与纯资源包")
    parser.add_argument(
        "--version",
        default=None,
        help="发布版本号（不含 v 前缀；默认读取 assets/interface.json）",
    )
    parser.add_argument(
        "--sync-android-interface",
        action="store_true",
        help="仅从 assets/interface.json 重新生成 android/pi_assets/interface.json",
    )
    parser.add_argument(
        "--resource-only",
        action="store_true",
        help="仅打包轻量纯资源包 MaaWC4-resource-v*.zip（无需 MFAAvalonia.exe）",
    )
    args = parser.parse_args()
    version = args.version or _load_source_interface().get("version", DEFAULT_VERSION)

    if args.sync_android_interface:
        dst = sync_android_interface(version)
        print(f"[Android] 已从 assets/interface.json 同步 (v{version}): {dst}")
        return 0

    release_dir = PROJECT_ROOT / "release"
    release_dir.mkdir(parents=True, exist_ok=True)

    artifacts: list[Path] = []
    res_zip = package_resource_zip(version, release_dir)
    artifacts.append(res_zip)
    print(f"[Res]     {res_zip.name} ({res_zip.stat().st_size / (1024 * 1024):.2f} MB)")

    if not args.resource_only:
        pc_zip = package_pc_zip(version, release_dir)
        artifacts.append(pc_zip)
        print(f"[PC]      {pc_zip.name} ({pc_zip.stat().st_size / (1024 * 1024):.2f} MB)")

        apk_src = PROJECT_ROOT / "android" / "MaaFwApp" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
        apk_dst = release_dir / f"MaaWC4-android-arm64-v8a-v{version}.apk"
        if apk_src.exists():
            shutil.copy2(apk_src, apk_dst)
            artifacts.append(apk_dst)
            print(f"[Android] {apk_dst.name} ({apk_dst.stat().st_size / (1024 * 1024):.2f} MB)")
        elif (release_dir / f"MaaWC4-arm64-v8a-v{version}.apk").exists():
            shutil.copy2(release_dir / f"MaaWC4-arm64-v8a-v{version}.apk", apk_dst)
            artifacts.append(apk_dst)
            print(f"[Android] {apk_dst.name} ({apk_dst.stat().st_size / (1024 * 1024):.2f} MB)")

    sums_lines = [f"{sha256_file(p)}  {p.name}" for p in artifacts]
    sums_path = release_dir / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
    print(f"[SHA256]  {sums_path}")
    for line in sums_lines:
        print("  ", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
