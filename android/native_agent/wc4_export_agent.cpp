// Ultra-lightweight native MaaFramework AgentServer for MaaWC4 on Android.
//
// Runs inside MaaFwApp via `agent.runtimes[].location: nativeLibs` (`libwc4export.so`)
// under the privileged Shizuku shell UID, so it can read `../log/maafw.log` and write
// structured JSON + Markdown reports directly to `/sdcard/Download/` with zero Python
// bundle and zero Boost.Process dependency (falls back to `../export/` if Download fails).
//
// Registered custom actions:
//   - WC4_ExportOwnedGenerals   -> MaaWC4_owned_generals.json
//   - WC4_ExportGeneralDetails  -> MaaWC4_owned_generals.json (merged with actual stars & skills)
//   - WC4_ExportEliteForces     -> MaaWC4_elite_forces.json
//   - WC4_ExportAccountBox      -> MaaWC4_account_box.json & MaaWC4_account_box.md

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

#ifndef WC4_EXPORT_CLI_TEST
extern "C" {
typedef uint8_t MaaBool;
typedef int64_t MaaTaskId;
typedef int64_t MaaRecoId;
typedef struct MaaContext MaaContext;
typedef struct MaaRect {
    int32_t x;
    int32_t y;
    int32_t width;
    int32_t height;
} MaaRect;

typedef MaaBool (*MaaCustomActionCallback)(
    MaaContext* context,
    MaaTaskId task_id,
    const char* node_name,
    const char* custom_action_name,
    const char* custom_action_param,
    MaaRecoId reco_id,
    const MaaRect* box,
    void* trans_arg);

MaaBool MaaAgentServerRegisterCustomAction(
    const char* name,
    MaaCustomActionCallback action,
    void* trans_arg);
MaaBool MaaAgentServerStartUp(const char* identifier);
void MaaAgentServerJoin(void);
void MaaAgentServerShutDown(void);
}
#endif

namespace {

constexpr int kTotalGenerals = 103;
constexpr int kTotalElite = 47;
const std::array<const char*, 6> kStarBranches = {
    "infantry", "armor", "artillery", "navy", "air", "marching"};
const std::array<const char*, 5> kRoles = {
    "tank", "artillery", "infantry", "navy", "air"};
const std::array<const char*, 3> kTiers = {"gold", "silver", "bronze"};
const std::array<const char*, 5> kEliteCats = {
    "infantry", "armor", "artillery", "navy", "air"};

bool starts_with(const std::string& s, const std::string& prefix) {
    return s.size() >= prefix.size() && s.compare(0, prefix.size(), prefix) == 0;
}

bool file_exists(const std::string& path) {
    struct stat st {};
    return stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode);
}

void ensure_dir(const std::string& path) {
    if (path.empty()) return;
    std::string cur;
    cur.reserve(path.size());
    for (size_t i = 0; i < path.size(); ++i) {
        char c = path[i];
        cur.push_back(c);
        if (c == '/' && i > 0) {
            mkdir(cur.c_str(), 0755);
        }
    }
    mkdir(cur.c_str(), 0755);
}

std::string now_iso() {
    std::time_t t = std::time(nullptr);
    struct tm tm_buf {};
    localtime_r(&t, &tm_buf);
    char base[32];
    std::strftime(base, sizeof(base), "%Y-%m-%dT%H:%M:%S", &tm_buf);
    char tz[16];
    std::strftime(tz, sizeof(tz), "%z", &tm_buf);
    std::string tz_str(tz);
    if (tz_str.size() == 5 && (tz_str[0] == '+' || tz_str[0] == '-')) {
        return std::string(base) + tz_str.substr(0, 3) + ":" + tz_str.substr(3, 2);
    }
    return std::string(base);
}

std::string json_escape(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 4);
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char hex[8];
                    std::snprintf(hex, sizeof(hex), "\\u%04x", c);
                    out += hex;
                } else {
                    out.push_back(static_cast<char>(c));
                }
        }
    }
    return out;
}

// Extract string value for `"key": "value"` or `"key":"value"` from a JSON object snippet.
std::string extract_json_str(const std::string& src, const std::string& key) {
    const std::string token = "\"" + key + "\"";
    size_t pos = src.find(token);
    if (pos == std::string::npos) return "";
    pos = src.find(':', pos + token.size());
    if (pos == std::string::npos) return "";
    ++pos;
    while (pos < src.size() && std::isspace(static_cast<unsigned char>(src[pos]))) ++pos;
    if (pos >= src.size() || src[pos] != '"') return "";
    ++pos;
    std::string val;
    while (pos < src.size() && src[pos] != '"') {
        if (src[pos] == '\\' && pos + 1 < src.size()) {
            char next = src[pos + 1];
            if (next == '"' || next == '\\' || next == '/') {
                val.push_back(next);
            } else if (next == 'n') {
                val.push_back('\n');
            } else if (next == 't') {
                val.push_back('\t');
            } else {
                val.push_back(next);
            }
            pos += 2;
        } else {
            val.push_back(src[pos]);
            ++pos;
        }
    }
    return val;
}

std::vector<std::string> split_json_objects(const std::string& path) {
    std::vector<std::string> objs;
    std::ifstream ifs(path);
    if (!ifs) return objs;
    std::ostringstream ss;
    ss << ifs.rdbuf();
    const std::string text = ss.str();

    int depth = 0;
    bool in_str = false;
    bool esc = false;
    size_t start = 0;
    for (size_t i = 0; i < text.size(); ++i) {
        char c = text[i];
        if (in_str) {
            if (esc) {
                esc = false;
            } else if (c == '\\') {
                esc = true;
            } else if (c == '"') {
                in_str = false;
            }
            continue;
        }
        if (c == '"') {
            in_str = true;
        } else if (c == '{') {
            if (depth == 0) start = i;
            ++depth;
        } else if (c == '}') {
            if (depth > 0) {
                --depth;
                if (depth == 0) objs.push_back(text.substr(start, i - start + 1));
            }
        }
    }
    return objs;
}

struct GeneralMeta {
    std::string id;
    std::string name;
    std::string tier;
    std::string role;
    std::string tpl;
};

struct EliteMeta {
    std::string id;
    std::string name;
    std::string category;
    std::string category_cn;
    std::string tpl;
};

struct SkillMeta {
    std::string id;
    std::string title_en;
    std::string name_cn;
};

std::string resolve_resource_path(const std::string& rel) {
    const std::array<std::string, 3> prefixes = {
        "resource/base/",
        "/sdcard/Android/data/com.aliothmoon.maafw.wc4/files/pi/resource/base/",
        "assets/resource/base/",
    };
    for (const auto& p : prefixes) {
        if (file_exists(p + rel)) return p + rel;
    }
    return "";
}

#ifndef WC4_EXPORT_CLI_TEST
std::string resolve_log_path() {
    const std::array<std::string, 4> candidates = {
        "../log/maafw.log",
        "/sdcard/Android/data/com.aliothmoon.maafw.wc4/files/log/maafw.log",
        "debug/maafw.log",
        "debug/debug/maafw.log",
    };
    for (const auto& p : candidates) {
        if (file_exists(p)) return p;
    }
    return "";
}
#endif

