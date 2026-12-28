# 来源与授权（Provenance & Licensing）

本题包内**所有文件均为本单原创或由本仓库脚本生成**，不含任何第三方素材、第三方代码、真实经营数据、个人信息或凭证。整体以 MIT 许可发布（见 `LICENSE`），并明确允许用于 AI 模型的训练、评测与改写加工。

| 文件 / 目录 | 来源 | 许可证 | 可用于训练 / 评测 / 改写 |
|---|---|---|---|
| `task/brief.md`、`inputs/data/data_dictionary.md`、`rubric.md`、`README.md`、`PROVENANCE.md`、`solution/README.md` | 本单原创撰写 | MIT | 是（允许改写、再分发） |
| `inputs/data/sales_daily.csv`、`category_monthly.csv`、`sku_monthly.csv`、`targets_2025.json` | `tools/gen_data.py` 以固定种子 `20261228` 合成（Python 标准库 `random`），品牌、门店、单品、数值均为虚构 | MIT | 是 |
| `solution/data.js` | `tools/build_data_js.py` 由上述 CSV 机械打包生成（与 CSV 内容一致） | MIT | 是 |
| `solution/index.html`、`styles.css`、`charts.js`、`app.js` | 本单原创手写；图表为运行时生成的内联 SVG，无任何图表库 | MIT | 是 |
| `inputs/design/reference.png` | 由本仓库 `solution/` 在 1440×900 视口截图生成（`tools/verify.py` 可重跑截图） | MIT | 是 |
| `evidence/shot_1440.png`、`shot_768.png`、`shot_390.png` | 同上，`tools/verify.py` 生成 | MIT | 是 |
| `tools/gen_data.py`、`tools/build_data_js.py`、`tools/verify.py` | 本单原创；仅使用 Python 标准库（`verify.py` 另用 Pillow、websocket-client 做截图与 CDP 驱动） | MIT | 是 |

## 明确不存在的内容

- 无外部网络请求：`solution/` 下所有 `html/js/css`（`data.js` 为数据）不含任何 `http://` / `https://` 引用（`verify.py` 静态扫描 + 运行时 `performance` 检查，见 `verification-evidence.json`）。
- 无第三方库 / 框架 / 字体文件：字体使用系统字体栈（`Segoe UI`、`PingFang SC`、`Microsoft YaHei`、`system-ui`）。
- 无图片、音频、视频等二进制素材（除上述由本仓库截图生成的两张 PNG）。
- 无真实个人数据、真实门店数据、真实品牌：品牌「麦田与海」、门店名、单品名、所有金额均为虚构。

## 许可摘要（MIT）

允许任何人免费使用、复制、修改、合并、发布、分发、再许可及销售本软件的副本，须在副本中保留版权声明与许可声明。软件按「原样」提供，不附带任何明示或默示担保。
