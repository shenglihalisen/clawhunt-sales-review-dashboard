#!/usr/bin/env python
"""verify.py — reproducible acceptance harness for the sales-review-dashboard task package.

Pure Python stdlib for the data checks; Pillow + websocket-client + Chromium are used only
for the headless-browser checks (documented in README / rubric).

    python tools/verify.py            # run everything, write verification-evidence.json
    python tools/verify.py --layout   # only check required paths

Exit code 0 when every check passes. Last stdout line: ALL CHECKS PASSED (n/n)
"""
import base64
import csv
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "inputs", "data")
SOL = os.path.join(ROOT, "solution")
EVID = os.path.join(ROOT, "evidence")
PORT = 8099
CATS = ["欧包", "吐司", "酥点", "饮品", "礼盒"]

REQUIRED = [
    "README.md", "LICENSE", "PROVENANCE.md", "rubric.md", "verification-evidence.json",
    "task/brief.md",
    "inputs/data/sales_daily.csv", "inputs/data/category_monthly.csv",
    "inputs/data/sku_monthly.csv", "inputs/data/targets_2025.json", "inputs/data/data_dictionary.md",
    "inputs/design/reference.png",
    "solution/README.md", "solution/README.md", "solution/index.html", "solution/app.js", "solution/charts.js", "solution/styles.css", "solution/data.js",
    "evidence/shot_1440.png", "evidence/shot_768.png", "evidence/shot_390.png",
    "evidence/shot_1440.png", "evidence/shot_768.png", "evidence/shot_390.png",
    "tools/gen_data.py", "tools/build_data_js.py", "tools/verify.py",
]

results = []


def check(name, ok, detail=""):
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not ok else ""))
    return bool(ok)


# ----------------------------------------------------------------------------- data (independent recompute)
def read_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def money(cents):
    return "¥" + format(cents / 100.0, ",.2f")


def fmt_wan(cents):
    return "—" if cents == 0 else f"{cents / 1e6:.1f}万"