std::vector<GeneralMeta> load_roster() {
    std::vector<GeneralMeta> out;
    const std::string p = resolve_resource_path("image/generals/roster.json");
    if (p.empty()) return out;
    for (const auto& obj : split_json_objects(p)) {
        std::string id = extract_json_str(obj, "id");
        if (id.empty()) continue;
        GeneralMeta m;
        m.id = id;
        m.name = extract_json_str(obj, "name");
        if (m.name.empty()) m.name = id;
        m.tier = extract_json_str(obj, "tier");
        m.role = extract_json_str(obj, "default_role");
        m.tpl = extract_json_str(obj, "template");
        if (m.tpl.empty()) m.tpl = "generals/" + id + ".png";
        out.push_back(std::move(m));
    }
    return out;
}

std::vector<EliteMeta> load_elite_catalog() {
    std::vector<EliteMeta> out;
    const std::string p = resolve_resource_path("image/elite/catalog.json");
    if (p.empty()) return out;
    for (const auto& obj : split_json_objects(p)) {
        std::string id = extract_json_str(obj, "id");
        if (id.empty()) continue;
        EliteMeta m;
        m.id = id;
        m.name = extract_json_str(obj, "name");
        if (m.name.empty()) m.name = id;
        m.category = extract_json_str(obj, "category");
        m.category_cn = extract_json_str(obj, "category_cn");
        m.tpl = extract_json_str(obj, "template");
        out.push_back(std::move(m));
    }
    return out;
}

std::map<std::string, SkillMeta> load_skills_meta() {
    std::map<std::string, SkillMeta> out;
    const std::string p = resolve_resource_path("image/hq/skills/catalog.json");
    if (p.empty()) return out;
    for (const auto& obj : split_json_objects(p)) {
        std::string id = extract_json_str(obj, "id");
        if (id.empty()) continue;
        SkillMeta m;
        m.id = id;
        m.title_en = extract_json_str(obj, "title_en");
        m.name_cn = extract_json_str(obj, "name_cn");
        if (m.name_cn.empty()) m.name_cn = id;
        out[id] = std::move(m);
    }
    return out;
}

struct SkillSlot {
    bool present = false;
    std::string id;
    int level = 0;  // 0 = unknown
    bool is_custom = false;
    bool medal_boosted = false;
    bool upgradeable = false;
};

struct GeneralDetail {
    std::string id;
    std::map<std::string, int> stars;
    std::array<SkillSlot, 5> slots;
};

struct ParsedRun {
    std::string start_marker = "FULL_LOG";
    int hq_level = 0;  // 0 = unknown
    std::set<std::string> owned_ids;
    std::map<std::string, int> elite_levels;  // -1 = Unknown, >=1 = level
    std::map<std::string, GeneralDetail> details_by_id;
};

bool is_excluded_gen_id(const std::string& gid) {
    static const std::array<const char*, 7> excluded = {
        "EnterHQ", "OpenRecruit", "AnchorRecruit", "Finish",
        "CloseRecruit", "Export", "Details"};
    for (const char* p : excluded) {
        if (starts_with(gid, p)) return true;
    }
    return false;
}

bool is_valid_id_chars(const std::string& s) {
    if (s.empty()) return false;
    for (unsigned char c : s) {
        if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
    }
    return true;
}

void flush_detail(
    GeneralDetail& cur,
    std::map<std::string, GeneralDetail>& details_by_id) {
    if (cur.id.empty()) return;
    details_by_id[cur.id] = cur;
    cur = GeneralDetail{};
}

// Fast single-pass streaming marker search + scoped parse (handles 100MB+ logs in ~100ms).
enum class ParseMode {
    kLatestAny,       // Box run unless a standalone run started after WC4_ScanBoxFinish
    kOwnedGenerals,   // Latest WC4_ScanGenAnchorRecruit (fallback: WC4_ScanBoxStartMarker)
    kGeneralDetails,  // Latest Generals+Details run, or standalone WC4_GD_Entry after prior export
    kEliteForces,     // Latest WC4_ScanEliteAnchor (fallback: WC4_ScanBoxStartMarker)
};

