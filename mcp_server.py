#!/usr/bin/env python3
"""
艾星游科标准 MCP 服务端（aixing-mcp · JSON-RPC 2.0 over stdio，零第三方依赖）
支持 Codex CLI / Antigravity / Claude Code / Cursor 一键接入：
  - 读取艾星选品与竞品采集情报
  - 获取 aixing_sdk.js 接入规范与爆款心理学/社交/传播铁律
  - 上传美术/音效素材
  - 推送 H5 可玩游戏版本到艾星第 3 页实时预览（自动记录开发轨迹到 mcp_trajectories）
  - 一键发布到 /play 试玩展厅并回读真实玩家游玩时长/重开率/广告点击率
"""
import base64
import json
import os
import re
import sys
import uuid
from datetime import datetime

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import server  # 复用同一份 SQLite 数据库与核心函数

SDK_RULES_TEXT = """# 艾星游科 H5 小游戏开发与爆款铁律（aixing_sdk.js v1.0）

## 0. 强制前置步骤：先看图输出「4 段式黄金拆解」，拍板后再写代码（严禁凭空脑补！）
- 调用 `aixing_get_active_project` 后，**必须先检查 `screenshots` 列表**，逐张查看实机图与官方简介/玩家评论；若 0 张实机图则先提醒用户补传 2~3 张真机图或 15 秒录屏。
- 写第一行代码前，**必须先按以下「4 段式黄金拆解模板」拆透**：
  1. **游戏整体结构定性**：明确原版是「单局关卡式」还是「持续经营/持久棋盘/养成/装修/剧情互驱式」（严禁把持续经营游戏偷懒做成单局关卡小游戏！）；
  2. **原版全界面测绘表**：逐一列出所有核心界面（登录启动、主场景/大地图、装修/养成、核心玩法棋盘/战场、结算/复活、剧情/商店等）的**镜头视角（顶视/斜俯视/透视堆叠）、屏占比与关键视觉元素**；
  3. **无断点完整核心循环链**：用箭头链完整写出资源消耗 → 产出 → 合成/战斗 → 订单/过关 → 奖励 → 装修/解锁 → 推进剧情的完整驱动闭环；
  4. **全量功能模块 `P0 / P1 / P2` 分级表**：逐项列出所有系统功能、需要补齐的内容与优先级（P0=没它就不是这款游戏，P1=核心留存，P2=长线活动），并评估 P0 开发周期。

## 1. 分品类差异化成瘾数值模型 v1.0（严禁一刀切！）
- **轻度消除/找茬/挪车**（泛女性/通勤碎片）：L1 15~25秒必过（≥95%）；L2 不看广告通关率 20%~30% 且失败剩余目标 ≤15%；L4 插暴爽清屏关；连败2次暗调松动15%。
- **合成经营/装修剧情**（25~45岁女性/中轻度长线）：前3分钟绝不卡死体力；第1个装修任务 ≤2分钟完成；第1个广告/体力卡点放在 5~8分钟处。
- **塔防割草/肉鸽射击**（泛男性/动作解压）：前30秒必出清屏大招爽点；第3波设精英怪卡点触发激励视频全选技能/复活。
- **策略/卡牌/棋牌**（竞技/社交攀比）：前2局温和对手保连胜；第3局拉升对抗激发护连胜广告与地域榜攀比。
- **通用社交与传播**：主页/结算接入 `Aixing.submitScore` / `Aixing.getLeaderboard` 地域排行，失败/通关页带一键复制破防/炫耀战绩文案（上报 `share_click`）。

## 2. aixing_sdk.js 数值验证埋点与统一接口（发布到 /play 时自动注入）
- **数值模型验证埋点（必须接入，用于反哺校准）**：
  - `window.Aixing?.trackLevelStart(level)`
  - `window.Aixing?.trackLevelEnd(level, { win: true/false, remainPct: 12, adUsed: false })`
  - `window.Aixing?.track('game_restart', { level })`
  - `window.Aixing?.track('share_click', { level, score })`
- 统一激励视频出口（严禁写死私有广告逻辑，方便一键切换 Google H5 / 抖音 / 微信）：
  - `window.Aixing ? Aixing.showRewardAd('复活清出3格', () => { /* 发奖 */ }) : onReward()`
- 轻量地域排行榜：
  - `await window.Aixing?.submitScore(score, region, playerName, passed)`
  - `const lb = await window.Aixing?.getLeaderboard()`

## 3. 画面、素材存储与体验要求
- **严禁将图片/音频以 Base64 大字符串直接内嵌进 HTML！** 所有生成的插画、图标、家具与背景图必须调用 `aixing_upload_asset` 存成独立文件，HTML 里只引用返回的 `/data/uploads/...` 短路径（保持 HTML 体积轻量、加载快、且沉淀为纯净代码训练数据）；
- 适配 372x680 手机竖屏全屏，触控灵敏，包含完整多界面闭环；音效、震动、粒子与视觉风格按题材做到最佳。
"""

