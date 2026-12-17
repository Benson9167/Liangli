// 量力（Liangli）前端交互与人机双向 2s 实时同步引擎
(function () {
  let appState = null;
  let appMetrics = null;
  let writing = false, polling = false, revision = 0, floatTimer;
  let todayFilter = "all";
  let backlogCatFilter = "全部";
  let pendingFuseAction = null;

  const $ = (id) => document.getElementById(id);

  function fmtHours(mins) {
    return (mins / 60).toFixed(1);
  }

  function fmtTimeShort(iso) {
    if (!iso) return "";
    const m = iso.match(/T(\d{2}:\d{2})/);
    return m ? m[1] : iso.slice(11, 16);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(msg, variant = "") {
    const stack = $("toastStack");
    const el = document.createElement("div");
    el.className = `toast ${variant}`;
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, 2800);
  }

  function celebrateHeal(text, isBoss = false) {
    const particles = $("catParticles");
    const icons = isBoss ? ["🎉", "✨", "🏆", "⭐", "😎", "💛"] : ["✨", "💚", "⭐", "🐾", "🎉"];
    for (let i = 0; i < (isBoss ? 14 : 8); i++) {
      const sp = document.createElement("span");
      sp.className = "particle";
      sp.textContent = icons[i % icons.length];
      const angle = (Math.PI * 2 * i) / (isBoss ? 14 : 8) + (Math.random() - 0.5) * 0.4;
      const dist = 52 + Math.random() * 48;
      sp.style.setProperty("--dx", `${Math.cos(angle) * dist}px`);
      sp.style.setProperty("--dy", `${Math.sin(angle) * dist - 12}px`);
      sp.style.setProperty("--rot", `${(Math.random() - 0.5) * 80}deg`);
      particles.appendChild(sp);
      setTimeout(() => sp.remove(), 1000);
    }

    floatFeedback(text);
  }

  function floatFeedback(text) {
    const feedback = $("catFloatFeedback");
    feedback.innerHTML = `<span class="heal-pop">${escapeHtml(text)}</span>`;
    clearTimeout(floatTimer);
    floatTimer = setTimeout(() => {
      feedback.innerHTML = "";
    }, 1550);
  }


  const icon = name => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;
  const pct = f => Math.round(f * 100) + "%";
  const currentDay = () => new Date(appMetrics.today_date + "T12:00:00Z").getUTCDay() || 7;
  const taskUrl = (id, action) => `/api/tasks/${encodeURIComponent(id)}/${action}`;
  const courseUrl = (id, action) => `/api/courses/${encodeURIComponent(id)}/${action}`;

  function connection(ok) {
    $("syncPill").classList.toggle("offline", !ok);
    $("syncText").textContent = ok ? "本机实时同步" : "本机连接中断";
  }

  function syncWidgetBtn(isOpen) {
    const btn = $("floatWidgetBtn");
    if (!btn) return;
    btn.classList.toggle("active", Boolean(isOpen));
    btn.setAttribute("aria-pressed", Boolean(isOpen) ? "true" : "false");
    const span = btn.querySelector("span");
    if (span) span.textContent = isOpen ? "浮窗已开" : "桌面浮窗";
  }

  function applyPayload(data) {
    const {state, metrics} = data;
    if ("widget_open" in data) syncWidgetBtn(Boolean(data.widget_open));
    const previous = appState;
    appState = state;
    appMetrics = metrics;
    renderAll();
    if (!previous) return;
    const justDone = state.tasks.filter(t => t.pool === "today" && t.done &&
      !previous.tasks.some(x => x.id === t.id && x.done));
    const ai = justDone.filter(t => t.done_by === "ai");
    if (ai.length) {
      celebrateHeal("AI 完成 · 回血！", metrics.cat.state === "boss");
      showToast(`AI 已帮你完成 ${ai.length} 项任务`, "ai");
    } else if (!writing && justDone.length) {
      celebrateHeal("已同步最新进度", metrics.cat.state === "boss");
    }
  }

  // 旧的轮询响应不能覆盖写入。时间戳只精确到秒，比较完整状态以捕获同秒的 AI 打勾。
  async function refreshState() {
    if (writing || polling) return;
    polling = true;
    const start = revision;
    try {
      const data = await fetch("/api/state", {cache:"no-store", signal:AbortSignal.timeout(5000)}).then(r => r.json());
      if (revision !== start) return;
      if (!data.ok) throw new Error("读取失败");
      connection(true);
      syncWidgetBtn(Boolean(data.widget_open));
      if (JSON.stringify(data.state) !== JSON.stringify(appState)) applyPayload(data);
    } catch (err) {
      if (revision === start) connection(false);
      if (!(err instanceof TypeError || err instanceof DOMException)) console.error(err);
    } finally {
      polling = false;
    }
  }

  async function post(path, body = {}) {
    if (writing || !appState) return null;
    writing = true;
    revision++;
    try {
      const res = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...body, actor:"user"}), signal:AbortSignal.timeout(8000)});
      const data = await res.json();
      connection(true);
      if (data.ok) applyPayload(data);
      else if (data.code !== "CAPACITY_FULL") {
        showToast(data.error || "操作失败", "red");
        return null;
      }
      return data;
    } catch (err) {
      connection(false);
      showToast("未能确认操作结果，请检查本机连接和最新状态。","red");
      if (!(err instanceof TypeError || err instanceof DOMException)) console.error(err);
      return null;
    } finally {
      writing = false;
    }
  }

  const shell = document.querySelector(".app-shell");
  let returnFocus;
  function openModal(id) {
    const modal = $(id);
    if (!modal.classList.contains("hidden")) return;
    if (!shell.inert) returnFocus = document.activeElement;
    shell.inert = true;
    modal.classList.remove("hidden");
    modal.setAttribute("aria-label", modal.querySelector("h3").textContent);
    (modal.querySelector("input:not([type=hidden])") || modal.querySelector("button")).focus();
  }

  function closeModal(id) {
    $(id).classList.add("hidden");
    if (id === "fuseModal") pendingFuseAction = null;
    shell.inert = !!document.querySelector(".modal-backdrop:not(.hidden)");
    if (!shell.inert) returnFocus?.focus({preventScroll:true});
  }
  function populateCategorySelects(categories) {
    const selects = [$("quickCategorySelect"), $("backlogCatSelect"), $("urgentCatSelect"), $("editCatSelect")];
    selects.forEach((sel) => {
      if (!sel) return;
      const prev = sel.value;
      sel.innerHTML = categories
        .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
        .join("");
      if (prev && categories.includes(prev)) sel.value = prev;
    });
  }


  function renderAll() {
    const m = appMetrics, s = appState;
    document.documentElement.dataset.theme = s.theme;
    $("themeToggleBtn").innerHTML = s.theme === "dark" ? icon("sun")+"奶油暖阳" : icon("moon")+"深夜专注";
    populateCategorySelects(s.categories);
    $("todayDateBadge").textContent = `${m.today_date.replaceAll("-", ".")}  周${"日一二三四五六日"[currentDay()]}`;
    $("courseWeekBadge").textContent = m.semester_week > 0 ? `第 ${m.semester_week} 周` : "";
    if (!$("heroCard").classList.contains("state-"+m.cat.state)) {
      $("heroCard").className = `hero-card state-${m.cat.state}`;
      $("catSvgWrap").innerHTML = window.renderLiangliCat(m.cat.state);
    }
    $("catStateBadge").textContent = m.cat.label;
    $("activeLoadBadge").textContent = m.cat.state === "boss" ? "今日全清 ✓" : `剩余负载 ${Math.round(m.active_pct)}%`;
    $("catBubble").textContent = m.cat.mood;
    const base = m.base_cap_minutes, cost = m.course_active_bandwidth_minutes;
    $("capSummaryText").innerHTML = `${fmtHours(m.daily_cap_minutes)}<small>h</small>`;
    $("capMinutes").textContent = `(${m.daily_cap_minutes}m)`;
    $("baseBudget").innerHTML = `总精力 <b>${base}m</b>`;
    $("classCost").innerHTML = `上课折算 <b>${cost}m</b>`;
    $("floorHint").classList.toggle("hidden", base-cost >= 60);
    $("capSavedBadge").classList.toggle("hidden", !m.course_skipped_count);
    $("capSavedBadge").textContent = `已翘释放 +${m.course_skipped_bandwidth_minutes}m`;
    $("capMinusBtn").disabled = base <= 90;
    $("capPlusBtn").disabled = base >= 720;
    $("presetBtns").innerHTML = s.presets.map((p,i) =>
      `<button aria-pressed="${base===p.minutes}" data-cap="${p.minutes}" title="${escapeHtml(p.label)} · 总精力 ${p.minutes}m">
      ${icon(["leaf","sun","bolt"][i])}${escapeHtml(p.label.split("/")[0].replace(/日$/,""))} ${fmtHours(p.minutes)}h</button>`).join("");

    const over = m.is_overloaded, rem = m.remaining_cap_minutes;
    const tone = m.is_full ? "locked" : m.planned_pct >= 80 ? "warn" : "ok";
    $("bandwidthFill").className = $("fuseStatusPill").className = tone;
    $("plannedRatioText").textContent = `${m.planned_minutes}m / ${m.daily_cap_minutes}m`;
    $("plannedPct").textContent = `${m.planned_pct}%`;
    $("bandwidthFill").style.width = `${Math.min(100,m.planned_pct)}%`;
    $("fuseStatusPill").textContent = over ? `超载 ${-rem}m` : m.is_full ? "已满载 · 熔断" :
      `${tone==="warn" ? "临近上限" : m.planned_pct >= 55 ? "节奏适中" : "带宽充裕"} · 余 ${rem}m`;
    $("undoneSubText").textContent = `待完成 ${m.undone_count} 项 · ${m.undone_minutes}m`;
    $("fuseHintText").textContent = m.is_full ? "普通任务需换位或存入蓄水池" : "满载后仅急事可插队";
    $("doneSummaryText").textContent = `${m.done_count} / ${m.today_count} 项 · ${fmtHours(m.done_minutes)}h`;
    $("userDonePill").textContent = `我 ${m.user_done_count}`;
    $("aiDonePill").textContent = `AI ${m.ai_done_count}`;
    $("achievementFill").style.width = `${Math.min(100,m.done_pct)}%`;
    $("achievementFill").parentNode.title = `按已完成时长计算 · ${m.done_pct}%`;
    $("urgentBanner").classList.toggle("hidden", !m.urgent_undone_count);
    $("urgentBannerTitle").textContent = `${m.urgent_undone_count} 项急事待处理`;
    $("urgentBannerSub").textContent = over ? `已超出可用带宽 ${-rem}m` : "急事已置顶";
    $("urgentBumpNowBtn").classList.toggle("hidden", !over || !m.bump_candidates.length);
    renderCourses();
    renderToday();
    renderBacklog();
    renderBottomStrip();
    if (!$("weekScheduleModal").classList.contains("hidden")) openWeekScheduleModal();
  }

  const modeIcon = f => icon(f < .4 ? "phone" : f < .7 ? "headphones" : "brain");
  function nextFactor(c) {
    const modes = appState.course_load_modes;
    const next = modes.find(x => x.factor > c.effective_load_factor) || modes[0];
    return next.factor === appMetrics.course_load_factor ? null : next.factor;
  }

  function renderCourses() {
    const m = appMetrics, courses = appState.today_courses;
    const custom = courses.some(c => c.load_factor != null);
    $("loadLabel").textContent = custom ? "切换将重置单课" : "上课耗电";
    $("loadModes").innerHTML = appState.course_load_modes.map(mode =>
      `<button data-factor="${mode.factor}" aria-pressed="${m.course_load_factor===mode.factor}" title="${escapeHtml(mode.desc)}${custom ? " · 点击将重置单课" : ""}">
        ${modeIcon(mode.factor)}${escapeHtml(({chill:"玩手机",normal:"半听",hardcore:"认真"})[mode.id] || mode.label)} ${pct(mode.factor)}</button>`).join("");
    $("courseUsedPill").innerHTML = `${courses.length} 节 · 原 ${m.course_total_minutes}m → <b>占 ${m.course_active_bandwidth_minutes}m</b>`;
    $("courseSavedPill").textContent = courses.length ? `折算少扣 ${m.course_saved_by_discount_minutes}m` : "";
    $("courseUsedPill").title = `全勤折算 ${m.course_total_bandwidth_minutes}m，已翘 ${m.course_skipped_count} 节，释放 ${m.course_skipped_bandwidth_minutes}m`;
    $("courseSavedPill").title = `未翘课程 ${m.course_active_minutes}m − 实际占用 ${m.course_active_bandwidth_minutes}m`;
    $("coursesGrid").innerHTML = courses.map(c => {
      const f = c.effective_load_factor, bw = c.bandwidth_minutes, id = escapeHtml(c.id);
      const next = nextFactor(c);
      const tip = `${c.load_factor == null ? "跟随全局" : "单课设置"}，点击${next == null ? "恢复跟随全局" : "切至 "+pct(next)}`;
      return `<article class="course-card ${c.skipped ? "is-skipped" : ""}">
        <div class="course-top"><time>${escapeHtml(c.start)} – ${escapeHtml(c.end)}</time><span>${c.minutes}m</span>
        ${c.custom ? `<button data-course-action="delete" data-id="${id}" title="移除临时课程">×</button>` : ""}</div>
        <h3>${escapeHtml(c.title)}</h3>
        <div class="course-meta">${icon("pin")}${escapeHtml([c.location,c.teacher].filter(Boolean).join(" · ") || "地点待定")}</div>
        <div class="course-foot">
          ${c.skipped ? `<b>${icon("check")} 已翘 · +${bw}m</b>` :
            `<button class="factor ${c.load_factor == null ? "" : "custom"}" data-course-action="factor" data-id="${id}" title="${tip}">
              ${modeIcon(f)}${pct(f)} · 占 ${bw}m</button>`}
          <button class="skip" data-course-action="skip" data-id="${id}">${c.skipped ? icon("undo")+"恢复上课" : icon("run")+`翘课 · 释放 ${bw}m`}</button>
        </div></article>`;
    }).join("") || `<div class="empty-state">今天没有排课，可用全部精力安排任务。</div>`;
  }

  // 与 core.calc_course_bandwidth 一致，逐节取最接近的 5m，恰好一半取偶数。
  function estimate(minutes, factor) {
    if (!minutes || !factor) return 0;
    const steps = minutes * factor / 5, n = Math.floor(steps);
    return Math.max(1, steps-n === .5 ? n+n%2 : Math.round(steps)) * 5;
  }
  function openWeekScheduleModal() {
    if (!appState || !appMetrics) return;
    const sched = appState.weekly_schedule || [];
    const curWeek = appMetrics.semester_week || 0;
    const todayIso = currentDay();
    $("weekScheduleTitle").textContent = curWeek > 0 ? `本周课表 · 第 ${curWeek} 周` : "本学期每周课表";
    $("weekNote").textContent = `今天按实际安排计算，含临时课、单课设置和翘课。其余日期按「${appMetrics.course_load_label} ${appMetrics.course_load_pct}%」逐节估算。`;
    const dayNames = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"];
    const html = [1, 2, 3, 4, 5, 6, 7]
      .map((wd) => {
        const items = wd === todayIso ? appState.today_courses : sched
          .filter((c) => Number(c.weekday) === wd && (!c.weeks?.length || curWeek <= 0 || c.weeks.includes(curWeek)))
          .sort((a, b) => (a.start || "").localeCompare(b.start || ""));
        const totalMin = items.reduce((acc, x) => acc + Number(x.minutes || 0), 0);
        const energy = wd === todayIso ? appMetrics.course_active_bandwidth_minutes :
          items.reduce((sum,c) => sum + estimate(c.minutes,appMetrics.course_load_factor),0);
        const body =
          items.length === 0
            ? `<div class="task-note">无固定课程</div>`
            : items
                .map(
                  (c) => `
                  <div class="week-day-item">
                    <span><strong>${escapeHtml(c.start)}–${escapeHtml(c.end)}</strong> · ${escapeHtml(c.title)}${c.skipped ? "（已翘）" : ""}</span>
                    <span class="cat-tag">${c.minutes}m · ${escapeHtml(c.location || "")}</span>
                  </div>`
                )
                .join("");
        return `
          <div class="week-day-box ${wd === todayIso ? "is-today" : ""}">
            <div class="week-day-head">
              <span>${dayNames[wd]}${wd === todayIso ? "（今天）" : ""}</span>
              <span class="sub-stat">${items.length > 0 ? `${items.length} 节 · 原 ${totalMin}m → ${wd === todayIso ? "占" : "约占"} ${energy}m` : "自由日"}</span>
            </div>
            <div class="week-day-items">${body}</div>
          </div>`;
      })
      .join("");
    $("weekScheduleBody").innerHTML = html;
    openModal("weekScheduleModal");
  }

  function renderToday() {
    const allToday = (appState.tasks || [])
      .filter((t) => t.pool === "today")
      .sort((a, b) => {
        if (Boolean(a.done) !== Boolean(b.done)) return a.done ? 1 : -1;
        if (Boolean(a.urgent) !== Boolean(b.urgent)) return a.urgent ? -1 : 1;
        return (a.order || 0) - (b.order || 0);
      });

    $("todayCountBadge").textContent = `${allToday.length} 项`;

    let filtered = allToday;
    if (todayFilter === "undone") filtered = allToday.filter((t) => !t.done);
    else if (todayFilter === "done") filtered = allToday.filter((t) => t.done);
    else if (todayFilter === "ai") filtered = allToday.filter((t) => t.done && t.done_by === "ai");


    $("todayEmptyState").classList.toggle("hidden", !!filtered.length);
    $("todayEmptyState").textContent = allToday.length ? "此筛选下没有任务" : "从蓄水池挑一件，或直接添加今天的任务。";
    $("todayTableBody").innerHTML = filtered.map(t => {
      const ai = t.done && t.done_by === "ai";
      const status = t.done ? `${icon(ai ? "bot" : "person")}${ai ? "AI 已完成" : "我已勾"} ${escapeHtml(fmtTimeShort(t.done_at))}` : "待办";
      return `<li class="task ${t.done ? "is-done" : t.urgent ? "is-urgent" : ""}">
        <button class="check-btn ${ai ? "by-ai" : ""}" data-action="toggle" data-id="${escapeHtml(t.id)}" role="checkbox" aria-checked="${!!t.done}" aria-label="${escapeHtml(t.title)}" title="${t.done ? "恢复待办" : "打勾完成"}">${icon("check")}</button>
        <div class="task-copy"><div>${urgentTag(t)}<span class="task-name">${escapeHtml(t.title)}</span></div>
          <div class="task-note">${categoryTag(t)} ${escapeHtml(t.note)}</div>
        </div>
        <span class="min-pill">${t.minutes}m</span>
        <span class="sync-badge ${ai ? "ai-done" : t.done ? "user-done" : "pending"}">${status}</span>
        <div class="row-ops">${ops(t,true)}</div>
      </li>`;
    }).join("");
  }

  function urgentTag(t) {
    return t.urgent ? `<span class="urgent-tag">急事</span>` : "";
  }
  function categoryTag(t) {
    const i = appState.categories.indexOf(t.category);
    return `<span class="cat-tag" data-color="${i%5}">${escapeHtml(t.category || "其他")}</span>`;
  }
  function ops(t, today = false) {
    const button = (action,name,title) => `<button data-action="${action}" data-id="${escapeHtml(t.id)}" title="${title}" aria-label="${title}">${icon(name)}</button>`;
    return (today ? button("to-backlog","undo","挪回蓄水池") : "") + button("edit","edit","编辑任务") + button("delete","trash","删除任务");
  }
  function renderBacklog() {
    const allBacklog = (appState.tasks || [])
      .filter((t) => t.pool !== "today")
      .sort((a, b) => (a.order || 0) - (b.order || 0));

    $("backlogCountBadge").textContent = `${allBacklog.length} 项`;
    $("backlogHoursBadge").textContent = `共 ${fmtHours(appMetrics.backlog_minutes)}h`;

    // 分类筛选按钮
    const cats = ["全部", ...new Set(allBacklog.map((t) => t.category || "其他"))];
    if (!cats.includes(backlogCatFilter)) backlogCatFilter = "全部";
    const filterWrap = $("backlogCatFilters");
    filterWrap.innerHTML = cats
      .map(
        (c) =>
          `<button type="button" class="cat-filter-btn ${backlogCatFilter === c ? "active" : ""}" data-cat="${escapeHtml(c)}">${escapeHtml(c)}</button>`
      )
      .join("");
    filterWrap.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        backlogCatFilter = btn.dataset.cat;
        renderBacklog();
      });
    });

    const visible =
      backlogCatFilter === "全部"
        ? allBacklog
        : allBacklog.filter((t) => (t.category || "其他") === backlogCatFilter);

    const listEl = $("backlogList");
    if (visible.length === 0) {
      listEl.innerHTML = `<div class="empty-state">蓄水池里还没有任务。</div>`;
      return;
    }


    listEl.innerHTML = visible.map(t => {
      const fits = t.minutes <= appMetrics.remaining_cap_minutes;
      const blocked = !fits && !t.urgent;
      return `<article class="backlog-card">
        <div class="backlog-top"><strong>${urgentTag(t)}${escapeHtml(t.title)}</strong><span class="min-pill">${t.minutes}m</span></div>
        ${t.note ? `<div class="task-note">${escapeHtml(t.note)}</div>` : ""}
        <div class="backlog-bottom">${categoryTag(t)}
          <div class="row-ops">
            <button class="pull-btn ${blocked ? "blocked" : ""}" data-action="pull-today" data-id="${escapeHtml(t.id)}">${blocked ? icon("swap")+"余量不足 · 换位" : t.urgent ? icon("flag")+"急事插队" : icon("arrow")+"排进今天"}</button>
            ${ops(t)}
          </div>
        </div></article>`;
    }).join("");
  }
  function renderBottomStrip() {
    const logs = (appState.activity_log || []).slice(0, 6);
    $("activityLogList").innerHTML =
      logs.length === 0
        ? `<li>暂无记录</li>`
        : logs
            .map(
              (item) => `
            <li>
              <span class="activity-time">${fmtTimeShort(item.at)}</span>
              <span>${escapeHtml(item.summary)}</span>
            </li>`
            )
            .join("");

    const hist = (appState.history || []).slice(0, 5);
    $("historyList").innerHTML =
      hist.length === 0
        ? `<div class="task-note">收工结账后，这里会记录每天完成的任务和用时。</div>`
        : hist
            .map(
              (h) => `
            <div class="history-item">
              <strong>${escapeHtml(h.date)}</strong>
              <span>完成 ${h.done_count} 项 · ${fmtHours(h.done_minutes)}h / ${fmtHours(h.cap_minutes)}h${h.saved_course_bandwidth_minutes ? ` · 翘课释放 ${h.saved_course_bandwidth_minutes}m` : ""}</span>
            </div>`
            )
            .join("");
  }

  // 触发满载熔断弹窗
  function showFuseModal(errorMsg, retryPayload) {
    pendingFuseAction = retryPayload;
    $("fuseModalMsg").textContent = errorMsg;
    const candidates = (appMetrics && appMetrics.bump_candidates) || [];
    const swapBox = $("fuseSwapSection");
    const swapList = $("fuseSwapList");

    if (candidates.length > 0) {
      swapBox.classList.remove("hidden");
      swapList.innerHTML = candidates
        .map(
          (c) => `
          <div class="swap-row">
            <div>
              <strong>${escapeHtml(c.title)}</strong>
              <span class="cat-tag">${c.minutes}m · ${escapeHtml(c.category)}</span>
            </div>
            <button type="button" class="btn btn-soft" data-swap-out="${escapeHtml(c.id)}">挪去蓄水池</button>
          </div>`
        )
        .join("");
      swapList.querySelectorAll("[data-swap-out]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const outId = btn.dataset.swapOut;
          const act = pendingFuseAction;
          if (!act || !await moveTask(outId, "backlog", false, true)) return;
          closeModal("fuseModal");
          if (act.type === "add") await submitNewTask(act.payload);
          else await moveTask(act.id, "today");
        });
      });
    } else {
      swapBox.classList.add("hidden");
    }

    // 如果是蓄水池拖进今天触发的，不需要「放回蓄水池」按钮重复存在
    $("fuseToBacklogBtn").classList.toggle("hidden", retryPayload.type === "move");
    openModal("fuseModal");
  }

  function showBumpModal() {
    const candidates = (appMetrics && appMetrics.bump_candidates) || [];
    if (candidates.length === 0) return;
    const over = Math.max(0, appMetrics.planned_minutes - appMetrics.daily_cap_minutes);
    $("bumpModalMsg").textContent = `今日已排 ${appMetrics.planned_minutes}m，超出 ${over}m。选择一项普通任务退回蓄水池。`;
    const list = $("bumpCandidateList");
    list.innerHTML = candidates
      .map(
        (c) => `
        <div class="swap-row">
          <div>
            <strong>${escapeHtml(c.title)}</strong>
            <span class="cat-tag">${c.minutes}m · ${escapeHtml(c.category)}</span>
          </div>
          <button type="button" class="btn btn-primary" data-bump-id="${escapeHtml(c.id)}">挪去蓄水池腾位</button>
        </div>`
      )
      .join("");
    list.querySelectorAll("[data-bump-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!await moveTask(btn.dataset.bumpId, "backlog")) return;
        closeModal("bumpModal");
      });
    });
    openModal("bumpModal");
  }

  async function submitNewTask(payload) {
    const {fromQuick, ...body} = payload;
    const data = await post("/api/tasks", body);
      if (!data) return false;
    if (!data.ok && data.code === "CAPACITY_FULL") {
      showFuseModal(data.error, { type: "add", payload });
      return false;
    }
    if (!data.ok) {
      showToast(data.error || "添加失败", "red");
      return false;
    }

    if (fromQuick && $("quickTitleInput").value.trim() === payload.title) {
      $("quickTitleInput").value = "";
      $("quickUrgentCheck").checked = false;
    }
    if (payload.urgent && payload.pool === "today") {
      showToast(`🚨 急事红牌已插队「${payload.title}」`, "red");
      if (data.need_bump_prompt) showBumpModal();
    } else if (payload.pool === "backlog") {
      showToast(`📦 已暂存至待办蓄水池「${payload.title}」`);
    } else {
      showToast(`✅ 已排进今天「${payload.title}」(${payload.minutes}m)`, "mint");
    }
    return true;
  }

  async function toggleTask(id) {
    const task = (appState.tasks || []).find((t) => t.id === id);
    const data = await post(taskUrl(id,"toggle"), { actor: "user" });
      if (!data) return false;
    if (!data.ok) return showToast(data.error || "操作失败", "red");

    if (data.task.done) {
      const isBoss = appMetrics.cat.state === "boss";
      celebrateHeal(
        isBoss ? "今日全清！" : `💚 回血 +${task ? task.minutes : 0}m！`,
        isBoss
      );
      showToast(
        isBoss ? "🏆 今日任务全部拿下！墨镜收工大佬猫上线！" : `✅ 已打勾完成，进度已写入本机`,
        "mint"
      );
    } else {
      showToast("已恢复为待办");
    }
  }

  async function moveTask(id, toPool, forceUrgent = false, quiet = false) {
    const data = await post(taskUrl(id,"move"), { to: toPool, actor: "user", force_urgent: forceUrgent });
      if (!data) return false;
    if (!data.ok && data.code === "CAPACITY_FULL") {
      showFuseModal(data.error, { type: "move", id });
      return false;
    }
    if (!data.ok) {
      showToast(data.error || "移动失败", "red");
      return false;
    }

    if (!quiet) {
      if (toPool === "today") {
        showToast(`✅ 已排进今天（${data.task.minutes}m）`, "mint");
        if (data.need_bump_prompt) showBumpModal();
      } else {
        showToast(`↩️ 已挪回蓄水池，今日腾出 ${data.task.minutes}m`);
      }
    }
    return true;
  }

  async function deleteTask(id) {
    const task = (appState.tasks || []).find((t) => t.id === id);
    if (!task) return;
    if (!window.confirm(`确定删除「${task.title}」吗？`)) return;
    const data = await post(taskUrl(id,"delete"), { actor: "user" });
      if (!data) return false;
    if (!data.ok) return showToast(data.error || "删除失败", "red");
    showToast("已删除该任务");
  }

  function openEditModal(id) {
    const t = (appState.tasks || []).find((x) => x.id === id);
    if (!t) return;
    $("editTaskId").value = t.id;
    $("editTitleInput").value = t.title;
    $("editMinInput").value = t.minutes;
    $("editCatSelect").value = t.category || (appState.categories || [])[0] || "";
    $("editNoteInput").value = t.note || "";
    $("editUrgentCheck").checked = Boolean(t.urgent);
    openModal("editModal");
  }

  async function toggleSkipCourse(id) {
    const data = await post(courseUrl(id,"skip"), { actor: "user" });
      if (!data) return false;
    if (!data.ok) return showToast(data.error || "操作失败", "red");

    const c = data.course;
    const note = `${c.skipped ? "释放 +" : "恢复占用 "}${c.bandwidth_minutes}m · 原课长 ${c.minutes}m`;
    if (c.skipped) celebrateHeal(note);
    else floatFeedback(note);
    showToast(`${c.title} · ${note}`,c.skipped ? "mint" : "");
  }

  async function deleteTodayCourse(id) {
    const data = await post(courseUrl(id,"delete"), { actor: "user" });
      if (!data) return false;
    if (!data.ok) return showToast(data.error || "删除失败", "red");
    showToast("已移除该临时课程");
  }


  async function setCap(minutes) {
    const data = await post("/api/settings",{daily_cap_minutes:Math.max(90,Math.min(720,minutes))});
    if (data) showToast(`总精力 ${appMetrics.base_cap_minutes}m · 上课占 ${appMetrics.course_active_bandwidth_minutes}m · 今日可用 ${appMetrics.daily_cap_minutes}m`);
  }

  async function changeFactor(id) {
    const c = appState.today_courses.find(x=>x.id===id);
    if (!c || c.skipped) return;
    const data = await post(courseUrl(id,"factor"), {load_factor:nextFactor(c)});
    if (data) {
      const item = data.course;
      showToast(`${item.title} · ${item.load_factor == null ? "跟随全局 " : ""}${pct(item.effective_load_factor)} · 占 ${item.bandwidth_minutes}m`);
    }
  }

  function bindControls() {
    $("landscape").innerHTML = window.renderCatLandscape();
    $("catStage").onclick = () => celebrateHeal("喵！摸摸收到啦");
    $("presetBtns").onclick = e => {
      const btn = e.target.closest("[data-cap]");
      if (btn) setCap(Number(btn.dataset.cap));
    };
    $("loadModes").onclick = async e => {
      const btn = e.target.closest("[data-factor]");
      if (!btn) return;
      const data = await post("/api/settings",{course_load_factor:Number(btn.dataset.factor)});
      if (data) showToast(`${appMetrics.course_load_label} ${appMetrics.course_load_pct}% · 今日可用 ${appMetrics.daily_cap_minutes}m`);
    };
    document.addEventListener("keydown", e => {
      const modal = document.querySelector(".modal-backdrop:not(.hidden)");
      if (!modal) return;
      if (e.key === "Escape") closeModal(modal.id);
      if (e.key !== "Tab") return;
      const focusable = [...modal.querySelectorAll("input,select,button")].filter(el=>!el.disabled && el.offsetWidth);
      const first = focusable[0], last = focusable.at(-1);
      if (document.activeElement === (e.shiftKey ? first : last)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
      }
    });
  }
  async function toggleTheme() {
    const next = appState && appState.theme === "dark" ? "warm" : "dark";
    const data = await post("/api/settings", { theme: next, actor: "user" });
      if (!data) return false;
    if (!data.ok) return;
  }

  async function toggleFloatWidget() {
    const btn = $("floatWidgetBtn");
    if (btn) btn.disabled = true;
    try {
      const res = await fetch("/api/widget/toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ actor: "user" }),
        signal: AbortSignal.timeout(10000),
      });
      const data = await res.json();
      if (!data.ok) {
        showToast("拉起桌面浮窗失败，请稍后再试", "red");
        return;
      }
      syncWidgetBtn(Boolean(data.open));
      if (data.open) {
        showToast("桌面浮窗已弹出（点浮窗 — 可收进右下角托盘）", "mint");
      } else {
        showToast("浮窗已收进右下角托盘（点小猫图标随时唤出）", "");
      }
    } catch (err) {
      showToast("未能切换桌面浮窗，请检查本机服务", "red");
      if (!(err instanceof TypeError || err instanceof DOMException)) console.error(err);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleRollover() {
    const doneCnt = appMetrics ? appMetrics.done_count : 0;
    const undoneCnt = appMetrics ? appMetrics.undone_count : 0;
    const ok = window.confirm(
      `确定今日收工结账吗？\n• 将把今日已完成 ${doneCnt} 项归档进历史战绩\n• 剩余 ${undoneCnt} 项未完成会安全退回待办蓄水池，并刷新当天课表`
    );
    if (!ok) return;
    const data = await post("/api/rollover", { actor: "user" });
      if (!data) return false;
    if (!data.ok) return showToast("结账失败", "red");
    celebrateHeal("🏁 今日战绩已封存！", true);
    showToast("🏁 今日收工结账完成，未完成已安全回蓄水池！", "mint");
  }

  function bindEvents() {
    // 关闭弹窗
    document.querySelectorAll("[data-close]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.close));
    });
    document.querySelectorAll(".modal-backdrop").forEach((bd) => {
      bd.addEventListener("click", (e) => {
        if (e.target === bd) closeModal(bd.id);
      });
    });

    // 顶部按钮
    $("floatWidgetBtn").addEventListener("click", toggleFloatWidget);
    $("themeToggleBtn").addEventListener("click", toggleTheme);
    $("helpBtn").addEventListener("click", () => openModal("helpModal"));
    $("rolloverBtn").addEventListener("click", handleRollover);
    $("openUrgentBtn").addEventListener("click", () => {
      $("urgentTitleInput").value = "";
      $("urgentNoteInput").value = "";
      $("urgentMinInput").value = 45;
      openModal("urgentModal");

    });
    $("urgentBumpNowBtn").addEventListener("click", showBumpModal);

    // 上限微调（调整基础带宽，保留翘课省出的时间）
    $("capMinusBtn").addEventListener("click", () => appMetrics && setCap(appMetrics.base_cap_minutes - 30));
    $("capPlusBtn").addEventListener("click", () => appMetrics && setCap(appMetrics.base_cap_minutes + 30));

    // 今日课表按钮与事件代理
    $("openAddCourseBtn").addEventListener("click", () => {
      $("courseTitleInput").value = "";
      $("courseStartInput").value = "14:00";
      $("courseEndInput").value = "15:25";
      $("courseMinInput").value = 85;
      $("courseLocInput").value = "";
      openModal("addCourseModal");

    });
    $("openWeekScheduleBtn").addEventListener("click", openWeekScheduleModal);

    const calcCourseDuration = () => {
      const m1 = ($("courseStartInput").value || "").match(/^(\d{1,2}):(\d{2})$/);
      const m2 = ($("courseEndInput").value || "").match(/^(\d{1,2}):(\d{2})$/);
      if (m1 && m2) {
        const diff = Number(m2[1]) * 60 + Number(m2[2]) - (Number(m1[1]) * 60 + Number(m1[2]));
        if (diff >= 15 && diff <= 360) $("courseMinInput").value = diff;
      }
    };
    $("courseStartInput").addEventListener("change", calcCourseDuration);
    $("courseEndInput").addEventListener("change", calcCourseDuration);

    $("addCourseForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = $("courseTitleInput").value.trim();
      if (!title) return;
      const data = await post("/api/courses", {
          title,
          start: $("courseStartInput").value.trim(),
          end: $("courseEndInput").value.trim(),
          minutes: Number($("courseMinInput").value || 85),
          location: $("courseLocInput").value.trim(),
          actor: "user",
        });
      if (!data) return false;
      if (!data.ok) return showToast(data.error || "加课失败", "red");
      closeModal("addCourseModal");
      showToast(`📚 已加入今日课表「${title}」`, "mint");
    });

    $("coursesGrid").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-course-action]");
      if (!btn) return;
      const act = btn.dataset.courseAction;
      const id = btn.dataset.id;
      if (act === "skip") toggleSkipCourse(id);
      else if (act === "factor") changeFactor(id);
      else if (act === "delete" && confirm("移除这节临时课程？")) deleteTodayCourse(id);
    });

    // 今日筛选
    $("todayFilterPills").querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        todayFilter = btn.dataset.filter;
        $("todayFilterPills").querySelectorAll("button").forEach((b) => b.classList.toggle("active", b === btn));
        renderToday();
      });
    });

    // 快速耗时芯片
    $("quickDurationGroup").querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const m = Number(chip.dataset.min);
        $("quickMinutesInput").value = m;
        $("quickDurationGroup").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c === chip));
      });
    });
    $("quickMinutesInput").addEventListener("input", () => {
      const val = Number($("quickMinutesInput").value);
      $("quickDurationGroup").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", Number(c.dataset.min) === val));
    });

    // 今日快速新增
    $("quickAddForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = $("quickTitleInput").value.trim();
      if (!title) return;
      await submitNewTask({
        title,
        minutes: Number($("quickMinutesInput").value || 30),
        category: $("quickCategorySelect").value,
        pool: "today",
        fromQuick: true,
        urgent: $("quickUrgentCheck").checked,
        actor: "user",
      });

    });

    // 蓄水池快速新增
    $("backlogAddForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = $("backlogTitleInput").value.trim();
      if (!title) return;
      const ok = await submitNewTask({
        title,
        minutes: Number($("backlogMinInput").value || 30),
        category: $("backlogCatSelect").value,
        pool: "backlog",
        urgent: false,
        actor: "user",
      });
      if (ok) {
        $("backlogTitleInput").value = "";
      }
    });

    // 急事弹窗提交
    $("urgentForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = $("urgentTitleInput").value.trim();
      if (!title) return;
      const ok = await submitNewTask({
        title,
        minutes: Number($("urgentMinInput").value || 45),
        category: $("urgentCatSelect").value,
        pool: "today",
        urgent: true,
        note: $("urgentNoteInput").value.trim(),
        actor: "user",
      });
      if (ok) closeModal("urgentModal");
    });

    // 熔断弹窗操作
    $("fuseToBacklogBtn").addEventListener("click", async () => {
      if (pendingFuseAction && pendingFuseAction.type === "add") {
        if (!await submitNewTask({ ...pendingFuseAction.payload, pool: "backlog", urgent: false })) return;
      }
      pendingFuseAction = null;
      closeModal("fuseModal");
    });

    $("fuseForceUrgentBtn").addEventListener("click", async () => {
      if (!pendingFuseAction) return closeModal("fuseModal");
      const act = pendingFuseAction;
      pendingFuseAction = null;
      closeModal("fuseModal");
      if (act.type === "add") {
        await submitNewTask({ ...act.payload, pool: "today", urgent: true });
      } else if (act.type === "move") {
        await moveTask(act.id, "today", true);
      }
    });

    // 编辑保存
    $("editForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = $("editTaskId").value;
      const data = await post(taskUrl(id,"edit"), {
          title: $("editTitleInput").value.trim(),
          minutes: Number($("editMinInput").value || 30),
          category: $("editCatSelect").value,
          note: $("editNoteInput").value.trim(),
          urgent: $("editUrgentCheck").checked,
          actor: "user",
        });
      if (!data) return false;
      if (!data.ok && data.code === "CAPACITY_FULL") {
        showToast(data.error, "red");
        return;
      }
      if (!data.ok) return showToast(data.error || "保存失败", "red");
      closeModal("editModal");
      showToast("已保存修改", "mint");
    });

    // 清单与蓄水池事件代理
    $("todayTableBody").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const { action, id } = btn.dataset;
      if (action === "toggle") toggleTask(id);
      else if (action === "to-backlog") moveTask(id, "backlog");
      else if (action === "edit") openEditModal(id);
      else if (action === "delete") deleteTask(id);
    });

    $("backlogList").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const { action, id } = btn.dataset;
      if (action === "pull-today") moveTask(id, "today");
      else if (action === "edit") openEditModal(id);
      else if (action === "delete") deleteTask(id);
    });
  }

  // 启动与 2s 双向同步轮询
  bindEvents();
  bindControls();
  refreshState();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshState(); });
  setInterval(() => {
    if (!document.hidden) refreshState();
  }, 2000);
})();
