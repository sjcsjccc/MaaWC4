# WC4 静态数值对照表 (`agent/data/`)

本目录保存经过清洗、去重并与 MaaWC4 本地识别目录（`roster.json` / `catalog.json`）对齐的《世界征服者4》静态数值对照表，供 `agent/custom/game_data.py` 及后续战术评估/配将规划模块使用。

**不会修改任何识别模板、Pipeline 或既有导出 JSON 结构。**

## 数据来源与许可

- 来源：[JVrylle/WC4-Community-Database](https://github.com/JVrylle/WC4-Community-Database)（`Extracted/wc4_generals.json`、`Extracted/wc4_eliteforce.json`、`Extracted/wc4_skills.json`）
- 开源协议：MIT License
- 更新/重新生成方式：

```powershell
# 在线拉取并重新生成
python tools/sync_wc4_database.py --fetch

# 或使用本地缓存的原始 wc4_*.json 文件
python tools/sync_wc4_database.py --source-dir <dir>
```

## 文件说明

- `generals_stats.json`：126 位去重将领（含 103 位本地目录映射、22 位多阶/神将训练变体、20 位紫将、2 位额外金将与 1 位特殊条目 `emperor`），已移除远端 3 条拼写重复（`Bitrich`/`Henrici`/`Pahlevi`）。
- `elite_forces_stats.json`：精锐部队 1–12 级属性、碎片花费与技能；包含 45 个已匹配单位、2 个本地独有占位（`t90m`/`as90`，`stats_available: false`）、`stinger_drone` 及 4 个 Lv 1–9 特殊单位（`special_unit: true`）。
- `skills_stats.json`：将领技能（含官方中文名 `name_cn`、等级效果与勋章花费）及精锐技能查询表。
