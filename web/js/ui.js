/* Chrome around the 3D desk. Talks to the Python window for data. */
const KT = {
  booted: false,
  state: null,
  quotes: null,
  view: "dashboard",
  selected: "the_call",
  stage: null,
  replaying: false,

  async boot() {
    try {
      KTScene.boot(document.getElementById("view"));
    } catch (err) {
      window.KT_ERR = String(err && err.stack || err);
      return;
    }
    KTScene.onSelect = (id) => KT.select(id);
    KTScene.onHover = (id, ev) => KT.hover(id, ev);
    KTScene.onBack = () => KT.resetView();
    KTRoom.boot(document.getElementById("room"));
    KTRoom.onBack = () => KT.resetView();
    KTScene.onFrame = () => KT.placeLabels();
    const relayout = (paint) => {
      KTScene.resize();
      if (KTRoom.open) {
        KTRoom.layout();
        if (paint) KTRoom.paint(false);
      }
    };
    window.addEventListener("resize", () => {
      relayout(false);
      clearTimeout(KT._resizeTimer);
      KT._resizeTimer = setTimeout(() => relayout(true), 60);
    });
    document.querySelectorAll("#side button").forEach((btn) => {
      btn.addEventListener("click", () => KT.show(btn.dataset.view));
    });
    const replay = document.getElementById("btn-replay");
    if (replay) replay.addEventListener("click", () => KT.replay());
    const reset = document.getElementById("btn-reset");
    if (reset) reset.addEventListener("click", () => KT.resetView());
    document.getElementById("btn-settings").addEventListener("click", () => KT.show("settings"));
    document.getElementById("btn-close").addEventListener("click", () => {
      if (window.pywebview) window.pywebview.api.close_window();
    });
    const bellTab = document.getElementById("btn-bell-tab");
    if (bellTab) bellTab.addEventListener("click", () => document.getElementById("btn-bell").click());
    const closeTab = document.getElementById("btn-close-tab");
    if (closeTab) closeTab.addEventListener("click", () => document.getElementById("btn-close").click());
    window.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && ev.target.tagName !== "INPUT") KT.resetView();
      if ((ev.key === "r" || ev.key === "R") && ev.target.tagName !== "INPUT") KT.resetView();
      if (ev.key === "Enter" && ev.target.tagName !== "INPUT" && window.KTScene && KTScene.narrow()) {
        KTScene.enterArmed();
      }
    });
    KT.bindSheet();
    await KT.refresh();
    KTScene.resize();
    KT.booted = true;
    KT.pollQuotes();
    KT.pollActivity();
    setInterval(() => KT.tickClock(), 1000);
  },

  auditPrices() {
    const header = KT.quotes && KT.quotes.nq && KT.quotes.nq.price;
    const nq = (KT.quotes && KT.quotes.nq) || {};
    const text = document.body.innerText || "";
    const found = text.match(/\d{2},\d{3}(?:\.\d+)?/g) || [];
    const offenders = [];
    found.forEach((token) => {
      const value = Number(String(token).replace(/,/g, ""));
      if (!Number.isFinite(header) || Math.abs(value - header) / Math.abs(header) > 0.015) offenders.push(token);
    });
    return {
      header: header,
      contract: (KT.quotes && KT.quotes.contract) || nq.contract || "",
      change: nq.change,
      pct: nq.pct,
      prev: nq.prev,
      prev_source: nq.prev_source || "",
      offenders: offenders,
    };
  },

  async call(name, arg) {
    const api = window.pywebview && window.pywebview.api;
    if (api && typeof api[name] === "function") {
      return arg === undefined ? api[name]() : api[name](arg);
    }
    const path = {
      get_state: "/api/state",
      get_quotes: "/api/quotes",
      get_market: "/api/market",
      get_activity: "/api/activity",
      get_lan: "/api/lan",
    }[name];
    if (!path) return { ok: false, message: "View only on this screen." };
    const headers = {};
    const token = sessionStorage.getItem("kt-token");
    if (token) headers["X-KT-Token"] = token;
    const res = await fetch(path, { headers: headers });
    if (!res.ok) throw new Error(String(res.status));
    return res.json();
  },

  async refresh() {
    KT.state = await KT.call("get_state");
    KT.stage = KT.state.resting || null;
    KT.apply();
  },

  bindSheet() {
    const right = document.getElementById("right");
    if (!right || right.querySelector(".sheet-handle")) return;
    const handle = document.createElement("button");
    handle.type = "button";
    handle.className = "sheet-handle";
    handle.textContent = "Details";
    handle.addEventListener("click", () => right.classList.toggle("sheet-open"));
    right.prepend(handle);
    let startY = null;
    right.addEventListener("pointerdown", (ev) => {
      if (!window.matchMedia("(max-width: 1099px)").matches) return;
      if (ev.target.closest && ev.target.closest("button, a, input")) return;
      startY = ev.clientY;
    });
    right.addEventListener("pointerup", (ev) => {
      if (startY == null) return;
      const dy = ev.clientY - startY;
      if (dy < -28) right.classList.add("sheet-open");
      if (dy > 28) right.classList.remove("sheet-open");
      startY = null;
    });
  },

  async pollQuotes() {
    try {
      KT.quotes = await KT.call("get_quotes");
      KT.paintQuotes();
      if (KT.quotes && KT.quotes.touch) KT.noteTouch(KT.quotes.touch);
    } catch (err) {
      KT.quotes = { status: "OFFLINE", nq: { price: null, label: "" }, vix: { price: null }, candles: [] };
      KT.paintQuotes();
    }
    const again = KT.quotes && KT.quotes.candles && KT.quotes.candles.length ? 20000 : 4000;
    setTimeout(() => KT.pollQuotes(), again);
  },

  async pollActivity() {
    try {
      const act = await KT.call("get_activity");
      KT.activity = act;
      KT.paintService();
      const newest = act.events && act.events[0];
      if (newest && newest.at) {
        if (KT.seenEvent && newest.at !== KT.seenEvent && newest.ok) {
          KT.refresh();
          KT.toast(newest.msg || newest.job || "King's Call updated");
          KTScene.setBeams({ hq: true, the_call: true });
          KTScene.pulse(["hq", "the_call"]);
          setTimeout(() => {
            if (!KT.replaying && KT.stage) KTScene.setBeams(KT.stage.beams || {});
          }, 8000);
        }
        KT.seenEvent = newest.at;
      }
    } catch (err) {
      KT.activity = null;
    }
    setTimeout(() => KT.pollActivity(), 8000);
  },

  paintService() {
    const act = KT.activity;
    const text = !act ? "Scheduler: …" : serviceText(act.service);
    document.querySelectorAll(".svc-line").forEach((node) => { node.textContent = text; });
  },

  tickClock() {
    const clock = document.getElementById("clock");
    const phase = document.getElementById("phase");
    if (KT._freeze) return;
    if (!KT.replaying && KT.state && KT.state.market) {
      const now = new Date();
      const fmt = new Intl.DateTimeFormat("en-US", {
        timeZone: "America/New_York", hour: "numeric", minute: "2-digit", hour12: true,
      });
      clock.textContent = fmt.format(now) + " ET";
      phase.textContent = (KT.state.market && KT.state.market.label) || "—";
      if (!KT._marketAt || now - KT._marketAt > 15000) {
        KT._marketAt = now.getTime();
        if (window.pywebview || location.protocol.indexOf("http") === 0) {
          KT.call("get_market").then((market) => {
            if (!market || KT._freeze || KT.replaying) return;
            KT.state.market = market;
            phase.textContent = market.label || "—";
            const show = !!market.banner;
            document.getElementById("banner").hidden = !show;
            document.body.classList.toggle("banner-on", show);
          }).catch(() => {});
        }
      }
    }
  },

  show(view) {
    KT.view = view;
    document.querySelectorAll("#side button").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === view);
    });
    const three = view === "dashboard" || view === "towers";
    document.getElementById("view").hidden = !three;
    document.getElementById("labels").hidden = !three;
    document.body.classList.toggle("no-right", !three);
    document.getElementById("page-performance").hidden = view !== "performance";
    document.getElementById("page-journal").hidden = view !== "journal";
    document.getElementById("page-settings").hidden = view !== "settings";
    if (view === "performance") KT.paintPerformance();
    if (view === "journal") KT.paintJournal();
    if (view === "settings") KT.paintSettings();
    if (three) {
      KT.paintRight();
      requestAnimationFrame(() => KTScene.resize());
    }
  },

  select(id) {
    KT.selected = id;
    if (KT.view !== "dashboard" && KT.view !== "towers") KT.show("dashboard");
    const bot = ((KT.state && KT.state.bots) || []).find((row) => row.id === id);
    if (id === "hq" || (id === "the_call" && bot && !bot.coming_soon)) {
      if (window.KTScene) KTScene.focusTower(id, true);
      KTRoom.enter(id === "hq" ? { id: "hq", room_mode: "idle" } : bot);
      KT.paintRight();
      return;
    }
    if (KTRoom.open) KTRoom.close();
    KT.paintRight();
  },

  resetView() {
    const leaving = KTRoom.key;
    KT.selected = "the_call";
    if (window.KTScene && leaving) KTScene.focusTower(leaving, false);
    KTRoom.close(() => {
      KT.paintRight();
    });
  },

  dressOverview() {
    KT._freeze = true;
    document.getElementById("clock").textContent = "9:15 AM ET";
    document.getElementById("phase").textContent = "MARKET OPEN";
    KT.paintTimeline({ plan: "done", update: "done", grade: "pending" });
  },

  hover(id, ev) {
    const tip = document.getElementById("tooltip");
    if (!id || !KT.state || !ev) {
      tip.hidden = true;
      return;
    }
    const bot = (KT.state.bots || []).find((row) => row.id === id);
    const rect = document.getElementById("stage").getBoundingClientRect();
    tip.hidden = false;
    if (id === "hq") {
      const hq = KT.state.hq || {};
      tip.innerHTML = `<b>HQ</b><span>All bots · sim ${esc(hq.combined || "—")}</span>`;
    } else if (!bot) {
      tip.hidden = true;
      return;
    } else {
      const rate = bot.record && bot.record.win_rate != null ? Math.round(bot.record.win_rate * 100) + "% wins" : "no record yet";
      tip.innerHTML = `<b>${esc(bot.name)}</b><span>${esc(bot.strategy)}</span><span>${esc(bot.status)} · ${esc(rate)}</span>`;
    }
    if (window.matchMedia("(max-width: 1099px)").matches) {
      const enter = document.createElement("button");
      enter.type = "button";
      enter.id = "tip-enter";
      enter.textContent = "Enter";
      enter.addEventListener("click", (clickEv) => {
        clickEv.stopPropagation();
        if (window.KTScene) KTScene.enterArmed();
      });
      tip.appendChild(enter);
    }
    const spec = window.KTScene && KTScene._spec(id);
    const label = spec && KTScene.labels && KTScene.labels.querySelector('.lbl[data-key="' + spec.key + '"]');
    let left;
    let top;
    if (label) {
      const lr = label.getBoundingClientRect();
      left = lr.left - rect.left;
      top = lr.bottom - rect.top + 8;
      if (left + tip.offsetWidth > rect.width - 8) left = lr.right - rect.left - tip.offsetWidth;
      if (top + tip.offsetHeight > rect.height - 8) top = lr.top - rect.top - tip.offsetHeight - 8;
    } else {
      const pad = 16;
      left = ev.clientX - rect.left + pad;
      top = ev.clientY - rect.top + pad;
      if (left + tip.offsetWidth > rect.width - 8) left = ev.clientX - rect.left - tip.offsetWidth - pad;
      if (top + tip.offsetHeight > rect.height - 8) top = ev.clientY - rect.top - tip.offsetHeight - pad;
    }
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, top) + "px";
  },

  apply() {
    const state = KT.state || {};
    KTScene.setBots(state.bots || []);
    const stage = KT.stage || state.resting || {};
    KTScene.setBeams(stage.beams || {});
    KT.paintChrome();
    KT.paintRight();
    KT.paintTimeline(stage.timeline || {});
    KT.placeLabels();
    if (KT.view === "performance") KT.paintPerformance();
    if (KT.view === "journal") KT.paintJournal();
  },

  paintChrome() {
    const market = (KT.state && KT.state.market) || {};
    if (!KT.replaying) {
      document.getElementById("phase").textContent = market.label || "—";
      document.getElementById("clock").textContent = market.clock || "—";
      const show = !!(market.banner || (KT.stage && KT.stage.banner));
      document.getElementById("banner").hidden = !show;
      document.body.classList.toggle("banner-on", show);
    }
  },

  paintQuotes() {
    const nq = (KT.quotes && KT.quotes.nq) || {};
    const vix = (KT.quotes && KT.quotes.vix) || {};
    paintQuote("nq", nq);
    paintQuote("vix", vix);
    const label = document.getElementById("live-label");
    const dot = document.getElementById("live-dot");
    const status = (KT.quotes && KT.quotes.status) || "OFFLINE";
    label.textContent = status;
    dot.className = "live " + (status === "LIVE" ? "" : status === "DELAYED" ? "delayed" : "offline");
    if (KTRoom.open) {
      const sig = String(nq.price) + ":" + ((KT.quotes && KT.quotes.candles && KT.quotes.candles.length) || 0) + ":" + status;
      if (sig !== KTRoom._quoteSig) {
        KTRoom._quoteSig = sig;
        KTRoom.paint(false);
      }
    }
    if (KT.quotes && KT.quotes.candles && KT.quotes.candles.length && KT.selected === "the_call") {
      const canvas = document.getElementById("chart");
      if (canvas) KTChart.draw(canvas, { candles: KT.quotes.candles, lines: KT.quotes.lines || [], note: KT.quotes.candle_note || "", stale: !!KT.quotes.stale });
    }
  },

  noteTouch(touch) {
    if (!KT._touchSeen) {
      KT._touchSeen = true;
      KT._touch = touch || "";
      return;
    }
    if (!touch || touch === KT._touch) return;
    KT._touch = touch;
    const list = document.querySelector(".scanner");
    if (list) {
      const row = document.createElement("li");
      row.innerHTML = "<time>NOW</time>Price tagged " + esc(touch) + ".";
      list.prepend(row);
    }
    KT.toast("Price tagged " + touch);
    KTScene.setBeams({ hq: true, the_call: true });
    KTScene.pulse(["hq", "the_call"]);
  },

  paintRight() {
    const root = document.getElementById("right");
    KT.bindSheet();
    let body = root.querySelector(".sheet-body");
    if (!body) {
      body = document.createElement("div");
      body.className = "sheet-body";
      root.appendChild(body);
    }
    const state = KT.state;
    const write = (html) => { body.innerHTML = html; };
    if (!state || !state.ok) {
      write(`<div class="card"><h3>Kings Tower</h3><p>${esc(state && state.message || "Starting…")}</p></div>`);
      return;
    }
    if (KT.selected === "slot_front") {
      write(`<div class="card"><h3>Open Slot</h3><p>This pad is ready for another strategy bot. Nothing runs here yet.</p></div>`);
      return;
    }
    if (KT.selected === "hq") write(hqPanel(state));
    else {
      const bot = (state.bots || []).find((row) => row.id === KT.selected);
      write(bot ? botPanel(bot, KT.stage) : hqPanel(state));
    }
    KT.paintService();
    const canvas = document.getElementById("chart");
    if (canvas && window.KTChart) {
      const last = KT.quotes && KT.quotes.nq && KT.quotes.nq.price;
      const candles = (KT.quotes && KT.quotes.candles) || [];
      const lines = ((KT.quotes && KT.quotes.lines) || []).filter((line) => priceNear(line.value, last));
      KTChart.draw(canvas, { candles, lines, last, stale: !!(KT.quotes && KT.quotes.stale) });
    }
  },

  paintTimeline(timeline) {
    const foot = document.getElementById("timeline");
    const items = [
      ["plan", "09:20", "PLAN", "Defined bias, levels, and risk."],
      ["update", "10:00", "UPDATE", "Market structure shift noted."],
      ["grade", "16:30", "GRADE", "Review & score execution."],
    ];
    foot.innerHTML = `<div class="tl-k">TODAY'S EVENTS</div>` + items.map((item, i) => {
      const state = (timeline && timeline[item[0]]) || "pending";
      const cls = state === "done" ? "done" : "pending";
      const word = state === "done" ? "COMPLETED" : "PENDING";
      const arrow = i < items.length - 1 ? '<div class="arrow">›</div>' : "";
      return `<div class="event ${cls}"><div class="when">${item[1]}</div><div><b>${item[2]}</b><p>${item[3]}</p><div class="state">${word}</div></div></div>${arrow}`;
    }).join("");
  },

  placeLabels() {
    if (KTScene.ownsLabels) return;
    const host = document.getElementById("labels");
    if (!KTScene.ready || host.hidden) return;
    const bits = [];
    Object.values(KTScene.towers).forEach((tower) => {
      const pos = KTScene.projectLabel(tower);
      if (!pos) return;
      let extra = "";
      if (tower.id !== "hq") {
        const bot = ((KT.state && KT.state.bots) || []).find((row) => row.id === tower.id);
        if (bot && bot.record && bot.record.win_rate != null && bot.live) {
          const cls = bot.record.win_rate >= 0.5 ? "up" : "down";
          extra = `<div class="pct ${cls}">${Math.round(bot.record.win_rate * 100)}% wins</div>`;
        }
      }
      const sub = tower.id === "hq" ? "All bots" : (tower.coming ? "Coming soon" : tower.strategy);
      bits.push(`<div class="tower-label" style="left:${pos.x}px;top:${pos.y}px"><div class="nm">${esc(tower.name)}</div><div class="st">${esc(sub)}</div>${extra}</div>`);
    });
    host.innerHTML = bits.join("");
  },

  replay() {
    const stages = (KT.state && KT.state.stages) || [];
    if (!stages.length) return;
    KT.replaying = true;
    let i = 0;
    const step = () => {
      KT.replayAt(i);
      i += 1;
      if (i < stages.length) KT._replayTimer = setTimeout(step, 1700);
      else KT.replaying = false;
    };
    clearTimeout(KT._replayTimer);
    step();
  },

  replayAt(index) {
    const stages = (KT.state && KT.state.stages) || [];
    const stage = stages[index];
    if (!stage) return;
    KT.stage = stage;
    KT.replaying = true;
    KTScene.setBeams(stage.beams || {});
    KTScene.pulse(stage.pulse || []);
    if (stage.banner) {
      document.getElementById("banner").hidden = false;
      document.body.classList.add("banner-on");
    } else if (!(KT.state.market && KT.state.market.banner)) {
      document.getElementById("banner").hidden = true;
      document.body.classList.remove("banner-on");
    }
    document.getElementById("clock").textContent = stage.clock || "";
    KT.toast(stage.toast || "");
    KT.paintTimeline(stage.timeline || {});
    KT.paintRight();
    KTScene.resize();
  },

  toast(text) {
    if (!text) return;
    const host = document.getElementById("toasts");
    const node = document.createElement("div");
    node.className = "toast";
    node.textContent = text;
    host.appendChild(node);
    setTimeout(() => node.remove(), 3200);
  },

  paintPerformance() {
    const page = document.getElementById("page-performance");
    const state = KT.state || {};
    page.innerHTML = `
      <h2>Performance</h2>
      <div class="sub">Sim P&L from the King's Call journal. Paper only.</div>
      <div class="heat">${monthBlock(2026, 10, state.heatmap)}${monthBlock(2026, 11, state.heatmap)}</div>
      <h2 style="margin-top:18px">Leaderboard</h2>
      <table>
        <thead><tr><th>Bot</th><th>Record</th><th>Win rate</th><th>Sim P&L</th></tr></thead>
        <tbody>
          ${(state.leaderboard || []).map((row) => `<tr>
            <td>${esc(row.name)}<div class="muted">${esc(row.strategy)}</div></td>
            <td>${esc(row.record)}</td>
            <td>${row.win_rate == null ? "—" : row.win_rate + "%"}</td>
            <td class="${pnlClass(row.sim_pnl)}">${esc(row.sim)}</td>
          </tr>`).join("")}
        </tbody>
      </table>
      <p class="foot">${esc(state.footnote || "")}</p>`;
  },

  paintJournal() {
    const page = document.getElementById("page-journal");
    const rows = ((KT.state && KT.state.journal) || []).slice().sort((a, b) => String(a.date).localeCompare(String(b.date)));
    const stats = journalStats(rows);
    const today = new Date();
    if (!KT._journalWeek) KT._journalWeek = startOfWeek(today);
    if (!KT._journalMonth) KT._journalMonth = new Date(today.getFullYear(), today.getMonth(), 1);
    const weekStart = startOfWeek(KT._journalWeek);
    const weekEnd = addDays(weekStart, 7);
    const monthStart = new Date(KT._journalMonth.getFullYear(), KT._journalMonth.getMonth(), 1);
    const monthEnd = new Date(monthStart.getFullYear(), monthStart.getMonth() + 1, 1);
    const week = sumPeriod(rows, isoDay(weekStart), isoDay(weekEnd));
    const month = sumPeriod(rows, isoDay(monthStart), isoDay(monthEnd));
    const weekNow = startOfWeek(today);
    const atWeek = isoDay(weekStart) >= isoDay(weekNow);
    const atMonth = monthStart.getFullYear() === today.getFullYear() && monthStart.getMonth() === today.getMonth();
    const cells = rows.filter((row) => typeof row.pnl === "number").map((row) => ({ date: row.date, pnl: row.pnl }));
    page.innerHTML = `
      <h2>Journal</h2>
      <div class="sub">Sim results from the notebook. Paper only.</div>
      <div class="period-totals">
        ${periodCard("week", "WEEK OF " + weekStart.toLocaleString("en-US", { month: "short", day: "numeric" }).toUpperCase(), week, atWeek)}
        ${periodCard("month", monthStart.toLocaleString("en-US", { month: "long", year: "numeric" }).toUpperCase(), month, atMonth)}
      </div>
      <div class="heat">${monthBlock(monthStart.getFullYear(), monthStart.getMonth(), cells)}</div>
      <div class="journal-stats">
        <div><b>Win rate</b><span>${stats.rate}</span></div>
        <div><b>Avg pts</b><span>${stats.avg}</span></div>
        <div><b>Streak</b><span>${esc(stats.streak)}</span></div>
        <div><b>By weekday</b><span>${esc(stats.weekdays)}</span></div>
      </div>
      <canvas id="equity" width="880" height="220"></canvas>
      <table>
        <thead><tr><th>Date</th><th>Call</th><th>First touch</th><th>Result</th><th>Sim</th></tr></thead>
        <tbody>
          ${rows.slice().reverse().map((row) => `<tr>
            <td>${esc(row.date)}</td><td>${esc(row.call)}</td><td>${esc(row.first_touch)}</td>
            <td>${esc(row.result)}</td><td class="${pnlClass(row.pnl)}">${esc(row.sim || "—")}</td>
          </tr>`).join("") || `<tr><td colspan="5">No journal rows yet.</td></tr>`}
        </tbody>
      </table>`;
    drawEquity(document.getElementById("equity"), rows);
    page.querySelectorAll("[data-nav]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const dir = Number(btn.dataset.dir);
        if (btn.dataset.nav === "week") KT._journalWeek = addDays(startOfWeek(KT._journalWeek), dir * 7);
        else KT._journalMonth = new Date(KT._journalMonth.getFullYear(), KT._journalMonth.getMonth() + dir, 1);
        KT.paintJournal();
      });
    });
  },

  paintSettings() {
    const page = document.getElementById("page-settings");
    const state = KT.state || {};
    page.innerHTML = `
      <h2>Settings</h2>
      <div class="sub">King's Call stays where it is. This window only reads it.</div>
      <div class="settings">
        <label>King's Call folder
          <input id="home-path" type="text" value="${esc(state.home || "")}">
        </label>
        <div class="row">
          <button id="save-home" type="button">Save folder</button>
          <span id="home-msg" class="muted"></span>
        </div>
        <label class="row"><input id="demo-toggle" type="checkbox" ${state.demo ? "checked" : ""}> Sample record (no credentials)</label>
        <label class="row"><input id="low-gfx" type="checkbox" ${KTScene.low ? "checked" : ""}> Low graphics (turns off glow and shadows)</label>
        <label class="row"><input id="mute-alerts" type="checkbox" ${state.alerts_muted ? "checked" : ""}> Mute alerts and the chime</label>
        <div id="lan-box" class="lan-box"><p class="muted">Phone link…</p></div>
        <div class="row">
          <button id="btn-replay" type="button">Replay the day</button>
          <button id="btn-reset" type="button">Reset view</button>
        </div>
        <p class="svc-line">Scheduler: …</p>
        <div class="row"><button id="restart-svc" type="button">Restart background clock</button></div>
        <p class="foot">Passwords stay in that folder's .env. The clock keeps running after you close this window. ${esc(state.footnote || "")}</p>
      </div>`;
    document.getElementById("save-home").addEventListener("click", async () => {
      const path = document.getElementById("home-path").value;
      const res = await window.pywebview.api.set_home(path);
      document.getElementById("home-msg").textContent = res.message || (res.ok ? "Saved" : "");
      if (res.ok && res.state) {
        KT.state = res.state;
        KT.stage = res.state.resting;
        KT.apply();
      }
    });
    const restart = document.getElementById("restart-svc");
    if (restart) {
      restart.addEventListener("click", async () => {
        KT.activity = await window.pywebview.api.restart_service();
        KT.paintService();
      });
    }
    KT.paintService();
    const mute = document.getElementById("mute-alerts");
    if (mute) mute.addEventListener("change", async (ev) => {
      const res = await window.pywebview.api.set_alerts_muted(ev.target.checked);
      if (KT.state) KT.state.alerts_muted = !!(res && res.muted);
    });
    const low = document.getElementById("low-gfx");
    if (low) low.addEventListener("change", (ev) => KTScene.setQuality(ev.target.checked));
    const replay = document.getElementById("btn-replay");
    if (replay) replay.addEventListener("click", () => KT.replay());
    const reset = document.getElementById("btn-reset");
    if (reset) reset.addEventListener("click", () => { KT.show("dashboard"); KT.resetView(); });
    KT.paintLan();
    document.getElementById("demo-toggle").addEventListener("change", async (ev) => {
      KT.state = await window.pywebview.api.set_demo(ev.target.checked);
      KT.stage = KT.state.resting;
      KT.apply();
    });
  },
};

