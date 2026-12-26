const HOST_NAME = "com.tom.ego_sync";
const ALARM_NAME = "ego-sync-expiry-check";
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
    return (MULTI_PART_TLDS.has(last2) && parts.length >= 3) ? parts.slice(-3).join(".") : last2;
  } catch (_) {
    return "";
  }
}

function sendNative(payload) {
  return new Promise((resolve, reject) => {
    chrome.runtime.sendNativeMessage(HOST_NAME, payload, (resp) => {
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

function setBadge(text, color) {
  if (!chrome.action || !chrome.action.setBadgeText) return;
  chrome.action.setBadgeText({ text: text || "" });
  if (color && chrome.action.setBadgeBackgroundColor) {
    chrome.action.setBadgeBackgroundColor({ color });
  }
}

async function refreshExpiryBadge() {
  try {
    const d = await sendNative({ action: "ledger" });
    const exp = Number(d.expiring_soon || 0);
    if (exp > 0) {
      setBadge(String(exp), "#C3451C");
    } else {
      setBadge("", "#246A3B");
    }
  } catch (_) {
    setBadge("!", "#B3261E");
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: 30 });
  refreshExpiryBadge();
});

chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: 30 });
  refreshExpiryBadge();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm && alarm.name === ALARM_NAME) {
    refreshExpiryBadge();
  }
});

chrome.commands.onCommand.addListener(async (command) => {
  if (command !== "sync-current-site") return;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const dom = tab && tab.url ? extractRootDomain(tab.url) : "";
    if (!dom) return;
    setBadge("...", "#C3451C");
    const res = await sendNative({ action: "sync", mode: "current", domain: dom });
    setBadge("OK", "#246A3B");
    const lsPart = res.ls_origins ? ` + ${res.ls_origins} 站本地存储` : "";
    const failed = (res.verify_failed || []).filter(Boolean);
    chrome.storage.local.set({
      last_banner: {
        state: "ok",
        text: `快捷键已同步 ${dom} (${res.injected} 条 Cookie${lsPart})${failed.length ? " · ⚠ 未登录: " + failed.join(", ") : ""}`,
        ts: new Date().toTimeString().slice(0, 8)
      }
    });
  } catch (err) {
    setBadge("ERR", "#B3261E");
    chrome.storage.local.set({
      last_banner: {
        state: "err",
        text: `快捷键同步失败: ${err.message}`,
        ts: new Date().toTimeString().slice(0, 8)
      }
    });
  }
});