TOOLS = [
    {
        "name": "aixing_get_active_project",
        "description": "一键读取用户在艾星网页当前选中的活跃游戏项目完整情报（含玩法、截图、玩家差评、买量钩子）以及艾星爆款铁律与 aixing_sdk.js 规范。用户说「开始做」「改游戏」时优先调用本工具。",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "aixing_list_projects",
        "description": "列出艾星游科平台中的所有游戏复刻/开发项目（含分类、评级、是否有可玩原型、是否已发布到 /play）。",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "aixing_get_project_intel",
        "description": "获取指定项目的完整竞品采集情报与专属分析档案（projectId 可省略，省略时自动使用当前活跃项目）。",
        "inputSchema": {
            "type": "object",
            "properties": {"projectId": {"type": "string", "description": "可选，留空自动读取当前活跃项目"}},
            "required": [],
        },
    },
    {
        "name": "aixing_update_project_intel",
        "description": "向当前游戏的【爆款专属分析档案】回写或追加深度拆解、真实流程蓝图、数值/变现发现与参考资料链接（Codex / 反重力调研或开发迭代中发现原版新细节时调用，持续沉淀档案）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectId": {"type": "string", "description": "可选，留空自动写入当前活跃项目"},
                "mode": {"type": "string", "enum": ["append", "replace"], "description": "写入模式：append（默认，安全追加新发现）或 replace（用整理后的完整最新版覆盖）"},
                "webBreakdown": {"type": "string", "description": "全网深度玩法与 4 段式系统拆解（Markdown）"},
                "flowBlueprint": {"type": "string", "description": "实机录屏/前 5 分钟界面跳转与核心循环蓝图"},
                "gameplayNotes": {"type": "string", "description": "手感、核心机制、关卡/数值补充笔记"},
                "adPoints": {"type": "string", "description": "变现与广告卡点补充"},
                "adHook": {"type": "string", "description": "买量前 5 秒吸量钩子"},
                "sources": {
                    "type": "array",
                    "description": "新增参考资料/拆解文章/视频链接（自动去重入库）",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "url": {"type": "string"},
                        },
                        "required": ["url"],
                    },
                },
                "summary": {"type": "string", "description": "本次完善档案的一句话摘要（写入更新记录）"},
                "author": {"type": "string", "description": "写入来源，如 Antigravity / Codex"},
            },
            "required": [],
        },
    },
    {
        "name": "aixing_get_sdk_rules",
        "description": "获取艾星极简接入脚本 aixing_sdk.js 的 API 规范，以及必须内置的玩家心理学、地域排行社交与战绩传播铁律。",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "aixing_upload_asset",
        "description": "上传美术图片（透明PNG/JPG/SVG）或音频素材到项目目录（projectId 可省略，默认当前活跃项目），返回可在 H5 游戏中引用的 URL。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectId": {"type": "string", "description": "可选，留空默认当前活跃项目"},
                "filename": {"type": "string", "description": "文件名如 hero.png / bg.jpg"},
                "contentBase64": {"type": "string", "description": "文件二进制内容的 base64 编码"},
                "mime": {"type": "string", "description": "MIME 类型，默认 image/png"},
            },
            "required": ["filename", "contentBase64"],
        },
    },
    {
        "name": "aixing_push_build",
        "description": "将编写好的单文件 HTML5 可玩游戏推送到艾星项目（projectId 可省略，默认当前活跃项目；自动留档版本快照与训练样本）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectId": {"type": "string", "description": "可选，留空默认当前活跃项目"},
                "htmlCode": {"type": "string", "description": "完整的 <!DOCTYPE html>...</html> 游戏代码"},
                "changeNote": {"type": "string", "description": "本次修改/迭代摘要"},
                "userPrompt": {"type": "string", "description": "用户本轮提出的原始修改需求/吐槽（用于沉淀未来专属小模型训练样本）"},
            },
            "required": ["htmlCode"],
        },
    },
    {
        "name": "aixing_publish_play",
        "description": "将项目当前的可玩 H5 游戏一键发布到公开试玩展厅 /play/<slug>（projectId 可省略，默认当前活跃项目）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectId": {"type": "string", "description": "可选，留空默认当前活跃项目"},
                "slug": {"type": "string", "description": "可选自定义短链名，留空自动生成"},
                "description": {"type": "string", "description": "试玩展厅卡片一句话简介"},
            },
            "required": [],
        },
    },
    {
        "name": "aixing_get_play_stats",
        "description": "回读 /play/<slug> 试玩展厅的真实玩家数据：游玩人数、平均时长、重开率、激励视频点击率、分享点击率与地域榜。",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string", "description": "已发布游戏的 slug（留空则返回全部已发布游戏统计）"}},
            "required": [],
        },
    },
]


