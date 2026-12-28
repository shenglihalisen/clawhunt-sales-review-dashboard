# solution/ — 参考成品（麦田与海 · 2025 年度销售复盘看板）

零依赖静态站：原生 HTML + CSS + JavaScript，图表为运行时生成的内联 SVG。无 npm、无构建、无 CDN、无外链字体或图片。

## 启动

```sh
cd solution
python -m http.server 8080
# 打开 http://127.0.0.1:8080/
```

`file://` 直接双击 `index.html` 也可用（数据已打包在 `data.js`，由 `tools/build_data_js.py` 从 `inputs/data/*.csv` 生成）。

URL 参数：`?stores=S01,S03&from=3&to=6` 设定初始筛选；`?diag=1` 在页面底部输出诊断 JSON（KPI 文本、DOM 计数、脚本错误、资源主机、滚动宽度）。

## 文件与职责

| 文件 | 职责 |
|---|---|
| `index.html` | 页面骨架：页眉、筛选面板、6 张 KPI 卡、4 个图卡、明细表、页脚、tooltip 容器 |
| `styles.css` | 暖棕主题（`--accent: #b4552d`）、CSS Grid 12 栏布局、1120px / 720px 两个响应式断点 |
| `charts.js` | `window.CHARTS`：`renderTrend`（双轴折线+柱）、`renderHeatmap`（热力表 + 图例）、`renderTopSku`（横条排行）、`renderTargets`（目标进度条）；`window.FMT` 统一数字格式 |
| `app.js` | 状态（`stores` / `from` / `to`）→ `compute()` → `render()`；筛选控件、tooltip、CSV 导出、诊断块；暴露 `window.__app` |
| `data.js` | `window.CH_DATA`：由 3 张 CSV 打包的数组（daily / monthly / skus），行数与 CSV 完全一致 |

## R1–R9 需求 → 实现位置

| 需求 | 实现位置 |
|---|---|
| R1 页面骨架、标题、数据区间、页脚模拟数据声明 | `index.html` 的 `.topbar` / `h1` / `.subtitle` / `.footer` |
| R2 KPI 卡（总营收、订单数、客单价、毛利率、退款率，随筛选变化） | `app.js` `renderKpis()` → `#kpi-*`；口径见 `compute()` 中 `revenue / orders / cost / refunds` |
| R3 月度趋势（折线营收 + 柱订单，双轴，悬停 tooltip） | `charts.js` `renderTrend()`；`app.js` `trendRev / trendOrders`；tooltip 由 `bindTooltip()` 统一处理 |
| R4 门店 × 品类热力矩阵（格内万元 1 位小数，无销售 `—`，色阶） | `charts.js` `renderHeatmap()` + `heatColor()`；`app.js` 中 `res.heat` 聚合 |
| R5 Top 5 单品排行 | `charts.js` `renderTopSku()`；`app.js` 中 `res.skuTop`（营收降序 → 销量降序 → `sku_id` 升序） |
| R6 门店目标达成（按月折算目标、百分比、达成徽章） | `charts.js` `renderTargets()`；`app.js` `res.targetRows`（`target_cents * months / 12`） |
| R7 联动筛选（chips 多选、起止月下拉、全部视图重算） | `app.js` `buildControls()` / `syncControls()`；任意控件触发 `render()` |
| R8 明细表 + 导出当前明细 CSV | `app.js` `renderTable()` / `buildCsv()` / `#export-csv` 点击下载 Blob |
| R9 边界与响应式（闭店空态、无 NaN/Infinity、三档无横向溢出、键盘可操作） | `app.js` 中 `orders > 0 ? … : "—"` 分支与空态判断；`charts.js` 的 `emptyBlock()`；`styles.css` 媒体查询；chips/select/button 的原生键盘焦点与 `aria-*` 属性 |

## 验证

```sh
python tools/verify.py
```

脚本会以本目录为 docroot 在 `127.0.0.1:8099` 起静态服务，用无头 Chromium 以 CDP 设置 1440 / 768 / 390 视口，对 5 个 URL 状态做 KPI 与 DOM 断言，并在真实页面上依次点击门店 chip、改月份下拉、点重置、取导出 CSV、派发 `mousemove` 验证 tooltip。结果写入仓库根的 `verification-evidence.json`（含 3 张截图）。
