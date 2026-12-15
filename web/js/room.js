/* Interior rooms. Screens are drawn at the mockup's panel sizes, then
   perspective-warped onto the plate with the same corner solve as comp.py.
   The plate image and the overlay share one box, so a corner in plate pixels
   is the same pixel on both. A video can replace the plate later. */
const ROOM_W = 1280;
const ROOM_H = 720;
const ROOM_S = ROOM_W / 1024;
const GOLD = "#deb450";
const GRN = "#46e182";
const RED = "#ff5555";
const WHT = "#ebebeb";
const GRY = "#969696";
const INSET = 3;
const LOOPS = {
  hq: { src: "art/robot/hq-loop.webm", x: 400 / 3, y: 960 / 3, w: 2133 / 3, h: 1200 / 3 },
  the_call: { src: "art/robot/call-loop.webm", x: 0, y: 560 / 3, w: 2844 / 3, h: 1600 / 3 },
};

const ROOMS = {
  the_call: {
    plate: "art/kt-room-the-call.jpg",
    video: null,
    robot: [[225, 200], [345, 200], [350, 300], [330, 360], [210, 360]],
    corners: {
      tl: [[402, 101], [556, 97], [558, 198], [404, 201]],
      tm: [[567, 94], [744, 70], [746, 190], [569, 195]],
      tr: [[755, 60], [930, 25], [933, 161], [758, 180]],
      bl: [[328, 222], [498, 220], [498, 345], [328, 345]],
      bc: [[509, 217], [786, 205], [788, 366], [511, 354]],
      br: [[800, 203], [994, 175], [997, 402], [803, 373]],
    },
    size: {
      tl: [800, 500], tm: [900, 500], tr: [900, 500],
      bl: [900, 700], bc: [1400, 800], br: [1000, 1100],
    },
  },
  hq: {
    plate: "art/kt-room-hq.jpg",
    plateLarge: "art/kt-room-hq-3840.jpg",
    space: 1280,
    robot: [[282, 440], [295, 425], [328, 421], [372, 428], [380, 406], [386, 370], [412, 346], [452, 346], [482, 382], [482, 432], [476, 462], [515, 465], [515, 500], [282, 500]],
    corners: {
      top_left: [[275, 208], [506, 212], [506, 332], [275, 330]],
      top_center: [[520, 212], [759, 212], [759, 331], [520, 331]],
      top_right: [[774, 211], [1005, 200], [1005, 330], [774, 332]],
      bot_left: [[60, 342], [299, 340], [299, 478], [60, 488]],
      bot_center: [[520, 344], [758, 344], [758, 455], [520, 455]],
      bot_4: [[768, 344], [971, 341], [971, 469], [768, 455]],
      bot_right: [[981, 341], [1220, 339], [1220, 496], [981, 475]],
    },
  },
};

function solve8(A, b) {
  const n = 8;
  const M = A.map((row, i) => row.concat([b[i]]));
  for (let col = 0; col < n; col += 1) {
    let piv = col;
    for (let r = col + 1; r < n; r += 1) {
      if (Math.abs(M[r][col]) > Math.abs(M[piv][col])) piv = r;
    }
    const swap = M[col];
    M[col] = M[piv];
    M[piv] = swap;
    const div = M[col][col] || 1e-12;
    for (let c = col; c <= n; c += 1) M[col][c] /= div;
    for (let r = 0; r < n; r += 1) {
      if (r === col) continue;
      const f = M[r][col];
      for (let c = col; c <= n; c += 1) M[r][c] -= f * M[col][c];
    }
  }
  return M.map((row) => row[n]);
}

function perspectiveToSource(dst, src) {
  const A = [];
  const b = [];
  for (let i = 0; i < 4; i += 1) {
    const x = dst[i][0];
    const y = dst[i][1];
    const u = src[i][0];
    const v = src[i][1];
    A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]);
    b.push(u);
    A.push([0, 0, 0, x, y, 1, -v * x, -v * y]);
    b.push(v);
  }
  return solve8(A, b);
}

