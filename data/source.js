/**
 * 数据源层 —— 页面只通过 DataSource.getRankings() 获取数据。
 * 接入真实数据时，把 MODE 改为 "api" 并设置 API_BASE，
 * 或在页面右上角直接「导入 CSV」覆盖当前榜单。
 */
(function () {
  const MODE = "mock"; // "mock" | "api"
  const API_BASE = "/api/rankings";

  // [名称, 分类, 厂商, 标签[], 变现模式, 投放天数, 主力素材类型, 吸量钩子]
  const BASE = {
    mini: [
      ["向僵尸开炮", "射击塔防", "37手游", ["割草", "肉鸽"], "混变", 186, "玩法录屏 + 技能进化", "前3秒满屏尸潮+一发温压弹清屏解压"],
      ["寻道大千", "修仙放置", "三七互娱", ["修仙", "放置"], "IAP", 420, "魔性小剧场 + 砍树爆装", "小猪妖一斧砍出红装，数值暴涨爽感"],
      ["咸鱼之王", "放置卡牌", "豪腾嘉科", ["放置", "挂机"], "IAP", 510, "搞笑反转剧情", "吕布1V5翻盘，魔性画风+低门槛挂机"],
      ["无尽冬日·小游戏", "生存策略", "点点互动", ["生存", "SLG"], "IAP", 92, "失败演示 + 建造经营", "暴风雪中生火失败冻僵，引发“换我来”心理"],
      ["抓大鹅", "休闲消除", "游戏多", ["解压", "三消"], "IAA", 28, "真人挑战 + 失败演示", "第二关99%的人过不去，激发胜负欲"],
      ["菇勇者传说", "放置RPG", "Joy Nice", ["蘑菇", "养成"], "混变", 240, "开箱爆装 + 进化对比", "小蘑菇10秒进化神装大魔王"],
      ["疯狂骑士团", "动作肉鸽", "雷霆游戏", ["Roguelike", "爽快"], "混变", 310, "开箱对比", "开宝箱出稀有坐骑，节奏明快"],
      ["汉字找茬王", "益智解谜", "新游互联", ["文字", "烧脑"], "IAA", 165, "悬疑找茬 + 倒计时", "图中隐藏8处细思极恐，评论区互动极高"],
      ["冒险大作战", "MMORPG", "雷霆游戏", ["复古", "组队"], "IAP", 140, "组队刷宝", "单手挂机刷极品装备，怀旧音效"],
      ["小小蚁国", "策略养成", "星合互娱", ["模拟", "SLG"], "IAP", 290, "微观世界建造", "地下蚁巢挖掘扩张，强视觉奇观"],
      ["羊了个羊", "休闲消除", "简游科技", ["消除", "社交"], "IAA", 380, "地域排行挑战", "为省份而战+极难第二关"],
      ["开心消消乐", "三消", "乐元素", ["休闲", "经典"], "混变", 600, "解压连消", "全屏特效连消，强解压音效"],
      ["我是大东家", "模拟经营", "Joy Nice", ["经营", "放置"], "IAP", 350, "古风逆袭剧场", "从破落小店逆袭首富，强爽文节奏"],
      ["塔防精灵", "塔防", "灵犀互娱", ["策略", "萌系"], "混变", 120, "双人合作塔防", "随机合成高星英雄守住最后一波"],
      ["动物餐厅", "模拟经营", "Ponos", ["治愈", "放置"], "IAA", 460, "治愈画风展示", "手绘猫咪经营，女性向高留存"],
      ["黑洞大作战", "休闲竞技", "Voodoo", ["io", "吞噬"], "IAA", 19, "吞噬解压录屏", "从小螺丝一路吞掉整座大楼"],
      ["西游降魔篇", "动作RPG", "游族", ["西游", "动作"], "IAP", 14, "高燃打斗+福利口播", "上线送十连+齐天大圣变身割草"],
      ["欢乐斗地主", "棋牌", "腾讯", ["棋牌", "社交"], "混变", 720, "残局破解", "这手残局你能赢吗？强互动评论"],
      ["跳一跳", "休闲", "腾讯", ["经典", "单手"], "IAA", 540, "极限连跳", "连续正中靶心+2+4+8倍分数"],
      ["一起来捉妖", "AR收集", "腾讯", ["收集", "宠物"], "混变", 22, "稀有宠物捕捉", "街头偶遇SSR灵兽捕捉画面"],
    ],
    app: [
      ["三角洲行动", "射击", "腾讯琳琅天上", ["搜打撤", "FPS"], "IAP", 48, "实战高光 + 摸金爆红", "开箱爆出非洲之心，极限撤离紧张感"],
      ["王者荣耀", "MOBA", "腾讯天美", ["5V5", "竞技"], "IAP", 800, "新皮肤展示 + 达人集锦", "新皮肤特效炸裂+五杀高燃剪辑"],
      ["和平精英", "射击", "腾讯光子", ["吃鸡", "战术竞技"], "IAP", 760, "新玩法实况 + 直播切片", "地铁逃生爆金，强刺激反馈"],
      ["无尽冬日", "生存SLG", "点点互动", ["SLG", "生存"], "IAP", 135, "冰雪建造 + 失败演示", "零下50度扩建熔炉，副玩法吸量极强"],
      ["燕云十六声", "武侠开放世界", "网易", ["武侠", "开放世界"], "IAP", 25, "实机Boss战 + 轻功跑图", "电影级武侠打斗，无UI纯实机震撼"],
      ["蛋仔派对", "派对竞技", "网易", ["派对", "UGC"], "IAP", 410, "魔性地图挑战", "主播玩离谱UGC地图翻车搞笑切片"],
      ["金铲铲之战", "自走棋", "腾讯天美", ["自走棋", "策略"], "IAP", 520, "三星五费爽局", "极限D出三星五费清屏，爽感拉满"],
      ["恋与深空", "女性向3D", "叠纸", ["乙女", "3D"], "IAP", 190, "高甜卡面PV", "第一视角近距离互动，情绪价值拉满"],
      ["原神", "开放世界RPG", "米哈游", ["二次元", "开放世界"], "IAP", 680, "新角色PV + 剧情高燃", "新角色大招特写+大世界探索"],
      ["崩坏：星穹铁道", "回合制RPG", "米哈游", ["二次元", "回合制"], "IAP", 390, "角色演出 + 福利提醒", "新版本上线送十连，电影级大招动画"],
      ["鸣潮", "动作RPG", "库洛游戏", ["二次元", "动作"], "IAP", 150, "高速弹刀战斗", "极致动作连招+声骸变身演出"],
      ["第五人格", "非对称竞技", "网易", ["1V4", "悬疑"], "IAP", 610, "联动皮肤 + 极限溜鬼", "热门IP联动+紧张追逐剪辑"],
      ["永劫无间手游", "武侠竞技", "网易", ["武侠", "吃鸡"], "IAP", 88, "振刀反杀集锦", "一键丝滑振刀，端游还原度展示"],
      ["暗区突围", "射击", "腾讯魔方", ["搜打撤", "硬核"], "IAP", 320, "起大装暴富切片", "零成本跑刀摸出大金，逆袭暴富"],
      ["逆水寒手游", "武侠MMO", "网易", ["武侠", "MMO"], "IAP", 310, "时装染色 + 自由江湖", "6元时装+高自由度NPC互动"],
      ["英雄联盟手游", "MOBA", "腾讯/拳头", ["5V5", "竞技"], "IAP", 580, "英雄操作集锦", "极限残血反杀+经典英雄回归"],
      ["火影忍者", "格斗", "腾讯魔方", ["格斗", "动漫IP"], "IAP", 640, "新忍奥义展示", "高招S忍全屏奥义，情怀拉满"],
      ["光与夜之恋", "女性向", "腾讯", ["乙女", "恋爱"], "IAP", 470, "限定卡池PV", "声优台词+限定剧情片段"],
      ["梦幻西游", "回合制MMO", "网易", ["回合制", "经典"], "IAP", 820, "合宠打书 + 达人怀旧", "一发入魂出极品宠，经典BGM"],
      ["使命召唤手游", "射击", "腾讯天美", ["FPS", "竞技"], "IAP", 550, "神话枪械检视", "科幻神话枪特效+连杀爽感"],
    ],
  };

  function rng(seed) {
    let s = seed >>> 0;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  }
  function hash(str) {
    let h = 2166136261;
    for (const c of str) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return h >>> 0;
  }

  function buildList(type, period) {
    const r = rng(hash(type + period + new Date().toDateString()));
    const scale = { day: 1, week: 6.2, month: 24 }[period];
    const list = BASE[type].map(([name, category, developer, tags, monetization, launchDays, creativeType, hook], i) => {
      const base = (1000 - i * 36) * (0.78 + r() * 0.45);
      const heat = Math.round(base * scale * 1000);
      const trend = Array.from({ length: 7 }, (_, k) =>
        Math.round(heat * (0.58 + r() * 0.42 + k * 0.05))
      );
      const activeCreatives = Math.round((4800 - i * 180) * (0.65 + r() * 0.8));
      const newRatio = launchDays <= 35 ? 0.35 + r() * 0.35 : 0.1 + r() * 0.22;
      const newCreatives7d = Math.round(activeCreatives * newRatio);
      const creativeGrowth = Math.round((newRatio * 100 - 15) * (launchDays <= 35 ? 2.4 : 1.2) + (r() - 0.3) * 20);

      // 流量来源占比：信息流买量 / 达人发行人 / 直播挂载
      const feedPct = type === "mini" ? Math.round(40 + r() * 35) : Math.round(35 + r() * 35);
      const creatorPct = Math.round((100 - feedPct) * (0.45 + r() * 0.35));
      const livePct = Math.max(5, 100 - feedPct - creatorPct);
      const stage = launchDays <= 35 ? "起量期" : creativeGrowth >= 35 ? "放量期" : "稳健期";
      const easyCats = ["休闲消除", "益智解谜", "休闲", "休闲竞技", "三消", "模拟经营"];
      const cloneCycle = type === "app" ? "重度不建议" : (easyCats.includes(category) || monetization === "IAA" ? "1-2周" : "1-2月");
      const cloneGrade = type === "app" ? "C" : (cloneCycle === "1-2周" && launchDays <= 60 ? "S" : cloneCycle === "1-2周" || launchDays <= 100 ? "A" : "B");

      const STYLES = ["玩法录屏", "失败演示", "真人小剧场", "爽感高光", "福利口播"];
      const FORMATS = ["9:16 竖版视频", "9:16 竖版视频", "可玩试玩广告"];
      const CTAS = type === "mini" ? ["点击即玩", "免下载秒玩", "领新手礼包"] : ["立即下载", "免费领十连", "点击试玩"];
      const COPY_TPLS = [
        `${name}太上头了！${hook}`,
        `玩了3天终于通关，${name}这个隐藏套路99%的人不知道`,
        `别再乱充钱了！${name}零氪开局正确姿势，上线直接起飞`,
      ];
      const creatives = COPY_TPLS.map((copy, ci) => {
        const cDays = Math.max(2, Math.min(launchDays, Math.round(3 + r() * 45)));
        const imp = Math.round(heat * (0.35 + r() * 0.9) * (1 - ci * 0.18));
        return {
          cid: `${type}_${name}_c${ci}`,
          gameId: `${type}_${name}`,
          gameName: name,
          category,
          monetization,
          copy,
          format: FORMATS[ci % FORMATS.length],
          style: ci === 0 ? creativeType.split(" + ")[0] : STYLES[Math.floor(r() * STYLES.length)],
          duration: `${Math.round(14 + r() * 24)}s`,
          days: cDays,
          impressions: imp,
          ctr: (2.1 + r() * 3.4).toFixed(1) + "%",
          hook: ci === 0 ? hook : `前3秒强对比：${tags[0] || category}玩法实机演示 + 倒计时反转`,
          cta: CTAS[ci % CTAS.length],
          isSample: true,
        };
      });

      return {
        id: `${type}_${name}`,
        type,
        name,
        category,
        developer,
        tags,
        monetization,
        launchDays,
        stage,
        cloneCycle,
        cloneGrade,
        heat,
        plays: Math.round(heat * (8 + r() * 12)),
        activeCreatives,
        newCreatives7d,
        creativeGrowth,
        traffic: { feed: feedPct, creator: creatorPct, live: livePct },
        creativeType,
        hook,
        creatives,
        trend,
        desc: `${type === "mini" ? "抖音小游戏" : "抖音热门推广手游"} · ${monetization}变现，当前处于${stage}。`,
      };
    });

    list.sort((a, b) => b.heat - a.heat);
    list.forEach((g, i) => {
      g.rank = i + 1;
      g.isNew = g.launchDays <= 30;
      g.change = g.isNew ? Math.round(4 + r() * 10) : Math.round((r() - 0.42) * 8);
    });
    return list;
  }

  let customData = null;
  let forceMock = false;
  let serverAvailable = null;

  async function apiFetch(path, opts = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    if (!res.ok) throw new Error("接口请求失败：" + res.status);
    return res.json();
  }

  async function checkServer() {
    if (serverAvailable !== null) return serverAvailable;
    if (location.protocol === "file:") {
      serverAvailable = false;
      return false;
    }
    try {
      const st = await apiFetch("/api/status");
      serverAvailable = Boolean(st && st.ok);
    } catch {
      serverAvailable = false;
    }
    return serverAvailable;
  }

  function getMockResponse(type, period, availableDates = []) {
    if (type === "rising") {
      const all = [...buildList("mini", period), ...buildList("app", period)]
        .sort((a, b) => b.creativeGrowth - a.creativeGrowth)
        .slice(0, 20)
        .map((g, idx) => ({ ...g, rank: idx + 1 }));
      return { updatedAt: new Date().toISOString(), list: all, mock: true, availableDates };
    }
    if (type === "watchlist" || type === "creatives") {
      const all = [...buildList("mini", period), ...buildList("app", period)];
      return { updatedAt: new Date().toISOString(), list: all, mock: true, availableDates };
    }
    return { updatedAt: new Date().toISOString(), list: buildList(type, period), mock: true, availableDates };
  }

  window.DataSource = {
    async isServerOnline() {
      return checkServer();
    },
    setForceMock(v) {
      forceMock = Boolean(v);
    },
    setCustomData(list) {
      customData = list;
    },
    clearCustomData() {
      customData = null;
    },
    async importSnapshot(date, boardType, items) {
      if (await checkServer()) {
        forceMock = false;
        return apiFetch("/api/snapshots/import", {
          method: "POST",
          body: JSON.stringify({ date, boardType, items }),
        });
      }
      customData = items;
      return { ok: true, count: items.length, date, localOnly: true };
    },
    async syncLiveCharts() {
      forceMock = false;
      return apiFetch("/api/sync/live", { method: "POST", body: "{}" });
    },
    async addGame(game) {
      if (await checkServer()) {
        forceMock = false;
        return apiFetch("/api/games", { method: "POST", body: JSON.stringify(game) });
      }
      customData = [game, ...(customData || [])];
      return { ok: true, count: 1, date: game.date, localOnly: true };
    },
    async getBriefing(date = "") {
      if (await checkServer()) {
        return apiFetch(`/api/briefing?date=${encodeURIComponent(date)}`);
      }
      return { empty: true, text: "请通过 启动情报台.bat 或 python server.py 启动本地服务后使用每日简报。" };
    },
    async loadMeta() {
      if (await checkServer()) return apiFetch("/api/meta");
      return null;
    },
    async setWatch(gameId, starred) {
      if (await checkServer()) {
        return apiFetch("/api/meta/watchlist", { method: "PUT", body: JSON.stringify({ gameId, starred }) });
      }
    },
    async setNote(gameId, note) {
      if (await checkServer()) {
        return apiFetch("/api/meta/note", { method: "PUT", body: JSON.stringify({ gameId, note }) });
      }
    },
    async addCreative(payload) {
      if (await checkServer()) {
        return apiFetch("/api/meta/creatives", { method: "POST", body: JSON.stringify(payload) });
      }
    },
    async deleteCreative(cid) {
      if (await checkServer()) {
        return apiFetch(`/api/meta/creatives?cid=${encodeURIComponent(cid)}`, { method: "DELETE" });
      }
    },
    async listProjects() {
      if (await checkServer()) return (await apiFetch("/api/projects")).projects || [];
      return [];
    },
    async createProject(payload) {
      return apiFetch("/api/projects", { method: "POST", body: JSON.stringify(payload) });
    },
    async updateProject(pid, payload) {
      return apiFetch(`/api/projects/${encodeURIComponent(pid)}`, { method: "PUT", body: JSON.stringify(payload) });
    },
    async deleteProject(pid) {
      return apiFetch(`/api/projects/${encodeURIComponent(pid)}`, { method: "DELETE" });
    },
    async uploadProjectFile(pid, payload) {
      return apiFetch(`/api/projects/${encodeURIComponent(pid)}/upload`, { method: "POST", body: JSON.stringify(payload) });
    },
    async deleteProjectFile(pid, fid) {
      return apiFetch(`/api/projects/${encodeURIComponent(pid)}/files?fid=${encodeURIComponent(fid)}`, { method: "DELETE" });
    },
    async getAiSettings() {
      if (await checkServer()) return apiFetch("/api/ai/settings");
      return { geminiModel: "gemini-2.5-flash", llmBase: "https://api.deepseek.com/v1", llmModel: "deepseek-chat", hasGeminiKey: false, hasLlmKey: false };
    },
    async saveAiSettings(payload) {
      return apiFetch("/api/ai/settings", { method: "PUT", body: JSON.stringify(payload) });
    },
    async runAiAnalyze(payload) {
      const res = await fetch("/api/ai/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      return res.json();
    },
    async getRankings(type, period, date = "") {
      if (customData) {
        return { updatedAt: new Date().toISOString(), list: customData, mock: false, custom: true, availableDates: [] };
      }
      if (!forceMock && (await checkServer())) {
        const res = await apiFetch(
          `/api/rankings?type=${encodeURIComponent(type)}&date=${encodeURIComponent(date)}&compare=${period === "week" ? 7 : 1}`
        );
        if (!res.empty) return res;
        return getMockResponse(type === "appstore" || type === "douyin" ? "mini" : "app", period, res.availableDates || []);
      }
      await new Promise((ok) => setTimeout(ok, 120));
      let dates = [];
      if (await checkServer()) {
        try {
          const st = await apiFetch("/api/status");
          dates = st.dates || [];
        } catch {}
      }
      return getMockResponse(type, period, dates);
    },
  };
})();
