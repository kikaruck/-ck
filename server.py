#!/usr/bin/env python3
"""
抖音小游戏全链路复刻与投放工作台 —— 本地零依赖后端服务 (Python 内置 http.server + sqlite3)
启动方式：python server.py 或双击 启动情报台.bat
"""
import base64
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
BACKUP_KEEP_DAYS = 14
DB_PATH = os.path.join(DATA_DIR, "tracker.db")
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
APP_USER = os.environ.get("APP_USER", "admin")
APP_PASS = os.environ.get("APP_PASS", "")

DEFAULT_UNITY_CHECKLIST = [
    {"id": "u1", "group": "Unity WebGL 体积与内存红线", "text": "开启 IL2CPP + Strip Engine Code（Medium/High）裁剪未用模块", "done": False},
    {"id": "u2", "group": "Unity WebGL 体积与内存红线", "text": "首包体积 ≤ 4MB，大资源走 Addressables / AssetBundle 远程 CDN 分包", "done": False},
    {"id": "u3", "group": "Unity WebGL 体积与内存红线", "text": "纹理统一压缩（ASTC / 降分辨率），音频降码率，严控 iOS 内存峰值防闪退", "done": False},
    {"id": "u4", "group": "Unity WebGL 体积与内存红线", "text": "首屏加载时间 ≤ 3 秒（买量落地页流失率关键指标）", "done": False},
    {"id": "s1", "group": "抖音 StarkSDK 与变现接入", "text": "集成抖音小游戏官方 Unity 转换工具 / StarkSDK 并完成真机调试", "done": False},
    {"id": "s2", "group": "抖音 StarkSDK 与变现接入", "text": "配置激励视频、插屏、Banner 广告位 ID 并验证回调发奖防刷", "done": False},
    {"id": "s3", "group": "抖音 StarkSDK 与变现接入", "text": "接入抖音侧边栏复访奖励与录屏分享（提升次留与自然裂变）", "done": False},
    {"id": "c1", "group": "资质与防同质化过审自检", "text": "资质齐备：IAA 已备软著+主体备案（若含 IAP 需确认版号资质）", "done": False},
    {"id": "c2", "group": "资质与防同质化过审自检", "text": "美术、图标、游戏名称、UI 排版已做原创差异化，避开同质化拒审", "done": False},
    {"id": "c3", "group": "资质与防同质化过审自检", "text": "核心玩法已加入 1～2 处微创新或题材融合，隐私协议与健康提示合规", "done": False},
]


