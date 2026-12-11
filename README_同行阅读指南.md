# SmartNote 应用指南

> 仓库首页与 GitHub Pages 说明见根目录 **[README.md](README.md)**。

## 30 秒看懂方法论

SmartNote 把「错题」当作知识建构的入口，而不是题库标签：

1. **教材知识点（KP, Knowledge Point）与关联**：先把题挂到教科书节段（主 KP + 前置/对比/包含边），术语以教材 `clean.md` 原文为准。
2. **策略组块抽取**：在 KP 锚定之后，从解题动作里抽取可对齐 `block词表_v1.tsv` 的组块（Strategy Hook），再生成 link/pick/family/transfer 卡。
3. **五态错题卡闭环**：`solve → link → pick → family → transfer` 五种问法在同一张知识骨架上训练；公开演示用单文件 HTML 离线浏览。

链路：**错题证据 → 教材节点 → 策略组块 → 五态卡片 → 可复现构建脚本**。

---

## 建议阅读顺序

| 你想… | 先打开 | 再用 |
|--------|--------|------|
| **3 分钟建立直觉** | 根目录 `index.html` 或 `01_一眼看懂_离线演示与汇报/错题卡_空间向量公开演示版.html`（浏览器双击） | 同目录 `演示使用说明.md` |
| **15 分钟走完数学全链路** | `02_原理与案例_全链路走查/02_全链路走查案例_Q20与Q11精算.md` | `01_教材知识点图谱_空间向量.md` + `02_Q20与Q11精算卡片_worked_cards.json` |
| **看跨学科策略路径** | `02_原理与案例_全链路走查/03_跨学科对照_化学18题策略路径案例分析.md` | 同目录案例内引用的组块与策略对照 |
| **技术人员复现 HTML** | `03_技能规范与复现源码/flashcard_builder/` | 下文「本地重编译」 |



---

## 目录与文件清单（已脱敏）

```
SmartNote_同行分享包/
├── README.md / README_同行阅读指南.md
├── LICENSE
├── index.html                              # 与 01 目录演示 HTML 同源（Pages 入口）
├── 01_一眼看懂_离线演示与汇报/
│   ├── 错题卡_空间向量公开演示版.html   # 35 张卡，五态齐全，~0.53 MB 单文件离线
│   └── 演示使用说明.md
├── 02_原理与案例_全链路走查/
│   ├── 01_教材知识点图谱_空间向量.md
│   ├── 01_教材知识点卡片_math_ch1_kp_cards.json   # 16 条 KP（§1.1.1–§1.2.5）
│   ├── 02_全链路走查案例_Q20与Q11精算.md
│   ├── 02_Q20与Q11精算卡片_worked_cards.json       # 4 张卡（2 solve + 1 link + 1 transfer）
│   └── 03_跨学科对照_化学18题策略路径案例分析.md
└── 03_技能规范与复现源码/
    ├── smartnote_v9_SKILL.md          # §5.1.1 说明 kp_ids 与演示 kp 对象双轨
    ├── strategy_hook_spec.md
    ├── block词表_v1.tsv                # 共 70 条跨科策略组块，本数学样板实际用到 24 个
    ├── build_textbook_index.py        # 示例：扫描教材文本生成索引
    ├── audit_report_审校摘要.md       # 独立审校 + 分享包修复状态
    └── flashcard_builder/             # 与演示 HTML 同源
        ├── build_preview.py
        ├── preview_template.html
        ├── block词表_v1.tsv
        ├── cards/                     # 35 张演示卡 JSON
        └── assets/                      # 10 张题图（构建时内联）
```

### 五种错题卡说明（solve / link / pick / family / transfer）

认知递进一句话：**solve（吃透单题） → pick（判别选路）+ link（跨题提炼）+ family（同族收拢） → transfer（换题迁移验证）**。

| 问法名称 | 中文定位 | 本版张数 | 训练目标与特点 | 代表示例 |
|----------|----------|----------|----------------|----------|
| solve | 单题精讲 | 23 | 对着试卷原题逐步拆解；正面是题面，反面分段揭晓步骤与图示 | Q20(Ⅱ) · 三棱柱中的二面角 |
| pick | 方法判别 | 3 | 动笔前先判断该用哪条公式或路线；正面是自拟判别问法 | P1 · 空间角三选一（判别题） |
| link | 跨题提炼 | 2 | 把两道表面不同的题并置，抽出共用的核心几何或代数动作 | S1 · 几何法二面角：共同的第一步 |
| family | 同族汇总 | 4 | 同一策略族下多题与多个组块并置，搭一类题的整体工具箱 | F2 · 向量法四步骨架 |
| transfer | 迁移变式 | 3 | 在新情境里用学过组块解题，验证是否真会迁移 | T1 · 空间角三选一：直三棱柱 |
| **合计** | | **35** | solve 23 / link 2 / pick 3 / family 4 / transfer 3 | |

### 已核对数量

| 对象 | 数量 |
|------|------|
| 公开演示 FlashCard | **35**（solve 23 / link 2 / pick 3 / family 4 / transfer 3） |
| 第一章教材 KP 卡片 | **16** |
| Q20+Q11 精算 worked 卡 | **4** |
| 策略组块（词表） | **24**（全词表 70 条跨科条目） |

### `kp` 与 `kp_ids` 怎么对应？

- **流水线 JSON**（`02_Q20与Q11精算卡片_worked_cards.json`）：`kp` 与 `kp_ids` 同为教材 KP ID 字符串数组；另附 `kp_detail.{primary, related}` 便于人读对照。
- **演示构建器**（`flashcard_builder/cards/*.json`）：`kp` 为 `{ primary, related[] }` 对象，小节号为 `1.1.1–1.2.5` 字符串。
- 联结键：**KP ID** ↔ `01_教材知识点卡片_math_ch1_kp_cards.json` 中的 `kp_id`。

---

## 本地重编译演示 HTML

```bash
cd SmartNote_同行分享包/03_技能规范与复现源码/flashcard_builder
python3 -B build_preview.py --out ../../01_一眼看懂_离线演示与汇报/错题卡_空间向量公开演示版.html
```

需要本机已安装 **Python 3** 与 **Node.js**（`build_preview.py` 会用 `node --check` 校验内联脚本）。

---

## 隐私与交付检查（分享包内已执行）

对包内全部 `.md` / `.json` / `.tsv` / `.py` / `.html` 扫描，要求 **零命中**：

个人昵称缩写、具体学校名、本机绝对路径、未脱敏的内部教材仓库路径、私有自动化/笔记客户端目录名等（抽检脚本与审校摘要中的「隐私」章节一致）。

---

## License

- **MIT**：`03_技能规范与复现源码/` 代码、脚本与 HTML/CSS/JS 构建模板  
- **CC BY-NC-SA 4.0**：作者原创文档与阅读指南、KP 图谱/结构卡片、组块词表、原创 `pick / link / family / transfer` 策略与迁移卡、自绘 SVG 与分步解析  
- **第三方引用素材**：走查 JSON/Markdown 中引用的习题题干（含 Q20、Q11 案例）及 `flashcard_builder/assets/m-q*.jpg` 共 10 张题图（与 HTML 内嵌副本）**不归本仓库 MIT/CC 许可**；著作权属原权利人；仅限非商业研究/教学引用；权利人异议请提 GitHub Issue 或联系维护者，将及时删除或替换  

详见 [LICENSE](LICENSE)（含「第三方引用素材说明」）· 版权 **netrobin**（2026）。

---

*生成日期：2026-12-10 · SmartNote 数学第一章公开闭环演示（已脱敏分享副本）*
