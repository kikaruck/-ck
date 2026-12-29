/**
 * aixing_sdk.js v1.0 — 艾星游科极简平台接入脚本（~70行核心逻辑）
 * 画面、音效、手感 100% 交给 Codex / 反重力 自由发挥；
 * 本脚本只负责 3 件事：游玩埋点上报、统一激励视频出口（支持模拟/真实广告切换）、轻量地域排行榜。
 */
(function (global) {
  const Aixing = {
    slug: "",
    sessionId: "s_" + Math.random().toString(36).slice(2, 10) + "_" + Date.now(),
    startedAt: Date.now(),
    adMode: "mock", // mock | google_h5 | platform
    _hb: null,

    init(opts = {}) {
      this.slug = opts.slug || opts.gameId || (location.pathname.split("/").pop() || "demo");
      this.adMode = opts.adMode || "mock";
      this.startedAt = Date.now();
      const ua = navigator.userAgent || "";
      const device = /iPhone|iPad|iPod/i.test(ua) ? "iOS" : /Android/i.test(ua) ? "Android" : "PC";
      const hour = new Date().getHours();
      this._meta = { device, hour };
      this.track("game_start", { device, hour, ref: document.referrer.slice(0, 60) });
      // 黄金 30 秒留存自动打点
      setTimeout(() => {
        if (document.visibilityState === "visible") this.track("stay_30s", { device });
      }, 30000);
      if (this._hb) clearInterval(this._hb);
      this._hb = setInterval(() => {
        if (document.visibilityState === "visible") {
          this.track("heartbeat", { sec: this.elapsedSec() });
        }
      }, 15000);
      window.addEventListener("beforeunload", () => this.track("session_end", { sec: this.elapsedSec() }, true));
    },

    // 数值系统验证专用埋点：记录每关开始与结束（含胜负、耗时、失败时剩余目标百分比）
    trackLevelStart(level) {
      this._lvStart = Date.now();
      this.track("level_start", { level: Number(level) || 1, ...(this._meta || {}) });
    },

    trackLevelEnd(level, info = {}) {
      const lvSec = this._lvStart ? Math.round((Date.now() - this._lvStart) / 1000) : Number(info.durationSec || 0);
      const ev = info.win ? "level_win" : "level_fail";
      this.track(ev, {
        level: Number(level) || 1,
        win: Boolean(info.win),
        lvSec,
        remainPct: info.remainPct != null ? Number(info.remainPct) : null,
        adUsed: Boolean(info.adUsed),
        ...(this._meta || {}),
      });
    },

    elapsedSec() {
      return Math.max(0, Math.round((Date.now() - this.startedAt) / 1000));
    },

    track(event, data = {}, beacon = false) {
      try {
        const body = JSON.stringify({
          slug: this.slug,
          sessionId: this.sessionId,
          event,
          data,
          durationSec: this.elapsedSec(),
        });
        if (beacon && navigator.sendBeacon) {
          navigator.sendBeacon("/api/play/event", new Blob([body], { type: "application/json" }));
        } else {
          fetch("/api/play/event", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => {});
        }
      } catch (_) {}
    },

    // 统一激励视频出口：内测走演示弹窗并统计点击率；出海/上线平台只需切换此函数即可，不改游戏代码
    showRewardAd(reason, onReward) {
      this.track("ad_click", { reason: reason || "reward" });
      if (this.adMode === "google_h5" && typeof global.adBreak === "function") {
        global.adBreak({
          type: "reward",
          name: reason || "reward",
          beforeReward: (showAdFn) => showAdFn(),
          adViewed: () => { this.track("ad_complete", { reason }); if (onReward) onReward(); },
        });
        return;
      }
      let ov = document.getElementById("__ax_ad");
      if (!ov) {
        ov = document.createElement("div");
        ov.id = "__ax_ad";
        ov.style.cssText = "position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,.82);display:flex;align-items:center;justify-content:center;padding:20px;font-family:sans-serif;color:#fff;";
        document.body.appendChild(ov);
      }
      ov.style.display = "flex";
      let sec = 3;
      ov.innerHTML = `<div style="width:100%;max-width:290px;background:#1e2430;border:2px solid #3b82f6;border-radius:16px;padding:20px;text-align:center;">
        <div style="font-size:17px;font-weight:800;color:#93c5fd;margin-bottom:8px">激励视频演示</div>
        <div style="font-size:13px;color:#cbd5e1;margin-bottom:14px">${reason || "看完即可领取奖励"}</div>
        <div id="__ax_ad_t" style="font-size:14px;font-weight:700;padding:10px;border-radius:10px;background:#2563eb">广告剩余 ${sec} 秒...</div>
      </div>`;
      const t = setInterval(() => {
        sec--;
        const el = document.getElementById("__ax_ad_t");
        if (sec <= 0) {
          clearInterval(t);
          ov.style.display = "none";
          this.track("ad_complete", { reason: reason || "reward" });
          if (typeof onReward === "function") onReward();
        } else if (el) {
          el.textContent = `广告剩余 ${sec} 秒...`;
        }
      }, 1000);
    },

    // 轻量地域/全国排行榜（给单机小游戏零成本加上社交攀比属性）
    async submitScore(score, region = "全国", playerName = "匿名玩家", passed = false) {
      try {
        const r = await fetch("/api/play/score", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ slug: this.slug, score: Number(score) || 0, region, playerName, passed: Boolean(passed) }),
        });
        return await r.json();
      } catch (_) {
        return { ok: false };
      }
    },

    async getLeaderboard() {
      try {
        const r = await fetch(`/api/play/leaderboard?slug=${encodeURIComponent(this.slug)}`);
        return await r.json();
      } catch (_) {
        return { ok: false, topPlayers: [], regions: [], passRate: 0 };
      }
    },
  };

  global.Aixing = Aixing;
})(window);