ParsedRun parse_log(
    const std::string& log_path,
    ParseMode mode = ParseMode::kLatestAny) {
    ParsedRun res;
    std::ifstream ifs(log_path, std::ios::binary);
    if (!ifs) return res;

    static const std::array<const char*, 9> kTracked = {
        "WC4_ScanBoxStartMarker",
        "WC4_ScanBoxFinish",
        "WC4_ScanGenAnchorRecruit",
        "WC4_GD_Entry",
        "WC4_GD_ExportJson",
        "WC4_GD_ExportSkipped",
        "WC4_ScanEliteAnchor",
        "WC4_ScanEliteExportJson",
        "WC4_ScanEliteExit",
    };
    std::map<std::string, std::streamoff> last_pos;
    for (const char* mk : kTracked) last_pos[mk] = -1;

    std::string line;
    line.reserve(2048);
    while (true) {
        std::streamoff pos = ifs.tellg();
        if (!std::getline(ifs, line)) break;
        if (line.find("PipelineTask node done") == std::string::npos) continue;
        if (line.find("CommandAction") != std::string::npos) continue;
        for (const char* mk : kTracked) {
            const std::string needle = std::string("\"name\":\"") + mk + "\"";
            if (line.find(needle) != std::string::npos) {
                last_pos[mk] = pos;
            }
        }
    }

    const std::streamoff box_start = last_pos["WC4_ScanBoxStartMarker"];
    const std::streamoff box_end = last_pos["WC4_ScanBoxFinish"];
    const std::streamoff gen_start = last_pos["WC4_ScanGenAnchorRecruit"];
    const std::streamoff gd_start = last_pos["WC4_GD_Entry"];
    const std::streamoff gd_end = std::max(last_pos["WC4_GD_ExportJson"], last_pos["WC4_GD_ExportSkipped"]);
    const std::streamoff elite_start = last_pos["WC4_ScanEliteAnchor"];
    const std::streamoff elite_end = std::max(last_pos["WC4_ScanEliteExportJson"], last_pos["WC4_ScanEliteExit"]);

    std::streamoff start_off = 0;
    auto pick_marker = [&](std::streamoff off, const char* name) {
        start_off = off;
        res.start_marker = name;
    };

    if (mode == ParseMode::kOwnedGenerals) {
        if (gen_start >= 0) {
            pick_marker(gen_start, "WC4_ScanGenAnchorRecruit");
        } else if (box_start >= 0) {
            pick_marker(box_start, "WC4_ScanBoxStartMarker");
        }
    } else if (mode == ParseMode::kEliteForces) {
        if (elite_start >= 0) {
            pick_marker(elite_start, "WC4_ScanEliteAnchor");
        } else if (box_start >= 0) {
            pick_marker(box_start, "WC4_ScanBoxStartMarker");
        }
    } else if (mode == ParseMode::kGeneralDetails) {
        if (gd_start >= 0 && gen_start >= 0) {
            // If a standalone WC4_GD_Entry happened after a completed Box/Generals export,
            // don't rewind into the earlier Recruit list.
            if ((gd_end >= gen_start && gd_start > gd_end) ||
                (box_end >= gen_start && gd_start > box_end)) {
                pick_marker(gd_start, "WC4_GD_Entry");
            } else {
                pick_marker(gen_start, "WC4_ScanGenAnchorRecruit");
            }
        } else if (gen_start >= 0) {
            pick_marker(gen_start, "WC4_ScanGenAnchorRecruit");
        } else if (gd_start >= 0) {
            pick_marker(gd_start, "WC4_GD_Entry");
        } else if (box_start >= 0) {
            pick_marker(box_start, "WC4_ScanBoxStartMarker");
        }
    } else {
        std::streamoff min_after = 0;
        bool decided = false;
        if (box_start >= 0) {
            const std::streamoff latest_other = std::max(gen_start, std::max(gd_start, elite_start));
            if (box_end < box_start || latest_other <= box_end) {
                pick_marker(box_start, "WC4_ScanBoxStartMarker");
                decided = true;
            } else {
                min_after = box_end + 1;
            }
        }
        if (!decided) {
            const bool has_gen = (gen_start >= min_after);
            const bool has_gd = (gd_start >= min_after);
            const bool has_elite = (elite_start >= min_after);
            if (has_gen && (!has_elite || gen_start > elite_start)) {
                if (has_gd && gd_end >= gen_start && gd_start > gd_end) {
                    pick_marker(gd_start, "WC4_GD_Entry");
                } else {
                    pick_marker(gen_start, "WC4_ScanGenAnchorRecruit");
                }
            } else if (has_elite) {
                if (has_gd && elite_end >= elite_start && gd_start > elite_end) {
                    pick_marker(gd_start, "WC4_GD_Entry");
                } else {
                    pick_marker(elite_start, "WC4_ScanEliteAnchor");
                }
            } else if (has_gd) {
                pick_marker(gd_start, "WC4_GD_Entry");
            }
        }
    }

    ifs.clear();
    ifs.seekg(start_off);

    int d1 = -1;
    int d2 = -1;
    GeneralDetail cur_gd;
    bool in_gd = false;

    while (std::getline(ifs, line)) {
        if (line.find("PipelineTask node done") == std::string::npos) continue;
        if (line.find("CommandAction") != std::string::npos) continue;
        const std::string node = extract_json_str(line, "name");
        if (node.empty()) continue;

        if (d1 < 0 && starts_with(node, "WC4_ScanBoxHqD1_") && node.size() == 17 &&
            node[16] >= '1' && node[16] <= '9') {
            d1 = node[16] - '0';
            continue;
        }
        if (d1 >= 0 && d2 < 0 && starts_with(node, "WC4_ScanBoxHqD2_") && node.size() == 17 &&
            node[16] >= '0' && node[16] <= '9') {
            d2 = node[16] - '0';
            continue;
        }

        if (starts_with(node, "WC4_ScanGen_")) {
            std::string gid = node.substr(12);
            if (!is_excluded_gen_id(gid) && is_valid_id_chars(gid)) {
                res.owned_ids.insert(gid);
            }
            continue;
        }

        if (starts_with(node, "WC4_ScanElite_")) {
            std::string rest = node.substr(14);
            size_t lv_pos = rest.rfind("_Lv");
            if (lv_pos != std::string::npos) {
                std::string uid = rest.substr(0, lv_pos);
                std::string lv_str = rest.substr(lv_pos + 3);
                if (is_valid_id_chars(uid)) {
                    int lv_val = -2;
                    if (lv_str == "Unknown") {
                        lv_val = -1;
                    } else if (!lv_str.empty() &&
                               std::all_of(lv_str.begin(), lv_str.end(),
                                           [](unsigned char c) { return std::isdigit(c); })) {
                        lv_val = std::stoi(lv_str);
                    }
                    if (lv_val >= -1) {
                        auto it = res.elite_levels.find(uid);
                        if (it == res.elite_levels.end() || lv_val > it->second) {
                            res.elite_levels[uid] = lv_val;
                        }
                    }
                }
            }
            continue;
        }

        if (node == "WC4_GD_Start") {
            if (in_gd) flush_detail(cur_gd, res.details_by_id);
            cur_gd = GeneralDetail{};
            for (const char* br : kStarBranches) cur_gd.stars[br] = 0;
            in_gd = true;
            continue;
        }
        if (node == "WC4_GD_Done") {
            if (in_gd) flush_detail(cur_gd, res.details_by_id);
            in_gd = false;
            continue;
        }
        if (!in_gd) continue;

        if (starts_with(node, "WC4_GD_FaceT") && node.size() > 14 &&
            node[12] >= '1' && node[12] <= '3' && node[13] == '_') {
            cur_gd.id = node.substr(14);
            continue;
        }
        if (starts_with(node, "WC4_GD_Face_")) {
            cur_gd.id = node.substr(12);
            continue;
        }
        if (starts_with(node, "WC4_GD_Star_")) {
            std::string rest = node.substr(12);
            size_t us = rest.rfind('_');
            if (us != std::string::npos && us + 2 == rest.size() &&
                rest[us + 1] >= '1' && rest[us + 1] <= '6') {
                std::string br = rest.substr(0, us);
                int star_num = rest[us + 1] - '0';
                if (cur_gd.stars.count(br) && star_num > cur_gd.stars[br]) {
                    cur_gd.stars[br] = star_num;
                }
            }
            continue;
        }
        if (starts_with(node, "WC4_GD_S") && node.size() > 10 &&
            node[8] >= '1' && node[8] <= '5' && node[9] == '_') {
            int s_idx = (node[8] - '1');
            std::string tag = node.substr(10);
            SkillSlot& slot = cur_gd.slots[s_idx];
            if (tag == "Present") {
                slot.present = true;
            } else if (tag == "Custom") {
                slot.is_custom = true;
            } else if (tag == "Boost") {
                slot.medal_boosted = true;
            } else if (tag == "Upg") {
                slot.upgradeable = true;
            } else if (starts_with(tag, "Lv_") && tag.size() == 4 &&
                       tag[3] >= '1' && tag[3] <= '5') {
                slot.level = tag[3] - '0';
            } else if (starts_with(tag, "SkR_") || starts_with(tag, "SkB_")) {
                slot.id = tag.substr(4);
            }
        }
    }

    if (in_gd) flush_detail(cur_gd, res.details_by_id);
    if (d1 >= 0) {
        res.hq_level = (d2 >= 0) ? (d1 * 10 + d2) : d1;
    }
    return res;
}

std::string write_output_file(
    const std::string& filename,
    const std::string& content,
    const std::string& override_dir = "") {
    std::vector<std::string> dirs;
    if (!override_dir.empty()) {
        dirs.push_back(override_dir);
    } else {
        dirs.push_back("/sdcard/Download");
        dirs.push_back("../export");
    }
    const long pid = static_cast<long>(getpid());
    for (const auto& dir : dirs) {
        ensure_dir(dir);
        const std::string full = dir + "/" + filename;
        const std::string tmp = full + "." + std::to_string(pid) + ".tmp";
        std::ofstream ofs(tmp, std::ios::binary | std::ios::trunc);
        if (ofs) {
            ofs.write(content.data(), static_cast<std::streamsize>(content.size()));
            ofs.flush();
            const bool ok = ofs.good();
            ofs.close();
            if (ok && std::rename(tmp.c_str(), full.c_str()) == 0) {
                return full;
            }
            std::remove(tmp.c_str());
        }
    }
    return "";
}

