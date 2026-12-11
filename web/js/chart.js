/* Candlestick chart. Live canvas, device pixels, no library. */
const KTChart = {
  draw(canvas, chart) {
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = canvas.clientWidth || 280;
    const h = canvas.clientHeight || 180;
    canvas.width = Math.max(2, Math.round(w * dpr));
    canvas.height = Math.max(2, Math.round(h * dpr));
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.paint(ctx, 0, 0, w, h, chart, 11);
  },

  paint(ctx, x, y, w, h, chart, fontPx) {
    const candles = ((chart && chart.candles) || []).slice(-78);
    const lines = (chart && chart.lines) || [];
    const last = chart && typeof chart.last === "number" ? chart.last : (candles.length ? candles[candles.length - 1].c : null);
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    ctx.fillStyle = "#0c0c0e";
    ctx.fillRect(x, y, w, h);
    const liveLines = lines.filter((line) => {
      if (typeof line.value !== "number" || typeof last !== "number") return typeof line.value === "number" && last == null;
      return Math.abs(line.value - last) / Math.abs(last) <= 0.015;
    });
    if (!candles.length) {
      ctx.fillStyle = "#d4a24c";
      ctx.font = "600 " + Math.max(fontPx, 22) + "px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("NO DATA", x + w / 2, y + h / 2);
      ctx.restore();
      return;
    }
    let lo = Infinity;
    let hi = -Infinity;
    candles.forEach((c) => { lo = Math.min(lo, c.l); hi = Math.max(hi, c.h); });
    liveLines.forEach((line) => {
      lo = Math.min(lo, line.value);
      hi = Math.max(hi, line.value);
    });
    if (typeof last === "number") {
      lo = Math.min(lo, last);
      hi = Math.max(hi, last);
    }
    if (typeof last === "number") {
      const band = Math.abs(last) * 0.015;
      lo = Math.max(lo, last - band);
      hi = Math.min(hi, last + band);
    }
    const pad = (hi - lo) * 0.08 || 1;
    lo -= pad;
    hi += pad;
    if (typeof last === "number") {
      const band = Math.abs(last) * 0.015;
      lo = Math.max(lo, last - band);
      hi = Math.min(hi, last + band);
    }
    const axis = Math.max(54, Math.round(w * 0.16));
    const left = x + 8;
    const right = x + w - axis;
    const top = y + 8;
    const bot = y + h - 8;
    const yOf = (v) => top + ((hi - v) / (hi - lo)) * (bot - top);
    const slot = (right - left) / candles.length;
    ctx.strokeStyle = "rgba(255,255,255,0.08)";
    ctx.lineWidth = 1;
    ctx.font = fontPx + "px Inter, sans-serif";
    ctx.fillStyle = "#9a958c";
    ctx.textAlign = "left";
    for (let i = 0; i < 4; i += 1) {
      const v = lo + ((hi - lo) * i) / 3;
      const yy = Math.round(yOf(v)) + 0.5;
      ctx.beginPath();
      ctx.moveTo(left, yy);
      ctx.lineTo(right, yy);
      ctx.stroke();
      ctx.fillText(v.toLocaleString(undefined, { maximumFractionDigits: 2 }), right + 6, yy + 4);
    }
    liveLines.forEach((line) => {
      if (typeof line.value !== "number") return;
      const yy = yOf(line.value);
      ctx.save();
      ctx.strokeStyle = "#d4a24c";
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(left, yy);
      ctx.lineTo(right, yy);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#d4a24c";
      ctx.textAlign = "left";
      const name = String(line.name || "").toUpperCase();
      ctx.fillText(name + "  " + Number(line.value).toLocaleString(undefined, { maximumFractionDigits: 2 }), left + 4, yy - 4);
      ctx.restore();
    });
    candles.forEach((c, i) => {
      const cx = left + i * slot + slot / 2;
      const up = c.c >= c.o;
      ctx.strokeStyle = up ? "#3ddc84" : "#ff4d4d";
      ctx.fillStyle = ctx.strokeStyle;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(cx, yOf(c.h));
      ctx.lineTo(cx, yOf(c.l));
      ctx.stroke();
      const y1 = yOf(Math.max(c.o, c.c));
      const y2 = yOf(Math.min(c.o, c.c));
      const bw = Math.max(2, slot * 0.62);
      ctx.fillRect(cx - bw / 2, y1, bw, Math.max(1, y2 - y1));
    });
    if (chart && chart.stale) {
      ctx.font = "600 " + Math.max(10, fontPx - 1) + "px Inter, sans-serif";
      ctx.textAlign = "left";
      const label = "stale";
      const tw = ctx.measureText(label).width + 10;
      ctx.fillStyle = "rgba(212,162,76,0.18)";
      ctx.fillRect(left, top, tw, fontPx + 4);
      ctx.fillStyle = "#e6c27a";
      ctx.fillText(label, left + 5, top + fontPx);
    }
    if (typeof last === "number") {
      const yy = yOf(last);
      ctx.strokeStyle = "#f3f1ec";
      ctx.setLineDash([2, 3]);
      ctx.beginPath();
      ctx.moveTo(left, yy);
      ctx.lineTo(right, yy);
      ctx.stroke();
      ctx.setLineDash([]);
      const tag = Number(last).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      ctx.font = "600 " + fontPx + "px Inter, sans-serif";
      const tw = ctx.measureText(tag).width + 8;
      ctx.fillStyle = "#f3f1ec";
      ctx.fillRect(right + 4, yy - fontPx, tw, fontPx + 6);
      ctx.fillStyle = "#0c0c0e";
      ctx.fillText(tag, right + 8, yy + 2);
    }
    ctx.restore();
  },
};
window.KTChart = KTChart;