KT.paintLan = async function paintLan() {
  const box = document.getElementById("lan-box");
  if (!box) return;
  let info = {};
  try { info = await KT.call("get_lan"); } catch (err) { info = {}; }
  const desktop = !!(window.pywebview && window.pywebview.api && window.pywebview.api.set_lan);
  const url = info.url || "";
  box.innerHTML = `
    <h3>Phone on this Wi-Fi</h3>
    <p class="muted">View only. The trading keys stay on this computer. Away from home needs a tunnel you set up later. Alerts on the phone would need a separate notifier.</p>
    ${desktop ? `<label class="row"><input id="lan-on" type="checkbox" ${info.enabled ? "checked" : ""}> Share a view-only page on this network</label>
      <label>Listen address <input id="lan-bind" type="text" value="${esc(info.bind || "0.0.0.0")}"></label>
      <label>Port <input id="lan-port" type="text" value="${esc(String(info.port || 8765))}"></label>
      <div class="row"><button id="lan-save" type="button">Save phone link</button><span id="lan-msg" class="muted"></span></div>` : `<p>${info.enabled ? "The phone link is on." : "The phone link is off. Turn it on from the computer."}</p>`}
    <p class="muted">${info.listening ? "Listening." : "Not listening yet."} ${info.enabled && !desktop ? "" : ""}</p>
    ${url ? `<p class="lan-url">${esc(url)}</p><p class="muted">PIN ${esc(info.pin || "")}</p><div id="lan-qr">${info.qr_svg || ""}</div>` : ""}`;
  const save = document.getElementById("lan-save");
  if (save) save.addEventListener("click", async () => {
    const enabled = document.getElementById("lan-on").checked;
    const bind = document.getElementById("lan-bind").value;
    const port = Number(document.getElementById("lan-port").value);
    const res = await window.pywebview.api.set_lan({ enabled: enabled, bind: bind, port: port });
    document.getElementById("lan-msg").textContent = res.message || (res.ok ? "Saved" : "");
    KT.paintLan();
  });
};