// Recover existing owned general IDs from a previously exported MaaWC4_owned_generals.json
// when a standalone details scan runs without a preceding Recruit-tab scan.
void merge_existing_owned_ids(
    std::set<std::string>& owned_ids,
    const std::vector<GeneralMeta>& roster,
    const std::string& override_dir = "") {
    std::set<std::string> valid_roster_ids;
    for (const auto& g : roster) valid_roster_ids.insert(g.id);

    std::vector<std::string> candidates;
    if (!override_dir.empty()) {
        candidates.push_back(override_dir + "/MaaWC4_owned_generals.json");
    } else {
        candidates.push_back("/sdcard/Download/MaaWC4_owned_generals.json");
        candidates.push_back("../export/MaaWC4_owned_generals.json");
    }
    for (const auto& path : candidates) {
        if (!file_exists(path)) continue;
        std::ifstream ifs(path);
        if (!ifs) continue;
        std::ostringstream ss;
        ss << ifs.rdbuf();
        const std::string text = ss.str();
        const size_t gen_pos = text.find("\"generals\"");
        if (gen_pos == std::string::npos) continue;
        const size_t arr_start = text.find('[', gen_pos);
        if (arr_start == std::string::npos) continue;
        // Scan object entries inside the `"generals"` array only (depth 1 objects inside `[...]`).
        int arr_depth = 0;
        int obj_depth = 0;
        bool in_str = false;
        bool esc = false;
        size_t obj_start = 0;
        for (size_t i = arr_start; i < text.size(); ++i) {
            char c = text[i];
            if (in_str) {
                if (esc) {
                    esc = false;
                } else if (c == '\\') {
                    esc = true;
                } else if (c == '"') {
                    in_str = false;
                }
                continue;
            }
            if (c == '"') {
                in_str = true;
            } else if (c == '[') {
                ++arr_depth;
            } else if (c == ']') {
                --arr_depth;
                if (arr_depth == 0) break;
            } else if (c == '{' && arr_depth == 1) {
                if (obj_depth == 0) obj_start = i;
                ++obj_depth;
            } else if (c == '}' && arr_depth == 1 && obj_depth > 0) {
                --obj_depth;
                if (obj_depth == 0) {
                    std::string gid = extract_json_str(text.substr(obj_start, i - obj_start + 1), "id");
                    if (!gid.empty() &&
                        (valid_roster_ids.empty() || valid_roster_ids.count(gid))) {
                        owned_ids.insert(gid);
                    }
                }
            }
        }
        return;
    }
}

std::string tier_cn(const std::string& t) {
    if (t == "gold") return "金将";
    if (t == "silver") return "银将";
    if (t == "bronze") return "铜将";
    return t;
}

std::string role_cn(const std::string& r) {
    if (r == "tank") return "坦克";
    if (r == "artillery") return "火炮";
    if (r == "infantry") return "步兵";
    if (r == "navy") return "海军";
    if (r == "air") return "空军";
    return r;
}

std::string elite_cat_cn(const std::string& c) {
    if (c == "infantry") return "步兵";
    if (c == "armor") return "装甲";
    if (c == "artillery") return "火炮";
    if (c == "navy") return "舰船";
    if (c == "air") return "空军";
    return c;
}

void write_skills_json(
    std::ostringstream& ss,
    const GeneralDetail& det,
    const std::map<std::string, SkillMeta>& skills_meta,
    const std::string& indent) {
    ss << "[\n";
    bool first = true;
    for (int s = 0; s < 5; ++s) {
        const SkillSlot& sl = det.slots[s];
        if (!sl.present) continue;
        if (!first) ss << ",\n";
        first = false;
        auto it = skills_meta.find(sl.id);
        std::string title_en = (it != skills_meta.end()) ? it->second.title_en : "";
        std::string name_cn = (it != skills_meta.end()) ? it->second.name_cn : "未知技能";
        ss << indent << "  {";
        ss << "\"slot\": " << (s + 1) << ", ";
        if (sl.id.empty()) {
            ss << "\"id\": null, ";
        } else {
            ss << "\"id\": \"" << json_escape(sl.id) << "\", ";
        }
        if (title_en.empty()) {
            ss << "\"title_en\": null, ";
        } else {
            ss << "\"title_en\": \"" << json_escape(title_en) << "\", ";
        }
        ss << "\"name_cn\": \"" << json_escape(name_cn) << "\", ";
        if (sl.level > 0) {
            ss << "\"level\": " << sl.level << ", ";
        } else {
            ss << "\"level\": null, ";
        }
        ss << "\"is_customizable\": " << (sl.is_custom ? "true" : "false") << ", ";
        ss << "\"medal_boosted\": " << (sl.medal_boosted ? "true" : "false") << ", ";
        ss << "\"upgradeable\": " << (sl.upgradeable ? "true" : "false");
        ss << "}";
    }
    ss << "\n" << indent << "]";
}

void write_stars_json(std::ostringstream& ss, const GeneralDetail& det) {
    ss << "{";
    for (size_t i = 0; i < kStarBranches.size(); ++i) {
        if (i > 0) ss << ", ";
        const std::string br = kStarBranches[i];
        auto it = det.stars.find(br);
        int val = (it != det.stars.end()) ? it->second : 0;
        ss << "\"" << br << "\": {\"current\": " << val << "}";
    }
    ss << "}";
}

void write_string_array(std::ostringstream& ss, const std::vector<std::string>& items) {
    ss << "[";
    for (size_t i = 0; i < items.size(); ++i) {
        if (i > 0) ss << ", ";
        ss << "\"" << json_escape(items[i]) << "\"";
    }
    ss << "]";
}

void collect_owned_generals(
    const ParsedRun& run,
    const std::vector<GeneralMeta>& roster,
    std::vector<GeneralMeta>& fallback_storage,
    std::vector<const GeneralMeta*>& out_owned,
    std::map<std::string, std::vector<std::string>>& out_by_tier,
    std::map<std::string, std::vector<std::string>>& out_by_role,
    bool& used_fallback) {
    used_fallback = false;
    fallback_storage.clear();
    out_owned.clear();
    if (!roster.empty()) {
        for (const auto& g : roster) {
            if (run.owned_ids.count(g.id)) {
                out_owned.push_back(&g);
                if (!g.tier.empty()) out_by_tier[g.tier].push_back(g.name);
                if (!g.role.empty()) out_by_role[g.role].push_back(g.name);
            }
        }
        return;
    }
    if (run.owned_ids.empty()) return;
    used_fallback = true;
    fallback_storage.reserve(run.owned_ids.size());
    for (const auto& gid : run.owned_ids) {
        GeneralMeta m;
        m.id = gid;
        m.name = gid;
        m.tpl = "generals/" + gid + ".png";
        fallback_storage.push_back(std::move(m));
    }
    for (const auto& g : fallback_storage) {
        out_owned.push_back(&g);
    }
}

