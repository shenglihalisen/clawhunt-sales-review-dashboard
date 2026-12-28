/* charts.js — hand-written SVG/DOM renderers. No third-party libraries. */
(function () {
  "use strict";

  var FMT = {
    money: function (cents) {
      return "\u00a5" + (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },
    int: function (n) { return Number(n).toLocaleString("en-US"); },
    pct: function (ratio) { return (ratio * 100).toFixed(1) + "%"; },
    wan: function (cents) { return cents === 0 ? "\u2014" : (cents / 1000000).toFixed(1) + "\u4e07"; },
    mom: function (ratio) {
      if (ratio === null) return "\u2014";
      var s = (ratio * 100).toFixed(1);
      return (ratio > 0 ? "+" : "") + s + "%";
    }
  };
  window.FMT = FMT;

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function niceCeil(v) {
    if (v <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v)));
    var n = v / p;
    var m = n <= 1 ? 1 : n <= 2 ? 2 : n <= 4 ? 4 : n <= 5 ? 5 : n <= 8 ? 8 : 10;
    return m * p;
  }

  function emptyBlock(text) {
    return '<div class="empty">' + esc(text) + "</div>";
  }

  /* ---- 1. monthly trend: revenue line + orders bars, dual axis ---- */
  function renderTrend(root, model) {
    var months = model.months, rev = model.rev, orders = model.orders;
    if (!months.length || model.totalRev === 0) {
      root.innerHTML = emptyBlock("\u6240\u9009\u6761\u4ef6\u4e0b\u65e0\u9500\u552e\u6570\u636e");
      return;
    }
    var W = 640, H = 280, L = 58, R = 46, T = 18, B = 32;
    var pw = W - L - R, ph = H - T - B;
    var maxRev = niceCeil(Math.max.apply(null, rev) * 1.15);
    var maxOrd = niceCeil(Math.max.apply(null, orders) * 1.25);
    var n = months.length;
    var band = pw / n;
    var x = function (i) { return L + band * i + band / 2; };
    var yRev = function (v) { return T + ph - (v / maxRev) * ph; };
    var yOrd = function (v) { return T + ph - (v / maxOrd) * ph; };
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="\u6708\u5ea6\u8425\u6536\u4e0e\u8ba2\u5355\u8d8b\u52bf">');
    // grid + left axis (revenue, 4 ticks)
    for (var t = 0; t <= 4; t++) {
      var gv = maxRev * t / 4;
      var gy = yRev(gv);
      parts.push('<line class="axis-line" x1="' + L + '" y1="' + gy.toFixed(2) + '" x2="' + (W - R) + '" y2="' + gy.toFixed(2) + '"/>');
      parts.push('<text class="axis-label" x="' + (L - 8) + '" y="' + (gy + 3.5).toFixed(2) + '" text-anchor="end">' + (gv / 1000000).toFixed(0) + "\u4e07</text>");
    }
    // right axis (orders)
    for (var t2 = 0; t2 <= 4; t2 += 2) {
      var ov = maxOrd * t2 / 4;
      parts.push('<text class="axis-label" x="' + (W - R + 8) + '" y="' + (yOrd(ov) + 3.5).toFixed(2) + '">' + Math.round(ov).toLocaleString("en-US") + "</text>");
    }
    // bars: orders
    var bw = Math.min(26, band * 0.42);
    for (var i = 0; i < n; i++) {
      var by = yOrd(orders[i]);
      parts.push('<rect x="' + (x(i) - bw / 2).toFixed(2) + '" y="' + by.toFixed(2) + '" width="' + bw.toFixed(2) + '" height="' + Math.max(0, yOrd(0) - by).toFixed(2) + '" rx="3" fill="#e7d9c6"/>');
    }
    // revenue line
    if (n > 1) {
      var pts = [];
      for (var i2 = 0; i2 < n; i2++) pts.push(x(i2).toFixed(2) + "," + yRev(rev[i2]).toFixed(2));
      parts.push('<polyline fill="none" stroke="#b4552d" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" points="' + pts.join(" ") + '"/>');
    }
    for (var i3 = 0; i3 < n; i3++) {
      parts.push('<circle cx="' + x(i3).toFixed(2) + '" cy="' + yRev(rev[i3]).toFixed(2) + '" r="3.6" fill="#fff" stroke="#b4552d" stroke-width="2.2"/>');
      parts.push('<text class="axis-label" x="' + x(i3).toFixed(2) + '" y="' + (H - 10) + '" text-anchor="middle">' + (parseInt(months[i3].slice(5), 10)) + "\u6708</text>");
    }
    // hover bands with tooltip text
    for (var i4 = 0; i4 < n; i4++) {
      var tip = months[i4] + " \u00b7 \u8425\u6536 " + FMT.money(rev[i4]) + " \u00b7 \u8ba2\u5355 " + FMT.int(orders[i4]);
      parts.push('<rect class="hover-band" x="' + (L + band * i4).toFixed(2) + '" y="' + T + '" width="' + band.toFixed(2) + '" height="' + ph + '" data-tip="' + esc(tip) + '"/>');
    }
    parts.push("</svg>");
    root.innerHTML = parts.join("");
  }

  /* ---- 2. store x category heat matrix ---- */
  function lerp(a, b, t) { return Math.round(a + (b - a) * t); }
  function heatColor(ratio) {
    // #f1e6da -> #b4552d -> #7a3219
    var c1 = [241, 230, 218], c2 = [180, 85, 45], c3 = [122, 50, 25];
    var r, t;
    if (ratio <= 0.6) { t = ratio / 0.6; r = [lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t)]; }
    else { t = (ratio - 0.6) / 0.4; r = [lerp(c2[0], c3[0], t), lerp(c2[1], c3[1], t), lerp(c2[2], c3[2], t)]; }
    return "rgb(" + r[0] + "," + r[1] + "," + r[2] + ")";
  }

  function renderHeatmap(root, legendRoot, model) {
    var stores = model.stores, cats = model.cats, m = model.matrix;
    if (!stores.length || !cats.length || model.total === 0) {
      root.innerHTML = emptyBlock("\u6240\u9009\u6761\u4ef6\u4e0b\u65e0\u9500\u552e\u6570\u636e");
      if (legendRoot) legendRoot.innerHTML = "";
      return;
    }
    var max = 0;
    for (var i = 0; i < stores.length; i++) for (var j = 0; j < cats.length; j++) if (m[i][j] > max) max = m[i][j];
    var html = ['<table class="heat"><thead><tr><th class="rowhead" scope="col">\u95e8\u5e97 \\ \u54c1\u7c7b</th>'];
    for (var j2 = 0; j2 < cats.length; j2++) html.push('<th scope="col">' + esc(cats[j2]) + "</th>");
    html.push("</tr></thead><tbody>");
    for (var i2 = 0; i2 < stores.length; i2++) {
      html.push('<tr><th class="rowhead" scope="row">' + esc(stores[i2].name) + "</th>");
      for (var j3 = 0; j3 < cats.length; j3++) {
        var v = m[i2][j3];
        if (v === 0) {
          html.push('<td class="heat-cell zero" data-store="' + esc(stores[i2].id) + '" data-cat="' + esc(cats[j3]) + '" data-tip="' + esc(stores[i2].name + " \u00b7 " + cats[j3] + " \u00b7 \u65e0\u9500\u552e") + '">\u2014</td>');
        } else {
          var ratio = v / max;
          var cls = "heat-cell" + (ratio > 0.55 ? " hot" : "");
          var tip = stores[i2].name + " \u00b7 " + cats[j3] + " \u00b7 " + FMT.money(v);
          html.push('<td class="' + cls + '" style="background:' + heatColor(ratio) + '" data-store="' + esc(stores[i2].id) + '" data-cat="' + esc(cats[j3]) + '" data-tip="' + esc(tip) + '">' + FMT.wan(v) + "</td>");
        }
      }
      html.push("</tr>");
    }
    html.push("</tbody></table>");
    root.innerHTML = html.join("");
    if (legendRoot) {
      legendRoot.innerHTML = "<span>0</span><span class=\"ramp\"></span><span>" + FMT.wan(max) + "</span>";
    }
  }

  /* ---- 3. top-5 SKU horizontal bars ---- */
  function renderTopSku(root, items) {
    if (!items.length || items[0].rev === 0) {
      root.innerHTML = emptyBlock("\u6240\u9009\u6761\u4ef6\u4e0b\u65e0\u9500\u552e\u6570\u636e");
      return;
    }
    var max = items[0].rev;
    var html = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var w = Math.max(2, (it.rev / max) * 100);
      var tip = it.name + " \u00b7 " + it.cat + " \u00b7 \u8425\u6536 " + FMT.money(it.rev) + " \u00b7 \u9500\u91cf " + FMT.int(it.units);
      html.push('<li data-tip="' + esc(tip) + '"><span class="bar-name"><span class="nm">' + esc(it.name) + '</span><small>' + esc(it.cat) + "</small></span>" +
        '<span class="bar-track"><span class="bar-fill" style="display:block;width:' + w.toFixed(1) + '%"></span></span>' +
        '<span class="bar-val">' + FMT.money(it.rev) + "</span></li>");
    }
    root.innerHTML = html.join("");
  }

  /* ---- 4. store target attainment ---- */
  function renderTargets(root, rows) {
    if (!rows.length) { root.innerHTML = emptyBlock("\u6240\u9009\u6761\u4ef6\u4e0b\u65e0\u9500\u552e\u6570\u636e"); return; }
    var html = [];
    for (var i = 0; i < rows.length; i++) {
      var r = rows[i];
      if (r.pct === null) {
        html.push('<div class="target-row"><span class="t-name">' + esc(r.name) + '</span><span class="t-track"><span class="t-fill" style="display:block;width:0%"></span></span><span class="t-pct">\u2014</span><span class="badge miss">\u65e0\u6cd5\u5224\u5b9a</span></div>');
        continue;
      }
      var met = r.pct >= 1;
      var w = Math.min(1, r.pct) * 100;
      var tip = r.name + " \u00b7 \u533a\u95f4\u8425\u6536 " + FMT.money(r.rev) + " \u00b7 \u6298\u7b97\u76ee\u6807 " + FMT.money(r.target) + " \u00b7 " + FMT.pct(r.pct);
      html.push('<div class="target-row" data-tip="' + esc(tip) + '"><span class="t-name">' + esc(r.name) + "</span>" +
        '<span class="t-track"><span class="t-fill' + (met ? " met" : "") + '" style="display:block;width:' + w.toFixed(1) + '%"></span></span>' +
        '<span class="t-pct">' + FMT.pct(r.pct) + "</span>" +
        '<span class="badge ' + (met ? "met" : "miss") + '">' + (met ? "\u8fbe\u6210" : "\u672a\u8fbe\u6210") + "</span></div>");
    }
    root.innerHTML = html.join("");
  }

  window.CHARTS = { renderTrend: renderTrend, renderHeatmap: renderHeatmap, renderTopSku: renderTopSku, renderTargets: renderTargets };
})();