function serviceText(service) {
  if (!service) return "Scheduler: unknown";
  const next = service.next && service.next.label ? ` · next ${service.next.label}` : "";
  if (service.label === "blocked") return "Scheduler: blocked · another clock is already running";
  if (service.running || service.label === "running") return `Scheduler: running${next}`;
  return `Scheduler: stopped${next}`;
}

function paintQuote(prefix, quote) {
  const px = document.getElementById(prefix + "-px");
  const ch = document.getElementById(prefix + "-ch");
  const abs = document.getElementById(prefix + "-abs");
  const pctEl = document.getElementById(prefix + "-pct");
  const tone = !quote || quote.change == null ? "" : quote.change > 0 ? "up" : quote.change < 0 ? "down" : "";
  ch.className = "q-ch " + tone;
  if (!quote || quote.price == null) {
    px.textContent = "—";
    const detail = quote && quote.detail ? quote.detail : "offline";
    if (abs) { abs.textContent = detail; if (pctEl) pctEl.textContent = ""; }
    else ch.textContent = detail;
    return;
  }
  const code = document.getElementById("nq-code");
  if (code && prefix === "nq") code.textContent = quote.label ? quote.label.replace(/^NQ\s*/, "") : "";
  px.textContent = Number(quote.price).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (quote.change == null) {
    if (abs) { abs.textContent = ""; if (pctEl) pctEl.textContent = ""; }
    else ch.textContent = "";
    return;
  }
  const sign = quote.change > 0 ? "+" : "";
  const amount = sign + quote.change.toFixed(2);
  const pct = quote.pct == null ? "" : " (" + sign + quote.pct.toFixed(2) + "%)";
  if (abs) {
    abs.textContent = amount;
    if (pctEl) pctEl.textContent = pct;
  } else ch.textContent = amount + pct;
}