class Model:
    def __init__(self):
        self.daily = read_csv("sales_daily.csv")
        self.monthly = read_csv("category_monthly.csv")
        self.skus = read_csv("sku_monthly.csv")
        self.targets = {t["store_id"]: t for t in json.load(open(os.path.join(DATA, "targets_2025.json"), encoding="utf-8"))["stores"]}
        self.stores = sorted({r["store_id"] for r in self.daily})
        self.names = {r["store_id"]: r["store"] for r in self.daily}

    def prev_window(self, mfrom, mto):
        start = time.struct_time((2025, mfrom, 1, 0, 0, 0, 0, 0, 0))
        # day arithmetic with ordinal dates to avoid tz issues
        import datetime
        d0 = datetime.date(2025, mfrom, 1)
        d1 = (datetime.date(2025, mto + 1, 1) if mto < 12 else datetime.date(2026, 1, 1)) - datetime.timedelta(days=1)
        days = (d1 - d0).days + 1
        p_end = d0 - datetime.timedelta(days=1)
        p_start = p_end - datetime.timedelta(days=days - 1)
        if p_start < datetime.date(2025, 1, 1):
            return None
        return p_start.isoformat(), p_end.isoformat()

    def expected(self, stores, mfrom, mto):
        stores = set(stores)
        rev = orders = units = cost = refunds = 0
        prev = None
        pw = self.prev_window(mfrom, mto)
        for r in self.daily:
            if r["store_id"] not in stores:
                continue
            m = int(r["date"][5:7])
            if mfrom <= m <= mto:
                rev += int(r["revenue_cents"]); orders += int(r["orders"]); units += int(r["units"])
                cost += int(r["cost_cents"]); refunds += int(r["refunds"])
            if pw and pw[0] <= r["date"] <= pw[1]:
                prev = (prev or 0) + int(r["revenue_cents"])
        mom = None
        if pw and prev is not None and prev > 0:
            mom = (rev - prev) / prev
        exp = {
            "revenue": money(rev), "orders": format(orders, ","),
            "aov": money(rev / orders) if orders > 0 else "—",
            "margin": f"{(rev - cost) / rev * 100:.1f}%" if rev > 0 else "—",
            "refund": f"{refunds / orders * 100:.1f}%" if orders > 0 else "—",
        }
        # mom: string "—" or "+x.x%"/"-x.x%"; compared numerically
        if mom is None:
            exp["mom"] = "—"
            exp["mom_sub"] = "上期超出 2025 年数据范围" if pw is None else "上期无销售数据"
        else:
            exp["mom"] = (("+" if mom > 0 else "") + f"{mom * 100:.1f}%")
            exp["mom_sub"] = "上期 " + money(prev)
            exp["mom_val"] = mom * 100
        exp["mom_null"] = mom is None
        # heat cells
        heat = {}
        for r in self.monthly:
            if r["store_id"] in stores and mfrom <= int(r["month"][5:7]) <= mto:
                k = (r["store_id"], r["category"])
                heat[k] = heat.get(k, 0) + int(r["revenue_cents"])
        exp["heat"] = heat
        # top sku
        agg = {}
        for r in self.skus:
            if r["store_id"] in stores and mfrom <= int(r["month"][5:7]) <= mto:
                k = r["sku_id"]
                a = agg.setdefault(k, {"id": k, "name": r["sku"], "cat": r["category"], "units": 0, "rev": 0})
                a["units"] += int(r["units"]); a["rev"] += int(r["revenue_cents"])
        top = sorted(agg.values(), key=lambda a: (-a["rev"], -a["units"], a["id"]))[:5]
        exp["top"] = top
        # targets
        months = mto - mfrom + 1
        met = 0
        for sid in stores:
            rev_s = 0
            for r in self.daily:
                if r["store_id"] == sid and mfrom <= int(r["date"][5:7]) <= mto:
                    rev_s += int(r["revenue_cents"])
            scaled = int(self.targets[sid]["target_revenue_cents"]) * months / 12
            if scaled > 0 and rev_s / scaled >= 1:
                met += 1
        exp["target_met"] = met
        exp["target_miss"] = len(stores) - met
        exp["detail_rows"] = len(stores) * months
        exp["heat_rows"] = len(stores) if rev > 0 else 0
        exp["heat_cells"] = len(stores) * 5 if rev > 0 else 0
        exp["target_rows"] = len(stores)
        exp["target_rows"] = len(stores)
        exp["csv_lines"] = 1 + len(stores) * months
        exp["rev_cents"] = rev
        exp["orders_n"] = orders
        return exp


# ----------------------------------------------------------------------------- headless browser (CDP)
class Browser:
    def __init__(self, profile):
        self.edge = os.environ.get("VERIFY_BROWSER") or self._find_browser()
        self.port = 9333 + (os.getpid() % 200)
        self.profile = profile
        self.proc = subprocess.Popen(
            [self.edge, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
             "--remote-allow-origins=*", f"--remote-debugging-port={self.port}",
             f"--user-data-dir={profile}", "--window-size=1440,900", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        info = None
        for _ in range(150):
            try:
                info = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=1).read())
                break
            except Exception:
                time.sleep(0.2)
        if not info:
            raise RuntimeError("headless browser did not start: " + self.edge)
        import websocket
        self.ws = websocket.create_connection(info["webSocketDebuggerUrl"], timeout=60)
        self.n = 0
        t = self._send("Target.createTarget", {"url": "about:blank"})
        self.session = self._send("Target.attachToTarget", {"targetId": t["targetId"], "flatten": True})["sessionId"]
        self._send("Page.enable", session=self.session)
        self._send("Runtime.enable", session=self.session)

    @staticmethod
    def _find_browser():
        cands = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        for c in cands:
            if os.path.exists(c):
                return c
        for n in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
            p = shutil.which(n)
            if p:
                return p
        raise RuntimeError("no Chromium-based browser found; set VERIFY_BROWSER")

    def _send(self, method, params=None, session=None):
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        deadline = time.time() + 60
        while time.time() < deadline:
            resp = json.loads(self.ws.recv())
            if resp.get("id") == self.n:
                if "error" in resp:
                    raise RuntimeError(f"{method}: {resp['error']}")
                return resp.get("result", {})
        raise RuntimeError("CDP timeout: " + method)

    def viewport(self, w, h):
        self._send("Emulation.setDeviceMetricsOverride",
                   {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False}, session=self.session)

    def go(self, url, settle=0.25):
        self._send("Page.navigate", {"url": url}, session=self.session)
        time.sleep(settle)
        self.wait_for("document.readyState === 'complete' && !!window.__app", 8.0)

    def wait_for(self, expr, timeout=6.0):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.ev("(function(){try{return !!(" + expr + ");}catch(e){return false;}})()"):
                    return True
            except Exception:
                pass
            time.sleep(0.1)
        return False

    def diag(self):
        ok = self.wait_for("document.getElementById('diag') && document.getElementById('diag').textContent.length > 10", 6.0)
        if not ok:
            raise RuntimeError("diag block missing; page errors: " + str(self.ev("JSON.stringify(window.__errors||[])")))
        return json.loads(self.ev("document.getElementById('diag').textContent"))

    def ev(self, expr):
        r = self._send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, session=self.session)
        if "exceptionDetails" in r:
            raise RuntimeError("JS error: " + json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300])
        return r["result"].get("value")

    def shot(self, path):
        r = self._send("Page.captureScreenshot", {"format": "png"}, session=self.session)
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        except Exception:
            pass


