(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => (n >= 1e8 ? (n / 1e8).toFixed(2) + "亿" : n >= 1e4 ? (n / 1e4).toFixed(1) + "万" : String(n ?? 0));
  const douyinUrl = (name) => `https://www.douyin.com/search/${encodeURIComponent(name)}`;
  const ccUrl = (name) => `https://cc.oceanengine.com/inspiration/creative-radar/video?keyword=${encodeURIComponent(name)}`;

  const PALETTE = [
    ["#fe2c55", "#ff7a45"], ["#25f4ee", "#3a7bd5"], ["#a855f7", "#ec4899"],
    ["#f59e0b", "#ef4444"], ["#10b981", "#06b6d4"], ["#6366f1", "#8b5cf6"],
  ];

  const PLATFORM_INFO = {
    appstore: { label: "App Store", auto: true, url: "https://apps.apple.com/cn/charts/iphone/games/6014", tip: "点击右上角「🔄 拉取今日真实榜单」即可自动更新中国区免费游戏榜 Top 50。" },
    steam: { label: "Steam", auto: true, url: "https://store.steampowered.com/charts/topselling/CN", tip: "点击右上角「🔄 拉取今日真实榜单」即可自动拉取 Steam 热销榜与热门新品。" },
    googleplay: { label: "Google Play 首页推荐", auto: true, url: "https://play.google.com/store/games?hl=zh-CN&gl=US", tip: "点击右上角「🔄 拉取今日真实榜单」，自动同步 Google Play 美区游戏首页推荐位（编辑精选，非下载量排行）。" },
    douyin: { label: "抖音小游戏", auto: true, url: "https://rank.gravity-engine.com/douyin/day/", tip: "点击右上角「🔄 拉取今日真实榜单」（后台也会每 6 小时自动拉），自动同步抖音小游戏热门榜 / 畅销榜 / 新游榜。" },
    wechat: { label: "微信小游戏", auto: true, url: "https://rank.gravity-engine.com/wechat/day/", tip: "点击右上角「🔄 拉取今日真实榜单」（后台也会每 6 小时自动拉），自动同步微信小游戏人气榜 / 畅销榜 / 畅玩榜。" },
    tiktok: { label: "TikTok", auto: false, url: "https://ads.tiktok.com/business/creativecenter/inspiration/topads/pc/en", tip: "打开 TikTok Creative Center（海外爆款广告榜），用「⚡ 浏览器采集助手」一键同步或导入 CSV。" },
  };

  const state = {
    page: 1,
    viewMode: "dashboard",
    type: "douyin",
    period: "day",
    snapshotDate: "",
    data: null,
    keyword: "",
    cloneCycle: "",
    cloneGrade: "",
    monetization: "",
    sortBy: "rank",
    signal: "",
    category: "",
    projects: [],
    activeProjectId: localStorage.getItem("dy_active_proj") || "",
    aiMod: "demo",
  };

  function iconHtml(name, iconUrl = "", isWide = false) {
    if (iconUrl) {
      return `<div class="icon ${isWide ? "wide" : ""}"><img src="${esc(iconUrl)}" alt="${esc(name)}" loading="lazy" /></div>`;
    }
    let h = 0;
    for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
    const [a, b] = PALETTE[h % PALETTE.length];
    return `<div class="icon" style="background:linear-gradient(135deg,${a},${b})">${esc(name[0] || "游")}</div>`;
  }

  function coverGrad(name) {
    let h = 0;
    for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
    const [a, b] = PALETTE[h % PALETTE.length];
    return `linear-gradient(135deg,${a}bb,${b}66,#15151f)`;
  }

  function spark(values, w = 92, h = 28) {
    const arr = values && values.length ? values : [1, 1];
    const min = Math.min(...arr), max = Math.max(...arr), span = max - min || 1;
    const pts = arr.map((v, i) => [(i / (arr.length - 1 || 1)) * w, h - 3 - ((v - min) / span) * (h - 6)]);
    const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join("");
    const color = arr[arr.length - 1] >= arr[0] ? "#fe2c55" : "#2ecc71";
    return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="${d}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/></svg>`;
  }

  function activeProject() {
    return state.projects.find((p) => p.projectId === state.activeProjectId) || null;
  }

  // ==================== 导航与项目切换 ====================
  function gotoPage(n) {
    state.page = Number(n);
    document.querySelectorAll("#stepNav button").forEach((b) => b.classList.toggle("active", Number(b.dataset.page) === state.page));
    document.querySelectorAll(".page").forEach((p) => p.classList.toggle("active", p.id === `page-${state.page}`));
    const pp = $("#projPanel");
    if (pp) pp.hidden = state.page === 1;
    renderActiveStage();
  }

  function renderProjectSidebar() {
    $("#projCount").textContent = state.projects.length;
    const kp = $("#kpiProjects");
    if (kp) kp.textContent = state.projects.length;
    const sel = $("#projectSelect");
    if (!state.projects.length) {
      sel.innerHTML = `<option value="">暂无项目</option>`;
      $("#projMeta").textContent = "可在第 1 页选品复刻，或点 + 新建原创项目";
      $("#btnDelProj").hidden = true;
      return;
    }
    if (!activeProject()) {
      state.activeProjectId = state.projects[0].projectId;
      localStorage.setItem("dy_active_proj", state.activeProjectId);
    }
    sel.innerHTML = state.projects
      .map((p) => {
        const tag = p.projectMode === "original" ? "[原创] " : "[复刻] ";
        return `<option value="${esc(p.projectId)}">${tag}${esc(p.name)}</option>`;
      })
      .join("");
    sel.value = state.activeProjectId;
    const p = activeProject();
    const modeLabel = p.projectMode === "original" ? "原创" : `复刻·${p.cloneGrade}级`;
    $("#projMeta").textContent = `${modeLabel} · ${p.category} · ${p.monetization} · 第 ${p.stageIdx} 步`;
    $("#btnDelProj").hidden = false;
  }

  async function refreshProjects(selectId = null) {
    state.projects = await DataSource.listProjects();
    if (selectId) {
      state.activeProjectId = selectId;
      localStorage.setItem("dy_active_proj", selectId);
    }
    renderProjectSidebar();
    renderActiveStage();
  }

  function renderActiveStage() {
    if (state.page === 2) renderPage2();
    if (state.page === 3) renderPage3();
    if (state.page === 4) renderPage4();
    if (state.page === 5) renderPage5();
  }

  // ==================== 第 1 页：爆款选品 ====================
  function matchSignal(g, sig) {
    if (!sig) return true;
    if (sig === "new") return g.isNewEntry || g.isNewProduct;
    if (sig === "rising") return (g.change || 0) >= 5;
    if (sig === "cross") return (g.cross || []).filter((c) => c.board !== "appstore_grossing").length > 0;
    if (sig === "arbitrage") return Boolean(g.arbitrage);
    if (sig === "money") return g.monetSignal && g.monetSignal.label === "量收双优";
    if (sig === "light") return g.cloneCycle === "1-2周";
    return true;
  }

  function filteredGames() {
    const kw = state.keyword.trim().toLowerCase();
    let list = (state.data?.list || []).filter((g) => {
      if (state.cloneCycle && g.cloneCycle !== state.cloneCycle) return false;
      if (state.cloneGrade && g.cloneGrade !== state.cloneGrade) return false;
      if (state.monetization && g.monetization !== state.monetization) return false;
      if (state.category && g.category !== state.category) return false;
      if (!matchSignal(g, state.signal)) return false;
      if (!kw) return true;
      return [g.name, g.developer, g.category, g.hook, g.monetization, ...(g.tags || [])].join(" ").toLowerCase().includes(kw);
    });
    if (state.sortBy === "change") list = [...list].sort((a, b) => (b.isNewEntry ? 999 : b.change || 0) - (a.isNewEntry ? 999 : a.change || 0));
    else if (state.sortBy === "cross") list = [...list].sort((a, b) => (b.cross || []).length - (a.cross || []).length || a.rank - b.rank);
    else if (state.sortBy === "daysOnChart") list = [...list].sort((a, b) => (b.daysOnChart || 0) - (a.daysOnChart || 0) || a.rank - b.rank);
    return list;
  }

  function renderSectors(all) {
    const box = $("#sectorBoard");
    if (!all.length || !state.data?.real) { box.innerHTML = ""; return; }
    const m = {};
    all.forEach((g) => {
      const k = g.category || "其它";
      m[k] = (m[k] || 0) + 1;
    });
    const rows = Object.entries(m).sort((a, b) => b[1] - a[1]);
    box.innerHTML =
      `<button class="sector-chip ${!state.category ? "active" : ""}" data-sector="">全部 <span>${all.length}</span></button>` +
      rows.map(([name, cnt]) => `<button class="sector-chip ${state.category === name ? "active" : ""}" data-sector="${esc(name)}">${esc(name)} <span>${cnt}</span></button>`).join("");
  }

  function trendCell(g) {
    const d = state.data || {};
    let chg;
    if (g.isNewEntry) chg = `<span class="badge-new">新进榜</span>`;
    else if (!d.compareDate) chg = g.isNewProduct ? `<span class="badge-new">${esc(g.newReason || "新品")}</span>` : `<span class="muted-sm">首次记录</span>`;
    else if (g.change === null || g.change === undefined) chg = `<span class="badge-new">重新上榜</span>`;
    else if (g.change > 0) chg = `<span class="up">▲${g.change}</span>`;
    else if (g.change < 0) chg = `<span class="down">▼${-g.change}</span>`;
    else chg = `<span class="muted-sm">持平</span>`;
    const hist = (g.rankHistory || []).length > 1 ? spark(g.trend, 70, 22) : "";
    return `<div class="trend-cell">
      <div class="tc-top">${chg}${hist}</div>
      <small>在榜 ${g.daysOnChart || 1} 天 · 最高 #${g.bestRank || g.rank}</small>
    </div>`;
  }

  function crossCell(g) {
    const list = (g.cross || []).filter((c) => c.board !== "appstore_grossing");
    const arb = g.arbitrage ? `<span class="badge-new">${esc(g.arbitrage)}</span>` : "";
    if (!list.length && !arb) return `<div class="cross-cell"><span class="muted-sm">仅本榜</span></div>`;
    return `<div class="cross-cell">${arb}${list.map((c) => `<span class="cross-chip" title="${esc(c.label)} 榜第 ${c.rank} 名">${esc(c.label)} #${c.rank}</span>`).join("")}</div>`;
  }

  function monetCell(g) {
    const s = g.monetSignal;
    if (!s) return `<div class="monet-cell"><span class="pill mix">${esc(g.monetization || "—")}</span></div>`;
    const cls = s.level === "high" ? "s" : s.level === "mid" ? "a" : "c";
    const parts = [];
    if (s.pop) parts.push(`人气 #${s.pop}`);
    if (s.gross) parts.push(`${s.grossLabel || "畅销"} #${s.gross}`);
    if (s.newList) parts.push(`新游 #${s.newList}`);
    return `<div class="monet-cell"><span class="pill ${cls}">${esc(s.label)}</span><small>${parts.join(" · ") || "&nbsp;"}</small></div>`;
  }

  function renderOpps(opps) {
    const box = $("#oppBar");
    if (!box) return;
    if (!opps || !opps.length) { box.innerHTML = ""; return; }
    box.innerHTML = opps
      .map(
        (o) => `<button class="opp-card" data-detail-id="${esc(o.gameId)}">
          ${iconHtml(o.name, o.iconUrl, state.type === "steam")}
          <div style="min-width:0;flex:1">
            <span class="opp-tag">${esc(o.tag)}</span>
            <div class="opp-name">${esc(o.name)}</div>
            <div class="opp-reason">${esc(o.reason)}</div>
          </div>
        </button>`
      )
      .join("");
  }

  function renderRankChartSvg(points, w = 480, h = 110) {
    if (!points || !points.length) return `<div class="muted-sm">暂无历史快照</div>`;
    const ranks = points.map((p) => p.rank);
    const minR = Math.max(1, Math.min(...ranks) - 2);
    const maxR = Math.max(...ranks) + 2;
    const span = maxR - minR || 1;
    const padX = 24, padY = 16;
    const coords = points.map((p, i) => {
      const x = points.length === 1 ? w / 2 : padX + (i / (points.length - 1)) * (w - padX * 2);
      const y = padY + ((p.rank - minR) / span) * (h - padY * 2);
      return { x, y, ...p };
    });
    const d = coords.map((c, i) => `${i ? "L" : "M"}${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
    const dots = coords.map((c) => `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="4" fill="var(--accent)"/><text x="${c.x.toFixed(1)}" y="${(c.y - 7).toFixed(1)}" text-anchor="middle" font-size="11" fill="var(--text)">#${c.rank}</text>`).join("");
    return `<svg class="hist-svg" viewBox="0 0 ${w} ${h}">
      ${coords.length > 1 ? `<path d="${d}" fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linejoin="round"/>` : ""}
      ${dots}
    </svg>`;
  }

  function renderDashboard(all) {
    const box = $("#dashView");
    if (!box) return;
    if (!all.length) {
      box.innerHTML = `<div class="dash-card" style="grid-column:1/-1;text-align:center;color:var(--muted);padding:40px">本平台暂无数据，请先同步或导入榜单</div>`;
      return;
    }

    // 1. 赛道分布横向柱状图 (Top 8)
    const catMap = {};
    all.forEach((g) => { const k = g.category || "未归类"; catMap[k] = (catMap[k] || 0) + 1; });
    const cats = Object.entries(catMap).sort((a, b) => b[1] - a[1]).slice(0, 8);
    const maxCat = cats[0]?.[1] || 1;
    const catHtml = cats
      .map(([name, cnt]) => {
        const pct = Math.round((cnt / all.length) * 100);
        const w = Math.max(6, Math.round((cnt / maxCat) * 100));
        return `<div class="hbar-row" data-dash-cat="${esc(name)}">
          <span class="hbar-name">${esc(name)}</span>
          <div class="hbar-track"><div class="hbar-fill" style="width:${w}%"></div></div>
          <span class="hbar-val">${cnt} (${pct}%)</span>
        </div>`;
      })
      .join("");

    // 2. 1~2 周轻度可复刻 Top 5（优先 S/A 级轻度可复刻）
    const topLight = [...all]
      .filter((g) => g.cloneGrade !== "C")
      .sort((a, b) => {
        const score = (x) => (x.cloneCycle === "1-2周" ? 4 : 0) + (x.cloneGrade === "S" ? 3 : x.cloneGrade === "A" ? 2 : 0) + (x.arbitrage ? 1 : 0);
        return score(b) - score(a) || a.rank - b.rank;
      })
      .slice(0, 5);
    const lightHtml = topLight
      .map((g) => {
        const badge = g.arbitrage
          ? `<span class="badge-new">${esc(g.arbitrage)}</span>`
          : `<span class="cross-chip">${esc(g.cloneGrade)}级 · ${esc(g.cloneCycle)}</span>`;
        return `<div class="matrix-item" data-detail-id="${esc(g.id)}">
          ${iconHtml(g.name, g.iconUrl, g.type === "steam")}
          <div class="matrix-info">
            <b>#${g.rank} ${esc(g.name)}</b>
            <small>${esc(g.category)} · ${esc(g.monetization || "IAA")}</small>
          </div>
          ${badge}
        </div>`;
      })
      .join("");

    box.innerHTML = `
      <div class="dash-card">
        <h3>热门玩法赛道 <span>点赛道直接看列表</span></h3>
        <div class="hbar-list">${catHtml}</div>
      </div>
      <div class="dash-card">
        <h3>轻度可复刻 Top 5 <span>点击看趋势或直接复刻</span></h3>
        <div class="matrix-list">${lightHtml}</div>
      </div>`;
  }

  function renderPage1() {
    const all = state.data?.list || [];
    const list = filteredGames();
    const d = state.data || {};
    renderOpps(d.opportunities || []);

    const isDash = state.viewMode === "dashboard";
    $("#dashView").hidden = !isDash;
    // 列表页不再展示占半屏的赛道胶囊墙；仅在选中特定赛道时显示精简清除胶囊
    const sb = $("#sectorBoard");
    if (!isDash && state.category) {
      sb.hidden = false;
      sb.innerHTML = `<button type="button" class="p1-cat-pill" data-sector="${esc(state.category)}">当前赛道：${esc(state.category)} ×</button>`;
    } else {
      sb.hidden = true;
    }
    document.querySelector(".filter-bar").hidden = isDash;
    $("#listWrap").hidden = isDash;
    const lightBtn = $("#btnOnlyLight");
    if (lightBtn) lightBtn.classList.toggle("active", state.cloneCycle === "1-2周");
    if (isDash) {
      renderDashboard(all);
    }
    $("#kpiTotal").textContent = all.length;
    $("#kpiTotalSub").textContent = d.real ? `${d.snapshotDate} · ${d.historyDays || 1} 天` : "示例";
    const newCnt = all.filter((g) => matchSignal(g, "new")).length;
    const prodCnt = all.filter((g) => g.isNewProduct).length;
    const entryCnt = all.filter((g) => g.isNewEntry).length;
    $("#kpiNew").textContent = newCnt;
    $("#kpiNewSub").textContent = d.compareDate ? `新品 ${prodCnt} · 新进 ${entryCnt}` : "";
    const rc = $("#kpiRisingCard");
    if (d.compareDate) {
      rc.dataset.signal = "rising";
      $("#kpiRisingLabel").textContent = "飙升 (↑≥5)";
      $("#kpiRising").textContent = all.filter((g) => (g.change || 0) >= 5).length;
      $("#kpiRisingSub").textContent = `较 ${d.compareDate}`;
    } else {
      rc.dataset.signal = "light";
      $("#kpiRisingLabel").textContent = "轻度可复刻";
      $("#kpiRising").textContent = all.filter((g) => g.cloneCycle === "1-2周").length;
      $("#kpiRisingSub").textContent = "";
    }
    if (state.signal === "rising" && !d.compareDate) { state.signal = ""; $("#signalFilter").value = ""; }
    $("#kpiCross").textContent = all.filter((g) => matchSignal(g, "cross")).length;
    $("#kpiMoney").textContent = all.filter((g) => matchSignal(g, "money")).length;
    document.querySelectorAll(".kpi[data-signal]").forEach((k) => k.classList.toggle("active", k.dataset.signal === state.signal));

    if (state.type === "creatives") {
      $("#listWrap").hidden = true;
      const wall = $("#creativeWall");
      const cards = list.flatMap((g) => (g.creatives || []).map((c) => ({ ...c, game: g }))).slice(0, 30);
      wall.innerHTML = cards
        .map(
          (c) => `<article class="c-card">
            <div class="c-cover" style="background:${coverGrad(c.gameName)}" data-clone-id="${esc(c.gameId)}">
              <div class="c-cover-top"><span class="c-badge">${esc(c.style)}</span><span class="c-badge">${esc(c.duration)}</span></div>
              <div class="c-play">▶</div>
              <div class="c-cover-bot"><span>${esc(c.cta)}</span><span>投${c.days}天 · CTR ${esc(c.ctr)}</span></div>
            </div>
            <div class="c-body">
              <div style="display:flex;justify-content:space-between;font-size:12px"><b>${esc(c.gameName)}</b><span class="pill ${(c.game.cloneGrade || "a").toLowerCase()}">${esc(c.game.cloneGrade)}级 · ${esc(c.game.cloneCycle)}</span></div>
              <div class="c-copy">${esc(c.copy)}</div>
              <div class="c-hook">钩子：${esc(c.hook)}</div>
              <div class="c-links">
                <a class="ext-btn" href="${douyinUrl(c.gameName)}" target="_blank" rel="noopener">♪ 抖音</a>
                <a class="ext-btn" href="${ccUrl(c.gameName)}" target="_blank" rel="noopener">🎯 巨量</a>
                <button class="ext-btn" style="color:var(--cyan)" data-clone-id="${esc(c.gameId)}">🚀 复刻</button>
              </div>
            </div>
          </article>`
        )
        .join("");
      wall.hidden = false;
      return;
    }

    $("#creativeWall").hidden = true;
    $("#listWrap").hidden = isDash;

    $("#list").innerHTML = list
      .map((g, i) => {
        const gCls = (g.cloneGrade || "B").toLowerCase();
        const showTags = g.type === "douyin" || g.type === "wechat" || g.type === "googleplay" || g.type === "steam";
        return `<li class="row" data-detail-id="${esc(g.id)}">
          <span class="rank ${g.rank <= 3 ? "top" : ""}">${g.rank || i + 1}</span>
          <div class="game">${iconHtml(g.name, g.iconUrl, g.type === "steam")}
            <div>
              <div class="name-line">
                <span class="name">${esc(g.name)}</span>
                <span class="pill ${gCls}" title="${esc(g.aiEvaluated ? `AI评估：${g.aiComment || g.cloneCycle}` : "关键词粗评，可点右上角 AI 评估升级")}">${g.aiEvaluated ? "AI·" : ""}${esc(g.cloneGrade || "B")}级 · ${esc(g.cloneCycle || "待评估")}</span>
              </div>
              <div class="tags">
                <span class="tag">${esc(g.category)}${g.aiTheme ? ` · ${esc(g.aiTheme)}` : ""}</span>
                ${g.aiComment ? `<span class="tag" title="${esc(g.aiComment)}">${esc(g.aiComment)}</span>` : (showTags ? (g.tags || []).filter((t) => /#/.test(t)).slice(0, 2).map((t) => `<span class="tag">${esc(t)}</span>`).join("") : `<span class="tag">上线${g.launchDays}天</span>`)}
              </div>
            </div>
          </div>
          ${trendCell(g)}
          ${crossCell(g)}
          ${monetCell(g)}
          <button class="clone-btn" data-clone-id="${esc(g.id)}">复刻</button>
        </li>`;
      })
      .join("");
    const emptyEl = $("#empty");
    emptyEl.hidden = list.length > 0;
    if (!list.length && all.length) {
      emptyEl.innerHTML = `<div style="display:flex;flex-direction:column;align-items:center;gap:10px">
        <div style="font-weight:700;color:var(--text)">当前筛选条件下没有游戏</div>
        <div class="muted-sm">本榜共 ${all.length} 款，试试放宽筛选条件</div>
        <button class="tool-btn accent-btn" id="btnClearFilters">清除全部筛选</button>
      </div>`;
      $("#btnClearFilters").onclick = () => {
        Object.assign(state, { signal: "", category: "", cloneCycle: "", cloneGrade: "", monetization: "", keyword: "" });
        ["signalFilter", "cloneCycle", "cloneGrade", "monetization", "search"].forEach((id) => { const el = $("#" + id); if (el) el.value = ""; });
        renderPage1();
      };
    } else if (!list.length) {
      const info = PLATFORM_INFO[state.type] || { label: state.type, url: "#", tip: "暂无数据" };
      emptyEl.innerHTML = `<div style="display:flex;flex-direction:column;align-items:center;gap:10px">
        <div style="font-weight:700;color:var(--text)">${esc(info.label)} 榜单暂无本地真实数据</div>
        <div class="muted-sm" style="max-width:520px">${esc(info.tip)}</div>
        <div class="head-actions">
          <a class="tool-btn" href="${esc(info.url)}" target="_blank" rel="noopener">↗ 打开 ${esc(info.label)} 官方/参考榜</a>
          <button class="tool-btn accent-btn" onclick="document.getElementById('openSyncHelper').click()">📋 粘贴榜单文字入库</button>
          <button class="tool-btn" onclick="document.getElementById('openAddGame').click()">+ 录入 ${esc(info.label)} 游戏</button>
        </div>
      </div>`;
    }
  }

  async function startCloneFromGame(g) {
    const res = await DataSource.createProject({
      gameId: g.id,
      name: g.name,
      category: g.category,
      monetization: g.monetization,
      cloneCycle: g.cloneCycle || "1-2周",
      cloneGrade: g.cloneGrade || "A",
      hook: g.hook || "",
      gameplayNotes: `参考爆款：${g.name}（${g.category}/${g.monetization}）\n核心买量钩子：${g.hook || ""}\n主力素材类型：${g.creativeType || ""}`,
      captureLinks: [{ title: "抖音原视频搜索", url: douyinUrl(g.name) }, { title: "巨量创意参考", url: ccUrl(g.name) }],
    });
    if (res && res.project) {
      await refreshProjects(res.project.projectId);
      gotoPage(2);
      if (!(res.project.files || []).length) {
        triggerAutoCapture(res.project.projectId);
      }
    }
  }

  function openGameDetail(id) {
    const g = (state.data?.list || []).find((x) => x.id === id);
    if (!g) return;
    const aiCard = g.aiEvaluated
      ? `<div class="card" style="background:var(--accent-soft);border-color:var(--accent);margin-bottom:12px">
          <div style="font-size:13px;font-weight:700;color:var(--accent);margin-bottom:6px">AI 立项评估：${esc(g.cloneGrade)}级 · ${esc(g.cloneCycle)} · ${esc(g.category)}${g.aiTheme ? ` · ${esc(g.aiTheme)}` : ""} · ${esc(g.monetization)}</div>
          <div style="font-size:14px;line-height:1.6">${esc(g.aiComment || "已完成分类与周期评估")}</div>
        </div>`
      : "";
    $("#modalBody").innerHTML = `
      <div style="display:flex;gap:14px;align-items:center;margin-bottom:14px">${iconHtml(g.name, g.iconUrl, g.type === "steam")}
        <div><h2>${esc(g.name)}</h2><p class="muted-sm">${esc(g.developer)} · ${esc(g.category)} · ${esc(g.monetization)} · ${esc(g.cloneCycle)}</p></div>
      </div>
      ${aiCard}
      <div id="modalHistoryBox" class="hist-box">
        <div class="hist-head"><b>历史排名趋势（近 30 天）</b><span class="muted-sm">加载中...</span></div>
      </div>
      <div class="card" style="background:var(--card2);margin-bottom:12px">
        <div class="muted-sm" style="margin-bottom:4px">游戏简介 / 榜单信息</div>
        <div style="font-size:14px;line-height:1.6">${esc(g.summary || g.hook || g.desc)}</div>
      </div>
      <div class="form-actions">
        ${g.storeUrl ? `<a class="tool-btn" href="${esc(g.storeUrl)}" target="_blank" rel="noopener">商店主页</a>` : ""}
        <a class="tool-btn" href="${douyinUrl(g.name)}" target="_blank" rel="noopener">抖音视频</a>
        <a class="tool-btn" href="${ccUrl(g.name)}" target="_blank" rel="noopener">巨量创意</a>
        <button id="modalCloneBtn" class="primary-btn">发起复刻</button>
      </div>`;
    $("#modal").hidden = false;
    $("#modalCloneBtn").onclick = () => { $("#modal").hidden = true; startCloneFromGame(g); };
    fetch(`/api/game/history?board=${encodeURIComponent(g.type || state.type)}&gameId=${encodeURIComponent(g.id)}&days=30`)
      .then((r) => r.json())
      .then((h) => {
        const box = $("#modalHistoryBox");
        if (!box) return;
        const pts = h.points || [];
        const stat = pts.length
          ? `在榜 ${h.daysOnChart} 天 · 最高 #${h.bestRank} · 最低 #${h.worstRank}`
          : "暂无历史记录";
        const pills = pts.slice(-10).map((p) => `<span class="hist-day">${esc(p.date.slice(5))}<b>#${p.rank}</b></span>`).join("");
        box.innerHTML = `<div class="hist-head"><b>历史排名趋势（近 30 天）</b><span class="muted-sm">${stat}</span></div>
          ${renderRankChartSvg(pts)}
          <div class="hist-days">${pills}</div>`;
      })
      .catch(() => {});
  }

  // 拆分用户手工笔记与自动采集情报块
  function splitAutoBlock(text, marker) {
    const s = String(text || "");
    const idx = s.indexOf(marker);
    if (idx < 0) return { manual: s.trim(), auto: "" };
    return { manual: s.slice(0, idx).trim(), auto: s.slice(idx).trim() };
  }

  function parseAutoIntel(notesAuto, adsAuto) {
    if (!notesAuto && !adsAuto) return null;
    const lines = (notesAuto || "").split(/\r?\n/);
    let title = "公开商店情报", rating = "", descLines = [], good = [], pain = [], mode = "";
    for (const raw of lines) {
      const l = raw.trim();
      if (!l) continue;
      if (l.startsWith("【自动采集情报")) { title = l.replace(/^【|】$/g, ""); continue; }
      if (l.startsWith("评分：")) { rating = l.replace("评分：", ""); continue; }
      if (l.startsWith("官方玩法简介：")) { mode = "desc"; descLines.push(l.replace("官方玩法简介：", "")); continue; }
      if (l.startsWith("玩家好评亮点")) { mode = "good"; continue; }
      if (l.startsWith("玩家差评")) { mode = "pain"; continue; }
      if (mode === "good" && l.startsWith("-")) good.push(l.replace(/^-\s*/, ""));
      else if (mode === "pain" && l.startsWith("-")) pain.push(l.replace(/^-\s*/, ""));
      else if (mode === "desc") descLines.push(l);
    }
    const adClues = (adsAuto || "")
      .split(/\r?\n/)
      .map((x) => x.trim())
      .filter((x) => x.startsWith("-"))
      .map((x) => x.replace(/^-\s*/, ""));
    const seen = new Set();
    const allPains = [...adClues, ...pain].filter((x) => {
      if (seen.has(x)) return false;
      seen.add(x);
      return true;
    }).slice(0, 6);
    return { title, rating, desc: descLines.join("\n"), good: good.slice(0, 3), pains: allPains };
  }

  // ==================== 第 2 页：体验与采集 ====================
  function renderPage2() {
    const p = activeProject();
    $("#p2Empty").hidden = Boolean(p);
    $("#p2Content").hidden = !p;
    if (!p) return;

    $("#p2Title").textContent = p.name;
    $("#p2Douyin").href = douyinUrl(p.name);
    $("#p2Cc").href = ccUrl(p.name);

    const nSplit = splitAutoBlock(p.gameplayNotes, "【自动采集情报");
    const aSplit = splitAutoBlock(p.adPoints, "【评论区提取的变现/卡点线索】");
    state._p2AutoNotes = nSplit.auto;
    state._p2AutoAds = aSplit.auto;

    $("#p2Reskin").value = p.reskinTheme || "";
    $("#p2Gameplay").value = nSplit.manual;
    $("#p2AdPoints").value = aSplit.manual;
    $("#p2AdHook").value = (p.uaPlan && p.uaPlan.adHook) || "";
    $("#p2SaveHint").textContent = "";

    // 1. 全宽实机画面画廊
    const files = p.files || [];
    $("#p2ShotCount").textContent = files.length ? `（${files.length} 张 · 点击放大）` : "";
    $("#p2Gallery").innerHTML = files.length
      ? files
          .map(
            (f) => `<div class="p2-shot" data-zoom="/${esc(f.rel_path)}">
              <img src="/${esc(f.rel_path)}" alt="${esc(f.filename)}" />
              <button class="p2-shot-del" data-del-file="${esc(f.file_id)}" title="删除">×</button>
            </div>`
          )
          .join("")
      : `<div class="muted-sm" style="padding:18px 4px">暂无实机截图，点击顶部「一键抓实机素材」可自动拉取公开商店实机图。</div>`;

    // 1.5 实机试玩视频（支持本地上传录屏 + B站嵌入播放）
    const allLinks = p.captureLinks || [];
    const videos = [];
    const normalLinks = [];
    allLinks.forEach((l, idx) => {
      const mBv = String(l.bvid || l.url || "").match(/BV[0-9A-Za-z]{10}/);
      if (l.kind === "local_video") {
        videos.push({ ...l, vidKey: l.url, _idx: idx });
      } else if (l.kind === "video" || mBv) {
        const bv = l.bvid || mBv[0];
        videos.push({ ...l, bvid: bv, vidKey: bv, _idx: idx });
      } else {
        normalLinks.push({ ...l, _idx: idx });
      }
    });
    const vCard = $("#p2VideoCard");
    if (videos.length) {
      vCard.hidden = false;
      $("#p2VideoCount").textContent = `（共 ${videos.length} 个 · 页内直接播放）`;
      if (!state._p2ActiveVid || !videos.some((v) => v.vidKey === state._p2ActiveVid)) {
        state._p2ActiveVid = videos[0].vidKey;
      }
      const curV = videos.find((v) => v.vidKey === state._p2ActiveVid) || videos[0];
      const extBtn = $("#p2VideoOpenExt");
      const exBtn = $("#p2ExtractCurVid");
      if (curV.kind === "local_video") {
        extBtn.hidden = true;
        if (exBtn) exBtn.hidden = true;
        $("#p2VideoPlayer").innerHTML = `<video src="${esc(curV.url)}" controls style="width:100%;height:100%;background:#000"></video>`;
      } else {
        const vurl = curV.url || `https://www.bilibili.com/video/${curV.bvid}`;
        extBtn.href = vurl;
        extBtn.hidden = false;
        if (exBtn) { exBtn.hidden = false; exBtn.dataset.vidUrl = vurl; }
        $("#p2VideoPlayer").innerHTML = `<iframe src="https://player.bilibili.com/player.html?bvid=${encodeURIComponent(curV.bvid)}&high_quality=1&danmaku=0&autoplay=0" allowfullscreen="true" referrerpolicy="no-referrer"></iframe>`;
      }
      $("#p2VideoList").innerHTML = videos
        .map(
          (v) => `<button type="button" class="p2-vitem ${v.vidKey === curV.vidKey ? "active" : ""}" data-play-vid="${esc(v.vidKey)}">
            <span class="p2-vitem-title">${esc(v.title || v.bvid)}</span>
            <span class="p2-vitem-meta"><span>${v.kind === "local_video" ? "本地录屏" : `B站 · ${esc(v.bvid)}`}</span><span>${v.duration ? `时长 ${esc(v.duration)}` : "点击播放"}</span></span>
          </button>`
        )
        .join("");
    } else {
      vCard.hidden = true;
    }

    // 1.8 爆款专属分析档案（与反重力/Codex MCP 双向互通）
    const ua = p.uaPlan || {};
    const flowMd = [ua.webBreakdown, ua.flowBlueprint].filter(Boolean).join("\n\n---\n\n");
    const logs = ua.dossierLogs || [];
    const flowCard = $("#p2FlowCard");
    if (flowCard) {
      if (flowMd || ua.videoTranscript || logs.length) {
        flowCard.hidden = false;
        const badge = $("#p2DossierBadge");
        if (badge) {
          badge.textContent = logs.length
            ? `（已沉淀完善 ${logs.length} 次 · 与反重力/Codex MCP 双向互通）`
            : "（与反重力/Codex MCP 双向互通）";
        }
        $("#p2FlowBody").innerHTML = flowMd
          ? renderMarkdown(flowMd)
          : `<div class="muted-sm">已提取视频解说字幕，点击右上角「重新抓取更新」可自动结合全网攻略生成 4 段式流程蓝图。</div>`;
        const srcs = ua.webGuideSources || [];
        $("#p2FlowSources").innerHTML = srcs
          .map((s) => `<a class="p2-link-pill" href="${esc(s.url)}" target="_blank" rel="noopener">📄 ${esc((s.title || "").slice(0, 26))} ↗</a>`)
          .join("");
        const lBox = $("#p2DossierLogsBox");
        if (lBox) {
          if (logs.length) {
            lBox.hidden = false;
            $("#p2DossierLogs").innerHTML = logs
              .map((l) => `<div>• <b>${esc(l.at || "")}</b> [${esc(l.author || "AI")}] ${esc(l.summary || "")}</div>`)
              .join("");
          } else {
            lBox.hidden = true;
          }
        }
        const tBox = $("#p2TranscriptBox");
        if (ua.videoTranscript) {
          tBox.hidden = false;
          $("#p2TranscriptText").textContent = ua.videoTranscript;
        } else {
          tBox.hidden = true;
        }
      } else {
        flowCard.hidden = true;
      }
    }

    // 2. 结构化情报看板（无文本框、无滚动条）
    const intel = parseAutoIntel(nSplit.auto, aSplit.auto);
    const intelCard = $("#p2IntelCard");
    if (intel) {
      intelCard.hidden = false;
      $("#p2IntelTitle").textContent = intel.title;
      const rEl = $("#p2IntelRating");
      if (intel.rating) { rEl.textContent = intel.rating; rEl.hidden = false; }
      else { rEl.hidden = true; }
      $("#p2IntelBody").innerHTML = `
        <div class="p2-intel-col">
          ${intel.desc ? `<div><div class="p2-intel-label">官方玩法简介</div><div class="p2-desc-text">${esc(intel.desc)}</div></div>` : ""}
          ${intel.good.length ? `<div><div class="p2-intel-label">玩家好评亮点</div><div class="p2-quote-list">${intel.good.map((x) => `<div class="p2-quote good">${esc(x)}</div>`).join("")}</div></div>` : ""}
        </div>
        <div class="p2-intel-col">
          ${intel.pains.length ? `<div><div class="p2-intel-label">玩家差评与变现卡点（复刻避坑重点）</div><div class="p2-quote-list">${intel.pains.map((x) => `<div class="p2-quote pain">${esc(x)}</div>`).join("")}</div></div>` : `<div class="muted-sm">暂未提取到明显差评痛点</div>`}
        </div>`;
    } else {
      intelCard.hidden = true;
    }

    // 3. 紧凑胶囊参考链接（仅展示非视频的普通链接）
    $("#p2LinkList").innerHTML = normalLinks.length
      ? normalLinks
          .map(
            (l) => `<span class="p2-link-pill">
              ${l.url ? `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.title)} ↗</a>` : `<span>${esc(l.title)}</span>`}
              <button data-del-link="${l._idx}" title="删除">×</button>
            </span>`
          )
          .join("")
      : `<span class="muted-sm">暂无参考链接</span>`;
  }

  // ==================== 第 3 页：AI 拆解与 Unity 复刻 ====================
  const AI_MODS = {
    core: {
      desc: "全功能清单 + 全界面交互流 + 前10关策划数值表与 JSON 配置，给策划与制作人直接定需求。",
      buildPrompt: (p) =>
        `请作为资深小游戏主策，对目标爆款《${p.name}》（分类：${p.category}，变现：${p.monetization}，复刻周期：${p.cloneCycle}）做**可直接开工的全功能与数值拆解**。\n` +
        `【采集与决策情报】\n换皮方向：${p.reskinTheme || "待定"}\n玩法与玩家痛点：${p.gameplayNotes || "无"}\n广告点位：${p.adPoints || "无"}\n买量前5秒钩子：${(p.uaPlan && p.uaPlan.adHook) || "待定"}\n\n` +
        `请严格按「4 段式黄金立项拆解模板」输出（全部用清晰表格与箭头链，不要空话）：\n` +
        `1. **游戏整体结构定性**：明确原版是「单局关卡式」还是「持续经营 / 持久棋盘 / 养成 / 装修 / 剧情互驱式」，指出复刻时最容易犯的结构降维错误。\n` +
        `2. **原版全界面测绘表（Markdown 表格）**：逐一列出所有核心界面（登录启动、主场景/大地图、装修/养成、核心玩法棋盘/战场、失败复活、过关结算、剧情/商店/排行等），每行写清「界面名」「原版视角与画面构成」「核心交互按钮」。\n` +
        `3. **原版完整核心玩法闭环链**：用一条无断点的箭头链写出（如：消耗体力 → 生产器出物 → 多级合成 → 完成订单 → 金币 → 装修任务 → 推进剧情 → 解锁新区域）。\n` +
        `4. **全量功能模块 P0/P1/P2 分级表 + 策划数值表**：\n   - 功能模块表（模块名、具体要补齐的内容、优先级 P0/P1/P2，以及 P0 真实工作量评估）；\n   - 关键数值表（前 10 关/前 10 级进度、资源/经济/冷却、心理卡点设计：第1关15秒爽过、第2关差2步卡死）+ 可直接导入程序的 JSON 配置表示例。`,
    },
    reskin: {
      desc: "按界面逐页拆解全套视觉与美术清单（含视角、屏占比、所有 UI 与核心资产），直接发给美术报价和出图。",
      buildPrompt: (p) =>
        `请针对小游戏《${p.name}》（${p.category}，换皮意向：${p.reskinTheme || "请推荐"}），结合玩法记录：\n${p.gameplayNotes || "无"}\n\n` +
        `请按美术最直观的交付标准输出：\n` +
        `1. **镜头视角与整体视觉风格定调**（明确：纯顶视 / 45°斜俯视 / 桌台透视 / 3D堆叠；主辅色号；光影质感；并提供 1 段可直接用于 AI 生图的统一画风词）；\n` +
        `2. **3 套避开同质化过审的差异化换皮方案**（备选名 + 核心视觉记忆点）；\n` +
        `3. **按界面逐页拆解全部美术资产清单（Markdown 表格）**：必须逐页列出「① 大厅主界面」「② 局内核心玩法界面（标明顶栏/主操作区/槽位/道具栏屏占比）」「③ 失败复活弹窗」「④ 过关结算界面」「⑤ 皮肤商店与地域排行榜」「⑥ 破防/炫耀分享战绩图」所需的每一个背景、图标、角色/道具、按钮状态、特效与音效（含建议尺寸与优先级）。`,
    },
    ads: {
      desc: "设计高 eCPM、高转化率（IPU ≥ 8）的 IAA 激励视频与侧边栏复访变现方案。",
      buildPrompt: (p) =>
        `请为复刻自《${p.name}》的抖音 ${p.monetization} 小游戏设计变现点位表。\n当前记录：${p.adPoints || "无"}\n\n` +
        `请输出 Markdown 表格，包含：广告触发场景、激励视频/插屏类型、用户痛点心理、预计触发渗透率、防流失保护策略（例如首局不弹插屏、失败第2次引导激励复活等）。`,
    },
    unity: {
      desc: "程序全功能开发清单（含人天估时）+ 架构设计 + 核心状态机与统一广告/埋点代码骨架。",
      buildPrompt: (p) =>
        `你是资深小游戏主程（精通 H5/WebGL 与 Unity C#）。我们要在 ${p.cloneCycle || "1-2周"} 内复刻《${p.name}》（换皮方向：${p.reskinTheme || "待定"}）。\n` +
        `玩法与情报：${p.gameplayNotes || "无"}\n广告点位：${p.adPoints || "无"}\n\n` +
        `请直接输出可供程序立项排期与开工的技术拆解：\n` +
        `1. **程序全功能开发清单（Markdown 表格）**：逐项列出程序要实现的所有功能模块（输入触控、核心玩法状态机、关卡配置加载、对象池与消除动效、音效震动、本地存档、激励视频广告封装、游玩埋点与地域排行榜接口、打包防闪退适配），标明「技术要点」「预估人天」「风险点」。\n` +
        `2. **推荐的工程目录结构与核心类/模块职责划分**。\n` +
        `3. **核心玩法状态机与关卡数据读取代码骨架**（含统一广告接口与编辑器 Mock 测试模式）。\n` +
        `4. **上架性能与防闪退关键检查项**（首包体积、内存回收、弱网/断线处理）。`,
    },
    demo: {
      desc: "AI 生成多界面完整闭环 HTML5 竖屏可玩原型（主界面 → 局内玩法 → 激励复活 → 过关双倍结算 → 局外皮肤商店）。",
      buildPrompt: (p) =>
        `请为竖屏小游戏《${p.name}》（分类：${p.category}，变现：${p.monetization}，换皮方向：${p.reskinTheme || "默认"}）生成一个**多界面完整闭环的单文件 HTML5 可玩原型 DEMO**（不要只有一个单局界面！）。\n` +
        `核心玩法：${(p.gameplayNotes || "").slice(0, 350)}\n` +
        `严格要求：\n1. 只输出一个完整的 <!DOCTYPE html>...</html> 代码块，不依赖任何外部图片/字体/CDN；\n` +
        `2. 适配 372x680 竖屏界面，必须包含 5 个完整可切换界面：\n` +
        `   - 主界面（标题、当前关卡、金币顶栏、开始游戏按钮、皮肤商店入口、模拟抖音侧边栏复访领奖弹窗）；\n` +
        `   - 局内玩法界面（核心操作循环、连击反馈、倒计时、底部道具栏、返回主页）；\n` +
        `   - 失败/卡关激励视频复活弹窗（点击模拟看广告3秒发奖继续）；\n` +
        `   - 过关结算界面（星级、金币、普通领取 vs 看激励视频双倍领取、下一关按钮，至少做3关难度递增）；\n` +
        `   - 局外皮肤/装扮商店界面（可用金币或看广告解锁新皮肤，装备后局内视觉真的变化）；\n` +
        `3. 代码务必零报错、交互流畅、上手即玩。`,
    },
  };

  // 轻量 Markdown → 排版 HTML 渲染器 + 代码块自动拆文件卡片
  function renderP3Markdown(mdText) {
    const blocks = [];
    const codeFiles = [];
    const text = String(mdText || "").replace(/\r\n/g, "\n");
    // 先提取 fenced code blocks 保护起来
    const placeholderText = text.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
      const idx = blocks.length;
      const cleanLang = (lang || "text").toLowerCase();
      // 自动识别代码文件名（如 // PotMatchManager.cs 或 class Foo）
      let fname = "";
      const mFirst = code.match(/^(?:\/\/|#)\s*([A-Za-z0-9_.\-/]+\.(?:cs|json|js|ts|txt|shader))/m);
      const mClass = code.match(/\b(?:class|struct|enum)\s+([A-Za-z0-9_]+)/);
      if (mFirst) fname = mFirst[1].split("/").pop();
      else if (cleanLang === "json") fname = `config_${codeFiles.length + 1}.json`;
      else if (mClass && (cleanLang === "csharp" || cleanLang === "cs")) fname = `${mClass[1]}.cs`;
      else fname = `snippet_${codeFiles.length + 1}.${cleanLang === "csharp" ? "cs" : cleanLang || "txt"}`;
      const fIdx = codeFiles.length;
      codeFiles.push({ fname, lang: cleanLang, code: code.trimEnd() });
      blocks.push(
        `<div class="p3-code-card" id="p3code_${fIdx}">
          <div class="p3-code-head">
            <span><b>${esc(fname)}</b> · ${esc(cleanLang)}</span>
            <div class="p3-code-actions">
              <button type="button" data-copy-code="${fIdx}">复制代码</button>
              <button type="button" data-dl-code="${fIdx}">下载 ${esc(fname)}</button>
            </div>
          </div>
          <pre>${esc(code.trimEnd())}</pre>
        </div>`
      );
      return `\n@@CODEBLOCK_${idx}@@\n`;
    });

    const inlineFmt = (s) =>
      esc(s)
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
        .replace(/\*([^*]+)\*/g, "<em>$1</em>");

    const lines = placeholderText.split("\n");
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();
      if (!trimmed) { i++; continue; }
      const mCb = trimmed.match(/^@@CODEBLOCK_(\d+)@@$/);
      if (mCb) { out.push(blocks[Number(mCb[1])]); i++; continue; }
      // Markdown Table
      if (trimmed.includes("|") && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) {
        const parseRow = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const headers = parseRow(trimmed);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim().includes("|")) {
          rows.push(parseRow(lines[i]));
          i++;
        }
        out.push(
          `<div class="p3-table-wrap"><table><thead><tr>${headers.map((h) => `<th>${inlineFmt(h)}</th>`).join("")}</tr></thead><tbody>` +
            rows.map((r) => `<tr>${headers.map((_, ci) => `<td>${inlineFmt(r[ci] || "")}</td>`).join("")}</tr>`).join("") +
            `</tbody></table></div>`
        );
        continue;
      }
      // Headings
      const mh = trimmed.match(/^(#{1,4})\s+(.+)$/);
      if (mh) {
        const lvl = mh[1].length;
        out.push(`<h${lvl}>${inlineFmt(mh[2])}</h${lvl}>`);
        i++; continue;
      }
      if (/^---+$/.test(trimmed)) { out.push(`<hr style="border:0;border-top:1px solid var(--line);margin:18px 0"/>`); i++; continue; }
      if (trimmed.startsWith(">")) {
        out.push(`<blockquote>${inlineFmt(trimmed.replace(/^>\s*/, ""))}</blockquote>`);
        i++; continue;
      }
      // Unordered list
      if (/^[-*•]\s+/.test(trimmed)) {
        const items = [];
        while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
          items.push(`<li>${inlineFmt(lines[i].trim().replace(/^[-*•]\s+/, ""))}</li>`);
          i++;
        }
        out.push(`<ul>${items.join("")}</ul>`);
        continue;
      }
      // Ordered list
      if (/^\d+\.\s+/.test(trimmed)) {
        const items = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          items.push(`<li>${inlineFmt(lines[i].trim().replace(/^\d+\.\s+/, ""))}</li>`);
          i++;
        }
        out.push(`<ol>${items.join("")}</ol>`);
        continue;
      }
      out.push(`<p>${inlineFmt(trimmed)}</p>`);
      i++;
    }
    return { html: out.join("\n"), codeFiles };
  }

  function renderPage3() {
    const p = activeProject();
    $("#p3Empty").hidden = Boolean(p);
    $("#p3Content").hidden = !p;
    if (!p) return;
    $("#p3Title").textContent = p.name;
    const resMap = p.aiResult || {};
    document.querySelectorAll("#aiModuleTabs button").forEach((b) => {
      const m = b.dataset.mod;
      b.classList.toggle("active", m === state.aiMod);
      b.classList.toggle("has-doc", Boolean(resMap[m] && resMap[m].trim()));
    });
    $("#aiModDesc").textContent = AI_MODS[state.aiMod].desc;
    const content = resMap[state.aiMod] || "";
    $("#aiOutput").value = content;
    $("#aiStatus").hidden = true;
    $("#p3SaveHint").textContent = "";

    const isEdit = state.p3View === "edit";
    $("#p3PreviewWrap").hidden = isEdit;
    $("#p3EditWrap").hidden = !isEdit;
    const tb = $("#p3Toolbar");
    if (tb) tb.hidden = state.aiMod === "demo" && !isEdit;
    const expBtn = $("#btnExportMd");
    if (expBtn) expBtn.hidden = state.aiMod === "demo";
    const teBtn = $("#p3ToggleEdit");
    if (teBtn) teBtn.textContent = isEdit ? "返回排版阅读" : "编辑原文";

    if (!isEdit) {
      const docEl = $("#p3DocView");
      const barEl = $("#p3CodeBar");
      if (!content.trim()) {
        barEl.hidden = true;
        docEl.innerHTML = `<div class="p3-empty-doc">${
          state.aiMod === "demo"
            ? "还没有生成可玩原型，点击右上角 <b>「一键 AI 生成」</b> 即可直接在手机框里试玩核心玩法。"
            : "该岗位交付文档尚未生成，点击右上角 <b>「一键 AI 生成」</b> 即可自动产出。"
        }</div>`;
        state._p3CodeFiles = [];
      } else if (state.aiMod === "demo") {
        barEl.hidden = true;
        state._p3CodeFiles = [];
        const mHtml = content.match(/<!DOCTYPE html[\s\S]*?<\/html>/i) || content.match(/<html[\s\S]*?<\/html>/i);
        const demoHtml = mHtml ? mHtml[0] : content;
        state._p3DemoHtml = demoHtml;
        docEl.innerHTML = `
          <div class="p3-demo-stage">
            <div class="p3-phone-frame">
              <iframe id="p3DemoFrame" sandbox="allow-scripts allow-same-origin"></iframe>
            </div>
            <div class="p3-demo-side">
              <div class="p3-demo-box">
                <h4>试玩与一键分发</h4>
                <div style="display:flex;gap:8px;flex-wrap:wrap">
                  <button type="button" id="p3DemoReload" class="tool-btn">重新开始</button>
                  <button type="button" id="p3DemoOpenNew" class="tool-btn">全屏玩</button>
                  <button type="button" id="p3DemoPublish" class="primary-btn">发布到 /play 试玩展厅</button>
                  <button type="button" id="p3DemoZip" class="tool-btn accent-btn">导出 H5 上架包 (.zip)</button>
                  <button type="button" id="p3DemoDownload" class="tool-btn">下载单页 (.html)</button>
                </div>
                <div id="p3PlayLinkBox" class="muted-sm" style="margin-top:10px"></div>
              </div>
              <div class="p3-demo-box">
                <h4>本机工具与项目专属 MCP 密钥</h4>
                <div id="p3McpClients" style="display:flex;flex-direction:column;gap:8px;margin-bottom:10px"></div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
                  <button type="button" id="p3CopyMcp" class="primary-btn">复制本项目专属 MCP 指令（免密）</button>
                  <button type="button" id="p3ResetToken" class="tool-btn">重置项目密钥</button>
                </div>
                <div id="p3McpStat" class="muted-sm"></div>
              </div>
              <div class="p3-demo-box">
                <h4>版本历史（防多人覆盖 · 一键回滚）</h4>
                <div id="p3BuildList" class="muted-sm">暂无推送版本记录</div>
              </div>
            </div>
          </div>`;
        const frame = $("#p3DemoFrame");
        if (frame) frame.srcdoc = demoHtml;
        const tok = p.mcpToken || "";
        const mcpUrl = tok ? `${location.origin}/mcp?token=${encodeURIComponent(tok)}` : `${location.origin}/mcp`;
        const mcpPrompt = `请接入艾星游科《${p.name}》专属 MCP（地址：${mcpUrl}），调用 aixing_get_active_project 读取本项目情报与爆款规范，帮我优化这款 H5 小游戏并推送新版本预览。`;
        $("#p3CopyMcp").onclick = async () => {
          await navigator.clipboard.writeText(mcpPrompt).catch(() => {});
          $("#p3CopyMcp").textContent = "已复制本项目专属指令";
          setTimeout(() => { $("#p3CopyMcp").textContent = "复制本项目专属 MCP 指令（免密）"; }, 1600);
        };
        $("#p3ResetToken").onclick = async () => {
          if (!confirm("重置后，旧的项目 MCP 链接将立即失效（可用于收回外包/协作权限），确认重置？")) return;
          const r = await fetch(`/api/projects/${encodeURIComponent(p.projectId)}/token/reset`, { method: "POST" }).then((x) => x.json());
          if (r.ok) { await refreshProjects(p.projectId); }
        };
        const renderBuilds = async () => {
          const bEl = $("#p3BuildList");
          if (!bEl) return;
          try {
            const res = await fetch(`/api/projects/${encodeURIComponent(p.projectId)}/builds`).then((r) => r.json());
            const listB = res.builds || [];
            if (!listB.length) { bEl.innerHTML = `<span class="muted-sm">通过 Codex / 反重力推送版本后，会自动在此留档（v1 / v2 / v3）支持随时回滚。</span>`; return; }
            bEl.innerHTML = listB
              .map(
                (b) => `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;margin-top:6px;border-radius:8px;background:var(--card);border:1px solid var(--line)">
                  <div style="min-width:0"><b style="font-size:13px">v${b.version}</b> <span class="muted-sm">${esc(b.note)} · ${esc((b.createdAt || "").slice(5, 16).replace("T", " "))}</span></div>
                  <button type="button" class="tool-btn" style="padding:3px 10px;font-size:12px" data-rb-bid="${esc(b.buildId)}">回滚</button>
                </div>`
              )
              .join("");
            bEl.querySelectorAll("[data-rb-bid]").forEach((btn) => {
              btn.onclick = async () => {
                const r2 = await fetch(`/api/projects/${encodeURIComponent(p.projectId)}/builds/${encodeURIComponent(btn.dataset.rbBid)}/rollback`, { method: "POST" }).then((r) => r.json());
                if (r2.ok) { await refreshProjects(p.projectId); }
              };
            });
          } catch (_) {}
        };
        renderBuilds();
        const renderLocalClients = async () => {
          const boxC = $("#p3McpClients");
          if (!boxC) return;
          try {
            const res = await fetch("/api/mcp/clients").then((r) => r.json());
            if (res.isCloud) {
              boxC.innerHTML = `<div class="muted-sm">当前为云端访问模式，点击下方「复制造游指令」发给 Codex / 反重力 即可通过 <code>${esc(mcpUrl)}</code> 直连。</div>`;
              return;
            }
            const listC = (res.clients || []).filter((c) => c.installed);
            if (!listC.length) {
              boxC.innerHTML = `<div class="muted-sm">暂未检测到本机安装的 Codex / 反重力 / Cursor，可直接点击下方「复制造游指令」。</div>`;
              return;
            }
            boxC.innerHTML = listC
              .map(
                (c) => `<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 12px;border-radius:10px;background:var(--card);border:1px solid var(--line)">
                  <div>
                    <b style="font-size:14px">${esc(c.name)}</b>
                    <div class="muted-sm" style="font-size:12px">${c.loggedIn ? "已安装并登录" : "已安装"} · ${c.connected ? "已自动连接 aixing-mcp" : "未连接"}</div>
                  </div>
                  <button type="button" class="${c.connected ? "tool-btn" : "primary-btn"}" data-connect-mcp="${esc(c.id)}" ${c.connected ? "disabled" : ""}>${c.connected ? "✓ 已连接" : "一键自动连接"}</button>
                </div>`
              )
              .join("");
            boxC.querySelectorAll("[data-connect-mcp]").forEach((btn) => {
              btn.onclick = async () => {
                btn.disabled = true; btn.textContent = "连接中...";
                const r2 = await fetch("/api/mcp/connect", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ client: btn.dataset.connectMcp }),
                }).then((r) => r.json());
                if (r2.ok) {
                  await renderLocalClients();
                  $("#p3McpStat").textContent = r2.message;
                } else {
                  alert("连接失败：" + (r2.error || "未知错误"));
                  btn.disabled = false; btn.textContent = "一键自动连接";
                }
              };
            });
          } catch (_) {
            boxC.innerHTML = `<div class="muted-sm">检测本机客户端失败，可直接点击下方「复制造游指令」。</div>`;
          }
        };
        renderLocalClients();
        fetch("/api/mcp/stats").then((r) => r.json()).then((s) => {
          if (s.ok) $("#p3McpStat").textContent = `已发布 ${s.publishedGames} 款 · 记录 ${s.trajectories} 条 MCP 轨迹 · ${s.playEvents} 条游玩事件`;
        }).catch(() => {});
        $("#p3DemoReload").onclick = () => { if (frame) frame.srcdoc = demoHtml; };
        $("#p3DemoOpenNew").onclick = () => {
          const blob = new Blob([demoHtml], { type: "text/html;charset=utf-8" });
          window.open(URL.createObjectURL(blob), "_blank");
        };
        $("#p3DemoDownload").onclick = () => downloadTextFile(`${p.name}_可玩原型DEMO.html`, demoHtml);
        $("#p3DemoZip").onclick = () => {
          window.location.href = `/api/projects/${encodeURIComponent(p.projectId)}/export-h5`;
        };
        $("#p3DemoPublish").onclick = async () => {
          const btn = $("#p3DemoPublish");
          btn.disabled = true; btn.textContent = "发布中...";
          try {
            const r = await fetch("/api/play/publish", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ projectId: p.projectId }),
            });
            const res = await r.json();
            if (res.ok) {
              const isLocal = location.hostname === "127.0.0.1" || location.hostname === "localhost";
              const scanUrl = isLocal && res.lanUrl ? res.lanUrl : `${location.origin}${res.playUrl}`;
              const qrSrc = `https://api.qrserver.com/v1/create-qr-code/?size=160x160&margin=6&data=${encodeURIComponent(scanUrl)}`;
              $("#p3PlayLinkBox").innerHTML = `
                <div style="display:flex;gap:12px;align-items:center;margin-top:8px;padding:10px;border-radius:10px;background:var(--card);border:1px solid var(--line)">
                  <img src="${qrSrc}" alt="手机扫码试玩" style="width:112px;height:112px;border-radius:8px;background:#fff;flex:none" />
                  <div style="min-width:0;font-size:13px;line-height:1.6">
                    <b>手机扫码即玩</b>${isLocal ? "（需同一 Wi-Fi）" : "（全网可扫）"}<br/>
                    <a href="${esc(res.playUrl)}" target="_blank" style="color:var(--accent);word-break:break-all">${esc(scanUrl)} ↗</a><br/>
                    <a href="/play" target="_blank" style="color:var(--muted)">打开试玩展厅 ↗</a>
                  </div>
                </div>`;
            } else {
              alert("发布失败：" + (res.error || "未知错误"));
            }
          } finally {
            btn.disabled = false; btn.textContent = "发布到 /play 试玩展厅";
          }
        };
      } else {
        const rendered = renderP3Markdown(content);
        state._p3CodeFiles = rendered.codeFiles;
        docEl.innerHTML = rendered.html;
        if (rendered.codeFiles.length) {
          barEl.hidden = false;
          barEl.innerHTML = `<span class="muted-sm" style="font-weight:600">已拆出 ${rendered.codeFiles.length} 个代码/配置文件：</span>` +
            rendered.codeFiles
              .map((cf, idx) => `<span class="p3-code-chip"><span>${esc(cf.fname)}</span><button type="button" data-dl-code="${idx}">下载</button></span>`)
              .join("");
        } else {
          barEl.hidden = true;
        }
      }
    }
  }

  // ==================== 第 4 页：Unity 打包与抖音上架 ====================
  function renderPage4() {
    const p = activeProject();
    $("#p4Empty").hidden = Boolean(p);
    $("#p4Content").hidden = !p;
    if (!p) return;
    $("#p4Title").textContent = p.name;

    const list = p.checklist || [];
    const doneCnt = list.filter((x) => x.done).length;
    const pct = list.length ? Math.round((doneCnt / list.length) * 100) : 0;
    $("#p4ProgressText").textContent = `已完成 ${doneCnt}/${list.length} (${pct}%)`;
    $("#p4ProgressBar").style.width = `${pct}%`;

    const groups = [...new Set(list.map((x) => x.group))];
    $("#p4Checklist").innerHTML = groups
      .map(
        (grp) => `<div class="chk-group">${esc(grp)}</div>` +
          list
            .filter((x) => x.group === grp)
            .map(
              (item) => `<label class="chk-row ${item.done ? "done" : ""}">
                <input type="checkbox" data-chk-id="${esc(item.id)}" ${item.done ? "checked" : ""} />
                <span>${esc(item.text)}</span>
              </label>`
            )
            .join("")
      )
      .join("");

    $("#p4LogList").innerHTML = (p.publishLogs || []).length
      ? p.publishLogs
          .map(
            (l, idx) => `<li>
              <div><b>${esc(l.ver)}</b> <span class="pill ${l.status === "已过审上线" ? "iaa" : l.status === "被驳回需修改" ? "s" : "a"}">${esc(l.status)}</span> <span class="muted-sm">${esc(l.date)}</span><div class="muted-sm" style="margin-top:3px">${esc(l.note || "")}</div></div>
              <button class="side-btn danger" style="flex:none;padding:3px 8px" data-del-plog="${idx}">删</button>
            </li>`
          )
          .join("")
      : `<li class="muted-sm">暂无提审记录</li>`;
  }

  // ==================== 第 5 页：买量投放与复盘 ====================
  function calcRoi() {
    const cpi = parseFloat($("#rCpi").value) || 0;
    const ecpm = parseFloat($("#rEcpm").value) || 0;
    const ipu = parseFloat($("#rIpu").value) || 0;
    const d1 = parseFloat($("#rD1").value) || 0;
    const d7 = parseFloat($("#rD7").value) || 0;

    const d1Arpu = (ecpm / 1000) * ipu;
    const d1Roi = cpi > 0 ? (d1Arpu / cpi) * 100 : 0;
    const avgRet = ((d1 + d7) / 2) / 100;
    const ltv7 = d1Arpu * (1 + 6 * avgRet);
    const roi7 = cpi > 0 ? (ltv7 / cpi) * 100 : 0;
    const maxCpi = ltv7 * 0.85;

    let vCls = "bad", vTxt = `❌ 亏损预警：7日预计 ROI ${roi7.toFixed(0)}%，建议将 CPI 压到 ¥${maxCpi.toFixed(2)} 以内或优化素材`;
    if (roi7 >= 115) { vCls = "good"; vTxt = `✅ 可放量模型：7日预计 ROI ${roi7.toFixed(0)}%，安全出价上限 ¥${maxCpi.toFixed(2)}`; }
    else if (roi7 >= 85) { vCls = "warn"; vTxt = `⚠️ 接近回本线：7日预计 ROI ${roi7.toFixed(0)}%，建议增加 1-2 个高转化激励点位`; }

    $("#roiResults").innerHTML = `
      <div class="roi-box"><b>¥${d1Arpu.toFixed(2)}</b><span>首日单用户广告回收 (ARPU)</span></div>
      <div class="roi-box"><b>${d1Roi.toFixed(0)}%</b><span>首日 ROI</span></div>
      <div class="roi-box"><b>¥${ltv7.toFixed(2)}</b><span>7日预估 LTV</span></div>
      <div class="roi-box"><b>${roi7.toFixed(0)}%</b><span>7日预估 ROI</span></div>
      <div class="roi-verdict ${vCls}">${vTxt}</div>`;
  }

  function renderPage5() {
    const p = activeProject();
    $("#p5Empty").hidden = Boolean(p);
    $("#p5Content").hidden = !p;
    if (!p) return;
    $("#p5Title").textContent = p.name;
    const ua = p.uaPlan || {};
    $("#rCpi").value = ua.cpi ?? 1.8;
    $("#rEcpm").value = ua.ecpm ?? 45;
    $("#rIpu").value = ua.ipu ?? 8;
    $("#rD1").value = ua.d1 ?? 35;
    $("#rD7").value = ua.d7 ?? 12;
    $("#p5Hook").value = ua.scriptHook || "";
    $("#p5Storyboard").value = ua.storyboard || "";
    $("#ulDate").value = new Date().toISOString().slice(0, 10);
    calcRoi();

    const logs = ua.logs || [];
    $("#p5LogTable").innerHTML = logs.length
      ? `<table class="ua-table">
          <thead><tr><th>日期</th><th>消耗</th><th>新增</th><th>实测CPI</th><th>首日回收</th><th>首日ROI</th><th>备注</th><th></th></tr></thead>
          <tbody>${logs
            .map((l, idx) => {
              const cpi = l.installs > 0 ? l.spend / l.installs : 0;
              const roi = l.spend > 0 ? (l.rev / l.spend) * 100 : 0;
              return `<tr>
                <td>${esc(l.date)}</td><td>¥${l.spend}</td><td>${l.installs}</td><td>¥${cpi.toFixed(2)}</td>
                <td>¥${l.rev}</td><td style="color:${roi >= 50 ? "var(--green)" : "var(--pink)"};font-weight:700">${roi.toFixed(0)}%</td>
                <td>${esc(l.note || "")}</td>
                <td><button class="side-btn danger" style="padding:2px 7px" data-del-ulog="${idx}">删</button></td>
              </tr>`;
            })
            .join("")}</tbody>
        </table>`
      : `<p class="muted-sm">暂无投放测绘记录，测试放量后可在此登记每日消耗与回收。</p>`;
  }

  // ==================== 数据加载 & CSV ====================
  async function loadRankings() {
    state.data = await DataSource.getRankings(state.type, state.period, state.snapshotDate);
    $("#mockBadge").hidden = !state.data.mock;
    $("#realBadge").hidden = !state.data.real;
    const sel = $("#snapshotSelect");
    const dates = state.data.availableDates || [];
    if (dates.length) {
      sel.hidden = false;
      sel.innerHTML = dates.map((d) => `<option value="${esc(d)}">真实快照 ${esc(d)}</option>`).join("") + `<option value="__mock__">示例数据</option>`;
      sel.value = state.data.real ? state.data.snapshotDate : "__mock__";
    } else {
      sel.hidden = true;
    }
    renderPage1();
  }

  function downloadTemplate() {
    const csv = "\uFEFF游戏名称,榜单类型,分类,厂商,变现模式,投放阶段,投放天数,在投素材,7日新增素材,热度值,吸量钩子\r\n抓大鹅,mini,休闲消除,游戏多,IAA,起量期,28,3600,1450,980000,第二关99%的人过不去\r\n向僵尸开炮,mini,射击塔防,37手游,混变,稳健期,186,5200,980,1100000,满屏尸潮一发清屏解压";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    a.download = "抖音小游戏选品_导入模板.csv";
    a.click();
  }

  function exportCsv() {
    const list = filteredGames();
    const header = ["排名", "游戏名称", "AI评级", "复刻周期", "玩法分类", "题材", "变现", "搬运机会", "AI立项点评", "厂商"];
    const cell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = list.map((g, i) => [i + 1, g.name, g.cloneGrade, g.cloneCycle, g.category, g.aiTheme || "", g.monetization, g.arbitrage || "", g.aiComment || g.hook || "", g.developer].map(cell).join(","));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\uFEFF" + [header.join(","), ...rows].join("\r\n")], { type: "text/csv;charset=utf-8;" }));
    a.download = `艾星选品_${state.type}_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
  }

  function parseCsvLine(line) {
    const out = []; let cur = "", inQ = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (inQ) { if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') inQ = false; else cur += ch; }
      else { if (ch === '"') inQ = true; else if (ch === ",") { out.push(cur.trim()); cur = ""; } else cur += ch; }
    }
    out.push(cur.trim());
    return out;
  }

  function handleImportCsv(file) {
    const reader = new FileReader();
    reader.onload = async () => {
      const lines = String(reader.result || "").replace(/^\uFEFF/, "").split(/\r?\n/).filter((l) => l.trim());
      if (lines.length < 2) return alert("CSV 至少需要表头和一行数据");
      const h = parseCsvLine(lines[0]);
      const col = (ns) => h.findIndex((x) => ns.some((n) => x.includes(n)));
      const idx = { name: col(["游戏", "名称"]), btype: col(["榜单"]), cat: col(["分类"]), dev: col(["厂商"]), mon: col(["变现"]), days: col(["天数"]), act: col(["素材"]), heat: col(["热度"]), hook: col(["钩子"]) };
      const num = (v, d = 0) => Number(String(v || "").replace(/[^\d.-]/g, "")) || d;
      const items = lines.slice(1).map((l, i) => {
        const c = parseCsvLine(l);
        const name = (idx.name >= 0 ? c[idx.name] : c[0]) || `游戏${i + 1}`;
        const rawT = idx.btype >= 0 ? String(c[idx.btype] || "").toLowerCase() : "";
        const type = rawT.includes("app") || rawT.includes("手游") ? "app" : "mini";
        return {
          id: `${type}_${name}`, type, name,
          category: idx.cat >= 0 && c[idx.cat] ? c[idx.cat] : "休闲消除",
          developer: idx.dev >= 0 && c[idx.dev] ? c[idx.dev] : "未知厂商",
          monetization: idx.mon >= 0 && c[idx.mon] ? c[idx.mon] : "IAA",
          launchDays: idx.days >= 0 ? num(c[idx.days], 20) : 20,
          activeCreatives: idx.act >= 0 ? num(c[idx.act], 600) : 600,
          heat: idx.heat >= 0 ? num(c[idx.heat], 600000) : 600000,
          hook: idx.hook >= 0 ? c[idx.hook] : "",
        };
      });
      const today = new Date().toISOString().slice(0, 10);
      await DataSource.importSnapshot(today, "mini", items);
      state.snapshotDate = today;
      await loadRankings();
    };
    reader.readAsText(file, "utf-8");
  }

  // ==================== 事件绑定 ====================
  $("#stepNav").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) gotoPage(b.dataset.page); });
  document.addEventListener("click", (e) => {
    const go = e.target.closest("[data-goto]");
    if (go) { gotoPage(go.dataset.goto); return; }
    const cloneBtn = e.target.closest("[data-clone-id]");
    if (cloneBtn) {
      e.stopPropagation();
      const g = (state.data?.list || []).find((x) => x.id === cloneBtn.dataset.cloneId);
      if (g) startCloneFromGame(g);
      return;
    }
    const detailRow = e.target.closest("[data-detail-id]");
    if (detailRow) openGameDetail(detailRow.dataset.detailId);
  });

  $("#projectSelect").addEventListener("change", (e) => {
    state.activeProjectId = e.target.value;
    localStorage.setItem("dy_active_proj", state.activeProjectId);
    fetch("/api/projects/active", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ projectId: state.activeProjectId }) }).catch(() => {});
    renderProjectSidebar();
    renderActiveStage();
  });

  let newProjMode = "original";
  function syncNewProjModalLabels() {
    const isOrig = newProjMode === "original";
    $("#newProjNameLabel").textContent = isOrig ? "原创游戏名称" : "要复刻的目标游戏名称";
    $("#newProjName").placeholder = isOrig ? "例如：猫咖大排档 / 深夜修车摊" : "例如：抓大鹅 / 羊了个羊";
    $("#newProjIdeaLabel").textContent = isOrig ? "一句话核心玩法 / 创意点子（选填）" : "复刻备注 / 核心卖点（选填）";
    $("#newProjModeSeg").querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.mode === newProjMode));
  }
  $("#newProjModeSeg").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    newProjMode = b.dataset.mode;
    syncNewProjModalLabels();
  });
  $("#btnNewManualProj").addEventListener("click", () => {
    newProjMode = "original";
    $("#newProjName").value = "";
    $("#newProjIdea").value = "";
    syncNewProjModalLabels();
    $("#newProjModal").hidden = false;
    setTimeout(() => $("#newProjName").focus(), 30);
  });
  $("#closeNewProjModal").addEventListener("click", () => ($("#newProjModal").hidden = true));
  $("#cancelNewProj").addEventListener("click", () => ($("#newProjModal").hidden = true));
  $("#newProjForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = $("#newProjName").value.trim();
    if (!name) return;
    const category = $("#newProjCat").value;
    const monetization = $("#newProjMon").value;
    const idea = $("#newProjIdea").value.trim();
    $("#newProjModal").hidden = true;
    if (newProjMode === "original") {
      const res = await DataSource.createProject({
        projectMode: "original",
        gameId: "orig_" + Date.now(),
        name,
        category,
        monetization,
        cloneCycle: "1-2周",
        cloneGrade: "原",
        hook: idea,
        gameplayNotes: idea ? `【原创设定】\n${idea}` : "【原创项目】待补充核心玩法与视觉设定",
        captureLinks: [],
      });
      if (res && res.project) {
        await refreshProjects(res.project.projectId);
        gotoPage(3);
      }
    } else {
      await startCloneFromGame({ id: "manual_" + Date.now(), name, category, monetization, cloneCycle: "1-2周", cloneGrade: "A", hook: idea });
    }
  });

  $("#btnDelProj").addEventListener("click", async () => {
    const p = activeProject();
    if (!p || !confirm(`确定删除项目「${p.name}」？`)) return;
    await DataSource.deleteProject(p.projectId);
    state.activeProjectId = "";
    await refreshProjects();
  });

  // 第1页筛选与操作
  $("#viewModeSeg").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.classList.contains("active")) return;
    $("#viewModeSeg").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
    state.viewMode = b.dataset.mode;
    renderPage1();
  });
  $("#dashView").addEventListener("click", (e) => {
    const catRow = e.target.closest("[data-dash-cat]");
    if (catRow) {
      state.category = catRow.dataset.dashCat;
      state.viewMode = "table";
      $("#viewModeSeg").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x.dataset.mode === "table"));
      renderPage1();
    }
  });

  $("#typeTabs").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.classList.contains("active")) return;
    $("#typeTabs").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
    state.type = b.dataset.type;
    state.category = "";
    loadRankings();
  });
  $("#periodSeg").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.classList.contains("active")) return;
    $("#periodSeg").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
    state.period = b.dataset.period;
    loadRankings();
  });
  $("#search").addEventListener("input", (e) => { state.keyword = e.target.value; renderPage1(); });
  $("#btnOnlyLight")?.addEventListener("click", () => {
    state.cloneCycle = state.cloneCycle === "1-2周" ? "" : "1-2周";
    $("#cloneCycle").value = state.cloneCycle;
    renderPage1();
  });
  document.addEventListener("click", (e) => {
    const m = $("#p1MoreMenu");
    if (m && m.open && !m.contains(e.target)) m.open = false;
  });
  $("#cloneCycle").addEventListener("change", (e) => { state.cloneCycle = e.target.value; renderPage1(); });
  $("#cloneGrade").addEventListener("change", (e) => { state.cloneGrade = e.target.value; renderPage1(); });
  $("#signalFilter").addEventListener("change", (e) => { state.signal = e.target.value; renderPage1(); });
  document.querySelectorAll(".kpi[data-signal]").forEach((k) =>
    k.addEventListener("click", () => {
      if (state.viewMode === "dashboard") {
        state.signal = k.dataset.signal;
        state.viewMode = "table";
        $("#viewModeSeg").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x.dataset.mode === "table"));
      } else {
        state.signal = state.signal === k.dataset.signal ? "" : k.dataset.signal;
      }
      $("#signalFilter").value = state.signal;
      renderPage1();
    })
  );
  $("#kpiTotalCard")?.addEventListener("click", () => {
    state.signal = "";
    state.category = "";
    $("#signalFilter").value = "";
    state.viewMode = "table";
    $("#viewModeSeg").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x.dataset.mode === "table"));
    renderPage1();
  });
  $("#sectorBoard").addEventListener("click", (e) => {
    const b = e.target.closest("[data-sector]");
    if (!b) return;
    state.category = state.category === b.dataset.sector ? "" : b.dataset.sector;
    renderPage1();
  });
  $("#monetization").addEventListener("change", (e) => { state.monetization = e.target.value; renderPage1(); });
  $("#sortBy").addEventListener("change", (e) => { state.sortBy = e.target.value; renderPage1(); });
  $("#snapshotSelect").addEventListener("change", (e) => {
    const v = e.target.value;
    if (v === "__mock__") { DataSource.setForceMock(true); state.snapshotDate = ""; }
    else { DataSource.setForceMock(false); state.snapshotDate = v; }
    loadRankings();
  });
  $("#refresh").addEventListener("click", loadRankings);
  $("#btnAiEval").addEventListener("click", async () => {
    const btn = $("#btnAiEval");
    const old = btn.textContent;
    btn.disabled = true;
    let totalDone = 0;
    try {
      for (let round = 0; round < 5; round++) {
        btn.textContent = totalDone ? `AI 评估中 (${totalDone})...` : "AI 评估中...";
        const res = await fetch("/api/ai/batch-eval", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ board: state.type, date: state.snapshotDate, batchSize: 15 }),
        }).then((r) => r.json());
        if (!res.ok) {
          alert("AI 评估失败：" + (res.error || "未知错误"));
          break;
        }
        totalDone += res.evaluated || 0;
        await loadRankings();
        if (!res.remaining || !res.evaluated) break;
      }
      btn.textContent = totalDone ? `已评估 ${totalDone} 款` : "本榜已全评";
      setTimeout(() => { btn.textContent = old; btn.disabled = false; }, 2200);
    } catch (e) {
      alert("AI 评估出错：" + e.message);
      btn.textContent = old;
      btn.disabled = false;
    }
  });

  $("#btnSyncLive").addEventListener("click", async () => {
    const btn = $("#btnSyncLive");
    const old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "同步中...";
    try {
      const st = await fetch("/api/status").then((r) => r.json()).catch(() => ({}));
      if (st.cloudRepo) {
        await fetch("/api/sync/cloud", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
      }
      const res = await DataSource.syncLiveCharts();
      state.snapshotDate = res.date || "";
      await loadRankings();
      btn.textContent = `已同步 ${res.total} 款`;
      setTimeout(() => { btn.textContent = old; btn.disabled = false; }, 1800);
    } catch (e) {
      alert("同步失败，请检查网络连接：" + e.message);
      btn.textContent = old;
      btn.disabled = false;
    }
  });
  $("#downloadTpl").addEventListener("click", downloadTemplate);
  $("#exportCsv").addEventListener("click", exportCsv);
  $("#importCsv").addEventListener("change", (e) => { if (e.target.files[0]) handleImportCsv(e.target.files[0]); e.target.value = ""; });

  // 录入新品弹窗
  $("#openAddGame").addEventListener("click", () => {
    $("#agDate").value = new Date().toISOString().slice(0, 10);
    if (PLATFORM_INFO[state.type]) $("#agType").value = state.type;
    $("#addGameModal").hidden = false;
  });
  $("#closeAddGame").addEventListener("click", () => ($("#addGameModal").hidden = true));
  $("#addGameForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btype = $("#agType").value, name = $("#agName").value.trim(), date = $("#agDate").value || new Date().toISOString().slice(0, 10);
    await DataSource.addGame({
      date, type: btype, id: `${btype}_${name}`, name,
      category: $("#agCat").value.trim() || "休闲消除", developer: $("#agDev").value.trim() || "未知",
      monetization: $("#agMon").value, stage: $("#agStage").value, launchDays: Number($("#agDays").value) || 15,
      activeCreatives: Number($("#agCreatives").value) || 500, heat: Number($("#agHeat").value) || 500000, hook: $("#agHook").value.trim(),
    });
    $("#addGameModal").hidden = true;
    $("#addGameForm").reset();
    state.snapshotDate = date;
    await loadRankings();
  });

  // 浏览器采集助手弹窗
  // 粘贴榜单文字智能解析（免F12）
  function parsePastedGames(rawText, boardType) {
    const text = String(rawText || "").trim();
    if (!text) return [];
    const seen = new Set();
    const names = [];
    const pushName = (n) => {
      const clean = String(n || "").replace(/^[0-9０-９]+[.\s、:：\-）)]+/, "").replace(/^Top\s*\d+[:：\s-]*/i, "").replace(/^[①②③④⑤⑥⑦⑧⑨⑩]+\s*/, "").trim();
      if (clean.length >= 2 && clean.length <= 28 && !seen.has(clean)) {
        seen.add(clean);
        names.push(clean);
      }
    };

    // 1. 优先识别《书名号》里的游戏名（如公众号/行业资讯文章）
    const bookMatches = [...text.matchAll(/《([^《》\n]{2,26})》/g)].map((m) => m[1].trim());
    if (bookMatches.length >= 2) {
      bookMatches.forEach(pushName);
    } else {
      // 2. 逐行解析（兼容 Excel 制表符、编号列表、纯每行一个）
      text.split(/\r?\n/).forEach((line) => {
        const s = line.trim();
        if (!s) return;
        const cols = s.split(/\t+/).map((x) => x.trim()).filter(Boolean);
        if (cols.length >= 2 && /^\d+$/.test(cols[0])) {
          pushName(cols[1]);
        } else if (cols.length >= 2) {
          pushName(cols[0]);
        } else {
          // 去掉末尾的“ - 分类”或“（厂商）”
          const main = s.split(/\s+[-—|\/]\s+/)[0].replace(/[（(][^）)]*[）)]$/, "").trim();
          pushName(main);
        }
      });
    }

    return names.slice(0, 60).map((name, i) => ({
      id: `${boardType}_${name}`,
      type: boardType,
      name,
      category: "游戏",
      developer: (PLATFORM_INFO[boardType] || {}).label || boardType,
      monetization: boardType === "steam" ? "买断制" : "IAA",
      stage: i < 10 ? "放量期" : "稳健期",
      launchDays: 30,
      heat: Math.max(10, 100 - i),
      plays: 0,
      activeCreatives: 0,
      newCreatives7d: 0,
      creativeGrowth: 0,
      hook: "粘贴导入真实榜单 · 点击去抖音/巨量查看素材",
      tags: [(PLATFORM_INFO[boardType] || {}).label || boardType, "粘贴入库"],
    }));
  }

  function updatePastePreview() {
    const items = parsePastedGames($("#pasteInput").value, $("#pastePlatform").value);
    const pv = $("#pastePreview");
    if (!items.length) {
      pv.hidden = true;
      return;
    }
    pv.hidden = false;
    pv.className = "ai-status";
    const previewNames = items.slice(0, 8).map((x, i) => `${i + 1}.${x.name}`).join("、");
    pv.textContent = `已自动识别 ${items.length} 款游戏：${previewNames}${items.length > 8 ? " …" : ""}`;
  }

  function openSyncModal() {
    if (PLATFORM_INFO[state.type]) $("#pastePlatform").value = state.type;
    $("#pasteDate").value = new Date().toISOString().slice(0, 10);
    $("#pasteInput").value = "";
    $("#pastePreview").hidden = true;
    $("#syncCopyHint").textContent = "";
    $("#syncModal").hidden = false;
    setTimeout(() => $("#pasteInput").focus(), 50);
  }
  $("#openSyncHelper").addEventListener("click", openSyncModal);
  if ($("#quickSyncBtn")) $("#quickSyncBtn").addEventListener("click", openSyncModal);
  $("#closeSync").addEventListener("click", () => ($("#syncModal").hidden = true));
  $("#pasteInput").addEventListener("input", updatePastePreview);
  $("#pastePlatform").addEventListener("change", updatePastePreview);
  $("#btnConfirmPaste").addEventListener("click", async () => {
    const btype = $("#pastePlatform").value;
    const date = $("#pasteDate").value || new Date().toISOString().slice(0, 10);
    const items = parsePastedGames($("#pasteInput").value, btype);
    if (!items.length) {
      $("#syncCopyHint").textContent = "请先粘贴包含游戏名的文字";
      return;
    }
    await DataSource.importSnapshot(date, btype, items);
    $("#syncModal").hidden = true;
    state.snapshotDate = date;
    state.type = btype;
    $("#typeTabs").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x.dataset.type === btype));
    await loadRankings();
  });

  async function triggerAutoCapture(pid) {
    const st = $("#p2AutoStatus");
    const btn = $("#p2AutoCapture");
    if (st) {
      st.className = "ai-status";
      st.textContent = "正在自动检索公开商店实机截图、玩法简介与玩家评价，请稍候...";
      st.hidden = false;
    }
    if (btn) { btn.disabled = true; btn.textContent = "自动抓取中..."; }
    try {
      const r = await fetch(`/api/projects/${encodeURIComponent(pid)}/auto-capture`, { method: "POST" });
      const res = await r.json();
      await refreshProjects(pid);
      if (st) {
        st.className = res.ok ? "ai-status ok" : "ai-status err";
        st.textContent = res.ok ? (res.message || "自动采集完成") : `抓取失败：${res.error || "未知错误"}`;
        st.hidden = false;
      }
    } catch (ex) {
      if (st) {
        st.className = "ai-status err";
        st.textContent = `抓取失败：${ex.message || ex}`;
        st.hidden = false;
      }
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = "一键抓实机素材"; }
    }
  }

  // 第2页交互
  $("#p2AutoCapture").addEventListener("click", () => {
    const p = activeProject();
    if (p) triggerAutoCapture(p.projectId);
  });

  $("#p2SaveBtn").addEventListener("click", async () => {
    const p = activeProject(); if (!p) return;
    const manualNotes = $("#p2Gameplay").value.trim();
    const manualAds = $("#p2AdPoints").value.trim();
    const fullNotes = [manualNotes, state._p2AutoNotes].filter(Boolean).join("\n\n");
    const fullAds = [manualAds, state._p2AutoAds].filter(Boolean).join("\n\n");
    const uaPlan = { ...(p.uaPlan || {}), adHook: $("#p2AdHook").value.trim() };
    await DataSource.updateProject(p.projectId, {
      stageIdx: Math.max(p.stageIdx, 2), reskinTheme: $("#p2Reskin").value,
      gameplayNotes: fullNotes, adPoints: fullAds, uaPlan,
    });
    await refreshProjects(p.projectId);
    $("#p2SaveHint").textContent = "已保存";
  });

  $("#p2GenHook").addEventListener("click", async () => {
    const p = activeProject(); if (!p) return;
    const btn = $("#p2GenHook");
    const old = btn.textContent;
    btn.disabled = true; btn.textContent = "AI 生成中...";
    try {
      const res = await DataSource.runAiAnalyze({
        provider: "llm",
        projectId: p.projectId,
        prompt: `请作为资深抖音小游戏买量优化师，针对《${p.name}》（${p.category}，换皮意向：${$("#p2Reskin").value || "待定"}），结合玩法：\n${p.gameplayNotes || ""}\n\n直接输出 3 套高点击率（CTR）的「前 5 秒买量开场钩子」（每套一行：开场画面冲突 + 字幕钩子 + 强迫症/反差爽点），简洁有力，不要废话。`,
      });
      if (res && res.ok) {
        $("#p2AdHook").value = res.text.trim();
        const uaPlan = { ...(p.uaPlan || {}), adHook: res.text.trim() };
        await DataSource.updateProject(p.projectId, { uaPlan });
        await refreshProjects(p.projectId);
        $("#p2SaveHint").textContent = "已生成并保存买量钩子";
      } else {
        alert("生成失败：" + (res?.error || "请检查 AI 配置"));
      }
    } finally {
      btn.disabled = false; btn.textContent = old;
    }
  });

  async function runCaptureGuides() {
    const p = activeProject();
    if (!p) return;
    const st = $("#p2AutoStatus");
    const btn = $("#p2CaptureGuides");
    const oldTxt = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "抓取拆解中..."; }
    if (st) { st.className = "ai-status"; st.textContent = `正在检索《${p.name}》全网真实玩法攻略与深度拆解，并提炼 4 段式流程蓝图...`; st.hidden = false; }
    try {
      const r = await fetch(`/api/projects/${encodeURIComponent(p.projectId)}/capture-guides`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
      });
      const res = await r.json();
      await refreshProjects(p.projectId);
      if (st) {
        st.className = res.ok ? "ai-status ok" : "ai-status err";
        st.textContent = res.ok ? (res.message || "抓取完成") : `失败：${res.error || "未知错误"}`;
      }
    } catch (ex) {
      if (st) { st.className = "ai-status err"; st.textContent = `抓取失败：${ex.message || ex}`; }
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = oldTxt || "抓全网玩法拆解"; }
    }
  }
  $("#p2CaptureGuides")?.addEventListener("click", runCaptureGuides);
  $("#p2ReCaptureGuides")?.addEventListener("click", runCaptureGuides);
  $("#p2ExportDossier")?.addEventListener("click", () => {
    const p = activeProject();
    if (!p) return;
    const ua = p.uaPlan || {};
    const parts = [
      `# 《${p.name}》爆款专属分析档案`,
      `- 品类：${p.category} | 变现：${p.monetization} | 模式：${p.projectMode === "original" ? "原创" : "复刻"}`,
      ua.webBreakdown ? `\n## 全网玩法与系统深度拆解\n\n${ua.webBreakdown}` : "",
      ua.flowBlueprint ? `\n## 实机视频流程蓝图\n\n${ua.flowBlueprint}` : "",
      p.gameplayNotes ? `\n## 制作人手感与采集笔记\n\n${p.gameplayNotes}` : "",
      p.adPoints ? `\n## 变现与广告卡点\n\n${p.adPoints}` : "",
      ua.adHook ? `\n## 买量前 5 秒吸量钩子\n\n${ua.adHook}` : "",
      (ua.webGuideSources || []).length
        ? `\n## 参考资料来源\n` + ua.webGuideSources.map((s) => `- [${s.title || s.url}](${s.url})`).join("\n")
        : "",
    ].filter(Boolean);
    const blob = new Blob([parts.join("\n\n")], { type: "text/markdown;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${p.name}_爆款专属分析档案.md`;
    a.click();
    URL.revokeObjectURL(a.href);
  });

  async function runCaptureVideoUrl(vidUrl) {
    const p = activeProject();
    if (!p || !vidUrl || !vidUrl.trim()) return;
    const st = $("#p2AutoStatus");
    if (st) { st.className = "ai-status"; st.textContent = `正在拉取视频《${vidUrl.trim()}》并抽取 12 张时间轴实机帧 + 提取解说字幕（约 15~40 秒）...`; st.hidden = false; }
    try {
      const r = await fetch(`/api/projects/${encodeURIComponent(p.projectId)}/capture-video-url`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: vidUrl.trim() }),
      });
      const res = await r.json();
      await refreshProjects(p.projectId);
      if (st) {
        st.className = res.ok ? "ai-status ok" : "ai-status err";
        st.textContent = res.ok ? (res.message || "抽帧完成") : `失败：${res.error || "未知错误"}`;
      }
    } catch (ex) {
      if (st) { st.className = "ai-status err"; st.textContent = `解析失败：${ex.message || ex}`; }
    }
  }
  $("#p2CaptureVidUrl")?.addEventListener("click", async () => {
    const u = prompt("粘贴 B站/YouTube 实机试玩或玩法解说链接（或直接填 BV 号）：");
    if (u && u.trim()) await runCaptureVideoUrl(u);
  });
  $("#p2ExtractCurVid")?.addEventListener("click", async (e) => {
    const u = e.currentTarget.dataset.vidUrl;
    if (u) await runCaptureVideoUrl(u);
  });

  $("#p2UploadVideo").addEventListener("change", async (e) => {
    const p = activeProject();
    const file = e.target.files && e.target.files[0];
    if (!p || !file) return;
    const st = $("#p2AutoStatus");
    if (st) { st.className = "ai-status"; st.textContent = `正在上传录屏《${file.name}》并按时间轴抽取 12 张实机关键帧...`; st.hidden = false; }
    try {
      const r = await fetch(`/api/projects/${encodeURIComponent(p.projectId)}/upload-video?filename=${encodeURIComponent(file.name)}`, {
        method: "POST", body: file,
      });
      const res = await r.json();
      await refreshProjects(p.projectId);
      if (st) {
        st.className = res.ok ? "ai-status ok" : "ai-status err";
        st.textContent = res.ok ? (res.message || "抽帧完成") : `失败：${res.error || "未知错误"}`;
      }
    } catch (ex) {
      if (st) { st.className = "ai-status err"; st.textContent = `上传失败：${ex.message || ex}`; }
    } finally {
      e.target.value = "";
    }
  });

  $("#p2Upload").addEventListener("change", async (e) => {
    const p = activeProject(); if (!p) return;
    for (const file of e.target.files) {
      const dataUrl = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(file); });
      await DataSource.uploadProjectFile(p.projectId, { filename: file.name, mime: file.type, dataUrl });
    }
    e.target.value = "";
    await refreshProjects(p.projectId);
  });

  $("#p2Gallery").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-del-file]");
    const p = activeProject();
    if (btn && p) {
      e.stopPropagation();
      await DataSource.deleteProjectFile(p.projectId, btn.dataset.delFile);
      await refreshProjects(p.projectId);
      return;
    }
    const shot = e.target.closest("[data-zoom]");
    if (shot) {
      const lb = document.createElement("div");
      lb.className = "p2-lightbox";
      lb.innerHTML = `<img src="${shot.dataset.zoom}" />`;
      lb.onclick = () => lb.remove();
      document.body.appendChild(lb);
    }
  });

  $("#p2VideoList").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-play-vid]");
    if (!btn) return;
    state._p2ActiveVid = btn.dataset.playVid;
    renderPage2();
  });

  $("#p2LinkForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const p = activeProject(); if (!p) return;
    const links = [{ title: $("#p2LinkTitle").value.trim(), url: $("#p2LinkUrl").value.trim() }, ...(p.captureLinks || [])];
    await DataSource.updateProject(p.projectId, { captureLinks: links });
    $("#p2LinkForm").reset();
    await refreshProjects(p.projectId);
  });

  $("#p2LinkList").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-del-link]"); const p = activeProject();
    if (!btn || !p) return;
    const links = (p.captureLinks || []).filter((_, i) => i !== Number(btn.dataset.delLink));
    await DataSource.updateProject(p.projectId, { captureLinks: links });
    await refreshProjects(p.projectId);
  });

  // 第3页 AI 拆解交互
  $("#aiModuleTabs").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    state.aiMod = b.dataset.mod;
    state.p3View = "preview";
    renderPage3();
  });

  $("#p3ToggleEdit")?.addEventListener("click", () => {
    state.p3View = state.p3View === "edit" ? "preview" : "edit";
    const m = $("#p3MoreMenu"); if (m) m.open = false;
    renderPage3();
  });

  function downloadTextFile(filename, text) {
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  $("#btnExportMd").addEventListener("click", () => {
    const p = activeProject(); if (!p) return;
    const text = (p.aiResult && p.aiResult[state.aiMod]) || $("#aiOutput").value || "";
    if (!text.trim()) { alert("当前还没有可导出的内容"); return; }
    const roleMap = { core: "策划案与数值", reskin: "美术资源清单", ads: "广告与变现方案", unity: "程序代码与架构" };
    downloadTextFile(`${p.name}_${roleMap[state.aiMod] || state.aiMod}.md`, text);
  });

  $("#p3PreviewWrap").addEventListener("click", async (e) => {
    const dl = e.target.closest("[data-dl-code]");
    if (dl) {
      const cf = (state._p3CodeFiles || [])[Number(dl.dataset.dlCode)];
      if (cf) downloadTextFile(cf.fname, cf.code);
      return;
    }
    const cp = e.target.closest("[data-copy-code]");
    if (cp) {
      const cf = (state._p3CodeFiles || [])[Number(cp.dataset.copyCode)];
      if (cf) {
        await navigator.clipboard.writeText(cf.code).catch(() => {});
        cp.textContent = "已复制";
        setTimeout(() => { cp.textContent = "复制代码"; }, 1200);
      }
    }
  });

  $("#btnCopyPrompt").addEventListener("click", async () => {
    const p = activeProject(); if (!p) return;
    const prompt = AI_MODS[state.aiMod].buildPrompt(p);
    await navigator.clipboard.writeText(prompt).catch(() => {});
    const st = $("#aiStatus");
    st.className = "ai-status";
    st.textContent = "✓ 已复制专业拆解 Prompt（含你的项目上下文），直接粘贴给 Gemini / DeepSeek / Claude 即可，得到结果后粘回下方保存。";
    st.hidden = false;
  });

  $("#btnRunAi").addEventListener("click", async () => {
    const p = activeProject(); if (!p) return;
    const st = $("#aiStatus");
    st.className = "ai-status";
    st.textContent = "🤖 正在调用 AI 模型拆解生成中，请稍候...";
    st.hidden = false;
    const res = await DataSource.runAiAnalyze({
      provider: "llm",
      projectId: p.projectId,
      prompt: AI_MODS[state.aiMod].buildPrompt(p),
    });
    if (res.ok) {
      $("#aiOutput").value = res.text;
      const aiResult = { ...(p.aiResult || {}), [state.aiMod]: res.text };
      await DataSource.updateProject(p.projectId, { stageIdx: Math.max(p.stageIdx, 3), aiResult });
      await refreshProjects(p.projectId);
      st.textContent = "✓ AI 拆解完成并已自动保存到本地数据库！";
    } else {
      st.className = "ai-status err";
      st.textContent = "⚠️ " + (res.error || "调用失败") + "（也可直接点「📋 零成本复制专业 Prompt」）";
    }
  });

  $("#btnSaveAi").addEventListener("click", async () => {
    const p = activeProject(); if (!p) return;
    const aiResult = { ...(p.aiResult || {}), [state.aiMod]: $("#aiOutput").value };
    await DataSource.updateProject(p.projectId, { stageIdx: Math.max(p.stageIdx, 3), aiResult });
    await refreshProjects(p.projectId);
    $("#p3SaveHint").textContent = "✓ 已保存拆解内容";
  });

  $("#btnCopyOut").addEventListener("click", async () => {
    await navigator.clipboard.writeText($("#aiOutput").value).catch(() => {});
    $("#p3SaveHint").textContent = "✓ 已复制产出内容";
  });

  // 系统设置弹窗（AI 模型 + 网站访问密码）
  async function openAiModal() {
    const [cfg, auth] = await Promise.all([
      DataSource.getAiSettings(),
      fetch("/api/auth/settings").then((r) => r.json()).catch(() => ({ username: "admin", hasPassword: false })),
    ]);
    $("#setLlmBase").value = cfg.llmBase || "https://ark.cn-beijing.volces.com/api/v3";
    $("#setLlmModel").value = cfg.llmModel || "deepseek-v4-1-flash-261017";
    $("#stLlm").textContent = cfg.hasLlmKey ? "已配置" : "未配置";
    $("#setLlmKey").value = "";
    $("#setAuthUser").value = auth.username || "admin";
    $("#setAuthPass").value = "";
    $("#stAuth").textContent = auth.hasPassword ? "已开启" : "未开启";
    $("#aiCfgHint").textContent = "";
    $("#aiModal").hidden = false;
  }
  $("#openAiSettings").addEventListener("click", openAiModal);
  $("#openAiSettings2")?.addEventListener("click", openAiModal);
  $("#closeAiModal").addEventListener("click", () => ($("#aiModal").hidden = true));
  $("#btnSystemUpgrade").addEventListener("click", async () => {
    const btn = $("#btnSystemUpgrade");
    btn.disabled = true;
    btn.textContent = "正在拉取新版...";
    try {
      const res = await fetch("/api/system/upgrade", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).then((r) => r.json());
      if (!res.ok) {
        alert("更新失败：" + (res.error || "未知错误"));
      } else if (!res.updated) {
        $("#aiCfgHint").textContent = "当前已经是最新版本";
      } else {
        $("#aiCfgHint").textContent = "已拉取新版，服务重启中，4 秒后自动刷新...";
        setTimeout(() => location.reload(), 4500);
        return;
      }
    } catch (e) {
      alert("更新出错：" + e.message);
    }
    btn.disabled = false;
    btn.textContent = "检查并更新系统";
  });
  $("#aiSettingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await DataSource.saveAiSettings({
      llmBase: $("#setLlmBase").value.trim(),
      llmKey: $("#setLlmKey").value.trim(),
      llmModel: $("#setLlmModel").value.trim(),
    });
    const newPass = $("#setAuthPass").value.trim();
    const newUser = $("#setAuthUser").value.trim();
    if (newPass || newUser) {
      await fetch("/api/auth/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: newUser, password: newPass }),
      });
    }
    $("#aiCfgHint").textContent = newPass ? "已保存（新密码立即生效，下次访问需用新密码）" : "设置已保存";
    setTimeout(() => ($("#aiModal").hidden = true), 900);
  });

  // 第4页 Checklist & 提审日志
  $("#p4Checklist").addEventListener("change", async (e) => {
    const cb = e.target.closest("[data-chk-id]"); const p = activeProject();
    if (!cb || !p) return;
    const checklist = (p.checklist || []).map((x) => (x.id === cb.dataset.chkId ? { ...x, done: cb.checked } : x));
    await DataSource.updateProject(p.projectId, { stageIdx: Math.max(p.stageIdx, 4), checklist });
    await refreshProjects(p.projectId);
  });

  $("#p4LogForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const p = activeProject(); if (!p) return;
    const logs = [{ ver: $("#plVer").value.trim(), status: $("#plStatus").value, note: $("#plNote").value.trim(), date: new Date().toISOString().slice(0, 10) }, ...(p.publishLogs || [])];
    await DataSource.updateProject(p.projectId, { stageIdx: Math.max(p.stageIdx, 4), publishLogs: logs });
    $("#p4LogForm").reset();
    await refreshProjects(p.projectId);
  });

  $("#p4LogList").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-del-plog]"); const p = activeProject();
    if (!btn || !p) return;
    const logs = (p.publishLogs || []).filter((_, i) => i !== Number(btn.dataset.delPlog));
    await DataSource.updateProject(p.projectId, { publishLogs: logs });
    await refreshProjects(p.projectId);
  });

  // 第5页 ROI 与投放记录
  $("#roiInputs").addEventListener("input", calcRoi);

  async function saveUaPlan(extraLogs = null) {
    const p = activeProject(); if (!p) return;
    const uaPlan = {
      cpi: parseFloat($("#rCpi").value) || 0,
      ecpm: parseFloat($("#rEcpm").value) || 0,
      ipu: parseFloat($("#rIpu").value) || 0,
      d1: parseFloat($("#rD1").value) || 0,
      d7: parseFloat($("#rD7").value) || 0,
      scriptHook: $("#p5Hook").value,
      storyboard: $("#p5Storyboard").value,
      logs: extraLogs !== null ? extraLogs : (p.uaPlan?.logs || []),
    };
    await DataSource.updateProject(p.projectId, { stageIdx: 5, uaPlan });
    await refreshProjects(p.projectId);
  }

  $("#p5SaveBtn").addEventListener("click", () => saveUaPlan());
  $("#p5LogForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const p = activeProject(); if (!p) return;
    const logs = [
      { date: $("#ulDate").value, spend: Number($("#ulSpend").value) || 0, installs: Number($("#ulInstalls").value) || 0, rev: Number($("#ulRev").value) || 0, note: $("#ulNote").value.trim() },
      ...(p.uaPlan?.logs || []),
    ];
    $("#p5LogForm").reset();
    await saveUaPlan(logs);
  });
  $("#p5LogTable").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-del-ulog]"); const p = activeProject();
    if (!btn || !p) return;
    await saveUaPlan((p.uaPlan?.logs || []).filter((_, i) => i !== Number(btn.dataset.delUlog)));
  });

  $("#btnGenScript").addEventListener("click", async () => {
    const p = activeProject(); if (!p) return;
    const prompt = `为抖音小游戏《${p.name}》（换皮题材：${p.reskinTheme || p.category}）写一段15秒买量信息流视频分镜脚本。\n核心钩子：${$("#p5Hook").value || p.gameplayNotes}\n要求按 0-3s（黄金抓停）/ 3-10s（玩法爽感）/ 10-15s（失败反转+强CTA）分段输出画面与配音文案。`;
    const res = await DataSource.runAiAnalyze({ provider: "llm", projectId: p.projectId, prompt });
    if (res.ok) {
      $("#p5Storyboard").value = res.text;
      await saveUaPlan();
    } else {
      await navigator.clipboard.writeText(prompt).catch(() => {});
      alert((res.error || "未配置 AI Key") + "\n\n已自动把分镜 Prompt 复制到剪贴板，可直接贴给 AI 生成！");
    }
  });

  // 通用弹窗关闭
  $("#closeModal").addEventListener("click", () => ($("#modal").hidden = true));
  ["modal", "addGameModal", "syncModal", "aiModal"].forEach((id) => {
    $("#" + id).addEventListener("click", (e) => { if (e.target.id === id) $("#" + id).hidden = true; });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") ["modal", "addGameModal", "syncModal", "aiModal"].forEach((id) => ($("#" + id).hidden = true));
  });

  // 主题切换（默认清爽浅色）
  function applyTheme(t) {
    document.documentElement.dataset.theme = t;
    localStorage.setItem("dy_theme", t);
    $("#toggleTheme").textContent = t === "dark" ? "切换浅色" : "切换深色";
  }
  $("#toggleTheme").addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });

  // 启动初始化
  (async function init() {
    applyTheme(localStorage.getItem("dy_theme") || "light");
    await Promise.all([loadRankings(), refreshProjects()]);
    // 打开网页就自动同步：先补云端历史，今天还没数据再拉一次实时榜
    try {
      const st = await fetch("/api/status").then((r) => r.json());
      let changed = false;
      if (st.cloudRepo) {
        const cr = await fetch("/api/sync/cloud", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).then((r) => r.json());
        if (cr.ok && cr.imported && cr.imported.length) changed = true;
      }
      const today = new Date(Date.now() + 8 * 3600 * 1000).toISOString().slice(0, 10);
      if (!(st.dates || []).includes(today)) {
        await DataSource.syncLiveCharts();
        changed = true;
      }
      if (changed) {
        state.snapshotDate = "";
        await loadRankings();
      }
    } catch (e) {
      console.warn("自动同步失败", e);
    }
  })();
})();