function hqPanel(state) {
  const hq = state.hq || {};
  const rows = (state.bots || []).map((bot) => `
    <div class="bot-row"><div>${esc(bot.name)}<small>${esc(bot.strategy)}</small></div>
    <div>${esc(bot.signal)}<small>${esc(bot.status)}</small></div></div>`).join("");
  return `
    <div class="card"><h3>HQ · All bots</h3>
      <div class="muted">Combined sim P&L</div>
      <div class="big-num ${pnlClass(hq.combined_sim)}">${esc(hq.combined || "—")}</div>
      <div class="muted">Today ${esc(hq.today_sim || "not graded")}</div>
      <div class="svc-line muted">Scheduler: …</div>
      ${rows}
      <p class="foot">${esc(state.footnote || "")}</p>
    </div>
    <div class="card"><h3>Today's signals</h3>
      ${(hq.signals || []).map((row) => `<div class="bot-row"><div>${esc(row.name)}</div><div>${esc(row.signal)}</div></div>`).join("") || "<p class='muted'>No signal yet.</p>"}
    </div>`;
}

function priceNear(value, last) {
  const number = Number(value);
  if (!Number.isFinite(number) || !Number.isFinite(last) || last === 0) return false;
  return Math.abs(number - last) / Math.abs(last) <= 0.015;
}

