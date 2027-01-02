// Ultra-lightweight cross-platform native MaaFramework AgentServer for MaaWC4
// (Android `libwc4export.so` + Windows `wc4export.exe` + POSIX CLI test).
//
// Android: runs inside MaaFwApp via `agent.runtimes[].location: nativeLibs` under Shizuku,
//          reading `../log/maafw.log` and writing `/sdcard/Download/MaaWC4_*.json/.md`
//          (falls back to `../export/` if Download fails).
// Windows: runs alongside MFAAvalonia.exe with zero Python and zero PowerShell dependency,
//          dynamically loading `MaaAgentServer.dll` and writing `account_box.json/.md`,
//          `owned_generals.json`, and `elite_forces.json` next to the GUI directory.
//
// Registered custom actions:
//   - WC4_ExportOwnedGenerals   -> owned_generals.json / MaaWC4_owned_generals.json
//   - WC4_ExportGeneralDetails  -> owned_generals.json (merged with actual stars & skills)
//   - WC4_ExportEliteForces     -> elite_forces.json / MaaWC4_elite_forces.json
//   - WC4_ExportAccountBox      -> account_box.json, account_box.md & account_box_card.md
//   - WC4_CubaStatsReport       -> cuba_stats.json, cuba_stats.md & dynamic focus battle report

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <filesystem>
#else
#include <sys/stat.h>
#include <unistd.h>
#endif

#include <algorithm>
#include <array>
#include <cctype>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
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

#ifdef _WIN32
typedef MaaBool (*FnMaaAgentServerRegisterCustomAction)(
    const char* name,
    MaaCustomActionCallback action,
    void* trans_arg);
typedef MaaBool (*FnMaaAgentServerStartUp)(const char* identifier);
typedef void (*FnMaaAgentServerJoin)(void);
typedef void (*FnMaaAgentServerShutDown)(void);
typedef MaaBool (*FnMaaContextGetHitCount)(
    MaaContext* context,
    const char* node_name,
    uint64_t* count);
typedef MaaBool (*FnMaaContextOverridePipeline)(
    MaaContext* context,
    const char* pipeline_override);
#else
MaaBool MaaAgentServerRegisterCustomAction(
    const char* name,
    MaaCustomActionCallback action,
    void* trans_arg);
MaaBool MaaAgentServerStartUp(const char* identifier);
void MaaAgentServerJoin(void);
void MaaAgentServerShutDown(void);
MaaBool MaaContextGetHitCount(
    MaaContext* context,
    const char* node_name,
    uint64_t* count);
MaaBool MaaContextOverridePipeline(
    MaaContext* context,
    const char* pipeline_override);
#endif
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

bool starts_with(std::string_view s, std::string_view prefix) {
    return s.size() >= prefix.size() && s.compare(0, prefix.size(), prefix) == 0;
}

