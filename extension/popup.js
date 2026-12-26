(function () {
  const HOST_NAME = "com.tom.ego_sync";

  const DEFAULT_GROUPS = [
    {
      id: "content",
      name: "内容发文",
      color: "orange",
      sites: [
        { name: "掘金", url: "https://juejin.cn/login", domain: "juejin.cn" },
        { name: "知乎", url: "https://www.zhihu.com/signin", domain: "zhihu.com" },
        { name: "B站", url: "https://passport.bilibili.com/login", domain: "bilibili.com" },
        { name: "X", url: "https://x.com/i/flow/login", domain: "x.com" },
        { name: "抖音创作者", url: "https://creator.douyin.com/", domain: "douyin.com" },
        { name: "微信公众号", url: "https://mp.weixin.qq.com/", domain: "qq.com" }
      ]
    },
    {
      id: "ai",
      name: "AI & 平台",
      color: "blue",
      sites: [
        { name: "Mira", url: "https://mira.pro/", domain: "mira.pro" },
        { name: "ChatGPT", url: "https://chatgpt.com/", domain: "chatgpt.com" },
        { name: "GitHub", url: "https://github.com/login", domain: "github.com" },
        { name: "Google", url: "https://accounts.google.com/", domain: "google.com" },
        { name: "Capy", url: "https://capy.ai/", domain: "capy.ai" },
        { name: "华为云", url: "https://auth.huaweicloud.com/", domain: "huaweicloud.com" }
      ]
    },
    {
      id: "compete",
      name: "竞赛 & 算力",
      color: "green",
      sites: [
        { name: "Kaggle", url: "https://www.kaggle.com/account/login", domain: "kaggle.com" },
        { name: "ModelScope", url: "https://modelscope.cn/login", domain: "modelscope.cn" },
        { name: "CrunchDAO", url: "https://hub.crunchdao.com/", domain: "crunchdao.com" },
        { name: "Superteam", url: "https://earn.superteam.fun/", domain: "superteam.fun" }
      ]
    },
    {
      id: "creative",
      name: "创作素材",
      color: "purple",
      sites: [
        { name: "即梦", url: "https://jimeng.jianying.com/", domain: "jianying.com" },
        { name: "可灵", url: "https://klingai.com/", domain: "klingai.com" }
      ]
    }
  ];

  const DEFAULT_WORKFLOWS = [
    {
      name: "Kaggle",
      domain: "kaggle.com",
      mode: "API + MCP",
      modeCls: "api",
      repo: "Dishant27/kaggle-MCP",
      desc: "竞赛提交/数据集下载优先走 kaggle CLI API 或 MCP",
      snippet: '{\n  "kaggle": {\n    "command": "npx",\n    "args": ["-y", "kaggle-mcp-server"]\n  }\n}'
    },
    {
      name: "ModelScope",
      domain: "modelscope.cn",
      mode: "API + MCP",
      modeCls: "api",
      repo: "modelscope/modelscope",
      desc: "模型/数据集与 FunASR MCP 优先走官方 Token API",
      snippet: "pip install -U modelscope"
    },
    {
      name: "可灵 Kling",
      domain: "klingai.com",
      mode: "API + MCP",
      modeCls: "api",
      repo: "mcp-kling",
      desc: "文生视频/图生视频优先走 AK/SK API 或 mcp-kling",
      snippet: '{\n  "kling": {\n    "command": "npx",\n    "args": ["-y", "mcp-kling"],\n    "env": {\n      "KLING_ACCESS_KEY": "<AK>",\n      "KLING_SECRET_KEY": "<SK>"\n    }\n  }\n}'
    },
    {
      name: "CrunchDAO",
      domain: "crunchdao.com",
      mode: "API",
      modeCls: "api",
      repo: "crunchdao/crunch-cli",
      desc: "每周提交与验证流水线优先走 crunch-cli API",
      snippet: "pip install -U crunch-cli"
    },
    {
      name: "GitHub",
      domain: "github.com",
      mode: "CLI + API",
      modeCls: "api",
      repo: "cli/cli",
      desc: "仓库/PR/Release 统一走已鉴权的 gh CLI",
      snippet: "gh auth status"
    },
    {
      name: "掘金 Juejin",
      domain: "juejin.cn",
      mode: "MCP",
      modeCls: "mcp",
      repo: "ztxtxwd/juejin-mcp-server",
      desc: "检索分析走 juejin-mcp-server，自动发文参考 unomcp/JueJin-MCP",
      snippet: '{\n  "juejin-mcp": {\n    "type": "http",\n    "url": "http://localhost:10086/mcp"\n  }\n}'
    },
    {
      name: "知乎 Zhihu",
      domain: "zhihu.com",
      mode: "MCP",
      modeCls: "mcp",
      repo: "alizeeblack-code/zhihu-mcp",
      desc: "问答抓取/发文走 Playwright 持久化登录态 MCP",
      snippet: '{\n  "zhihu-mcp": {\n    "command": "python3",\n    "args": ["mcp_server.py"],\n    "env": { "HEADLESS": "true" }\n  }\n}'
    },
    {
      name: "B站 Bilibili",
      domain: "bilibili.com",
      mode: "MCP",
      modeCls: "mcp",
      repo: "masx200/bilibili-mcp-server",
      desc: "搜索/弹幕/视频分析走 MCP，注入 SESSDATA 降风控",
      snippet: '{\n  "bilibili": {\n    "command": "uv",\n    "args": ["run", "bilibili.py"]\n  }\n}'
    },
    {
      name: "X / Mira / Superteam",
      domain: "x.com",
      mode: "Cookie+CDP",
      modeCls: "",
      repo: "ego-cookie-sync",
      desc: "无稳定公开写 API，统一通过本扩展单向同步 + CDP 巡检",
      snippet: "ego-sync-cookies --strict-align --json"
    }
  ];

  const domainEl = document.getElementById("current-domain");
  const btnAlign = document.getElementById("btn-align");
  const btnCurrent = document.getElementById("btn-sync-current");
  const btnAll = document.getElementById("btn-sync-all");
  const btnCheck = document.getElementById("btn-check");
  const btnSidePanel = document.getElementById("btn-sidepanel");
  const btnFullscreen = document.getElementById("btn-fullscreen");
  const excludeInput = document.getElementById("exclude-domains");
  const alignCard = document.getElementById("align-card");
  const alignToggle = document.getElementById("align-toggle");
  const alignSummary = document.getElementById("align-summary");
  const alignBadge = document.getElementById("align-badge");
  const alignBody = document.getElementById("align-body");
  const statusEl = document.getElementById("status");
  const openTabsSub = document.getElementById("open-tabs-sub");
  const openTabsList = document.getElementById("open-tabs-list");
  const btnRefreshTabs = document.getElementById("btn-refresh-tabs");
  const btnCheckRemoteTabs = document.getElementById("btn-check-remote-tabs");
  const btnSelectNeeded = document.getElementById("btn-select-needed");
  const btnSelectAll = document.getElementById("btn-select-all");
  const btnSyncSelected = document.getElementById("btn-sync-selected");
  const bannerEl = document.getElementById("action-banner");
  const bannerIcon = document.getElementById("banner-icon");
  const bannerMsg = document.getElementById("banner-msg");
  const bannerTime = document.getElementById("banner-time");
  const pillsEl = document.getElementById("pills");
  const detailsCard = document.getElementById("details-card");
  const detailsSub = document.getElementById("details-sub");
  const detailsList = document.getElementById("details-list");

  const groupsWrap = document.getElementById("groups-wrap");
  const addGroupSel = document.getElementById("add-group");
  const addNameInput = document.getElementById("add-name");
  const addUrlInput = document.getElementById("add-url");
  const btnAddSite = document.getElementById("btn-add-site");
  const btnOpenNeeded = document.getElementById("btn-open-needed");
  const btnOpenAllGroups = document.getElementById("btn-open-all-groups");
  const btnExportGroups = document.getElementById("btn-export-groups");
  const btnImportGroups = document.getElementById("btn-import-groups");
  const btnResetGroups = document.getElementById("btn-reset-groups");

  const workflowsWrap = document.getElementById("workflows-wrap");
  const wfStatusEl = document.getElementById("wf-status");
  const btnSyncCli = document.getElementById("btn-sync-cli");
  const sitesSub = document.getElementById("sites-sub");
  const sitesList = document.getElementById("sites-list");
  const siteSearch = document.getElementById("site-search");
  const historySub = document.getElementById("history-sub");
  const historyList = document.getElementById("history-list");

  let activeRootDomain = "";
  let cachedSites = [];
  let remoteTabState = {};
  let openDomains = [];
  let selectedDomains = new Set();
  let siteGroups = JSON.parse(JSON.stringify(DEFAULT_GROUPS));

  const MULTI_PART_TLDS = new Set([
    "com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn",
    "co.uk", "org.uk", "ac.uk", "co.jp", "ne.jp", "com.hk", "com.tw"
  ]);

  function extractRootDomain(urlStr) {
    try {
      const u = new URL(urlStr);
      if (u.protocol !== "http:" && u.protocol !== "https:") return "";
      const host = u.hostname.toLowerCase();
      if (!host || host === "localhost" || /^\d+\.\d+\.\d+\.\d+$/.test(host)) return "";
      const parts = host.split(".");
      if (parts.length <= 2) return host;
      const last2 = parts.slice(-2).join(".");
      if (MULTI_PART_TLDS.has(last2) && parts.length >= 3) {
        return parts.slice(-3).join(".");
      }
      return last2;
    } catch (_) {
      return "";
    }
  }

  function sendNative(payload, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      let settled = false;
      const timer = setTimeout(() => {
        if (!settled) {
          settled = true;
          reject(new Error(`请求超时（>${Math.round(timeoutMs / 1000)}s），请重试或检查黑苹果 SSH`));
        }
      }, timeoutMs);
      chrome.runtime.sendNativeMessage(HOST_NAME, payload, (resp) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        if (chrome.runtime.lastError) {
          reject(new Error(chrome.runtime.lastError.message));
          return;
        }
        if (!resp || !resp.ok) {
          reject(new Error((resp && resp.error) || "Native host error"));
          return;
        }
        resolve(resp);
      });
    });
  }

  function setBusy(busy) {
    btnAlign.disabled = busy;
    btnCurrent.disabled = busy || !activeRootDomain;
    btnAll.disabled = busy;
    btnCheck.disabled = busy;
    if (btnSyncSelected) btnSyncSelected.disabled = busy || selectedDomains.size === 0;
  }

  function nowClock() {
    return new Date().toTimeString().slice(0, 8);
  }

  function updateBanner(state, text, ts) {
    const t = ts || nowClock();
    if (bannerEl) bannerEl.className = "action-banner" + (state ? " " + state : "");
    if (bannerIcon) {
      if (state === "run") {
        bannerIcon.innerHTML = '<span class="spinner"></span>';
      } else if (state === "ok") {
        bannerIcon.textContent = "✓";
      } else if (state === "err") {
        bannerIcon.textContent = "✗";
      } else {
        bannerIcon.textContent = "●";
      }
    }
    if (bannerMsg) bannerMsg.textContent = text;
    if (bannerTime) bannerTime.textContent = t;
    if (state !== "run") {
      chrome.storage.local.set({ last_banner: { state, text, ts: t } });
    }
  }

  function setStatus(text, cls) {
    statusEl.textContent = text;
    statusEl.className = "status" + (cls ? " " + cls : "");
    if (cls === "ok") updateBanner("ok", text);
    else if (cls === "err") updateBanner("err", text);
    else if (text && text.includes("正在")) updateBanner("run", text);
  }

  function siteStatusClass(domain) {
    const found = cachedSites.find((s) => s.domain === domain);
    if (!found) return "";
    if (!found.session_only && found.days_left !== null && found.days_left <= 7) return "warn";
    return "on";
  }

  async function openSitesInGroup(sites, groupTitle, groupColor) {
    if (!sites || !sites.length) return;
    const tabIds = [];
    for (let i = 0; i < sites.length; i++) {
      const tab = await chrome.tabs.create({ url: sites[i].url, active: i === 0 });
      if (tab && tab.id) tabIds.push(tab.id);
    }
    if (tabIds.length && chrome.tabs.group) {
      try {
        const gid = await chrome.tabs.group({ tabIds });
        if (chrome.tabGroups && chrome.tabGroups.update) {
          await chrome.tabGroups.update(gid, { title: groupTitle, color: groupColor || "orange" });
        }
      } catch (_) {}
    }
  }

  function renderGroups() {
    addGroupSel.innerHTML = siteGroups.map((g) => `<option value="${g.id}">${g.name}</option>`).join("");
    groupsWrap.innerHTML = siteGroups.map((g) => {
      const okCount = g.sites.filter((s) => siteStatusClass(s.domain) === "on").length;
      const chips = g.sites.map((s, idx) => {
        const cls = siteStatusClass(s.domain);
        return `<span class="gchip" title="${s.url}"><span class="dot ${cls}"></span><span>${s.name}</span><span class="del-x" data-gid="${g.id}" data-idx="${idx}">×</span></span>`;
      }).join("");
      return `<div class="grp-card">
        <div class="grp-head">
          <span class="grp-name">${g.name} (${okCount}/${g.sites.length} 已同步)</span>
          <button class="grp-open" data-gid="${g.id}">打开本组</button>
        </div>
        <div class="grp-chips">${chips}</div>
      </div>`;
    }).join("");

    groupsWrap.querySelectorAll(".grp-open").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = siteGroups.find((x) => x.id === btn.getAttribute("data-gid"));
        if (g) openSitesInGroup(g.sites, g.name, g.color);
      });
    });

    groupsWrap.querySelectorAll(".del-x").forEach((el) => {
      el.addEventListener("click", () => {
        const gid = el.getAttribute("data-gid");
        const idx = parseInt(el.getAttribute("data-idx"), 10);
        const g = siteGroups.find((x) => x.id === gid);
        if (g && idx >= 0) {
          g.sites.splice(idx, 1);
          saveGroups();
          renderGroups();
        }
      });
    });
  }

  function saveGroups() {
    chrome.storage.local.set({ site_groups: siteGroups });
  }

  function loadGroups() {
    chrome.storage.local.get(["site_groups"], (res) => {
      if (res && Array.isArray(res.site_groups) && res.site_groups.length) {
        siteGroups = res.site_groups;
      }
      renderGroups();
    });
  }

  function syncSummaryText(res) {
    const sec = ((res.elapsed_ms || 0) / 1000).toFixed(1);
    const lsOrigins = Number(res.ls_origins || 0);
    const lsPart = lsOrigins > 0 ? ` + ${lsOrigins} 个站点的本地存储` : "";
    const base = `已同步 ${res.injected} 条 Cookie${lsPart}（${res.domains} 站，耗时 ${sec}s）`;
    const failed = (res.verify_failed || []).filter(Boolean);
    return failed.length ? `${base} · ⚠ 登录态未通过: ${failed.join(", ")}` : base;
  }

  function renderDetails(details) {
    if (!details || !details.length) {
      detailsCard.classList.add("hidden");
      return;
    }
    detailsCard.classList.remove("hidden");
    detailsSub.textContent = `共 ${details.length} 站`;
    detailsList.innerHTML = details.map((s) => {
      const exp = s.session_only ? "仅本次会话" : `${s.expires_str} (剩${s.days_left}天)`;
      const cls = !s.session_only && s.days_left !== null && s.days_left <= 7 ? "warn" : "ok";
      const ls = s.localstorage_keys ? ` · 本地存储 ${s.localstorage_keys} 项` : "";
      const login = s.login_ok === true ? " · 登录✓" : (s.login_ok === false ? " · ⚠ 未登录" : "");
      return `<div class="item"><span class="item-left">${s.domain} (${s.injected}${ls})</span><span class="item-right ${cls}">${exp}${login}</span></div>`;
    }).join("");
  }

  function renderSites(filterText) {
    const q = (filterText || "").trim().toLowerCase();
    const list = cachedSites.filter((s) => !q || (s.domain || "").toLowerCase().includes(q));
    sitesSub.textContent = `${list.length} / ${cachedSites.length} 站`;
    if (!list.length) {
      sitesList.innerHTML = '<div class="item"><span class="item-left">暂无匹配站点</span></div>';
      return;
    }
    sitesList.innerHTML = list.map((s) => {
      const exp = s.session_only ? "仅本次会话" : `${s.expires_str} · 剩${s.days_left}天`;
      const cls = s.session_only ? "" : (s.days_left <= 7 ? "warn" : "ok");
      return `<div class="item"><span class="item-left">${s.domain} (${s.injected})</span><span class="item-right ${cls}">${exp}</span></div>`;
    }).join("");
  }

  function renderHistory(history, totalRuns) {
    historySub.textContent = `累计 ${totalRuns || 0} 次`;
    if (!history || !history.length) {
      historyList.innerHTML = '<div class="item"><span class="item-left">暂无同步记录</span></div>';
      return;
    }
    historyList.innerHTML = history.map((h) => {
      const modeLbl = h.mode === "current" ? "单站" : "全量";
      const t = (h.ts || "").slice(5, 16);
      return `<div class="item"><span class="item-left">${t} · ${modeLbl}</span><span class="item-right">${h.site_count} 站 / ${h.injected} 条</span></div>`;
    }).join("");
  }

  function renderWorkflows() {
    if (!workflowsWrap) return;
    workflowsWrap.innerHTML = DEFAULT_WORKFLOWS.map((w, i) => {
      const cls = siteStatusClass(w.domain);
      const stateLbl = cls === "on" ? "已同步" : (cls === "warn" ? "快过期" : "未同步");
      return `<div class="wf-card">
        <div class="wf-head">
          <span class="wf-name"><span class="dot ${cls}"></span>${w.name}</span>
          <span class="wf-mode ${w.modeCls}">${w.mode} · ${stateLbl}</span>
        </div>
        <div class="wf-desc">${w.desc} · <code>${w.repo}</code></div>
        <div class="wf-actions">
          <button class="wf-btn" data-copy-wf="${i}">复制配置/命令</button>
          <button class="wf-btn" data-open-wf="${i}">打开 GitHub</button>
        </div>
      </div>`;
    }).join("");

    workflowsWrap.querySelectorAll("[data-copy-wf]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const w = DEFAULT_WORKFLOWS[parseInt(btn.getAttribute("data-copy-wf"), 10)];
        if (!w) return;
        try {
          await navigator.clipboard.writeText(w.snippet);
          if (wfStatusEl) wfStatusEl.textContent = `已复制 ${w.name} 配置/命令到剪贴板`;
        } catch (_) {
          if (wfStatusEl) wfStatusEl.textContent = "复制失败，请手动查看仓库";
        }
      });
    });

    workflowsWrap.querySelectorAll("[data-open-wf]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const w = DEFAULT_WORKFLOWS[parseInt(btn.getAttribute("data-open-wf"), 10)];
        if (w && w.repo && w.repo !== "ego-cookie-sync" && w.repo !== "mcp-kling") {
          chrome.tabs.create({ url: `https://github.com/${w.repo}` });
        }
      });
    });
  }

  function updateSelectedBtn() {
    if (!btnSyncSelected) return;
    const n = selectedDomains.size;
    btnSyncSelected.textContent = n > 0 ? `同步已勾选标签 (${n} 站) → 黑苹果` : "请先勾选要同步的标签";
    btnSyncSelected.disabled = n === 0;
  }

  function renderOpenTabs() {
    if (!openTabsList || !openTabsSub) return;
    let needCount = 0;
    const rows = openDomains.map((dom) => {
      const rem = remoteTabState[dom];
      const found = cachedSites.find((s) => s.domain === dom);
      let cls = "";
      let badgeTxt = "未同步";
      let badgeCls = "warn";
      if (rem) {
        if (rem.present) {
          cls = (rem.days_left !== null && rem.days_left <= 7) ? "warn" : "on";
          badgeTxt = rem.days_left !== null ? `黑苹果有 ✓ · ${rem.count}条/${rem.days_left}天` : `黑苹果有 ✓ · ${rem.count}条`;
          badgeCls = cls === "warn" ? "warn" : "ok";
        } else {
          cls = "";
          badgeTxt = "黑苹果无 ✗";
          badgeCls = "warn";
        }
      } else if (found) {
        cls = (!found.session_only && found.days_left !== null && found.days_left <= 7) ? "warn" : "on";
        badgeTxt = found.session_only ? "会话" : `已同步 · 剩${found.days_left}天`;
        badgeCls = cls === "warn" ? "warn" : "ok";
      }
      if (cls !== "on") needCount += 1;
      const checked = selectedDomains.has(dom) ? "checked" : "";
      return `<label class="item" style="cursor:pointer;gap:6px;">
        <span style="display:flex;align-items:center;gap:6px;min-width:0;">
          <input type="checkbox" class="ot-chk" data-dom="${dom}" ${checked} />
          <span class="dot ${cls}"></span>
          <span class="item-left" style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">${dom}</span>
        </span>
        <span class="item-right ${badgeCls}">${badgeTxt}</span>
      </label>`;
    });
    openTabsSub.textContent = needCount > 0 ? `${openDomains.length} 站 · ${needCount} 待同步` : `${openDomains.length} 站 · 已齐`;
    if (!openDomains.length) {
      openTabsList.innerHTML = '<div class="item"><span class="item-left">当前窗口暂无可同步的网页标签</span></div>';
      updateSelectedBtn();
      return;
    }
    openTabsList.innerHTML = rows.join("");

    openTabsList.querySelectorAll(".ot-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        const d = chk.getAttribute("data-dom");
        if (chk.checked) selectedDomains.add(d);
        else selectedDomains.delete(d);
        updateSelectedBtn();
      });
    });
    updateSelectedBtn();
  }

  function scanOpenTabs() {
    if (!chrome.tabs || !chrome.tabs.query) return;
    chrome.tabs.query({ currentWindow: true }, (tabs) => {
      const seen = new Set();
      const list = [];
      (tabs || []).forEach((t) => {
        const rd = t && t.url ? extractRootDomain(t.url) : "";
        if (rd && !seen.has(rd)) {
          seen.add(rd);
          list.push(rd);
        }
      });
      openDomains = list;
      selectedDomains = new Set(list);
      renderOpenTabs();
    });
  }

  async function refreshLedger() {
    try {
      const d = await sendNative({ action: "ledger" });
      cachedSites = d.sites || [];
      renderSites(siteSearch.value);
      renderHistory(d.history || [], d.total_runs || 0);
      renderGroups();
      renderWorkflows();
      renderOpenTabs();
    } catch (_) {
      renderWorkflows();
      renderOpenTabs();
    }
  }

  function setBadge(text, color) {
    try {
      if (chrome.action && chrome.action.setBadgeText) {
        chrome.action.setBadgeText({ text: text || "" });
        if (color && chrome.action.setBadgeBackgroundColor) {
          chrome.action.setBadgeBackgroundColor({ color });
        }
      }
    } catch (_) {}
  }

  function renderAlignResult(res) {
    if (!res) return;
    alignCard.classList.remove("hidden");
    const ts = res.checked_at ? ` · ${String(res.checked_at).slice(11, 16)}` : "";
    if (res.aligned) {
      alignBadge.textContent = "已对齐" + ts;
      alignBadge.className = "pill on";
      setStatus("双端工作区已对齐，可安全同步" + ts, "ok");
    } else {
      alignBadge.textContent = "未对齐" + ts;
      alignBadge.className = "pill bad";
      setStatus("对齐异常：" + ((res.issues || []).join("；") || res.error || "未知原因"), "err");
    }
    const src = res.source || {};
    const tgt = res.target || {};
    const diff = res.diff || {};
    if (alignSummary) {
      alignSummary.textContent = `${src.profile || "源"} ↔ ${tgt.profile || "目标"} · 待新增 ${diff.only_source_count || 0}（点此展开）`;
    }
    alignCard.style.borderLeftColor = res.aligned ? "#246A3B" : "#B3261E";
    const gText = res.google_auth_aligned ? "双端已登录" : `源:${src.google_auth ? "有" : "无"} / 目标:${tgt.google_auth ? "有" : "无"}`;
    const vText = res.version_major_match ? "主版本一致" : "主版本差异";
    alignBody.innerHTML = [
      `<div class="align-cell"><div class="k">源端 (M5)</div><div class="v">${src.profile || "-"} (${src.name || "未知"})</div></div>`,
      `<div class="align-cell"><div class="k">目标端 (黑苹果)</div><div class="v">${tgt.profile || "-"} (${tgt.name || "未知"})</div></div>`,
      `<div class="align-cell"><div class="k">Google 登录态</div><div class="v">${gText}</div></div>`,
      `<div class="align-cell"><div class="k">浏览器版本</div><div class="v">${vText}</div></div>`,
      `<div class="check-row">` +
        `<span class="ck ${src.name_ok ? "" : "bad"}">${src.name_ok ? "✓" : "✗"} 源端身份</span>` +
        `<span class="ck ${tgt.name_ok ? "" : "bad"}">${tgt.name_ok ? "✓" : "✗"} 目标身份</span>` +
        `<span class="ck ${res.google_auth_aligned ? "" : "bad"}">${res.google_auth_aligned ? "✓" : "✗"} Google 同登</span>` +
        `<span class="ck ${res.version_major_match ? "" : "bad"}">${res.version_major_match ? "✓" : "✗"} 版本一致</span>` +
      `</div>`,
      `<div class="align-cell" style="grid-column:1/-1;"><div class="k">站点差异（零明文）</div><div class="v">源 ${src.domains || 0} / 目标 ${tgt.domains || 0} · 待新增 ${diff.only_source_count || 0} · 已对齐 ${diff.both_count || 0} · 仅目标有 ${diff.only_target_count || 0}</div></div>`
    ].join("");
  }

  async function doAlign() {
    const origLabel = btnAlign.textContent;
    btnAlign.textContent = "对齐核对中…";
    setBusy(true);
    setBadge("...", "#C3451C");
    pillsEl.classList.add("hidden");
    setStatus("正在核对双端工作区对齐状态（约 2 秒）...", "");
    chrome.storage.local.set({ last_align: { pending: true, checked_at: new Date().toISOString() } });
    try {
      const res = await sendNative({ action: "align" });
      chrome.storage.local.set({ last_align: res });
      renderAlignResult(res);
      setBadge(res.aligned ? "OK" : "ERR", res.aligned ? "#246A3B" : "#B3261E");
      btnAlign.textContent = res.aligned ? "✓ 已对齐（点击重查）" : "✗ 未对齐（点击重查）";
    } catch (err) {
      const failObj = { aligned: false, error: err.message, issues: [err.message], checked_at: nowClock() };
      chrome.storage.local.set({ last_align: failObj });
      renderAlignResult(failObj);
      setBadge("ERR", "#B3261E");
      btnAlign.textContent = "✗ 检查失败（点击重试）";
    } finally {
      setBusy(false);
      setTimeout(() => { if (!btnAlign.disabled) btnAlign.textContent = origLabel; }, 4500);
    }
  }

  async function doSync(mode) {
    setBusy(true);
    pillsEl.classList.add("hidden");
    setStatus(mode === "current" ? `正在同步 ${activeRootDomain} ...` : "正在全量同步全部网站 ...", "");
    try {
      const res = await sendNative({
        action: "sync",
        mode,
        domain: mode === "current" ? activeRootDomain : "",
        exclude: (excludeInput.value || "").trim()
      }, 120000);
      setStatus(syncSummaryText(res), "ok");
      renderDetails(res.site_details || []);
      refreshLedger();
    } catch (err) {
      setStatus("同步失败: " + err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function doCheck() {
    setBusy(true);
    setStatus("正在检查黑苹果登录态 ...", "");
    try {
      const res = await sendNative({ action: "check" }, 45000);
      const sites = res.sites || {};
      const names = ["mira", "juejin", "zhihu", "bilibili", "x"];
      pillsEl.classList.remove("hidden");
      pillsEl.innerHTML = names.map((n) => {
        const on = Boolean(sites[n]);
        return `<span class="pill ${on ? "on" : ""}">${n}: ${on ? "已登录" : "未登录"}</span>`;
      }).join("");
      setStatus(`黑苹果在线 ${res.online}/${res.total} 站`, "ok");
    } catch (err) {
      setStatus("检查失败: " + err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.getAttribute("data-tab");
      document.getElementById("pane-sync").classList.toggle("hidden", target !== "sync");
      document.getElementById("pane-groups").classList.toggle("hidden", target !== "groups");
      document.getElementById("pane-workflows").classList.toggle("hidden", target !== "workflows");
      document.getElementById("pane-sites").classList.toggle("hidden", target !== "sites");
      document.getElementById("pane-history").classList.toggle("hidden", target !== "history");
      if (target !== "sync") refreshLedger();
    });
  });

  btnOpenNeeded.addEventListener("click", () => {
    const needed = [];
    siteGroups.forEach((g) => {
      g.sites.forEach((s) => {
        if (siteStatusClass(s.domain) !== "on") needed.push(s);
      });
    });
    if (needed.length) openSitesInGroup(needed, "待登录站点", "red");
  });

  btnOpenAllGroups.addEventListener("click", async () => {
    for (const g of siteGroups) {
      await openSitesInGroup(g.sites, g.name, g.color);
    }
  });

  btnAddSite.addEventListener("click", () => {
    const gid = addGroupSel.value;
    const name = (addNameInput.value || "").trim();
    const url = (addUrlInput.value || "").trim();
    const dom = extractRootDomain(url);
    if (!name || !dom) return;
    const g = siteGroups.find((x) => x.id === gid);
    if (g) {
      g.sites.push({ name, url, domain: dom });
      saveGroups();
      renderGroups();
      addNameInput.value = "";
      addUrlInput.value = "";
    }
  });

  if (btnExportGroups) {
    btnExportGroups.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(JSON.stringify(siteGroups, null, 2));
        updateBanner("ok", "已复制分组 JSON 到剪贴板");
      } catch (_) {
        updateBanner("err", "导出失败，请检查剪贴板权限");
      }
    });
  }

  if (btnImportGroups) {
    btnImportGroups.addEventListener("click", async () => {
      try {
        const raw = await navigator.clipboard.readText();
        const parsed = JSON.parse(raw);
        if (!Array.isArray(parsed) || !parsed.length) throw new Error("格式无效");
        siteGroups = parsed;
        saveGroups();
        renderGroups();
        updateBanner("ok", `已导入 ${parsed.length} 个分组`);
      } catch (err) {
        updateBanner("err", "导入失败：先复制合法分组 JSON");
      }
    });
  }

  btnResetGroups.addEventListener("click", () => {
    siteGroups = JSON.parse(JSON.stringify(DEFAULT_GROUPS));
    saveGroups();
    renderGroups();
  });

  if (btnSidePanel) {
    btnSidePanel.addEventListener("click", async () => {
      try {
        if (chrome.sidePanel && chrome.sidePanel.open) {
          const win = await chrome.windows.getCurrent();
          await chrome.sidePanel.open({ windowId: win.id });
          window.close();
        } else {
          updateBanner("err", "当前浏览器不支持侧边栏 API");
        }
      } catch (err) {
        updateBanner("err", "打开侧边栏失败: " + err.message);
      }
    });
  }

  if (btnSyncCli) {
    btnSyncCli.addEventListener("click", async () => {
      btnSyncCli.disabled = true;
      if (wfStatusEl) {
        wfStatusEl.className = "status";
        wfStatusEl.textContent = "正在安全同步 0600 凭据与 3TB 非敏感台账 ...";
      }
      try {
        const res = await sendNative({ action: "sync_cli" });
        const sc = (res.synced || []).length;
        const mc = (res.mirrored_3tb || []).length;
        if (wfStatusEl) {
          wfStatusEl.className = "status ok";
          wfStatusEl.textContent = `已同步 ${sc} 份 0600 凭据 · 3TB 镜像 ${mc} 份台账`;
        }
      } catch (err) {
        if (wfStatusEl) {
          wfStatusEl.className = "status err";
          wfStatusEl.textContent = "同步失败: " + err.message;
        }
      } finally {
        btnSyncCli.disabled = false;
      }
    });
  }

  if (alignToggle) {
    alignToggle.addEventListener("click", () => {
      if (alignBody) alignBody.classList.toggle("hidden");
    });
  }

  if (btnRefreshTabs) {
    btnRefreshTabs.addEventListener("click", async () => {
      btnRefreshTabs.textContent = "扫描中…";
      scanOpenTabs();
      await refreshLedger();
      const need = openDomains.filter((d) => siteStatusClass(d) !== "on").length;
      updateBanner("ok", `已刷新 ${openDomains.length} 个标签 · ${need} 站待同步`);
      btnRefreshTabs.textContent = "↻ 刷新";
    });
  }

  if (btnCheckRemoteTabs) {
    btnCheckRemoteTabs.addEventListener("click", async () => {
      if (!openDomains.length) scanOpenTabs();
      if (!openDomains.length) {
        updateBanner("err", "当前窗口没有可核对的网页标签");
        return;
      }
      btnCheckRemoteTabs.disabled = true;
      btnCheckRemoteTabs.textContent = "核对中…";
      updateBanner("run", `正在实测黑苹果 Profile 12 的 ${openDomains.length} 个站点 ...`);
      try {
        const res = await sendNative({ action: "check_domains", domains: openDomains }, 30000);
        remoteTabState = res.results || {};
        const missing = openDomains.filter((d) => !(remoteTabState[d] && remoteTabState[d].present));
        if (missing.length) selectedDomains = new Set(missing);
        renderOpenTabs();
        updateBanner("ok", `黑苹果实测：${res.present} 站已有 / ${res.missing} 站缺失`);
      } catch (err) {
        updateBanner("err", "查黑苹果失败: " + err.message);
      } finally {
        btnCheckRemoteTabs.disabled = false;
        btnCheckRemoteTabs.textContent = "查黑苹果";
      }
    });
  }

  if (btnSelectNeeded) {
    btnSelectNeeded.addEventListener("click", () => {
      const needed = openDomains.filter((d) => siteStatusClass(d) !== "on");
      selectedDomains = new Set(needed);
      renderOpenTabs();
      updateBanner(needed.length ? "run" : "ok", needed.length ? `已勾选 ${needed.length} 个待同步标签` : "当前标签均已同步");
    });
  }

  if (btnSelectAll) {
    btnSelectAll.addEventListener("click", () => {
      selectedDomains = new Set(openDomains);
      renderOpenTabs();
    });
  }

  if (btnSyncSelected) {
    btnSyncSelected.addEventListener("click", async () => {
      const doms = Array.from(selectedDomains);
      if (!doms.length) return;
      setBusy(true);
      setBadge("...", "#C3451C");
      setStatus(`正在同步已勾选的 ${doms.length} 个标签 ...`, "");
      try {
        const res = await sendNative({
          action: "sync",
          mode: "current",
          domain: doms.join(","),
          exclude: (excludeInput.value || "").trim()
        }, 120000);
        setStatus(syncSummaryText(res), "ok");
        setBadge("OK", "#246A3B");
        renderDetails(res.site_details || []);
        refreshLedger();
      } catch (err) {
        setStatus("同步失败: " + err.message, "err");
        setBadge("ERR", "#B3261E");
      } finally {
        setBusy(false);
      }
    });
  }

  siteSearch.addEventListener("input", () => renderSites(siteSearch.value));
  excludeInput.addEventListener("change", () => {
    chrome.storage.local.set({ exclude_domains: (excludeInput.value || "").trim() });
  });
  btnAlign.addEventListener("click", doAlign);
  btnCurrent.addEventListener("click", () => doSync("current"));
  btnAll.addEventListener("click", () => doSync("all"));
  btnCheck.addEventListener("click", doCheck);
  btnFullscreen.addEventListener("click", () => {
    chrome.tabs.create({ url: chrome.runtime.getURL("ledger.html") });
  });

  chrome.storage.local.get(["exclude_domains", "last_align", "last_banner"], (res) => {
    if (res && typeof res.exclude_domains === "string") {
      excludeInput.value = res.exclude_domains;
    }
    if (res && res.last_banner && res.last_banner.text) {
      updateBanner(res.last_banner.state || "", res.last_banner.text, res.last_banner.ts || "--:--:--");
    }
    if (res && res.last_align && !res.last_align.pending) {
      renderAlignResult(res.last_align);
    }
  });

  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    const tab = tabs && tabs[0];
    activeRootDomain = tab && tab.url ? extractRootDomain(tab.url) : "";
    if (activeRootDomain) {
      domainEl.textContent = activeRootDomain;
      btnCurrent.textContent = `同步 ${activeRootDomain} → 黑苹果`;
      btnCurrent.disabled = false;
    } else {
      domainEl.textContent = "非网页标签";
      btnCurrent.disabled = true;
    }
  });

  loadGroups();
  scanOpenTabs();
  refreshLedger();
})();
