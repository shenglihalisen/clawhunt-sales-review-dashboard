# 麦田与海 · 2025 年度销售复盘看板

![首屏截图](evidence/shot_1440.png)

![768px](evidence/shot_768.png) · ![390px](evidence/shot_390.png)


一家虚构烘焙连锁的年度复盘看板：6 家门店、5 大品类、10 款单品，全年 365 天的销售。按门店多选、月份区间筛选，KPI、趋势、热力矩阵、Top 5 单品、门店目标达成和明细表全都跟着联动。

## 怎么跑

双击 `solution/index.html`，或 `cd solution && python -m http.server 8000`。

- `?stores=S01,S03&from=3&to=6` 设定初始筛选
- `?diag=1` 页面底部输出诊断 JSON

## 里面有什么

- `task/brief.md` —— 需求书（三轮：基础版 → 联动与结构 → 收口与边界）
- `inputs/data/` —— `sales_daily.csv`（2,190 行：6 店 × 365 天）、`category_monthly.csv`（360 行）、`sku_monthly.csv`（720 行）、`targets_2025.json`、`data_dictionary.md`
- `inputs/design/reference.png` —— 1440×900 参考截图
- `solution/` —— `index.html`、`styles.css`、`charts.js`（手写内联 SVG）、`app.js`、`data.js`
- `rubric.md`、`tools/verify.py`

## 实测

| 项 | 结果 |
|---|---|
| `python tools/verify.py` | 135/135 |
| 全量筛选（6 店 × 1–12 月） | 总营收 ¥9,187,488.90；订单 239,514；客单价 ¥38.36；毛利率 62.2%；退款率 0.7% |
| Top 1 单品 | 海盐芝士欧包 ¥1,502,308.07 |
| 目标达成 | 2 家达成（S02 103.1%、S05 107.5%），4 家未达成 |
| 边界 | 大学城店 7–8 月闭店：KPI 不出 NaN，图表显示空态，导出只剩表头 |
| 视口 | 1440 / 768 / 390 无横向滚动 |

## 说明

- 金额全部以「分」存整数，汇总完再格式化，避免浮点误差。
- 图表是手写内联 SVG，没有图表库；`file://` 直接打开也能用（数据打包在 `data.js`）。
- 数据由 `tools/gen_data.py` 合成；改完数据要跑 `tools/build_data_js.py` 重新打包。

> 逐条验收自查：[ACCEPTANCE.md](ACCEPTANCE.md)

## 已知边界

- 数据为合成数据（6 店 × 365 天），不代表真实门店经营。
- 只在 Chromium 内核下做了三档视口截图检查。
- 导出 CSV 时未压缩，明细行数随筛选范围线性增长。

## 授权

MIT。合成数据。详见 `PROVENANCE.md`。

---

**English.** An annual sales review dashboard for a fictional bakery chain: 6 stores, 5 categories, 10 SKUs, 365 days of synthetic sales. Filter by stores and a month range; KPIs, monthly trend (dual axis), store × category heatmap, Top-5 products, store target progress and a detail table with CSV export all update together. Amounts are kept in integer cents; charts are hand-written inline SVG. `python tools/verify.py` runs 135 checks across data recomputation, five UI states, five interactions and three viewports. MIT.