def log_trajectory(conn, tool_name, project_id, args_summary, result_summary, ok=1):
    try:
        conn.execute(
            "INSERT INTO mcp_trajectories (client, tool_name, project_id, args_json, result_summary, ok, created_at) VALUES (?,?,?,?,?,?,?)",
            ("mcp", tool_name, str(project_id or ""), json.dumps(args_summary, ensure_ascii=False)[:1200], str(result_summary)[:600], int(ok), datetime.now().isoformat()),
        )
        conn.commit()
    except Exception:
        pass


def _resolve_pid(conn, args, forced_pid=""):
    if forced_pid:
        return forced_pid
    pid = str((args or {}).get("projectId") or "").strip()
    if pid:
        return pid
    return server.get_active_project_id(conn)


def handle_tool_call(name, args, forced_pid=""):
    args = args or {}
    with server.get_conn() as conn:
        if name == "aixing_get_active_project":
            pid = _resolve_pid(conn, args, forced_pid)
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
            if not row:
                raise ValueError("当前暂无活跃项目，请先在艾星网页选品页发起复刻。")
            p = server.serialize_project(conn, row)
            res = {
                "activeProject": {
                    "projectId": p["projectId"],
                    "name": p["name"],
                    "category": p["category"],
                    "monetization": p["monetization"],
                    "reskinTheme": p["reskinTheme"],
                    "gameplayNotes": p["gameplayNotes"],
                    "adPoints": p["adPoints"],
                    "adHook": (p.get("uaPlan") or {}).get("adHook", ""),
                    "screenshots": [
                        {"filename": f["filename"], "url": "/" + f["rel_path"], "localPath": os.path.join(ROOT_DIR, f["rel_path"])}
                        for f in (p.get("files") or [])
                    ],
                    "hasDemo": bool((p.get("aiResult") or {}).get("demo")),
                    "currentDemoHtml": ((p.get("aiResult") or {}).get("demo") or "")[:12000],
                },
                "sdkAndDesignRules": SDK_RULES_TEXT,
            }
            log_trajectory(conn, name, pid, {}, f"loaded active project {p['name']}")
            return res

        if name == "aixing_list_projects":
            if forced_pid:
                rows = conn.execute("SELECT * FROM projects WHERE project_id = ?", (forced_pid,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
            pub_map = {r["project_id"]: r["slug"] for r in conn.execute("SELECT project_id, slug FROM published_games").fetchall()}
            items = []
            for r in rows:
                p = server.serialize_project(conn, r)
                items.append({
                    "projectId": p["projectId"],
                    "name": p["name"],
                    "category": p["category"],
                    "monetization": p["monetization"],
                    "cloneGrade": p["cloneGrade"],
                    "cloneCycle": p["cloneCycle"],
                    "reskinTheme": p["reskinTheme"],
                    "hasDemo": bool((p.get("aiResult") or {}).get("demo")),
                    "publishedSlug": pub_map.get(p["projectId"], ""),
                    "screenshotsCount": len(p.get("files") or []),
                })
            return {"projects": items}

        if name == "aixing_get_project_intel":
            pid = _resolve_pid(conn, args, forced_pid)
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
            if not row:
                raise ValueError(f"未找到项目 {pid}")
            p = server.serialize_project(conn, row)
            pmode = p.get("projectMode") or "clone"
            res = {
                "projectId": p["projectId"],
                "projectMode": pmode,
                "modeHint": (
                    "本项目为【原创游戏（不复刻）】，请按用户的原创玩法设定与上传的视觉参考图从 0 设计与制作，不要照搬竞品。"
                    if pmode == "original"
                    else "本项目为【竞品复刻】，请先看实机图并按 4 段式黄金拆解对照原版结构制作。"
                ),
                "name": p["name"],
                "category": p["category"],
                "monetization": p["monetization"],
                "reskinTheme": p["reskinTheme"],
                "gameplayNotes": p["gameplayNotes"],
                "adPoints": p["adPoints"],
                "adHook": (p.get("uaPlan") or {}).get("adHook", ""),
                "webBreakdown": (p.get("uaPlan") or {}).get("webBreakdown", ""),
                "flowBlueprint": (p.get("uaPlan") or {}).get("flowBlueprint", ""),
                "videoTranscript": (p.get("uaPlan") or {}).get("videoTranscript", ""),
                "webGuideSources": (p.get("uaPlan") or {}).get("webGuideSources", []),
                "dossierLogs": (p.get("uaPlan") or {}).get("dossierLogs", []),
                "screenshots": [
                    {"filename": f["filename"], "url": "/" + f["rel_path"], "localPath": os.path.join(ROOT_DIR, f["rel_path"])}
                    for f in (p.get("files") or [])
                ],
                "captureLinks": p.get("captureLinks") or [],
                "existingDocs": {k: (v[:1500] if isinstance(v, str) else "") for k, v in (p.get("aiResult") or {}).items() if k != "demo"},
            }
            log_trajectory(conn, name, pid, {"projectId": pid}, f"fetched intel for {p['name']}")
            return res

        if name == "aixing_update_project_intel":
            pid = _resolve_pid(conn, args, forced_pid)
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
            if not row:
                raise ValueError(f"未找到项目 {pid}")
            mode = "replace" if str(args.get("mode") or "append").strip().lower() == "replace" else "append"
            author = str(args.get("author") or "AI/MCP").strip()[:32]
            summary = str(args.get("summary") or "").strip()[:160]
            try:
                ua = json.loads(row["ua_plan_json"] or "{}")
            except Exception:
                ua = {}

            def _merge(old_val, new_val):
                nv = str(new_val or "").strip()
                if not nv:
                    return old_val or ""
                ov = str(old_val or "").strip()
                if mode == "replace" or not ov:
                    return nv
                if nv in ov:
                    return ov
                stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
                return f"{ov}\n\n---\n\n> **[{stamp} · {author} 补充]**\n\n{nv}"

            updated_fields = []
            if args.get("webBreakdown"):
                ua["webBreakdown"] = _merge(ua.get("webBreakdown"), args.get("webBreakdown"))
                updated_fields.append("webBreakdown")
            if args.get("flowBlueprint"):
                ua["flowBlueprint"] = _merge(ua.get("flowBlueprint"), args.get("flowBlueprint"))
                updated_fields.append("flowBlueprint")
            if args.get("adHook"):
                ua["adHook"] = _merge(ua.get("adHook"), args.get("adHook"))
                updated_fields.append("adHook")

            # 合并去重参考来源
            srcs = list(ua.get("webGuideSources") or [])
            seen_u = {s.get("url") for s in srcs if isinstance(s, dict)}
            added_srcs = 0
            for s in (args.get("sources") or []):
                if not isinstance(s, dict):
                    continue
                u = str(s.get("url") or "").strip()
                if u and u not in seen_u:
                    srcs.append({"title": str(s.get("title") or u[:36]).strip(), "url": u})
                    seen_u.add(u)
                    added_srcs += 1
            if added_srcs:
                ua["webGuideSources"] = srcs
                updated_fields.append(f"sources(+{added_srcs})")

            new_notes = row["gameplay_notes"] or ""
            if args.get("gameplayNotes"):
                new_notes = _merge(new_notes, args.get("gameplayNotes"))
                updated_fields.append("gameplayNotes")
            new_ads = row["ad_points"] or ""
            if args.get("adPoints"):
                new_ads = _merge(new_ads, args.get("adPoints"))
                updated_fields.append("adPoints")

            logs = list(ua.get("dossierLogs") or [])
            logs.insert(0, {
                "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "author": author,
                "mode": mode,
                "fields": updated_fields,
                "summary": summary or (f"补充了 {', '.join(updated_fields)}" if updated_fields else "更新档案"),
            })
            ua["dossierLogs"] = logs[:30]

            conn.execute(
                "UPDATE projects SET gameplay_notes=?, ad_points=?, ua_plan_json=?, updated_at=? WHERE project_id=?",
                (new_notes, new_ads, json.dumps(ua, ensure_ascii=False), datetime.now().isoformat(), pid),
            )
            conn.commit()
            log_trajectory(conn, name, pid, {"projectId": pid, "mode": mode, "fields": updated_fields}, summary or "updated intel dossier")
            return {
                "ok": True,
                "projectId": pid,
                "projectName": row["name"],
                "mode": mode,
                "updatedFields": updated_fields,
                "dossierCount": len(ua["dossierLogs"]),
                "sourcesCount": len(srcs),
                "message": f"已将最新分析写入《{row['name']}》专属分析档案（累计完善 {len(ua['dossierLogs'])} 次）",
            }

        if name == "aixing_get_sdk_rules":
            return {"rules": SDK_RULES_TEXT}

        if name == "aixing_upload_asset":
            pid = _resolve_pid(conn, args, forced_pid)
            fname = re.sub(r"[^a-zA-Z0-9._\u4e00-\u9fa5-]", "_", str(args.get("filename") or "asset.png"))
            raw = base64.b64decode(str(args.get("contentBase64") or ""))
            mime = str(args.get("mime") or "image/png")
            fid = f"mcp_{uuid.uuid4().hex[:10]}"
            pdir = os.path.join(server.UPLOAD_DIR, pid)
            os.makedirs(pdir, exist_ok=True)
            disk_name = f"{fid}_{fname}"
            with open(os.path.join(pdir, disk_name), "wb") as f:
                f.write(raw)
            rel = f"data/uploads/{pid}/{disk_name}"
            conn.execute(
                "INSERT INTO project_files (file_id, project_id, filename, mime, rel_path, note, created_at) VALUES (?,?,?,?,?,?,?)",
                (fid, pid, fname, mime, rel, "mcp_asset", datetime.now().isoformat()),
            )
            conn.commit()
            log_trajectory(conn, name, pid, {"filename": fname, "bytes": len(raw)}, rel)
            return {"ok": True, "url": "/" + rel, "fileId": fid}

        if name == "aixing_push_build":
            pid = _resolve_pid(conn, args, forced_pid)
            html_code = str(args.get("htmlCode") or "")
            change_note = str(args.get("changeNote") or "")
            user_prompt = str(args.get("userPrompt") or "")
            if len(html_code.strip()) < 50:
                raise ValueError("htmlCode 内容过短，请传入完整可运行的 HTML5 游戏代码")
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (pid,)).fetchone()
            if not row:
                raise ValueError(f"未找到项目 {pid}")
            p = server.serialize_project(conn, row)
            ai_res = dict(p.get("aiResult") or {})
            prev_html = str(ai_res.get("demo") or "")
            ai_res["demo"] = html_code
            conn.execute(
                "UPDATE projects SET ai_result_json = ?, stage_idx = MAX(stage_idx, 3), updated_at = ? WHERE project_id = ?",
                (json.dumps(ai_res, ensure_ascii=False), datetime.now().isoformat(), pid),
            )
            conn.commit()
            bld = server.save_project_build(conn, pid, html_code, change_note, user_prompt=user_prompt, prev_html=prev_html)
            log_trajectory(conn, name, pid, {"changeNote": change_note, "userPrompt": user_prompt[:300], "version": bld["version"], "codeLen": len(html_code)}, f"pushed v{bld['version']}")
            return {"ok": True, "projectId": pid, "version": bld["version"], "buildId": bld["buildId"], "codeLength": len(html_code), "message": f"已保存为 v{bld['version']} 并推送到艾星第 3 页实时预览"}

        if name == "aixing_publish_play":
            pid = _resolve_pid(conn, args, forced_pid)
            res = server.publish_project_to_play(conn, pid, str(args.get("slug") or ""), str(args.get("description") or ""))
            log_trajectory(conn, name, pid, {"slug": res["slug"]}, f"published to {res['playUrl']}")
            return {
                **res,
                "localUrl": f"http://127.0.0.1:8080{res['playUrl']}",
                "squareUrl": "http://127.0.0.1:8080/play",
            }

        if name == "aixing_get_play_stats":
            slug = str(args.get("slug") or "").strip()
            if slug:
                return {"ok": True, "stats": server.get_play_stats(conn, slug)}
            return {"ok": True, "games": server.list_published_games(conn)}

        raise ValueError(f"未知工具: {name}")


def send_msg(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    server.init_db()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "initialize":
            send_msg({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "aixing-mcp", "version": "1.0.0"},
                },
            })
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            send_msg({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            tname = params.get("name", "")
            targs = params.get("arguments") or {}
            try:
                out = handle_tool_call(tname, targs)
                send_msg({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]},
                })
            except Exception as ex:
                send_msg({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"isError": True, "content": [{"type": "text", "text": f"ERROR: {ex}"}]},
                })
        elif req_id is not None:
            send_msg({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
