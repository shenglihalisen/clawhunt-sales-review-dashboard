# 麦田与海 · 2025 年度销售复盘看板 — Visual Coding 题包（数据看板 · 销售分析 · 中等）

一道完整的 Visual Coding 创意编程评测题：给定合成销售数据（日级门店汇总、品类月度、单品月度、年度目标）与字段口径、自然语言需求（三轮演进）、参考图，用原生代码交付离线可运行的交互式销售复盘看板。

四部分齐全：**原始需求**（`task/brief.md`）· **输入素材**（`inputs/`）· **参考成品**（`solution/`）· **验收 rubric**（`rubric.md`）。编号 #01819，场景「数据看板 · 销售分析 · 中等」。

## 验收标准 → 文件映射

| 验收标准 | 对应文件 | 说明 |
|---|---|---|
| 1. 四部分齐全，放一个仓库 | `task/brief.md` · `inputs/` · `solution/` · `rubric.md` | 本 README 顶部目录即入口 |
| 2. 参考成品干净环境可启动运行、与需求逐条对应 | `solution/index.html` 等 5 个文件 + `solution/README.md` 的 R1–R9 对照表 | 零依赖静态站：`python -m http.server 8080 --directory solution`，或 `file://` 直接打开 |
| 3. rubric 对视觉 / 功能 / 定量各有可判定条件 | `rubric.md` | 视觉 V1–V5、功能 F1–F6、定量 Q1–Q6，全部「是 / 否」+ 复核方法 + 期望值 + 反向检查 |
| 4. 素材来源与授权（覆盖训练并允许改写） | `PROVENANCE.md` · `LICENSE` | 全部自建/自生成；MIT；逐文件来源表 |
| 5. 属指定场景与题型、不与其他单重复 | `task/brief.md` 第 1 行 · 本 README | 品牌「麦田与海」、6 店 5 品类 10 单品、数据与题面均原创；编号 #01819 |

## 目录结构

```
sales-review-dashboard/
├─ README.md                    本文件：总览、启动、验收命令、映射表
├─ task/brief.md                原始需求 R1–R9，三轮演进（v1 基础 / v2 联动与结构 / v3 收口与边界）
├─ inputs/
│  ├─ data/sales_daily.csv      2,190 行：6 门店 × 365 天日级汇总（含 S05 暑假闭店 62 天全零行）
│  ├─ data/category_monthly.csv 360 行：6 门店 × 12 月 × 5 品类
│  ├─ data/sku_monthly.csv      720 行：6 门店 × 12 月 × 10 单品（礼盒仅节令月有售）
│  ├─ data/targets_2025.json    各门店 2025 年度营收目标
│  ├─ data/data_dictionary.md   字段、对账关系、指标口径（含环比、目标折算、边界约定）
│  └─ design/reference.png      1440×900 参考成品截图
├─ solution/                    零依赖参考成品
│  ├─ index.html                页面结构（页眉 / 筛选 / KPI / 图卡 / 明细表）
│  ├─ styles.css                暖棕主题、CSS Grid 响应式（1120px / 720px 两个断点）
│  ├─ charts.js                 手写内联 SVG：趋势双轴图、热力矩阵、Top5 横条、目标进度
│  ├─ app.js                    状态、筛选、指标计算、CSV 导出、tooltip、诊断块
│  ├─ data.js                   由 inputs/data/*.csv 生成的页面数据（可 file:// 打开）
│  └─ README.md                 R1–R9 需求 → 实现位置对照 + 启动说明
├─ tools/
│  ├─ gen_data.py               合成数据生成器（seed 20261228，标准库，可复现）
│  ├─ build_data_js.py          CSV → solution/data.js 打包
│  └─ verify.py                 验收脚本（独立复算 + CDP 驱动无头浏览器交互 + 截图）
├─ evidence/                    截图（1440 / 768 / 390）
├─ rubric.md                    评分器（V / F / Q 三表 + 反向检查）
├─ PROVENANCE.md · LICENSE      来源、授权、MIT
└─ verification-evidence.json   自动验收实测输出（127 项检查、各状态 DOM 实测值、交互结果）
```

## 启动（参考成品）

```sh
cd solution
python -m http.server 8080
# 打开 http://127.0.0.1:8080/
```

也可直接双击 `solution/index.html`（`file://` 下同样可用，数据已打包进 `data.js`）。

可选 URL 参数（便于评测定位状态）：`?stores=S01,S03&from=3&to=6` 设定初始筛选；`?diag=1` 在页面底部输出诊断 JSON（KPI 文本、计数、错误、资源主机、滚动宽度）。

## 验收（一键复现）

```sh
python tools/verify.py          # 全量：布局 + 数据复算 + 5 个状态 + 5 项交互 + 3 档视口截图
python tools/verify.py --layout # 只检查必需路径
```

依赖：Python 3.10+、`pillow`、`websocket-client`、本机 Chromium 内核浏览器（Edge / Chrome，可用环境变量 `VERIFY_BROWSER` 指定路径）。
成功时末行打印 `ALL CHECKS PASSED (n/n)`，并覆盖写入 `verification-evidence.json`。

最近一次结果：**127 / 127 通过**（见 `verification-evidence.json` 的 `summary` 字段）。

## 关键实测数字（全量筛选：6 店 × 1–12 月）

| 指标 | 值 |
|---|---|
| 总营收 | ¥9,187,488.90 |
| 订单数 | 239,514 |
| 客单价 | ¥38.36 |
| 毛利率 | 62.2% |
| 退款率 | 0.7% |
| Top 1 单品 | 海盐芝士欧包 ¥1,502,308.07 |
| 目标达成 | 2 家达成（S02 103.1%、S05 107.5%）· 4 家未达成 |
