/* King's Call dashboard script: market clock + the candlestick chart. Works offline (library is in static/vendor). Display only. */
(function () {
  // ---- market clock (display only): CME Globex is open Sun 6 PM - Fri 5 PM ET with a daily break 5-6 PM ET
  var f = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
  function clock() {
    var o = {}; f.formatToParts(new Date()).forEach(function (p) { o[p.type] = p.value; });
    var h = parseInt(o.hour, 10) % 24, m = parseInt(o.minute, 10), wd = o.weekday, mins = h * 60 + m, open;
    if (wd === "Sat") open = false; else if (wd === "Sun") open = mins >= 1080; else if (wd === "Fri") open = mins < 1020; else open = !(mins >= 1020 && mins < 1080);
    var t = document.getElementById("mtxt"), d = document.getElementById("mdot"), c = document.getElementById("mclk");
    if (!t) return;
    t.textContent = "CME Globex · " + (open ? "Open" : "Closed"); d.className = "dot" + (open ? "" : " off");
    c.textContent = o.hour + ":" + o.minute + ":" + o.second + " ET";
  }
  clock(); setInterval(clock, 1000);

  // ---- chart
  var K = window.KC, el = document.getElementById("kcchart");
  if (!K || !el) return;
  var msg = document.getElementById("chmsg"), srcChip = document.getElementById("chsrc"), leg = document.getElementById("chleg");
  function say(t) { msg.textContent = t || ""; msg.style.display = t ? "grid" : "none"; }
  if (!window.LightweightCharts) { say("Chart library missing (static/vendor)."); return; }
  var LC = window.LightweightCharts;
  var chart = LC.createChart(el, {
    autoSize: true,
    layout: { background: { type: "solid", color: "transparent" }, textColor: "#8fb0a3", fontFamily: "ui-monospace, 'DejaVu Sans Mono', Menlo, monospace", fontSize: 11 },
    grid: { vertLines: { color: "rgba(150,255,215,.045)" }, horzLines: { color: "rgba(150,255,215,.06)" } },
    rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.08, bottom: 0.08 } },
    timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false, rightOffset: 4, barSpacing: 6 },
    crosshair: { mode: 0, vertLine: { color: "rgba(150,255,215,.35)", labelBackgroundColor: "#12392e" }, horzLine: { color: "rgba(150,255,215,.35)", labelBackgroundColor: "#12392e" } },
    localization: { priceFormatter: function (p) { return p.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); } }
  });
  var UP = "#3ddc97", DN = "#f2705f";
  var lv = K.levels || {}, vals = [lv.entry, lv.stop, lv.tp1, lv.onh, lv.onl].filter(function (x) { return typeof x === "number"; });
  var series = chart.addCandlestickSeries({
    upColor: UP, downColor: DN, borderUpColor: UP, borderDownColor: DN, wickUpColor: UP, wickDownColor: DN, priceLineVisible: false,
    autoscaleInfoProvider: function (orig) {   // keep nearby plan levels on screen; far-off ones (hundreds of points) would squash the candles
      var r = orig(); if (!r || !r.priceRange) return r;
      var lo = r.priceRange.minValue, hi = r.priceRange.maxValue, near = Math.max((hi - lo) * 1.1, 60);
      var allLv = [lv.entry, lv.stop, lv.tp1, lv.onh, lv.onl].filter(function (x) { return typeof x === "number"; }), nlo = lo, nhi = hi;
      allLv.forEach(function (x) { if (x > hi && x - hi <= near) nhi = Math.max(nhi, x); if (x < lo && lo - x <= near) nlo = Math.min(nlo, x); });
      return { priceRange: { minValue: nlo, maxValue: nhi }, margins: r.margins };
    }
  });
  var defs = [["onh", "ONH", "#6ff0dc", 2, "Overnight high"], ["onl", "ONL", "#ff8f80", 2, "Overnight low"], ["entry", "Entry", "#e8f4ef", 0, "Entry"],
              ["stop", "Stop", "#f5c04e", 0, "Stop"], ["tp1", "TP1", "#6dd5f2", 0, "Take profit 1"], ["t2", "T2", "#6dd5f2", 1, "T2 (reference)"]];
  var fmt = function (x) { return x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };
  leg.innerHTML = "";
  defs.forEach(function (d) {
    var v = lv[d[0]]; if (typeof v !== "number") return;
    series.createPriceLine({ price: v, color: d[2], lineWidth: 1, lineStyle: d[3], axisLabelVisible: true, title: d[1] });
    var s = document.createElement("span"); s.style.color = d[2]; s.innerHTML = "<i></i>" + d[4] + " <b class='num' style='color:#e8f4ef;font-weight:500'>" + fmt(v) + "</b>"; leg.appendChild(s);
  });

  var data = [], info = null, range = "open", timer = null;
  function idxAt(t) { var lo = 0, hi = data.length - 1, r = hi; while (lo <= hi) { var m = (lo + hi) >> 1; if (data[m].time >= t) { r = m; hi = m - 1; } else lo = m + 1; } return r; }
  function applyRange() {
    if (!data.length) return;
    var last = data.length - 1, ts = chart.timeScale(), day0 = info.open_t - 570 * 60, from, to;
    if (range === "all") { ts.fitContent(); return; }
    if (range === "on") { from = idxAt(info.on_t); to = Math.max(idxAt(info.open_t) + 15, from + 30); }
    else if (data[last].time >= day0 + 11 * 3600) { from = idxAt(day0 + 9 * 3600); to = idxAt(day0 + 11 * 3600); }
    else { to = last; from = Math.max(0, last - 150); }
    ts.setVisibleLogicalRange({ from: from - 2, to: Math.min(to, last) + 8 });
  }
  function markers() {
    var day0 = info.open_t - 570 * 60, out = [], at = function (hhmm) { var p = (hhmm || "").split(":"); return p.length === 2 ? day0 + (+p[0]) * 3600 + (+p[1]) * 60 : null; };
    var have = {}; data.forEach(function (c) { have[c.time] = 1; });
    var add = function (t, text, color, pos, shape) { if (t && have[t]) out.push({ time: t, position: pos, color: color, shape: shape, text: text }); };
    var ft = K.firstTouch && at(K.firstTouchTime);
    if (ft === info.open_t) add(ft, K.firstTouch + " tagged 9:30", "#6ff0dc", "aboveBar", "arrowDown");
    else { add(info.open_t, "9:30 open", "#6ff0dc", "aboveBar", "arrowDown"); if (ft) add(ft, K.firstTouch + " tagged", "#f5c04e", "belowBar", "arrowUp"); }
    out.sort(function (a, b) { return a.time - b.time; }); series.setMarkers(out);
  }
  function load(first) {
    fetch("/api/bars?date=" + encodeURIComponent(K.date)).then(function (r) { return r.json(); }).then(function (j) {
      info = j; data = j.candles || [];
      if (!data.length) { say(j.note || "No candles for this day."); srcChip.textContent = "no bars"; return; }
      var keep = first ? null : chart.timeScale().getVisibleLogicalRange();
      series.setData(data); markers(); say("");
      if (first) applyRange(); else if (keep) chart.timeScale().setVisibleLogicalRange(keep);
      srcChip.textContent = (j.delayed ? "Yahoo · delayed ~10 min" : "tastytrade · live") + (j.asof ? " · last bar " + j.asof : "");
      srcChip.className = "chip " + (j.delayed ? "warn" : "hi");
      if (!timer && j.asof && K.date === todayET()) timer = setInterval(function () { load(false); }, 30000);
    }).catch(function () { say("Could not load candles."); srcChip.textContent = "error"; });
  }
  function todayET() { var p = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(new Date()); return p; }
  document.querySelectorAll("#chrng button").forEach(function (b) {
    b.addEventListener("click", function () { range = b.dataset.r; document.querySelectorAll("#chrng button").forEach(function (x) { x.classList.toggle("on", x === b); }); applyRange(); });
  });
  load(true);
})();
