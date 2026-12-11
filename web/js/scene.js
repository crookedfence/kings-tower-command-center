/* Painted command center. The picture is the scene. Layers use the picture's pixels. */
const ART_W = 1280;
const ART_H = 720;

const TOWERS = {
  hq: {
    id: "hq",
    title: "HQ",
    kind: "hq",
    hit: "622.0,101.0 691.0,130.0 691.0,177.0 704.0,177.0 717.0,234.0 724.0,360.0 726.0,500.0 744.0,502.0 757.0,538.0 786.0,562.0 809.0,580.0 809.0,589.0 686.0,657.0 556.0,657.0 432.0,589.0 432.0,580.0 457.0,562.0 486.0,538.0 498.0,501.0 516.0,500.0 520.0,360.0 530.0,234.0 542.0,177.0 555.0,177.0 555.0,130.0",
    label: [622, 89],
    tip: [622, 101],
    focus: [620.5, 379.0],
    scale: 1.72,
    dot: [620, 575],
    base: [620, 656],
  },
  far_left: {
    id: "slot_3",
    title: "Open Slot",
    kind: "slot",
    hit: "206.0,336.0 181.0,347.0 181.0,364.0 175.0,366.0 171.0,386.0 167.0,433.0 166.0,485.0 160.0,486.0 155.0,500.0 134.0,516.0 135.0,520.0 181.0,545.0 230.0,545.0 276.0,520.0 276.0,516.0 256.0,499.0 252.0,487.0 245.0,485.0 242.0,385.0 237.0,365.0 232.0,364.0 232.0,347.0",
    label: [205.8, 324.8],
    tip: [205.8, 336.8],
    focus: [205.0, 440.5],
    scale: 2.45,
    dot: [205, 515],
    base: [205, 545.5],
  },
  mid_left: {
    id: "slot_2",
    title: "Open Slot",
    kind: "slot",
    hit: "377.0,305.0 357.0,314.0 357.0,328.0 353.0,329.0 349.0,347.0 345.0,430.0 339.0,431.0 336.0,442.0 319.0,455.0 319.0,459.0 357.0,480.0 398.0,480.0 437.0,459.0 437.0,456.0 420.0,441.0 417.0,432.0 411.0,430.0 408.0,344.0 405.0,331.0 400.0,328.0 400.0,314.0",
    label: [378.6, 293.2],
    tip: [378.6, 305.2],
    focus: [378.0, 392.5],
    scale: 2.45,
    dot: [378, 455],
    base: [378, 480.6],
  },
  the_call: {
    id: "the_call",
    title: "The Call",
    kind: "call",
    hit: "855.0,262.0 831.0,273.0 831.0,290.0 826.0,291.0 821.0,313.0 817.0,361.0 816.0,415.0 808.0,418.0 805.0,430.0 786.0,445.0 783.0,450.0 831.0,477.0 882.0,477.0 929.0,451.0 929.0,447.0 909.0,430.0 905.0,418.0 897.0,415.0 894.0,312.0 889.0,292.0 884.0,290.0 884.0,273.0",
    label: [857.8, 250.1],
    tip: [857.8, 262.1],
    focus: [856.0, 369.5],
    scale: 2.55,
    dot: [857, 446],
    base: [857, 477.4],
  },
  far_right: {
    id: "slot_4",
    title: "Open Slot",
    kind: "slot",
    hit: "996.0,333.0 972.0,344.0 972.0,361.0 967.0,362.0 962.0,384.0 958.0,432.0 957.0,486.0 949.0,489.0 946.0,501.0 927.0,516.0 924.0,521.0 972.0,548.0 1023.0,548.0 1070.0,522.0 1070.0,518.0 1050.0,501.0 1046.0,489.0 1038.0,486.0 1035.0,383.0 1030.0,363.0 1025.0,361.0 1025.0,344.0",
    label: [998.8, 321.1],
    tip: [998.8, 333.1],
    focus: [997.0, 440.5],
    scale: 2.45,
    dot: [998, 517],
    base: [998, 548.4],
  },
  front_right: {
    id: "slot_front",
    title: "Open Slot",
    kind: "slot",
    hit: "1129.0,452.0 1110.0,461.0 1110.0,474.0 1106.0,475.0 1102.0,492.0 1098.0,575.0 1092.0,577.0 1089.0,587.0 1075.0,598.0 1072.0,604.0 1110.0,625.0 1151.0,625.0 1189.0,604.0 1189.0,601.0 1173.0,588.0 1169.0,577.0 1163.0,575.0 1161.0,496.0 1157.0,477.0 1152.0,474.0 1152.0,461.0",
    label: [1130.6, 440.1],
    tip: [1130.6, 452.1],
    focus: [1130.5, 538.5],
    scale: 2.55,
    dot: [1130, 600],
    base: [1130, 625.3],
  },
};

