#!/usr/bin/env python3
"""
云端榜单采集脚本：由 GitHub Actions 每天定时运行（电脑关机也照样记录）。
把 6 个平台当天的真实榜单保存为 history/YYYY-MM-DD.json，本地助手启动时会自动同步回来。
"""
import json
import os
from datetime import datetime, timedelta, timezone

import server  # 复用 server.py 里的抓取函数

ROOT = os.path.dirname(os.path.abspath(__file__))
HIST_DIR = os.path.join(ROOT, "history")


def main():
    # 按北京时间记日期
    today = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d")
    jobs = [
        ("appstore", lambda: server.fetch_apple_cn_chart("free", 50)),
        ("appstore_grossing", lambda: [dict(x, type="appstore_grossing") for x in server.fetch_apple_cn_chart("grossing", 100)]),
        ("steam", server.fetch_steam_chart),
        ("googleplay", lambda: server.fetch_google_play_featured("US")),
        ("douyin", lambda: server.fetch_gravity_rank("douyin")),
        ("wechat", lambda: server.fetch_gravity_rank("wechat")),
        ("tiktok", lambda: server.fetch_gravity_rank("tiktok")),
    ]
    boards, errors = {}, []
    for plat, fn in jobs:
        try:
            boards[plat] = fn()
            print(f"[OK] {plat}: {len(boards[plat])} 条")
        except Exception as ex:
            errors.append(f"{plat}: {ex}")
            print(f"[FAIL] {plat}: {ex}")

    if not boards:
        raise SystemExit("所有平台都抓取失败，本次不写入")

    os.makedirs(HIST_DIR, exist_ok=True)
    path = os.path.join(HIST_DIR, f"{today}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {"date": today, "collectedAt": datetime.now(timezone.utc).isoformat(), "boards": boards, "errors": errors},
            f, ensure_ascii=False, indent=1,
        )
    print(f"已写入 {path}")

    # 维护日期索引，本地助手通过它知道云端有哪些天（避开 GitHub API 频率限制）
    dates = sorted(f[:10] for f in os.listdir(HIST_DIR) if f.endswith(".json") and f[:4].isdigit())
    with open(os.path.join(HIST_DIR, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"dates": dates}, f)


if __name__ == "__main__":
    main()