function botPanel(bot, stage) {
  if (bot.coming_soon) {
    return `<div class="card"><h3>${esc(bot.name)}</h3><p>This pad is ready for another strategy bot. Nothing runs here yet.</p>
      <p class="foot">Add a class in kings_tower/bots.py and register it in BOTS.</p></div>`;
  }
  const header = KT.quotes && KT.quotes.nq && KT.quotes.nq.price;
  const plan = bot.plan;
  const livePlan = bot.room_mode === "live" && plan && priceNear(plan.entry, header);
  const dated = bot.last_plan || {};
  const stamp = dated.date ? dated.date.slice(5) : "";
  const dir = (livePlan ? plan.direction : dated.direction) || "";
  const dirCls = dir === "Short" ? "down" : dir === "Long" ? "up" : "";
  const title = livePlan ? "THE CALL - NQ GAME PLAN" : `LAST PLAN ${stamp}`;
  const rows = livePlan ? `
        <div class="rowline"><div class="k">DIRECTION</div><div class="v ${dirCls}">${esc(String(dir).toUpperCase())}</div></div>
        <div class="rowline"><div class="k">ENTRY</div><div class="v">${fmt(plan.entry)}</div></div>
        <div class="rowline"><div class="k">STOP</div><div class="v down">${fmt(plan.stop)}</div></div>
        <div class="rowline"><div class="k">TP1</div><div class="v up">${fmt(plan.tp1)}</div></div>
        <div class="rowline"><div class="k">TP2</div><div class="v up">${fmt(plan.t2)}</div></div>
        <div class="rowline"><div class="k">SIZE</div><div class="v">${plan.size == null ? "—" : esc(plan.size) + " MNQ"}</div></div>` : `
        <div class="rowline"><div class="k">DIRECTION</div><div class="v ${dirCls}">${esc(String(dir || "—").toUpperCase())}</div></div>
        <div class="rowline"><div class="k">RESULT</div><div class="v">${esc(dated.outcome || "NO RESULT YET")}</div></div>
        <div class="rowline"><div class="k">SIM</div><div class="v ${ (dated.pnl_value || 0) >= 0 ? "up" : "down"}">${esc(dated.pnl || "—")}</div></div>`;
  const scan = livePlan
    ? (bot.scanner || []).filter((line) => !/\d{2},\d{3}/.test(line.text) || priceNear((line.text.match(/\d{2},\d{3}(?:\.\d+)?/) || [""])[0].replace(/,/g, ""), header))
    : [{ t: stamp, text: (dated.outcome || "No result") + (dated.pnl ? " " + dated.pnl : "") }, { t: "09:20", text: "Next plan at 9:20 AM ET." }];
  return `
    <div class="card"><h3>${esc(title)}</h3>
      <div class="kv">${rows}</div>
      <div class="badge">${livePlan ? "PLAN ACTIVE" : "NOT A LIVE PLAN"}</div>
    </div>
    <div class="card"><div id="chart-wrap"><canvas id="chart"></canvas></div></div>
    <div class="card"><h3>SIGNAL SCANNER</h3>
      <ul class="scanner">${scan.map((line) => `<li><time>${esc(line.t)}</time>${esc(line.text)}</li>`).join("") || "<li>No lines yet.</li>"}</ul>
    </div>`;
}

