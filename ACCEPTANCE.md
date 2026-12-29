# 验收自查 / Acceptance checklist · 麦田与海 · 2025 年度销售复盘看板

场景：数据看板 · 销售分析 · 中等 · 题包目录：本仓库根 · 参考成品入口：`solution/index.html`

## 五条验收标准逐条对照

| 验收标准 | 对应物 | 自检方式 |
|---|---|---|
| 1. 四部分齐全，放一个目录/仓库 | `task/brief.md` · `inputs/` · `solution/` · `rubric.md` | 见 README 的结构说明 |
| 2. 参考成品干净环境可运行、与需求逐条对应 | `solution/index.html`（零依赖、无外链、无外部字体/图片） | 双击 `solution/index.html`；`?stores=S01,S03&from=3&to=6` 设定初始筛选 |
| 3. rubric 视觉/功能/定量各有可判定条件 | `rubric.md` 的 V1–V5 / F1–F6 / Q1–Q6 + 反向检查 | 每条都有断言名 |
| 4. 素材来源与授权（覆盖训练、允许改写） | `PROVENANCE.md` · `LICENSE`（MIT） | 无外部素材 |
| 5. 属指定场景与题型、不与其他单重复 | `task/brief.md` 首段写明场景与编号 | 与前次/同批题材不重 |

## 一键复验

```bash
python tools/verify.py    # 末行必须是 ALL CHECKS PASSED (135/135)
```

当前实测：**135/135** 条断言全部通过（详见 `verification-evidence.json`）。

## 内容深度（可核对的事实）

- 6 店 × 365 天 2190 行日级 + 品类月 360 + 单品月 720，全部整数分运算
- 5 个筛选状态 × 5 项交互（筛选/切片/CSV 导出/tooltip/空态）均有断言
- 全量校验：总营收 ¥9,187,488.90、订单 239,514、客单价 ¥38.36、毛利率 62.2%
- 边界：大学城店 7–8 月闭店时 KPI 无 NaN、图表空态、导出仅表头

## 已知边界

见 README 的「已知边界」小节；不影响上述验收条款。
