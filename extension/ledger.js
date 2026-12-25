(function () {
  const HOST_NAME = "com.ego_cookie_sync";
  const btnSync = document.getElementById("btn-sync-now");
  const searchEl = document.getElementById("site-search");
  const siteTbody = document.getElementById("site-tbody");
  const histTbody = document.getElementById("hist-tbody");

  let allSites = [];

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

  function renderSites() {
    const q = (searchEl.value || "").trim().toLowerCase();
    const rows = allSites.filter((s) => !q || (s.domain || "").toLowerCase().includes(q));
    siteTbody.innerHTML = rows.map((s) => {
      let badge = '<span class="tag tag-ok">有效</span>';
      let dlTxt = `${s.days_left} 天`;
      if (s.session_only || s.days_left === null) {
        badge = '<span class="tag tag-gray">仅本次会话</span>';
        dlTxt = "-";
      } else if (s.days_left <= 7) {
        badge = `<span class="tag tag-warn">剩 ${s.days_left} 天</span>`;
      }
      return `<tr>
        <td class="mono">${s.domain}</td>
        <td>${badge}</td>
        <td>${s.injected} / ${s.injected + (s.failed || 0)}</td>
        <td class="mono">${s.expires_str}</td>
        <td>${dlTxt}</td>
        <td class="mono">${s.synced_at || ""}</td>
        <td>${s.sync_count || 1}</td>
      </tr>`;
    }).join("");
  }

  function renderHistory(history) {
    histTbody.innerHTML = (history || []).map((h) => {
      const modeLbl = h.mode === "current" ? "单站" : "全量";
      const sec = ((h.elapsed_ms || 0) / 1000).toFixed(1) + "s";
      const tags = (h.sites || []).slice(0, 10).map((x) => `<span class="chip">${x.domain} (${x.injected})</span>`).join("");
      const extra = (h.sites || []).length > 10 ? `<span class="chip">+${h.sites.length - 10} 站</span>` : "";
      return `<tr>
        <td class="mono">${h.ts || ""}</td>
        <td>${modeLbl}</td>
        <td>${h.site_count || 0} 站</td>
        <td>${h.injected || 0} / 失败 ${h.failed || 0}</td>
        <td>${sec}</td>
        <td><div class="chips">${tags}${extra}</div></td>
      </tr>`;
    }).join("");
  }

  async function loadLedger() {
    const d = await sendNative({ action: "ledger" });
    allSites = d.sites || [];
    document.getElementById("kpi-sites").textContent = d.total_sites || 0;
    document.getElementById("kpi-expiring").textContent = d.expiring_soon || 0;
    document.getElementById("kpi-runs").textContent = d.total_runs || 0;
    document.getElementById("kpi-updated").textContent = d.updated_at || "-";
    renderSites();
    renderHistory(d.history || []);
  }

  searchEl.addEventListener("input", renderSites);
  btnSync.addEventListener("click", async () => {
    btnSync.disabled = true;
    btnSync.textContent = "正在同步...";
    try {
      await sendNative({ action: "sync", mode: "all" });
      await loadLedger();
    } catch (e) {
      alert("同步失败: " + e.message);
    } finally {
      btnSync.disabled = false;
      btnSync.textContent = "立即全量同步";
    }
  });

  loadLedger();
})();