#ifdef _WIN32
std::wstring utf8_to_wide(const std::string& s) {
    if (s.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

std::string wide_to_utf8(const std::wstring& w) {
    if (w.empty()) return std::string();
    const int n = WideCharToMultiByte(
        CP_UTF8, 0, w.data(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    if (n <= 0) return std::string();
    std::string s(static_cast<size_t>(n), '\0');
    WideCharToMultiByte(
        CP_UTF8, 0, w.data(), static_cast<int>(w.size()), &s[0], n, nullptr, nullptr);
    return s;
}

std::string exe_dir_utf8() {
    std::wstring buf(1024, L'\0');
    for (;;) {
        const DWORD len = GetModuleFileNameW(nullptr, &buf[0], static_cast<DWORD>(buf.size()));
        if (len == 0) return ".";
        if (len < buf.size() - 1) {
            buf.resize(len);
            break;
        }
        buf.resize(buf.size() * 2);
    }
    std::string utf8 = wide_to_utf8(buf);
    for (char& c : utf8) {
        if (c == '\\') c = '/';
    }
    const size_t slash = utf8.rfind('/');
    return (slash != std::string::npos) ? utf8.substr(0, slash) : ".";
}

std::ifstream open_ifstream_utf8(const std::string& path, std::ios::openmode mode = std::ios::in) {
    return std::ifstream(std::filesystem::u8path(path), mode);
}

std::ofstream open_ofstream_utf8(const std::string& path, std::ios::openmode mode = std::ios::out) {
    return std::ofstream(std::filesystem::u8path(path), mode);
}

bool file_exists(const std::string& path) {
    const DWORD attr = GetFileAttributesW(utf8_to_wide(path).c_str());
    return attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

bool is_dir_path(const std::string& path) {
    const DWORD attr = GetFileAttributesW(utf8_to_wide(path).c_str());
    return attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

#ifndef WC4_EXPORT_CLI_TEST
bool get_file_mtime(const std::string& path, uint64_t& out_mtime) {
    WIN32_FILE_ATTRIBUTE_DATA fad {};
    if (!GetFileAttributesExW(utf8_to_wide(path).c_str(), GetFileExInfoStandard, &fad)) return false;
    if ((fad.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0) return false;
    ULARGE_INTEGER uli {};
    uli.LowPart = fad.ftLastWriteTime.dwLowDateTime;
    uli.HighPart = fad.ftLastWriteTime.dwHighDateTime;
    out_mtime = static_cast<uint64_t>(uli.QuadPart);
    return true;
}
#endif

void ensure_dir(const std::string& path) {
    if (path.empty()) return;
    std::string norm = path;
    for (char& c : norm) {
        if (c == '\\') c = '/';
    }
    std::string cur;
    cur.reserve(norm.size());
    for (size_t i = 0; i < norm.size(); ++i) {
        char c = norm[i];
        cur.push_back(c);
        if (c == '/' && i > 0) {
            // Skip drive prefix such as "C:/"
            if (i == 2 && norm[1] == ':') continue;
            CreateDirectoryW(utf8_to_wide(cur).c_str(), nullptr);
        }
    }
    if (!(norm.size() == 2 && norm[1] == ':')) {
        CreateDirectoryW(utf8_to_wide(cur).c_str(), nullptr);
    }
}

bool atomic_replace_file(const std::string& src, const std::string& dst) {
    return MoveFileExW(
               utf8_to_wide(src).c_str(),
               utf8_to_wide(dst).c_str(),
               MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
}

void remove_file_utf8(const std::string& path) {
    DeleteFileW(utf8_to_wide(path).c_str());
}

long current_pid() {
    return static_cast<long>(GetCurrentProcessId());
}
#else
std::ifstream open_ifstream_utf8(const std::string& path, std::ios::openmode mode = std::ios::in) {
    return std::ifstream(path, mode);
}

std::ofstream open_ofstream_utf8(const std::string& path, std::ios::openmode mode = std::ios::out) {
    return std::ofstream(path, mode);
}

bool file_exists(const std::string& path) {
    struct stat st {};
    return stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode);
}

bool is_dir_path(const std::string& path) {
    struct stat st {};
    return stat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

#ifndef WC4_EXPORT_CLI_TEST
bool get_file_mtime(const std::string& path, uint64_t& out_mtime) {
    struct stat st {};
    if (stat(path.c_str(), &st) != 0 || !S_ISREG(st.st_mode)) return false;
    out_mtime = static_cast<uint64_t>(st.st_mtime);
    return true;
}
#endif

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

bool atomic_replace_file(const std::string& src, const std::string& dst) {
    return std::rename(src.c_str(), dst.c_str()) == 0;
}

void remove_file_utf8(const std::string& path) {
    std::remove(path.c_str());
}

long current_pid() {
    return static_cast<long>(getpid());
}
#endif

std::string now_iso() {
    std::time_t t = std::time(nullptr);
    struct tm tm_buf {};
#ifdef _WIN32
    localtime_s(&tm_buf, &t);
#else
    localtime_r(&t, &tm_buf);
#endif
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

std::string report_filename(const char* base_name, const std::string& override_dir) {
#ifdef _WIN32
    if (override_dir.empty()) return std::string(base_name);
#else
    (void)override_dir;
#endif
    return std::string("MaaWC4_") + base_name;
}

std::vector<std::string> default_output_dirs(const std::string& override_dir) {
    if (!override_dir.empty()) return {override_dir};
#ifdef _WIN32
    std::vector<std::string> dirs;
    const std::string exe_dir = exe_dir_utf8();
    if (!exe_dir.empty()) dirs.push_back(exe_dir);
    if (exe_dir != ".") dirs.push_back(".");
    return dirs;
#else
    return {"/sdcard/Download", "../export"};
#endif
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

bool parse_hex4(std::string_view src, size_t pos, uint32_t& out) {
    if (pos + 4 > src.size()) return false;
    uint32_t v = 0;
    for (size_t i = 0; i < 4; ++i) {
        unsigned char c = static_cast<unsigned char>(src[pos + i]);
        v <<= 4;
        if (c >= '0' && c <= '9') v |= static_cast<uint32_t>(c - '0');
        else if (c >= 'a' && c <= 'f') v |= static_cast<uint32_t>(10 + (c - 'a'));
        else if (c >= 'A' && c <= 'F') v |= static_cast<uint32_t>(10 + (c - 'A'));
        else return false;
    }
    out = v;
    return true;
}

void append_utf8(std::string& out, uint32_t cp) {
    if (cp <= 0x7Fu) {
        out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FFu) {
        out.push_back(static_cast<char>(0xC0u | (cp >> 6)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    } else if (cp <= 0xFFFFu) {
        out.push_back(static_cast<char>(0xE0u | (cp >> 12)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    } else if (cp <= 0x10FFFFu) {
        out.push_back(static_cast<char>(0xF0u | (cp >> 18)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    }
}

// Zero-allocation fast path for `"name":"<ascii_node>"` inside MaaFramework log lines.
// Falls back to full JSON unescaping only if an escape sequence is present.
std::string_view extract_json_str_view_fast(std::string_view src, std::string_view key, bool& needs_unescape) {
    needs_unescape = false;
    size_t search_from = 0;
    while (search_from < src.size()) {
        const size_t key_pos = src.find(key, search_from);
        if (key_pos == std::string_view::npos) return {};
        if (key_pos == 0 || src[key_pos - 1] != '"' ||
            key_pos + key.size() >= src.size() || src[key_pos + key.size()] != '"') {
            search_from = key_pos + 1;
            continue;
        }
        const size_t quote_pos = key_pos - 1;
        size_t bs = 0;
        while (quote_pos > bs && src[quote_pos - 1 - bs] == '\\') ++bs;
        if ((bs & 1u) != 0) {
            search_from = key_pos + 1;
            continue;
        }
        size_t colon = key_pos + key.size() + 1;
        while (colon < src.size() && std::isspace(static_cast<unsigned char>(src[colon]))) ++colon;
        if (colon >= src.size() || src[colon] != ':') {
            search_from = key_pos + 1;
            continue;
        }
        size_t cur = colon + 1;
        while (cur < src.size() && std::isspace(static_cast<unsigned char>(src[cur]))) ++cur;
        if (cur >= src.size() || src[cur] != '"') {
            search_from = cur;
            continue;
        }
        const size_t val_start = cur + 1;
        size_t scan = val_start;
        while (scan < src.size() && src[scan] != '"') {
            if (src[scan] == '\\') {
                needs_unescape = true;
                return {};
            }
            ++scan;
        }
        return src.substr(val_start, scan - val_start);
    }
    return {};
}

// Extract string value for `"key": "value"` or `"key":"value"` from a JSON object snippet.
// Loops over candidate matches so `"key"` inside an earlier string value without a trailing `:`
// is skipped, and decodes standard JSON escapes including `\uXXXX` (and UTF-16 surrogate pairs).
std::string extract_json_str(std::string_view src, std::string_view key) {
    bool needs_unescape = false;
    std::string_view fast = extract_json_str_view_fast(src, key, needs_unescape);
    if (!needs_unescape) {
        return std::string(fast);
    }
    size_t search_from = 0;
    while (search_from < src.size()) {
        size_t key_pos = src.find(key, search_from);
        if (key_pos == std::string_view::npos) return "";
        if (key_pos == 0 || src[key_pos - 1] != '"' ||
            key_pos + key.size() >= src.size() || src[key_pos + key.size()] != '"') {
            search_from = key_pos + 1;
            continue;
        }
        size_t pos = key_pos - 1;
        // Skip escaped quotes such as `\"name\"` embedded in another string value.
        size_t bs = 0;
        while (pos > bs && src[pos - 1 - bs] == '\\') ++bs;
        if ((bs & 1u) != 0) {
            search_from = key_pos + 1;
            continue;
        }
        size_t colon = key_pos + key.size() + 1;
        while (colon < src.size() && std::isspace(static_cast<unsigned char>(src[colon]))) ++colon;
        if (colon >= src.size() || src[colon] != ':') {
            search_from = key_pos + 1;
            continue;
        }
        size_t cur = colon + 1;
        while (cur < src.size() && std::isspace(static_cast<unsigned char>(src[cur]))) ++cur;
        if (cur >= src.size() || src[cur] != '"') {
            search_from = cur;
            continue;
        }
        ++cur;
        std::string val;
        while (cur < src.size() && src[cur] != '"') {
            if (src[cur] == '\\' && cur + 1 < src.size()) {
                char next = src[cur + 1];
                if (next == '"' || next == '\\' || next == '/') {
                    val.push_back(next);
                    cur += 2;
                } else if (next == 'b') {
                    val.push_back('\b');
                    cur += 2;
                } else if (next == 'f') {
                    val.push_back('\f');
                    cur += 2;
                } else if (next == 'n') {
                    val.push_back('\n');
                    cur += 2;
                } else if (next == 'r') {
                    val.push_back('\r');
                    cur += 2;
                } else if (next == 't') {
                    val.push_back('\t');
                    cur += 2;
                } else if (next == 'u') {
                    uint32_t cp = 0;
                    if (parse_hex4(src, cur + 2, cp)) {
                        cur += 6;
                        if (cp >= 0xD800u && cp <= 0xDBFFu &&
                            cur + 6 <= src.size() && src[cur] == '\\' && src[cur + 1] == 'u') {
                            uint32_t low = 0;
                            if (parse_hex4(src, cur + 2, low) && low >= 0xDC00u && low <= 0xDFFFu) {
                                cp = 0x10000u + (((cp - 0xD800u) << 10) | (low - 0xDC00u));
                                cur += 6;
                            }
                        }
                        append_utf8(val, cp);
                    } else {
                        val.push_back(next);
                        cur += 2;
                    }
                } else {
                    val.push_back(next);
                    cur += 2;
                }
            } else {
                val.push_back(src[cur]);
                ++cur;
            }
        }
        return val;
    }
    return "";
}

std::vector<std::string> split_json_objects(const std::string& path) {
    std::vector<std::string> objs;
    std::ifstream ifs = open_ifstream_utf8(path);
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
    std::vector<std::string> prefixes;
#ifdef _WIN32
    const std::string exe_dir = exe_dir_utf8();
    if (!exe_dir.empty()) {
        prefixes.push_back(exe_dir + "/resource/base/");
    }
#endif
    prefixes.push_back("resource/base/");
#ifndef _WIN32
    prefixes.push_back("/sdcard/Android/data/com.aliothmoon.maafw.wc4/files/pi/resource/base/");
#endif
    prefixes.push_back("assets/resource/base/");
    for (const auto& p : prefixes) {
        if (file_exists(p + rel)) return p + rel;
    }
    return "";
}

#ifndef WC4_EXPORT_CLI_TEST
std::string resolve_log_path() {
    std::vector<std::string> candidates;
#ifdef _WIN32
    const std::string exe_dir = exe_dir_utf8();
    if (!exe_dir.empty()) {
        candidates.push_back(exe_dir + "/debug/maafw.log");
        candidates.push_back(exe_dir + "/debug/debug/maafw.log");
    }
    candidates.push_back("debug/maafw.log");
    candidates.push_back("debug/debug/maafw.log");
#else
    candidates = {
        "../log/maafw.log",
        "/sdcard/Android/data/com.aliothmoon.maafw.wc4/files/log/maafw.log",
        "debug/maafw.log",
        "debug/debug/maafw.log",
    };
#endif
    std::string best_path;
    uint64_t best_mtime = 0;
    for (const auto& p : candidates) {
        uint64_t mt = 0;
        if (get_file_mtime(p, mt)) {
            if (best_path.empty() || mt > best_mtime) {
                best_path = p;
                best_mtime = mt;
            }
        }
    }
    return best_path;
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
    bool generals_finished = false;
    bool elite_finished = false;
    int hq_level = 0;  // 0 = unknown
    std::set<std::string> owned_ids;
    std::map<std::string, int> elite_levels;  // -1 = Unknown, >=1 = level
    std::map<std::string, GeneralDetail> details_by_id;
};

bool is_excluded_gen_id(std::string_view gid) {
    static constexpr std::array<std::string_view, 7> excluded = {
        "EnterHQ", "OpenRecruit", "AnchorRecruit", "Finish",
        "CloseRecruit", "Export", "Details"};
    for (std::string_view p : excluded) {
        if (starts_with(gid, p)) return true;
    }
    return false;
}

bool is_valid_id_chars(std::string_view s) {
    if (s.empty()) return false;
    for (unsigned char c : s) {
        if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
    }
    return true;
}

bool parse_gen_node(std::string_view node, std::string_view& out_gid) {
    if (!starts_with(node, "WC4_ScanGen_")) return false;
    std::string_view gid = node.substr(12);
    if (is_excluded_gen_id(gid) || !is_valid_id_chars(gid)) return false;
    out_gid = gid;
    return true;
}

bool parse_elite_node(std::string_view node, std::string_view& out_uid, int& out_lv) {
    if (!starts_with(node, "WC4_ScanElite_")) return false;
    std::string_view rest = node.substr(14);
    size_t lv_pos = rest.rfind("_Lv");
    if (lv_pos == std::string_view::npos) return false;
    std::string_view uid = rest.substr(0, lv_pos);
    std::string_view lv_str = rest.substr(lv_pos + 3);
    if (!is_valid_id_chars(uid)) return false;
    int lv_val = -2;
    if (lv_str == "Unknown") {
        lv_val = -1;
    } else if (lv_str.size() == 1 && lv_str[0] >= '1' && lv_str[0] <= '9') {
        lv_val = lv_str[0] - '0';
    } else if (lv_str.size() == 2 && lv_str[0] == '1' && lv_str[1] >= '0' && lv_str[1] <= '2') {
        lv_val = 10 + (lv_str[1] - '0');
    }
    if (lv_val != -1 && (lv_val < 1 || lv_val > 12)) return false;
    out_uid = uid;
    out_lv = lv_val;
    return true;
}

void flush_detail(
    GeneralDetail& cur,
    std::map<std::string, GeneralDetail>& details_by_id) {
    if (cur.id.empty()) return;
    details_by_id[cur.id] = std::move(cur);
    cur = GeneralDetail{};
}

// Single-pass buffered streaming parser: zero tellg()/seekg() syscalls,
// zero second disk read, and zero per-line heap allocations on non-escaped nodes.
enum class ParseMode {
    kLatestAny,
    kOwnedGenerals,
    kGeneralDetails,
    kEliteForces,
};

ParsedRun parse_log(
    const std::string& log_path,
    ParseMode mode = ParseMode::kLatestAny) {
    ParsedRun res;
    std::vector<char> io_buf(256 * 1024);
    std::ifstream ifs = open_ifstream_utf8(log_path, std::ios::binary);
    if (!ifs) return res;
    ifs.rdbuf()->pubsetbuf(io_buf.data(), static_cast<std::streamsize>(io_buf.size()));

    // Same boundaries as agent/custom/log_parser.py. A Box invokes phases in
    // order, never through a standalone task entry. An abort may omit Finish.
    bool in_box = false;
    int phase = 0;
    int d1 = -1;
    int d2 = -1;
    GeneralDetail cur_gd;
    bool in_gd = false;

    auto reset_run = [&](std::string_view marker) {
        res.start_marker.assign(marker.data(), marker.size());
        res.generals_finished = false;
        res.elite_finished = false;
        res.hq_level = 0;
        res.owned_ids.clear();
        res.elite_levels.clear();
        res.details_by_id.clear();
        d1 = -1;
        d2 = -1;
        cur_gd = GeneralDetail{};
        in_gd = false;
    };

    std::string line;
    line.reserve(2048);
    std::string unescaped_buf;
    while (std::getline(ifs, line)) {
        if (line.find("PipelineTask node done") == std::string::npos) continue;
        if (line.find("CommandAction") != std::string::npos) continue;

        bool needs_unescape = false;
        std::string_view node = extract_json_str_view_fast(line, "name", needs_unescape);
        if (needs_unescape) {
            unescaped_buf = extract_json_str(line, "name");
            node = unescaped_buf;
        }
        if (node.empty()) continue;

        if (node == "WC4_ScanAccountBox" || node == "WC4_ScanOwnedGenerals" ||
            node == "WC4_ScanEliteForces" || node == "WC4_ScanBoxStartMarker") {
            reset_run(node);
            in_box = (node == "WC4_ScanBoxStartMarker");
            phase = 0;
            continue;
        }
        if (node == "WC4_ScanBoxFinish") {
            in_box = false;
            phase = 0;
            continue;
        }
        if (node == "WC4_ScanGenDetailsSkipped") {
            phase = in_box ? 2 : 0;
            continue;
        }
        int next_phase = 0;
        if (node == "WC4_ScanGenAnchorRecruit") next_phase = 1;
        else if (node == "WC4_GD_Entry") next_phase = 2;
        else if (node == "WC4_ScanEliteAnchor") next_phase = 3;
        if (next_phase != 0) {
            const bool follows_recruit = (phase == 1 && next_phase == 2);
            const bool new_run = !(in_box && next_phase > phase) && !follows_recruit;
            if (new_run) in_box = false;
            if (new_run ||
                (mode == ParseMode::kOwnedGenerals && next_phase == 1) ||
                (mode == ParseMode::kEliteForces && next_phase == 3) ||
                (mode == ParseMode::kGeneralDetails &&
                 (next_phase == 1 || (next_phase == 2 && !follows_recruit)))) {
                reset_run(node);
            }
            phase = next_phase;
            continue;
        }

        if (node == "WC4_ScanGenFinish") {
            res.generals_finished = true;
            continue;
        }
        if (node == "WC4_ScanEliteFinish") {
            res.elite_finished = true;
            continue;
        }

        if (starts_with(node, "WC4_GD_")) {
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
                cur_gd.id.assign(node.data() + 14, node.size() - 14);
                continue;
            }
            if (starts_with(node, "WC4_GD_Face_")) {
                cur_gd.id.assign(node.data() + 12, node.size() - 12);
                continue;
            }
            if (starts_with(node, "WC4_GD_Star_")) {
                std::string_view rest = node.substr(12);
                size_t us = rest.rfind('_');
                if (us != std::string_view::npos && us + 2 == rest.size() &&
                    rest[us + 1] >= '1' && rest[us + 1] <= '6') {
                    std::string br(rest.substr(0, us));
                    int star_num = rest[us + 1] - '0';
                    auto sit = cur_gd.stars.find(br);
                    if (sit != cur_gd.stars.end() && star_num > sit->second) {
                        sit->second = star_num;
                    }
                }
                continue;
            }
            if (starts_with(node, "WC4_GD_S") && node.size() > 10 &&
                node[8] >= '1' && node[8] <= '5' && node[9] == '_') {
                int s_idx = (node[8] - '1');
                std::string_view tag = node.substr(10);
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
                    slot.id.assign(tag.data() + 4, tag.size() - 4);
                }
            }
            continue;
        }

        if (starts_with(node, "WC4_ScanGen_")) {
            std::string_view gid;
            if (parse_gen_node(node, gid)) {
                if (phase == 0) phase = 1;
                res.owned_ids.emplace(gid);
            }
            continue;
        }

        if (starts_with(node, "WC4_ScanElite_")) {
            std::string_view uid;
            int lv_val = -2;
            if (parse_elite_node(node, uid, lv_val)) {
                phase = 3;
                std::string uid_str(uid);
                auto it = res.elite_levels.find(uid_str);
                if (it == res.elite_levels.end() || lv_val > it->second) {
                    res.elite_levels[std::move(uid_str)] = lv_val;
                }
            }
            continue;
        }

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
    const std::vector<std::string> dirs = default_output_dirs(override_dir);
    const long pid = current_pid();
    for (const auto& dir : dirs) {
        ensure_dir(dir);
        const std::string full = dir + "/" + filename;
        if (is_dir_path(full)) continue;
        const std::string tmp = full + "." + std::to_string(pid) + ".tmp";
        std::ofstream ofs = open_ofstream_utf8(tmp, std::ios::binary | std::ios::trunc);
        if (ofs) {
            ofs.write(content.data(), static_cast<std::streamsize>(content.size()));
            ofs.flush();
            ofs.close();
            if (ofs.good() && atomic_replace_file(tmp, full)) {
                return full;
            }
            remove_file_utf8(tmp);
        }
    }
    return "";
}

bool write_output_pair(
    const std::string& file1,
    const std::string& content1,
    const std::string& file2,
    const std::string& content2,
    const std::string& override_dir,
    std::string& out1,
    std::string& out2) {
    const std::vector<std::string> dirs = default_output_dirs(override_dir);
    const long pid = current_pid();
    auto stage = [](const std::string& tmp, const std::string& content) {
        std::ofstream ofs = open_ofstream_utf8(tmp, std::ios::binary | std::ios::trunc);
        if (!ofs) return false;
        ofs.write(content.data(), static_cast<std::streamsize>(content.size()));
        ofs.flush();
        ofs.close();
        return ofs.good();
    };
    for (const auto& dir : dirs) {
        ensure_dir(dir);
        const std::string full1 = dir + "/" + file1;
        const std::string full2 = dir + "/" + file2;
        if (is_dir_path(full1) || is_dir_path(full2)) continue;
        const std::string tmp1 = full1 + "." + std::to_string(pid) + ".tmp";
        const std::string tmp2 = full2 + "." + std::to_string(pid) + ".tmp";
        const std::string bak1 = full1 + "." + std::to_string(pid) + ".bak";
        if (stage(tmp1, content1) && stage(tmp2, content2)) {
            bool had_first = false;
            if (file_exists(full1)) {
                if (!atomic_replace_file(full1, bak1)) {
                    remove_file_utf8(tmp1);
                    remove_file_utf8(tmp2);
                    continue;
                }
                had_first = true;
            }
            if (atomic_replace_file(tmp1, full1)) {
                if (atomic_replace_file(tmp2, full2)) {
                    if (had_first) remove_file_utf8(bak1);
                    out1 = full1;
                    out2 = full2;
                    return true;
                }
                remove_file_utf8(tmp2);
                if (had_first) {
                    if (!atomic_replace_file(bak1, full1)) {
                        std::cerr << "[wc4-export] WARNING: partial write rollback failed for "
                                  << full1 << std::endl;
                    }
                } else {
                    remove_file_utf8(full1);
                }
                continue;
            }
            if (had_first) {
                if (!atomic_replace_file(bak1, full1)) {
                    std::cerr << "[wc4-export] WARNING: restore backup failed for "
                              << full1 << std::endl;
                }
            }
        }
        remove_file_utf8(tmp1);
        remove_file_utf8(tmp2);
    }
    return false;
}

// Recover existing owned general IDs from a previously exported owned_generals.json
// when a standalone details scan runs without a preceding Recruit-tab scan.
void merge_existing_owned_ids(
    std::set<std::string>& owned_ids,
    const std::vector<GeneralMeta>& roster,
    const std::string& override_dir = "") {
    std::set<std::string> valid_roster_ids;
    for (const auto& g : roster) valid_roster_ids.insert(g.id);

    const std::string fname = report_filename("owned_generals.json", override_dir);
    std::vector<std::string> candidates;
    for (const auto& dir : default_output_dirs(override_dir)) {
        candidates.push_back(dir + "/" + fname);
    }
    for (const auto& path : candidates) {
        if (!file_exists(path)) continue;
        std::ifstream ifs = open_ifstream_utf8(path);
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

    std::vector<std::string> detail_rows;
    if (!owned.empty() && !run.details_by_id.empty()) {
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
            detail_rows.push_back(
                "| " + g->name + " | " + tier_cn(g->tier) + " | " + role_cn(g->role) +
                " | " + star_str + " | " + (sk_parts.empty() ? "-" : join_cn(sk_parts)) + " |");
        }
    }
    if (!detail_rows.empty()) {
        ss << "\n### 将领星级与技能明细（含实机扫描）\n\n";
        ss << "| 将领 | 品级 | 兵种 | 星级（步/装/炮/海/空/行） | 技能 |\n";
        ss << "| --- | --- | --- | --- | --- |\n";
        for (const auto& row : detail_rows) {
            ss << row << "\n";
        }
    }
    return ss.str();
}

int tier_rank(const std::string& t) {
    if (t == "gold") return 0;
    if (t == "silver") return 1;
    if (t == "bronze") return 2;
    return 9;
}

std::string role_star_key(const std::string& r) {
    if (r == "tank") return "armor";
    if (r == "artillery") return "artillery";
    if (r == "infantry") return "infantry";
    if (r == "navy") return "navy";
    if (r == "air") return "air";
    return "";
}

std::string role_star_cn(const std::string& k) {
    if (k == "armor") return "装";
    if (k == "artillery") return "炮";
    if (k == "infantry") return "步";
    if (k == "navy") return "海";
    if (k == "air") return "空";
    if (k == "marching") return "行";
    return k;
}

std::string build_account_box_card_md(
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

    const size_t total_generals = roster.empty() ? static_cast<size_t>(kTotalGenerals) : roster.size();
    const size_t total_elite = catalog.empty() ? static_cast<size_t>(kTotalElite) : catalog.size();
    const std::string ts = now_iso();
    const std::string hq_str = (run.hq_level > 0) ? ("Lv." + std::to_string(run.hq_level)) : "未知";
    const size_t g_gold = g_tier["gold"].size();
    const size_t g_silver = g_tier["silver"].size();
    const size_t g_bronze = g_tier["bronze"].size();

    auto format_general_brief = [&](const GeneralMeta* g) {
        std::vector<std::string> tags;
        auto dit = run.details_by_id.find(g->id);
        if (dit != run.details_by_id.end()) {
            const auto& det = dit->second;
            const std::string skey = role_star_key(g->role);
            if (!skey.empty()) {
                auto sit = det.stars.find(skey);
                if (sit != det.stars.end() && sit->second > 0) {
                    tags.push_back(std::to_string(sit->second) + "★" + role_star_cn(skey));
                }
            }
            std::vector<std::string> sk_parts;
            for (int s = 0; s < 5; ++s) {
                const auto& sl = det.slots[s];
                if (!sl.present) continue;
                auto mit = skills_meta.find(sl.id);
                if (mit == skills_meta.end() || mit->second.name_cn.empty()) continue;
                std::string part = mit->second.name_cn;
                if (sl.level > 0) part += std::to_string(sl.level);
                if (sl.is_custom) part += "*";
                sk_parts.push_back(part);
            }
            if (!sk_parts.empty()) {
                std::string joined;
                for (size_t i = 0; i < sk_parts.size(); ++i) {
                    if (i > 0) joined += "/";
                    joined += sk_parts[i];
                }
                tags.push_back(joined);
            }
        }
        if (tags.empty()) return g->name;
        std::string out = g->name + "[";
        for (size_t i = 0; i < tags.size(); ++i) {
            if (i > 0) out += "|";
            out += tags[i];
        }
        out += "]";
        return out;
    };

    std::ostringstream card;
    card << "【世征4 账号 Box 速览】指挥官 " << hq_str << " | 将领 " << owned.size() << "/" << total_generals;
    if (g_gold + g_silver + g_bronze > 0) {
        card << "（金 " << g_gold << " / 银 " << g_silver << " / 铜 " << g_bronze << "）";
    }
    card << " | 精英部队 " << unlocked.size() << "/" << total_elite << "\n\n";
    card << "■ 主力将领（按兵种，金将优先；* 表示自选技能格）\n";
    if (owned.empty()) {
        card << "- 暂无已识别将领\n";
    } else {
        std::map<std::string, std::vector<const GeneralMeta*>> by_role_ptr;
        std::vector<const GeneralMeta*> other_ptr;
        for (const auto* g : owned) {
            if (g->role == "tank" || g->role == "artillery" || g->role == "infantry" ||
                g->role == "navy" || g->role == "air") {
                by_role_ptr[g->role].push_back(g);
            } else {
                other_ptr.push_back(g);
            }
        }
        for (const char* rk : kRoles) {
            auto& bucket = by_role_ptr[rk];
            if (bucket.empty()) continue;
            std::sort(bucket.begin(), bucket.end(), [](const GeneralMeta* a, const GeneralMeta* b) {
                int ra = tier_rank(a->tier);
                int rb = tier_rank(b->tier);
                if (ra != rb) return ra < rb;
                return a->name < b->name;
            });
            card << "- " << role_cn(rk) << "(" << bucket.size() << "): ";
            for (size_t i = 0; i < bucket.size(); ++i) {
                if (i > 0) card << "、";
                card << format_general_brief(bucket[i]);
            }
            card << "\n";
        }
        if (!other_ptr.empty()) {
            card << "- 其他(" << other_ptr.size() << "): ";
            for (size_t i = 0; i < other_ptr.size(); ++i) {
                if (i > 0) card << "、";
                card << format_general_brief(other_ptr[i]);
            }
            card << "\n";
        }
    }

    card << "\n■ 精英部队练度（按等级从高到低）\n";
    if (unlocked.empty()) {
        card << "- 暂无已解锁精英部队\n";
    } else {
        std::vector<const EliteMeta*> sorted_e = unlocked;
        std::sort(sorted_e.begin(), sorted_e.end(), [&](const EliteMeta* a, const EliteMeta* b) {
            int la = run.elite_levels.at(a->id);
            int lb = run.elite_levels.at(b->id);
            if (la != lb) return la > lb;
            if (a->category != b->category) return a->category < b->category;
            return a->name < b->name;
        });
        std::vector<const EliteMeta*> top_tier;
        std::vector<const EliteMeta*> rest_tier;
        for (const auto* u : sorted_e) {
            if (run.elite_levels.at(u->id) >= 5) top_tier.push_back(u);
            else rest_tier.push_back(u);
        }
        if (!top_tier.empty()) {
            card << "- 高阶主力(Lv.5+, " << top_tier.size() << "): ";
            for (size_t i = 0; i < top_tier.size(); ++i) {
                if (i > 0) card << "、";
                card << top_tier[i]->name << " Lv." << run.elite_levels.at(top_tier[i]->id);
            }
            card << "\n";
        }
        if (!rest_tier.empty()) {
            card << "- " << (top_tier.empty() ? "已解锁部队" : "其余已解锁") << "(" << rest_tier.size() << "): ";
            for (size_t i = 0; i < rest_tier.size(); ++i) {
                if (i > 0) card << "、";
                int lv = run.elite_levels.at(rest_tier[i]->id);
                card << rest_tier[i]->name << " Lv." << (lv > 0 ? std::to_string(lv) : "?");
            }
            card << "\n";
        }
    }

    const std::string card_text = card.str();
    std::ostringstream ss;
    ss << "# 《世界征服者4》社区求助卡片 & AI 配将提示词\n\n";
    ss << "> 由 MaaWC4 自动生成（扫描时间：`" << ts
       << "`）。可直接复制下方任意一块发贴吧 / NGA / B站 / 群聊，或粘贴给 DeepSeek / ChatGPT / Gemini / Claude 咨询配将与养成路线。\n\n";
    ss << "## 一、贴吧 / NGA / 群聊求配将精简卡片（直接复制）\n\n";
    ss << "```text\n" << card_text << "```\n\n";
    ss << "## 二、AI 配将顾问提示词（直接粘贴给大模型）\n\n";
    ss << "```text\n";
    ss << "你是一位精通《世界征服者4》（World Conqueror 4）版本机制、将领技能协同与精英部队培养路线的资深顾问。\n";
    ss << "请结合我下面由 MaaWC4 实机扫描导出的账号 Box 数据，围绕【综合提升（挑战征服 / 精英活动 / 入侵 / 前沿推图）】给出可执行建议：\n\n";
    ss << card_text << "\n";
    ss << "请按以下 5 点分条回答（尽量给出明确优先级，不要泛泛而谈）：\n";
    ss << "1. **当前主力编队与兵种搭配**：各兵种一/二/三号将怎么搭，优先配哪些高阶精英部队？\n";
    ss << "2. **技能洗练与勋章投入优先级**：现有将领中哪些自选技能格（带 *）最值得先改/先升满？\n";
    ss << "3. **下一位最值得入手的将领**：补齐我当前 Box 的最大短板（给出 Top 3 顺序及理由）。\n";
    ss << "4. **精英部队培养路线**：碎片/徽章资源优先倾斜给哪几支精英部队收益最高？\n";
    ss << "5. **针对当前目标的实战思路**：具体到关键回合节奏、核心将领站位或容易踩坑的细节。\n";
    ss << "```\n";
    return ss.str();
}

// ---------- Cuba 1943 Battle Report Statistics ----------

struct CubaRoundRec {
    int round = 0;
    std::string outcome;  // "victory", "failure", "unknown"
    int duration_sec = 0;
    std::string finished_at;
};

struct CubaStatsData {
    std::string status = "running";
    std::string started_at;
    std::string updated_at;
    std::string finished_at;
    int total_duration_sec = 0;
    int recoveries = 0;
    std::vector<CubaRoundRec> rounds;
};

std::string format_duration_cn(int seconds) {
    if (seconds < 0) seconds = 0;
    int hours = seconds / 3600;
    int rem = seconds % 3600;
    int mins = rem / 60;
    int secs = rem % 60;
    char buf[48];
    if (hours > 0) {
        std::snprintf(buf, sizeof(buf), "%d小时%02d分%02d秒", hours, mins, secs);
        return std::string(buf);
    }
    if (mins > 0) {
        std::snprintf(buf, sizeof(buf), "%d分%02d秒", mins, secs);
        return std::string(buf);
    }
    std::snprintf(buf, sizeof(buf), "%d秒", secs);
    return std::string(buf);
}

std::string format_tenths_pct(int victories, int decided) {
    int tenths = (victories * 1000 + decided / 2) / decided;
    return std::to_string(tenths / 10) + "." + std::to_string(tenths % 10);
}

std::string format_wl_clause(int victories, int failures, int unknown) {
    std::string out = "胜 " + std::to_string(victories) + " / 负 " + std::to_string(failures);
    if (unknown > 0) out += " / 其他 " + std::to_string(unknown);
    int decided = victories + failures;
    if (decided > 0) {
        out += "，胜率 " + format_tenths_pct(victories, decided) + "%";
    }
    return out;
}

std::string build_cuba_stats_json(const CubaStatsData& data) {
    int total_rounds = static_cast<int>(data.rounds.size());
    int victories = 0;
    int failures = 0;
    int sum_round_sec = 0;
    for (const auto& r : data.rounds) {
        if (r.outcome == "victory") ++victories;
        else if (r.outcome == "failure") ++failures;
        if (r.duration_sec > 0) sum_round_sec += r.duration_sec;
    }
    int unknown = total_rounds - victories - failures;
    int decided = victories + failures;
    int effective_total = std::max(data.total_duration_sec, sum_round_sec);
    int avg_sec = (total_rounds > 0) ? ((sum_round_sec + total_rounds / 2) / total_rounds) : 0;

    std::ostringstream ss;
    ss << "{\n";
    ss << "  \"schema_version\": 1,\n";
    ss << "  \"task\": \"WC4_Conquest1943Cuba\",\n";
    ss << "  \"status\": \"" << json_escape(data.status) << "\",\n";
    ss << "  \"started_at\": \"" << json_escape(data.started_at) << "\",\n";
    ss << "  \"updated_at\": \"" << json_escape(data.updated_at) << "\",\n";
    if (data.finished_at.empty()) {
        ss << "  \"finished_at\": null,\n";
    } else {
        ss << "  \"finished_at\": \"" << json_escape(data.finished_at) << "\",\n";
    }
    ss << "  \"summary\": {\n";
    ss << "    \"total_rounds\": " << total_rounds << ",\n";
    ss << "    \"victories\": " << victories << ",\n";
    ss << "    \"failures\": " << failures << ",\n";
    ss << "    \"unknown\": " << unknown << ",\n";
    if (decided > 0) {
        ss << "    \"win_rate_pct\": " << format_tenths_pct(victories, decided) << ",\n";
    } else {
        ss << "    \"win_rate_pct\": null,\n";
    }
    ss << "    \"recoveries\": " << std::max(0, data.recoveries) << ",\n";
    ss << "    \"total_duration_sec\": " << effective_total << ",\n";
    ss << "    \"avg_round_sec\": " << avg_sec << ",\n";
    ss << "    \"total_duration_text\": \"" << json_escape(format_duration_cn(effective_total)) << "\",\n";
    ss << "    \"avg_round_text\": \"" << json_escape(format_duration_cn(avg_sec)) << "\"\n";
    ss << "  },\n";
    ss << "  \"rounds\": [\n";
    for (size_t i = 0; i < data.rounds.size(); ++i) {
        if (i > 0) ss << ",\n";
        const auto& r = data.rounds[i];
        ss << "    {\"round\": " << r.round
           << ", \"outcome\": \"" << json_escape(r.outcome) << "\""
           << ", \"duration_sec\": " << std::max(0, r.duration_sec)
           << ", \"finished_at\": \"" << json_escape(r.finished_at) << "\"}";
    }
    ss << "\n  ]\n}\n";
    return ss.str();
}

std::string build_cuba_stats_md(const CubaStatsData& data) {
    int total_rounds = static_cast<int>(data.rounds.size());
    int victories = 0;
    int failures = 0;
    int sum_round_sec = 0;
    for (const auto& r : data.rounds) {
        if (r.outcome == "victory") ++victories;
        else if (r.outcome == "failure") ++failures;
        if (r.duration_sec > 0) sum_round_sec += r.duration_sec;
    }
    int unknown = total_rounds - victories - failures;
    int decided = victories + failures;
    int effective_total = std::max(data.total_duration_sec, sum_round_sec);
    int avg_sec = (total_rounds > 0) ? ((sum_round_sec + total_rounds / 2) / total_rounds) : 0;

    std::string status_cn = "挂机进行中";
    if (data.status == "completed") status_cn = "已完成全部设定局数";
    else if (data.status == "recover_exhausted") status_cn = "异常自愈达上限后安全停止";

    std::ostringstream ss;
    ss << "# 《世界征服者4》1943 挑战征服（古巴）挂机战报\n\n";
    ss << "- **任务状态**: " << status_cn << "\n";
    ss << "- **开始时间**: `" << data.started_at << "`\n";
    ss << "- **更新时间**: `" << data.updated_at << "`\n";
    ss << "- **完成局数**: " << total_rounds << " 把（" << format_wl_clause(victories, failures, unknown) << "）\n";
    ss << "- **胜率**: " << (decided > 0 ? (format_tenths_pct(victories, decided) + "%") : "暂无") << "\n";
    ss << "- **总耗时**: " << format_duration_cn(effective_total) << "\n";
    ss << "- **平均每把耗时**: " << format_duration_cn(avg_sec) << "\n";
    ss << "- **异常闪退自愈**: " << std::max(0, data.recoveries) << " 次\n\n";

    if (!data.rounds.empty()) {
        ss << "## 分局明细\n\n";
        ss << "| 局数 | 结果 | 耗时 | 结算时间 |\n";
        ss << "| --- | --- | --- | --- |\n";
        for (const auto& r : data.rounds) {
            std::string oc = "其他/未知";
            if (r.outcome == "victory") oc = "胜利";
            else if (r.outcome == "failure") oc = "失败";
            ss << "| 第 " << r.round << " 把 | " << oc << " | "
               << format_duration_cn(r.duration_sec) << " | `" << r.finished_at << "` |\n";
        }
    }
    return ss.str();
}

#ifdef WC4_EXPORT_CLI_TEST
bool extract_raw_ts_19(std::string_view line, std::string& out_raw) {
    if (line.size() < 21 || line[0] != '[') return false;
    if (line[5] != '-' || line[8] != '-' || line[11] != ' ' ||
        line[14] != ':' || line[17] != ':') {
        return false;
    }
    if (line[20] != ']' && line[20] != '.') return false;
    out_raw.assign(line.data() + 1, 19);
    return true;
}

bool parse_raw_ts_epoch(std::string_view raw, std::string& out_iso, int64_t& out_epoch) {
    if (raw.size() != 19) return false;
    int Y = 0, M = 0, D = 0, h = 0, m = 0, s = 0;
    if (std::sscanf(raw.data(), "%4d-%2d-%2d %2d:%2d:%2d", &Y, &M, &D, &h, &m, &s) != 6) {
        return false;
    }
    char iso[32];
    std::snprintf(iso, sizeof(iso), "%04d-%02d-%02dT%02d:%02d:%02d", Y, M, D, h, m, s);
    out_iso = iso;
    struct tm tmv {};
    tmv.tm_year = Y - 1900;
    tmv.tm_mon = M - 1;
    tmv.tm_mday = D;
    tmv.tm_hour = h;
    tmv.tm_min = m;
    tmv.tm_sec = s;
    tmv.tm_isdst = -1;
    out_epoch = static_cast<int64_t>(std::mktime(&tmv));
    return true;
}

bool export_cuba_log_stats(const std::string& log_path, const std::string& out_dir) {
    std::vector<char> io_buf(256 * 1024);
    std::ifstream ifs = open_ifstream_utf8(log_path, std::ios::binary);
    if (!ifs) {
        std::cerr << "[wc4-export] failed to open log: " << log_path << "\n";
        return false;
    }
    ifs.rdbuf()->pubsetbuf(io_buf.data(), static_cast<std::streamsize>(io_buf.size()));

    // Single-pass O(1)-memory streaming parser with a 6-line lookback ring for
    // WC4_CubaEnterRound / WC4_Conquest1943Cuba preceding WC4_CubaLogStart1.
    struct RecentMeta {
        uint64_t line_no = 0;
        bool is_enter = false;
        bool is_conquest = false;
        std::string raw_ts;
    };
    std::array<RecentMeta, 6> ring {};
    uint64_t line_no = 0;

    CubaStatsData data;
    std::string started_raw;
    std::string last_raw;
    std::string round_start_raw;
    std::string cur_outcome;
    bool seen_done = false;

    auto reset_cuba_run = [&](const std::string& seed_start, const std::string& seed_round) {
        data = CubaStatsData{};
        started_raw = seed_start;
        last_raw = seed_start;
        round_start_raw = seed_round;
        cur_outcome.clear();
    };

    std::string line;
    line.reserve(2048);
    std::string unescaped_buf;
    std::string tmp_ts;
    while (std::getline(ifs, line)) {
        ++line_no;
        RecentMeta& slot = ring[(line_no - 1) % ring.size()];
        slot.line_no = line_no;
        slot.is_enter = false;
        slot.is_conquest = false;
        slot.raw_ts.clear();

        if (line.find("PipelineTask node done") == std::string::npos ||
            line.find("CommandAction") != std::string::npos) {
            continue;
        }
        bool needs_unescape = false;
        std::string_view node = extract_json_str_view_fast(line, "name", needs_unescape);
        if (needs_unescape) {
            unescaped_buf = extract_json_str(line, "name");
            node = unescaped_buf;
        }
        if (!(starts_with(node, "WC4_Cuba") || node == "WC4_Conquest1943Cuba")) continue;

        const bool has_ts = extract_raw_ts_19(line, tmp_ts);
        if (node == "WC4_CubaEnterRound") {
            slot.is_enter = true;
            if (has_ts) slot.raw_ts = tmp_ts;
        } else if (node == "WC4_Conquest1943Cuba") {
            slot.is_conquest = true;
            if (has_ts) slot.raw_ts = tmp_ts;
        }

        if (node == "WC4_CubaLogStart1") {
            // Inspect up to 6 preceding lines in the ring buffer (newest to oldest).
            std::string seed_start;
            std::string seed_round;
            for (uint64_t back = 1; back <= ring.size() && back < line_no; ++back) {
                const uint64_t prev_no = line_no - back;
                const RecentMeta& prev = ring[(prev_no - 1) % ring.size()];
                if (prev.line_no != prev_no || prev.raw_ts.empty()) continue;
                if (prev.is_enter) {
                    seed_start = prev.raw_ts;
                    if (seed_round.empty()) seed_round = prev.raw_ts;
                } else if (prev.is_conquest) {
                    seed_start = prev.raw_ts;
                }
            }
            if (seed_start.empty() && has_ts) seed_start = tmp_ts;
            reset_cuba_run(seed_start, seed_round);
            seen_done = false;
            if (has_ts) last_raw = tmp_ts;
            continue;
        }
        if (node == "WC4_Conquest1943Cuba") {
            if (!seen_done) {
                reset_cuba_run(has_ts ? tmp_ts : std::string(), std::string());
            } else if (has_ts) {
                if (started_raw.empty()) started_raw = tmp_ts;
                last_raw = tmp_ts;
            }
            continue;
        }

        if (has_ts) {
            if (started_raw.empty()) started_raw = tmp_ts;
            last_raw = tmp_ts;
        }

        if (node == "WC4_CubaEnterRound") {
            round_start_raw = has_ts ? tmp_ts : std::string();
            cur_outcome.clear();
        } else if (node == "WC4_CubaVictoryBanner") {
            cur_outcome = "victory";
        } else if (node == "WC4_CubaFailureBanner" || node == "WC4_CubaFallbackTapSettlement") {
            if (cur_outcome != "victory") cur_outcome = "failure";
        } else if (node == "WC4_CubaRecoverFromError") {
            ++data.recoveries;
        } else if (node == "WC4_CubaRoundComplete") {
            std::string rs_iso, fin_iso;
            int64_t rs_ep = 0, fin_ep = 0;
            const bool has_rs = parse_raw_ts_epoch(round_start_raw, rs_iso, rs_ep);
            const bool has_fin = has_ts && parse_raw_ts_epoch(tmp_ts, fin_iso, fin_ep);
            CubaRoundRec rec;
            rec.round = static_cast<int>(data.rounds.size()) + 1;
            rec.outcome = cur_outcome.empty() ? "unknown" : cur_outcome;
            rec.duration_sec = (has_rs && has_fin && fin_ep >= rs_ep)
                ? static_cast<int>(fin_ep - rs_ep)
                : 0;
            rec.finished_at = has_fin ? fin_iso : now_iso();
            data.rounds.push_back(std::move(rec));
            cur_outcome.clear();
            round_start_raw.clear();
        } else if (starts_with(node, "WC4_CubaLogDone")) {
            seen_done = true;
        } else if (node == "WC4_CubaLoopDone") {
            data.status = "completed";
            seen_done = false;
        } else if (node == "WC4_CubaRecoverExhausted") {
            data.status = "recover_exhausted";
            seen_done = false;
        }
    }

    std::string start_iso, last_iso;
    int64_t start_epoch = 0, last_epoch = 0;
    const bool has_start = parse_raw_ts_epoch(started_raw, start_iso, start_epoch);
    const bool has_last = parse_raw_ts_epoch(last_raw, last_iso, last_epoch);
    data.started_at = has_start ? start_iso : now_iso();
    data.updated_at = has_last ? last_iso : now_iso();
    if (data.status != "running") data.finished_at = data.updated_at;
    if (has_start && has_last && last_epoch >= start_epoch) {
        data.total_duration_sec = static_cast<int>(last_epoch - start_epoch);
    }

    const std::string j_name = report_filename("cuba_stats.json", out_dir);
    const std::string m_name = report_filename("cuba_stats.md", out_dir);
    std::string out_j, out_m;
    return write_output_pair(j_name, build_cuba_stats_json(data), m_name, build_cuba_stats_md(data), out_dir, out_j, out_m);
}
#endif

// Both AgentServer and the Linux regression CLI use the same write/error path.
bool export_scan(const std::string& log_path, ParseMode mode, const std::string& out_dir) {
    if (log_path.empty()) {
        std::cerr << "[wc4-export] maafw.log not found\n";
        return false;
    }
    auto run = parse_log(log_path, mode);
    // Match the renderer's raw-ID fallback only when the catalog itself is unavailable.
    auto has_hits = [](const auto& catalog, const auto& hits) {
        if (catalog.empty()) return !hits.empty();
        return std::any_of(catalog.begin(), catalog.end(),
                           [&](const auto& item) { return hits.count(item.id) != 0; });
    };
    auto save = [&](const std::string& name, const std::string& text) {
        const auto path = write_output_file(name, text, out_dir);
        if (path.empty()) {
            std::cerr << "[wc4-export] failed to write " << name << std::endl;
            return false;
        }
        std::cout << "[wc4-export] " << path << std::endl;
        return true;
    };

    if (mode == ParseMode::kEliteForces) {
        auto catalog = load_elite_catalog();
        if (!run.elite_finished && !has_hits(catalog, run.elite_levels)) return false;
        return save(report_filename("elite_forces.json", out_dir), build_elite_forces_json(run, catalog));
    }

    auto roster = load_roster();
    if (mode == ParseMode::kGeneralDetails && !has_hits(roster, run.details_by_id)) {
        std::cerr << "[wc4-export] no general details in this scan\n";
        return false;
    }
    if (run.owned_ids.empty() && !run.details_by_id.empty() && mode != ParseMode::kOwnedGenerals) {
        // Only a standalone carousel scan may reuse a previous roster.
        if (mode == ParseMode::kGeneralDetails && run.start_marker == "WC4_GD_Entry") {
            merge_existing_owned_ids(run.owned_ids, roster, out_dir);
        }
        for (const auto& kv : run.details_by_id) run.owned_ids.insert(kv.first);
    }
    if (roster.empty() && !run.owned_ids.empty()) {
        std::cerr << "[wc4-export] WARNING: roster.json not found; falling back to raw general IDs\n";
    }
    auto skills = load_skills_meta();
    if (mode == ParseMode::kOwnedGenerals || mode == ParseMode::kGeneralDetails) {
        if (!run.generals_finished && !has_hits(roster, run.owned_ids)) return false;
        if (mode == ParseMode::kGeneralDetails &&
            std::none_of(run.owned_ids.begin(), run.owned_ids.end(),
                         [&](const auto& id) { return run.details_by_id.count(id) != 0; })) return false;
        return save(
            report_filename("owned_generals.json", out_dir),
            build_owned_generals_json(run, roster, skills));
    }

    auto catalog = load_elite_catalog();
    if (catalog.empty() && !run.elite_levels.empty()) {
        std::cerr << "[wc4-export] WARNING: catalog.json not found; falling back to raw elite unit IDs\n";
    }
    if (!run.hq_level && !has_hits(roster, run.owned_ids) && !has_hits(catalog, run.elite_levels)) {
        std::cerr << "[wc4-export] no Box data in this scan; keeping previous reports\n";
        return false;
    }
    const std::string box_json = build_account_box_json(run, roster, catalog, skills);
    const std::string box_md = build_account_box_md(run, roster, catalog, skills);
    const std::string box_card = build_account_box_card_md(run, roster, catalog, skills);
    const std::string box_json_name = report_filename("account_box.json", out_dir);
    const std::string box_md_name = report_filename("account_box.md", out_dir);
    const std::string box_card_name = report_filename("account_box_card.md", out_dir);
    std::string out_json;
    std::string out_md;
    if (!write_output_pair(
            box_json_name, box_json,
            box_md_name, box_md,
            out_dir, out_json, out_md)) {
        std::cerr << "[wc4-export] failed to write " << box_json_name << " / " << box_md_name << std::endl;
        return false;
    }
    const std::string out_card = write_output_file(box_card_name, box_card, out_dir);
    if (out_card.empty()) {
        std::cerr << "[wc4-export] WARNING: failed to write " << box_card_name << std::endl;
    }
    std::cout << "[wc4-export] " << out_json << " & " << out_md << std::endl;
    return true;
}

#ifndef WC4_EXPORT_CLI_TEST
template <ParseMode Mode>
MaaBool run_export(
    MaaContext*, MaaTaskId, const char*, const char*, const char*, MaaRecoId, const MaaRect*, void*) {
    return export_scan(resolve_log_path(), Mode, "");
}

#ifdef _WIN32
struct WinAgentServerApi {
    HMODULE module = nullptr;
    FnMaaAgentServerRegisterCustomAction register_custom_action = nullptr;
    FnMaaAgentServerStartUp start_up = nullptr;
    FnMaaAgentServerJoin join = nullptr;
    FnMaaAgentServerShutDown shut_down = nullptr;
    FnMaaContextGetHitCount get_hit_count = nullptr;
    FnMaaContextOverridePipeline override_pipeline = nullptr;

    ~WinAgentServerApi() {
        if (module) FreeLibrary(module);
    }

    bool load() {
        std::vector<std::string> dirs;
        wchar_t env_buf[1024];
        const DWORD env_len = GetEnvironmentVariableW(L"MAAFW_BINARY_PATH", env_buf, 1024);
        if (env_len > 0 && env_len < 1024) {
            dirs.push_back(wide_to_utf8(std::wstring(env_buf, env_len)));
        }
        const std::string exe_dir = exe_dir_utf8();
        if (!exe_dir.empty()) {
            dirs.push_back(exe_dir);
            dirs.push_back(exe_dir + "/runtimes/win-x64/native");
            dirs.push_back(exe_dir + "/runtimes/win-arm64/native");
        }
        dirs.push_back("runtimes/win-x64/native");
        dirs.push_back("runtimes/win-arm64/native");

        for (const auto& dir : dirs) {
            const std::string candidate = dir + "/MaaAgentServer.dll";
            if (!file_exists(candidate)) continue;
            SetDllDirectoryW(utf8_to_wide(dir).c_str());
            module = LoadLibraryW(utf8_to_wide(candidate).c_str());
            if (module) break;
        }
        if (!module) {
            module = LoadLibraryW(L"MaaAgentServer.dll");
        }
        if (!module) {
            std::cerr << "[wc4-export] failed to load MaaAgentServer.dll (err="
                      << GetLastError() << ")\n";
            return false;
        }
        register_custom_action = reinterpret_cast<FnMaaAgentServerRegisterCustomAction>(
            reinterpret_cast<void*>(GetProcAddress(module, "MaaAgentServerRegisterCustomAction")));
        start_up = reinterpret_cast<FnMaaAgentServerStartUp>(
            reinterpret_cast<void*>(GetProcAddress(module, "MaaAgentServerStartUp")));
        join = reinterpret_cast<FnMaaAgentServerJoin>(
            reinterpret_cast<void*>(GetProcAddress(module, "MaaAgentServerJoin")));
        shut_down = reinterpret_cast<FnMaaAgentServerShutDown>(
            reinterpret_cast<void*>(GetProcAddress(module, "MaaAgentServerShutDown")));
        get_hit_count = reinterpret_cast<FnMaaContextGetHitCount>(
            reinterpret_cast<void*>(GetProcAddress(module, "MaaContextGetHitCount")));
        override_pipeline = reinterpret_cast<FnMaaContextOverridePipeline>(
            reinterpret_cast<void*>(GetProcAddress(module, "MaaContextOverridePipeline")));
        if (!register_custom_action || !start_up || !join || !shut_down) {
            std::cerr << "[wc4-export] MaaAgentServer.dll missing required exports\n";
            return false;
        }
        return true;
    }
};
#endif

struct CubaLiveSession {
    std::string started_at;
    std::chrono::steady_clock::time_point session_start;
    std::chrono::steady_clock::time_point round_start;
    uint64_t prev_victory_hits = 0;
    uint64_t prev_failure_hits = 0;
    uint64_t prev_fallback_hits = 0;
    int recoveries = 0;
    std::vector<CubaRoundRec> rounds;
};

std::mutex g_cuba_mutex;
std::map<int64_t, CubaLiveSession> g_cuba_sessions;

uint64_t safe_ctx_hit_count(MaaContext* ctx, const char* node, void* trans_arg) {
    if (!ctx || !node) return 0;
    uint64_t cnt = 0;
#ifdef _WIN32
    auto* api = static_cast<WinAgentServerApi*>(trans_arg);
    if (!api || !api->get_hit_count) return 0;
    if (!api->get_hit_count(ctx, node, &cnt)) return 0;
#else
    (void)trans_arg;
    if (!MaaContextGetHitCount(ctx, node, &cnt)) return 0;
#endif
    return cnt;
}

void override_ctx_focus(MaaContext* ctx, const char* node, const std::string& msg, void* trans_arg) {
    if (!ctx || !node) return;
    std::string payload = "{\"" + json_escape(node) +
                          "\":{\"focus\":{\"Node.Action.Succeeded\":\"" +
                          json_escape(msg) + "\"}}}";
#ifdef _WIN32
    auto* api = static_cast<WinAgentServerApi*>(trans_arg);
    if (api && api->override_pipeline) {
        api->override_pipeline(ctx, payload.c_str());
    }
#else
    (void)trans_arg;
    MaaContextOverridePipeline(ctx, payload.c_str());
#endif
}

std::string format_cuba_round_toast(const CubaStatsData& data) {
    int total_rounds = static_cast<int>(data.rounds.size());
    int v = 0, f = 0, sum_sec = 0;
    for (const auto& r : data.rounds) {
        if (r.outcome == "victory") ++v;
        else if (r.outcome == "failure") ++f;
        if (r.duration_sec > 0) sum_sec += r.duration_sec;
    }
    int u = total_rounds - v - f;
    int avg_sec = (total_rounds > 0) ? ((sum_sec + total_rounds / 2) / total_rounds) : 0;
    int last_sec = data.rounds.empty() ? 0 : data.rounds.back().duration_sec;
    return "📊 战报更新：已完成 " + std::to_string(total_rounds) + " 把（" +
           format_wl_clause(v, f, u) + "） | 本把 " + format_duration_cn(last_sec) +
           " | 均耗 " + format_duration_cn(avg_sec) +
           " | 异常自愈 " + std::to_string(std::max(0, data.recoveries)) + " 次";
}

std::string format_cuba_final_toast(const CubaStatsData& data, bool exhausted) {
    int total_rounds = static_cast<int>(data.rounds.size());
    int v = 0, f = 0, sum_sec = 0;
    for (const auto& r : data.rounds) {
        if (r.outcome == "victory") ++v;
        else if (r.outcome == "failure") ++f;
        if (r.duration_sec > 0) sum_sec += r.duration_sec;
    }
    int u = total_rounds - v - f;
    int total_sec = std::max(data.total_duration_sec, sum_sec);
    int avg_sec = (total_rounds > 0) ? ((sum_sec + total_rounds / 2) / total_rounds) : 0;
    if (exhausted) {
        return "⚠️ 1943古巴异常自愈达上限（3次）已安全停止 | 已完成 " +
               std::to_string(total_rounds) + " 把（" + format_wl_clause(v, f, u) +
               "），总耗时 " + format_duration_cn(total_sec) +
               "，均耗 " + format_duration_cn(avg_sec) + "（战报已保存至 cuba_stats.md）";
    }
    return "🏁 1943古巴挂机完成！共 " + std::to_string(total_rounds) + " 把（" +
           format_wl_clause(v, f, u) + "），总耗时 " + format_duration_cn(total_sec) +
           "，均耗 " + format_duration_cn(avg_sec) +
           "，异常自愈 " + std::to_string(std::max(0, data.recoveries)) +
           " 次（战报已保存至 cuba_stats.md）";
}

MaaBool run_cuba_stats(
    MaaContext* context,
    MaaTaskId task_id,
    const char*,
    const char*,
    const char* custom_action_param,
    MaaRecoId,
    const MaaRect*,
    void* trans_arg) {
    std::string param = custom_action_param ? custom_action_param : "";
    std::string event = extract_json_str(param, "event");
    if (event.empty()) event = "finish";

    const auto now_tp = std::chrono::steady_clock::now();
    const uint64_t v_hits = safe_ctx_hit_count(context, "WC4_CubaVictoryBanner", trans_arg);
    const uint64_t f_hits = safe_ctx_hit_count(context, "WC4_CubaFailureBanner", trans_arg);
    const uint64_t fb_hits = safe_ctx_hit_count(context, "WC4_CubaFallbackTapSettlement", trans_arg);
    const uint64_t rec_hits = safe_ctx_hit_count(context, "WC4_CubaRecoverFromError", trans_arg);

    CubaStatsData snapshot;
    bool is_round_end = (event == "round_end");
    bool is_exhausted = (event == "exhausted");

    {
        std::lock_guard<std::mutex> lock(g_cuba_mutex);
        auto it = g_cuba_sessions.find(task_id);
        if (it == g_cuba_sessions.end()) {
            CubaLiveSession fresh;
            fresh.started_at = now_iso();
            fresh.session_start = now_tp;
            fresh.round_start = now_tp;
            fresh.prev_victory_hits = v_hits;
            fresh.prev_failure_hits = f_hits;
            fresh.prev_fallback_hits = fb_hits;
            fresh.recoveries = static_cast<int>(rec_hits);
            it = g_cuba_sessions.emplace(task_id, std::move(fresh)).first;
        }
        CubaLiveSession& sess = it->second;

        if (event == "round_start") {
            sess.round_start = now_tp;
            sess.prev_victory_hits = v_hits;
            sess.prev_failure_hits = f_hits;
            sess.prev_fallback_hits = fb_hits;
            sess.recoveries = static_cast<int>(rec_hits);
            return 1;
        }

        const int total_elapsed = static_cast<int>(
            std::chrono::duration_cast<std::chrono::seconds>(now_tp - sess.session_start).count());
        const std::string ts = now_iso();

        if (is_round_end) {
            uint64_t dv = (v_hits > sess.prev_victory_hits) ? (v_hits - sess.prev_victory_hits) : 0;
            uint64_t df = ((f_hits > sess.prev_failure_hits) ? (f_hits - sess.prev_failure_hits) : 0) +
                          ((fb_hits > sess.prev_fallback_hits) ? (fb_hits - sess.prev_fallback_hits) : 0);
            CubaRoundRec rec;
            rec.round = static_cast<int>(sess.rounds.size()) + 1;
            if (dv > 0) rec.outcome = "victory";
            else if (df > 0) rec.outcome = "failure";
            else rec.outcome = "unknown";
            rec.duration_sec = std::max(0, static_cast<int>(
                std::chrono::duration_cast<std::chrono::seconds>(now_tp - sess.round_start).count()));
            rec.finished_at = ts;
            sess.rounds.push_back(std::move(rec));
            sess.prev_victory_hits = v_hits;
            sess.prev_failure_hits = f_hits;
            sess.prev_fallback_hits = fb_hits;
            sess.recoveries = static_cast<int>(rec_hits);

            snapshot.status = "running";
            snapshot.started_at = sess.started_at;
            snapshot.updated_at = ts;
            snapshot.total_duration_sec = std::max(0, total_elapsed);
            snapshot.recoveries = sess.recoveries;
            snapshot.rounds = sess.rounds;
        } else {
            sess.recoveries = static_cast<int>(rec_hits);
            snapshot.status = is_exhausted ? "recover_exhausted" : "completed";
            snapshot.started_at = sess.started_at;
            snapshot.updated_at = ts;
            snapshot.finished_at = ts;
            snapshot.total_duration_sec = std::max(0, total_elapsed);
            snapshot.recoveries = sess.recoveries;
            snapshot.rounds = sess.rounds;
            g_cuba_sessions.erase(it);
        }
    }

    const std::string j_name = report_filename("cuba_stats.json", "");
    const std::string m_name = report_filename("cuba_stats.md", "");
    std::string out_j, out_m;
    write_output_pair(j_name, build_cuba_stats_json(snapshot), m_name, build_cuba_stats_md(snapshot), "", out_j, out_m);

    if (is_round_end) {
        override_ctx_focus(context, "WC4_CubaRoundStatsToast", format_cuba_round_toast(snapshot), trans_arg);
    } else {
        const char* target = is_exhausted ? "WC4_CubaRecoverExhausted" : "WC4_CubaLoopDone";
        override_ctx_focus(context, target, format_cuba_final_toast(snapshot, is_exhausted), trans_arg);
    }
    return 1;
}
#endif

}  // namespace

#ifdef WC4_EXPORT_CLI_TEST
int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: wc4_export_cli <maafw.log> <out_dir> [box|generals|details|elite|cuba]\n";
        return 2;
    }
    const std::string arg = (argc >= 4) ? argv[3] : "box";
    if (arg == "cuba") {
        return export_cuba_log_stats(argv[1], argv[2]) ? 0 : 1;
    }
    ParseMode mode = ParseMode::kLatestAny;
    if (arg == "generals") mode = ParseMode::kOwnedGenerals;
    else if (arg == "details") mode = ParseMode::kGeneralDetails;
    else if (arg == "elite") mode = ParseMode::kEliteForces;
    else if (arg != "box") return 2;
    return export_scan(argv[1], mode, argv[2]) ? 0 : 1;
}
#else
int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "[wc4-export] missing MaaAgentServer socket identifier arg\n";
        return 2;
    }
    const char* identifier = argv[argc - 1];
#ifdef _WIN32
    WinAgentServerApi api;
    if (!api.load()) return 1;
    api.register_custom_action("WC4_ExportOwnedGenerals", &run_export<ParseMode::kOwnedGenerals>, nullptr);
    api.register_custom_action("WC4_ExportGeneralDetails", &run_export<ParseMode::kGeneralDetails>, nullptr);
    api.register_custom_action("WC4_ExportEliteForces", &run_export<ParseMode::kEliteForces>, nullptr);
    api.register_custom_action("WC4_ExportAccountBox", &run_export<ParseMode::kLatestAny>, nullptr);
    api.register_custom_action("WC4_CubaStatsReport", &run_cuba_stats, &api);

    if (!api.start_up(identifier)) {
        std::cerr << "[wc4-export] MaaAgentServerStartUp failed for identifier=" << identifier << "\n";
        return 1;
    }
    std::cout << "[wc4-export] agent server started: " << identifier << std::endl;
    api.join();
    api.shut_down();
#else
    MaaAgentServerRegisterCustomAction("WC4_ExportOwnedGenerals", &run_export<ParseMode::kOwnedGenerals>, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_ExportGeneralDetails", &run_export<ParseMode::kGeneralDetails>, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_ExportEliteForces", &run_export<ParseMode::kEliteForces>, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_ExportAccountBox", &run_export<ParseMode::kLatestAny>, nullptr);
    MaaAgentServerRegisterCustomAction("WC4_CubaStatsReport", &run_cuba_stats, nullptr);

    if (!MaaAgentServerStartUp(identifier)) {
        std::cerr << "[wc4-export] MaaAgentServerStartUp failed for identifier=" << identifier << "\n";
        return 1;
    }
    std::cout << "[wc4-export] agent server started: " << identifier << std::endl;
    MaaAgentServerJoin();
    MaaAgentServerShutDown();
#endif
    return 0;
}
#endif