void collect_elite_units(
    const ParsedRun& run,
    const std::vector<EliteMeta>& catalog,
    std::vector<EliteMeta>& fallback_storage,
    std::vector<const EliteMeta*>& out_unlocked,
    std::map<std::string, std::vector<const EliteMeta*>>& out_by_cat,
    bool& used_fallback) {
    used_fallback = false;
    fallback_storage.clear();
    out_unlocked.clear();
    if (!catalog.empty()) {
        for (const auto& u : catalog) {
            if (run.elite_levels.count(u.id)) {
                out_unlocked.push_back(&u);
                if (!u.category.empty()) out_by_cat[u.category].push_back(&u);
            }
        }
        return;
    }
    if (run.elite_levels.empty()) return;
    used_fallback = true;
    fallback_storage.reserve(run.elite_levels.size());
    for (const auto& kv : run.elite_levels) {
        EliteMeta m;
        m.id = kv.first;
        m.name = kv.first;
        fallback_storage.push_back(std::move(m));
    }
    for (const auto& u : fallback_storage) {
        out_unlocked.push_back(&u);
    }
}

std::string build_owned_generals_json(
    const ParsedRun& run,
    const std::vector<GeneralMeta>& roster,
    const std::map<std::string, SkillMeta>& skills_meta) {
    std::map<std::string, std::vector<std::string>> by_tier;
    std::map<std::string, std::vector<std::string>> by_role;
    std::vector<GeneralMeta> fallback_generals;
    std::vector<const GeneralMeta*> owned;
    bool roster_fallback = false;
    collect_owned_generals(run, roster, fallback_generals, owned, by_tier, by_role, roster_fallback);

    int det_count = 0;
    for (const auto* g : owned) {
        if (run.details_by_id.count(g->id)) ++det_count;
    }

    const size_t total_generals = roster.empty() ? static_cast<size_t>(kTotalGenerals) : roster.size();
    const std::string ts = now_iso();
    std::ostringstream ss;
    ss << "{\n";
    ss << "  \"scanned_at\": \"" << ts << "\",\n";
    ss << "  \"total_catalog\": " << total_generals << ",\n";
    ss << "  \"owned_count\": " << owned.size() << ",\n";
    if (roster_fallback) {
        ss << "  \"roster_missing_fallback\": true,\n";
    }
    if (det_count > 0) {
        ss << "  \"actual_details_scanned_at\": \"" << ts << "\",\n";
        ss << "  \"actual_details_count\": " << det_count << ",\n";
    }
    ss << "  \"by_tier\": {\n";
    for (size_t i = 0; i < kTiers.size(); ++i) {
        if (i > 0) ss << ",\n";
        ss << "    \"" << kTiers[i] << "\": ";
        write_string_array(ss, by_tier[kTiers[i]]);
    }
    ss << "\n  },\n";
    ss << "  \"by_role\": {\n";
    for (size_t i = 0; i < kRoles.size(); ++i) {
        if (i > 0) ss << ",\n";
        ss << "    \"" << kRoles[i] << "\": ";
        write_string_array(ss, by_role[kRoles[i]]);
    }
    ss << "\n  },\n";
    ss << "  \"generals\": [\n";
    for (size_t i = 0; i < owned.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto* g = owned[i];
        ss << "    {\n";
        ss << "      \"id\": \"" << json_escape(g->id) << "\",\n";
        ss << "      \"name\": \"" << json_escape(g->name) << "\",\n";
        ss << "      \"tier\": \"" << json_escape(g->tier) << "\",\n";
        ss << "      \"default_role\": \"" << json_escape(g->role) << "\",\n";
        ss << "      \"template\": \"" << json_escape(g->tpl) << "\"";
        auto dit = run.details_by_id.find(g->id);
        if (dit != run.details_by_id.end()) {
            ss << ",\n      \"actual_stars\": ";
            write_stars_json(ss, dit->second);
            ss << ",\n      \"actual_skills\": ";
            write_skills_json(ss, dit->second, skills_meta, "      ");
        }
        ss << "\n    }";
    }
    ss << "\n  ]\n}\n";
    return ss.str();
}

std::string build_elite_forces_json(
    const ParsedRun& run,
    const std::vector<EliteMeta>& catalog) {
    std::map<std::string, std::vector<const EliteMeta*>> by_cat;
    std::vector<EliteMeta> fallback_elite;
    std::vector<const EliteMeta*> unlocked;
    bool catalog_fallback = false;
    collect_elite_units(run, catalog, fallback_elite, unlocked, by_cat, catalog_fallback);
    const std::vector<EliteMeta>& units_src = catalog.empty() ? fallback_elite : catalog;
    const int total_elite = catalog.empty() ? kTotalElite : static_cast<int>(catalog.size());
    const int unlocked_cnt = static_cast<int>(unlocked.size());
    const int locked_cnt = std::max(0, total_elite - unlocked_cnt);
    std::ostringstream ss;
    ss << "{\n";
    ss << "  \"scanned_at\": \"" << now_iso() << "\",\n";
    ss << "  \"total_catalog\": " << total_elite << ",\n";
    ss << "  \"unlocked_count\": " << unlocked_cnt << ",\n";
    ss << "  \"locked_count\": " << locked_cnt << ",\n";
    if (catalog_fallback) {
        ss << "  \"catalog_missing_fallback\": true,\n";
    }
    ss << "  \"by_category\": {\n";
    for (size_t i = 0; i < kEliteCats.size(); ++i) {
        if (i > 0) ss << ",\n";
        ss << "    \"" << kEliteCats[i] << "\": [";
        const auto& vec = by_cat[kEliteCats[i]];
        for (size_t j = 0; j < vec.size(); ++j) {
            if (j > 0) ss << ", ";
            int lv = run.elite_levels.at(vec[j]->id);
            ss << "{\"id\": \"" << json_escape(vec[j]->id) << "\", \"name\": \""
               << json_escape(vec[j]->name) << "\", \"level\": " << lv << "}";
        }
        ss << "]";
    }
    ss << "\n  },\n";
    ss << "  \"unlocked_units\": [\n";
    for (size_t i = 0; i < unlocked.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto* u = unlocked[i];
        int lv = run.elite_levels.at(u->id);
        ss << "    {\"id\": \"" << json_escape(u->id) << "\", \"name\": \""
           << json_escape(u->name) << "\", \"category\": \"" << json_escape(u->category)
           << "\", \"category_cn\": \"" << json_escape(u->category_cn)
           << "\", \"level\": " << lv << "}";
    }
    ss << "\n  ],\n";
    ss << "  \"units\": [\n";
    for (size_t i = 0; i < units_src.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto& u = units_src[i];
        auto it = run.elite_levels.find(u.id);
        bool is_u = (it != run.elite_levels.end());
        int lv = is_u ? it->second : 0;
        ss << "    {\"id\": \"" << json_escape(u.id) << "\", \"name\": \""
           << json_escape(u.name) << "\", \"category\": \"" << json_escape(u.category)
           << "\", \"category_cn\": \"" << json_escape(u.category_cn)
           << "\", \"unlocked\": " << (is_u ? "true" : "false")
           << ", \"level\": " << lv << "}";
    }
    ss << "\n  ]\n}\n";
    return ss.str();
}