def get_conn():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                snapshot_date TEXT NOT NULL,
                game_id TEXT NOT NULL,
                board_type TEXT NOT NULL DEFAULT 'mini',
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '未分类',
                developer TEXT NOT NULL DEFAULT '未知厂商',
                monetization TEXT NOT NULL DEFAULT '混变',
                stage TEXT NOT NULL DEFAULT '稳健期',
                launch_days INTEGER NOT NULL DEFAULT 30,
                heat INTEGER NOT NULL DEFAULT 0,
                plays INTEGER NOT NULL DEFAULT 0,
                active_creatives INTEGER NOT NULL DEFAULT 0,
                new_creatives_7d INTEGER NOT NULL DEFAULT 0,
                creative_growth INTEGER NOT NULL DEFAULT 0,
                creative_type TEXT NOT NULL DEFAULT '',
                hook TEXT NOT NULL DEFAULT '',
                tags_json TEXT NOT NULL DEFAULT '[]',
                traffic_json TEXT NOT NULL DEFAULT '{"feed":55,"creator":30,"live":15}',
                icon_url TEXT NOT NULL DEFAULT '',
                store_url TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (snapshot_date, game_id)
            );
            CREATE TABLE IF NOT EXISTS watchlist (
                game_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS notes (
                game_id TEXT PRIMARY KEY,
                content TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS custom_creatives (
                cid TEXT PRIMARY KEY,
                game_id TEXT NOT NULL,
                copy TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                hook TEXT NOT NULL DEFAULT '',
                style TEXT NOT NULL DEFAULT '团队录入',
                format TEXT NOT NULL DEFAULT '真实素材',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS projects (
                project_id TEXT PRIMARY KEY,
                game_id TEXT NOT NULL DEFAULT '',
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '未分类',
                monetization TEXT NOT NULL DEFAULT 'IAA',
                clone_cycle TEXT NOT NULL DEFAULT '1-2周',
                clone_grade TEXT NOT NULL DEFAULT 'A',
                stage_idx INTEGER NOT NULL DEFAULT 2,
                status TEXT NOT NULL DEFAULT '体验采集',
                reskin_theme TEXT NOT NULL DEFAULT '',
                gameplay_notes TEXT NOT NULL DEFAULT '',
                ad_points TEXT NOT NULL DEFAULT '',
                capture_links_json TEXT NOT NULL DEFAULT '[]',
                ai_result_json TEXT NOT NULL DEFAULT '{}',
                checklist_json TEXT NOT NULL DEFAULT '[]',
                publish_logs_json TEXT NOT NULL DEFAULT '[]',
                ua_plan_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS project_files (
                file_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                mime TEXT NOT NULL DEFAULT 'image/png',
                rel_path TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ai_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                gemini_key TEXT NOT NULL DEFAULT '',
                gemini_model TEXT NOT NULL DEFAULT 'gemini-2.5-flash',
                llm_base TEXT NOT NULL DEFAULT 'https://api.deepseek.com/v1',
                llm_key TEXT NOT NULL DEFAULT '',
                llm_model TEXT NOT NULL DEFAULT 'deepseek-chat',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS game_ai_eval (
                norm_key TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                theme TEXT NOT NULL DEFAULT '',
                clone_cycle TEXT NOT NULL DEFAULT '',
                clone_grade TEXT NOT NULL DEFAULT '',
                monetization TEXT NOT NULL DEFAULT '',
                comment TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS auth_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                username TEXT NOT NULL DEFAULT 'admin',
                password TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS published_games (
                slug TEXT PRIMARY KEY,
                project_id TEXT NOT NULL DEFAULT '',
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                html_code TEXT NOT NULL,
                published_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS play_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL,
                session_id TEXT NOT NULL DEFAULT '',
                event TEXT NOT NULL,
                data_json TEXT NOT NULL DEFAULT '{}',
                duration_sec INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_play_events_slug ON play_events(slug, created_at);
            CREATE TABLE IF NOT EXISTS play_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL,
                player_name TEXT NOT NULL DEFAULT '匿名玩家',
                region TEXT NOT NULL DEFAULT '全国',
                score INTEGER NOT NULL DEFAULT 0,
                passed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_play_scores_slug ON play_scores(slug, score DESC);
            CREATE TABLE IF NOT EXISTS mcp_trajectories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client TEXT NOT NULL DEFAULT 'mcp',
                tool_name TEXT NOT NULL,
                project_id TEXT NOT NULL DEFAULT '',
                args_json TEXT NOT NULL DEFAULT '{}',
                result_summary TEXT NOT NULL DEFAULT '',
                ok INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS project_builds (
                build_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                html_code TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_project_builds_pid ON project_builds(project_id, version DESC);
            """
        )
        # 兼容旧库自动补列
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(snapshots)").fetchall()}
        for col_name in ("icon_url", "store_url", "summary"):
            if col_name not in cols:
                conn.execute(f"ALTER TABLE snapshots ADD COLUMN {col_name} TEXT NOT NULL DEFAULT ''")
        pcols = {r["name"] for r in conn.execute("PRAGMA table_info(projects)").fetchall()}
        if "mcp_token" not in pcols:
            conn.execute("ALTER TABLE projects ADD COLUMN mcp_token TEXT NOT NULL DEFAULT ''")
        if "project_mode" not in pcols:
            conn.execute("ALTER TABLE projects ADD COLUMN project_mode TEXT NOT NULL DEFAULT 'clone'")
        for r in conn.execute("SELECT project_id FROM projects WHERE mcp_token = '' OR mcp_token IS NULL").fetchall():
            conn.execute("UPDATE projects SET mcp_token = ? WHERE project_id = ?", (f"ax_{uuid.uuid4().hex[:20]}", r["project_id"]))
        bcols = {r["name"] for r in conn.execute("PRAGMA table_info(project_builds)").fetchall()}
        if "user_prompt" not in bcols:
            conn.execute("ALTER TABLE project_builds ADD COLUMN user_prompt TEXT NOT NULL DEFAULT ''")
        if "prev_html" not in bcols:
            conn.execute("ALTER TABLE project_builds ADD COLUMN prev_html TEXT NOT NULL DEFAULT ''")


def list_dates(conn):
    rows = conn.execute(
        "SELECT DISTINCT snapshot_date FROM snapshots ORDER BY snapshot_date DESC"
    ).fetchall()
    return [r["snapshot_date"] for r in rows]


HEAVY_PUBLISHERS = (
    "mihoyo", "hoyoverse", "cognosphere", "米哈游", "tencent", "腾讯", "level infinite", "proxima beta", "tiMi",
    "netease", "网易", "gryphline", "hypergryph", "鹰角", "kuro", "库洛", "papergames", "infold", "叠纸",
    "century games", "点点互动", "lilith", "莉莉丝", "funplus", "趣加", "supercell", "activision", "electronic arts",
    "riot", "krafton", "garena", "square enix", "bandai namco", "sega", "nexon", "netmarble", "ncsoft", "com2us",
    "shift up", "hotta", "完美世界", "西山居", "朝夕光年", "灵犀互娱", "n2e", "kakao games", "smilegate",
    "neowiz", "devsisters", "ubisoft", "take-two", "rockstar", "blizzard", "epic games", "miniclip", "playrix",
    "scopely", "moonton", "沐瞳", "yostar", "悠星", "魔方", "光子", "天美", "琳琅天上", "三七互娱重度",
)
HEAVY_NAMES = (
    "王者", "和平精英", "原神", "星穹铁道", "绝区零", "鸣潮", "明日方舟", "终末地", "星布谷地", "异环", "无限暗示",
    "neverness", "逆水寒", "燕云", "永劫", "梦幻西游", "第五人格", "火影", "英雄联盟", "恋与", "光与夜",
    "崩坏", "尘白", "少女前线", "碧蓝", "妖女精灵", "妖精的尾巴", "伍六七", "金铲铲", "三角洲", "暗区突围",
    "使命召唤", "call of duty", "pubg", "free fire", "genshin", "wuthering", "honkai", "nikke", "妮姬",
    "arknights", "blue archive", "魔灵召唤", "七骑士", "棕色尘埃", "cookierun", "美少女战士", "fc 足球", "创造球会",
    "efootball", "mobile legends", "clash of clans", "clash royale", "brawl stars", "元气骑士前传",
    "grand theft auto", "elden ring", "黑神话", "counter-strike", "apex", "dota",
)


def classify_game(btype, name, category, summary, launch_days, price_cny=None, developer=""):
    blob = f"{name} {category} {summary}"
    rules = [
        ("消除/找茬", ("消除", "消消", "找茬", "找一找", "整理", "收纳", "合成", "连连看", "三消", "大鹅", "羊了个羊", "麻将", "方块", "拧螺丝", "解谜", "益智"), "1-2周", "IAA"),
        ("模拟经营", ("经营", "餐厅", "超市", "百货", "农场", "花园", "小镇", "大东家", "开店", "咖啡", "厨房", "模拟器", "Simulator", "Tycoon"), "1-2周", "IAA"),
        ("塔防割草", ("塔防", "僵尸", "割草", "肉鸽", "Roguelike", "幸存者", "Survivor", "防守", "保卫", "弹幕"), "1-2月", "混变"),
        ("放置卡牌", ("放置", "挂机", "卡牌", "修仙", "砍树", "咸鱼", "开箱", "养成", "回合"), "1-2月", "混变"),
        ("策略SLG", ("冬日", "生存", "策略", "三国", "帝国", "蚁国", "战争", "自走棋", "金铲铲", "SLG"), "1-2月", "IAP"),
        ("派对休闲", ("派对", "蛋仔", "跑酷", "黑洞", "吞噬", "跳一跳", "桌球", "台球", "台球", "休闲", "街机", "弹珠", "清洁", "停车", "解环", "收杂物", "火锅", "射箭", "一箭", "挪车", "拼图", "画线", "解压"), "1-2周", "IAA"),
        ("棋牌桌游", ("斗地主", "麻将", "象棋", "围棋", "扑克", "掼蛋", "棋牌", "五子棋"), "1-2周", "混变"),
        ("射击FPS", ("射击", "枪战", "精英", "三角洲", "暗区", "吃鸡", "狙击", "FPS", "Counter-Strike", "PUBG"), "重度不建议", "IAP"),
        ("重度竞技/RPG", ("王者", "原神", "星穹铁道", "鸣潮", "逆水寒", "燕云", "永劫", "梦幻西游", "第五人格", "火影", "英雄联盟", "恋与", "开放世界", "MMO"), "重度不建议", "IAP"),
    ]
    matched_cat = category if category and category not in ("游戏", "小游戏", "Google Play 游戏", "Steam 游戏", "综合游戏") else "未归类"
    cycle = "1-2月"
    mon = "买断制" if (btype == "steam" and price_cny and price_cny > 0) else ("IAA" if btype in ("douyin", "wechat", "tiktok") else "混变")

    matched_label = None
    for label, kws, cyc, default_mon in rules:
        if any(k.lower() in blob.lower() for k in kws):
            matched_cat = label
            matched_label = label
            cycle = cyc
            if btype != "steam":
                mon = default_mon
            break

    # 大厂 / 重度名单：只要不是轻度玩法（1-2周），一律标为重度不建议
    low_name = name.lower()
    low_dev = str(developer or "").lower()
    heavy_hit = any(k.lower() in low_name for k in HEAVY_NAMES) or any(p.lower() in low_dev for p in HEAVY_PUBLISHERS)
    if heavy_hit and cycle != "1-2周":
        cycle = "重度不建议"
        if matched_label is None:
            matched_cat = "大厂重度"
        if btype != "steam":
            mon = "IAP"

    if cycle == "重度不建议":
        grade = "C"
    elif cycle == "1-2周":
        grade = "S" if launch_days <= 90 else "A"
    elif matched_label is None:
        # 识别不出玩法时不乱给 A，标为待评估
        cycle, grade = "待评估", "B"
    else:
        grade = "A" if launch_days <= 90 else "B"

    return matched_cat, cycle, grade, mon


def fetch_apple_cn_chart(kind="free", limit=50):
    feed = "topfreeapplications" if kind == "free" else "topgrossingapplications"
    url = f"https://itunes.apple.com/cn/rss/{feed}/limit={limit}/genre=6014/json"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    entries = data.get("feed", {}).get("entry", []) or []
    now = datetime.now()
    items = []
    for idx, e in enumerate(entries):
        name = (e.get("im:name") or {}).get("label", "").strip()
        if not name:
            continue
        dev = (e.get("im:artist") or {}).get("label", "未知厂商").strip()
        raw_cat = ((e.get("category") or {}).get("attributes") or {}).get("label", "游戏").strip()
        imgs = e.get("im:image") or []
        icon_url = imgs[-1].get("label", "") if imgs else ""
        links = e.get("link")
        store_url = ""
        if isinstance(links, list) and links:
            store_url = (links[0].get("attributes") or {}).get("href", "")
        elif isinstance(links, dict):
            store_url = (links.get("attributes") or {}).get("href", "")
        summary = ((e.get("summary") or {}).get("label") or "").strip()[:300]
        rel_str = ((e.get("im:releaseDate") or {}).get("label") or "")[:10]
        launch_days = 30
        if rel_str:
            try:
                launch_days = max(1, (now - datetime.strptime(rel_str, "%Y-%m-%d")).days)
            except Exception:
                pass
        app_id = ((e.get("id") or {}).get("attributes") or {}).get("im:id") or f"{idx}_{name}"
        cat, _, _, mon = classify_game("appstore", name, raw_cat, summary, launch_days)
        stage = "起量期" if launch_days <= 45 else ("放量期" if idx < 15 else "稳健期")
        score = max(10, 101 - idx)
        items.append(
            {
                "id": f"appstore_{kind}_{app_id}",
                "type": "appstore",
                "name": name,
                "category": cat,
                "developer": dev,
                "monetization": mon,
                "stage": stage,
                "launchDays": launch_days,
                "heat": score,
                "plays": 0,
                "activeCreatives": 0,
                "newCreatives7d": 0,
                "creativeGrowth": 0,
                "creativeType": "App Store 中国区实时榜",
                "hook": summary[:90] + ("…" if len(summary) > 90 else "") if summary else "点击右侧去抖音/巨量创意查看真实买量视频",
                "tags": ["App Store", "免费榜" if kind == "free" else "畅销榜"],
                "iconUrl": icon_url,
                "storeUrl": store_url,
                "summary": summary,
            }
        )
    return items


def fetch_gravity_rank(platform="douyin"):
    """抓取引力引擎公开小游戏排行榜（官方公开展示各榜前20名，无需登录）。"""
    import html as htmllib

    url = f"https://rank.gravity-engine.com/{platform}/day/"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        page = resp.read().decode("utf-8", "ignore")

    m = re.search(r'<script id="rank-structured-data"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        raise ValueError("未找到榜单数据，页面结构可能已变更")
    ld = json.loads(m.group(1))
    lists = []
    for lst in ld.get("mainEntity", []) or []:
        lname = str(lst.get("name") or "").split("·")[-1].strip() or "榜单"
        if platform == "tiktok" and "短剧" in lname:
            continue
        names = [str(x.get("name") or "").strip() for x in (lst.get("itemListElement") or [])]
        lists.append((lname, [n for n in names if n]))

    # 从页面正文提取图标 / 一句话描述 / 发行商
    detail = {}
    for nm in re.finditer(r'class="rank-app-name[^"]*" title="([^"]+)"', page):
        name = htmllib.unescape(nm.group(1)).strip()
        if name in detail:
            continue
        before = page[max(0, nm.start() - 2500): nm.start()]
        after = page[nm.end(): nm.end() + 2500]
        icons = re.findall(r'<img alt="' + re.escape(nm.group(1)) + r'"[^>]*src="(https?://[^"]+)"', before)
        desc_m = re.search(r'class="rank-app-description[^"]*"[^>]*>\s*(.*?)\s*</div>', after, re.S)
        pub_m = re.search(r'class="app-publisher[^"]*"[^>]*title="([^"]+)"', after)
        desc = htmllib.unescape(desc_m.group(1)).strip().strip('"') if desc_m else ""
        if desc_m and 'rank-app-name' in after[: desc_m.start()]:
            desc = ""
        detail[name] = {
            "icon": icons[-1] if icons else "",
            "desc": desc,
            "publisher": htmllib.unescape(pub_m.group(1)).strip() if pub_m else "",
        }

    merged = {}
    for li, (lname, names) in enumerate(lists):
        for pos, name in enumerate(names, start=1):
            g = merged.setdefault(name, {"tags": [], "heat": 0})
            g["tags"].append(f"{lname}#{pos}")
            score = (200 if li == 0 else 120 if li == 1 else 90) - pos
            g["heat"] = max(g["heat"], score)

    label = {"douyin": "抖音", "wechat": "微信", "tiktok": "TikTok"}.get(platform, platform)
    items = []
    for name, g in merged.items():
        d = detail.get(name, {})
        desc = d.get("desc", "")
        cat, _, _, mon = classify_game(platform, name, "小游戏", desc, 30)
        new_flag = any(t.startswith("新游榜") for t in g["tags"])
        items.append(
            {
                "id": f"{platform}_{name}",
                "type": platform,
                "name": name,
                "category": cat,
                "developer": d.get("publisher") or f"{label}小游戏",
                "monetization": mon,
                "stage": "起量期" if new_flag else "放量期",
                "launchDays": 14 if new_flag else 60,
                "heat": g["heat"],
                "plays": 0,
                "activeCreatives": 0,
                "newCreatives7d": 0,
                "creativeGrowth": 0,
                "creativeType": f"{label}小游戏 · 引力引擎公开日榜",
                "hook": desc or " / ".join(g["tags"]),
                "tags": g["tags"],
                "iconUrl": d.get("icon", ""),
                "storeUrl": url,
                "summary": (desc + "  " if desc else "") + "在榜：" + "、".join(g["tags"]),
            }
        )
    return items


def fetch_google_play_featured(gl="US"):
    """抓取 Google Play 游戏首页（公开页面）上展示的游戏。注意：这是首页推荐位，不是下载量排行。"""
    import html as htmllib

    url = f"https://play.google.com/store/games?hl=zh-CN&gl={gl}"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=25) as resp:
        page = resp.read().decode("utf-8", "ignore")

    items, seen = [], set()
    for m in re.finditer(r'<a [^>]*href="[^"]*/store/apps/details\?id=([a-zA-Z0-9_\.]+)[^"]*"[^>]*>', page):
        pkg = m.group(1)
        if pkg in seen:
            continue
        block = page[m.end(): m.end() + 3000].split("</a>")[0]
        name = ""
        t = re.search(r'<div title="([^"]{1,80})"', block)
        if t:
            name = htmllib.unescape(t.group(1)).strip()
        if not name:
            a = re.search(r'alt="图标图片“([^”]{1,80})”"', block)
            if a:
                name = htmllib.unescape(a.group(1)).strip()
        spans = [htmllib.unescape(s).strip() for s in re.findall(r'<span[^>]*>([^<]{1,80})</span>', block)]
        spans = [s for s in spans if s and s != "•"]
        if not name and spans:
            name = spans[0]
        if not name:
            continue
        dev = "Google Play"
        raw_cat = "Google Play 游戏"
        if spans and spans[0] == name and len(spans) > 1 and "岁" not in spans[1]:
            dev = spans[1]
        GP_GENRES = ("街机", "卡牌", "策略", "角色扮演", "动作", "休闲", "益智", "模拟", "体育", "竞速", "冒险", "文字", "音乐", "桌面", "家庭聚会", "棋类", "问答", "字词", "教育", "赌场")
        if dev in GP_GENRES:
            raw_cat, dev = dev, "Google Play"
        rating_m = re.search(r'获评 ([0-9.]+) 颗星', block)
        icon_m = re.search(r'<img src="(https://play-lh\.googleusercontent\.com/[^"]+)"', block)
        seen.add(pkg)
        idx = len(items)
        cat, _, _, mon = classify_game("googleplay", name, raw_cat, "", 60)
        icon = icon_m.group(1) if icon_m else ""
        if icon:
            icon = re.sub(r"=(s|w)\d+[^\"]*-rw$", "=s128-rw", icon)
        rating_txt = f" · 评分 {rating_m.group(1)}" if rating_m else ""
        items.append({
            "id": f"googleplay_{pkg}",
            "type": "googleplay",
            "name": name,
            "category": cat,
            "developer": dev,
            "monetization": mon,
            "stage": "放量期",
            "launchDays": 60,
            "heat": max(10, 150 - idx),
            "plays": 0,
            "activeCreatives": 0,
            "newCreatives7d": 0,
            "creativeGrowth": 0,
            "creativeType": f"Google Play 游戏首页推荐（{gl}）",
            "hook": f"Google Play {gl} 区游戏首页第 {idx + 1} 个推荐位{rating_txt}",
            "tags": [f"首页推荐#{idx + 1}", f"{gl}区"],
            "iconUrl": icon,
            "storeUrl": f"https://play.google.com/store/apps/details?id={pkg}",
            "summary": f"包名：{pkg}。来自 Google Play {gl} 区游戏首页公开推荐位（编辑精选，非下载量排行）。",
        })
    return items


def fetch_steam_chart():
    url = "https://store.steampowered.com/api/featuredcategories/?cc=cn&l=schinese"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    seen = set()
    items = []
    buckets = [
        ("热销榜", (data.get("top_sellers") or {}).get("items") or []),
        ("热门新品", (data.get("new_releases") or {}).get("items") or []),
        ("特惠热榜", (data.get("specials") or {}).get("items") or []),
    ]
    rank_idx = 0
    for tag_name, arr in buckets:
        for it in arr:
            aid = it.get("id")
            name = str(it.get("name") or "").strip()
            if not aid or not name or aid in seen:
                continue
            seen.add(aid)
            final_cents = it.get("final_price") or 0
            price_cny = round(final_cents / 100.0, 2) if final_cents else 0
            price_label = "免费游玩" if price_cny == 0 else f"¥{price_cny:g}"
            disc = it.get("discount_percent") or 0
            if disc:
                price_label += f" (-{disc}%)"
            cat, _, _, mon = classify_game("steam", name, "Steam 游戏", tag_name, 30, price_cny)
            items.append(
                {
                    "id": f"steam_{aid}",
                    "type": "steam",
                    "name": name,
                    "category": cat,
                    "developer": f"Steam · {price_label}",
                    "monetization": "免费游玩" if price_cny == 0 else "买断制",
                    "stage": "起量期" if tag_name == "热门新品" else "放量期",
                    "launchDays": 14 if tag_name == "热门新品" else 90,
                    "heat": max(10, 100 - rank_idx),
                    "plays": 0,
                    "activeCreatives": 0,
                    "newCreatives7d": 0,
                    "creativeGrowth": 0,
                    "creativeType": f"Steam {tag_name}",
                    "hook": f"Steam {tag_name} · {price_label}（可关注独立/轻度玩法移植小游戏）",
                    "tags": ["Steam", tag_name, price_label],
                    "iconUrl": it.get("header_image") or it.get("large_capsule_image") or "",
                    "storeUrl": f"https://store.steampowered.com/app/{aid}/",
                    "summary": f"Steam 实时{tag_name}在榜游戏，当前国区售价：{price_label}。",
                }
            )
            rank_idx += 1
    return items


SIGNAL_BOARDS = ("appstore", "appstore_grossing", "googleplay", "steam", "douyin", "wechat", "tiktok")
BOARD_LABEL = {"appstore": "iOS", "appstore_grossing": "iOS畅销", "googleplay": "GP", "steam": "Steam", "douyin": "抖音", "wechat": "微信", "tiktok": "TikTok"}
POP_LISTS = ("热门榜", "人气榜", "畅玩榜")


def norm_name(name):
    s = str(name or "").lower()
    s = re.split(r"\s+[-—–|]\s+", s)[0]
    s = re.sub(r"[\s:：·\-—_()（）!！?？,，.。'’\"“”《》【】\[\]™®]", "", s)
    return s


def board_rank_map(conn, board, date, cache):
    key = (board, date)
    if key not in cache:
        rows = conn.execute(
            "SELECT game_id, name FROM snapshots WHERE snapshot_date = ? AND board_type = ? ORDER BY heat DESC",
            (date, board),
        ).fetchall()
        cache[key] = {r["game_id"]: (i + 1, r["name"]) for i, r in enumerate(rows)}
    return cache[key]


def parse_list_ranks(tags):
    out = {}
    for t in tags or []:
        m = re.match(r"^(.+?)#(\d+)$", str(t))
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def enrich_signals(conn, board, target_date, items, compare_days=1):
    """给榜单补充立项信号：排名趋势、在榜天数、最高名次、新进榜、跨平台验证、变现信号。"""
    cache = {}
    bdates = [r[0] for r in conn.execute(
        "SELECT DISTINCT snapshot_date FROM snapshots WHERE board_type = ? AND snapshot_date <= ? ORDER BY snapshot_date DESC",
        (board, target_date),
    ).fetchall()]
    prev_date = bdates[1] if len(bdates) > 1 else None
    cmp_date = None
    if len(bdates) > 1:
        if compare_days <= 1:
            cmp_date = prev_date
        else:
            t = datetime.strptime(target_date, "%Y-%m-%d")
            cands = [d for d in bdates[1:] if (t - datetime.strptime(d, "%Y-%m-%d")).days >= compare_days]
            cmp_date = cands[0] if cands else bdates[-1]
    cmp_gap = (datetime.strptime(target_date, "%Y-%m-%d") - datetime.strptime(cmp_date, "%Y-%m-%d")).days if cmp_date else 0

    hist_dates = list(reversed(bdates[:7]))
    hist_maps = {d: board_rank_map(conn, board, d, cache) for d in hist_dates}
    cmp_map = board_rank_map(conn, board, cmp_date, cache) if cmp_date else {}
    prev_map = board_rank_map(conn, board, prev_date, cache) if prev_date else {}

    # 在榜天数 & 历史最高名次（全部历史）
    day_count, best_rank = {}, {}
    for d in bdates:
        for gid, (rk, _) in board_rank_map(conn, board, d, cache).items():
            day_count[gid] = day_count.get(gid, 0) + 1
            best_rank[gid] = min(best_rank.get(gid, 9999), rk)

    # 其它平台同日（或最近一天）的名字索引
    cross_idx = {}
    for ob in SIGNAL_BOARDS:
        if ob == board:
            continue
        od = conn.execute(
            "SELECT max(snapshot_date) FROM snapshots WHERE board_type = ? AND snapshot_date <= ?", (ob, target_date)
        ).fetchone()[0]
        if not od:
            continue
        idx = {}
        for gid, (rk, nm) in board_rank_map(conn, ob, od, cache).items():
            n = norm_name(nm)
            if n and n not in idx:
                idx[n] = rk
        cross_idx[ob] = idx

    def find_cross(n, idx):
        if n in idx:
            return idx[n]
        if len(n) >= 3:
            for k, rk in idx.items():
                if len(k) >= 3 and (k.startswith(n) or n.startswith(k)):
                    return rk
        return None

    # 加载本地 AI 评估永久缓存
    ai_eval_map = {
        r["norm_key"]: dict(r)
        for r in conn.execute("SELECT * FROM game_ai_eval").fetchall()
    }

    for it in items:
        gid = it["id"]
        ranks = [hist_maps[d][gid][0] for d in hist_dates if gid in hist_maps[d]]
        it["rankHistory"] = ranks
        it["trend"] = [101 - r for r in ranks] if len(ranks) > 1 else [101 - it["rank"]] * 2
        if cmp_date:
            it["change"] = (cmp_map[gid][0] - it["rank"]) if gid in cmp_map else None
        else:
            it["change"] = 0
        it["isNewEntry"] = bool(prev_date) and gid not in prev_map
        # 新品：用平台自带的真实信息判断，首日就有数据
        tags_now = it.get("tags") or []
        if board in ("appstore", "appstore_grossing"):
            it["isNewProduct"] = (it.get("launchDays") or 999) <= 60
            it["newReason"] = f"上线 {it.get('launchDays')} 天" if it["isNewProduct"] else ""
        elif board == "steam":
            it["isNewProduct"] = "热门新品" in tags_now
            it["newReason"] = "Steam 热门新品" if it["isNewProduct"] else ""
        elif board in ("douyin", "wechat"):
            nl = next((t for t in tags_now if str(t).startswith("新游榜")), "")
            it["isNewProduct"] = bool(nl)
            it["newReason"] = nl
        else:
            it["isNewProduct"], it["newReason"] = False, ""
        it["daysOnChart"] = day_count.get(gid, 1)
        it["bestRank"] = best_rank.get(gid, it["rank"])

        n = norm_name(it["name"])
        # 优先使用 AI 评估缓存覆盖粗略关键词归类
        ev = ai_eval_map.get(n)
        if ev:
            if ev.get("category"):
                it["category"] = ev["category"]
            if ev.get("clone_cycle"):
                it["cloneCycle"] = ev["clone_cycle"]
            if ev.get("clone_grade"):
                it["cloneGrade"] = ev["clone_grade"]
            if ev.get("monetization") and board != "steam":
                it["monetization"] = ev["monetization"]
            it["aiTheme"] = ev.get("theme", "")
            it["aiComment"] = ev.get("comment", "")
            it["aiEvaluated"] = True
        else:
            it["aiTheme"] = ""
            it["aiComment"] = ""
            it["aiEvaluated"] = False

        cross = []
        for ob, idx in cross_idx.items():
            rk = find_cross(n, idx) if n else None
            if rk:
                cross.append({"board": ob, "label": BOARD_LABEL.get(ob, ob), "rank": rk})
        it["cross"] = cross

        # 跨平台搬运套利判断：可复刻(S/A级)且在目标平台尚未出现
        cross_boards = {c["board"] for c in cross}
        it["arbitrage"] = ""
        if it.get("cloneGrade") in ("S", "A"):
            if board in ("wechat", "appstore", "googleplay", "steam") and "douyin" not in cross_boards:
                it["arbitrage"] = "抖音空窗"
            elif board == "douyin" and "wechat" not in cross_boards:
                it["arbitrage"] = "微信空窗"

        # 变现信号：人气榜 vs 畅销榜
        lr = parse_list_ranks(it.get("tags"))
        pop = None
        gross = lr.get("畅销榜")
        for k in POP_LISTS:
            if k in lr:
                pop = lr[k] if pop is None else min(pop, lr[k])
        if board in ("appstore", "googleplay"):
            pop = it["rank"]
            g2 = next((c["rank"] for c in cross if c["board"] == "appstore_grossing"), None)
            gross = g2
        if board == "steam":
            price = str(it.get("developer") or "").replace("Steam · ", "")
            sig = {"label": "买断 " + price if "¥" in price else "免费游玩", "level": "mid"}
        elif pop and gross:
            sig = {"label": "量收双优", "level": "high"}
        elif gross:
            sig = {"label": "强付费", "level": "high"}
        elif pop and board in ("douyin", "wechat"):
            sig = {"label": "偏广告变现", "level": "mid"}
        elif pop:
            sig = {"label": "未进畅销榜", "level": "low"}
        else:
            sig = {"label": "新品观察" if "新游榜" in lr else "—", "level": "low"}
        sig["pop"], sig["gross"] = pop, gross
        if board in ("appstore", "googleplay"):
            sig["grossLabel"] = "iOS畅销"
            if sig["label"] == "未进畅销榜":
                sig["label"] = "未进iOS畅销榜"
        if "新游榜" in lr:
            sig["newList"] = lr["新游榜"]
        it["monetSignal"] = sig

    # 提炼本榜最值得关注的 3 个重点机会（零废话，直接给标的）
    opps = []
    used = set()
    def pick_opp(tag, pred, sort_key, reason_fn):
        cands = [x for x in items if x["id"] not in used and pred(x)]
        if not cands:
            return
        cands.sort(key=sort_key)
        g = cands[0]
        used.add(g["id"])
        opps.append({"tag": tag, "gameId": g["id"], "name": g["name"], "iconUrl": g.get("iconUrl", ""), "reason": reason_fn(g)})

    pick_opp(
        "飙升 / 新品轻度",
        lambda x: x.get("cloneGrade") in ("S", "A") and (x.get("isNewEntry") or (x.get("change") or 0) > 0 or x.get("isNewProduct")),
        lambda x: (0 if x.get("isNewEntry") else 1, -(x.get("change") or 0), x["rank"]),
        lambda x: f"#{x['rank']} · {x.get('cloneGrade')}级 · " + ("新进榜" if x.get("isNewEntry") else (f"涨{x['change']}名" if (x.get("change") or 0) > 0 else (x.get("newReason") or "新品"))),
    )
    pick_opp(
        "跨平台搬运机会",
        lambda x: bool(x.get("arbitrage")),
        lambda x: (0 if x.get("cloneGrade") == "S" else 1, x["rank"]),
        lambda x: f"#{x['rank']} · {x['arbitrage']} · {x.get('category')} ({x.get('cloneCycle')})",
    )
    pick_opp(
        "量收双优可复刻",
        lambda x: x.get("cloneGrade") in ("S", "A") and (x.get("monetSignal") or {}).get("label") == "量收双优",
        lambda x: (0 if x.get("cloneGrade") == "S" else 1, x["rank"]),
        lambda x: f"#{x['rank']} · {x.get('cloneGrade')}级 · 畅销#{(x.get('monetSignal') or {}).get('gross') or '-'}",
    )

    return {"compareDate": cmp_date, "compareGap": cmp_gap, "historyDays": len(bdates), "opportunities": opps}


def get_game_history(conn, board, game_id, days=30):
    bdates = [r[0] for r in conn.execute(
        "SELECT DISTINCT snapshot_date FROM snapshots WHERE board_type = ? ORDER BY snapshot_date DESC LIMIT ?",
        (board, days),
    ).fetchall()]
    bdates = list(reversed(bdates))
    cache = {}
    pts = []
    for d in bdates:
        rmap = board_rank_map(conn, board, d, cache)
        if game_id in rmap:
            pts.append({"date": d, "rank": rmap[game_id][0]})
    ranks = [p["rank"] for p in pts]
    return {
        "ok": True,
        "gameId": game_id,
        "board": board,
        "points": pts,
        "daysOnChart": len(pts),
        "bestRank": min(ranks) if ranks else None,
        "worstRank": max(ranks) if ranks else None,
        "latestRank": ranks[-1] if ranks else None,
        "changeTotal": (ranks[0] - ranks[-1]) if len(ranks) >= 2 else 0,
    }


def build_rankings(conn, board_type, req_date, compare_days=1):
    dates = list_dates(conn)
    if not dates:
        return {"empty": True, "availableDates": [], "list": []}

    target_date = req_date if req_date in dates else dates[0]
    date_idx = dates.index(target_date)
    prev_date = dates[date_idx + 1] if date_idx + 1 < len(dates) else None

    PLATFORMS = ("appstore", "googleplay", "steam", "douyin", "wechat", "tiktok", "mini", "app")
    if board_type in PLATFORMS:
        rows = conn.execute(
            "SELECT * FROM snapshots WHERE snapshot_date = ? AND board_type = ?",
            (target_date, board_type),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM snapshots WHERE snapshot_date = ?", (target_date,)
        ).fetchall()

    prev_map = {}
    if prev_date:
        q = (
            "SELECT * FROM snapshots WHERE snapshot_date = ? AND board_type = ? ORDER BY heat DESC"
            if board_type in PLATFORMS
            else "SELECT * FROM snapshots WHERE snapshot_date = ? ORDER BY heat DESC"
        )
        args = (prev_date, board_type) if board_type in PLATFORMS else (prev_date,)
        for idx, pr in enumerate(conn.execute(q, args).fetchall()):
            prev_map[pr["game_id"]] = {"rank": idx + 1, "row": pr}

    hist_dates = list(reversed(dates[date_idx : date_idx + 7]))
    trend_map = {}
    if hist_dates:
        ph = ",".join("?" for _ in hist_dates)
        h_rows = conn.execute(
            f"SELECT snapshot_date, game_id, heat FROM snapshots WHERE snapshot_date IN ({ph})",
            hist_dates,
        ).fetchall()
        by_gd = {}
        for hr in h_rows:
            by_gd.setdefault(hr["game_id"], {})[hr["snapshot_date"]] = hr["heat"]
        for gid, dmap in by_gd.items():
            vals = [dmap.get(d) for d in hist_dates if d in dmap]
            trend_map[gid] = [vals[0], vals[0]] if len(vals) == 1 else vals

    items = []
    for r in rows:
        gid = r["game_id"]
        try:
            tags = json.loads(r["tags_json"] or "[]")
        except Exception:
            tags = []
        try:
            traffic = json.loads(r["traffic_json"] or '{"feed":55,"creator":30,"live":15}')
        except Exception:
            traffic = {"feed": 55, "creator": 30, "live": 15}

        active_c = r["active_creatives"]
        new_c = r["new_creatives_7d"]
        growth = r["creative_growth"]
        is_new = False
        if prev_date:
            if gid not in prev_map:
                is_new = True
            else:
                pa = prev_map[gid]["row"]["active_creatives"]
                if pa > 0 and active_c != pa:
                    diff = active_c - pa
                    growth = round((diff / pa) * 100)
                    if new_c == 0 and diff > 0:
                        new_c = diff

        cat_out, cycle, grade, _ = classify_game(
            r["board_type"], r["name"], r["category"], r["summary"] if "summary" in r.keys() else "", r["launch_days"],
            developer=r["developer"],
        )
        items.append(
            {
                "id": gid,
                "type": r["board_type"],
                "name": r["name"],
                "category": cat_out,
                "developer": r["developer"],
                "tags": tags,
                "monetization": r["monetization"],
                "launchDays": r["launch_days"],
                "stage": r["stage"],
                "cloneCycle": cycle,
                "cloneGrade": grade,
                "heat": r["heat"],
                "plays": r["plays"],
                "activeCreatives": active_c,
                "newCreatives7d": new_c,
                "creativeGrowth": growth,
                "traffic": traffic,
                "creativeType": r["creative_type"] or "真实追踪数据",
                "hook": r["hook"] or "待补充拆解",
                "iconUrl": r["icon_url"] if "icon_url" in r.keys() else "",
                "storeUrl": r["store_url"] if "store_url" in r.keys() else "",
                "summary": r["summary"] if "summary" in r.keys() else "",
                "creatives": [],
                "trend": trend_map.get(gid, [r["heat"], r["heat"]]),
                "isNew": is_new or r["launch_days"] <= 30,
                "desc": (r["summary"] if "summary" in r.keys() and r["summary"] else f"本地真实追踪数据 · 快照日期 {target_date}"),
            }
        )

    if board_type == "rising":
        items.sort(key=lambda x: (x["creativeGrowth"], x["heat"]), reverse=True)
    else:
        items.sort(key=lambda x: x["heat"], reverse=True)

    for idx, item in enumerate(items):
        item["rank"] = idx + 1
        item["change"] = prev_map[item["id"]]["rank"] - item["rank"] if (prev_date and item["id"] in prev_map) else 0

    meta = {}
    if board_type in SIGNAL_BOARDS and items:
        meta = enrich_signals(conn, board_type, target_date, items, compare_days)

    return {
        "empty": False,
        "mock": False,
        "real": True,
        "snapshotDate": target_date,
        "prevDate": prev_date,
        "availableDates": dates,
        "updatedAt": datetime.now().isoformat(),
        "list": items,
        **meta,
    }


def upsert_items(conn, snapshot_date, board_type, items):
    now = datetime.now().isoformat()
    count = 0
    for it in items:
        name = str(it.get("name", "")).strip()
        if not name:
            continue
        btype = it.get("type") or board_type or "mini"
        gid = it.get("id") or f"{btype}_{name}"
        tags = it.get("tags") if isinstance(it.get("tags"), list) else []
        traffic = it.get("traffic") if isinstance(it.get("traffic"), dict) else {"feed": 55, "creator": 30, "live": 15}
        conn.execute(
            """
            INSERT INTO snapshots (
                snapshot_date, game_id, board_type, name, category, developer,
                monetization, stage, launch_days, heat, plays, active_creatives,
                new_creatives_7d, creative_growth, creative_type, hook,
                tags_json, traffic_json, icon_url, store_url, summary, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(snapshot_date, game_id) DO UPDATE SET
                board_type=excluded.board_type, name=excluded.name, category=excluded.category,
                developer=excluded.developer, monetization=excluded.monetization, stage=excluded.stage,
                launch_days=excluded.launch_days, heat=excluded.heat, plays=excluded.plays,
                active_creatives=excluded.active_creatives, new_creatives_7d=excluded.new_creatives_7d,
                creative_growth=excluded.creative_growth, creative_type=excluded.creative_type,
                hook=excluded.hook, tags_json=excluded.tags_json, traffic_json=excluded.traffic_json,
                icon_url=excluded.icon_url, store_url=excluded.store_url, summary=excluded.summary,
                updated_at=excluded.updated_at
            """,
            (
                snapshot_date, gid, btype, name,
                str(it.get("category") or "未分类"),
                str(it.get("developer") or "未知厂商"),
                str(it.get("monetization") or "IAA"),
                str(it.get("stage") or "起量期"),
                int(it.get("launchDays") or 15),
                int(it.get("heat") or 100),
                int(it.get("plays") or 0),
                int(it.get("activeCreatives") or 0),
                int(it.get("newCreatives7d") or 0),
                int(it.get("creativeGrowth") or 0),
                str(it.get("creativeType") or ""),
                str(it.get("hook") or ""),
                json.dumps(tags, ensure_ascii=False),
                json.dumps(traffic, ensure_ascii=False),
                str(it.get("iconUrl") or ""),
                str(it.get("storeUrl") or ""),
                str(it.get("summary") or ""),
                now,
            ),
        )
        count += 1
    conn.commit()
    return count


def serialize_project(conn, row):
    pid = row["project_id"]
    files = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM project_files WHERE project_id = ? ORDER BY created_at DESC", (pid,)
        ).fetchall()
    ]
    def jload(s, fb):
        try:
            return json.loads(s) if s else fb
        except Exception:
            return fb

    return {
        "projectId": pid,
        "gameId": row["game_id"],
        "name": row["name"],
        "category": row["category"],
        "monetization": row["monetization"],
        "cloneCycle": row["clone_cycle"],
        "cloneGrade": row["clone_grade"],
        "stageIdx": row["stage_idx"],
        "status": row["status"],
        "reskinTheme": row["reskin_theme"],
        "gameplayNotes": row["gameplay_notes"],
        "adPoints": row["ad_points"],
        "captureLinks": jload(row["capture_links_json"], []),
        "aiResult": jload(row["ai_result_json"], {}),
        "checklist": jload(row["checklist_json"], DEFAULT_UNITY_CHECKLIST),
        "publishLogs": jload(row["publish_logs_json"], []),
        "uaPlan": jload(row["ua_plan_json"], {}),
        "projectMode": (row["project_mode"] if "project_mode" in row.keys() and row["project_mode"] else "clone"),
        "mcpToken": row["mcp_token"] if "mcp_token" in row.keys() else "",
        "files": files,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def call_llm(provider, settings, prompt, image_paths=None, fast_json=False):
    if provider == "gemini":
        key = settings.get("gemini_key", "").strip()
        model = settings.get("gemini_model", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        if not key:
            raise ValueError("未配置 Gemini API Key，请先点击左下角「AI 配置」填写，或使用零成本 Prompt 复制模式。")
        parts = [{"text": prompt}]
        for p in (image_paths or [])[:4]:
            if os.path.isfile(p):
                with open(p, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
                ext = os.path.splitext(p)[1].lower()
                mime = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/webp" if ext == ".webp" else "image/png"
                parts.append({"inline_data": {"mime_type": mime, "data": b64}})
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = json.dumps({"contents": [{"parts": parts}]}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=240) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]
    else:
        key = settings.get("llm_key", "").strip()
        base = settings.get("llm_base", "https://api.deepseek.com/v1").rstrip("/")
        model = settings.get("llm_model", "deepseek-chat").strip() or "deepseek-chat"
        if not key:
            raise ValueError("未配置大模型 API Key，请先点击左下角「系统设置」填写。")
        url = f"{base}/chat/completions"

        def _post_llm(user_content):
            req_body = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "你是资深小游戏发行制作人与 Unity 主程。请严格按要求用中文输出。"},
                    {"role": "user", "content": user_content},
                ],
                "temperature": 0.2 if fast_json else 0.6,
            }
            if "volces.com" in base or "v4" in model.lower():
                req_body["thinking"] = {"type": "disabled"}
            payload = json.dumps(req_body).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
                method="POST",
            )
            is_cn_api = any(d in base for d in ("volces.com", "deepseek.com", "aliyuncs.com", "bigmodel.cn", "moonshot.cn", "siliconflow.cn"))
            if is_cn_api:
                try:
                    direct_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    with direct_opener.open(req, timeout=240) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    return data["choices"][0]["message"]["content"]
                except Exception:
                    pass
            with urllib.request.urlopen(req, timeout=240) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]

        # 若带项目截图且非 fast_json，优先尝试 OpenAI 多模态 image_url；纯文本模型自动降级为纯文本
        valid_imgs = [p for p in (image_paths or [])[:4] if os.path.isfile(p)] if not fast_json else []
        if valid_imgs:
            parts = [{"type": "text", "text": prompt}]
            for p in valid_imgs:
                with open(p, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
                ext = os.path.splitext(p)[1].lower()
                mime = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/webp" if ext == ".webp" else "image/png"
                parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
            try:
                return _post_llm(parts)
            except urllib.error.HTTPError as he:
                if he.code in (400, 404, 422):
                    return _post_llm(prompt)
                raise
        return _post_llm(prompt)


def _match_game_title(target, candidate):
    """返回 ('exact'|'close'|'none', score)"""
    t = norm_name(target)
    base_cand = re.split(r"[-—:：·•™®(\（\[【\|]", candidate or "")[0]
    c = norm_name(base_cand or candidate)
    c_full = norm_name(candidate)
    if not t or not c_full:
        return "none", 0.0
    if t == c or t == c_full or (len(t) >= 2 and (t in c_full or c in t)):
        return "exact", 1.0
    common = len(set(t) & set(c_full))
    ratio = common / max(len(set(t)), 1)
    if common >= 2 and ratio >= 0.55:
        return "close", ratio
    return "none", ratio


def fetch_bilibili_videos(game_name, category="", limit=4):
    """从 B站公开视频搜索页抓取可嵌入播放的实机/试玩/攻略视频（仅返回 BV 号与公开标题/时长）。"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Referer": "https://www.bilibili.com/",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    queries = [f"{game_name} 游戏 试玩", f"{game_name} 小游戏", game_name]
    if category and category not in ("未归类", "综合游戏", "轻度休闲"):
        queries.insert(1, f"{game_name} {category.split('/')[0]}")
    res, seen = [], set()
    game_hints = ("游戏", "小游戏", "试玩", "实机", "玩法", "攻略", "关卡", "PV", "pv", "版本", "联动", "合成", "通关", "开荒", "兑换码", "氪", "赛季", "boss", "BOSS", "机甲", "僵尸", "先锋官")
    for idx_q, kw in enumerate(queries):
        try:
            url = f"https://search.bilibili.com/video?keyword={urllib.parse.quote(kw)}"
            html = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10).read().decode("utf-8", errors="ignore")
        except Exception:
            continue
        for m in re.finditer(r'bvid:"(BV[0-9A-Za-z]{10})"', html):
            bv = m.group(1)
            if bv in seen:
                continue
            chunk = html[m.start():m.end() + 750]
            tm = re.search(r'title:"((?:\\.|[^"\\]){1,240})"', chunk)
            if not tm:
                continue
            try:
                title = json.loads(f'"{tm.group(1)}"')
            except Exception:
                title = tm.group(1)
            title = re.sub(r"<[^>]+>", "", title).strip()
            if not title:
                continue
            has_name = (game_name in title) or (len(game_name) >= 3 and game_name[:3] in title)
            has_game_word = any(k in title for k in game_hints)
            # 过滤无关视频：要么标题含游戏名+游戏关键词，要么精准搜游戏名时含游戏关键词
            if not has_name and not (idx_q == len(queries) - 1 and has_game_word):
                continue
            if has_name and any(bad in title for bad in ("探店", "牛排", "约会", "打卡", "西餐厅", "美食推荐")) and not has_game_word:
                continue
            dm = re.search(r'duration:"([^"]{2,12})"', chunk)
            pm = re.search(r'pic:"((?:\\.|[^"\\]){8,240})"', chunk)
            pic = ""
            if pm:
                try:
                    pic = json.loads(f'"{pm.group(1)}"')
                except Exception:
                    pic = pm.group(1)
                if pic.startswith("//"):
                    pic = "https:" + pic
            seen.add(bv)
            res.append({
                "kind": "video",
                "bvid": bv,
                "title": title[:60],
                "duration": dm.group(1) if dm else "",
                "pic": pic,
                "url": f"https://www.bilibili.com/video/{bv}",
            })
            if len(res) >= limit:
                return res
    return res


def auto_capture_project_assets(conn, pid):
    """方案 A：自动从 App Store / Steam 公开接口抓取实机截图、官方简介与玩家真实评论，写入项目素材库。"""
    prow = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
    if not prow:
        raise ValueError("项目不存在")
    game_name = str(prow["name"] or "").strip()
    if not game_name:
        raise ValueError("项目缺少游戏名称")

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    matched = None
    match_type = "none"
    source = ""

    # 1. App Store 公开搜索（先国区，再美区兜底）
    for country in ("cn", "us"):
        try:
            q = urllib.parse.urlencode({"term": game_name, "country": country, "entity": "software", "limit": 6})
            req = urllib.request.Request(f"https://itunes.apple.com/search?{q}", headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                hits = json.loads(resp.read().decode("utf-8")).get("results") or []
            best_hit, best_type, best_score = None, "none", 0.0
            for h in hits:
                mt, sc = _match_game_title(game_name, h.get("trackName") or "")
                if mt == "exact":
                    best_hit, best_type, best_score = h, "exact", 1.0
                    break
                if mt == "close" and sc > best_score:
                    best_hit, best_type, best_score = h, "close", sc
            if best_hit:
                matched = {
                    "trackName": best_hit.get("trackName") or game_name,
                    "trackId": best_hit.get("trackId"),
                    "country": country,
                    "description": (best_hit.get("description") or "").strip(),
                    "releaseNotes": (best_hit.get("releaseNotes") or "").strip(),
                    "rating": round(float(best_hit.get("averageUserRating") or 0), 2),
                    "ratingCount": int(best_hit.get("userRatingCount") or 0),
                    "storeUrl": best_hit.get("trackViewUrl") or "",
                    "screenshots": (best_hit.get("screenshotUrls") or [])[:6],
                }
                match_type = best_type
                source = f"App Store ({'国区' if country == 'cn' else '美区'})"
                break
        except Exception:
            continue

    # 2. 若 App Store 无精准匹配，再查 Steam 商店公开接口
    if not matched:
        try:
            q = urllib.parse.urlencode({"term": game_name, "l": "schinese", "cc": "cn"})
            req = urllib.request.Request(f"https://store.steampowered.com/api/storesearch/?{q}", headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                items = json.loads(resp.read().decode("utf-8")).get("items") or []
            for it in items[:5]:
                mt, _ = _match_game_title(game_name, it.get("name") or "")
                if mt in ("exact", "close"):
                    appid = it.get("id")
                    req2 = urllib.request.Request(
                        f"https://store.steampowered.com/api/appdetails?appids={appid}&l=schinese", headers=headers
                    )
                    with urllib.request.urlopen(req2, timeout=12) as r2:
                        det = (json.loads(r2.read().decode("utf-8")).get(str(appid)) or {}).get("data") or {}
                    shots = [s.get("path_thumbnail") or s.get("path_full") for s in (det.get("screenshots") or [])[:6] if s]
                    matched = {
                        "trackName": det.get("name") or it.get("name") or game_name,
                        "trackId": appid,
                        "country": "cn",
                        "description": re.sub(r"<[^>]+>", "", det.get("short_description") or det.get("about_the_game") or "")[:600],
                        "releaseNotes": "",
                        "rating": 0,
                        "ratingCount": 0,
                        "storeUrl": f"https://store.steampowered.com/app/{appid}/",
                        "screenshots": shots,
                    }
                    match_type = mt
                    source = "Steam 商店"
                    break
        except Exception:
            pass

    # 3. 拉取真实玩家评论（App Store 公开 RSS）
    reviews_good, reviews_pain, ad_clues = [], [], []
    if matched and source.startswith("App Store") and matched.get("trackId"):
        try:
            rev_url = f"https://itunes.apple.com/{matched['country']}/rss/customerreviews/id={matched['trackId']}/sortBy=mostRecent/json"
            with urllib.request.urlopen(urllib.request.Request(rev_url, headers=headers), timeout=10) as rr:
                entries = json.loads(rr.read().decode("utf-8")).get("feed", {}).get("entry") or []
            for e in entries:
                if "im:rating" not in e:
                    continue
                stars = int(e["im:rating"]["label"])
                txt = re.sub(r"\s+", " ", (e.get("content", {}).get("label") or "").strip())
                if len(txt) < 6:
                    continue
                if any(k in txt for k in ("广告", "激励", "氪", "充钱", "充值", "体力", "卡关", "内购", "付费", "弹窗")):
                    if len(ad_clues) < 6:
                        ad_clues.append(f"[{stars}★] {txt[:85]}")
                if stars <= 3 and len(reviews_pain) < 6:
                    reviews_pain.append(f"[{stars}★] {txt[:85]}")
                elif stars >= 4 and len(reviews_good) < 4:
                    reviews_good.append(f"[{stars}★] {txt[:85]}")
        except Exception:
            pass

    # 4. 下载高清实机截图写入 data/uploads/<pid>/ 并登记 project_files（去重）
    saved_shots = 0
    if matched and matched.get("screenshots"):
        dest_dir = os.path.join(UPLOAD_DIR, pid)
        os.makedirs(dest_dir, exist_ok=True)
        existing_notes = {
            r["note"] for r in conn.execute("SELECT note FROM project_files WHERE project_id = ?", (pid,)).fetchall()
        }
        for idx, img_url in enumerate(matched["screenshots"], 1):
            note_tag = f"auto:{img_url}"
            if note_tag in existing_notes:
                continue
            try:
                req_i = urllib.request.Request(img_url, headers=headers)
                with urllib.request.urlopen(req_i, timeout=15) as ir:
                    raw_img = ir.read()
                    ct = (ir.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip().lower()
                if len(raw_img) < 2048:
                    continue
                ext = "png" if "png" in ct else "webp" if "webp" in ct else "jpg"
                mime = f"image/{'jpeg' if ext == 'jpg' else ext}"
                fid = uuid.uuid4().hex[:10]
                fname = f"实机截图_{idx}.{ext}"
                disk_name = f"auto_{idx}_{fid}.{ext}"
                with open(os.path.join(dest_dir, disk_name), "wb") as f:
                    f.write(raw_img)
                rel = f"data/uploads/{pid}/{disk_name}"
                conn.execute(
                    "INSERT INTO project_files (file_id, project_id, filename, mime, rel_path, note, created_at) VALUES (?,?,?,?,?,?,?)",
                    (fid, pid, fname, mime, rel, note_tag, datetime.now().isoformat()),
                )
                saved_shots += 1
            except Exception:
                continue

    # 5. 自动回填玩法简介、玩家痛点与变现线索，并添加 B站/TapTap 实机试玩直达链接
    old_notes = str(prow["gameplay_notes"] or "").strip()
    old_ads = str(prow["ad_points"] or "").strip()
    try:
        links = json.loads(prow["capture_links_json"] or "[]")
    except Exception:
        links = []

    def add_link(title, url):
        if url and not any(x.get("url") == url for x in links):
            links.append({"title": title, "url": url})

    q_name = urllib.parse.quote(game_name)
    add_link(f"B站实机试玩：{game_name}", f"https://search.bilibili.com/all?keyword={q_name}+%E8%AF%95%E7%8E%A9")
    add_link(f"TapTap 评价与视频：{game_name}", f"https://www.taptap.cn/search/{q_name}")
    if matched and matched.get("storeUrl"):
        add_link(f"{source} 商店页：{matched['trackName']}", matched["storeUrl"])

    # 5.5 自动抓取可直接在页面内播放的 B站实机/攻略视频
    bili_videos = fetch_bilibili_videos(game_name, str(prow["category"] or ""), limit=4)
    added_videos = 0
    for v in bili_videos:
        if not any(x.get("bvid") == v["bvid"] for x in links):
            links.append(v)
            added_videos += 1

    # 若公开商店没找到实机截图，则把抓到的 B站视频高清封面作为参考帧入库（避免纯抖音新游画廊为空）
    if saved_shots == 0 and bili_videos:
        dest_dir = os.path.join(UPLOAD_DIR, pid)
        os.makedirs(dest_dir, exist_ok=True)
        existing_notes = {
            r["note"] for r in conn.execute("SELECT note FROM project_files WHERE project_id = ?", (pid,)).fetchall()
        }
        for idx, v in enumerate(bili_videos[:4], 1):
            pic_url = v.get("pic") or ""
            note_tag = f"auto_bili:{pic_url}"
            if not pic_url or note_tag in existing_notes:
                continue
            try:
                req_i = urllib.request.Request(pic_url, headers={**headers, "Referer": "https://www.bilibili.com/"})
                with urllib.request.urlopen(req_i, timeout=12) as ir:
                    raw_img = ir.read()
                if len(raw_img) < 2048:
                    continue
                fid = uuid.uuid4().hex[:10]
                disk_name = f"bili_{idx}_{fid}.jpg"
                with open(os.path.join(dest_dir, disk_name), "wb") as f:
                    f.write(raw_img)
                rel = f"data/uploads/{pid}/{disk_name}"
                conn.execute(
                    "INSERT INTO project_files (file_id, project_id, filename, mime, rel_path, note, created_at) VALUES (?,?,?,?,?,?,?)",
                    (fid, pid, f"视频参考帧_{idx}.jpg", "image/jpeg", rel, note_tag, datetime.now().isoformat()),
                )
                saved_shots += 1
            except Exception:
                continue

    if matched:
        block_lines = [f"【自动采集情报 · {source}（{'精准匹配' if match_type == 'exact' else '近似参考'}：{matched['trackName']}）】"]
        if matched.get("rating"):
            block_lines.append(f"评分：{matched['rating']}★（{matched['ratingCount']} 条评价）")
        if matched.get("description"):
            desc_clean = re.sub(r"\n{2,}", "\n", matched["description"])[:420]
            block_lines.append(f"官方玩法简介：{desc_clean}")
        if reviews_good:
            block_lines.append("玩家好评亮点：\n" + "\n".join(f"- {x}" for x in reviews_good[:3]))
        if reviews_pain:
            block_lines.append("玩家差评/避坑痛点：\n" + "\n".join(f"- {x}" for x in reviews_pain[:4]))
        auto_block = "\n".join(block_lines)
        if "【自动采集情报" in old_notes:
            new_notes = re.sub(r"【自动采集情报[\s\S]*$", auto_block, old_notes).strip()
        else:
            new_notes = (old_notes + "\n\n" + auto_block).strip() if old_notes else auto_block
    else:
        new_notes = old_notes

    if ad_clues:
        ad_block = "【评论区提取的变现/卡点线索】\n" + "\n".join(f"- {x}" for x in ad_clues[:5])
        if "【评论区提取的变现/卡点线索】" in old_ads:
            new_ads = re.sub(r"【评论区提取的变现/卡点线索】[\s\S]*$", ad_block, old_ads).strip()
        else:
            new_ads = (old_ads + "\n\n" + ad_block).strip() if old_ads else ad_block
    else:
        new_ads = old_ads

    conn.execute(
        "UPDATE projects SET gameplay_notes=?, ad_points=?, capture_links_json=?, updated_at=? WHERE project_id=?",
        (new_notes, new_ads, json.dumps(links, ensure_ascii=False), datetime.now().isoformat(), pid),
    )
    conn.commit()
    return {
        "ok": True,
        "matched": bool(matched),
        "matchType": match_type,
        "source": source,
        "trackName": matched["trackName"] if matched else "",
        "rating": matched["rating"] if matched else 0,
        "ratingCount": matched["ratingCount"] if matched else 0,
        "screenshotsSaved": saved_shots,
        "videosFound": len(bili_videos),
        "reviewsCount": len(reviews_good) + len(reviews_pain),
        "adCluesCount": len(ad_clues),
        "message": (
            f"已从 {source} 自动抓取《{matched['trackName']}》实机截图 {saved_shots} 张 + 可播视频 {len(bili_videos)} 个 + 玩家评论 {len(reviews_good) + len(reviews_pain)} 条"
            if matched
            else (
                f"已自动抓取可播实机视频 {len(bili_videos)} 个（公开商店暂未搜到同名 App，可手动补 2~3 张截图）"
                if bili_videos
                else "全网公开商店暂未搜到同名 App（纯抖音/微信新游），已为你添加 B站/TapTap 实机搜索直达入口，也可手动上传 2~3 张截图。"
            )
        ),
        "project": serialize_project(conn, conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()),
    }


def _fmt_mmss(sec):
    sec = max(0, int(round(sec)))
    return f"{sec // 60:02d}m{sec % 60:02d}s"


def extract_video_keyframes(conn, pid, vid_path, pdir, label_prefix="录屏", num_frames=12, note_tag="vframe"):
    """用 ffprobe + ffmpeg 按时间轴均匀抽取 num_frames 张带时间戳的真实实机节点帧。"""
    import shutil, subprocess
    ff = shutil.which("ffmpeg")
    fp = shutil.which("ffprobe")
    if not ff or not os.path.isfile(vid_path):
        return 0, 0.0
    dur = 20.0
    if fp:
        try:
            out = subprocess.check_output(
                [fp, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", vid_path],
                text=True, timeout=12,
            ).strip()
            dur = max(2.0, float(out))
        except Exception:
            pass
    span = min(dur, 180.0)
    frames_saved = 0
    for i in range(num_frames):
        ratio = 0.04 + 0.90 * (i / max(1, num_frames - 1))
        ts = span * ratio
        mmss = _fmt_mmss(ts)
        fid = uuid.uuid4().hex[:10]
        f_disk = f"vframe_{i+1:02d}_{mmss}_{fid}.jpg"
        f_path = os.path.join(pdir, f_disk)
        try:
            subprocess.run(
                [ff, "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", vid_path, "-vframes", "1", "-q:v", "2", f_path],
                timeout=20,
            )
        except Exception:
            continue
        if os.path.isfile(f_path) and os.path.getsize(f_path) > 1024:
            rel = f"data/uploads/{pid}/{f_disk}"
            conn.execute(
                "INSERT INTO project_files (file_id, project_id, filename, mime, rel_path, note, created_at) VALUES (?,?,?,?,?,?,?)",
                (fid, pid, f"{label_prefix}_{i+1:02d}_{mmss}.jpg", "image/jpeg", rel, f"{note_tag}:{mmss}", datetime.now().isoformat()),
            )
            frames_saved += 1
    return frames_saved, dur


def _clean_sub_text(raw_text):
    lines = []
    seen = set()
    for line in (raw_text or "").splitlines():
        s = line.strip()
        if not s or s.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or "-->" in s or re.match(r"^\d+$", s):
            continue
        s = re.sub(r"<[^>]+>", "", s).strip()
        if s and s not in seen:
            seen.add(s)
            lines.append(s)
    return "\n".join(lines)[:5000]


def capture_video_url_assets(conn, pid, raw_url):
    """通过 yt-dlp 拉取 B站/YouTube 实机试玩或解说视频：抽取 12 张时间轴关键帧 + 提取解说字幕/简介 + 自动整理流程蓝图。"""
    import tempfile, shutil
    prow = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
    if not prow:
        raise ValueError("项目不存在")
    url = str(raw_url or "").strip()
    if not url:
        raise ValueError("请输入视频链接或 BV 号")
    if re.match(r"^BV[0-9A-Za-z]{10}$", url):
        url = f"https://www.bilibili.com/video/{url}"
    if not url.startswith(("http://", "https://")):
        raise ValueError("请输入有效的 http(s) 视频链接或 B站 BV 号")

    try:
        import yt_dlp
    except ImportError:
        raise ValueError("当前环境未安装 yt-dlp，无法解析外部视频链接（可直接使用本地录屏上传）")

    pdir = os.path.join(UPLOAD_DIR, pid)
    os.makedirs(pdir, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="ax_vid_")
    vid_title = ""
    vid_desc = ""
    transcript = ""
    frames_saved = 0
    dur = 0.0
    chapters_txt = ""
    try:
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "outtmpl": os.path.join(tmp_dir, "vid.%(ext)s"),
            "format": "best[height<=720][ext=mp4]/best[height<=720]/best[ext=mp4]/best",
            "max_filesize": 120 * 1024 * 1024,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["zh-Hans", "zh-CN", "zh", "ai-zh", "en"],
            "socket_timeout": 20,
            "noplaylist": True,
            "http_headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
                "Referer": "https://www.bilibili.com/" if "bilibili.com" in url else url,
            },
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            vid_title = str(info.get("title") or "").strip()
            vid_desc = str(info.get("description") or "").strip()[:2000]
            dur = float(info.get("duration") or 0)
            chaps = info.get("chapters") or []
            if chaps:
                chapters_txt = "\n".join(
                    f"- {_fmt_mmss(c.get('start_time', 0))} {c.get('title', '')}"
                    for c in chaps[:20]
                )

        vid_file = ""
        for fn in os.listdir(tmp_dir):
            fp = os.path.join(tmp_dir, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext in (".vtt", ".srt", ".ass") and not transcript:
                try:
                    with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                        transcript = _clean_sub_text(f.read())
                except Exception:
                    pass
            elif ext in (".mp4", ".flv", ".mkv", ".webm", ".mov") and os.path.getsize(fp) > 10000:
                vid_file = fp

        if vid_file:
            frames_saved, dur2 = extract_video_keyframes(
                conn, pid, vid_file, pdir,
                label_prefix="视频实机", num_frames=12, note_tag=f"vidurl:{url[:40]}"
            )
            dur = dur2 or dur
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    try:
        links = json.loads(prow["capture_links_json"] or "[]")
    except Exception:
        links = []
    m_bv = re.search(r"BV[0-9A-Za-z]{10}", url)
    if m_bv and not any(x.get("bvid") == m_bv.group(0) for x in links):
        links.insert(0, {
            "kind": "video", "bvid": m_bv.group(0),
            "title": vid_title or m_bv.group(0),
            "url": f"https://www.bilibili.com/video/{m_bv.group(0)}",
            "duration": _fmt_mmss(dur) if dur else "",
        })
    elif not m_bv and not any(x.get("url") == url for x in links):
        links.insert(0, {"title": f"实机视频：{vid_title or url[:36]}", "url": url})

    try:
        ua = json.loads(prow["ua_plan_json"] or "{}")
    except Exception:
        ua = {}
    combined_note = []
    if vid_title:
        combined_note.append(f"视频标题：{vid_title}（时长 {_fmt_mmss(dur)}）")
    if chapters_txt:
        combined_note.append("视频章节节点：\n" + chapters_txt)
    if vid_desc:
        combined_note.append("视频简介：\n" + vid_desc[:1000])
    if transcript:
        combined_note.append("自动提取的解说/字幕：\n" + transcript[:3500])
    if combined_note:
        ua["videoTranscript"] = "\n\n".join(combined_note)

    ai_flow = ""
    if combined_note:
        srow = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
        settings = dict(srow) if srow else {}
        if (settings.get("llm_key") or "").strip():
            prompt = (
                f"你是资深游戏制作人。以下是游戏《{prow['name']}》的实机试玩/解说视频信息（已抽取 {frames_saved} 张时间轴实机帧）：\n\n"
                f"{ua['videoTranscript']}\n\n"
                "请提炼出一份给程序/AI 复刻用的【真实游玩流程蓝图】，严禁废话，直接输出 3 段：\n"
                "1. 游戏真实结构定性（单局关卡式还是持续经营/合成/养成/剧情互驱）\n"
                "2. 前 5 分钟真实界面跳转与完整核心循环链（用 → 串联）\n"
                "3. 视频中暴露出的必做系统模块与爽点/卡点\n"
            )
            try:
                ai_flow = call_llm("llm", settings, prompt)
                ua["flowBlueprint"] = ai_flow
            except Exception:
                pass

    conn.execute(
        "UPDATE projects SET capture_links_json=?, ua_plan_json=?, updated_at=? WHERE project_id=?",
        (json.dumps(links, ensure_ascii=False), json.dumps(ua, ensure_ascii=False), datetime.now().isoformat(), pid),
    )
    conn.commit()
    return {
        "ok": True,
        "title": vid_title,
        "duration": _fmt_mmss(dur) if dur else "",
        "framesSaved": frames_saved,
        "hasTranscript": bool(transcript),
        "hasFlowBlueprint": bool(ai_flow),
        "message": f"已解析《{vid_title or '实机视频'}》：抽取 {frames_saved} 张时间轴实机帧"
                   + (" + 提取解说字幕" if transcript else "")
                   + (" + 生成真实流程蓝图" if ai_flow else ""),
    }


def _strip_html_text(html_str, limit=3500):
    s = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav)[^>]*>.*?</\1>", " ", html_str or "")
    s = re.sub(r"(?is)<[^>]+>", " ", s)
    s = re.sub(r"&nbsp;|&#160;", " ", s)
    s = re.sub(r"&amp;", "&", s)
    s = re.sub(r"&lt;", "<", s)
    s = re.sub(r"&gt;", ">", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def _search_web_bing(query, limit=5):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    url = f"https://cn.bing.com/search?q={urllib.parse.quote(query)}&count={limit + 3}"
    results = []
    try:
        direct_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(url, headers=headers)
        with direct_opener.open(req, timeout=12) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        for m in re.finditer(r'(?is)<li class="b_algo"[^>]*>(.*?)</li>', html):
            block = m.group(1)
            lm = re.search(r'(?is)<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block)
            if not lm:
                continue
            href = lm.group(1).replace("&amp;", "&")
            title = _strip_html_text(lm.group(2), 120)
            sm = re.search(r'(?is)<p[^>]*>(.*?)</p>', block)
            snippet = _strip_html_text(sm.group(1), 260) if sm else ""
            if href.startswith("http") and title:
                results.append({"title": title, "url": href, "snippet": snippet})
            if len(results) >= limit:
                break
    except Exception:
        pass
    return results


def _fetch_taptap_gameplay_info(game_name):
    """通过 TapTap 官方 WebAPI 获取游戏真实标签、完整玩法介绍与详情页链接。"""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
    xua = "X-UA=V%3D1%26PN%3DWebApp%26LANG%3Dzh_CN%26VN_CODE%3D102%26LOC%3DCN%26PLT%3DPC"
    direct_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        surl = f"https://www.taptap.cn/webapiv2/search/v2/app?kw={urllib.parse.quote(game_name)}&from=0&limit=3&{xua}"
        with direct_opener.open(urllib.request.Request(surl, headers=headers), timeout=10) as r:
            sdata = json.loads(r.read().decode("utf-8", errors="ignore"))
        items = (sdata.get("data") or {}).get("list") or []
        app_id = None
        for it in items:
            a = it.get("app") or {}
            if a.get("id"):
                app_id = a["id"]
                break
        if not app_id:
            return None
        durl = f"https://www.taptap.cn/webapiv2/app/v4/detail?id={app_id}&{xua}"
        with direct_opener.open(urllib.request.Request(durl, headers=headers), timeout=10) as r:
            ddata = json.loads(r.read().decode("utf-8", errors="ignore"))
        app = ddata.get("data") or {}
        tags = [t.get("value") for t in (app.get("tags") or []) if t.get("value")]
        desc_raw = str((app.get("description") or {}).get("text") or "")
        desc_txt = _strip_html_text(desc_raw.replace("<br/>", "\n").replace("<br>", "\n"), 2200)
        return {
            "appId": app_id,
            "title": app.get("title") or game_name,
            "url": f"https://www.taptap.cn/app/{app_id}",
            "tags": tags[:10],
            "description": desc_txt,
        }
    except Exception:
        return None


def capture_web_gameplay_guides(conn, pid):
    """一键搜索并抓取 TapTap 官方详情 + B站试玩解说线索 + 全网真实玩法攻略，提炼真实核心循环与全量系统清单。"""
    prow = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
    if not prow:
        raise ValueError("项目不存在")
    game_name = str(prow["name"] or "").strip()
    if not game_name:
        raise ValueError("项目名称为空")

    corpus_parts = []
    sources = []
    fetched_pages = 0

    # 1. TapTap 官方详情（真实玩法标签 + 完整官方玩法功能说明）
    tap = _fetch_taptap_gameplay_info(game_name)
    if tap:
        sources.append({"title": f"TapTap 官方详情：{tap['title']}", "url": tap["url"]})
        corpus_parts.append(
            f"【TapTap 官方玩法详情：{tap['title']}】\n"
            f"核心标签：{' / '.join(tap['tags'])}\n"
            f"官方完整玩法说明：\n{tap['description']}"
        )
        fetched_pages += 1

    # 2. B站实机试玩/解说视频标题线索
    bili_vids = fetch_bilibili_videos(game_name, str(prow["category"] or ""), limit=5)
    if bili_vids:
        bili_lines = "\n".join(f"- {v.get('title','')}（时长 {v.get('duration','')}）" for v in bili_vids)
        corpus_parts.append(f"【B站实机试玩/攻略视频列表】\n{bili_lines}")
        for v in bili_vids[:2]:
            sources.append({"title": f"B站实机：{v.get('title','')[:28]}", "url": v.get("url") or ""})

    # 3. 全网攻略/拆解搜索（直连 Bing CN）
    hits = _search_web_bing(f"{game_name} 玩法 攻略 评测 拆解", limit=5) + _search_web_bing(f"{game_name} 游戏 怎么玩 新手攻略 系统", limit=4)
    uniq = []
    seen_u = set()
    for h in hits:
        if h["url"] not in seen_u:
            seen_u.add(h["url"])
            uniq.append(h)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    }
    direct_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for h in uniq[:5]:
        sources.append({"title": h["title"], "url": h["url"]})
        entry = f"【来源：{h['title']}】\n摘要：{h['snippet']}"
        if fetched_pages < 4 and not any(bad in h["url"] for bad in ("bilibili.com/video", "douyin.com", "youtube.com", ".pdf")):
            try:
                req = urllib.request.Request(h["url"], headers=headers)
                with direct_opener.open(req, timeout=8) as resp:
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    if "text/html" in ctype or not ctype:
                        raw = resp.read(250000).decode("utf-8", errors="ignore")
                        body_txt = _strip_html_text(raw, 2200)
                        if len(body_txt) > 150:
                            entry += f"\n正文节选：{body_txt}"
                            fetched_pages += 1
            except Exception:
                pass
        corpus_parts.append(entry)

    try:
        ua = json.loads(prow["ua_plan_json"] or "{}")
    except Exception:
        ua = {}
    if ua.get("videoTranscript"):
        corpus_parts.append("【实机视频解说/字幕】\n" + str(ua["videoTranscript"])[:2000])
    if prow["gameplay_notes"]:
        corpus_parts.append("【已有商店与评论情报】\n" + str(prow["gameplay_notes"])[:1500])

    corpus = "\n\n---\n\n".join(corpus_parts)
    if not corpus.strip():
        raise ValueError("暂未搜到公开玩法攻略，建议上传 1 分钟真机录屏或贴 B站解说链接")

    srow = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
    settings = dict(srow) if srow else {}
    breakdown = ""
    if (settings.get("llm_key") or "").strip():
        prompt = (
            f"你是 20 年经验的资深游戏制作人与系统策划。请严格基于下面搜集到的真实公开攻略、评测与拆解资料，为《{game_name}》整理一份【高还原度复刻蓝图】，绝对不要凭空编造资料里没依据的玩法，也绝对不要把持续经营/多系统游戏降维成孤立小关卡！\n\n"
            f"{corpus[:10000]}\n\n"
            "请严格按以下 4 段输出（简洁、高信息密度，直接给 Codex 照着开发）：\n"
            "### 一、真实游戏结构定性\n一句话说清原版底层结构（例：持续经营 + 7×9持久棋盘合成 + 顾客订单 + 家具装修 + 剧情互驱）。\n\n"
            "### 二、真实前 5 分钟流程与核心循环链\n用箭头写出无断点闭环（例：体力 → 生产器产出 → 多级合成 → 顾客订单 → 金币 → 装修任务 → 推进剧情 → 解锁新区域），并列出前 5 分钟玩家依次看到的界面。\n\n"
            "### 三、全量核心系统与功能清单（P0 / P1 / P2）\n用 Markdown 表格列出每个必做模块（主场景、核心玩法、订单/任务、资源体系、局外养成/装修、剧情/NPC、仓库/商店/活动）的具体内容与优先级。\n\n"
            "### 四、玩家核心爽点、卡点与复刻避坑提醒\n提炼真实玩家最上头的点和最容易翻车漏掉的细节。"
        )
        breakdown = call_llm("llm", settings, prompt)
    else:
        breakdown = "（未配置 AI Key，以下为原始检索摘要）\n\n" + corpus[:4000]

    ua["webBreakdown"] = breakdown
    ua["webGuideSources"] = sources[:6]
    conn.execute(
        "UPDATE projects SET ua_plan_json=?, updated_at=? WHERE project_id=?",
        (json.dumps(ua, ensure_ascii=False), datetime.now().isoformat(), pid),
    )
    conn.commit()
    return {
        "ok": True,
        "sourcesCount": len(sources),
        "fetchedPages": fetched_pages,
        "webBreakdown": breakdown,
        "sources": sources[:6],
        "message": f"已检索 {len(sources)} 篇全网攻略/拆解（精读 {fetched_pages} 篇正文），并生成《{game_name}》真实流程蓝图（已同步给 MCP）",
    }


def run_batch_ai_eval(conn, board, req_date="", batch_size=15):
    r_cfg = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
    if not r_cfg or not (r_cfg["llm_key"] or r_cfg["gemini_key"]):
        raise ValueError("未配置大模型 API Key，请先点击左下角「AI 配置」填写。")
    settings = dict(r_cfg)
    provider = "llm" if settings.get("llm_key") else "gemini"
    model_used = settings.get("llm_model") if provider == "llm" else settings.get("gemini_model")

    ranking = build_rankings(conn, board, req_date, 1)
    all_games = ranking.get("list") or []
    pending = [g for g in all_games if not g.get("aiEvaluated")]
    # 优先评估未归类游戏，其次按名次靠前
    pending.sort(key=lambda g: (0 if g.get("category") in ("未归类", "综合游戏") else 1, g.get("rank", 999)))
    chunk = pending[: max(1, min(int(batch_size or 15), 20))]
    if not chunk:
        return {"ok": True, "evaluated": 0, "remaining": 0, "message": "本榜所有游戏均已评估完成"}

    lines = []
    for idx, g in enumerate(chunk, 1):
        desc = (g.get("summary") or g.get("hook") or "")[:90].replace("\n", " ")
        lines.append(f"{idx}. 名称:{g['name']} | 平台:{board} | 厂商:{g.get('developer','')} | 简介:{desc}")

    prompt = (
        "请对以下游戏做立项与 Unity 小游戏复刻评估，只输出纯 JSON 数组，不要输出任何额外解释或 markdown 标记。\n"
        "每个元素的字段严格为：\n"
        '{"name":"原样游戏名","category":"从[消除/找茬,模拟经营,塔防割草,放置卡牌,策略SLG,派对休闲,棋牌桌游,动作肉鸽,射击FPS,重度竞技/RPG,解谜益智]选1个",'
        '"theme":"2-4字题材如国风/末日/美食/萌宠/现代/三国/奇幻",'
        '"clone_cycle":"从[1-2周,1-2月,重度不建议]选1个(按Unity小团队评估)",'
        '"clone_grade":"S|A|B|C(S=轻度爆款极易复刻,A=1-2月可跟,B=一般,C=大厂重度/高壁垒不建议)",'
        '"monetization":"IAA|混变|IAP",'
        '"comment":"18字以内一句立项点评"}\n\n'
        "待评估列表：\n" + "\n".join(lines)
    )

    raw = call_llm(provider, settings, prompt, fast_json=True)
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        raise ValueError("模型未返回有效 JSON：" + raw[:160])
    parsed_list = json.loads(m.group(0))

    now = datetime.now().isoformat()
    by_norm = {norm_name(g["name"]): g["name"] for g in chunk}
    saved = 0
    for item in parsed_list:
        nm = str(item.get("name") or "").strip()
        nk = norm_name(nm)
        if not nk:
            continue
        # 容错匹配回原列表名称
        if nk not in by_norm:
            for k in by_norm:
                if k in nk or nk in k:
                    nk = k
                    nm = by_norm[k]
                    break
        conn.execute(
            """
            INSERT INTO game_ai_eval (norm_key, name, category, theme, clone_cycle, clone_grade, monetization, comment, model, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(norm_key) DO UPDATE SET
                category=excluded.category, theme=excluded.theme, clone_cycle=excluded.clone_cycle,
                clone_grade=excluded.clone_grade, monetization=excluded.monetization,
                comment=excluded.comment, model=excluded.model, updated_at=excluded.updated_at
            """,
            (
                nk, nm,
                str(item.get("category") or "解谜益智"),
                str(item.get("theme") or ""),
                str(item.get("clone_cycle") or "1-2月"),
                str(item.get("clone_grade") or "B").upper()[:1],
                str(item.get("monetization") or "混变"),
                str(item.get("comment") or "")[:40],
                str(model_used or ""),
                now,
            ),
        )
        saved += 1
    conn.commit()
    return {"ok": True, "evaluated": saved, "remaining": max(0, len(pending) - len(chunk))}


def run_live_sync(conn):
    date_str = datetime.now().strftime("%Y-%m-%d")
    results, errors = {}, []
    jobs = [
        ("appstore", lambda: fetch_apple_cn_chart("free", 50)),
        ("appstore_grossing", lambda: [dict(x, type="appstore_grossing") for x in fetch_apple_cn_chart("grossing", 100)]),
        ("steam", fetch_steam_chart),
        ("googleplay", lambda: fetch_google_play_featured("US")),
        ("douyin", lambda: fetch_gravity_rank("douyin")),
        ("wechat", lambda: fetch_gravity_rank("wechat")),
        ("tiktok", lambda: fetch_gravity_rank("tiktok")),
    ]
    for plat, fn in jobs:
        try:
            results[plat] = upsert_items(conn, date_str, plat, fn())
        except Exception as ex:
            errors.append(f"{plat}: {ex}")
    total = sum(results.values())
    return {"ok": total > 0, "date": date_str, "counts": results, "total": total, "errors": errors}


CLOUD_CFG_PATH = os.path.join(DATA_DIR, "cloud.json")


def load_cloud_cfg():
    try:
        with open(CLOUD_CFG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"repo": "", "branch": "main"}


def save_cloud_cfg(cfg):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CLOUD_CFG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False)


def run_cloud_sync(conn):
    """从 GitHub 仓库的 history/ 目录拉取云端每日快照，补进本地数据库（只补本地没有的日期）。"""
    cfg = load_cloud_cfg()
    repo = str(cfg.get("repo") or "").strip().strip("/")
    branch = str(cfg.get("branch") or "main").strip() or "main"
    if not repo:
        return {"ok": False, "error": "还没配置云端仓库", "imported": []}
    raw_base = f"https://raw.githubusercontent.com/{repo}/{branch}/history"
    headers = {"User-Agent": "aixing-assistant", "Cache-Control": "no-cache"}
    try:
        # 优先读日期索引（raw 文件，不受 GitHub API 每小时 60 次限制）
        with urllib.request.urlopen(urllib.request.Request(f"{raw_base}/index.json?t={int(time.time())}", headers=headers), timeout=25) as resp:
            cloud_dates = json.loads(resp.read().decode("utf-8")).get("dates", [])
        files = [{"name": f"{d}.json", "download_url": f"{raw_base}/{d}.json"} for d in cloud_dates]
    except Exception:
        api = f"https://api.github.com/repos/{repo}/contents/history?ref={branch}"
        req = urllib.request.Request(api, headers={"User-Agent": "aixing-assistant", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            files = json.loads(resp.read().decode("utf-8"))
    existing_by_date = {}
    for row in conn.execute("SELECT snapshot_date, board_type FROM snapshots GROUP BY snapshot_date, board_type").fetchall():
        existing_by_date.setdefault(row["snapshot_date"], set()).add(row["board_type"])
    imported = []
    for f in sorted(files, key=lambda x: x.get("name", "")):
        name = f.get("name", "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}\.json$", name):
            continue
        date_str = name[:10]
        have_boards = existing_by_date.get(date_str, set())
        # 已有完整榜单的历史日期直接跳过；缺榜（如国内服务器拉不到 googleplay，或 12-14 起新增 tiktok）则补齐缺失的榜
        req_boards = {"douyin", "wechat", "appstore", "appstore_grossing", "googleplay", "steam"}
        if date_str >= "2026-12-14":
            req_boards.add("tiktok")
        if req_boards.issubset(have_boards):
            continue
        raw_req = urllib.request.Request(f["download_url"], headers={"User-Agent": "aixing-assistant"})
        with urllib.request.urlopen(raw_req, timeout=30) as r2:
            snap = json.loads(r2.read().decode("utf-8"))
        total = 0
        for plat, items in (snap.get("boards") or {}).items():
            if plat in have_boards:
                continue
            total += upsert_items(conn, date_str, plat, items or [])
        if total > 0:
            imported.append({"date": date_str, "count": total})
    return {"ok": True, "repo": repo, "imported": imported, "cloudDays": len([x for x in files if x.get("name", "").endswith(".json")])}


def run_auto_ai_eval(max_batches=12):
    """若已配置大模型 Key，自动对各榜新上榜、未评估的游戏补做 AI 玩法与复刻评估。"""
    with get_conn() as conn:
        r_cfg = conn.execute("SELECT llm_key, gemini_key FROM ai_settings WHERE id = 1").fetchone()
        if not r_cfg or not (r_cfg["llm_key"] or r_cfg["gemini_key"]):
            return 0
    total_eval = 0
    batches = 0
    for board in ("douyin", "wechat", "tiktok", "appstore", "googleplay", "steam"):
        while batches < max_batches:
            try:
                with get_conn() as conn:
                    res = run_batch_ai_eval(conn, board, "", 15)
                ev = int(res.get("evaluated") or 0)
                rem = int(res.get("remaining") or 0)
                total_eval += ev
                batches += 1
                if ev <= 0 or rem <= 0:
                    break
                time.sleep(1.5)
            except Exception as ex:
                print(f"[自动AI评估] {board} 跳过: {ex}", flush=True)
                break
        if batches >= max_batches:
            break
    if total_eval > 0:
        print(f"[自动AI评估] 本轮自动完成 {total_eval} 款新游评估", flush=True)
    return total_eval


ACTIVE_PROJ_PATH = os.path.join(DATA_DIR, "active_project.json")


def get_active_project_id(conn=None):
    try:
        if os.path.isfile(ACTIVE_PROJ_PATH):
            pid = str(json.load(open(ACTIVE_PROJ_PATH, "r", encoding="utf-8")).get("projectId") or "").strip()
            if pid:
                return pid
    except Exception:
        pass
    if conn is not None:
        r = conn.execute("SELECT project_id FROM projects ORDER BY updated_at DESC LIMIT 1").fetchone()
        if r:
            return r["project_id"]
    return ""


def set_active_project_id(pid):
    try:
        with open(ACTIVE_PROJ_PATH, "w", encoding="utf-8") as f:
            json.dump({"projectId": str(pid or ""), "updatedAt": datetime.now().isoformat()}, f, ensure_ascii=False)
    except Exception:
        pass


def strip_large_base64(text):
    """清理大体积内嵌 Base64 图片字符串，保证训练样本与差异备份干净轻量。"""
    return re.sub(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]{500,}", "[ASSET_IMAGE_URL]", str(text or ""))


def save_project_build(conn, pid, html_code, note="", user_prompt="", prev_html=""):
    row = conn.execute("SELECT MAX(version) FROM project_builds WHERE project_id = ?", (pid,)).fetchone()
    ver = int((row[0] if row and row[0] else 0)) + 1
    bid = f"b_{uuid.uuid4().hex[:10]}"
    now = datetime.now().isoformat()
    clean_prev = strip_large_base64(prev_html)[:60000] if prev_html else ""
    conn.execute(
        "INSERT INTO project_builds (build_id, project_id, version, note, html_code, user_prompt, prev_html, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (bid, pid, ver, str(note or f"第 {ver} 版构建")[:120], html_code, str(user_prompt or "")[:2000], clean_prev, now),
    )
    conn.commit()
    return {"buildId": bid, "version": ver, "note": str(note or f"第 {ver} 版构建")[:120], "createdAt": now}


def list_project_builds(conn, pid, limit=12):
    rows = conn.execute(
        "SELECT build_id, version, note, LENGTH(html_code) AS code_len, created_at FROM project_builds WHERE project_id = ? ORDER BY version DESC LIMIT ?",
        (pid, limit),
    ).fetchall()
    return [
        {"buildId": r["build_id"], "version": r["version"], "note": r["note"], "codeLen": r["code_len"], "createdAt": r["created_at"]}
        for r in rows
    ]


def lookup_project_by_mcp_token(conn, token):
    tok = str(token or "").strip()
    if not tok:
        return ""
    r = conn.execute("SELECT project_id FROM projects WHERE mcp_token = ?", (tok,)).fetchone()
    return r["project_id"] if r else ""


def make_game_slug(name, pid=""):
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "-", (name or "").lower()).strip("-")
    if len(ascii_part) >= 3:
        return ascii_part[:28]
    tail = (pid or uuid.uuid4().hex)[:8].replace("p_", "")
    return f"g-{tail}"


def inject_aixing_sdk(html_code, slug):
    code = str(html_code or "")
    m = re.search(r"<!DOCTYPE html[\s\S]*?</html>", code, re.I) or re.search(r"<html[\s\S]*?</html>", code, re.I)
    if m:
        code = m.group(0)
    if "aixing_sdk.js" not in code:
        snippet = f'<script src="/sdk/aixing_sdk.js"></script><script>if(window.Aixing){{Aixing.init({{slug:{json.dumps(slug)}}});}}</script>'
        if "</head>" in code.lower():
            code = re.sub(r"</head>", snippet + "</head>", code, count=1, flags=re.I)
        elif "</body>" in code.lower():
            code = re.sub(r"</body>", snippet + "</body>", code, count=1, flags=re.I)
        else:
            code = snippet + "\n" + code
    return code


def get_play_stats(conn, slug):
    rows = conn.execute(
        "SELECT session_id, event, data_json, duration_sec FROM play_events WHERE slug = ?", (slug,)
    ).fetchall()
    sess_max_dur = {}
    sess_events = {}
    device_cnt = {}
    level_stats = {}
    for r in rows:
        sid = r["session_id"] or "anon"
        sess_max_dur[sid] = max(sess_max_dur.get(sid, 0), int(r["duration_sec"] or 0))
        sess_events.setdefault(sid, set()).add(r["event"])
        try:
            d = json.loads(r["data_json"] or "{}")
        except Exception:
            d = {}
        if r["event"] == "game_start" and d.get("device"):
            dev = str(d["device"])
            device_cnt[dev] = device_cnt.get(dev, 0) + 1
        if r["event"] in ("level_start", "level_win", "level_fail"):
            lv = int(d.get("level") or 1)
            ls = level_stats.setdefault(lv, {"level": lv, "starts": 0, "wins": 0, "fails": 0, "remainPcts": [], "secs": []})
            if r["event"] == "level_start":
                ls["starts"] += 1
            elif r["event"] == "level_win":
                ls["wins"] += 1
                if d.get("lvSec") is not None:
                    ls["secs"].append(int(d["lvSec"]))
            elif r["event"] == "level_fail":
                ls["fails"] += 1
                if d.get("remainPct") is not None:
                    ls["remainPcts"].append(float(d["remainPct"]))
    total_sessions = len(sess_max_dur)
    avg_dur = round(sum(sess_max_dur.values()) / total_sessions, 1) if total_sessions else 0.0
    stay30_cnt = sum(1 for sid, evs in sess_events.items() if "stay_30s" in evs or sess_max_dur.get(sid, 0) >= 30)
    restart_cnt = sum(1 for evs in sess_events.values() if "game_restart" in evs or "level_retry" in evs)
    ad_cnt = sum(1 for evs in sess_events.values() if "ad_click" in evs or "ad_complete" in evs)
    share_cnt = sum(1 for evs in sess_events.values() if "share_click" in evs)
    win_cnt = sum(1 for r in rows if r["event"] == "level_win")
    fail_cnt = sum(1 for r in rows if r["event"] == "level_fail")

    level_funnel = []
    for lv in sorted(level_stats):
        ls = level_stats[lv]
        denom = max(ls["starts"], ls["wins"] + ls["fails"], 1)
        level_funnel.append({
            "level": lv,
            "starts": ls["starts"],
            "wins": ls["wins"],
            "fails": ls["fails"],
            "passRate": round((ls["wins"] / denom) * 100, 1),
            "avgWinSec": round(sum(ls["secs"]) / len(ls["secs"]), 1) if ls["secs"] else None,
            "avgFailRemainPct": round(sum(ls["remainPcts"]) / len(ls["remainPcts"]), 1) if ls["remainPcts"] else None,
        })

    regions = [
        {"region": r["region"], "players": r["cnt"], "passes": r["passes"]}
        for r in conn.execute(
            "SELECT region, COUNT(*) AS cnt, SUM(passed) AS passes FROM play_scores WHERE slug = ? GROUP BY region ORDER BY passes DESC, cnt DESC LIMIT 10",
            (slug,),
        ).fetchall()
    ]
    return {
        "slug": slug,
        "totalSessions": total_sessions,
        "avgDurationSec": avg_dur,
        "stay30sRate": round((stay30_cnt / total_sessions) * 100, 1) if total_sessions else 0.0,
        "restartRate": round((restart_cnt / total_sessions) * 100, 1) if total_sessions else 0.0,
        "adClickRate": round((ad_cnt / total_sessions) * 100, 1) if total_sessions else 0.0,
        "shareClickRate": round((share_cnt / total_sessions) * 100, 1) if total_sessions else 0.0,
        "levelWins": win_cnt,
        "levelFails": fail_cnt,
        "levelFunnel": level_funnel,
        "deviceBreakdown": device_cnt,
        "regions": regions,
    }


def list_published_games(conn):
    rows = conn.execute(
        "SELECT slug, project_id, name, category, description, published_at, updated_at FROM published_games ORDER BY updated_at DESC"
    ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["stats"] = get_play_stats(conn, r["slug"])
        item["playUrl"] = f"/play/{r['slug']}"
        out.append(item)
    return out


def get_lan_ip():
    import socket
    cands = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip.startswith(("127.", "169.254.", "198.18.", "198.19.")):
                continue
            if ip not in cands:
                cands.append(ip)
    except Exception:
        pass
    for prefix in ("192.168.", "10.", "172."):
        for ip in cands:
            if ip.startswith(prefix):
                return ip
    if cands:
        return cands[0]
    return "127.0.0.1"


def publish_project_to_play(conn, pid, req_slug="", desc=""):
    prow = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
    if not prow:
        raise ValueError("项目不存在")
    proj = serialize_project(conn, prow)
    demo = (proj.get("aiResult") or {}).get("demo") or ""
    if not demo.strip():
        raise ValueError("该项目还没有可玩原型 DEMO，请先生成或通过 MCP 推送游戏代码。")
    existing = conn.execute("SELECT slug FROM published_games WHERE project_id = ? LIMIT 1", (pid,)).fetchone()
    slug = re.sub(r"[^a-zA-Z0-9_-]", "", req_slug or "") or (existing["slug"] if existing else make_game_slug(proj["name"], pid))
    now = datetime.now().isoformat()
    final_desc = desc.strip() or proj.get("reskinTheme") or f"{proj.get('category', '轻度休闲')} · 即点即玩"
    conn.execute(
        """
        INSERT INTO published_games (slug, project_id, name, category, description, html_code, published_at, updated_at)
        VALUES (?,?,?,?,?,?,?,?)
        ON CONFLICT(slug) DO UPDATE SET
            project_id=excluded.project_id, name=excluded.name, category=excluded.category,
            description=excluded.description, html_code=excluded.html_code, updated_at=excluded.updated_at
        """,
        (slug, pid, proj["name"], proj.get("category") or "轻度休闲", final_desc, demo, now, now),
    )
    conn.commit()
    return {"ok": True, "slug": slug, "playUrl": f"/play/{slug}", "lanUrl": f"http://{get_lan_ip()}:{PORT}/play/{slug}", "stats": get_play_stats(conn, slug)}


def build_play_square_html(games):
    cards = ""
    for g in games:
        st = g["stats"]
        cards += f"""
        <a class="gcard" href="/play/{g['slug']}">
          <div class="ghead">
            <span class="gtag">{g['category'] or '轻度休闲'}</span>
            <span class="gstat">{st['totalSessions']} 人玩过 · 均时 {st['avgDurationSec']}s</span>
          </div>
          <h3>{g['name']}</h3>
          <p>{g['description']}</p>
          <div class="gfoot"><span class="play-btn">立即开玩 →</span></div>
        </a>"""
    if not cards:
        cards = '<div class="empty">暂未发布试玩游戏，请在艾星工作台第 3 页或通过 Codex MCP 发布第一款游戏。</div>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>艾星试玩展厅 · 扫码即玩</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:"Microsoft YaHei",-apple-system,sans-serif;background:#181c24;color:#eef2f7;min-height:100vh;padding:24px 16px 48px}}
  .wrap{{max-width:960px;margin:0 auto}}
  header{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:24px;padding-bottom:16px;border-bottom:1px solid #2b3242}}
  header h1{{font-size:24px}}
  header span{{font-size:13px;color:#94a3b8}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:16px}}
  .gcard{{text-decoration:none;color:inherit;background:#222836;border:1px solid #30394d;border-radius:16px;padding:18px;display:flex;flex-direction:column;gap:10px;transition:border-color .15s,transform .15s}}
  .gcard:hover{{border-color:#3b82f6;transform:translateY(-2px)}}
  .ghead{{display:flex;justify-content:space-between;align-items:center;font-size:12px}}
  .gtag{{padding:3px 9px;border-radius:999px;background:rgba(59,130,246,.18);color:#93c5fd;font-weight:600}}
  .gstat{{color:#94a3b8}}
  .gcard h3{{font-size:19px}}
  .gcard p{{font-size:13.5px;color:#cbd5e1;line-height:1.55;flex:1}}
  .gfoot{{margin-top:6px}}
  .play-btn{{display:inline-block;padding:8px 16px;border-radius:10px;background:#2563eb;color:#fff;font-size:13.5px;font-weight:700}}
  .empty{{grid-column:1/-1;text-align:center;padding:60px 20px;color:#94a3b8;background:#222836;border-radius:16px;border:1px dashed #30394d}}
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <div><h1>艾星游科 · 试玩展厅</h1><span>即点即玩 · 零安装 · 自动采集真实游玩反馈</span></div>
      <a href="/" style="color:#93c5fd;text-decoration:none;font-size:13px">进入管理后台 ↗</a>
    </header>
    <div class="grid">{cards}</div>
  </div>
</body>
</html>"""


def build_h5_export_zip(conn, pid):
    import io, zipfile
    prow = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
    if not prow:
        raise ValueError("项目不存在")
    proj = serialize_project(conn, prow)
    demo = (proj.get("aiResult") or {}).get("demo") or ""
    if not demo.strip():
        raise ValueError("该项目暂无可玩原型 DEMO，请先生成或通过 MCP 推送游戏代码。")
    slug = make_game_slug(proj["name"], pid)
    sdk_path = os.path.join(ROOT_DIR, "sdk", "aixing_sdk.js")
    sdk_code = open(sdk_path, "r", encoding="utf-8").read() if os.path.isfile(sdk_path) else ""
    # 导出为离线自包含 H5 包（引用同目录 aixing_sdk.js）
    html_clean = inject_aixing_sdk(demo, slug).replace("/sdk/aixing_sdk.js", "./aixing_sdk.js")
    readme = (
        f"游戏名称：{proj['name']}\n"
        f"分类 / 变现：{proj.get('category', '')} / {proj.get('monetization', 'IAA')}\n"
        f"换皮方向：{proj.get('reskinTheme', '')}\n\n"
        "=== 国内外极速验证上架指南 ===\n"
        "1. 海外 itch.io（当天秒上、零软著）：新建 Web 项目 -> 直接上传本 ZIP 压缩包 -> 勾选 'This file will be played in the browser' 即可。\n"
        "2. 海外 CrazyGames / Poki（3-7天过审、美金广告分成）：注册开发者 -> 上传本 ZIP -> 将 aixing_sdk.js 中的 showRewardAd 对接官方广告回调。\n"
        "3. 国内 TapTap 小游戏 / 抖音 / 微信小游戏（纯 IAA 免版号）：备好企业软著与小程序备案 -> 将本 H5 工程导入对应开发者工具并替换 showRewardAd 为官方激励视频 API。\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("index.html", html_clean.encode("utf-8"))
        zf.writestr("aixing_sdk.js", sdk_code.encode("utf-8"))
        zf.writestr("README_多端上架指南.txt", readme.encode("utf-8"))
    return f"{slug}_h5_pack.zip", buf.getvalue()


def detect_local_mcp_clients():
    """检测本机已安装的 AI 编程工具（只检查标准目录与 MCP 配置是否已写入 aixing-mcp，绝不读取任何登录密钥）。"""
    home = os.path.expanduser("~")
    mcp_script = os.path.join(ROOT_DIR, "mcp_server.py").replace("\\", "/")

    def json_has_aixing(path):
        if not os.path.isfile(path):
            return False
        try:
            data = json.load(open(path, "r", encoding="utf-8"))
            return "aixing-mcp" in (data.get("mcpServers") or {})
        except Exception:
            return False

    def toml_has_aixing(path):
        if not os.path.isfile(path):
            return False
        try:
            txt = open(path, "r", encoding="utf-8", errors="ignore").read()
            return "mcp_servers.aixing-mcp" in txt or 'mcp_servers."aixing-mcp"' in txt
        except Exception:
            return False

    ag_dir = os.path.join(home, ".gemini", "antigravity")
    ag_cfg = os.path.join(ag_dir, "mcp_config.json")
    cx_dir = os.path.join(home, ".codex")
    cx_cfg = os.path.join(cx_dir, "config.toml")
    cu_dir = os.path.join(home, ".cursor")
    cu_cfg = os.path.join(cu_dir, "mcp.json")

    return {
        "ok": True,
        "mcpScript": mcp_script,
        "clients": [
            {
                "id": "antigravity",
                "name": "反重力 Antigravity",
                "installed": os.path.isdir(ag_dir),
                "loggedIn": os.path.isdir(ag_dir),
                "connected": json_has_aixing(ag_cfg),
                "configPath": ag_cfg,
            },
            {
                "id": "codex",
                "name": "Codex",
                "installed": os.path.isdir(cx_dir),
                "loggedIn": os.path.isfile(os.path.join(cx_dir, "auth.json")),
                "connected": toml_has_aixing(cx_cfg),
                "configPath": cx_cfg,
            },
            {
                "id": "cursor",
                "name": "Cursor",
                "installed": os.path.isdir(cu_dir),
                "loggedIn": os.path.isdir(cu_dir),
                "connected": json_has_aixing(cu_cfg),
                "configPath": cu_cfg,
            },
        ],
    }


def connect_local_mcp_client(client_id):
    """安全将 aixing-mcp 注册到本机指定 AI 编程工具的标准 MCP 配置文件中（保留原有全部配置）。"""
    home = os.path.expanduser("~")
    mcp_script = os.path.join(ROOT_DIR, "mcp_server.py").replace("\\", "/")

    if client_id in ("antigravity", "cursor"):
        cfg_path = (
            os.path.join(home, ".gemini", "antigravity", "mcp_config.json")
            if client_id == "antigravity"
            else os.path.join(home, ".cursor", "mcp.json")
        )
        os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
        data = {}
        if os.path.isfile(cfg_path):
            try:
                data = json.load(open(cfg_path, "r", encoding="utf-8"))
            except Exception:
                data = {}
        servers = data.setdefault("mcpServers", {})
        servers["aixing-mcp"] = {"command": "python", "args": [mcp_script]}
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return {"ok": True, "client": client_id, "configPath": cfg_path, "message": f"已自动连接 {client_id}（重启或刷新该客户端 MCP 即可生效）"}

    if client_id == "codex":
        cfg_path = os.path.join(home, ".codex", "config.toml")
        os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
        existing = open(cfg_path, "r", encoding="utf-8", errors="ignore").read() if os.path.isfile(cfg_path) else ""
        if "mcp_servers.aixing-mcp" not in existing and 'mcp_servers."aixing-mcp"' not in existing:
            block = (
                '\n[mcp_servers."aixing-mcp"]\n'
                'command = "python"\n'
                f'args = ["{mcp_script}"]\n'
            )
            with open(cfg_path, "a", encoding="utf-8") as f:
                f.write(block)
        return {"ok": True, "client": client_id, "configPath": cfg_path, "message": "已自动写入 Codex MCP 配置（新开 Codex 会话即可直接调用 aixing-mcp）"}

    raise ValueError("不支持的客户端类型")


def backup_sqlite_db(force=False):
    """使用 SQLite 在线备份 API 做每日冷备份，保留最近 BACKUP_KEEP_DAYS 份，并发读写安全。"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    fname = f"tracker_{today}.db"
    dst = os.path.join(BACKUP_DIR, fname)
    if (not force) and os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return {"ok": True, "skipped": True, "file": fname, "sizeKB": round(os.path.getsize(dst) / 1024, 1)}
    if not os.path.isfile(DB_PATH):
        return {"ok": False, "error": "数据库文件不存在"}
    tmp = dst + ".tmp"
    src_conn = sqlite3.connect(DB_PATH)
    dst_conn = sqlite3.connect(tmp)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    os.replace(tmp, dst)
    # 清理超出保留天数的旧备份
    files = sorted(
        f for f in os.listdir(BACKUP_DIR)
        if f.startswith("tracker_") and f.endswith(".db") and os.path.isfile(os.path.join(BACKUP_DIR, f))
    )
    removed = []
    while len(files) > BACKUP_KEEP_DAYS:
        old = files.pop(0)
        try:
            os.remove(os.path.join(BACKUP_DIR, old))
            removed.append(old)
        except Exception:
            pass
    return {
        "ok": True,
        "skipped": False,
        "file": fname,
        "path": dst,
        "sizeKB": round(os.path.getsize(dst) / 1024, 1),
        "kept": len(files),
        "removed": removed,
    }


def list_sqlite_backups():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    items = []
    for f in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if not (f.startswith("tracker_") and f.endswith(".db")):
            continue
        p = os.path.join(BACKUP_DIR, f)
        if not os.path.isfile(p):
            continue
        st = os.stat(p)
        items.append({
            "file": f,
            "sizeKB": round(st.st_size / 1024, 1),
            "updatedAt": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        })
    return {"ok": True, "backupDir": BACKUP_DIR, "keepDays": BACKUP_KEEP_DAYS, "backups": items}


def auto_sync_loop():
    """后台自动同步：启动时先补云端历史与缺失榜，再刷新当天实时榜，并自动 AI 评估新上榜游戏；之后每 4 小时重复。"""
    while True:
        try:
            with get_conn() as conn:
                if load_cloud_cfg().get("repo"):
                    try:
                        cr = run_cloud_sync(conn)
                        if cr.get("imported"):
                            print(f"[云端同步] 补入 {len(cr['imported'])} 天：{cr['imported']}", flush=True)
                    except Exception as ex:
                        print(f"[云端同步] 失败: {ex}", flush=True)
                r = run_live_sync(conn)
                print(f"[自动同步] {r['date']} 共 {r['total']} 条 {r['counts']} {r['errors'] or ''}", flush=True)
            run_auto_ai_eval(max_batches=12)
            try:
                bk = backup_sqlite_db(force=False)
                if bk.get("ok") and not bk.get("skipped"):
                    print(f"[自动备份] 已生成 {bk['file']} ({bk['sizeKB']} KB, 当前保留 {bk['kept']} 份)", flush=True)
            except Exception as ex:
                print(f"[自动备份] 失败: {ex}", flush=True)
        except Exception as ex:
            print(f"[自动同步] 失败: {ex}", flush=True)
        time.sleep(4 * 3600)


class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def end_headers(self):
        if self.path.split("?")[0].endswith(("/", ".html", ".css", ".js")):
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def send_json(self, payload, status=200, cors=False):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.end_headers()

    def get_active_auth(self):
        try:
            with get_conn() as conn:
                r = conn.execute("SELECT username, password FROM auth_settings WHERE id = 1").fetchone()
                if r and r["password"]:
                    return r["username"] or "admin", r["password"]
        except Exception:
            pass
        return APP_USER, APP_PASS

    def extract_mcp_token(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        tok = (qs.get("token") or [""])[0].strip()
        if not tok:
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                tok = auth[7:].strip()
        return tok

    def check_auth(self):
        # 公开试玩展厅、SDK、游玩埋点与排行榜免密放行，方便手机扫码即玩
        parsed = urlparse(self.path)
        req_path = parsed.path
        if (
            req_path in ("/play", "/play/", "/sdk/aixing_sdk.js", "/api/play/event", "/api/play/score", "/api/play/leaderboard", "/api/play/games")
            or req_path.startswith("/play/")
        ):
            return True
        # /mcp 携带合法单项目独立 Token 时直接放行（免暴露管理员密码，且死锁到该项目）
        if req_path == "/mcp":
            tok = self.extract_mcp_token()
            if tok:
                with get_conn() as conn:
                    if lookup_project_by_mcp_token(conn, tok):
                        return True
        exp_user, exp_pass = self.get_active_auth()
        if not exp_pass:
            return True
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth[6:]).decode("utf-8", "ignore")
                if ":" in decoded:
                    u, p = decoded.split(":", 1)
                    if u == exp_user and p == exp_pass:
                        return True
            except Exception:
                pass
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Aixing Assistant"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write("需要登录：请输入管理员账号和密码".encode("utf-8"))
        return False

    def send_html(self, html_str, status=200):
        body = html_str.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.check_auth():
            return
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            # /play 公开试玩展厅 & /play/<slug> 全屏扫码即玩
            if parsed.path in ("/play", "/play/"):
                with get_conn() as conn:
                    return self.send_html(build_play_square_html(list_published_games(conn)))
            m_play = re.match(r"^/play/([A-Za-z0-9_-]+)$", parsed.path)
            if m_play:
                slug = m_play.group(1)
                with get_conn() as conn:
                    row = conn.execute("SELECT html_code FROM published_games WHERE slug = ?", (slug,)).fetchone()
                if not row:
                    return self.send_html("<h3>未找到该试玩游戏，请返回 <a href='/play'>艾星试玩展厅</a></h3>", 404)
                return self.send_html(inject_aixing_sdk(row["html_code"], slug))
            # 手机浏览器访问根路径时自动进入独立手机版 /m.html，PC 端保持原样不动
            if parsed.path in ("/", "/index.html"):
                qs = parse_qs(parsed.query)
                ua = self.headers.get("User-Agent", "")
                if "desktop" not in qs and re.search(r"Mobile|Android|iPhone|iPod|MicroMessenger", ua, re.I):
                    self.send_response(302)
                    self.send_header("Location", "/m.html")
                    self.end_headers()
                    return
            return super().do_GET()

        qs = parse_qs(parsed.query)
        try:
            with get_conn() as conn:
                if parsed.path == "/api/status":
                    dates = list_dates(conn)
                    pcnt = conn.execute("SELECT count(*) FROM projects").fetchone()[0]
                    return self.send_json({"ok": True, "dates": dates, "hasData": len(dates) > 0, "projectCount": pcnt, "cloudRepo": load_cloud_cfg().get("repo", "")})

                if parsed.path == "/api/game/history":
                    btype = (qs.get("board") or ["douyin"])[0]
                    gid = (qs.get("gameId") or [""])[0]
                    try:
                        days = int((qs.get("days") or ["30"])[0])
                    except ValueError:
                        days = 30
                    return self.send_json(get_game_history(conn, btype, gid, days))

                if parsed.path == "/api/rankings":
                    btype = (qs.get("type") or ["mini"])[0]
                    req_date = (qs.get("date") or [""])[0]
                    try:
                        cmp_days = int((qs.get("compare") or ["1"])[0])
                    except ValueError:
                        cmp_days = 1
                    return self.send_json(build_rankings(conn, btype, req_date, cmp_days))

                if parsed.path == "/api/meta":
                    w = [r["game_id"] for r in conn.execute("SELECT game_id FROM watchlist").fetchall()]
                    n = {r["game_id"]: r["content"] for r in conn.execute("SELECT game_id, content FROM notes").fetchall()}
                    c_map = {}
                    for r in conn.execute("SELECT * FROM custom_creatives ORDER BY created_at DESC").fetchall():
                        c_map.setdefault(r["game_id"], []).append(
                            {"cid": r["cid"], "copy": r["copy"], "url": r["url"], "hook": r["hook"], "style": r["style"], "format": r["format"]}
                        )
                    return self.send_json({"watchlist": w, "notes": n, "creatives": c_map})

                if parsed.path == "/api/projects":
                    rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
                    return self.send_json({"projects": [serialize_project(conn, r) for r in rows]})

                if parsed.path == "/api/play/games":
                    return self.send_json({"ok": True, "games": list_published_games(conn)}, cors=True)

                if parsed.path == "/api/play/stats":
                    slug = (qs.get("slug") or [""])[0]
                    return self.send_json({"ok": True, "stats": get_play_stats(conn, slug)}, cors=True)

                if parsed.path == "/api/play/leaderboard":
                    slug = (qs.get("slug") or [""])[0]
                    top_p = [
                        dict(r)
                        for r in conn.execute(
                            "SELECT player_name, region, score, passed, created_at FROM play_scores WHERE slug = ? ORDER BY score DESC LIMIT 15",
                            (slug,),
                        ).fetchall()
                    ]
                    regions = [
                        {"region": r["region"], "players": r["cnt"], "passes": r["passes"]}
                        for r in conn.execute(
                            "SELECT region, COUNT(*) AS cnt, SUM(passed) AS passes FROM play_scores WHERE slug = ? GROUP BY region ORDER BY passes DESC, cnt DESC LIMIT 10",
                            (slug,),
                        ).fetchall()
                    ]
                    tot = conn.execute("SELECT COUNT(*), SUM(passed) FROM play_scores WHERE slug = ?", (slug,)).fetchone()
                    pass_rate = round((int(tot[1] or 0) / int(tot[0])) * 100, 1) if tot and tot[0] else 0.0
                    return self.send_json({"ok": True, "topPlayers": top_p, "regions": regions, "passRate": pass_rate}, cors=True)

                if parsed.path == "/api/mcp/stats":
                    traj_cnt = conn.execute("SELECT count(*) FROM mcp_trajectories").fetchone()[0]
                    pub_cnt = conn.execute("SELECT count(*) FROM published_games").fetchone()[0]
                    ev_cnt = conn.execute("SELECT count(*) FROM play_events").fetchone()[0]
                    return self.send_json({"ok": True, "trajectories": traj_cnt, "publishedGames": pub_cnt, "playEvents": ev_cnt})

                if parsed.path == "/api/mcp/clients":
                    host = (self.headers.get("Host") or "").split(":")[0]
                    if host not in ("127.0.0.1", "localhost"):
                        return self.send_json({"ok": True, "isCloud": True, "clients": []})
                    return self.send_json(detect_local_mcp_clients())

                if parsed.path == "/api/backup/list":
                    return self.send_json(list_sqlite_backups())

                if parsed.path == "/api/dataset/export.jsonl":
                    rows = conn.execute(
                        """
                        SELECT b.project_id, p.name, p.category, b.version, b.note, b.user_prompt, b.prev_html, b.html_code
                        FROM project_builds b LEFT JOIN projects p ON p.project_id = b.project_id
                        WHERE LENGTH(b.html_code) > 100
                        ORDER BY b.created_at ASC
                        """
                    ).fetchall()
                    lines = []
                    for r in rows:
                        req_txt = (r["user_prompt"] or r["note"] or "优化小游戏版本").strip()
                        u_msg = f"项目：《{r['name'] or r['project_id']}》（{r['category'] or '轻度休闲'}）\n用户需求：{req_txt}"
                        if r["prev_html"]:
                            u_msg += f"\n\n【修改前代码】\n{strip_large_base64(r['prev_html'])[:14000]}"
                        sample = {
                            "messages": [
                                {"role": "system", "content": "你是艾星游科专属轻度小游戏主程，严格遵循玩家心理学卡点、地域排行社交、战绩传播与 aixing_sdk.js 规范，输出完整可运行单文件 HTML5 游戏。"},
                                {"role": "user", "content": u_msg},
                                {"role": "assistant", "content": strip_large_base64(r["html_code"])},
                            ]
                        }
                        lines.append(json.dumps(sample, ensure_ascii=False))
                    body_bytes = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="aixing_train.jsonl"')
                    self.send_header("Content-Length", str(len(body_bytes)))
                    self.end_headers()
                    self.wfile.write(body_bytes)
                    return

                m_blds = re.match(r"^/api/projects/([^/]+)/builds$", parsed.path)
                if m_blds:
                    return self.send_json({"ok": True, "builds": list_project_builds(conn, m_blds.group(1))})

                m_exp = re.match(r"^/api/projects/([^/]+)/export-h5$", parsed.path)
                if m_exp:
                    try:
                        fname, zbytes = build_h5_export_zip(conn, m_exp.group(1))
                        self.send_response(200)
                        self.send_header("Content-Type", "application/zip")
                        self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                        self.send_header("Content-Length", str(len(zbytes)))
                        self.end_headers()
                        self.wfile.write(zbytes)
                        return
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                if parsed.path == "/api/auth/settings":
                    u, p = self.get_active_auth()
                    return self.send_json({"username": u, "hasPassword": bool(p)})

                if parsed.path == "/api/ai/settings":
                    r = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
                    if not r:
                        return self.send_json({
                            "geminiModel": "gemini-2.5-flash",
                            "llmBase": "https://api.deepseek.com/v1",
                            "llmModel": "deepseek-chat",
                            "hasGeminiKey": False,
                            "hasLlmKey": False,
                        })
                    return self.send_json({
                        "geminiModel": r["gemini_model"],
                        "llmBase": r["llm_base"],
                        "llmModel": r["llm_model"],
                        "hasGeminiKey": bool(r["gemini_key"]),
                        "hasLlmKey": bool(r["llm_key"]),
                    })

            return self.send_json({"error": "Not found"}, 404)
        except Exception as e:
            return self.send_json({"error": str(e)}, 500)

    def do_POST(self):
        if not self.check_auth():
            return
        parsed = urlparse(self.path)
        # 标准 Streamable HTTP MCP 入口（供 Codex / 反重力 / Cursor 直接通过网址连接）
        if parsed.path == "/mcp":
            try:
                import mcp_server
                req = self.read_json()
                req_id = req.get("id")
                method = req.get("method", "")
                params = req.get("params") or {}
                if method == "initialize":
                    return self.send_json({
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {"tools": {}},
                            "serverInfo": {"name": "aixing-mcp", "version": "1.0.0"},
                        },
                    }, cors=True)
                if method == "notifications/initialized":
                    self.send_response(202)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    return
                if method == "tools/list":
                    return self.send_json({"jsonrpc": "2.0", "id": req_id, "result": {"tools": mcp_server.TOOLS}}, cors=True)
                if method == "tools/call":
                    tname = params.get("name", "")
                    targs = params.get("arguments") or {}
                    tok = self.extract_mcp_token()
                    forced_pid = ""
                    if tok:
                        with get_conn() as conn:
                            forced_pid = lookup_project_by_mcp_token(conn, tok)
                    try:
                        out = mcp_server.handle_tool_call(tname, targs, forced_pid=forced_pid)
                        return self.send_json({
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]},
                        }, cors=True)
                    except Exception as ex:
                        return self.send_json({
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "result": {"isError": True, "content": [{"type": "text", "text": f"ERROR: {ex}"}]},
                        }, cors=True)
                return self.send_json({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}, cors=True)
            except Exception as ex:
                return self.send_json({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(ex)}}, 500, cors=True)

        if not parsed.path.startswith("/api/"):
            return self.send_json({"error": "Method not allowed"}, 405)
        try:
            # 原始二进制上传手机录屏并自动调用 ffmpeg 抽 6 张实机关键帧
            m_vid = re.match(r"^/api/projects/([^/]+)/upload-video$", parsed.path)
            if m_vid:
                import shutil, subprocess
                pid = m_vid.group(1)
                qs = parse_qs(parsed.query)
                orig_name = (qs.get("filename") or ["record.mp4"])[0]
                ext = os.path.splitext(orig_name)[1].lower()
                if ext not in (".mp4", ".mov", ".webm", ".m4v"):
                    ext = ".mp4"
                length = int(self.headers.get("Content-Length", "0") or 0)
                if length <= 0 or length > 150 * 1024 * 1024:
                    return self.send_json({"ok": False, "error": "视频大小需在 150MB 以内"}, 400)
                raw = self.rfile.read(length)
                pdir = os.path.join(UPLOAD_DIR, pid)
                os.makedirs(pdir, exist_ok=True)
                vid_id = uuid.uuid4().hex[:10]
                vid_disk = f"vid_{vid_id}{ext}"
                vid_path = os.path.join(pdir, vid_disk)
                with open(vid_path, "wb") as f:
                    f.write(raw)
                vid_rel = f"data/uploads/{pid}/{vid_disk}"

                # 用 ffprobe + ffmpeg 按时间轴均匀抽取 12 张带时间戳的实机关键帧
                if shutil.which("ffmpeg"):
                    with get_conn() as conn:
                        frames_saved, dur = extract_video_keyframes(
                            conn, pid, vid_path, pdir,
                            label_prefix="录屏", num_frames=12, note_tag=f"vframe:{vid_disk}"
                        )
                        prow = conn.execute("SELECT capture_links_json FROM projects WHERE project_id = ?", (pid,)).fetchone()
                        if prow:
                            try:
                                links = json.loads(prow["capture_links_json"] or "[]")
                            except Exception:
                                links = []
                            links.insert(0, {
                                "kind": "local_video",
                                "title": f"本地录屏：{os.path.basename(orig_name)[:30]}",
                                "url": "/" + vid_rel,
                                "duration": f"{int(dur // 60)}:{int(dur % 60):02d}",
                            })
                            conn.execute(
                                "UPDATE projects SET capture_links_json=?, updated_at=? WHERE project_id=?",
                                (json.dumps(links, ensure_ascii=False), datetime.now().isoformat(), pid),
                            )
                        conn.commit()
                        row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
                        return self.send_json({
                            "ok": True,
                            "framesSaved": frames_saved,
                            "message": f"录屏已上传，按时间轴抽取 {frames_saved} 张实机关键帧并加入页内播放器（已同步给 Codex / MCP）",
                            "project": serialize_project(conn, row) if row else None,
                        })
                return self.send_json({"ok": False, "error": "服务器未安装 ffmpeg，无法自动抽帧"}, 400)

            body = self.read_json()
            with get_conn() as conn:
                if parsed.path in ("/api/snapshots/import", "/api/sync/browser"):
                    date_str = str(body.get("date") or datetime.now().strftime("%Y-%m-%d"))[:10]
                    btype = str(body.get("boardType") or "mini")
                    cnt = upsert_items(conn, date_str, btype, body.get("items") or [])
                    return self.send_json({"ok": True, "count": cnt, "date": date_str}, cors=True)

                if parsed.path == "/api/sync/live":
                    return self.send_json(run_live_sync(conn))

                if parsed.path == "/api/sync/cloud":
                    try:
                        return self.send_json(run_cloud_sync(conn))
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex), "imported": []}, 400)

                if parsed.path == "/api/cloud/config":
                    repo = str(body.get("repo") or "").strip()
                    repo = re.sub(r"^https?://github\.com/", "", repo).strip("/").removesuffix(".git")
                    save_cloud_cfg({"repo": repo, "branch": str(body.get("branch") or "main")})
                    return self.send_json({"ok": True, "repo": repo})

                if parsed.path == "/api/games":
                    date_str = str(body.get("date") or datetime.now().strftime("%Y-%m-%d"))[:10]
                    cnt = upsert_items(conn, date_str, str(body.get("type") or "mini"), [body])
                    return self.send_json({"ok": True, "count": cnt, "date": date_str})

                if parsed.path == "/api/projects":
                    pid = f"p_{int(time.time() * 1000)}"
                    now = datetime.now().isoformat()
                    mode = "original" if str(body.get("projectMode") or "").strip().lower() == "original" else "clone"
                    name = str(body.get("name") or ("未命名原创项目" if mode == "original" else "未命名复刻项目")).strip()
                    hook = str(body.get("hook") or "")
                    ua_default = {
                        "cpi": 1.8, "ecpm": 45, "ipu": 8, "d1": 35, "d7": 12,
                        "scriptHook": hook or "前3秒强爽感/失败反转画面",
                        "storyboard": "",
                        "logs": [],
                    }
                    conn.execute(
                        """
                        INSERT INTO projects (
                            project_id, game_id, name, category, monetization, clone_cycle, clone_grade,
                            stage_idx, status, reskin_theme, gameplay_notes, ad_points,
                            capture_links_json, ai_result_json, checklist_json, publish_logs_json,
                            ua_plan_json, mcp_token, project_mode, created_at, updated_at
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            pid, str(body.get("gameId") or ""), name,
                            str(body.get("category") or "轻度休闲"),
                            str(body.get("monetization") or "IAA"),
                            str(body.get("cloneCycle") or "1-2周"),
                            str(body.get("cloneGrade") or ("原" if mode == "original" else "A")),
                            2, "原创立项" if mode == "original" else "体验采集", "",
                            str(body.get("gameplayNotes") or hook),
                            "激励视频：复活 / 撤回 / 翻倍奖励 / 解锁槽位",
                            json.dumps(body.get("captureLinks") or [], ensure_ascii=False),
                            json.dumps({}, ensure_ascii=False),
                            json.dumps(DEFAULT_UNITY_CHECKLIST, ensure_ascii=False),
                            json.dumps([], ensure_ascii=False),
                            json.dumps(ua_default, ensure_ascii=False),
                            f"ax_{uuid.uuid4().hex[:20]}",
                            mode,
                            now, now,
                        ),
                    )
                    conn.commit()
                    set_active_project_id(pid)
                    row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
                    return self.send_json({"ok": True, "project": serialize_project(conn, row)})

                m_tok = re.match(r"^/api/projects/([^/]+)/token/reset$", parsed.path)
                if m_tok:
                    pid = m_tok.group(1)
                    new_tok = f"ax_{uuid.uuid4().hex[:20]}"
                    conn.execute("UPDATE projects SET mcp_token = ?, updated_at = ? WHERE project_id = ?", (new_tok, datetime.now().isoformat(), pid))
                    conn.commit()
                    return self.send_json({"ok": True, "mcpToken": new_tok})

                m_rb = re.match(r"^/api/projects/([^/]+)/builds/([^/]+)/rollback$", parsed.path)
                if m_rb:
                    pid, bid = m_rb.group(1), m_rb.group(2)
                    brow = conn.execute("SELECT version, note, html_code FROM project_builds WHERE project_id = ? AND build_id = ?", (pid, bid)).fetchone()
                    prow = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
                    if not brow or not prow:
                        return self.send_json({"ok": False, "error": "版本记录不存在"}, 404)
                    proj = serialize_project(conn, prow)
                    ai_res = dict(proj.get("aiResult") or {})
                    ai_res["demo"] = brow["html_code"]
                    conn.execute("UPDATE projects SET ai_result_json = ?, updated_at = ? WHERE project_id = ?", (json.dumps(ai_res, ensure_ascii=False), datetime.now().isoformat(), pid))
                    conn.commit()
                    return self.send_json({"ok": True, "version": brow["version"], "message": f"已回滚到 v{brow['version']}（{brow['note']}）"})

                if parsed.path == "/api/projects/active":
                    pid = str(body.get("projectId") or "").strip()
                    if pid:
                        set_active_project_id(pid)
                    return self.send_json({"ok": True, "projectId": get_active_project_id(conn)})

                m_up = re.match(r"^/api/projects/([^/]+)/upload$", parsed.path)
                if m_up:
                    pid = m_up.group(1)
                    data_url = str(body.get("dataUrl") or "")
                    if "," not in data_url:
                        return self.send_json({"error": "无效的文件内容"}, 400)
                    header, b64 = data_url.split(",", 1)
                    mime = header.split(";")[0].replace("data:", "") or "image/png"
                    raw = base64.b64decode(b64)
                    safe_name = re.sub(r"[^a-zA-Z0-9._\u4e00-\u9fa5-]", "_", str(body.get("filename") or "shot.png"))
                    fid = f"f_{int(time.time() * 1000)}"
                    pdir = os.path.join(UPLOAD_DIR, pid)
                    os.makedirs(pdir, exist_ok=True)
                    disk_name = f"{fid}_{safe_name}"
                    disk_path = os.path.join(pdir, disk_name)
                    with open(disk_path, "wb") as f:
                        f.write(raw)
                    rel = f"data/uploads/{pid}/{disk_name}"
                    conn.execute(
                        "INSERT INTO project_files (file_id, project_id, filename, mime, rel_path, note, created_at) VALUES (?,?,?,?,?,?,?)",
                        (fid, pid, safe_name, mime, rel, str(body.get("note") or ""), datetime.now().isoformat()),
                    )
                    conn.commit()
                    return self.send_json({"ok": True, "file": {"file_id": fid, "filename": safe_name, "mime": mime, "rel_path": rel, "note": str(body.get("note") or "")}})

                if parsed.path == "/api/play/event":
                    conn.execute(
                        "INSERT INTO play_events (slug, session_id, event, data_json, duration_sec, created_at) VALUES (?,?,?,?,?,?)",
                        (
                            str(body.get("slug") or ""),
                            str(body.get("sessionId") or ""),
                            str(body.get("event") or "ping"),
                            json.dumps(body.get("data") or {}, ensure_ascii=False),
                            int(body.get("durationSec") or 0),
                            datetime.now().isoformat(),
                        ),
                    )
                    conn.commit()
                    return self.send_json({"ok": True}, cors=True)

                if parsed.path == "/api/play/score":
                    conn.execute(
                        "INSERT INTO play_scores (slug, player_name, region, score, passed, created_at) VALUES (?,?,?,?,?,?)",
                        (
                            str(body.get("slug") or ""),
                            str(body.get("playerName") or "匿名玩家")[:20],
                            str(body.get("region") or "全国")[:16],
                            int(body.get("score") or 0),
                            1 if body.get("passed") else 0,
                            datetime.now().isoformat(),
                        ),
                    )
                    conn.commit()
                    return self.send_json({"ok": True}, cors=True)

                if parsed.path == "/api/backup/now":
                    try:
                        return self.send_json(backup_sqlite_db(force=True))
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 500)

                if parsed.path == "/api/mcp/connect":
                    host = (self.headers.get("Host") or "").split(":")[0]
                    if host not in ("127.0.0.1", "localhost"):
                        return self.send_json({"ok": False, "error": "仅本地运行模式支持自动写入本机客户端配置，云端请使用复制指令直连 /mcp"}, 400)
                    try:
                        return self.send_json(connect_local_mcp_client(str(body.get("client") or "")))
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                if parsed.path == "/api/play/publish":
                    try:
                        res = publish_project_to_play(
                            conn,
                            str(body.get("projectId") or ""),
                            str(body.get("slug") or ""),
                            str(body.get("description") or ""),
                        )
                        return self.send_json(res)
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                if parsed.path == "/api/system/upgrade":
                    import subprocess, threading
                    p = subprocess.run(["git", "pull", "--ff-only", "origin", "main"], cwd=ROOT_DIR, capture_output=True, text=True, timeout=60)
                    if p.returncode != 0:
                        return self.send_json({"ok": False, "error": (p.stderr or p.stdout or "更新失败")[:300]}, 400)
                    out = (p.stdout or "").strip()
                    need_restart = "Already up to date" not in out
                    if need_restart:
                        threading.Timer(1.0, lambda: os._exit(0)).start()
                    return self.send_json({"ok": True, "updated": need_restart, "output": out[:200]})

                if parsed.path == "/api/ai/batch-eval":
                    try:
                        res = run_batch_ai_eval(
                            conn,
                            str(body.get("board") or "douyin"),
                            str(body.get("date") or ""),
                            int(body.get("batchSize") or 15),
                        )
                        return self.send_json(res)
                    except urllib.error.HTTPError as he:
                        detail = he.read().decode("utf-8", errors="ignore")[:240]
                        return self.send_json({"ok": False, "error": f"模型接口返回 {he.code}: {detail}"}, 400)
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                m_ac = re.match(r"^/api/projects/([^/]+)/auto-capture$", parsed.path)
                if m_ac:
                    try:
                        return self.send_json(auto_capture_project_assets(conn, m_ac.group(1)))
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                m_vu = re.match(r"^/api/projects/([^/]+)/capture-video-url$", parsed.path)
                if m_vu:
                    try:
                        return self.send_json(capture_video_url_assets(conn, m_vu.group(1), body.get("url") or ""))
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                m_cg = re.match(r"^/api/projects/([^/]+)/capture-guides$", parsed.path)
                if m_cg:
                    try:
                        return self.send_json(capture_web_gameplay_guides(conn, m_cg.group(1)))
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                if parsed.path == "/api/ai/analyze":
                    provider = str(body.get("provider") or "llm")
                    prompt = str(body.get("prompt") or "")
                    pid = str(body.get("projectId") or "")
                    r = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
                    settings = dict(r) if r else {}
                    img_paths = []
                    if pid:
                        frows = conn.execute(
                            "SELECT rel_path, mime FROM project_files WHERE project_id = ? ORDER BY created_at DESC LIMIT 4",
                            (pid,),
                        ).fetchall()
                        for fr in frows:
                            if str(fr["mime"]).startswith("image/"):
                                img_paths.append(os.path.join(ROOT_DIR, fr["rel_path"]))
                    try:
                        text = call_llm(provider, settings, prompt, img_paths)
                        return self.send_json({"ok": True, "text": text})
                    except urllib.error.HTTPError as he:
                        detail = he.read().decode("utf-8", errors="ignore")[:300]
                        return self.send_json({"ok": False, "error": f"模型接口返回 {he.code}: {detail}"}, 400)
                    except Exception as ex:
                        return self.send_json({"ok": False, "error": str(ex)}, 400)

                if parsed.path == "/api/meta/creatives":
                    cid = body.get("cid") or f"u_{int(time.time() * 1000)}"
                    conn.execute(
                        "INSERT OR REPLACE INTO custom_creatives (cid, game_id, copy, url, hook, style, format, created_at) VALUES (?,?,?,?,?,?,?,?)",
                        (cid, str(body.get("gameId") or ""), str(body.get("copy") or ""), str(body.get("url") or ""),
                         str(body.get("hook") or ""), str(body.get("style") or "团队录入"), str(body.get("format") or "真实素材"), datetime.now().isoformat()),
                    )
                    conn.commit()
                    return self.send_json({"ok": True, "cid": cid})

            return self.send_json({"error": "Not found"}, 404)
        except Exception as e:
            return self.send_json({"error": str(e)}, 500)

    def do_PUT(self):
        if not self.check_auth():
            return
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            return self.send_json({"error": "Method not allowed"}, 405)
        try:
            body = self.read_json()
            with get_conn() as conn:
                m_proj = re.match(r"^/api/projects/([^/]+)$", parsed.path)
                if m_proj:
                    pid = m_proj.group(1)
                    row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
                    if not row:
                        return self.send_json({"error": "项目不存在"}, 404)
                    now = datetime.now().isoformat()
                    conn.execute(
                        """
                        UPDATE projects SET
                            stage_idx=?, status=?, reskin_theme=?, gameplay_notes=?, ad_points=?,
                            capture_links_json=?, ai_result_json=?, checklist_json=?, publish_logs_json=?,
                            ua_plan_json=?, updated_at=?
                        WHERE project_id=?
                        """,
                        (
                            int(body.get("stageIdx", row["stage_idx"])),
                            str(body.get("status", row["status"])),
                            str(body.get("reskinTheme", row["reskin_theme"])),
                            str(body.get("gameplayNotes", row["gameplay_notes"])),
                            str(body.get("adPoints", row["ad_points"])),
                            json.dumps(body["captureLinks"], ensure_ascii=False) if "captureLinks" in body else row["capture_links_json"],
                            json.dumps(body["aiResult"], ensure_ascii=False) if "aiResult" in body else row["ai_result_json"],
                            json.dumps(body["checklist"], ensure_ascii=False) if "checklist" in body else row["checklist_json"],
                            json.dumps(body["publishLogs"], ensure_ascii=False) if "publishLogs" in body else row["publish_logs_json"],
                            json.dumps(body["uaPlan"], ensure_ascii=False) if "uaPlan" in body else row["ua_plan_json"],
                            now, pid,
                        ),
                    )
                    conn.commit()
                    updated = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
                    return self.send_json({"ok": True, "project": serialize_project(conn, updated)})

                if parsed.path == "/api/auth/settings":
                    cur_u, cur_p = self.get_active_auth()
                    new_u = str(body.get("username") or cur_u or "admin").strip()
                    new_p = str(body.get("password") or "").strip() or cur_p
                    conn.execute(
                        """
                        INSERT INTO auth_settings (id, username, password, updated_at) VALUES (1,?,?,?)
                        ON CONFLICT(id) DO UPDATE SET username=excluded.username, password=excluded.password, updated_at=excluded.updated_at
                        """,
                        (new_u, new_p, datetime.now().isoformat()),
                    )
                    conn.commit()
                    return self.send_json({"ok": True, "username": new_u})

                if parsed.path == "/api/ai/settings":
                    cur = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
                    gkey = body.get("geminiKey") if body.get("geminiKey") else (cur["gemini_key"] if cur else "")
                    lkey = body.get("llmKey") if body.get("llmKey") else (cur["llm_key"] if cur else "")
                    conn.execute(
                        """
                        INSERT INTO ai_settings (id, gemini_key, gemini_model, llm_base, llm_key, llm_model, updated_at)
                        VALUES (1,?,?,?,?,?,?)
                        ON CONFLICT(id) DO UPDATE SET
                            gemini_key=excluded.gemini_key, gemini_model=excluded.gemini_model,
                            llm_base=excluded.llm_base, llm_key=excluded.llm_key,
                            llm_model=excluded.llm_model, updated_at=excluded.updated_at
                        """,
                        (
                            gkey,
                            str(body.get("geminiModel") or "gemini-2.5-flash"),
                            str(body.get("llmBase") or "https://api.deepseek.com/v1"),
                            lkey,
                            str(body.get("llmModel") or "deepseek-chat"),
                            datetime.now().isoformat(),
                        ),
                    )
                    conn.commit()
                    return self.send_json({"ok": True})

                if parsed.path == "/api/meta/watchlist":
                    gid = str(body.get("gameId") or "")
                    if body.get("starred"):
                        conn.execute("INSERT OR IGNORE INTO watchlist (game_id, created_at) VALUES (?,?)", (gid, datetime.now().isoformat()))
                    else:
                        conn.execute("DELETE FROM watchlist WHERE game_id = ?", (gid,))
                    conn.commit()
                    return self.send_json({"ok": True})

                if parsed.path == "/api/meta/note":
                    conn.execute(
                        "INSERT INTO notes (game_id, content, updated_at) VALUES (?,?,?) ON CONFLICT(game_id) DO UPDATE SET content=excluded.content, updated_at=excluded.updated_at",
                        (str(body.get("gameId") or ""), str(body.get("note") or ""), datetime.now().isoformat()),
                    )
                    conn.commit()
                    return self.send_json({"ok": True})

            return self.send_json({"error": "Not found"}, 404)
        except Exception as e:
            return self.send_json({"error": str(e)}, 500)

    def do_DELETE(self):
        if not self.check_auth():
            return
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        try:
            with get_conn() as conn:
                m_proj = re.match(r"^/api/projects/([^/]+)$", parsed.path)
                if m_proj:
                    pid = m_proj.group(1)
                    conn.execute("DELETE FROM projects WHERE project_id = ?", (pid,))
                    conn.execute("DELETE FROM project_files WHERE project_id = ?", (pid,))
                    conn.commit()
                    return self.send_json({"ok": True})

                m_f = re.match(r"^/api/projects/([^/]+)/files$", parsed.path)
                if m_f:
                    fid = (qs.get("fid") or [""])[0]
                    row = conn.execute("SELECT rel_path FROM project_files WHERE file_id = ?", (fid,)).fetchone()
                    if row:
                        p = os.path.join(ROOT_DIR, row["rel_path"])
                        if os.path.isfile(p):
                            try:
                                os.remove(p)
                            except OSError:
                                pass
                    conn.execute("DELETE FROM project_files WHERE file_id = ?", (fid,))
                    conn.commit()
                    return self.send_json({"ok": True})

                if parsed.path == "/api/meta/creatives":
                    conn.execute("DELETE FROM custom_creatives WHERE cid = ?", ((qs.get("cid") or [""])[0],))
                    conn.commit()
                    return self.send_json({"ok": True})

                if parsed.path == "/api/snapshots":
                    conn.execute("DELETE FROM snapshots WHERE snapshot_date = ?", ((qs.get("date") or [""])[0],))
                    conn.commit()
                    return self.send_json({"ok": True})
            return self.send_json({"error": "Not found"}, 404)
        except Exception as e:
            return self.send_json({"error": str(e)}, 500)


if __name__ == "__main__":
    # 用 pythonw 后台静默运行时没有控制台，把输出写到日志文件，避免报错
    if sys.stdout is None or sys.stderr is None:
        os.makedirs(DATA_DIR, exist_ok=True)
        _log = open(os.path.join(DATA_DIR, "server.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or _log
        sys.stderr = sys.stderr or _log
    init_db()
    try:
        bk = backup_sqlite_db(force=False)
        if bk.get("ok") and not bk.get("skipped"):
            print(f"[自动备份] 启动冷备完成: {bk['file']} ({bk['sizeKB']} KB)", flush=True)
    except Exception as ex:
        print(f"[自动备份] 启动冷备失败: {ex}", flush=True)
    import threading
    threading.Thread(target=auto_sync_loop, daemon=True).start()
    server = ThreadingHTTPServer((HOST, PORT), AppHandler)
    print(f"艾星游科 · 小游戏运营助手已启动: http://{HOST}:{PORT}/ (数据库: {DB_PATH})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
        sys.exit(0)
