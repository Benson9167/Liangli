// 量力 · 桌面置顶待办浮窗前端逻辑
(function () {
  const $ = (id) => document.getElementById(id);
  let lastStateStr = "";
  let doneExpanded = false;
  let busy = false;
  let toastTimer = null;
  let topmost = true;
  let failCount = 0;

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(msg, kind = "") {
    const el = $("wToast");
    el.textContent = msg;
    el.className = `w-toast ${kind}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.classList.add("hidden");
      syncHeight();
    }, 2200);
    syncHeight();
  }

  function syncHeight() {
    requestAnimationFrame(() => {
      const root = $("widgetRoot");
      if (!root) return;
      const h = Math.max(290, Math.min(560, Math.ceil(root.getBoundingClientRect().height)));
      window.pywebview?.api?.resize_height?.(h);
    });
  }

  function renderCatAvatar(catState) {
    const box = $("catMiniAvatar");
    if (!box) return;
    if (typeof window.renderLiangliCat === "function" && catState) {
      box.innerHTML = window.renderLiangliCat(catState);
    } else {
      box.innerHTML = `<img src="/cat-icon.png" alt="量力小猫" />`;
    }
  }

  function renderPayload(data) {
    if (!data || !data.ok) return;
    const s = data.state;
    const m = data.metrics;
    document.documentElement.dataset.theme = s.theme === "dark" ? "dark" : "warm";

    renderCatAvatar(m.cat?.state);
    $("catMoodSub").textContent = m.cat?.label || "戴耳机开干猫";

    const rem = m.remaining_cap_minutes ?? 0;
    const pill = $("loadPill");
    if (m.urgent_undone_count > 0 || m.is_overloaded) {
      pill.className = "load-pill bad";
      pill.textContent = rem < 0 ? `急 ${m.urgent_undone_count} · 超 ${-rem}m` : `急 ${m.urgent_undone_count} · 余 ${rem}m`;
    } else if (m.today_count > 0 && m.undone_count === 0) {
      pill.className = "load-pill ok";
      pill.textContent = "今日全清 ✓";
    } else if (m.is_full) {
      pill.className = "load-pill bad";
      pill.textContent = "已满载";
    } else {
      pill.className = m.planned_pct >= 80 ? "load-pill warn" : "load-pill ok";
      pill.textContent = `余 ${rem}m · ${Math.round(m.active_pct || 0)}%`;
    }

    $("bwText").textContent = `带宽 ${m.planned_minutes}m / ${m.daily_cap_minutes}m`;
    $("doneText").textContent = `已完成 ${m.done_count}/${m.today_count}`;
    const fill = $("meterFill");
    fill.style.width = `${Math.min(100, Math.max(0, m.planned_pct || 0))}%`;
    fill.className = `meter-fill ${m.is_full ? "bad" : m.planned_pct >= 80 ? "warn" : "ok"}`;

    window.pywebview?.api?.update_tray_tip?.(
      m.undone_count > 0
        ? `量力 · 待办 ${m.undone_count} 项 · 余 ${Math.max(0, rem)}m`
        : "量力 · 今日待办已清空 ✓"
    );

    const todayTasks = (s.tasks || []).filter((t) => t.pool === "today");
    const undone = todayTasks
      .filter((t) => !t.done)
      .sort((a, b) => (a.urgent === b.urgent ? (a.order || 0) - (b.order || 0) : a.urgent ? -1 : 1));
    const done = todayTasks.filter((t) => t.done);

    const listEl = $("taskList");
    let html = "";
    if (!todayTasks.length) {
      html = `<div class="empty-box">今天还没排任务<br/>在下方记一条，或点右上打开工作台</div>`;
    } else if (!undone.length) {
      html = `<div class="empty-box boss">😎 今日全部清零，直接收工！</div>`;
    } else {
      html = undone.map((t) => taskCardHtml(t, false)).join("");
    }

    if (done.length) {
      const showDone = doneExpanded || !undone.length;
      html += `<button type="button" class="done-toggle ${showDone ? "" : "collapsed"}" id="doneToggleBtn">
        <svg class="ico"><use href="#w-chev"/></svg>已完成 (${done.length})
      </button>`;
      if (showDone) {
        html += done.map((t) => taskCardHtml(t, true)).join("");
      }
    }

    listEl.innerHTML = html;
    syncHeight();
  }

  function taskCardHtml(t, isDone) {
    const urg = t.urgent && !isDone;
    const ai = isDone && t.done_by === "ai";
    return `
      <div class="task-card ${urg ? "urgent" : ""} ${isDone ? "done" : ""}" data-id="${escapeHtml(t.id)}">
        <span class="chk-circle" aria-hidden="true"><svg class="ico"><use href="#w-check"/></svg></span>
        <div class="task-body">
          <div class="task-title">${urg ? '<span class="urg-tag">急</span>' : ""}${escapeHtml(t.title)}</div>
          <div class="task-meta">
            <span class="meta-chip">${t.minutes || 30}m</span>
            ${t.category ? `<span class="meta-chip">${escapeHtml(t.category)}</span>` : ""}
            ${ai ? `<span class="meta-chip ai"><svg class="ico"><use href="#w-bot"/></svg>AI 完成</span>` : ""}
          </div>
        </div>
      </div>
    `;
  }

  async function pollState(force = false) {
    if (busy) return;
    try {
      const data = await fetch("/api/state?from=widget", { cache: "no-store", signal: AbortSignal.timeout(3000) }).then((r) => r.json());
      if (!data || !data.ok) return;
      failCount = 0;
      const sig = JSON.stringify(data.state);
      if (force || sig !== lastStateStr) {
        lastStateStr = sig;
        renderPayload(data);
      }
      const flags = await window.pywebview?.api?.get_ui_flags?.();
      if (flags && typeof flags.topmost === "boolean" && flags.topmost !== topmost) {
        topmost = flags.topmost;
        $("pinBtn")?.classList.toggle("active", topmost);
      }
    } catch (_) {
      failCount += 1;
      if (failCount >= 2) {
        $("loadPill").className = "load-pill bad";
        $("loadPill").textContent = "未连接";
      }
    }
  }

  async function toggleTask(id) {
    if (busy || !id) return;
    busy = true;
    try {
      const data = await fetch(`/api/tasks/${encodeURIComponent(id)}/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ actor: "user" }),
      }).then((r) => r.json());
      if (data && data.ok) {
        lastStateStr = JSON.stringify(data.state);
        renderPayload(data);
      } else {
        showToast("更新失败，请重试", "err");
      }
    } catch (_) {
      showToast("本机服务连接异常", "err");
    } finally {
      busy = false;
    }
  }

  async function quickAdd(title) {
    if (busy || !title) return;
    busy = true;
    $("quickInput").disabled = true;
    try {
      const data = await fetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          minutes: 30,
          category: "其他",
          pool: "today",
          auto_backlog: true,
          actor: "user",
        }),
      }).then((r) => r.json());
      if (data && data.ok) {
        $("quickInput").value = "";
        lastStateStr = JSON.stringify(data.state);
        renderPayload(data);
        const pool = data.task?.pool;
        showToast(pool === "backlog" ? "今日已满载，已自动存入蓄水池" : "已排入今日执行台 (30m)", "ok");
      } else {
        showToast(data?.error || "添加失败", "err");
      }
    } catch (_) {
      showToast("添加失败，请检查本机服务", "err");
    } finally {
      busy = false;
      $("quickInput").disabled = false;
      $("quickInput").focus();
    }
  }

  function bindEvents() {
    $("taskList").addEventListener("click", (e) => {
      const toggleBtn = e.target.closest("#doneToggleBtn");
      if (toggleBtn) {
        doneExpanded = !doneExpanded;
        pollState(true);
        return;
      }
      const card = e.target.closest(".task-card[data-id]");
      if (card) toggleTask(card.dataset.id);
    });

    $("quickForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const val = $("quickInput").value.trim();
      if (val) quickAdd(val);
    });

    $("pinBtn").addEventListener("click", async () => {
      const res = await window.pywebview?.api?.toggle_topmost?.();
      if (res && typeof res.topmost === "boolean") {
        topmost = res.topmost;
        $("pinBtn").classList.toggle("active", topmost);
        showToast(topmost ? "已开启桌面置顶" : "已取消置顶");
      }
    });

    $("alphaBtn").addEventListener("click", async () => {
      const res = await window.pywebview?.api?.cycle_alpha?.();
      if (res && res.alpha) {
        showToast(`透明度 ${Math.round(res.alpha * 100)}%`);
      }
    });

    $("expandBtn").addEventListener("click", () => {
      window.pywebview?.api?.open_workbench?.();
    });

    $("minBtn").addEventListener("click", () => {
      window.pywebview?.api?.hide_to_tray?.();
    });

    $("quitBtn").addEventListener("click", () => {
      window.pywebview?.api?.hide_to_tray?.();
    });

    $("dragZone").addEventListener("mousedown", (e) => {
      if (e.button === 0) {
        e.preventDefault();
        window.pywebview?.api?.start_drag?.();
      }
    });

    $("dragZone").addEventListener("mouseup", () => {
      setTimeout(() => window.pywebview?.api?.save_position?.(), 100);
    });
  }

  window.syncPinState = function (isTopmost) {
    topmost = Boolean(isTopmost);
    $("pinBtn")?.classList.toggle("active", topmost);
  };

  bindEvents();
  pollState(true);
  setInterval(() => pollState(false), 2000);
})();
