"""Package standalone GitHub Release artifacts for MaaWC4 (PC win-x64 zip + Android arm64 APK)."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VERSION = "0.2.11"

# Clean PC release interface.json (zero-Python standalone bundle for end users).
PC_RELEASE_TASKS = [
    {
        "name": "1943挑战征服-古巴挂机跳过",
        "entry": "WC4_Conquest1943Cuba",
        "check": True,
        "repeatable": True,
        "repeat_count": 1,
        "doc": "从大厅/征服界面/战场内任意位置启动，自动选 1943 挑战征服古巴开局，自动清参战与历史事件弹窗、点左下角加速并一直跳过回合直至 VICTORY 结算。",
        "option": [
            "古巴结算后动作",
            "已有征服存档处理",
            "跳过回合节奏",
        ],
    },
    {
        "name": "启动游戏",
        "entry": "WC4_StartUp",
        "check": False,
        "doc": "启动谷歌国际服《世界征服者4》(com.easytech.wc4.android) 并等待进入主界面。",
    },
    {
        "name": "日常收菜",
        "entry": "WC4_DailyRoutine",
        "check": False,
        "doc": "进入统治自动领取奇观奖励、收完 00:00:00 派遣奖励、领商店每日免费精英礼包并一键自动派遣空闲绿色任务，可按开关自动领取每日任务/精英战令、成就及战争与挑战征服通行证奖励。",
        "option": [
            "商店免费每日礼包",
            "领每日任务与精英战令",
            "领成就奖励",
            "领挑战征服通行证",
            "领奖后返回主界面",
        ],
    },
    {
        "name": "自动入侵",
        "entry": "WC4_InvasionAuto",
        "check": False,
        "doc": "自动扫描统治界面的入侵关卡，按兵种部署最高级部队、识别头像自动上对应兵种将领，并开启 AI 自动战斗与加速直至结算，支持战后自动补兵与失败自动重试 1 次。",
        "option": [
            "入侵执行模式",
            "战后自动补兵",
            "入侵失败处理",
            "坦克入侵主将",
            "火炮入侵主将",
            "步兵入侵主将",
            "海军入侵主将",
        ],
    },
    {
        "name": "识别已有将领",
        "entry": "WC4_ScanOwnedGenerals",
        "check": False,
        "doc": "自动进入 HQ 招募列表依次遍历金、银、铜全部 103 位将领，在日志中逐条输出名单并导出 owned_generals.json。",
        "option": [
            "扫描后关闭招募窗口",
        ],
    },
    {
        "name": "识别精英部队",
        "entry": "WC4_ScanEliteForces",
        "check": False,
        "doc": "自动进入 HQ 精英部队界面依次遍历步兵、装甲、火炮、舰船、空军全部 47 种精英部队，识别解锁状态与等级（Lv.1~Lv.12）并导出 elite_forces.json。",
        "option": [
            "扫描精英部队后退出",
        ],
    },
    {
        "name": "账号Box完整导出",
        "entry": "WC4_ScanAccountBox",
        "check": False,
        "doc": "一键完成账号全量盘点：采集指挥官等级、遍历全部 103 位将领与 47 种精英部队等级，合并导出 account_box.json 与 account_box.md 可读清单。",
        "option": [
            "Box扫描后返回主界面",
        ],
    },
]

# Runtime directories/files in gui/ that must NEVER be shipped in a public release zip.
GUI_EXCLUDE_TOP = {
    "appsettings.json",
    "config",
    "debug",
    "logs",
    "agent",
    "resource",
    "interface.json",
    "temp",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_pc_interface(version: str) -> dict:
    src_iface = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))
    return {
        "interface_version": 2,
        "name": "MaaWC4",
        "label": "MaaWC4 - 世界征服者4自动化助手",
        "version": version,
        "github": src_iface.get("github", "https://github.com/sjcsjccc/MaaWC4"),
        "description": src_iface.get("description", ""),
        "controller": [
            {
                "name": "蓝叠 / 安卓模拟器 (ADB)",
                "type": "Adb",
                "display_short_side": 720,
            }
        ],
        "resource": [
            {
                "name": "谷歌国际服 (中文)",
                "path": ["{PROJECT_DIR}/resource/base"],
            },
            {
                "name": "Global (English)",
                "path": [
                    "{PROJECT_DIR}/resource/base",
                    "{PROJECT_DIR}/resource/en_us",
                ],
            },
        ],
        "task": PC_RELEASE_TASKS,
        "option": {
            k: v
            for k, v in src_iface.get("option", {}).items()
            if k
            in {
                "古巴结算后动作",
                "古巴循环次数",
                "已有征服存档处理",
                "跳过回合节奏",
                "商店免费每日礼包",
                "领每日任务与精英战令",
                "领成就奖励",
                "领挑战征服通行证",
                "领奖后返回主界面",
                "入侵执行模式",
                "战后自动补兵",
                "入侵失败处理",
                "坦克入侵主将",
                "火炮入侵主将",
                "步兵入侵主将",
                "海军入侵主将",
                "扫描后关闭招募窗口",
                "扫描精英部队后退出",
                "Box扫描后返回主界面",
            }
        },
    }


def package_pc_zip(version: str, release_dir: Path) -> Path:
    gui_dir = PROJECT_ROOT / "gui"
    if not (gui_dir / "MFAAvalonia.exe").exists():
        raise FileNotFoundError(f"未找到 MFAAvalonia.exe: {gui_dir}")

    zip_path = release_dir / f"MaaWC4-win-x64-v{version}.zip"
    root_folder = f"MaaWC4-win-x64-v{version}"

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # 1. MFAAvalonia runtime binaries & libs
        for item in sorted(gui_dir.iterdir()):
            if item.name in GUI_EXCLUDE_TOP:
                continue
            if item.is_file():
                zf.write(item, f"{root_folder}/{item.name}")
            elif item.is_dir():
                for sub in sorted(item.rglob("*")):
                    if sub.is_file():
                        rel = sub.relative_to(gui_dir).as_posix()
                        zf.write(sub, f"{root_folder}/{rel}")

        # 2. Clean standalone interface.json (no Python dependency required)
        iface_json = json.dumps(build_pc_interface(version), ensure_ascii=False, indent=2) + "\n"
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
        res_root = PROJECT_ROOT / "assets" / "resource"
        for sub in sorted(res_root.rglob("*")):
            if not sub.is_file():
                continue
            if sub.name in {"README.md", "OCR_GUIDE.md"}:
                continue
            rel = sub.relative_to(res_root).as_posix()
            zf.write(sub, f"{root_folder}/resource/{rel}")

        # 4. License & README for GPL/AGPL compliance
        for doc_name in ("LICENSE", "README.md"):
            doc_path = PROJECT_ROOT / doc_name
            if doc_path.exists():
                zf.write(doc_path, f"{root_folder}/{doc_name}")

    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description="打包 MaaWC4 GitHub Release 双端成品")
    parser.add_argument("--version", default=DEFAULT_VERSION, help="发布版本号（不含 v 前缀）")
    args = parser.parse_args()

    release_dir = PROJECT_ROOT / "release"
    release_dir.mkdir(parents=True, exist_ok=True)

    artifacts: list[Path] = []
    pc_zip = package_pc_zip(args.version, release_dir)
    artifacts.append(pc_zip)
    print(f"[PC]      {pc_zip.name} ({pc_zip.stat().st_size / (1024 * 1024):.2f} MB)")

    apk_src = PROJECT_ROOT / "android" / "MaaFwApp" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
    apk_dst = release_dir / f"MaaWC4-android-arm64-v8a-v{args.version}.apk"
    if apk_src.exists():
        shutil.copy2(apk_src, apk_dst)
        artifacts.append(apk_dst)
        print(f"[Android] {apk_dst.name} ({apk_dst.stat().st_size / (1024 * 1024):.2f} MB)")
    elif (release_dir / f"MaaWC4-arm64-v8a-v{args.version}.apk").exists():
        shutil.copy2(release_dir / f"MaaWC4-arm64-v8a-v{args.version}.apk", apk_dst)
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
