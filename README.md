# SmartNote · 数学第一章闭环演示（同行分享包）

[![License: MIT + CC BY-NC-SA 4.0](https://img.shields.io/badge/License-MIT%20%2B%20CC%20BY--NC--SA%204.0-lightgrey.svg)](LICENSE)

> **KP = Knowledge Point（知识点）** — 本包以教材节段 KP 为锚，把错题证据接到策略组块与五态卡片闭环。

---

## 在线演示（GitHub Pages）

启用仓库 Pages（分支 `main`，目录 `/ (root)`）后，演示入口为：

**https://netrobin.github.io/smartnote/**

根目录 `index.html` 与 `01_一眼看懂_离线演示与汇报/错题卡_空间向量公开演示版.html` **字节一致**，打开即为 **35 张卡、五态齐全** 的单文件离线演示（无需后端）。

### 本地离线打开

| 方式 | 路径 |
|------|------|
| 推荐（与 Pages 同源） | 双击仓库根目录 **`index.html`** |
| 原分享路径 | `01_一眼看懂_离线演示与汇报/错题卡_空间向量公开演示版.html` |

浏览器直接打开即可；详见 `01_一眼看懂_离线演示与汇报/演示使用说明.md`。

更完整的阅读顺序、五态说明与 `kp` / `kp_ids` 对照见 **[README_同行阅读指南.md](README_同行阅读指南.md)**。

---

## 30 秒方法论

1. **教材 KP 与关联**：题挂到节段（主 KP + 前置/对比/包含边）。
2. **策略组块**：在 KP 锚定后对齐 `block词表_v1.tsv`（Strategy Hook），生成 link/pick/family/transfer 卡。
3. **五态闭环**：`solve → link → pick → family → transfer` 在同一张知识骨架上训练。

链路：**错题证据 → 教材节点 → 策略组块 → 五态卡片 → 可复现构建脚本**。

---

## 目录与文件清单（已脱敏）

```
SmartNote_同行分享包/
├── README.md                        ← GitHub 仓库首页（本文件）
├── README_同行阅读指南.md            ← 详细阅读顺序与五态表
├── LICENSE                          ← MIT（03 源码）+ CC BY-NC-SA 4.0（教学内容）
├── index.html                       ← Pages 入口，35 卡演示（与 01 目录演示 HTML 同源）
├── 01_一眼看懂_离线演示与汇报/
│   ├── 错题卡_空间向量公开演示版.html
│   └── 演示使用说明.md
│   （如需会议论文或汇报材料，可后续另附公开链接 / 按需获取）
├── 02_原理与案例_全链路走查/
│   ├── 01_教材知识点图谱_空间向量.md
│   ├── 01_教材知识点卡片_math_ch1_kp_cards.json   # 16 条 KP（§1.1.1–§1.2.5）
│   ├── 02_全链路走查案例_Q20与Q11精算.md
│   ├── 02_Q20与Q11精算卡片_worked_cards.json       # 4 张卡
│   └── 03_跨学科对照_化学18题策略路径案例分析.md
└── 03_技能规范与复现源码/
    ├── smartnote_v9_SKILL.md
    ├── strategy_hook_spec.md
    ├── block词表_v1.tsv                # 共 70 条跨科策略组块，本数学样板实际用到 24 个
    ├── build_textbook_index.py
    ├── audit_report_审校摘要.md
    └── flashcard_builder/
        ├── build_preview.py
        ├── preview_template.html
        ├── block词表_v1.tsv
        ├── cards/                      # 35 张演示卡 JSON
        └── assets/                       # 10 张题图（构建时内联）
```

### 五种错题卡（本演示）

| 问法 | 张数 | 定位 |
|------|------|------|
| solve | 23 | 单题精讲 |
| pick | 3 | 方法判别 |
| link | 2 | 跨题提炼 |
| family | 4 | 同族汇总 |
| transfer | 3 | 迁移变式 |
| **合计** | **35** | |

---

## 本地重编译演示 HTML

```bash
cd 03_技能规范与复现源码/flashcard_builder
python3 -B build_preview.py --out ../../01_一眼看懂_离线演示与汇报/错题卡_空间向量公开演示版.html
```

需要 **Python 3** 与 **Node.js**（`build_preview.py` 用 `node --check` 校验内联脚本）。重编译后若需同步 Pages 根入口，将输出文件复制为根目录 `index.html`。

---

## License 摘要

| 范围 | 许可 |
|------|------|
| `03_技能规范与复现源码/` 内代码、脚本、HTML/CSS/JS 模板 | **MIT** |
| 说明文档、KP/组块/例题卡、题图及演示中的教学内容 | **CC BY-NC-SA 4.0** |

详见 [LICENSE](LICENSE)。版权持有者：**netrobin**（2026）。

---

*生成日期：2026-12-10 · SmartNote 数学第一章公开闭环演示（已脱敏分享副本）*