const DRAW = ["far_left", "mid_left", "hq", "the_call", "far_right", "front_right"];

function money(bot) {
  if (!bot || bot.coming_soon) return { text: "", cls: "" };
  if (typeof bot.today_pnl === "number") {
    const sign = bot.today_pnl > 0 ? "+" : bot.today_pnl < 0 ? "-" : "";
    return { text: sign + "$" + Math.abs(bot.today_pnl).toFixed(0), cls: bot.today_pnl >= 0 ? "up" : "down" };
  }
  return { text: "", cls: "" };
}

function readLow() {
  try { return localStorage.getItem("kt-quality") === "low"; }
  catch (err) { return false; }
}
function writeLow(low) {
  try { localStorage.setItem("kt-quality", low ? "low" : "high"); }
  catch (err) { /* file pages sometimes block storage */ }
}
function storedQuality() {
  try { return localStorage.getItem("kt-quality"); }
  catch (err) { return null; }
}
function inside(x, y, poly) {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = poly[i][0];
    const yi = poly[i][1];
    const xj = poly[j][0];
    const yj = poly[j][1];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / ((yj - yi) || 1e-9) + xi) hit = !hit;
  }
  return hit;
}

const KTScene = {
  ownsLabels: true,
  ready: false,
  low: false,
  towers: {},
  beams: {},
  beamPulse: {},
  zoomed: null,
  parX: 0,
  parY: 0,
  hover: null,

  boot(root) {
    this.root = root;
    this.low = readLow();
    root.className = "scene-root";
    root.innerHTML = "";
    const backdrop = document.createElement("img");
    backdrop.className = "scene-back";
    backdrop.alt = "";
    backdrop.draggable = false;
    backdrop.src = "art/kt-scene-spires.jpg";
    root.appendChild(backdrop);
    this.backdrop = backdrop;
    const frame = document.createElement("div");
    frame.className = "scene-frame";
    frame.innerHTML = `
      <img class="scene-art" alt="" src="art/kt-scene-spires.jpg" draggable="false">
      <div class="glow-layer"></div>
      <svg class="scene-fx" viewBox="0 0 ${ART_W} ${ART_H}">
        <defs>
          <radialGradient id="apex" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#fff4c8" stop-opacity="0.95"/>
            <stop offset="45%" stop-color="#e6b45a" stop-opacity="0.4"/>
            <stop offset="100%" stop-color="#e6b45a" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <g class="floor-lines"></g>
        <g class="hits"></g>
        <g class="dots"></g>
        <g class="beam-live">
          <linearGradient id="shaft" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#fff6d0" stop-opacity="0"/>
            <stop offset="35%" stop-color="#ffe7a8" stop-opacity="0.9"/>
            <stop offset="100%" stop-color="#e6b45a" stop-opacity="0"/>
          </linearGradient>
          <rect class="beam-shaft" x="619" y="0" width="6" height="101" fill="url(#shaft)"/>
          <ellipse class="beam-apex" cx="622" cy="101" rx="9" ry="4" fill="url(#apex)"/>
        </g>
        <path class="signal-arc" d="M860,250 Q740,40 624,108"/>
      </svg>
      <div class="scene-labels"></div>`;
    root.appendChild(frame);
    const labels = document.createElement("div");
    labels.className = "label-layer";
    root.appendChild(labels);
    this.labels = labels;
    const back = document.createElement("button");
    back.type = "button";
    back.id = "scene-back";
    back.textContent = "Back";
    back.hidden = true;
    root.appendChild(back);
    this.frame = frame;
    this.svg = frame.querySelector("svg");
    this.back = back;
    back.addEventListener("click", () => {
      if (this.onBack) this.onBack();
      else this.reset();
    });
    this._hits = DRAW.map((key) => ({
      key: key,
      id: TOWERS[key].id,
      pts: TOWERS[key].hit.split(" ").map((pair) => pair.split(",").map(Number)),
    }));
    this._buildHits();
    if (window.KT_TOWER_CONFIG) this.applyTowerConfig(window.KT_TOWER_CONFIG);
    this._buildLights();
    root.addEventListener("pointermove", (ev) => {
      if (this.narrow()) return;
      this.px = ev.clientX;
      this.py = ev.clientY;
      this._schedule();
    });
    root.addEventListener("pointerleave", () => {
      if (this.narrow()) return;
      this.px = null;
      this._schedule();
    });
    root.addEventListener("click", (ev) => {
      if (ev.target && ev.target.id === "scene-back") return;
      if (ev.target && ev.target.closest && ev.target.closest("#tooltip")) return;
      const key = this._keyAt(ev.clientX, ev.clientY);
      if (this.narrow()) {
        if (!key) {
          this._armed = null;
          this._setHover(null, null);
          return;
        }
        if (this._armed === key) {
          this.enterArmed();
          return;
        }
        this._armed = key;
        this._setHover(key, ev);
        return;
      }
      if (key && this.onSelect) this.onSelect(TOWERS[key].id);
    });
    this.ready = true;
    this.resize();
    this._watchFrames();
  },

  resize() {
    this._place(false);
  },

  setQuality(low, persist) {
    this.low = !!low;
    if (persist !== false) {
      this.userChose = true;
      writeLow(this.low);
    }
    if (this.root) this.root.classList.toggle("low-gfx", this.low);
    this._place(false);
  },

  setBots(bots) {
    const byId = {};
    (bots || []).forEach((bot) => { byId[bot.id] = bot; });
    this.byId = byId;
    const hq = (window.KT && KT.state && KT.state.hq) || {};
    const host = this.labels || this.frame.querySelector(".scene-labels");
    host.innerHTML = "";
    DRAW.forEach((key) => {
      const spec = TOWERS[key];
      const bot = byId[spec.id];
      const el = document.createElement("div");
      el.className = "lbl" + (spec.kind === "hq" ? " lbl-hq" : "");
      el.dataset.key = key;
      el.dataset.ax = spec.label[0];
      el.dataset.ay = spec.label[1];
      el.style.left = "0px";
      el.style.top = "0px";
      const name = document.createElement("div");
      name.className = "lbl-name";
      name.textContent = spec.title;
      el.appendChild(name);
      if (spec.kind === "hq") {
        if (hq.combined) {
          const value = document.createElement("div");
          value.className = "lbl-pct " + (typeof hq.combined_sim === "number" && hq.combined_sim < 0 ? "down" : "up");
          value.textContent = hq.combined;
          el.appendChild(value);
        }
      } else if (spec.kind === "slot" || (bot && bot.coming_soon)) {
        const sub = document.createElement("div");
        sub.className = "lbl-sub";
        sub.textContent = "COMING SOON";
        el.appendChild(sub);
      } else {
        const sub = document.createElement("div");
        sub.className = "lbl-sub";
        sub.textContent = ((bot && bot.status) || "FIRST TOUCH").toUpperCase();
        el.appendChild(sub);
        const pnl = money(bot);
        if (pnl.text) {
          const value = document.createElement("div");
          value.className = "lbl-pct " + pnl.cls;
          value.textContent = pnl.text;
          el.appendChild(value);
        }
      }
      host.appendChild(el);
      const dot = this.svg.querySelector('.dot[data-key="' + key + '"]');
      if (dot) {
        let tone = "dim";
        const status = (bot && bot.room_signal && bot.room_signal.status) || "";
        if (spec.kind === "slot" || (bot && bot.coming_soon) || !bot || !bot.has_plan) tone = "dim";
        else if (status.indexOf("TARGET") === 0 || status.indexOf("STOP") === 0) tone = "flash";
        else if (bot.room_mode === "live") tone = "live";
        else if (spec.kind === "hq") tone = "wait";
        else tone = "wait";
        dot.setAttribute("data-tone", tone);
      }
    });
    if (this.s) this._layoutLabels();
  },

  setBeams(map) {
    this.beams = map || {};
    if (this.root) this.root.classList.toggle("beam-armed", !!(this.beams.the_call || this.beams.hq));
  },

  pulse(ids) {
    (ids || []).forEach((id) => { this.beamPulse[id] = 1; });
    if (!this.root) return;
    this.root.classList.add("flare");
    const arc = this.svg.querySelector(".signal-arc");
    if (arc) {
      arc.style.animation = "none";
      void arc.getBoundingClientRect();
      arc.style.animation = "";
    }
    clearTimeout(this._flareTimer);
    this._flareTimer = setTimeout(() => {
      if (this.root) this.root.classList.remove("flare");
    }, 2800);
  },

  select() {
    this._setHover(null, null);
    this.zoomed = null;
    this._focus = null;
    if (this.back) this.back.hidden = true;
    this._place(false);
  },

  focusTower(id, zoomIn) {
    if (!this.frame || this.tx == null) return;
    const spec = this._spec(id);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const z = zoomIn && !reduced ? 1.08 : 1;
    const tip = spec ? this.tipOf(spec.key) : [ART_W / 2, ART_H / 2];
    const tx = this.tx + tip[0] * this.s * (1 - z);
    const ty = this.ty + tip[1] * this.s * (1 - z);
    this._focus = zoomIn ? id : null;
    const ease = reduced ? "none" : "transform 520ms cubic-bezier(0.42, 0, 0.58, 1)";
    this.frame.style.willChange = "transform";
    this.frame.style.transition = ease;
    this.frame.style.transform = "translate(" + Math.round(tx) + "px," + Math.round(ty) + "px) scale(" + (this.s * z).toFixed(4) + ")";
    if (this.labels) {
      this.labels.style.willChange = "transform";
      this.labels.style.transition = ease;
      this.labels.style.transformOrigin = this.tx + "px " + this.ty + "px";
      this.labels.style.transform = "translate(" + Math.round(tx - this.tx) + "px," + Math.round(ty - this.ty) + "px) scale(" + z + ")";
    }
  },

  reset() {
    this.select();
  },

  showHover(id) {
    const spec = this._spec(id);
    this._setHover(spec ? spec.key : null, null);
  },

  _spec(id) {
    return DRAW.map((key) => TOWERS[key]).find((spec) => spec.id === id) || null;
  },

  _buildHits() {
    const hits = this.svg.querySelector(".hits");
    const dots = this.svg.querySelector(".dots");
    const lines = this.svg.querySelector(".floor-lines");
    const hq = TOWERS.hq.base;
    DRAW.forEach((key) => {
      const spec = TOWERS[key];
      spec.key = key;
      if (key !== "hq") {
        const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
        line.setAttribute("x1", hq[0]);
        line.setAttribute("y1", hq[1]);
        line.setAttribute("x2", spec.base[0]);
        line.setAttribute("y2", spec.base[1]);
        line.setAttribute("class", "floor-line" + (spec.kind === "call" ? " floor-call" : ""));
        lines.appendChild(line);
      }
      const poly = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
      poly.setAttribute("points", spec.hit);
      poly.setAttribute("class", "hit");
      poly.dataset.id = spec.id;
      poly.dataset.key = key;
      hits.appendChild(poly);
      const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      dot.setAttribute("cx", spec.dot[0]);
      dot.setAttribute("cy", spec.dot[1]);
      dot.setAttribute("r", spec.kind === "hq" ? 6 : 5);
      dot.setAttribute("class", "dot");
      dot.dataset.key = key;
      dot.dataset.tone = spec.kind === "slot" ? "idle" : "wait";
      dots.appendChild(dot);
    });
  },

  tipOf(key) {
    const spec = TOWERS[key];
    const cfg = window.KT_TOWER_CONFIG && KT_TOWER_CONFIG.towers && KT_TOWER_CONFIG.towers[key];
    const tip = (cfg && cfg.tip) || (spec && spec.tip);
    if (tip && tip.length === 2) return [Number(tip[0]), Number(tip[1])];
    const pts = spec.hit.split(" ").map((pair) => pair.split(",").map(Number));
    const top = pts.slice().sort((a, b) => a[1] - b[1]).slice(0, 2);
    return [(top[0][0] + top[1][0]) / 2, Math.min(top[0][1], top[1][1])];
  },

  applyTowerConfig(data) {
    if (!data || !data.towers) return;
    window.KT_TOWER_CONFIG = data;
    Object.keys(data.towers).forEach((key) => {
      const row = data.towers[key];
      if (!TOWERS[key] || !row) return;
      if (row.tip) TOWERS[key].tip = row.tip;
      if (row.hit) TOWERS[key].hit = row.hit;
      if (row.base) TOWERS[key].base = row.base;
      if (row.label) TOWERS[key].label = row.label;
    });
    if (this.svg && this.svg.querySelector(".tower-lights")) {
      this.svg.querySelector(".tower-lights").remove();
      this._buildLights();
    }
  },

  _buildLights() {
    const ns = "http://www.w3.org/2000/svg";
    const defs = this.svg.querySelector("defs");
    if (!defs.querySelector("#edge-soft")) {
      const soft = document.createElementNS(ns, "filter");
      soft.id = "edge-soft";
      soft.setAttribute("x", "-30%");
      soft.setAttribute("y", "-30%");
      soft.setAttribute("width", "160%");
      soft.setAttribute("height", "160%");
      const gau = document.createElementNS(ns, "feGaussianBlur");
      gau.setAttribute("stdDeviation", "1.4");
      soft.appendChild(gau);
      defs.appendChild(soft);
      const bloom = document.createElementNS(ns, "filter");
      bloom.id = "beam-bloom";
      bloom.setAttribute("x", "-80%");
      bloom.setAttribute("y", "-8%");
      bloom.setAttribute("width", "260%");
      bloom.setAttribute("height", "116%");
      const bg = document.createElementNS(ns, "feGaussianBlur");
      bg.setAttribute("stdDeviation", "1.8");
      bloom.appendChild(bg);
      defs.appendChild(bloom);
    }
    const host = document.createElementNS(ns, "g");
    host.setAttribute("class", "tower-lights");
    const dots = this.svg.querySelector(".dots");
    this.svg.insertBefore(host, dots);
    DRAW.forEach((key) => {
      const spec = TOWERS[key];
      const cfg = window.KT_TOWER_CONFIG && KT_TOWER_CONFIG.towers && KT_TOWER_CONFIG.towers[key];
      const hqBeam = key === "hq";
      const scale = cfg && typeof cfg.scale === "number" ? cfg.scale : (hqBeam ? 1 : 0.36);
      const bright = hqBeam ? 1 : 0.6;
      const tip = this.tipOf(key);
      const shaftW = hqBeam ? 4 : Math.max(3, 4 * Math.max(scale, 0.6));
      const top = 0;
      const gid = "beam-" + key;
      let grad = defs.querySelector("#" + gid);
      if (grad) grad.remove();
      grad = document.createElementNS(ns, "linearGradient");
      grad.id = gid;
      grad.setAttribute("gradientUnits", "userSpaceOnUse");
      grad.setAttribute("x1", tip[0]);
      grad.setAttribute("y1", tip[1]);
      grad.setAttribute("x2", tip[0]);
      grad.setAttribute("y2", top);
      [["0%", "#fff6d0", 0.95 * bright], ["28%", "#ffe7a8", 0.7 * bright], ["100%", "#ffe7a8", 0.15 * bright]].forEach((stop) => {
        const node = document.createElementNS(ns, "stop");
        node.setAttribute("offset", stop[0]);
        node.setAttribute("stop-color", stop[1]);
        node.setAttribute("stop-opacity", stop[2]);
        grad.appendChild(node);
      });
      defs.appendChild(grad);
      const group = document.createElementNS(ns, "g");
      group.setAttribute("class", "tower-light");
      group.dataset.key = key;
      const edge = document.createElementNS(ns, "polygon");
      edge.setAttribute("points", spec.hit);
      edge.setAttribute("class", "tower-edge");
      edge.setAttribute("filter", "url(#edge-soft)");
      const bloomRect = document.createElementNS(ns, "rect");
      const bloomW = hqBeam ? 14 : Math.max(10, 16 * bright);
      bloomRect.setAttribute("x", tip[0] - bloomW / 2);
      bloomRect.setAttribute("y", top);
      bloomRect.setAttribute("width", bloomW);
      bloomRect.setAttribute("height", tip[1] - top);
      bloomRect.setAttribute("fill", "url(#" + gid + ")");
      bloomRect.setAttribute("class", "tower-bloom");
      bloomRect.setAttribute("filter", "url(#beam-bloom)");
      const shaft = document.createElementNS(ns, "rect");
      shaft.setAttribute("x", tip[0] - shaftW / 2);
      shaft.setAttribute("y", top);
      shaft.setAttribute("width", shaftW);
      shaft.setAttribute("height", tip[1] - top);
      shaft.setAttribute("fill", "url(#" + gid + ")");
      shaft.setAttribute("class", "tower-shaft");
      const core = document.createElementNS(ns, "rect");
      const coreW = hqBeam ? 1.6 : 1.4;
      core.setAttribute("x", tip[0] - coreW / 2);
      core.setAttribute("y", top);
      core.setAttribute("width", coreW);
      core.setAttribute("height", tip[1] - top);
      core.setAttribute("fill", "#fff6d0");
      core.setAttribute("fill-opacity", String(0.9 * bright));
      core.setAttribute("class", "tower-core");
      group.appendChild(edge);
      group.appendChild(bloomRect);
      group.appendChild(shaft);
      group.appendChild(core);
      host.appendChild(group);
    });
  },

  _setHover(key, ev) {
    if (key === this.hover) return;
    this.hover = key;
    this.svg.querySelectorAll(".tower-light").forEach((node) => {
      node.classList.toggle("on", node.dataset.key === key);
    });
    if (this.labels) {
      this.labels.querySelectorAll(".lbl").forEach((node) => {
        node.classList.toggle("hot", node.dataset.key === key);
      });
    }
    if (this.root) this.root.style.cursor = key ? "pointer" : "default";
    if (this.onHover) this.onHover(key ? TOWERS[key].id : null, ev || null);
  },

  _schedule() {
    if (this._raf) return;
    this._raf = requestAnimationFrame(() => {
      this._raf = 0;
      this._pointerFrame();
    });
  },

  _pointerFrame() {
    if (this.px == null) {
      this._setHover(null, null);
      return;
    }
    this._setHover(this._keyAt(this.px, this.py), { clientX: this.px, clientY: this.py });
  },

  narrow() {
    return window.matchMedia("(max-width: 1099px)").matches;
  },

  enterArmed() {
    if (!this.hover || !TOWERS[this.hover]) return;
    if (this.onSelect) this.onSelect(TOWERS[this.hover].id);
  },

  _keyAt(clientX, clientY) {
    if (!this.box || !this.s) return null;
    const x = (clientX - this.box.left - this.tx) / this.s;
    const y = (clientY - this.box.top - this.ty) / this.s;
    for (let i = this._hits.length - 1; i >= 0; i -= 1) {
      if (inside(x, y, this._hits[i].pts)) return this._hits[i].key;
    }
    if (!this.narrow()) return null;
    const pad = 22 / this.s;
    let best = null;
    let bestD = pad * pad;
    this._hits.forEach((hit) => {
      const cx = hit.pts.reduce((sum, p) => sum + p[0], 0) / hit.pts.length;
      const cy = hit.pts.reduce((sum, p) => sum + p[1], 0) / hit.pts.length;
      const d = (cx - x) * (cx - x) + (cy - y) * (cy - y);
      if (d < bestD) {
        bestD = d;
        best = hit.key;
      }
    });
    return best;
  },

  _watchFrames() {
    const saved = storedQuality();
    if (saved === "high" || saved === "low") return;
    let last = performance.now();
    let frames = 0;
    let slow = 0;
    const step = (now) => {
      const dt = now - last;
      last = now;
      if (frames && dt > 28) slow += 1;
      frames += 1;
      if (frames < 40) {
        requestAnimationFrame(step);
        return;
      }
      if (slow / frames > 0.35) this.setQuality(true, false);
    };
    requestAnimationFrame(step);
  },

  _phoneCity() {
    if (this.zoomed || !this.root) return false;
    const sw = this.root.clientWidth || 0;
    const sh = this.root.clientHeight || 0;
    return sw > 0 && sw <= 600 && sh > sw;
  },

  _fitCity(sw, sh, city) {
    const focalW = city.focalW;
    const focalH = city.focalH;
    const s = Math.min(sw / focalW, sh / focalH);
    const vw = sw / s;
    const vh = sh / s;
    const plateL = -city.padX;
    const plateT = -city.padY;
    let winL = city.focalX + (focalW - vw) / 2;
    const extraY = Math.max(0, vh - focalH);
    // Spare height sits above the towers, in the sky, so the floor of the
    // picture stays on the bottom of the stage.
    let winT = city.focalY - extraY;
    const maxL = plateL + city.w - vw;
    const maxT = plateT + city.h - vh;
    if (winL < plateL) winL = plateL;
    if (winL > maxL) winL = maxL;
    if (winT < plateT) winT = plateT;
    if (winT > maxT) winT = maxT;
    return { s: s, tx: -winL * s, ty: -winT * s };
  },

  _place(animate) {
    if (!this.root || !this.frame) return;
    const sw = this.root.clientWidth || 800;
    const sh = this.root.clientHeight || 500;
    const rect = this.root.getBoundingClientRect();
    this.box = { left: rect.left, top: rect.top };
    const phone = this._phoneCity();
    const city = !phone && window.KT_CITY && window.KT_CITY.w ? window.KT_CITY : null;
    this.root.classList.toggle("city-ext", !!city);
    this.root.classList.toggle("phone-city", phone);
    let s = Math.min(sw / ART_W, sh / ART_H);
    let tx = (sw - ART_W * s) / 2;
    let ty = (sh - ART_H * s) / 2;
    if (phone) {
      const x0 = 134;
      const x1 = 1189;
      s = (sw * 0.9) / (x1 - x0);
      const mid = (x0 + x1) / 2;
      tx = sw / 2 - mid * s;
      const roof = 101;
      const base = 657;
      const mass = (base - roof) * s;
      const top = Math.max(8, (sh - mass) * 0.34);
      ty = top - roof * s;
    } else if (city) {
      const placed = this._fitCity(sw, sh, city);
      s = placed.s;
      tx = placed.tx;
      ty = placed.ty;
    }
    tx = Math.round(tx);
    ty = Math.round(ty);
    this.tx = tx;
    this.ty = ty;
    this.s = s;
    const art = this.frame.querySelector(".scene-art");
    const need = Math.max(sw, ART_W * s) * (window.devicePixelRatio || 1);
    const want = city ? city.src : (window.ktPlate ? ktPlate("city", need) : "art/kt-scene-spires.jpg");
    if (art && art.getAttribute("src") !== want) {
      art.onerror = () => { art.onerror = null; art.src = "art/kt-scene-spires.jpg"; };
      art.setAttribute("src", want);
    }
    if (city && art) {
      art.style.left = (-city.padX) + "px";
      art.style.top = (-city.padY) + "px";
      art.style.width = city.w + "px";
      art.style.height = city.h + "px";
    }
    if (city) {
      if (this.backdrop) this.backdrop.style.display = "none";
    } else {
      if (this.backdrop) this.backdrop.style.display = "";
      this._placeBackdrop(sw, sh, tx, ty, s, want);
    }
    const labelPx = phone ? 11 : (s < 0.9 ? Math.round(Math.min(16, Math.max(13, 10 / Math.max(s, 0.3)))) : 13);
    this.root.style.setProperty("--lbl", labelPx + "px");
    this.frame.style.transition = "none";
    this.frame.style.transform = "translate(" + tx + "px," + ty + "px) scale(" + s.toFixed(4) + ")";
    if (this.labels) {
      this.labels.style.transition = "none";
      this.labels.style.transform = "none";
    }
    this._layoutLabels();
    this.root.classList.toggle("low-gfx", !!this.low);
  },

  _layoutLabels() {
    const host = this.labels;
    if (!host || this.tx == null) return;
    const s = this.s;
    const tx = this.tx;
    const ty = this.ty;
    const phone = this.root && this.root.classList.contains("phone-city");
    let svg = host.querySelector("svg.leaders");
    if (!svg) {
      svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("class", "leaders");
      host.prepend(svg);
    }
    svg.setAttribute("width", String(host.clientWidth || 0));
    svg.setAttribute("height", String(host.clientHeight || 0));
    svg.replaceChildren();
    const order = ["hq", "the_call", "mid_left", "far_right", "far_left", "front_right"];
    const nodes = order.map((key) => host.querySelector('.lbl[data-key="' + key + '"]')).filter(Boolean);
    const placed = [];
    const gap = 4;
    const overlaps = (box) => placed.some((other) => box.l < other.r + gap && box.r > other.l - gap && box.t < other.b + gap && box.b > other.t - gap);
    nodes.forEach((node) => {
      const ax = Number(node.dataset.ax) * s + tx;
      const tip = this.tipOf(node.dataset.key);
      const tipY = ty + tip[1] * s;
      const ay = Math.min(Number(node.dataset.ay) * s + ty, tipY - 10);
      node.style.left = ax + "px";
      node.style.top = ay + "px";
      const w = node.offsetWidth || 40;
      const h = node.offsetHeight || 16;
      let cx = ax;
      let bottom = ay;
      if (true) {
        const shifts = [[0, 0]];
        for (let i = 1; i <= 8; i += 1) shifts.push([0, -i * 12]);
        for (let i = 1; i <= 5; i += 1) {
          shifts.push([-i * 16, -6]);
          shifts.push([i * 16, -6]);
          shifts.push([-i * 16, -22]);
          shifts.push([i * 16, -22]);
        }
        const sw = host.clientWidth || 320;
        const sh = host.clientHeight || 500;
        for (let i = 0; i < shifts.length; i += 1) {
          const left = ax + shifts[i][0] - w / 2;
          const top = ay + shifts[i][1] - h;
          if (left < 2 || left + w > sw - 2 || top < 2 || top + h > sh - 2) continue;
          const box = { l: left, t: top, r: left + w, b: top + h };
          if (!overlaps(box)) {
            cx = ax + shifts[i][0];
            bottom = ay + shifts[i][1];
            break;
          }
        }
      }
      node.style.left = cx + "px";
      node.style.top = bottom + "px";
      placed.push({ l: cx - w / 2, t: bottom - h, r: cx + w / 2, b: bottom });
      if (Math.abs(cx - ax) > 6 || Math.abs(bottom - ay) > 6) {
        const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
        line.setAttribute("x1", String(cx));
        line.setAttribute("y1", String(bottom));
        line.setAttribute("x2", String(ax));
        line.setAttribute("y2", String(ay + 10));
        line.setAttribute("stroke", "rgba(212,162,76,0.85)");
        line.setAttribute("stroke-width", "1");
        svg.appendChild(line);
      }
    });
  },

  _fitPlate(back, plate, tx, ty, s) {
    back.classList.remove("scene-back-blur");
    if (back.getAttribute("src") !== plate.src) back.src = plate.src;
    back.style.width = Math.round(plate.w * s) + "px";
    back.style.height = Math.round(plate.h * s) + "px";
    back.style.left = Math.round(tx - (plate.bandX || 0) * s) + "px";
    back.style.top = Math.round(ty - (plate.bandY || 0) * s) + "px";
  },

  _placeBackdrop(sw, sh, tx, ty, s, artSrc) {
    const back = this.backdrop;
    if (!back) return;
    const portrait = window.KT_PORTRAIT;
    const wide = window.KT_WIDE;
    if (this._phoneCity() && portrait && portrait.w) {
      this._fitPlate(back, portrait, tx, ty, s);
      return;
    }
    if (wide && wide.w && sw / Math.max(sh, 1) > ART_W / ART_H + 0.02) {
      this._fitPlate(back, wide, tx, ty, s);
      return;
    }
    back.classList.add("scene-back-blur");
    const src = artSrc || "art/kt-scene-spires.jpg";
    if (back.getAttribute("src") !== src) back.src = src;
    const cover = Math.max(sw / ART_W, sh / ART_H);
    const bw = ART_W * cover;
    const bh = ART_H * cover;
    back.style.width = Math.round(bw) + "px";
    back.style.height = Math.round(bh) + "px";
    back.style.left = Math.round((sw - bw) / 2) + "px";
    back.style.top = Math.round((sh - bh) / 2) + "px";
  },
};

window.KTScene = KTScene;
