import json
from zipfile import ZipFile

import pytest

from tools import package_release
from tools.update_defaults import ANDROID_SETTINGS, apply_defaults


def test_pc_release_seeds_github_without_shipping_user_settings(tmp_path, monkeypatch):
    repo = package_release.PROJECT_ROOT
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/interface.json").write_bytes((repo / "assets/interface.json").read_bytes())
    gui = tmp_path / "gui"
    (gui / "config").mkdir(parents=True)
    (gui / "config/config.json").write_text('{"DownloadSourceIndex": 1}')
    private_files = [
        "account_box.json", "account_box.md", "owned_generals.json", "elite_forces.json",
        "backup/ACCOUNT_BOX.JSON", "backup/.owned_generals.json.123.tmp",
        "MaaWC4_account_box.md", "MaaWC4_owned_general_details.txt", "export/old-report.json",
    ]
    for name in private_files:
        (gui / name).parent.mkdir(exist_ok=True)
        (gui / name).write_text("private")
    (gui / "libs").mkdir()
    (gui / "libs/runtime.dll").touch()
    (gui / "MFAAvalonia.exe").touch()
    monkeypatch.setattr(package_release, "PROJECT_ROOT", tmp_path)
    with ZipFile(package_release.package_pc_zip("1.2.3", tmp_path)) as package:
        root = "MaaWC4-win-x64-v1.2.3/"
        assert root + "config/config.json" not in package.namelist()
        assert not set(package.namelist()).intersection(root + name for name in private_files)
        assert root + "libs/runtime.dll" in package.namelist()
        assert (gui / "account_box.json").read_text() == "private"
        config = json.loads(package.read(root + "config/config.template.json"))
        assert config["DownloadSourceIndex"] == 0
        assert config["EnableCheckVersion"] is True
        assert config["EnableAutoUpdateResource"] is False
        assert config["UI.LiveView.EnableLiveView"] is False
        interface = json.loads(package.read(root + "interface.json"))
        android = json.loads((repo / "android/pi_assets/interface.json").read_bytes())
        assert interface["github"] == android["github"] == "https://github.com/sjcsjccc/MaaWC4"
        assert interface["version"] == "1.2.3"
        assert "agent" not in interface

    # When wc4export.exe and resource/announcement are present, PC zip ships both and wires native agent.
    (gui / "wc4export.exe").write_bytes(b"MZ-stub")
    ann_dir = tmp_path / "assets" / "resource" / "announcement"
    ann_dir.mkdir(parents=True)
    (ann_dir / "使用说明与避坑指南.md").write_text("# MaaWC4 公告", encoding="utf-8")
    with ZipFile(package_release.package_pc_zip("1.2.4", tmp_path)) as package:
        root = "MaaWC4-win-x64-v1.2.4/"
        assert root + "wc4export.exe" in package.namelist()
        assert root + "resource/announcement/使用说明与避坑指南.md" in package.namelist()
        interface = json.loads(package.read(root + "interface.json"))
        assert interface["agent"] == {
            "child_exec": "{PROJECT_DIR}/wc4export.exe",
            "child_args": [],
        }

    # Resource-only zip must ship root interface.json + resource tree without GUI binaries or private reports.
    i18n_dir = tmp_path / "assets" / "resource" / "i18n"
    i18n_dir.mkdir(parents=True)
    (i18n_dir / "zh_cn.json").write_text('{"app.label": "MaaWC4"}', encoding="utf-8")
    (i18n_dir / "en_us.json").write_text('{"app.label": "MaaWC4"}', encoding="utf-8")
    with ZipFile(package_release.package_resource_zip("1.2.4", tmp_path)) as res_pkg:
        names = set(res_pkg.namelist())
        assert "interface.json" in names
        assert "resource/announcement/使用说明与避坑指南.md" in names
        assert "resource/i18n/zh_cn.json" in names
        assert "resource/i18n/en_us.json" in names
        assert not any(n.endswith(".exe") or n.endswith(".dll") for n in names)
        res_iface = json.loads(res_pkg.read("interface.json"))
        assert res_iface["version"] == "1.2.4"
        assert res_iface["languages"]["en_us"] == "resource/i18n/en_us.json"
        assert "全局切页节奏" in res_iface["global_option"]
        assert "agent" not in res_iface


def test_windows_preserves_preference_lookup_on_start_and_profile_switch(tmp_path):
    paths = [
        tmp_path / "MFAAvalonia/ViewModels/UsersControls/Settings/VersionUpdateSettingsUserControlModel.cs",
        tmp_path / "MFAAvalonia/Helper/Instances.cs",
    ]
    for path in paths:
        path.parent.mkdir(parents=True)
        path.write_text("ConfigurationManager.Current.GetValue(ConfigurationKeys.DownloadSourceIndex, 1);")
    apply_defaults("windows", tmp_path)
    apply_defaults("windows", tmp_path)
    for path in paths:
        assert path.read_text() == "ConfigurationManager.Current.GetValue(ConfigurationKeys.DownloadSourceIndex, 0);"


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_android_changes_only_defaults_and_rejects_upstream_drift(tmp_path, newline):
    settings = tmp_path / ANDROID_SETTINGS
    settings.mkdir(parents=True)
    schema = settings / "AppSettings.kt"
    manager = settings / "AppSettingsManager.kt"
    original = b'@PrefKey(default = "MIRRORCHYAN")' + newline + b'    val updateSource: String = "MIRRORCHYAN",'
    schema.write_bytes(original)
    manager.write_text("unexpected source")
    with pytest.raises(ValueError):
        apply_defaults("android", tmp_path)
    assert schema.read_bytes() == original
    manager.write_text("runCatching { UpdateSource.valueOf(raw) }.getOrDefault(UpdateSource.MIRRORCHYAN)")
    apply_defaults("android", tmp_path)
    apply_defaults("android", tmp_path)
    assert schema.read_bytes() == original.replace(b"MIRRORCHYAN", b"GITHUB")
    assert manager.read_text() == "runCatching { UpdateSource.valueOf(raw) }.getOrDefault(UpdateSource.GITHUB)"