function isoDay(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return y + "-" + m + "-" + d;
}

function startOfWeek(date) {
  const day = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const weekday = day.getDay();
  day.setDate(day.getDate() + (weekday === 0 ? -6 : 1 - weekday));
  return day;
}

function addDays(date, count) {
  const next = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  next.setDate(next.getDate() + count);
  return next;
}

function sumPeriod(rows, startIso, endIso) {
  const picked = rows.filter((row) => row.date >= startIso && row.date < endIso && typeof row.pnl === "number");
  const pnl = picked.reduce((sum, row) => sum + row.pnl, 0);
  const graded = picked.filter((row) => row.result === "Right" || row.result === "Wrong");
  const wins = graded.filter((row) => row.result === "Right").length;
  return {
    pnl: pnl,
    trades: picked.length,
    rate: graded.length ? Math.round(100 * wins / graded.length) : null,
    empty: picked.length === 0,
  };
}

function signedMoney(value) {
  const abs = Math.abs(value).toLocaleString(undefined, { maximumFractionDigits: 0 });
  if (value > 0) return "+$" + abs;
  if (value < 0) return "−$" + abs;
  return "$0";
}

function periodCard(kind, title, stats, atEnd) {
  const detail = stats.empty ? "No trades" : stats.trades + (stats.trades === 1 ? " trade" : " trades") + (stats.rate == null ? "" : " · " + stats.rate + "% wins");
  return `<div class="period">
    <button type="button" data-nav="${kind}" data-dir="-1" aria-label="Previous">‹</button>
    <div>
      <b>${esc(title)}</b>
      <div class="amt ${pnlClass(stats.pnl)}">${signedMoney(stats.pnl)}</div>
      <small>${esc(detail)}</small>
    </div>
    <button type="button" data-nav="${kind}" data-dir="1" aria-label="Next" ${atEnd ? "disabled" : ""}>›</button>
  </div>`;
}