std::string build_account_box_json(
    const ParsedRun& run,
    const std::vector<GeneralMeta>& roster,
    const std::vector<EliteMeta>& catalog,
    const std::map<std::string, SkillMeta>& skills_meta) {
    std::map<std::string, std::vector<std::string>> g_tier;
    std::map<std::string, std::vector<std::string>> g_role;
    std::vector<GeneralMeta> fallback_generals;
    std::vector<const GeneralMeta*> owned;
    bool roster_fallback = false;
    collect_owned_generals(run, roster, fallback_generals, owned, g_tier, g_role, roster_fallback);

    int det_count = 0;
    for (const auto* g : owned) {
        if (run.details_by_id.count(g->id)) ++det_count;
    }

    std::map<std::string, std::vector<const EliteMeta*>> e_cat;
    std::vector<EliteMeta> fallback_elite;
    std::vector<const EliteMeta*> unlocked;
    bool catalog_fallback = false;
    collect_elite_units(run, catalog, fallback_elite, unlocked, e_cat, catalog_fallback);
    const std::vector<EliteMeta>& units_src = catalog.empty() ? fallback_elite : catalog;

    const size_t total_generals = roster.empty() ? static_cast<size_t>(kTotalGenerals) : roster.size();
    const int total_elite = catalog.empty() ? kTotalElite : static_cast<int>(catalog.size());
    const int unlocked_cnt = static_cast<int>(unlocked.size());
    const int locked_cnt = std::max(0, total_elite - unlocked_cnt);
    const std::string ts = now_iso();

    std::ostringstream ss;
    ss << "{\n";
    ss << "  \"schema_version\": 1,\n";
    ss << "  \"game\": \"World Conqueror 4\",\n";
    ss << "  \"scanned_at\": \"" << ts << "\",\n";
    if (det_count > 0) {
        ss << "  \"actual_details_scanned_at\": \"" << ts << "\",\n";
        ss << "  \"actual_details_count\": " << det_count << ",\n";
    }
    ss << "  \"account\": {\"hq_level\": ";
    if (run.hq_level > 0) ss << run.hq_level; else ss << "null";
    ss << ", \"resources\": {}},\n";
    ss << "  \"summary\": {\n";
    ss << "    \"hq_level\": ";
    if (run.hq_level > 0) ss << run.hq_level; else ss << "null";
    ss << ",\n";
    ss << "    \"owned_generals\": " << owned.size() << ",\n";
    ss << "    \"total_generals_catalog\": " << total_generals << ",\n";
    ss << "    \"unlocked_elite_forces\": " << unlocked_cnt << ",\n";
    ss << "    \"total_elite_forces_catalog\": " << total_elite << "\n";
    ss << "  },\n";
    ss << "  \"generals\": {\n";
    ss << "    \"total_catalog\": " << total_generals << ",\n";
    ss << "    \"owned_count\": " << owned.size() << ",\n";
    if (roster_fallback) {
        ss << "    \"roster_missing_fallback\": true,\n";
    }
    ss << "    \"by_tier\": {\n";
    for (size_t i = 0; i < kTiers.size(); ++i) {
        if (i > 0) ss << ",\n";
        ss << "      \"" << kTiers[i] << "\": ";
        write_string_array(ss, g_tier[kTiers[i]]);
    }
    ss << "\n    },\n";
    ss << "    \"by_role\": {\n";
    for (size_t i = 0; i < kRoles.size(); ++i) {
        if (i > 0) ss << ",\n";
        ss << "      \"" << kRoles[i] << "\": ";
        write_string_array(ss, g_role[kRoles[i]]);
    }
    ss << "\n    },\n";
    ss << "    \"list\": [\n";
    for (size_t i = 0; i < owned.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto* g = owned[i];
        ss << "      {\n";
        ss << "        \"id\": \"" << json_escape(g->id) << "\",\n";
        ss << "        \"name\": \"" << json_escape(g->name) << "\",\n";
        ss << "        \"tier\": \"" << json_escape(g->tier) << "\",\n";
        ss << "        \"default_role\": \"" << json_escape(g->role) << "\",\n";
        ss << "        \"template\": \"" << json_escape(g->tpl) << "\"";
        auto dit = run.details_by_id.find(g->id);
        if (dit != run.details_by_id.end()) {
            ss << ",\n        \"actual_stars\": ";
            write_stars_json(ss, dit->second);
            ss << ",\n        \"actual_skills\": ";
            write_skills_json(ss, dit->second, skills_meta, "        ");
        }
        ss << "\n      }";
    }
    ss << "\n    ]\n  },\n";
    ss << "  \"elite_forces\": {\n";
    ss << "    \"total_catalog\": " << total_elite << ",\n";
    ss << "    \"unlocked_count\": " << unlocked_cnt << ",\n";
    ss << "    \"locked_count\": " << locked_cnt << ",\n";
    if (catalog_fallback) {
        ss << "    \"catalog_missing_fallback\": true,\n";
    }
    ss << "    \"by_category\": {\n";
    for (size_t i = 0; i < kEliteCats.size(); ++i) {
        if (i > 0) ss << ",\n";
        ss << "      \"" << kEliteCats[i] << "\": [";
        const auto& vec = e_cat[kEliteCats[i]];
        for (size_t j = 0; j < vec.size(); ++j) {
            if (j > 0) ss << ", ";
            int lv = run.elite_levels.at(vec[j]->id);
            ss << "{\"id\": \"" << json_escape(vec[j]->id) << "\", \"name\": \""
               << json_escape(vec[j]->name) << "\", \"level\": " << lv << "}";
        }
        ss << "]";
    }
    ss << "\n    },\n";
    ss << "    \"unlocked_units\": [\n";
    for (size_t i = 0; i < unlocked.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto* u = unlocked[i];
        int lv = run.elite_levels.at(u->id);
        ss << "      {\"id\": \"" << json_escape(u->id) << "\", \"name\": \""
           << json_escape(u->name) << "\", \"category\": \"" << json_escape(u->category)
           << "\", \"category_cn\": \"" << json_escape(u->category_cn)
           << "\", \"level\": " << lv << "}";
    }
    ss << "\n    ],\n";
    ss << "    \"units\": [\n";
    for (size_t i = 0; i < units_src.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto& u = units_src[i];
        auto it = run.elite_levels.find(u.id);
        bool is_u = (it != run.elite_levels.end());
        int lv = is_u ? it->second : 0;
        ss << "      {\"id\": \"" << json_escape(u.id) << "\", \"name\": \""
           << json_escape(u.name) << "\", \"category\": \"" << json_escape(u.category)
           << "\", \"category_cn\": \"" << json_escape(u.category_cn)
           << "\", \"unlocked\": " << (is_u ? "true" : "false")
           << ", \"level\": " << lv << "}";
    }
    ss << "\n    ]\n  }\n}\n";
    return ss.str();
}

