/* app.js — state, filtering, KPI computation, wiring. */
(function () {
  "use strict";

  var D = window.CH_DASH || window.CH_DATA;
  var CH = window.CHARTS;
  var F = window.FMT;

  var STORE_IDS = D.stores.map(function (s) { return s.id; });
  var MONTH_NAMES = ["1\u6708", "2\u6708", "3\u6708", "4\u6708", "5\u6708", "6\u6708", "7\u6708", "8\u6708", "9\u6708", "10\u6708", "11\u6708", "12\u6708"];

  window.__errors = [];
  window.addEventListener("error", function (e) { window.__errors.push(String(e.message || e.error || e)); });
  window.addEventListener("unhandledrejection", function (e) { window.__errors.push("unhandledrejection: " + String(e.reason)); });

  /* ---------------- state ---------------- */
  var params = new URLSearchParams(location.search);
  var state = { stores: {}, from: 1, to: 12 };
  STORE_IDS.forEach(function (id) { state.stores[id] = true; });

  if (params.get("stores")) {
    var picked = params.get("stores").split(",").map(function (s) { return s.trim(); }).filter(function (s) { return STORE_IDS.indexOf(s) >= 0; });
    if (picked.length) {
      STORE_IDS.forEach(function (id) { state.stores[id] = picked.indexOf(id) >= 0; });
    }
  }
  var qf = parseInt(params.get("from"), 10), qt = parseInt(params.get("to"), 10);
  if (qf >= 1 && qf <= 12) state.from = qf;
  if (qt >= 1 && qt <= 12) state.to = qt;
  if (state.from > state.to) { var tmp = state.from; state.from = state.to; state.to = tmp; }

  function activeStores() { return D.stores.filter(function (s) { return state.stores[s.id]; }); }
  function activeStoreIdx() {
    var set = {};
    D.stores.forEach(function (s, i) { if (state.stores[s.id]) set[i] = true; });
    return set;
  }

  /* ---------------- compute ---------------- */
  function prevWindow() {
    var start = Date.UTC(2025, state.from - 1, 1);
    var end = Date.UTC(2025, state.to, 0);
    var days = Math.round((end - start) / 86400000) + 1;
    var pEnd = start - 86400000;
    var pStart = pEnd - (days - 1) * 86400000;
    if (pStart < Date.UTC(2025, 0, 1)) return null;
    return { start: new Date(pStart).toISOString().slice(0, 10), end: new Date(pEnd).toISOString().slice(0, 10) };
  }

  function compute() {
    var si = activeStoreIdx();
    var from = state.from, to = state.to;
    var res = {
      revenue: 0, orders: 0, units: 0, cost: 0, refunds: 0,
      months: [], trendRev: [], trendOrders: [],
      byMonth: {}, byStoreMonth: {},
      heatStores: activeStores(), heat: [], heatTotal: 0,
      skuTop: [],
      targets: [],
      prevRevenue: null, mom: null, hasPrev: false
    };
    var m;
    for (m = from; m <= to; m++) { res.byMonth[m] = { rev: 0, orders: 0 }; }

    var pw = prevWindow();
    res.hasPrev = !!pw;

    for (var i = 0; i < D.daily.length; i++) {
      var row = D.daily[i];
      if (!si[row[1]]) continue;
      var mo = parseInt(row[0].slice(5, 7), 10);
      if (mo >= from && mo <= to) {
        res.revenue += row[4]; res.orders += row[2]; res.units += row[3]; res.cost += row[5]; res.refunds += row[6];
        res.byMonth[mo].rev += row[4]; res.byMonth[mo].orders += row[2];
        var k = mo + "|" + row[1];
        if (!res.byStoreMonth[k]) res.byStoreMonth[k] = { orders: 0, units: 0, rev: 0, cost: 0, refunds: 0 };
        res.byStoreMonth[k].orders += row[2]; res.byStoreMonth[k].units += row[3];
        res.byStoreMonth[k].rev += row[4]; res.byStoreMonth[k].cost += row[5]; res.byStoreMonth[k].refunds += row[6];
      }
      if (pw && row[0] >= pw.start && row[0] <= pw.end) {
        res.prevRevenue = (res.prevRevenue || 0) + row[4];
      }
    }
    if (pw && res.prevRevenue !== null && res.prevRevenue > 0) {
      res.mom = (res.revenue - res.prevRevenue) / res.prevRevenue;
    }

    var j;
    for (m = from; m <= to; m++) {
      res.months.push("2025-" + String(m).padStart(2, "0"));
      res.trendRev.push(res.byMonth[m].rev);
      res.trendOrders.push(res.byMonth[m].orders);
    }

    // heatmap: active stores x categories
    res.heatStores.forEach(function (s) {
      var idx = D.stores.indexOf(s);
      var arr = [];
      for (j = 0; j < D.categories.length; j++) arr.push(0);
      res.heat.push(arr);
    });
    for (var r = 0; r < D.monthly.length; r++) {
      var mr = D.monthly[r]; // [month, storeIdx, catIdx, units, rev]
      if (mr[0] < from || mr[0] > to) continue;
      var rowPos = -1;
      for (var h = 0; h < res.heatStores.length; h++) { if (D.stores.indexOf(res.heatStores[h]) === mr[1]) { rowPos = h; break; } }
      if (rowPos < 0) continue;
      res.heat[rowPos][mr[2]] += mr[4];
      res.heatTotal += mr[4];
    }

    // top skus
    var map = {};
    for (var q = 0; q < D.skus.length; q++) {
      var sk = D.skus[q]; // [month, storeIdx, skuId, skuName, catIdx, units, rev]
      if (sk[0] < from || sk[0] > to || !si[sk[1]]) continue;
      if (!map[sk[2]]) map[sk[2]] = { id: sk[2], name: sk[3], cat: D.categories[sk[4]], units: 0, rev: 0 };
      map[sk[2]].units += sk[5];
      map[sk[2]].rev += sk[6];
    }
    res.skuTop = Object.keys(map).map(function (k) { return map[k]; }).sort(function (a, b) {
      if (b.rev !== a.rev) return b.rev - a.rev;
      if (b.units !== a.units) return b.units - a.units;
      return a.id < b.id ? -1 : 1;
    }).slice(0, 5);

    // targets
    var monthsInRange = to - from + 1;
    res.targetRows = res.heatStores.map(function (s) {
      var idx = D.stores.indexOf(s);
      var revS = 0;
      for (var mm = from; mm <= to; mm++) {
        var cell = res.byStoreMonth[mm + "|" + idx];
        if (cell) revS += cell.rev;
      }
      var scaled = s.target_cents * monthsInRange / 12;
      return { name: s.name, rev: revS, target: scaled, pct: scaled > 0 ? revS / scaled : null };
    });

    // detail rows
    res.detail = [];
    for (m = from; m <= to; m++) {
      for (var s2 = 0; s2 < res.heatStores.length; s2++) {
        var st = res.heatStores[s2];
        var c = res.byStoreMonth[m + "|" + D.stores.indexOf(st)] || { orders: 0, rev: 0, cost: 0, refunds: 0 };
        res.detail.push({
          month: "2025-" + String(m).padStart(2, "0"),
          store: st.name,
          orders: c.orders,
          rev: c.rev,
          aov: c.orders > 0 ? c.rev / c.orders : null,
          margin: c.rev > 0 ? (c.rev - c.cost) / c.rev : null,
          refundRate: c.orders > 0 ? c.refunds / c.orders : null
        });
      }
    }
    return res;
  }

  /* ---------------- csv ---------------- */
  function csvCell(v) {
    var s = String(v);
    if (/[",\n]/.test(s)) s = '"' + s.replace(/"/g, '""') + '"';
    return s;
  }
  function buildCsv(res) {
    var lines = ["\u6708\u4efd,\u95e8\u5e97,\u8ba2\u5355\u6570,\u8425\u4e1a\u989d(\u5143),\u5ba2\u5355\u4ef7(\u5143),\u6bdb\u5229\u7387,\u9000\u6b3e\u7387"];
    res.detail.forEach(function (d) {
      lines.push([
        d.month, csvCell(d.store), d.orders,
        (d.rev / 100).toFixed(2),
        d.aov === null ? "" : (d.aov / 100).toFixed(2),
        d.margin === null ? "" : (d.margin * 100).toFixed(1) + "%",
        d.refundRate === null ? "" : (d.refundRate * 100).toFixed(1) + "%"
      ].join(","));
    });
    return lines.join("\n") + "\n";
  }

  /* ---------------- render ---------------- */
  var $ = function (id) { return document.getElementById(id); };

  function renderKpis(res) {
    $("kpi-revenue").textContent = F.money(res.revenue);
    $("kpi-revenue-sub").textContent = state.from + "\u2013" + state.to + "\u6708 \u00b7 " + activeStores().length + " \u5bb6\u95e8\u5e97";
    $("kpi-orders").textContent = F.int(res.orders);
    $("kpi-orders-sub").textContent = "\u7d2f\u8ba1\u9500\u91cf " + F.int(res.units) + " \u4ef6";
    $("kpi-aov").textContent = res.orders > 0 ? F.money(res.revenue / res.orders) : "\u2014";
    $("kpi-margin").textContent = res.revenue > 0 ? F.pct((res.revenue - res.cost) / res.revenue) : "\u2014";
    $("kpi-refund").textContent = res.orders > 0 ? F.pct(res.refunds / res.orders) : "\u2014";
    var momEl = $("kpi-mom");
    momEl.textContent = F.mom(res.mom);
    momEl.className = "kpi-value" + (res.mom === null ? "" : res.mom > 0 ? " up" : res.mom < 0 ? " down" : "");
    if (res.mom !== null) {
      $("kpi-mom-sub").textContent = "\u4e0a\u671f " + F.money(res.prevRevenue);
    } else if (!res.hasPrev) {
      $("kpi-mom-sub").textContent = "\u4e0a\u671f\u8d85\u51fa 2025 \u5e74\u6570\u636e\u8303\u56f4";
    } else {
      $("kpi-mom-sub").textContent = "\u4e0a\u671f\u65e0\u9500\u552e\u6570\u636e";
    }
  }

  function renderSummary(res) {
    var names = activeStores().map(function (s) { return s.name; });
    var storeTxt = names.length === D.stores.length ? "\u5168\u90e8\u95e8\u5e97" : (names.length ? names.join("\u3001") : "\u672a\u9009\u95e8\u5e97");
    $("filter-summary").textContent = "\u5f53\u524d\u67e5\u770b\uff1a" + storeTxt + " \u00b7 2025 \u5e74 " + state.from + "\u6708\u81f3 " + state.to + "\u6708";
  }

  function renderTable(res) {
    var body = $("detail-body");
    if (!res.detail.length) {
      body.innerHTML = '<tr><td colspan="7" class="empty">\u6240\u9009\u6761\u4ef6\u4e0b\u65e0\u9500\u552e\u6570\u636e</td></tr>';
      return;
    }
    var html = [];
    res.detail.forEach(function (d) {
      html.push("<tr><td>" + d.month + "</td><td>" + d.store + '</td><td class="num">' + F.int(d.orders) +
        '</td><td class="num">' + F.money(d.rev) +
        '</td><td class="num">' + (d.aov === null ? "\u2014" : F.money(d.aov)) +
        '</td><td class="num">' + (d.margin === null ? "\u2014" : F.pct(d.margin)) +
        '</td><td class="num">' + (d.refundRate === null ? "\u2014" : F.pct(d.refundRate)) + "</td></tr>");
    });
    body.innerHTML = html.join("");
  }

  var lastRes = null;

  function render() {
    var res = compute();
    lastRes = res;
    renderSummary(res);
    renderKpis(res);
    CH.renderTrend($("trend"), { months: res.months, rev: res.trendRev, orders: res.trendOrders, totalRev: res.revenue });
    CH.renderHeatmap($("heatmap"), $("heat-legend"), {
      stores: res.heatStores, cats: D.categories, matrix: res.heat, total: res.heatTotal
    });
    CH.renderTopSku($("topsku"), res.skuTop);
    CH.renderTargets($("targets"), res.targetRows);
    renderTable(res);
    syncControls();
  }

  /* ---------------- controls ---------------- */
  function buildControls() {
    var chips = $("store-chips");
    chips.innerHTML = "";
    D.stores.forEach(function (s) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      b.setAttribute("data-store", s.id);
      b.setAttribute("aria-pressed", state.stores[s.id] ? "true" : "false");
      b.textContent = s.name;
      b.addEventListener("click", function () {
        state.stores[s.id] = !state.stores[s.id];
        render();
      });
      chips.appendChild(b);
    });
    var sf = $("sel-from"), st = $("sel-to");
    sf.innerHTML = ""; st.innerHTML = "";
    MONTH_NAMES.forEach(function (name, i) {
      var o1 = document.createElement("option"); o1.value = i + 1; o1.textContent = name; sf.appendChild(o1);
      var o2 = document.createElement("option"); o2.value = i + 1; o2.textContent = name; st.appendChild(o2);
    });
    sf.addEventListener("change", function () {
      state.from = parseInt(sf.value, 10);
      if (state.from > state.to) { state.to = state.from; }
      render();
    });
    st.addEventListener("change", function () {
      state.to = parseInt(st.value, 10);
      if (state.to < state.from) { state.from = state.to; }
      render();
    });
    $("btn-all-stores").addEventListener("click", function () {
      STORE_IDS.forEach(function (id) { state.stores[id] = true; });
      render();
    });
    $("btn-reset").addEventListener("click", function () {
      STORE_IDS.forEach(function (id) { state.stores[id] = true; });
      state.from = 1; state.to = 12;
      render();
    });
    $("export-csv").addEventListener("click", function () {
      var csv = buildCsv(lastRes || compute());
      var blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = "sales_detail_" + state.from + "-" + state.to + ".csv";
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 500);
    });
  }

  function syncControls() {
    var chips = $("store-chips").querySelectorAll(".chip");
    for (var i = 0; i < chips.length; i++) {
      var id = chips[i].getAttribute("data-store");
      chips[i].setAttribute("aria-pressed", state.stores[id] ? "true" : "false");
    }
    $("sel-from").value = String(state.from);
    $("sel-to").value = String(state.to);
  }

  /* ---------------- tooltip ---------------- */
  function bindTooltip() {
    var tip = $("tooltip");
    function show(el, x, y) {
      tip.innerHTML = el.getAttribute("data-tip");
      tip.hidden = false;
      var w = tip.offsetWidth, h = tip.offsetHeight;
      var left = Math.min(window.innerWidth - w - 8, x + 14);
      var top = y + 16;
      if (top + h > window.innerHeight - 8) top = y - h - 12;
      tip.style.left = Math.max(8, left) + "px";
      tip.style.top = Math.max(8, top) + "px";
    }
    function hide() { tip.hidden = true; }
    document.addEventListener("mousemove", function (e) {
      var el = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
      if (el) show(el, e.clientX, e.clientY); else hide();
    });
    document.addEventListener("scroll", hide, true);
    document.addEventListener("mouseleave", hide);
    window.addEventListener("blur", hide);
  }

  /* ---------------- diag ---------------- */
  function writeDiag() {
    if (params.get("diag") !== "1") return;
    var hosts = {};
    try {
      performance.getEntriesByType("resource").forEach(function (r) {
        var h = "";
        try { h = new URL(r.name).hostname; } catch (e) { h = "(inline)"; }
        hosts[h] = (hosts[h] || 0) + 1;
      });
    } catch (e) { hosts["(error)"] = 1; }
    var diag = {
      errors: window.__errors,
      resourceHosts: hosts,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      kpi: {
        revenue: $("kpi-revenue").textContent,
        orders: $("kpi-orders").textContent,
        aov: $("kpi-aov").textContent,
        margin: $("kpi-margin").textContent,
        refund: $("kpi-refund").textContent,
        mom: $("kpi-mom").textContent
      },
      counts: {
        storeChips: document.querySelectorAll("#store-chips .chip").length,
        heatRows: document.querySelectorAll("#heatmap tr").length - (document.querySelector("#heatmap thead") ? 1 : 0),
        heatCells: document.querySelectorAll("#heatmap td.heat-cell").length,
        topSku: document.querySelectorAll("#topsku li").length,
        targetRows: document.querySelectorAll("#targets .target-row").length,
        detailRows: document.querySelectorAll("#detail-body tr").length,
        trendSvg: document.querySelectorAll("#trend svg").length,
        emptyBlocks: document.querySelectorAll(".empty").length
      },
      texts: {
        topSkuFirst: (document.querySelector("#topsku li .bar-name .nm") || {}).textContent || "",
        topSkuFirstVal: (document.querySelector("#topsku li .bar-val") || {}).textContent || "",
        heatS01Bread: (document.querySelector('#heatmap td[data-store="S01"][data-cat="\u6b27\u5305"]') || {}).textContent || "",
        targetMet: document.querySelectorAll("#targets .badge.met").length,
        targetMiss: document.querySelectorAll("#targets .badge.miss").length
      },
      summary: $("filter-summary").textContent,
      csvLines: buildCsv(lastRes || compute()).trim().split("\n").length,
      csvHead: buildCsv(lastRes || compute()).split("\n")[0]
    };
    var pre = document.createElement("pre");
    pre.id = "diag";
    pre.hidden = true;
    pre.textContent = JSON.stringify(diag);
    document.body.appendChild(pre);
  }

  /* ---------------- boot ---------------- */
  function boot() {
    buildControls();
    bindTooltip();
    render();
    writeDiag();
  }

  window.__app = {
    state: state, compute: compute, buildCsv: function () { return buildCsv(lastRes || compute()); }, render: render
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