function journalStats(rows) {
  const graded = rows.filter((row) => row.result === "Right" || row.result === "Wrong");
  const wins = graded.filter((row) => row.result === "Right").length;
  const pts = rows.map((row) => Number(row.pnl)).filter((n) => Number.isFinite(n));
  const avg = pts.length ? (pts.reduce((s, n) => s + n, 0) / pts.length / 2).toFixed(1) : "—";
  let streak = 0;
  let kind = "";
  for (let i = rows.length - 1; i >= 0; i -= 1) {
    const mark = rows[i].result;
    if (mark !== "Right" && mark !== "Wrong") continue;
    if (!kind) kind = mark;
    if (mark !== kind) break;
    streak += 1;
  }
  const names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const by = names.map(() => ({ w: 0, n: 0 }));
  graded.forEach((row) => {
    const day = new Date(row.date + "T12:00:00").getDay();
    by[day].n += 1;
    if (row.result === "Right") by[day].w += 1;
  });
  const weekdays = by.map((cell, i) => (cell.n ? names[i] + " " + Math.round(100 * cell.w / cell.n) + "%" : "")).filter(Boolean).join("  ");
  return {
    rate: graded.length ? Math.round(100 * wins / graded.length) + "%" : "—",
    avg: avg,
    streak: streak ? (kind === "Right" ? streak + " wins" : streak + " losses") : "—",
    weekdays: weekdays || "—",
  };
}