std::string build_account_box_md(
    const ParsedRun& run,
    const std::vector<GeneralMeta>& roster,
    const std::vector<EliteMeta>& catalog,
    const std::map<std::string, SkillMeta>& skills_meta) {
    std::map<std::string, std::vector<std::string>> g_tier;
    std::map<std::string, std::vector<std::string>> g_role;
    std::vector<GeneralMeta> fallback_generals;
    std::vector<const GeneralMeta*> owned;
    bool roster_fallback = false;
    collect_owned_generals(run, roster, fallback_generals, owned, g_tier, g_role, roster_fallback);

    std::map<std::string, std::vector<const EliteMeta*>> e_cat;
    std::vector<EliteMeta> fallback_elite;
    std::vector<const EliteMeta*> unlocked;
    bool catalog_fallback = false;
    collect_elite_units(run, catalog, fallback_elite, unlocked, e_cat, catalog_fallback);
    const size_t unlocked_cnt = unlocked.size();

    auto join_cn = [](const std::vector<std::string>& v) {
        if (v.empty()) return std::string("无");
        std::string s;
        for (size_t i = 0; i < v.size(); ++i) {
            if (i > 0) s += "、";
            s += v[i];
        }
        return s;
    };

    const size_t total_generals = roster.empty() ? static_cast<size_t>(kTotalGenerals) : roster.size();
    const size_t total_elite = catalog.empty() ? static_cast<size_t>(kTotalElite) : catalog.size();
    std::ostringstream ss;
    ss << "# 《世界征服者4》账号 Box 总览\n\n";
    ss << "- **扫描时间**: `" << now_iso() << "`\n";
    ss << "- **指挥官等级**: "
       << (run.hq_level > 0 ? ("Lv." + std::to_string(run.hq_level)) : "未知") << "\n";
    ss << "- **已有将领**: " << owned.size() << " / " << total_generals << "\n";
    ss << "- **已解锁精英部队**: " << unlocked_cnt << " / " << total_elite << "\n\n";

    ss << "## 一、已有将领（按兵种）\n\n";
    if (roster_fallback) {
        std::vector<std::string> raw_names;
        for (const auto* g : owned) raw_names.push_back(g->id);
        ss << "- > 提示：未找到 `roster.json`，已回退输出原始 ID：" << join_cn(raw_names) << "\n\n";
    }
    for (const char* r : kRoles) {
        const auto& v = g_role[r];
        ss << "- **" << role_cn(r) << " (" << v.size() << ")**: " << join_cn(v) << "\n";
    }
    ss << "\n### 按品级分布\n\n";
    for (const char* t : kTiers) {
        const auto& v = g_tier[t];
        ss << "- **" << tier_cn(t) << " (" << v.size() << ")**: " << join_cn(v) << "\n";
    }

    ss << "\n## 二、已解锁精英部队（按兵种与等级）\n\n";
    if (catalog_fallback) {
        std::vector<std::string> raw_units;
        for (const auto* u : unlocked) {
            int lv = run.elite_levels.at(u->id);
            raw_units.push_back(u->id + " Lv." + (lv > 0 ? std::to_string(lv) : "?"));
        }
        ss << "- > 提示：未找到 `catalog.json`，已回退输出原始 ID：" << join_cn(raw_units) << "\n\n";
    }
    for (const char* c : kEliteCats) {
        const auto& v = e_cat[c];
        std::string joined = "无";
        if (!v.empty()) {
            joined.clear();
            for (size_t i = 0; i < v.size(); ++i) {
                if (i > 0) joined += "、";
                int lv = run.elite_levels.at(v[i]->id);
                joined += v[i]->name + " Lv." + (lv > 0 ? std::to_string(lv) : "?");
            }
        }
        ss << "- **" << elite_cat_cn(c) << " (" << v.size() << ")**: " << joined << "\n";
    }

    if (!owned.empty() && !run.details_by_id.empty()) {
        ss << "\n### 将领星级与技能明细（含实机扫描）\n\n";
        ss << "| 将领 | 品级 | 兵种 | 星级（步/装/炮/海/空/行） | 技能 |\n";
        ss << "| --- | --- | --- | --- | --- |\n";
        for (const auto* g : owned) {
            auto dit = run.details_by_id.find(g->id);
            if (dit == run.details_by_id.end()) continue;
            const auto& det = dit->second;
            std::string star_str;
            for (size_t i = 0; i < kStarBranches.size(); ++i) {
                if (i > 0) star_str += "/";
                auto sit = det.stars.find(kStarBranches[i]);
                star_str += std::to_string(sit != det.stars.end() ? sit->second : 0);
            }
            std::vector<std::string> sk_parts;
            for (int s = 0; s < 5; ++s) {
                const auto& sl = det.slots[s];
                if (!sl.present) continue;
                auto mit = skills_meta.find(sl.id);
                std::string nm = (mit != skills_meta.end()) ? mit->second.name_cn : "未知技能";
                std::string lv_s = sl.level > 0 ? (" Lv." + std::to_string(sl.level)) : "";
                std::vector<std::string> flags;
                if (sl.is_custom) flags.push_back("红");
                if (sl.medal_boosted) flags.push_back("加成");
                if (sl.level == 5 && !sl.upgradeable) flags.push_back("满级");
                std::string flag_s;
                if (!flags.empty()) {
                    flag_s = "(";
                    for (size_t k = 0; k < flags.size(); ++k) {
                        if (k > 0) flag_s += "/";
                        flag_s += flags[k];
                    }
                    flag_s += ")";
                }
                sk_parts.push_back(nm + lv_s + flag_s);
            }
            ss << "| " << g->name << " | " << tier_cn(g->tier) << " | " << role_cn(g->role)
               << " | " << star_str << " | " << (sk_parts.empty() ? "-" : join_cn(sk_parts))
               << " |\n";
        }
    }
    return ss.str();
}

#ifndef WC4_EXPORT_CLI_TEST
MaaBool run_export_owned_generals(
    MaaContext*, MaaTaskId, const char*, const char*, const char*, MaaRecoId, const MaaRect*, void*) {
    const std::string log_path = resolve_log_path();
    if (log_path.empty()) {
        std::cerr << "[wc4-export] maafw.log not found\n";
        return 0;
    }
    auto run = parse_log(log_path, ParseMode::kOwnedGenerals);
    auto roster = load_roster();
    if (roster.empty() && !run.owned_ids.empty()) {
        std::cerr << "[wc4-export] WARNING: roster.json not found; falling back to raw general IDs ("
                  << run.owned_ids.size() << ")\n";
    }
    auto skills = load_skills_meta();
    const std::string out = write_output_file(
        "MaaWC4_owned_generals.json", build_owned_generals_json(run, roster, skills));
    if (out.empty()) {
        std::cerr << "[wc4-export] failed to write MaaWC4_owned_generals.json\n";
        return 0;
    }
    std::cout << "[wc4-export] 已导出已有将领 (" << run.owned_ids.size() << "): " << out << std::endl;
    return 1;
}