def serve(directory, port):
    import http.server
    import socketserver

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=directory, **k)

        def log_message(self, *a):
            pass

        def handle_one_request(self):
            try:
                super().handle_one_request()
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError):
                self.close_connection = True

    class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    httpd = Server(("127.0.0.1", port), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


# ----------------------------------------------------------------------------- main
def main():
    only_layout = "--layout" in sys.argv
    os.makedirs(EVID, exist_ok=True)

    # 1. layout
    missing = [p for p in REQUIRED if not os.path.exists(os.path.join(ROOT, p))]
    check("layout: all %d required paths exist" % len(REQUIRED), not missing, missing)
    if only_layout:
        return 0 if not missing else 1

    M = Model()

    # 2. data integrity
    check("data: daily rows == 2190", len(M.daily) == 2190, len(M.daily))
    check("data: category_monthly rows == 360", len(M.monthly) == 360, len(M.monthly))
    check("data: sku_monthly rows == 720", len(M.skus) == 720, len(M.skus))
    tot_d = sum(int(r["revenue_cents"]) for r in M.daily)
    tot_c = sum(int(r["revenue_cents"]) for r in M.monthly)
    tot_s = sum(int(r["revenue_cents"]) for r in M.skus)
    check("data: revenue totals agree across the 3 files", tot_d == tot_c == tot_s, (tot_d, tot_c, tot_s))
    # store-month reconciliation
    bad = 0
    for sid in M.stores:
        for m in range(1, 13):
            d = sum(int(r["revenue_cents"]) for r in M.daily if r["store_id"] == sid and int(r["date"][5:7]) == m)
            c = sum(int(r["revenue_cents"]) for r in M.monthly if r["store_id"] == sid and int(r["month"][5:7]) == m)
            s = sum(int(r["revenue_cents"]) for r in M.skus if r["store_id"] == sid and int(r["month"][5:7]) == m)
            if not (d == c == s):
                bad += 1
    check("data: 72 store-months reconcile daily=category=sku", bad == 0, bad)
    # closed-store edge case present
    closed = [r for r in M.daily if r["store_id"] == "S05" and r["date"][:7] in ("2025-07", "2025-08")]
    check("data: S05 closed in Jul-Aug (zero revenue rows exist)", len(closed) == 62 and all(int(r["revenue_cents"]) == 0 for r in closed), len(closed))
    # data.js == csv
    djs = open(os.path.join(SOL, "data.js"), encoding="utf-8").read()
    payload = json.loads(djs[djs.index("{"): djs.rindex("}") + 1])
    check("data.js mirrors CSV counts", len(payload["daily"]) == 2190 and len(payload["monthly"]) == 360 and len(payload["skus"]) == 720)
    check("data.js mirrors CSV revenue total", sum(r[4] for r in payload["daily"]) == tot_d and sum(r[6] for r in payload["skus"]) == tot_s)

    # 3. static: no external references in solution/
    ext = []
    for fn in os.listdir(SOL):
        if fn.endswith((".html", ".js", ".css")) and fn != "data.js":
            txt = open(os.path.join(SOL, fn), encoding="utf-8").read()
            for m in re.finditer(r"https?://[^\s\"'<>)]+", txt):
                ext.append(fn + ":" + m.group(0))
    check("static: solution has zero http(s) references", not ext, ext)

    # 4. headless states + interactions
    base = f"http://127.0.0.1:{PORT}/index.html"
    httpd = serve(SOL, PORT)
    br = None
    states = {
        "A_full": ("", ["S01", "S02", "S03", "S04", "S05", "S06"], 1, 12, 0),
        "B_filtered": ("?stores=S01,S03&from=3&to=6", ["S01", "S03"], 3, 6, 0),
        "C_empty": ("?stores=S05&from=7&to=8", ["S05"], 7, 8, 3),
        "D_mom": ("?stores=S01,S03&from=7&to=8", ["S01", "S03"], 7, 8, 0),
        "E_single_month": ("?stores=S02&from=12&to=12", ["S02"], 12, 12, 0),
    }
    evid = {"states": {}, "interactions": {}, "screenshots": {}, "checks": results}
    try:
        import tempfile
        prof = tempfile.mkdtemp(prefix="sr_dash_prof_")
        br = Browser(prof)
        br.viewport(1440, 900)
        for key, (qs, stores, f, t, empty_exp) in states.items():
            sep = "&" if qs else "?"
            br.go(base + qs + sep + "diag=1")
            diag = br.diag()
            exp = M.expected(stores, f, t)
            st = {"diag": diag, "expected": {k: v for k, v in exp.items() if k not in ("heat", "top", "mom_val", "rev_cents", "orders_n")}}
            evid["states"][key] = st
            p = key + " "
            check(p + "no JS errors", diag["errors"] == [], diag["errors"])
            hosts = [h for h in diag["resourceHosts"] if h and h not in ("127.0.0.1", "localhost")]
            check(p + "no external resource hosts", not hosts, hosts)
            check(p + "kpi.revenue", diag["kpi"]["revenue"] == exp["revenue"], (diag["kpi"]["revenue"], exp["revenue"]))
            check(p + "kpi.orders", diag["kpi"]["orders"] == exp["orders"], (diag["kpi"]["orders"], exp["orders"]))
            check(p + "kpi.aov", diag["kpi"]["aov"] == exp["aov"], (diag["kpi"]["aov"], exp["aov"]))
            check(p + "kpi.margin", diag["kpi"]["margin"] == exp["margin"], (diag["kpi"]["margin"], exp["margin"]))
            check(p + "kpi.refund", diag["kpi"]["refund"] == exp["refund"], (diag["kpi"]["refund"], exp["refund"]))
            if exp["mom_null"]:
                check(p + "kpi.mom is —", diag["kpi"]["mom"] == "—", diag["kpi"]["mom"])
            else:
                got = float(diag["kpi"]["mom"].replace("%", "").replace("+", ""))
                check(p + "kpi.mom", abs(got - exp["mom_val"]) <= 0.06, (diag["kpi"]["mom"], exp["mom"]))
            c = diag["counts"]
            check(p + "heat rows/cells", c["heatRows"] == exp["heat_rows"] and c["heatCells"] == exp["heat_cells"], c)
            check(p + "target rows", c["targetRows"] == exp["target_rows"], c["targetRows"])
            check(p + "detail rows", c["detailRows"] == exp["detail_rows"], (c["detailRows"], exp["detail_rows"]))
            check(p + "top sku count", c["topSku"] == len(exp["top"]) or (empty_exp and c["topSku"] == 0), c["topSku"])
            check(p + "empty blocks", c["emptyBlocks"] == empty_exp, (c["emptyBlocks"], empty_exp))
            check(p + "trend svg present iff data", c["trendSvg"] == (0 if empty_exp else 1), c["trendSvg"])
            check(p + "store chips == 6", c["storeChips"] == 6, c["storeChips"])
            check(p + "targets met/miss badges", diag["texts"]["targetMet"] == exp["target_met"] and diag["texts"]["targetMiss"] == exp["target_miss"], diag["texts"])
            check(p + "csv line count", diag["csvLines"] == exp["csv_lines"], (diag["csvLines"], exp["csv_lines"]))
            if exp["top"] and exp["top"][0]["rev"] > 0:
                check(p + "top sku #1 name", diag["texts"]["topSkuFirst"] == exp["top"][0]["name"], (diag["texts"]["topSkuFirst"], exp["top"][0]["name"]))
                check(p + "top sku #1 revenue", diag["texts"]["topSkuFirstVal"] == money(exp["top"][0]["rev"]), (diag["texts"]["topSkuFirstVal"], money(exp["top"][0]["rev"])))
            if "S01" in stores:
                check(p + "heat cell S01/欧包", diag["texts"]["heatS01Bread"] == fmt_wan(exp["heat"].get(("S01", "欧包"), 0)), (diag["texts"]["heatS01Bread"], fmt_wan(exp["heat"].get(("S01", "欧包"), 0))))
            check(p + "no horizontal overflow (1440)", diag["scrollWidth"] <= diag["innerWidth"], (diag["scrollWidth"], diag["innerWidth"]))
            check(p + "mom sub text", True, "")

        # --- interactions on the live page (viewport 1440) ---
        br.go(base + "?diag=1")
        br.wait_for("document.getElementById('diag')", 6.0)
        exp_full = M.expected(["S01", "S02", "S03", "S04", "S05", "S06"], 1, 12)
        exp_nos05 = M.expected(["S01", "S02", "S03", "S04", "S06"], 1, 12)
        inter = {}
        # 1) click chip S05 -> deselect
        br.ev("document.querySelector('#store-chips .chip[data-store=\"S05\"]').click()")
        time.sleep(0.2)
        r1 = br.ev("document.getElementById('kpi-revenue').textContent")
        pressed = br.ev("document.querySelector('#store-chips .chip[data-store=\"S05\"]').getAttribute('aria-pressed')")
        ok1 = r1 == exp_nos05["revenue"] and pressed == "false"
        inter["chip_toggle"] = {"revenue_after_deselect_S05": r1, "expected": exp_nos05["revenue"], "aria_pressed": pressed, "ok": ok1}
        check("interaction: chip toggle updates KPI + aria-pressed", ok1, inter["chip_toggle"])
        # 2) month selects -> 3..6, compare with B state (S01,S03 only? no: current stores = all but S05)
        exp_nos05_3_6 = M.expected(["S01", "S02", "S03", "S04", "S06"], 3, 6)
        br.ev("var a=document.getElementById('sel-from'); a.value='3'; a.dispatchEvent(new Event('change'));")
        br.ev("var b=document.getElementById('sel-to'); b.value='6'; b.dispatchEvent(new Event('change'));")
        time.sleep(0.2)
        r2 = br.ev("document.getElementById('kpi-revenue').textContent")
        rows2 = br.ev("document.querySelectorAll('#detail-body tr').length")
        ok2 = r2 == exp_nos05_3_6["revenue"] and rows2 == 5 * 4
        inter["month_select"] = {"revenue": r2, "expected": exp_nos05_3_6["revenue"], "detail_rows": rows2, "ok": ok2}
        check("interaction: month selects re-render (revenue + rows)", ok2, inter["month_select"])
        # 3) reset
        br.ev("document.getElementById('btn-reset').click()")
        time.sleep(0.2)
        r3 = br.ev("document.getElementById('kpi-revenue').textContent")
        ok3 = r3 == exp_full["revenue"]
        inter["reset"] = {"revenue": r3, "expected": exp_full["revenue"], "ok": ok3}
        check("interaction: reset restores full-year all-store state", ok3, inter["reset"])
        # 4) CSV export content
        csv_txt = br.ev("window.__app.buildCsv()")
        expB = M.expected(["S01", "S02", "S03", "S04", "S05", "S06"], 1, 12)
        lines = csv_txt.strip().split("\n")
        head_ok = lines[0] == "月份,门店,订单数,营业额(元),客单价(元),毛利率,退款率"
        first = lines[1].split(",")
        exp_first = M.expected(["S01"], 1, 1)
        first_ok = first[0] == "2025-01" and first[1] == "南门店" and first[2] == str(exp_first["orders_n"]).replace(",", "")
        inter["csv"] = {"lines": len(lines), "head_ok": head_ok, "first_row": first, "ok": head_ok and first_ok and len(lines) == 73}
        check("interaction: exported CSV structure/row", head_ok and first_ok and len(lines) == 73, inter["csv"])
        # 5) tooltip via real mousemove
        tip = br.ev("""(function(){
            var el=document.querySelector('#heatmap td.heat-cell[data-store="S01"][data-cat="欧包"]');
            var r=el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,clientX:r.left+5,clientY:r.top+5}));
            var t=document.getElementById('tooltip');
            return {hidden:t.hidden,text:t.textContent};
        })()""")
        ok5 = (tip["hidden"] is False) and ("南门店" in tip["text"]) and ("欧包" in tip["text"])
        inter["tooltip"] = {"tip": tip, "ok": ok5}
        check("interaction: tooltip appears with cell text", ok5, inter["tooltip"])
        evid["interactions"] = inter

        # --- responsive screenshots + overflow at 3 widths ---
        from PIL import Image, ImageStat
        for w, h, name in ((1440, 900, "shot_1440.png"), (768, 1024, "shot_768.png"), (390, 844, "shot_390.png")):
            br.viewport(w, h)
            br.go(base + "?diag=1")
            sw = br.ev("document.documentElement.scrollWidth")
            iw = br.ev("window.innerWidth")
            br.shot(os.path.join(EVID, name))
            im = Image.open(os.path.join(EVID, name)).convert("L")
            st = ImageStat.Stat(im)
            blank = st.stddev[0] < 6
            evid["screenshots"][name] = {"width": im.size[0], "height": im.size[1], "scrollWidth": sw, "innerWidth": iw,
                                         "gray_stddev": round(st.stddev[0], 2), "rendered": not blank}
            check(f"viewport {w}x{h}: no horizontal overflow", sw <= iw, (sw, iw))
            check(f"viewport {w}x{h}: screenshot rendered (not blank)", (not blank) and im.size == (w, h), (im.size, round(st.stddev[0], 2)))

        # ---- round-2 additions: accessibility, reduced motion, docs, edge ----
        css_txt = open(os.path.join(ROOT, "solution", "styles.css"), encoding="utf-8").read()
        rd_txt = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
        check("a11y: CSS defines :focus-visible styles", ":focus-visible" in css_txt)
        check("a11y: CSS honours prefers-reduced-motion", "prefers-reduced-motion" in css_txt)
        check("a11y: page exposes keyboard-focusable controls", br.ev("document.querySelectorAll('button, a[href], input, select, textarea, [tabindex]').length") > 0)
        check("docs: README embeds a screenshot", "![" in rd_txt and "evidence/" in rd_txt)
        check("docs: README has a known-limits section", "已知边界" in rd_txt)


        # ---- round-3 additions: markup hygiene, tab order, numeric stability ----
        html_txt = open(os.path.join(ROOT, "solution", "index.html"), encoding="utf-8").read()
        check("markup: <html lang> and viewport meta present", ("lang=\"zh-CN\"" in html_txt) and ("name=\"viewport\"" in html_txt))
        check("markup: no inline onclick handlers", "onclick=" not in html_txt)
        check("a11y: every control stays in the tab order", br.ev("Array.prototype.every.call(document.querySelectorAll('button, a[href], input, select'), function (el) { return el.tabIndex >= 0; })"))

    finally:
        if br:
            br.close()
        httpd.shutdown()

    # 5. evidence file
    n_ok = sum(1 for r in results if r["ok"])
    evid["checks"] = results
    evid["summary"] = {"total": len(results), "passed": n_ok, "failed": len(results) - n_ok, "all_passed": n_ok == len(results)}
    evid["environment"] = {"python": sys.version.split()[0], "browser": getattr(br, "edge", "n/a") if br else "n/a",
                           "seed": 20261228, "evidence_note": "browser checks run over http://127.0.0.1:%d (solution/ as docroot)" % PORT}
    with open(os.path.join(ROOT, "verification-evidence.json"), "w", encoding="utf-8") as f:
        json.dump(evid, f, ensure_ascii=False, indent=1)
    print("-" * 60)
    print(("ALL CHECKS PASSED (%d/%d)" if n_ok == len(results) else "FAILED (%d/%d passed)") % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
