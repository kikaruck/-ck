(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const douyinUrl = (n) => `https://www.douyin.com/search/${encodeURIComponent(n)}`;
  const ccUrl = (n) => `https://cc.oceanengine.com/inspiration/creative-radar/video?keyword=${encodeURIComponent(n)}`;

  const api = async (url, opts = {}) => {
    const r = await fetch(url, { headers: { "Content-Type": "application/json", ...(opts.headers || {}) }, ...opts });
    return r.json();
  };

  const state = {
    tab: "rank",
    viewMode: "dashboard",
    board: "douyin",
    sig: "",
    cat: "",
    kw: "",
    data: null,
    projects: [],
  };

  // ---------- 主题 ----------
  function applyTheme(t) {
    document.documentElement.dataset.theme = t;
    localStorage.setItem("dy_theme", t);
    $("#mThemeHint").textContent = t === "dark" ? "当前：深灰" : "当前：浅色";
  }

  // ---------- 底部抽屉 ----------
  function openSheet(html) {
    $("#mSheetBody").innerHTML = html;
    $("#mSheetMask").hidden = false;
  }
  function closeSheet() { $("#mSheetMask").hidden = true; }
  $("#mSheetClose").onclick = closeSheet;
  $("#mSheetMask").onclick = (e) => { if (e.target.id === "mSheetMask") closeSheet(); };

  // ---------- 底部 Tab 切换 ----------
  function switchTab(t) {
    state.tab = t;
    document.querySelectorAll("#mTabbar button").forEach((b) => b.classList.toggle("active", b.dataset.tab === t));
    document.querySelectorAll(".m-view").forEach((v) => v.classList.toggle("active", v.id === `tab-${t}`));
    window.scrollTo(0, 0);
    if (t === "proj") loadProjects();
    if (t === "roi") calcRoi();
    if (t === "set") loadSettings();
  }
  $("#mTabbar").onclick = (e) => { const b = e.target.closest("button"); if (b) switchTab(b.dataset.tab); };

  // ---------- Tab 1: 选品 ----------
  function matchSig(g) {
    if (!state.sig) return true;
    if (state.sig === "light") return g.cloneCycle === "1-2周";
    if (state.sig === "arbitrage") return Boolean(g.arbitrage);
    if (state.sig === "money") return g.monetSignal && g.monetSignal.label === "量收双优";
    if (state.sig === "new") return g.isNewEntry || g.isNewProduct;
    if (state.sig === "cross") return (g.cross || []).filter((c) => c.board !== "appstore_grossing").length > 0;
    return true;
  }

  function renderMobileDash() {
    const box = $("#mDashView");
    const all = state.data?.list || [];
    const opps = state.data?.opportunities || [];
    if (!all.length) {
      box.innerHTML = `<div class="m-empty">本平台暂无数据，点右上角「同步」或切其他平台</div>`;
      return;
    }

    const oppHtml = opps.length
      ? `<div class="m-dcard">
          <h3>今日重点机会 <span>点开看拆解</span></h3>
          <div style="display:flex;flex-direction:column;gap:8px">${opps
            .map((o) => {
              const ic = o.iconUrl
                ? `<div class="m-ic-box" style="width:42px;height:42px"><img src="${esc(o.iconUrl)}" /></div>`
                : `<div class="m-ic-box" style="width:42px;height:42px">${esc(o.name[0] || "游")}</div>`;
              return `<button class="m-opp-item" data-gid="${esc(o.gameId)}">
                ${ic}
                <div class="m-opp-body">
                  <div class="m-opp-top"><span class="m-opp-name">${esc(o.name)}</span><span class="m-chip hi">${esc(o.tag)}</span></div>
                  <div class="m-opp-sub">${esc(o.reason)}</div>
                </div>
                <span class="m-arrow">›</span>
              </button>`;
            })
            .join("")}</div>
        </div>`
      : "";

    // 1. 复刻可行性环形图
    const gCnt = { S: 0, A: 0, B: 0, C: 0 };
    all.forEach((g) => { const k = (g.cloneGrade || "B").toUpperCase(); gCnt[k] = (gCnt[k] || 0) + 1; });
    const segs = [
      { label: "S级 轻度", val: gCnt.S, color: "#3b82f6" },
      { label: "A级 中度", val: gCnt.A, color: "#22c55e" },
      { label: "B级 观望", val: gCnt.B, color: "#f59e0b" },
      { label: "C级 重度", val: gCnt.C, color: "#64748b" },
    ];
    const r = 46, circ = 2 * Math.PI * r;
    let acc = 0;
    const arcs = segs.filter((s) => s.val > 0).map((s) => {
      const len = (s.val / all.length) * circ;
      const el = `<circle cx="62" cy="62" r="${r}" fill="none" stroke="${s.color}" stroke-width="15" stroke-dasharray="${len.toFixed(1)} ${circ.toFixed(1)}" stroke-dashoffset="${(-acc).toFixed(1)}" transform="rotate(-90 62 62)"/>`;
      acc += len;
      return el;
    }).join("");
    const doablePct = Math.round(((gCnt.S + gCnt.A) / all.length) * 100);
    const legendHtml = segs.map((s) => `<div class="m-dl-row"><span class="m-dl-left"><i class="m-dl-dot" style="background:${s.color}"></i>${s.label}</span><b>${s.val}款</b></div>`).join("");

    // 2. 赛道分布 Top 6
    const catMap = {};
    all.forEach((g) => { const k = g.category || "未归类"; catMap[k] = (catMap[k] || 0) + 1; });
    const cats = Object.entries(catMap).sort((a, b) => b[1] - a[1]).slice(0, 6);
    const maxCat = cats[0]?.[1] || 1;
    const catHtml = cats.map(([name, cnt]) => {
      const w = Math.max(8, Math.round((cnt / maxCat) * 100));
      return `<div class="m-hbar" data-mcat="${esc(name)}" style="cursor:pointer"><span class="m-hbar-name">${esc(name)}</span><div class="m-hbar-track"><div class="m-hbar-fill" style="width:${w}%"></div></div><span class="m-hbar-val">${cnt} (${Math.round((cnt / all.length) * 100)}%)</span></div>`;
    }).join("");

    // 3. 变现结构
    const monMap = {};
    all.forEach((g) => {
      const k = (g.monetSignal && g.monetSignal.label && g.monetSignal.label !== "—") ? g.monetSignal.label : (g.monetization || "其他");
      monMap[k] = (monMap[k] || 0) + 1;
    });
    const mons = Object.entries(monMap).sort((a, b) => b[1] - a[1]).slice(0, 5);
    const maxMon = mons[0]?.[1] || 1;
    const monHtml = mons.map(([name, cnt], idx) => {
      const w = Math.max(8, Math.round((cnt / maxMon) * 100));
      const cls = idx === 0 ? "ok" : idx === 1 ? "" : idx === 2 ? "warn" : "muted";
      return `<div class="m-hbar"><span class="m-hbar-name">${esc(name)}</span><div class="m-hbar-track"><div class="m-hbar-fill ${cls}" style="width:${w}%"></div></div><span class="m-hbar-val">${cnt}款</span></div>`;
    }).join("");

    // 4. 高潜力搬运/跨端 Top 5
    const topCross = [...all].filter((g) => g.cloneGrade !== "C")
      .sort((a, b) => ((b.arbitrage ? 2 : 0) + (b.cross || []).length) - ((a.arbitrage ? 2 : 0) + (a.cross || []).length) || a.rank - b.rank)
      .slice(0, 5);
    const crossHtml = topCross.map((g) => {
      const ic = g.iconUrl
        ? `<div class="m-ic-box" style="width:40px;height:40px"><img src="${esc(g.iconUrl)}" /></div>`
        : `<div class="m-ic-box" style="width:40px;height:40px">${esc(g.name[0] || "游")}</div>`;
      const badge = g.arbitrage ? `<span class="m-chip hi">${esc(g.arbitrage)}</span>` : `<span class="m-chip">跨${(g.cross || []).length}端</span>`;
      return `<div class="m-item" style="padding:9px 10px" data-gid="${esc(g.id)}">${ic}<div class="m-item-body"><div class="m-item-top"><span class="m-item-name">#${g.rank} ${esc(g.name)}</span>${badge}</div><div class="m-desc">${esc(g.category)} · ${esc(g.cloneGrade)}级 (${esc(g.cloneCycle)})</div></div></div>`;
    }).join("");

    box.innerHTML = `
      ${oppHtml}
      <div class="m-dcard">
        <h3>Unity 复刻可行性 <span>共 ${all.length} 款</span></h3>
        <div class="m-donut-wrap">
          <svg class="m-donut-svg" viewBox="0 0 124 124">
            <circle cx="62" cy="62" r="${r}" fill="none" stroke="var(--card2)" stroke-width="15"/>
            ${arcs}
            <text x="62" y="59" text-anchor="middle" font-size="19" font-weight="700" fill="var(--text)">${doablePct}%</text>
            <text x="62" y="76" text-anchor="middle" font-size="10" fill="var(--muted)">S/A可复刻</text>
          </svg>
          <div class="m-dlegend">${legendHtml}</div>
        </div>
      </div>
      <div class="m-dcard">
        <h3>玩法赛道分布 <span>点赛道看列表</span></h3>
        ${catHtml}
      </div>
      <div class="m-dcard">
        <h3>变现结构分布</h3>
        ${monHtml}
      </div>
      <div class="m-dcard">
        <h3>高潜力搬运 / 跨端 Top 5</h3>
        <div style="display:flex;flex-direction:column;gap:8px">${crossHtml}</div>
      </div>`;
  }

  function renderRank() {
    $("#mSnapTag").textContent = state.data?.snapshotDate ? state.data.snapshotDate.slice(5) : "";
    const isDash = state.viewMode === "dashboard";
    $("#mDashView").hidden = !isDash;
    $("#mTableView").hidden = isDash;
    $("#mTableControls").hidden = isDash;
    if (isDash) {
      renderMobileDash();
      return;
    }

    const all = state.data?.list || [];
    const kw = state.kw.trim().toLowerCase();
    const list = all.filter((g) => {
      if (state.cat && g.category !== state.cat) return false;
      if (!matchSig(g)) return false;
      if (!kw) return true;
      return [g.name, g.category, g.aiTheme, g.aiComment, g.developer].join(" ").toLowerCase().includes(kw);
    });

    $("#mRankStats").innerHTML = `<span>${state.cat ? `赛道：${esc(state.cat)} · ` : ""}共 ${list.length} / ${all.length} 款</span><span>${state.cat ? `<a href="javascript:void(0)" id="mClearCat" style="color:var(--accent)">清除赛道</a>` : (state.data?.historyDays ? `已积累 ${state.data.historyDays} 天` : "")}</span>`;
    if ($("#mClearCat")) $("#mClearCat").onclick = () => { state.cat = ""; renderRank(); };

    const box = $("#mRankList");
    const emp = $("#mRankEmpty");
    if (!list.length) {
      box.innerHTML = "";
      emp.hidden = false;
      emp.textContent = all.length ? "当前筛选下没有匹配的游戏" : "本平台暂无数据，点右上角「同步」或切其他平台";
      return;
    }
    emp.hidden = true;
    box.innerHTML = list
      .map((g) => {
        const gCls = (g.cloneGrade || "B").toLowerCase();
        const icon = g.iconUrl
          ? `<div class="m-ic-box ${g.type === "steam" ? "wide" : ""}"><img src="${esc(g.iconUrl)}" loading="lazy" /></div>`
          : `<div class="m-ic-box">${esc(g.name[0] || "游")}</div>`;
        const chips = [];
        if (g.arbitrage) chips.push(`<span class="m-chip hi">${esc(g.arbitrage)}</span>`);
        if (g.monetSignal?.label && g.monetSignal.label !== "—") {
          chips.push(`<span class="m-chip ${g.monetSignal.level === "high" ? "ok" : ""}">${esc(g.monetSignal.label)}</span>`);
        }
        (g.cross || []).filter((c) => c.board !== "appstore_grossing").slice(0, 2).forEach((c) => {
          chips.push(`<span class="m-chip">${esc(c.label)}#${c.rank}</span>`);
        });
        if (g.isNewProduct && g.newReason) chips.push(`<span class="m-chip hi">${esc(g.newReason)}</span>`);
        const line2 = g.aiComment
          ? `${g.category}${g.aiTheme ? "·" + g.aiTheme : ""} · ${g.aiComment}`
          : `${g.category} · ${g.developer}`;
        return `<article class="m-item" data-gid="${esc(g.id)}">
          <span class="m-rk ${g.rank <= 3 ? "top" : ""}">${g.rank}</span>
          ${icon}
          <div class="m-item-body">
            <div class="m-item-top">
              <span class="m-item-name">${esc(g.name)}</span>
              <span class="m-grade ${gCls}">${g.aiEvaluated ? "AI·" : ""}${esc(g.cloneGrade || "B")} · ${esc(g.cloneCycle || "待评")}</span>
            </div>
            <div class="m-desc">${esc(line2)}</div>
            <div class="m-chips">${chips.join("")}</div>
          </div>
        </article>`;
      })
      .join("");
  }

  async function loadRank() {
    state.data = await api(`/api/rankings?type=${encodeURIComponent(state.board)}&compare=1`);
    renderRank();
  }

  function openGameSheet(gid) {
    const g = (state.data?.list || []).find((x) => x.id === gid);
    if (!g) return;
    const icon = g.iconUrl
      ? `<div class="m-ic-box ${g.type === "steam" ? "wide" : ""}"><img src="${esc(g.iconUrl)}" /></div>`
      : `<div class="m-ic-box">${esc(g.name[0] || "游")}</div>`;
    const aiHtml = g.aiEvaluated
      ? `<div class="m-ai-box"><b>AI 立项评估：${esc(g.cloneGrade)}级 · ${esc(g.cloneCycle)} · ${esc(g.category)}${g.aiTheme ? " · " + esc(g.aiTheme) : ""}</b><div>${esc(g.aiComment || "")}</div></div>`
      : "";
    openSheet(`
      <div style="display:flex;gap:12px;align-items:center">${icon}
        <div style="min-width:0">
          <div style="font-size:17px;font-weight:700">${esc(g.name)}</div>
          <div style="font-size:13px;color:var(--muted);margin-top:2px">${esc(g.developer)} · 排名 #${g.rank} · 在榜 ${g.daysOnChart || 1} 天</div>
        </div>
      </div>
      ${aiHtml}
      <div id="mHistBox" style="background:var(--card2);border-radius:10px;padding:10px 12px;font-size:13px;color:var(--muted)">加载历史排名...</div>
      <div style="font-size:14px;color:var(--muted);line-height:1.6">${esc(g.summary || g.hook || g.desc || "暂无简介")}</div>
      <div class="m-btn-row">
        <a class="m-sub-btn" href="${douyinUrl(g.name)}" target="_blank" rel="noopener">抖音视频</a>
        <a class="m-sub-btn" href="${ccUrl(g.name)}" target="_blank" rel="noopener">巨量创意</a>
        ${g.storeUrl ? `<a class="m-sub-btn" href="${esc(g.storeUrl)}" target="_blank" rel="noopener">商店页</a>` : ""}
      </div>
      <button id="msCloneBtn" class="m-primary-btn">发起复刻项目</button>
    `);
    api(`/api/game/history?board=${encodeURIComponent(g.type || state.board)}&gameId=${encodeURIComponent(g.id)}&days=30`).then((h) => {
      const box = $("#mHistBox");
      if (!box) return;
      const pts = h.points || [];
      if (!pts.length) { box.textContent = "暂无历史排名记录"; return; }
      const pills = pts.slice(-7).map((p) => `<span class="m-chip">${esc(p.date.slice(5))} #${p.rank}</span>`).join("");
      box.innerHTML = `<div style="display:flex;justify-content:space-between;margin-bottom:6px"><b style="color:var(--text)">近 30 天排名</b><span>在榜 ${h.daysOnChart} 天 · 最高 #${h.bestRank}</span></div><div class="m-chips">${pills}</div>`;
    }).catch(() => {});
    $("#msCloneBtn").onclick = async () => {
      await api("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          gameId: g.id, name: g.name, category: g.category, monetization: g.monetization,
          cloneCycle: g.cloneCycle || "1-2周", cloneGrade: g.cloneGrade || "A",
          hook: g.aiComment || g.hook || "",
        }),
      });
      closeSheet();
      switchTab("proj");
    };
  }

  $("#mViewSeg").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    document.querySelectorAll("#mViewSeg button").forEach((x) => x.classList.toggle("active", x === b));
    state.viewMode = b.dataset.mode;
    renderRank();
  };
  $("#mDashView").onclick = (e) => {
    const catRow = e.target.closest("[data-mcat]");
    if (catRow) {
      state.cat = catRow.dataset.mcat;
      state.viewMode = "table";
      document.querySelectorAll("#mViewSeg button").forEach((x) => x.classList.toggle("active", x.dataset.mode === "table"));
      renderRank();
      window.scrollTo(0, 0);
      return;
    }
    const gEl = e.target.closest("[data-gid]");
    if (gEl) openGameSheet(gEl.dataset.gid);
  };
  $("#mPlatforms").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    document.querySelectorAll("#mPlatforms button").forEach((x) => x.classList.toggle("active", x === b));
    state.board = b.dataset.type;
    state.cat = "";
    loadRank();
  };
  $("#mSignals").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    document.querySelectorAll("#mSignals button").forEach((x) => x.classList.toggle("active", x === b));
    state.sig = b.dataset.sig;
    renderRank();
  };
  $("#mSearch").oninput = (e) => { state.kw = e.target.value; renderRank(); };
  $("#mRankList").onclick = (e) => { const it = e.target.closest("[data-gid]"); if (it) openGameSheet(it.dataset.gid); };

  // ---------- Tab 2: 项目 ----------
  async function loadProjects() {
    const res = await api("/api/projects");
    state.projects = res.projects || [];
    const box = $("#mProjList");
    const emp = $("#mProjEmpty");
    emp.hidden = state.projects.length > 0;
    box.innerHTML = state.projects
      .map((p) => {
        const chks = p.checklist || [];
        const done = chks.filter((x) => x.done).length;
        return `<article class="m-item" data-pid="${esc(p.projectId)}">
          <div class="m-ic-box">${esc(p.name[0] || "项")}</div>
          <div class="m-item-body">
            <div class="m-item-top">
              <span class="m-item-name">${esc(p.name)}</span>
              <span class="m-grade a">${esc(p.cloneCycle)}</span>
            </div>
            <div class="m-desc">${esc(p.reskinTheme || p.gameplayNotes || "点击补充玩法笔记或上传试玩截图")}</div>
            <div class="m-chips">
              <span class="m-chip">${esc(p.category)}</span>
              <span class="m-chip">截图 ${(p.files || []).length} 张</span>
              <span class="m-chip ok">上架清单 ${done}/${chks.length}</span>
            </div>
          </div>
        </article>`;
      })
      .join("");
  }

  function openProjectSheet(pid) {
    const p = state.projects.find((x) => x.projectId === pid);
    if (!p) return;
    const chks = p.checklist || [];
    const gal = (p.files || []).map((f) => `<a href="/${esc(f.rel_path)}" target="_blank"><img src="/${esc(f.rel_path)}" /></a>`).join("");
    openSheet(`
      <div style="font-size:18px;font-weight:700">${esc(p.name)} <span class="m-tag">${esc(p.cloneCycle)}</span></div>
      <div class="m-form-1">
        <label><span>换皮题材方向</span><input id="mpReskin" value="${esc(p.reskinTheme || "")}" placeholder="例如：国风捉妖 / 萌宠收纳" /></label>
        <label><span>核心玩法与灵感笔记</span><textarea id="mpNotes" rows="3" placeholder="随手记试玩感受与广告点">${esc(p.gameplayNotes || "")}</textarea></label>
        <div class="m-btn-row">
          <button id="mpAuto" class="m-sub-btn">自动抓实机图</button>
          <label class="m-sub-btn" style="cursor:pointer">+ 传截图<input id="mpUp" type="file" accept="image/*" multiple hidden /></label>
          <button id="mpSave" class="m-primary-btn" style="flex:1">保存</button>
        </div>
        <div id="mpMsg" class="m-msg"></div>
      </div>
      ${gal ? `<div class="m-gal">${gal}</div>` : ""}
      <div style="font-size:14px;font-weight:700;margin-top:4px">Unity 上架清单</div>
      <div id="mpChks">${chks.map((c) => `<label class="m-chk ${c.done ? "done" : ""}"><input type="checkbox" data-cid="${esc(c.id)}" ${c.done ? "checked" : ""} /><span>${esc(c.text)}</span></label>`).join("")}</div>
    `);
    $("#mpAuto").onclick = async () => {
      $("#mpAuto").disabled = true;
      $("#mpMsg").textContent = "正在自动抓取公开实机截图与评价...";
      try {
        const res = await api(`/api/projects/${encodeURIComponent(p.projectId)}/auto-capture`, { method: "POST" });
        await loadProjects();
        openProjectSheet(p.projectId);
        $("#mpMsg").textContent = res.message || "已抓取完成";
      } catch (ex) {
        $("#mpMsg").textContent = "抓取失败：" + ex.message;
        $("#mpAuto").disabled = false;
      }
    };
    $("#mpSave").onclick = async () => {
      await api(`/api/projects/${encodeURIComponent(p.projectId)}`, {
        method: "PUT",
        body: JSON.stringify({ reskinTheme: $("#mpReskin").value, gameplayNotes: $("#mpNotes").value }),
      });
      $("#mpMsg").textContent = "已保存";
      loadProjects();
    };
    $("#mpUp").onchange = async (e) => {
      for (const file of e.target.files) {
        const dataUrl = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(file); });
        await api(`/api/projects/${encodeURIComponent(p.projectId)}/upload`, {
          method: "POST", body: JSON.stringify({ filename: file.name, mime: file.type, dataUrl }),
        });
      }
      await loadProjects();
      openProjectSheet(p.projectId);
    };
    $("#mpChks").onchange = async (e) => {
      const cb = e.target.closest("[data-cid]");
      if (!cb) return;
      const next = chks.map((x) => (x.id === cb.dataset.cid ? { ...x, done: cb.checked } : x));
      await api(`/api/projects/${encodeURIComponent(p.projectId)}`, { method: "PUT", body: JSON.stringify({ checklist: next }) });
      await loadProjects();
      cb.closest("label").classList.toggle("done", cb.checked);
    };
  }
  $("#mProjList").onclick = (e) => { const it = e.target.closest("[data-pid]"); if (it) openProjectSheet(it.dataset.pid); };
  $("#mNewProj").onclick = async () => {
    const name = prompt("输入要复刻的游戏名：");
    if (!name || !name.trim()) return;
    await api("/api/projects", { method: "POST", body: JSON.stringify({ name: name.trim(), category: "轻度休闲", monetization: "IAA", cloneCycle: "1-2周", cloneGrade: "A" }) });
    loadProjects();
  };

  // ---------- Tab 3: 算账 ----------
  function calcRoi() {
    const cpi = parseFloat($("#mrCpi").value) || 0;
    const ecpm = parseFloat($("#mrEcpm").value) || 0;
    const ipu = parseFloat($("#mrIpu").value) || 0;
    const d1 = parseFloat($("#mrD1").value) || 0;
    const d7 = parseFloat($("#mrD7").value) || 0;
    const d1Arpu = (ecpm / 1000) * ipu;
    const d1Roi = cpi > 0 ? (d1Arpu / cpi) * 100 : 0;
    const ltv7 = d1Arpu * (1 + 6 * ((d1 + d7) / 200));
    const roi7 = cpi > 0 ? (ltv7 / cpi) * 100 : 0;
    const safeCpi = ltv7 * 0.85;
    let cls = "bad", txt = `亏损预警：安全出价上限 ¥${safeCpi.toFixed(2)}`;
    if (roi7 >= 115) { cls = "good"; txt = `可放量：7日 ROI ${roi7.toFixed(0)}%，安全出价 ¥${safeCpi.toFixed(2)}`; }
    else if (roi7 >= 85) { cls = "warn"; txt = `接近盈亏线：建议压低 CPI 至 ¥${safeCpi.toFixed(2)} 内`; }
    $("#mRoiOut").innerHTML = `
      <div class="m-roi-box"><b>¥${d1Arpu.toFixed(2)}</b><span>首日 ARPU</span></div>
      <div class="m-roi-box"><b>${d1Roi.toFixed(0)}%</b><span>首日 ROI</span></div>
      <div class="m-roi-box"><b>¥${ltv7.toFixed(2)}</b><span>7日 LTV</span></div>
      <div class="m-roi-box"><b>${roi7.toFixed(0)}%</b><span>7日 ROI</span></div>
      <div class="m-verdict ${cls}">${txt}</div>`;
  }
  ["mrCpi", "mrEcpm", "mrIpu", "mrD1", "mrD7"].forEach((id) => $("#" + id).addEventListener("input", calcRoi));

  // ---------- Tab 4: 设置与同步 ----------
  async function loadSettings() {
    const [ai, auth] = await Promise.all([api("/api/ai/settings"), api("/api/auth/settings")]);
    $("#msBase").value = ai.llmBase || "https://ark.cn-beijing.volces.com/api/v3";
    $("#msModel").value = ai.llmModel || "deepseek-v4-1-flash-261017";
    $("#msKeySt").textContent = ai.hasLlmKey ? "已配置" : "未配置";
    $("#msUser").value = auth.username || "admin";
    $("#msAuthSt").textContent = auth.hasPassword ? "已开启" : "未开启";
  }

  async function doSync(btn, hint) {
    const old = btn.textContent;
    btn.disabled = true;
    if (hint) hint.textContent = "同步中...";
    else btn.textContent = "同步中";
    try {
      const st = await api("/api/status");
      if (st.cloudRepo) await api("/api/sync/cloud", { method: "POST", body: "{}" }).catch(() => {});
      const r = await api("/api/sync/live", { method: "POST", body: "{}" });
      await loadRank();
      if (hint) hint.textContent = `已同步 ${r.total || 0} 款`;
      else btn.textContent = "已同步";
    } finally {
      setTimeout(() => { btn.disabled = false; if (!hint) btn.textContent = old; }, 1200);
    }
  }
  $("#mQuickSync").onclick = () => doSync($("#mQuickSync"));
  $("#mBtnSync").onclick = () => doSync($("#mBtnSync"), $("#mSyncHint"));

  $("#mBtnAiEval").onclick = async () => {
    const h = $("#mAiHint");
    h.textContent = "评估中...";
    let done = 0;
    for (let i = 0; i < 5; i++) {
      const r = await api("/api/ai/batch-eval", { method: "POST", body: JSON.stringify({ board: state.board, batchSize: 15 }) });
      if (!r.ok) { alert(r.error || "评估失败"); break; }
      done += r.evaluated || 0;
      h.textContent = `已评 ${done} 款...`;
      if (!r.remaining || !r.evaluated) break;
    }
    h.textContent = done ? `完成 ${done} 款` : "本榜已全评";
    loadRank();
  };

  $("#mBtnTheme").onclick = () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

  $("#mBtnUpgrade").onclick = async () => {
    const h = $("#mUpgHint");
    h.textContent = "检查中...";
    const r = await api("/api/system/upgrade", { method: "POST", body: "{}" });
    if (!r.ok) { h.textContent = "失败"; alert(r.error); }
    else if (!r.updated) h.textContent = "已是最新版";
    else { h.textContent = "重启刷新中..."; setTimeout(() => location.reload(), 4500); }
  };

  $("#mSetForm").onsubmit = async (e) => {
    e.preventDefault();
    await api("/api/ai/settings", {
      method: "PUT",
      body: JSON.stringify({ llmBase: $("#msBase").value.trim(), llmKey: $("#msKey").value.trim(), llmModel: $("#msModel").value.trim() }),
    });
    const np = $("#msPass").value.trim();
    const nu = $("#msUser").value.trim();
    if (np || nu) await api("/api/auth/settings", { method: "PUT", body: JSON.stringify({ username: nu, password: np }) });
    $("#msKey").value = "";
    $("#msPass").value = "";
    $("#msMsg").textContent = "设置已保存";
    loadSettings();
  };

  // 启动
  applyTheme(localStorage.getItem("dy_theme") || "dark");
  loadRank();
  calcRoi();
})();