MaaBool run_export_general_details(
    MaaContext*, MaaTaskId, const char*, const char*, const char*, MaaRecoId, const MaaRect*, void*) {
    const std::string log_path = resolve_log_path();
    if (log_path.empty()) {
        std::cerr << "[wc4-export] maafw.log not found\n";
        return 0;
    }
    auto run = parse_log(log_path, ParseMode::kGeneralDetails);
    auto roster = load_roster();
    if (run.owned_ids.empty()) {
        merge_existing_owned_ids(run.owned_ids, roster);
        for (const auto& kv : run.details_by_id) run.owned_ids.insert(kv.first);
    }
    if (roster.empty() && !run.owned_ids.empty()) {
        std::cerr << "[wc4-export] WARNING: roster.json not found; falling back to raw general IDs ("
                  << run.owned_ids.size() << ")\n";
    }
    auto skills = load_skills_meta();
    const std::string out = write_output_file(
        "MaaWC4_owned_generals.json", build_owned_generals_json(run, roster, skills));
    if (out.empty()) {
        std::cerr << "[wc4-export] failed to write MaaWC4_owned_generals.json\n";
        return 0;
    }
    std::cout << "[wc4-export] 已合并实机星级与技能 (" << run.details_by_id.size() << "): " << out
              << std::endl;
    return 1;
}

MaaBool run_export_elite_forces(
    MaaContext*, MaaTaskId, const char*, const char*, const char*, MaaRecoId, const MaaRect*, void*) {
    const std::string log_path = resolve_log_path();
    if (log_path.empty()) {
        std::cerr << "[wc4-export] maafw.log not found\n";
        return 0;
    }
    auto run = parse_log(log_path, ParseMode::kEliteForces);
    auto catalog = load_elite_catalog();
    if (catalog.empty() && !run.elite_levels.empty()) {
        std::cerr << "[wc4-export] WARNING: catalog.json not found; falling back to raw elite unit IDs ("
                  << run.elite_levels.size() << ")\n";
    }
    const std::string out = write_output_file(
        "MaaWC4_elite_forces.json", build_elite_forces_json(run, catalog));
    if (out.empty()) {
        std::cerr << "[wc4-export] failed to write MaaWC4_elite_forces.json\n";
        return 0;
    }
    std::cout << "[wc4-export] 已导出精英部队 (" << run.elite_levels.size() << "): " << out
              << std::endl;
    return 1;
}

MaaBool run_export_account_box(
    MaaContext*, MaaTaskId, const char*, const char*, const char*, MaaRecoId, const MaaRect*, void*) {
    const std::string log_path = resolve_log_path();
    if (log_path.empty()) {
        std::cerr << "[wc4-export] maafw.log not found\n";
        return 0;
    }
    auto run = parse_log(log_path, ParseMode::kLatestAny);
    if (run.owned_ids.empty()) {
        for (const auto& kv : run.details_by_id) run.owned_ids.insert(kv.first);
    }
    auto roster = load_roster();
    auto catalog = load_elite_catalog();
    if (roster.empty() && !run.owned_ids.empty()) {
        std::cerr << "[wc4-export] WARNING: roster.json not found; falling back to raw general IDs ("
                  << run.owned_ids.size() << ")\n";
    }
    if (catalog.empty() && !run.elite_levels.empty()) {
        std::cerr << "[wc4-export] WARNING: catalog.json not found; falling back to raw elite unit IDs ("
                  << run.elite_levels.size() << ")\n";
    }
    auto skills = load_skills_meta();
    const std::string out_j = write_output_file(
        "MaaWC4_account_box.json", build_account_box_json(run, roster, catalog, skills));
    const std::string out_m = write_output_file(
        "MaaWC4_account_box.md", build_account_box_md(run, roster, catalog, skills));
    if (out_j.empty()) {
        std::cerr << "[wc4-export] failed to write MaaWC4_account_box.json\n";
        return 0;
    }
    std::cout << "[wc4-export] 已导出账号 Box: " << out_j
              << (out_m.empty() ? "" : (" & " + out_m)) << std::endl;
    return 1;
}
#endif

}  // namespace

#ifdef WC4_EXPORT_CLI_TEST
int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: wc4_export_cli <maafw.log> <out_dir> [box|generals|details|elite]\n";
        return 2;
    }
    const std::string mode_arg = (argc >= 4) ? argv[3] : "box";
    auto roster = load_roster();
    auto catalog = load_elite_catalog();
    auto skills = load_skills_meta();

    if (mode_arg == "generals") {
        auto run = parse_log(argv[1], ParseMode::kOwnedGenerals);
        write_output_file("MaaWC4_owned_generals.json", build_owned_generals_json(run, roster, skills), argv[2]);
        std::cout << "owned=" << run.owned_ids.size() << std::endl;
    } else if (mode_arg == "details") {
        auto run = parse_log(argv[1], ParseMode::kGeneralDetails);
        if (run.owned_ids.empty()) {
            merge_existing_owned_ids(run.owned_ids, roster, argv[2]);
            for (const auto& kv : run.details_by_id) run.owned_ids.insert(kv.first);
        }
        write_output_file("MaaWC4_owned_generals.json", build_owned_generals_json(run, roster, skills), argv[2]);
        std::cout << "owned=" << run.owned_ids.size() << " details=" << run.details_by_id.size() << std::endl;
    } else if (mode_arg == "elite") {
        auto run = parse_log(argv[1], ParseMode::kEliteForces);
        write_output_file("MaaWC4_elite_forces.json", build_elite_forces_json(run, catalog), argv[2]);
        std::cout << "elite=" << run.elite_levels.size() << std::endl;
    } else {
        auto run = parse_log(argv[1], ParseMode::kLatestAny);
        if (run.owned_ids.empty()) {
            for (const auto& kv : run.details_by_id) run.owned_ids.insert(kv.first);
        }
        write_output_file("MaaWC4_account_box.json", build_account_box_json(run, roster, catalog, skills), argv[2]);
        write_output_file("MaaWC4_account_box.md", build_account_box_md(run, roster, catalog, skills), argv[2]);
        std::cout << "HQ=" << run.hq_level << " owned=" << run.owned_ids.size()
                  << " details=" << run.details_by_id.size() << " elite=" << run.elite_levels.size()
                  << std::endl;
    }
    return 0;
}
#else
int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "[wc4-export] missing MaaAgentServer socket identifier arg\n";
        return 2;
    }
    const char* identifier = argv[argc - 1];
    MaaAgentServerRegisterCustomAction("WC4_ExportOwnedGenerals", &run_export_owned_generals, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_ExportGeneralDetails", &run_export_general_details, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_ExportEliteForces", &run_export_elite_forces, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_ExportAccountBox", &run_export_account_box, nullptr);

    if (!MaaAgentServerStartUp(identifier)) {
        std::cerr << "[wc4-export] MaaAgentServerStartUp failed for identifier=" << identifier << "\n";
        return 1;
    }
    std::cout << "[wc4-export] agent server started: " << identifier << std::endl;
    MaaAgentServerJoin();
    MaaAgentServerShutDown();
    return 0;
}
#endif