function drawEquity(canvas, rows) {
  if (!canvas) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = canvas.clientWidth || 880;
  const h = canvas.clientHeight || 220;
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = "#101114";
  ctx.fillRect(0, 0, w, h);
  const pts = [];
  let sum = 0;
  rows.forEach((row) => {
    if (typeof row.pnl !== "number") return;
    sum += row.pnl;
    pts.push(sum);
  });
  if (pts.length < 2) {
    ctx.fillStyle = "#d4a24c";
    ctx.font = "16px Inter, sans-serif";
    ctx.fillText("NO DATA", 24, h / 2);
    return;
  }
  const lo = Math.min(0, ...pts);
  const hi = Math.max(0, ...pts);
  const yOf = (v) => 16 + ((hi - v) / (hi - lo || 1)) * (h - 32);
  ctx.strokeStyle = "rgba(255,255,255,0.12)";
  ctx.beginPath();
  ctx.moveTo(12, yOf(0));
  ctx.lineTo(w - 12, yOf(0));
  ctx.stroke();
  ctx.strokeStyle = pts[pts.length - 1] >= 0 ? "#3ddc84" : "#ff4d4d";
  ctx.lineWidth = 2;
  ctx.beginPath();
  pts.forEach((v, i) => {
    const x = 12 + (i / (pts.length - 1)) * (w - 24);
    if (i) ctx.lineTo(x, yOf(v));
    else ctx.moveTo(x, yOf(v));
  });
  ctx.stroke();
}

function monthBlock(year, month, cells) {
  const title = new Date(Date.UTC(year, month, 1)).toLocaleString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
  const map = {};
  (cells || []).forEach((cell) => { map[cell.date] = cell.pnl; });
  const first = new Date(Date.UTC(year, month, 1));
  const start = first.getUTCDay();
  const days = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  let html = `<div><div class="muted">${title}</div><div class="month">`;
  ["S", "M", "T", "W", "T", "F", "S"].forEach((d) => { html += `<div class="dow">${d}</div>`; });
  for (let i = 0; i < start; i++) html += `<div class="cell empty"></div>`;
  let max = 1;
  Object.values(map).forEach((v) => { max = Math.max(max, Math.abs(v)); });
  for (let day = 1; day <= days; day++) {
    const key = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    const pnl = map[key];
    if (pnl == null) html += `<div class="cell">${day}</div>`;
    else {
      const cls = pnl >= 0 ? "up" : "down";
      const alpha = 0.35 + 0.55 * (Math.abs(pnl) / max);
      html += `<div class="cell ${cls}" style="--a:${alpha.toFixed(2)}" title="${key} ${pnl}">${day}</div>`;
    }
  }
  html += `</div></div>`;
  return html;
}

function fmt(value) {
  if (typeof value !== "number") return "—";
  return value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function pnlClass(value) {
  if (typeof value !== "number") return "";
  return value > 0 ? "up" : value < 0 ? "down" : "";
}
function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"]/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
  }[ch]));
}

window.KT = KT;
window.addEventListener("error", (ev) => {
  window.KT_ERR = (ev.message || "error") + " @ " + (ev.filename || "") + ":" + (ev.lineno || 0);
});
window.addEventListener("unhandledrejection", (ev) => {
  window.KT_ERR = "promise: " + String(ev.reason && ev.reason.stack || ev.reason);
});
function rememberToken() {
  const q = new URLSearchParams(location.search).get("k");
  if (q) sessionStorage.setItem("kt-token", q);
}
rememberToken();
function startTower() {
  if (window.__ktStarting) return;
  window.__ktStarting = true;
  KT.boot();
}
window.addEventListener("pywebviewready", startTower);
function bootInBrowser() {
  if (location.protocol !== "http:" && location.protocol !== "https:") return;
  setTimeout(() => {
    if (!window.pywebview) startTower();
  }, 200);
}
window.addEventListener("DOMContentLoaded", bootInBrowser);
if (document.readyState !== "loading") bootInBrowser();