function insidePoly(x, y, poly) {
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

function insetQuad(pts, px) {
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length;
  const cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  return pts.map(([x, y]) => {
    const dx = cx - x;
    const dy = cy - y;
    const len = Math.hypot(dx, dy) || 1;
    return [x + (dx / len) * px, y + (dy / len) * px];
  });
}

function plateCorners(spec, name) {
  const scale = spec.space === 1280 ? 1 : ROOM_S;
  return insetQuad(spec.corners[name].map(([x, y]) => [x * scale, y * scale]), INSET);
}

const KTRoom = {
  open: false,
  previewName: null,
  bot: null,
  key: null,
  debug: false,

  boot(host) {
    this.host = host;
    host.innerHTML = `
      <img class="room-back" alt="">
      <div class="room-fit">
        <img class="room-plate" alt="">
        <video class="room-loop" data-key="hq" muted playsinline loop preload="auto"></video>
        <video class="room-loop" data-key="the_call" muted playsinline loop preload="auto"></video>
        <canvas class="room-overlay" width="${ROOM_W}" height="${ROOM_H}"></canvas>
      </div>
      <div class="room-stack" hidden>
        <img class="room-banner" alt="">
        <div class="room-cards"></div>
      </div>
      <button type="button" id="room-back">Back</button>`;
    this.fit = host.querySelector(".room-fit");
    this.backplate = host.querySelector(".room-back");
    this.plate = host.querySelector(".room-plate");
    this.videos = {};
    host.querySelectorAll(".room-loop").forEach((video) => {
      this.videos[video.dataset.key] = video;
    });
    this.video = this.videos.hq;
    this.overlay = host.querySelector(".room-overlay");
    this.stack = host.querySelector(".room-stack");
    this.banner = host.querySelector(".room-banner");
    this.cards = host.querySelector(".room-cards");
    host.querySelector("#room-back").addEventListener("click", () => {
      if (this.onBack) this.onBack();
    });
    host.hidden = true;
    this._preload();
  },

  _preload() {
    ["art/kt-room-hq.jpg", "art/kt-room-hq-3840.jpg", "art/kt-room-the-call.jpg", "art/kt-room-the-call-3840.jpg"].forEach((src) => {
      const img = new Image();
      img.src = src;
      if (img.decode) img.decode().catch(() => {});
    });
    Object.keys(this.videos).forEach((key) => {
      const video = this.videos[key];
      const loop = LOOPS[key];
      video.muted = true;
      video.defaultMuted = true;
      video.loop = true;
      video.autoplay = false;
      video.playsInline = true;
      video.preload = "auto";
      video.setAttribute("muted", "");
      video.setAttribute("playsinline", "");
      video.setAttribute("webkit-playsinline", "");
      video.src = loop.src;
      const prime = () => {
        video.pause();
        try { video.currentTime = 0; } catch (err) { /* first frame is enough */ }
      };
      video.addEventListener("loadeddata", prime, { once: true });
      const play = video.play();
      if (play && play.then) play.then(prime).catch(() => {});
    });
  },

  _fadeMs() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 180 : 520;
  },

  enter(bot) {
    if (!bot || bot.coming_soon || !ROOMS[bot.id]) return;
    this.bot = bot;
    this.key = bot.id;
    this.previewName = null;
    this._gen = (this._gen || 0) + 1;
    const gen = this._gen;
    clearTimeout(this._timer);
    clearTimeout(this._hideTimer);
    this._usePlate(ROOMS[bot.id]);
    this.host.hidden = false;
    this.host.classList.remove("in");
    this.open = true;
    document.body.classList.add("room-on");
    const show = () => {
      if (gen !== this._gen || !this.host) return;
      this.layout();
      this.paint(false);
      if (this._fadeMs() === 0) {
        this.host.classList.add("in");
        return;
      }
      // Two frames so the opacity-0 state paints before the fade. One frame
      // gets coalesced with removing hidden, and WebKit snaps instead of fading.
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          if (gen !== this._gen || !this.host) return;
          this.host.classList.add("in");
        });
      });
    };
    if (this.plate.complete && this.plate.naturalWidth) show();
    else this.plate.addEventListener("load", show, { once: true });
  },

  _usePlate(spec) {
    this.spec = spec;
    this.plate.src = spec.plate;
    this.plate.hidden = false;
    if (this.backplate) this.backplate.src = spec.plate;
    if (this.banner) this.banner.src = spec.plate;
    this._watch = (this._watch || 0) + 1;
    this._stopFrames();
    this._clip = null;
  },

  close(done) {
    clearTimeout(this._timer);
    this._gen = (this._gen || 0) + 1;
    const gen = this._gen;
    if (!this.host || !this.open) {
      if (done) done();
      return;
    }
    this.host.classList.remove("in");
    this.open = false;
    clearTimeout(this._hideTimer);
    this._hideTimer = setTimeout(() => {
      if (gen !== this._gen) {
        if (done) done();
        return;
      }
      Object.keys(this.videos || {}).forEach((key) => this.videos[key].pause());
      this._stopFrames();
      if (this.host) this.host.hidden = true;
      document.body.classList.remove("room-on");
      if (window.KTScene) KTScene.resize();
      if (done) done();
    }, this._fadeMs());
  },

  preview(name) {
    this.previewName = name;
    if (this.open) this.paint(true);
  },

  layout() {
    if (!this.fit || !this.host) return;
    const sw = this.host.clientWidth || 800;
    const sh = this.host.clientHeight || 500;
    const scale = Math.min(sw / ROOM_W, sh / ROOM_H);
    this._syncStack(sw, sh);
    const ox = Math.round((sw - ROOM_W * scale) / 2);
    const oy = Math.round((sh - ROOM_H * scale) / 2);
    this.fit.style.left = ox + "px";
    this.fit.style.top = oy + "px";
    this.fit.style.width = Math.round(ROOM_W * scale) + "px";
    this.fit.style.height = Math.round(ROOM_H * scale) + "px";
    this._placeLoops();
    const need = sw * (window.devicePixelRatio || 1);
    const src = this._plateSrc(need);
    if (this.plate.getAttribute("src") !== src) {
      this.plate.onerror = () => { this.plate.onerror = null; this.plate.src = this.spec.plate; };
      this.plate.src = src;
      if (this.backplate) this.backplate.src = src;
    }
  },

  _stacked() {
    if (!this.host) return false;
    return this.host.clientHeight > this.host.clientWidth && this.host.clientWidth < 1100;
  },

  _syncStack(sw, sh) {
    const stack = this._stacked();
    if (this.host) this.host.classList.toggle("room-stack-on", stack);
    if (this.stack) this.stack.hidden = !stack;
    if (this.fit) this.fit.hidden = stack;
    if (stack && this.fillCards) this.fillCards();
  },

  fillCards() {
    if (!this.cards || !this.spec) return;
    const bot = this.bot || {};
    const quote = (window.KT && KT.quotes && KT.quotes.nq) || {};
    const px = quote.price == null ? "—" : Number(quote.price).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const plan = bot.plan || bot.last_plan || {};
    const next = window.KT && KT.activity && KT.activity.service && KT.activity.service.next;
    let countdown = "—";
    if (next && next.at) {
      const ms = new Date(next.at).getTime() - Date.now();
      if (Number.isFinite(ms)) {
        const mins = Math.max(0, Math.round(ms / 60000));
        const hours = Math.floor(mins / 60);
        countdown = (hours ? hours + "h " : "") + (mins % 60) + "m";
      }
    }
    const money = (n) => (n == null || n === "" ? "—" : Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 }));
    const near = (n) => {
      const last = quote.price;
      return typeof n === "number" && typeof last === "number" && last !== 0 && Math.abs(n - last) / Math.abs(last) <= 0.015;
    };
    const moneyNear = (n) => near(n) ? money(n) : "—";
    const record = bot.record || {};
    const cards = this.key === "hq" ? this._hqCards(px, countdown) : [
      ["Price", `<div class="px">${esc(px)}</div><div class="muted">${esc(quote.label || "NQ")}</div>`],
      ["Plan", `<div class="px">${esc(String(plan.direction || "—").toUpperCase())}</div>
        <div class="rowline"><span>Entry</span><b>${moneyNear(plan.entry)}</b></div>
        <div class="rowline"><span>Stop</span><b>${moneyNear(plan.stop)}</b></div>
        <div class="rowline"><span>Target</span><b>${moneyNear(plan.tp1)}</b></div>`],
      ["Chart", `<canvas class="room-card-chart"></canvas>`],
      ["Stats", `<div class="px">${esc(record.label || "—")}</div><div class="muted">${record.win_rate == null ? "" : Math.round(record.win_rate * 100) + "% wins"}</div>`],
      ["Next plan", `<div class="px">${esc(countdown)}</div><div class="muted">${esc((next && next.label) || "9:20 AM ET")}</div>`],
    ];
    this.cards.innerHTML = cards.map((card) => `<article class="room-card"><h3>${card[0]}</h3>${card[1]}</article>`).join("");
    const canvas = this.cards.querySelector(".room-card-chart");
    if (canvas && window.KTChart) {
      const last = quote.price;
      const candles = (window.KT && KT.quotes && KT.quotes.candles) || [];
      const lines = ((window.KT && KT.quotes && KT.quotes.lines) || []).filter((line) => {
        if (typeof line.value !== "number" || typeof last !== "number" || !last) return false;
        return Math.abs(line.value - last) / Math.abs(last) <= 0.015;
      });
      KTChart.draw(canvas, { candles, lines, last });
    }
  },

  _hqCards(px, countdown) {
    const hq = (window.KT && KT.state && KT.state.hq) || {};
    const vix = (window.KT && KT.quotes && KT.quotes.vix) || {};
    const market = (window.KT && KT.state && KT.state.market) || {};
    const vixPx = vix.price == null ? "—" : Number(vix.price).toLocaleString(undefined, { maximumFractionDigits: 2 });
    return [
      ["Sim P&L", `<div class="px">${esc(hq.combined || "—")}</div>`],
      ["Price", `<div class="px">${esc(px)}</div><div class="muted">NQ</div>`],
      ["Chart", `<canvas class="room-card-chart"></canvas>`],
      ["VIX", `<div class="px">${esc(vixPx)}</div>`],
      ["Clock", `<div class="px">${esc(market.clock || "—")}</div><div class="muted">${esc(market.label || "")}</div>`],
      ["Next plan", `<div class="px">${esc(countdown)}</div>`],
    ];
  },

  paint(shimmer) {
    if (!this.spec || !this.overlay) return;
    const low = document.body.classList.contains("low-gfx");
    const dpr = low ? 1 : Math.max(2, Math.min(window.devicePixelRatio || 1, 3));
    const cssW = this.fit.clientWidth || ROOM_W;
    const cssH = this.fit.clientHeight || ROOM_H;
    const pxW = low ? ROOM_W : Math.min(4096, Math.max(ROOM_W * 3, Math.round(cssW * dpr)));
    const pxH = low ? ROOM_H : Math.round(pxW * ROOM_H / ROOM_W);
    if (this.overlay.width !== pxW || this.overlay.height !== pxH) {
      this.overlay.width = pxW;
      this.overlay.height = pxH;
    }
    if (this.robotCanvas && (this.robotCanvas.width !== pxW || this.robotCanvas.height !== pxH)) {
      this.robotCanvas.width = pxW;
      this.robotCanvas.height = pxH;
    }
    this._pixel = pxW / ROOM_W;
    const ctx = this.overlay.getContext("2d");
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, pxW, pxH);
    const bot = this.bot || {};
    this._playRobot(bot);
    const panels = this.key === "hq" ? this._hqPanels() : this._panels(bot);
    Object.keys(this.spec.corners).forEach((name) => {
      const panel = panels[name];
      if (!panel) return;
      const dst = plateCorners(this.spec, name).map(([x, y]) => [x * this._pixel, y * this._pixel]);
      this._warp(panel, dst, ctx);
      this._strokeQuad(ctx, dst);
    });
    this._clearRobot(ctx);
    if (this.debug) this._debugCorners(ctx);
    if (shimmer && !document.body.classList.contains("low-gfx")) {
      this.overlay.classList.add("shimmer");
      setTimeout(() => this.overlay.classList.remove("shimmer"), 420);
    }
  },

  _warp(src, dst, ctx) {
    const sw = src.width;
    const sh = src.height;
    const srcPts = [[0, 0], [sw, 0], [sw, sh], [0, sh]];
    const coeff = perspectiveToSource(dst, srcPts);
    const sdata = src.getContext("2d").getImageData(0, 0, sw, sh).data;
    const destW = ctx.canvas.width;
    const destH = ctx.canvas.height;
    let x0 = destW;
    let y0 = destH;
    let x1 = 0;
    let y1 = 0;
    dst.forEach(([x, y]) => {
      x0 = Math.min(x0, x);
      y0 = Math.min(y0, y);
      x1 = Math.max(x1, x);
      y1 = Math.max(y1, y);
    });
    x0 = Math.max(0, Math.floor(x0));
    y0 = Math.max(0, Math.floor(y0));
    x1 = Math.min(destW, Math.ceil(x1));
    y1 = Math.min(destH, Math.ceil(y1));
    const bw = x1 - x0;
    const bh = y1 - y0;
    if (bw < 2 || bh < 2) return;
    const image = ctx.getImageData(x0, y0, bw, bh);
    const pix = image.data;
    const [a, b, c, d, e, f, g, h] = coeff;
    for (let y = y0; y < y1; y += 1) {
      for (let x = x0; x < x1; x += 1) {
        if (!insidePoly(x + 0.5, y + 0.5, dst)) continue;
        const den = g * x + h * y + 1;
        const sx = (a * x + b * y + c) / den;
        const sy = (d * x + e * y + f) / den;
        if (sx < 0 || sy < 0 || sx >= sw - 1 || sy >= sh - 1) continue;
        const xA = Math.floor(sx);
        const yA = Math.floor(sy);
        const fx = sx - xA;
        const fy = sy - yA;
        const i00 = (yA * sw + xA) * 4;
        const i10 = i00 + 4;
        const i01 = i00 + sw * 4;
        const i11 = i01 + 4;
        const o = ((y - y0) * bw + (x - x0)) * 4;
        for (let k = 0; k < 4; k += 1) {
          const v = sdata[i00 + k] * (1 - fx) * (1 - fy)
            + sdata[i10 + k] * fx * (1 - fy)
            + sdata[i01 + k] * (1 - fx) * fy
            + sdata[i11 + k] * fx * fy;
          pix[o + k] = v;
        }
      }
    }
    ctx.putImageData(image, x0, y0);
  },

  _frameSpec() {
    const mask = window.KT_ROBOT || {};
    const spec = this.key === "hq" ? mask.hq : mask.call;
    return spec && spec.cellW ? spec : null;
  },

  _robotPoints() {
    const spec = this._frameSpec();
    return (spec && spec.poly && spec.poly.length) ? spec.poly : [];
  },

  _clipName(bot) {
    if (this.previewName === "trade") return "in-trade";
    if (this.previewName === "target") return "target";
    if (this.previewName === "waiting" || this.previewName === "idle") return "waiting";
    const status = (bot.room_signal && bot.room_signal.status) || "";
    if (status.indexOf("TARGET") === 0) return "target";
    if (status.indexOf("STOP") === 0) return "stopped";
    if (bot.room_mode === "live") return "in-trade";
    return "waiting";
  },

  _applyClipPath(node) {
    if (!node) return;
    const poly = this._robotPoints().map(([x, y]) => {
      return (x / ROOM_W * 100).toFixed(2) + "% " + (y / ROOM_H * 100).toFixed(2) + "%";
    }).join(", ");
    node.style.clipPath = poly ? "polygon(" + poly + ")" : "none";
  },

  _placeLoops() {
    Object.keys(this.videos || {}).forEach((key) => {
      const video = this.videos[key];
      const loop = LOOPS[key];
      if (!video || !loop) return;
      video.style.left = (loop.x / ROOM_W * 100) + "%";
      video.style.top = (loop.y / ROOM_H * 100) + "%";
      video.style.width = (loop.w / ROOM_W * 100) + "%";
      video.style.height = (loop.h / ROOM_H * 100) + "%";
    });
  },

  _playRobot(bot) {
    this.plate.hidden = false;
    const active = this.key === "the_call" ? "the_call" : "hq";
    const show = !this._stacked() && !!this.spec && !!LOOPS[active];
    Object.keys(this.videos || {}).forEach((key) => {
      const video = this.videos[key];
      const on = show && key === active;
      video.classList.toggle("on", on);
      if (!on) {
        video.pause();
        return;
      }
      const start = () => {
        if (!this.open || this.key !== active) return;
        const play = video.play();
        if (play && play.then) {
          play.then(() => this._watchLoop(video)).catch(() => {
            video.classList.remove("on");
          });
        }
      };
      if (video.readyState >= 2) start();
      else video.addEventListener("loadeddata", start, { once: true });
    });
    if (bot) this._clip = active;
  },

  _watchLoop(video) {
    const mark = video.currentTime || 0;
    clearTimeout(this._loopTimer);
    this._loopTimer = setTimeout(() => {
      if (!this.open || !video.classList.contains("on")) return;
      if ((video.currentTime || 0) < mark + 0.04) {
        video.classList.remove("on");
        video.pause();
      }
    }, 1600);
  },

  _armStall(room, clip) {
    this._stallRoom = room;
    this._stallClip = clip;
    this._stallLast = this.video ? (this.video.currentTime || 0) : 0;
    this._stallAt = performance.now();
    if (this._stallLoop) return;
    const step = (now) => {
      this._stallLoop = requestAnimationFrame(step);
      if (!this.open || this._usingFrames || !this.video || this.video.hidden) {
        this._stallLast = this.video ? (this.video.currentTime || 0) : 0;
        this._stallAt = now;
        return;
      }
      const clock = this.video.currentTime || 0;
      if (clock + 0.05 < this._stallLast || clock > this._stallLast + 0.02) {
        this._stallLast = clock;
        this._stallAt = now;
        return;
      }
      if (now - this._stallAt > 1500) this._startFrames(this._stallRoom, this._stallClip);
    };
    this._stallLoop = requestAnimationFrame(step);
  },

  _startFrames(room, clip) {
    if (!this.robotCanvas) return;
    const key = room + "-" + clip;
    this.video.hidden = true;
    this._usingFrames = true;
    this.robotCanvas.hidden = false;
    if (this._sheetKey === key && this._frameLoop && this._sheet && this._sheet.complete) return;
    if (this._frameLoop) cancelAnimationFrame(this._frameLoop);
    this._frameLoop = 0;
    if (this._sheetKey === key && this._sheet && this._sheet.complete && this._sheet.naturalWidth) {
      this._runFrames();
      return;
    }
    this._sheetKey = key;
    this._frameIndex = 0;
    this._frameTime = 0;
    this._sheet = new Image();
    this._sheet.onload = () => {
      if (this._sheetKey === key) this._runFrames();
    };
    this._sheet.onerror = () => {
      if (this.robotCanvas) this.robotCanvas.hidden = true;
    };
    this._sheet.src = "art/robot/sheet-" + room + "-" + clip + ".webp";
  },

  _runFrames() {
    if (!this._usingFrames || !this.robotCanvas || !this._sheet) return;
    if (this._frameLoop) return;
    let last = performance.now();
    const step = (now) => {
      if (!this._usingFrames) {
        this._frameLoop = 0;
        return;
      }
      this._frameLoop = requestAnimationFrame(step);
      const spec = this._frameSpec() || {};
      const interval = 1000 / (spec.fps || 8);
      if (now - last < interval) return;
      last = now;
      const cols = spec.cols || 4;
      const count = spec.count || 16;
      const fw = spec.cellW || 960;
      const fh = spec.cellH || 540;
      this._frameIndex = ((this._frameIndex || 0) + 1) % count;
      this._frameTime = (this._frameTime || 0) + 1 / (spec.fps || 8);
      const canvas = this.robotCanvas;
      const ctx = canvas.getContext("2d");
      const k = canvas.width / ROOM_W;
      ctx.setTransform(k, 0, 0, k, 0, 0);
      ctx.clearRect(0, 0, ROOM_W, ROOM_H);
      const col = this._frameIndex % cols;
      const row = Math.floor(this._frameIndex / cols);
      ctx.drawImage(
        this._sheet,
        col * fw, row * fh, fw, fh,
        spec.x || 0, spec.y || 0, spec.w || ROOM_W, spec.h || ROOM_H
      );
    };
    this._frameLoop = requestAnimationFrame(step);
  },

  _stopFrames() {
    this._usingFrames = false;
    if (this._frameLoop) cancelAnimationFrame(this._frameLoop);
    this._frameLoop = 0;
    if (this.robotCanvas) this.robotCanvas.hidden = true;
  },

  layerAudit() {
    const fit = this.fit ? this.fit.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
    const plate = this.plate ? this.plate.getBoundingClientRect() : fit;
    const key = this.key === "the_call" ? "the_call" : "hq";
    const loop = LOOPS[key] || { x: 0, y: 0, w: 0, h: 0 };
    const video = this.videos && this.videos[key];
    const loopBox = video ? video.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
    const quads = [];
    if (this.spec && this.spec.corners) {
      Object.keys(this.spec.corners).forEach((name) => {
        quads.push(plateCorners(this.spec, name));
      });
    }
    const videos = document.querySelectorAll(".room-loop");
    const canvases = document.querySelectorAll(".room-robot");
    const bannerEl = this.banner;
    const banner = bannerEl ? bannerEl.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
    const box = (rect) => ({ x: rect.left, y: rect.top, w: rect.width, h: rect.height });
    return {
      key: this.key,
      stacked: !!this._stacked(),
      canvasCount: canvases.length,
      videoCount: videos.length,
      loopOn: !!(video && video.classList.contains("on")),
      fit: box(fit),
      plate: box(plate),
      loop: { x: loop.x, y: loop.y, w: loop.w, h: loop.h },
      loopBox: box(loopBox),
      banner: box(banner),
      quads: quads,
    };
  },

  motionSample() {
    const key = this.key === "the_call" ? "the_call" : "hq";
    const video = this.videos && this.videos[key];
    const time = video ? Number(video.currentTime) || 0 : 0;
    return {
      mode: video && video.classList.contains("on") ? "video" : "plate",
      currentTime: time,
      frameTime: time,
      frame: 0,
      paused: !video || !!video.paused,
    };
  },

  _hqPanels() {
    const state = (window.KT && KT.state) || {};
    const hq = state.hq || {};
    const quote = (window.KT && KT.quotes && KT.quotes.nq) || {};
    const vix = (window.KT && KT.quotes && KT.quotes.vix) || {};
    const market = state.market || {};
    const bots = state.bots || [];
    const call = bots.find((row) => row.id === "the_call") || {};
    const out = {};
    out.top_left = this._textPanel(700, 400, (d, w) => {
      this._center(d, 30, "SIM P&L", "bold 48px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 120, hq.combined || "—", "bold 90px 'DejaVu Sans', Inter, sans-serif", GRN, w);
    });
    out.top_center = this._textPanel(700, 400, (d, w) => {
      this._center(d, 16, "BOTS", "bold 52px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 88, "THE CALL", "bold 56px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 168, call.status || "—", "bold 48px 'DejaVu Sans', Inter, sans-serif", GRY, w);
      this._center(d, 250, "4 OPEN SLOTS", "bold 48px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    out.top_right = this._textPanel(700, 400, (d, w) => {
      const rec = call.record || {};
      this._center(d, 30, "RECORD", "bold 48px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 120, rec.label || "—", "bold 80px 'DejaVu Sans', Inter, sans-serif", WHT, w);
    });
    out.bot_left = this._textPanel(700, 420, (d, w) => {
      this._center(d, 18, "TODAY", "bold 54px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 100, "9:20 PLAN", "bold 48px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 175, "10:00 UPDATE", "bold 48px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 250, "16:30 GRADE", "bold 48px 'DejaVu Sans', Inter, sans-serif", WHT, w);
    });
    out.bot_center = this._textPanel(700, 360, (d, w) => {
      this._center(d, 20, quote.label || "NQ", "bold 48px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 110, this._px(quote.price), "bold 72px 'DejaVu Sans', Inter, sans-serif", WHT, w);
    });
    out.bot_4 = this._textPanel(600, 360, (d, w) => {
      this._center(d, 30, "CLOCK", "bold 42px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 120, market.clock || "—", "bold 56px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 210, market.label || "", "bold 44px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    out.bot_right = this._textPanel(700, 420, (d, w) => {
      this._center(d, 30, "VIX", "bold 48px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 120, this._px(vix.price), "bold 80px 'DejaVu Sans', Inter, sans-serif", WHT, w);
    });
    return out;
  },

  _strokeQuad(ctx, pts) {
    ctx.save();
    ctx.strokeStyle = "rgba(214, 176, 92, 0.95)";
    ctx.lineWidth = Math.max(1.5, (this._pixel || 1) * 2);
    ctx.lineJoin = "round";
    ctx.beginPath();
    pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
    ctx.closePath();
    ctx.stroke();
    ctx.restore();
  },

  _clearRobot() {
    // The loop video sits under the monitor overlay. Punching a hole here
    // used the old loose matte and erased screen text.
  },

  _debugCorners(ctx) {
    ctx.save();
    ctx.strokeStyle = "#ff00ff";
    ctx.lineWidth = 2;
    Object.keys(this.spec.corners).forEach((name) => {
      const pts = plateCorners(this.spec, name);
      ctx.beginPath();
      pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
      ctx.closePath();
      ctx.stroke();
    });
    ctx.restore();
  },

  _plateSrc(need) {
    if (this.key === "hq") return need > 2000 ? "art/kt-room-hq-3840.jpg" : "art/kt-room-hq.jpg";
    if (need > 3000) return "art/kt-room-the-call-3840.jpg";
    return window.ktPlate ? ktPlate("room", need) : "art/kt-room-the-call.jpg";
  },

  _idle(bot) {
    const header = window.KT && KT.quotes && KT.quotes.nq && KT.quotes.nq.price;
    const entry = bot.plan && bot.plan.entry;
    const live = bot.room_mode === "live" && this._near(entry, header);
    return !live;
  },

  _panels(bot) {
    if (this._idle(bot)) return this._idlePanels(bot);
    const signal = this._signal(bot);
    const plan = bot.plan || {};
    const record = bot.record || {};
    const quote = (window.KT && KT.quotes && KT.quotes.nq) || {};
    const market = (window.KT && KT.state && KT.state.market) || {};
    const feed = (window.KT && KT.quotes && KT.quotes.status) || "OFFLINE";
    const pnl = this._pnl(bot);
    const out = {};
    out.tl = this._textPanel(800, 500, (d, w) => {
      this._center(d, 50, "TODAY'S P&L", "bold 60px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 170, pnl.text || "—", "bold 190px 'DejaVu Sans', Inter, sans-serif", pnl.color, w);
      this._center(d, 400, "SIM ONLY", "50px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    out.tm = this._textPanel(900, 500, (d, w) => {
      const code = (window.KT && KT.quotes && KT.quotes.nq && KT.quotes.nq.label) || "";
      this._center(d, 45, code ? "NQ  " + code.replace("NQ ", "") : "NQ", "bold 70px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 140, this._px(quote.price), "bold 140px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 320, market.label || "—", "bold 60px 'DejaVu Sans', Inter, sans-serif", GRN, w);
      this._center(d, 400, "DATA: " + feed, "48px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    const wins = record.wins || 0;
    const losses = record.losses || 0;
    const rate = record.win_rate == null ? "" : Math.round(record.win_rate * 100) + "% WINS";
    out.tr = this._textPanel(900, 500, (d, w) => {
      this._center(d, 45, "RECORD", "bold 65px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 140, wins + " - " + losses, "bold 150px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 330, rate, "bold 70px 'DejaVu Sans', Inter, sans-serif", GRN, w);
    });
    out.bl = this._textPanel(900, 700, (d) => {
      this._at(d, 230, 40, "GAME PLAN", "bold 72px 'DejaVu Sans', Inter, sans-serif", GOLD);
      this._at(d, 230, 140, (plan.direction || "—").toUpperCase(), "bold 120px 'DejaVu Sans', Inter, sans-serif", (plan.direction || "").toLowerCase() === "long" ? GRN : RED);
      const rows = [
        ["ENTRY", plan.entry, WHT],
        ["STOP", plan.stop, RED],
        ["TARGET 1", plan.tp1, GRN],
        ["TARGET 2", plan.t2, GRN],
      ];
      rows.forEach((row, i) => {
        const y = 310 + i * 95;
        this._at(d, 230, y, row[0], "58px 'DejaVu Sans', Inter, sans-serif", GRY);
        const text = row[1] == null ? "—" : Number(row[1]).toLocaleString(undefined, { maximumFractionDigits: 2 });
        d.font = "bold 62px 'DejaVu Sans', Inter, sans-serif";
        d.fillStyle = row[2];
        this._at(d, 820 - d.measureText(text).width, y, text, "bold 62px 'DejaVu Sans', Inter, sans-serif", row[2]);
      });
    });
    out.bc = this._chartPanel(1400, 800, bot);
    out.br = this._textPanel(1000, 1100, (d, w) => {
      this._center(d, 50, "SIGNAL", "bold 90px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 200, signal.action || "—", "bold 170px 'DejaVu Sans', Inter, sans-serif", signal.action === "BUY" ? GRN : RED, w);
      this._center(d, 410, signal.at || "at the 9:30 open", "66px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      d.strokeStyle = "#5a461e";
      d.lineWidth = 4;
      d.beginPath();
      d.moveTo(80, 540);
      d.lineTo(920, 540);
      d.stroke();
      this._center(d, 590, "AIMING FOR", "bold 60px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 690, signal.aim || "", "66px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 800, "first", "66px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 930, signal.line || "", "bold 52px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    return out;
  },

  _textPanel(w, h, draw) {
    const canvas = document.createElement("canvas");
    const factor = Math.max(4, Math.round((this._pixel || 1) * 2));
    canvas.width = Math.round(w * factor);
    canvas.height = Math.round(h * factor);
    const d = canvas.getContext("2d");
    d.setTransform(factor, 0, 0, factor, 0, 0);
    d.fillStyle = "#0c0c0e";
    d.fillRect(0, 0, w, h);
    draw(d, w, h);
    return canvas;
  },

  _idlePanels(bot) {
    const last = bot.last_plan || {};
    const week = bot.week || {};
    const pnl = typeof bot.today_pnl === "number" ? this._pnl(bot) : { text: last.pnl || "—", color: (last.pnl_value || 0) >= 0 ? GRN : RED };
    const quote = (window.KT && KT.quotes && KT.quotes.nq) || {};
    const market = (window.KT && KT.state && KT.state.market) || {};
    const code = quote.label || "NQ";
    const rate = week.win_rate == null ? "—" : Math.round(week.win_rate * 100) + "%";
    const pts = week.pts == null ? "—" : (week.pts > 0 ? "+" : "") + week.pts.toFixed(1);
    const out = {};
    out.tl = this._textPanel(800, 500, (d, w) => {
      this._center(d, 40, "LAST RESULT", "bold 52px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 150, pnl.text || "—", "bold 150px 'DejaVu Sans', Inter, sans-serif", pnl.color, w);
      this._center(d, 380, "SIM ONLY", "44px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    out.tm = this._textPanel(900, 500, (d, w) => {
      this._center(d, 36, code, "bold 64px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 140, this._px(quote.price), "bold 120px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 320, market.label || "—", "bold 52px 'DejaVu Sans', Inter, sans-serif", GRN, w);
    });
    out.tr = this._textPanel(900, 500, (d, w) => {
      this._center(d, 36, "THIS WEEK", "bold 56px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 140, week.label || "0-0", "bold 120px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 300, rate + " WINS", "bold 52px 'DejaVu Sans', Inter, sans-serif", GRN, w);
      this._center(d, 380, pts + " PTS", "44px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    out.bl = this._textPanel(900, 700, (d, w) => {
      this._center(d, 36, "LAST PLAN", "bold 56px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 120, last.date || "—", "48px 'DejaVu Sans', Inter, sans-serif", GRY, w);
      this._center(d, 200, (last.direction || "—").toUpperCase(), "bold 100px 'DejaVu Sans', Inter, sans-serif", last.direction === "Long" ? GRN : RED, w);
      this._center(d, 360, last.outcome || "NO RESULT YET", "bold 52px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 460, last.pnl || "", "bold 64px 'DejaVu Sans', Inter, sans-serif", (last.pnl_value || 0) >= 0 ? GRN : RED, w);
    });
    out.bc = this._chartPanel(1400, 800, bot);
    out.br = this._textPanel(1000, 1100, (d, w) => {
      this._center(d, 40, "NEXT PLAN", "bold 72px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 180, "9:20 AM ET", "bold 90px 'DejaVu Sans', Inter, sans-serif", WHT, w);
      this._center(d, 340, this._countdown(), "bold 80px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      this._center(d, 500, "Market order at the 9:30 open", "40px 'DejaVu Sans', Inter, sans-serif", GRY, w);
    });
    return out;
  },

  _countdown() {
    const now = new Date();
    const parts = new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23", weekday: "short",
    }).formatToParts(now);
    const grab = (type) => parts.find((p) => p.type === type).value;
    const hour = Number(grab("hour"));
    const minute = Number(grab("minute"));
    const day = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].indexOf(grab("weekday"));
    let add = 0;
    const mins = hour * 60 + minute;
    if (day === 0) add = 1;
    else if (day === 6) add = 2;
    else if (mins >= 9 * 60 + 25) add = day === 5 ? 3 : 1;
    const target = 9 * 60 + 25 + add * 24 * 60;
    const left = target - mins;
    const h = Math.floor(left / 60);
    const m = left % 60;
    return h + "h " + String(m).padStart(2, "0") + "m";
  },

  _center(d, y, text, font, color, w) {
    d.font = font;
    const x = (w - d.measureText(text).width) / 2;
    this._at(d, x, y, text, font, color);
  },

  _at(d, x, top, text, font, color) {
    d.font = font;
    d.fillStyle = color;
    const size = parseFloat((font.match(/(\d+)px/) || [0, 16])[1]);
    d.fillText(text, x, top + size * 0.8);
  },

  _chartPanel(w, h, bot) {
    return this._textPanel(w, h, (d) => {
      this._center(d, 16, "NQ  •  5 MIN", "bold 48px 'DejaVu Sans', Inter, sans-serif", GOLD, w);
      const picked = this._chartData(bot);
      const quote = window.KT && KT.quotes && KT.quotes.nq;
      if (window.KTChart) {
        KTChart.paint(d, 24, 90, w - 48, h - 120, {
          candles: picked.candles,
          lines: picked.lines,
          last: quote && typeof quote.price === "number" ? quote.price : null,
        }, 26);
      }
    });
  },

  _chartData(bot) {
    const quote = window.KT && KT.quotes;
    const candles = (quote && quote.candles) || [];
    const last = quote && quote.nq && typeof quote.nq.price === "number" ? quote.nq.price : null;
    const raw = (quote && quote.lines) || [];
    const lines = raw.filter((line) => this._near(line.value, last));
    return { candles, lines, last, contract: quote && quote.contract };
  },

  _near(value, last) {
    if (typeof value !== "number" || typeof last !== "number" || last === 0) return false;
    return Math.abs(value - last) / Math.abs(last) <= 0.015;
  },

  _signal(bot) {
    const real = bot.room_signal || {};
    if (!this.previewName) return real;
    const action = real.action || "SELL";
    const aim = real.aim || "overnight low";
    if (this.previewName === "waiting") return { action, aim, at: "at the 9:30 open", line: "STATUS: WAITING FOR OPEN" };
    if (this.previewName === "trade") return { action, aim, at: "at the 9:30 open", line: "STATUS: IN TRADE (SIM) +$48" };
    if (this.previewName === "target") return { action, aim, at: "at the 9:30 open", line: "STATUS: TARGET HIT " + (real.detail || "+$102") };
    return real;
  },

  _pnl(bot) {
    const value = bot.today_pnl;
    if (typeof value !== "number") return { text: "—", color: WHT };
    const sign = value > 0 ? "+" : value < 0 ? "-" : "";
    return { text: sign + "$" + Math.abs(value).toFixed(0), color: value >= 0 ? GRN : RED };
  },

  _px(value) {
    if (value == null || value === "") return "—";
    return Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  },
};

window.KTRoom = KTRoom;
