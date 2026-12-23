# SmartNote 应用指南

> 仓库首页与 GitHub Pages 入口见根目录 **[README.md](README.md)**。

## 30 秒看懂方法论

SmartNote 把「错题」当作知识建构的入口，而不是题库标签：

1. **教材知识点（KP, Knowledge Point）与关联**：先把题挂到教科书节段（主 KP ＋ `前置 / 对比 / 包含` 关系边），术语以教材 `clean.md` 原文为准。
2. **策略组块与六科原生框架**：在 KP 锚定之后，从解题动作里抽取可对齐 `block词表_v1.tsv` 的组块（Strategy Hook），结合波利亚四步外壳与六科原生思考规约，生成 `pick`（方法判别）、`link`（跨题提炼）、`family`（同族汇总）、`transfer`（迁移变式）卡。
3. **五种错题卡 ＋ 概念图建构 ＋ 纯净学生前台**：`solve`（单题精讲）→ `pick`（方法判别）+ `link`（跨题提炼）+ `family`（同族汇总）→ `transfer`（迁移变式）在同一张知识骨架上训练；第 4 代全面落地「先想后看温和推导门控」「同类连稳 2 题自动收起提示」「帮同学找错」「单题首屏零剧透减负与前台零黑话」，并新增物理《电磁感应》四阶段自主建构概念图工作台。

链路：**错题证据 → 教材节点 → 策略组块 → 五种错题卡与概念图工作台 → 4 套可移植技能与可复现构建脚本**。

---

## 建议阅读顺序

| 你想… | 先打开 | 再看 |
|---|---|---|
| **3 分钟看懂为什么这样设计** | [02_原理说明/04_项目演进简版_两页纸.md](02_原理说明/04_项目演进简版_两页纸.md) | [02_原理说明/05_项目演进全记录_用学习科学推动技术进步.md](02_原理说明/05_项目演进全记录_用学习科学推动技术进步.md) |
| **5 分钟亲手对比第 3 代 vs 第 4 代** | [index.html](index.html)（或 [01_功能演示/错题卡_空间向量演示版.html](01_功能演示/错题卡_空间向量演示版.html)）与 [01_功能演示/历史对照/第3代_错题卡_空间向量_三栏初版.html](01_功能演示/历史对照/第3代_错题卡_空间向量_三栏初版.html) 并排打开 | [01_功能演示/概念图_物理电磁感应演示版.html](01_功能演示/概念图_物理电磁感应演示版.html) ＋ [01_功能演示/演示使用说明.md](01_功能演示/演示使用说明.md) |
| **15 分钟走完数学全链路** | [02_原理说明/02_全链路走查案例_Q20与Q11精算.md](02_原理说明/02_全链路走查案例_Q20与Q11精算.md) | [02_原理说明/01_教材知识点图谱_空间向量.md](02_原理说明/01_教材知识点图谱_空间向量.md) ＋ [02_原理说明/02_Q20与Q11精算卡片_worked_cards.json](02_原理说明/02_Q20与Q11精算卡片_worked_cards.json) |
| **看跨学科策略路径** | [02_原理说明/03_跨学科对照_化学18题策略路径案例分析.md](02_原理说明/03_跨学科对照_化学18题策略路径案例分析.md) | 对应分科规约 [03_技能源码/skills/smartnote-generator/references/disciplines/](03_技能源码/skills/smartnote-generator/references/disciplines/) |
| **技术人员复现与二次开发** | [03_技能源码/skills/](03_技能源码/skills/)（4 套可移植技能） | [03_技能源码/flashcard_builder/](03_技能源码/flashcard_builder/) ＋ 下文「本地重编译与验测」 |

---

## 目录与文件清单（已脱敏）

```text
SmartNote_同行分享包/
├── README.md / README_同行阅读指南.md
├── LICENSE
├── index.html                                           # GitHub Pages 入口（与 01 目录第 4 代数学演示同源）
├── 01_功能演示/
│   ├── 错题卡_空间向量演示版.html                         # 第 4 代数学 35 卡纯净学生版（~978 KB 单文件离线）
│   ├── 概念图_物理电磁感应演示版.html                     # 第 4 代物理选必 2 概念图建构工作台（~136 KB 单文件离线）
│   ├── 演示使用说明.md
│   └── 历史对照/
│       └── 第3代_错题卡_空间向量_三栏初版.html             # 第 3 代 ef3196e 三栏初版（推荐 Q1 / Q20(Ⅱ) 并排对照）
├── 02_原理说明/
│   ├── 01_教材知识点图谱_空间向量.md
│   ├── 01_教材知识点卡片_math_ch1_kp_cards.json           # 16 条 KP（§1.1.1–§1.2.5）
│   ├── 02_全链路走查案例_Q20与Q11精算.md
│   ├── 02_Q20与Q11精算卡片_worked_cards.json              # 4 张卡（2 solve + 1 link + 1 transfer）
│   ├── 03_跨学科对照_化学18题策略路径案例分析.md
│   ├── 04_项目演进简版_两页纸.md
│   └── 05_项目演进全记录_用学习科学推动技术进步.md
└── 03_技能源码/
    ├── block词表_v1.tsv                                  # 70 条跨科受控组块，数学演示实际用到 24 个
    ├── build_textbook_index.py                           # 示例：扫描教材纯文本生成轻量索引
    ├── audit_report_审校摘要.md                           # 独立审校 + v4 发布全自动验测记录
    ├── skills/                                           # 4 套完整可移植技能（无本机绝对路径）
    │   ├── smartnote-generator/
    │   │   ├── SKILL.md                                  # v9.2 主规约（五阶段流水线 + 11 禁用语门禁）
    │   │   └── references/
    │   │       ├── seven_stars_scaffolding.md            # 六科思考主链、五条硬边界与第四节画图触发协议
    │   │       ├── strategy_hook_spec.md                 # Strategy Hook 机读契约
    │   │       └── disciplines/                          # 物理/化学/生物/语文/英语 5 份原生方法论规约
    │   ├── study-html-builder/
    │   │   └── SKILL.md                                  # 常驻三栏 + 前台零黑话 + 首屏折叠防剧透规范
    │   ├── concept-diagram-builder/
    │   │   ├── SKILL.md                                  # v0.4 四阶段先节点后关系概念图工作台规范
    │   │   └── scripts/render_concept_diagram.py         # 零第三方依赖矢量画图与工作台渲染脚本
    │   └── print-pdf-typesetter/
    │       ├── SKILL.md                                  # A4 12pt 小四号家用打印排版规范
    │       └── scripts/md_to_print_pdf.py                # Pandoc MathML + Headless Chrome 转 PDF 脚本
    └── flashcard_builder/                                # 与第 4 代数学演示 HTML 字节同源
        ├── build_preview.py
        ├── preview_template.html
        ├── verify_v92_clean.mjs
        ├── block词表_v1.tsv
        ├── cards/                                        # cards_35_v92.json + _meta.json + _tutor_gauss_v92.json
        └── assets/                                       # 10 张原卷题图（构建时内联）
```

### 4 套可移植技能速览（`03_技能源码/skills/`）

| 技能目录 | 核心职责 | 独立依赖 |
|---|---|---|
| [`smartnote-generator`](03_技能源码/skills/smartnote-generator/SKILL.md) | 六科可核验错题精讲流水线（五项输入闸门、独立重算/双守恒、教材 KP 锚定、`Strategy Hook`、六科原生规约与画图触发协议） | 纯规范文档（零外部依赖） |
| [`study-html-builder`](03_技能源码/skills/study-html-builder/SKILL.md) | 常驻三栏单文件互动学习页制作规范（安静欢迎页、单题防剧透折叠、「理论藏后台、前台说人话」门禁） | 纯规范文档 |
| [`concept-diagram-builder`](03_技能源码/skills/concept-diagram-builder/SKILL.md) | 生成高清矢量知识结构图、带关系连词概念图、打印挖空图、三阶自测页与四阶段自主建构工作台 | 仅 Python 3 标准库（零第三方库、零 CDN） |
| [`print-pdf-typesetter`](03_技能源码/skills/print-pdf-typesetter/SKILL.md) | 将 Markdown 讲义与精解转为 A4 家用打印版 PDF（保底 `12pt`、1.2 倍行距、中文宋体＋英文 Times New Roman、首行缩进 `2em`） | Python 3 + `pandoc` + Headless Chrome |

---

### 五种错题卡说明（solve / pick / link / family / transfer）

认知递进一句话：**`solve`（单题精讲） → `pick`（方法判别）+ `link`（跨题提炼）+ `family`（同族汇总） → `transfer`（迁移变式）**。

| 问法名称 | 中文定位 | 本版张数 | 训练目标与特点 | 代表示例 |
|---|---|---|---|---|
| `solve` | 单题精讲 | 23 | 对着原题逐步拆解；完整原题、先想后看逐段揭晓、骨架图与易错判据 | Q20(Ⅱ) · 三棱柱中的二面角 |
| `pick` | 方法判别 | 3 | 动笔前先判断该用哪条公式或路线；正面是自拟判别问法 | P1 · 空间角三选一（判别题） |
| `link` | 跨题提炼 | 2 | 把两道表面不同的题并置，抽出共用的核心几何或代数动作 | S1 · 几何法二面角：共同的第一步 |
| `family` | 同族汇总 | 4 | 同一策略族下多题与多个组块并置，搭一类题的整体工具箱 | F2 · 向量法四步骨架 |
| `transfer` | 迁移变式 | 3 | 在新情境里用学过组块解题，验证是否真会迁移 | T1 · 空间角三选一：直三棱柱 |
| **合计** | | **35** | `solve` 23 / `pick` 3 / `link` 2 / `family` 4 / `transfer` 3 | |

### 已核对数量

| 对象 | 数量 |
|---|---|
| 第 4 代数学演示 FlashCard | **35**（`solve` 23 / `pick` 3 / `link` 2 / `family` 4 / `transfer` 3） |
| 右栏分步引导与已知条件闭环 | **96 步**引导 / **35 组**自我解释 / **91 / 91** 显性条件全消费 / **5 张**代表卡错解纠偏 |
| 第一章教材 KP 卡片 | **16** |
| Q20+Q11 精算 worked 卡 | **4** |
| 策略组块（词表） | **24**（全词表 70 条跨科条目） |
| 第 4 代物理概念图工作台 | **1 套完整章级工作台**（四阶段建构 ＋ 三阶挖空 ＋ 完整图缩放灯箱） |

### `kp` 与 `kp_ids` 怎么对应？

- **流水线 JSON**（[02_原理说明/02_Q20与Q11精算卡片_worked_cards.json](02_原理说明/02_Q20与Q11精算卡片_worked_cards.json)）：`kp` 与 `kp_ids` 同为教材 KP ID 字符串数组；另附 `kp_detail.{primary, related}` 便于人读对照。
- **演示构建器**（`03_技能源码/flashcard_builder/cards/cards_35_v92.json`）：`kp` 为 `{ primary, related[] }` 对象，小节号为 `1.1.1–1.2.5` 字符串。
- 联结键：**KP ID** ↔ [02_原理说明/01_教材知识点卡片_math_ch1_kp_cards.json](02_原理说明/01_教材知识点卡片_math_ch1_kp_cards.json) 中的 `kp_id`。

---

## 本地重编译与验测

```bash
cd 03_技能源码/flashcard_builder
python3 -B build_preview.py --out ../../01_功能演示/错题卡_空间向量演示版.html
node verify_v92_clean.mjs ../../01_功能演示/错题卡_空间向量演示版.html
```

需要本机已安装 **Python 3** 与 **Node.js**（`build_preview.py` 自动执行 91/91 条件全消费校验、11 禁用语与脱敏门禁，以及 `node --check` 语法校验；`verify_v92_clean.mjs` 自动在 Node VM 中验证全部 35 卡交互及前台零黑话）。

---

## 隐私与交付检查（分享包内已执行）

对仓库全部 `.md` / `.json` / `.tsv` / `.py` / `.mjs` / `.html` 文件执行自动化扫描，要求 **零命中**：

个人姓名或缩写、具体学校名、本机绝对路径、私有工作区或工具路径、API Key 前缀与第三方版权教辅文件。语言门禁放行正面配正向判据的「易错 / 易错点」，其余 11 个禁用语及负面说教词在所有学生向与说明文档中严格零命中（详见 [03_技能源码/audit_report_审校摘要.md](03_技能源码/audit_report_审校摘要.md)）。

---

## License

- **MIT**：`03_技能源码/` 代码、脚本、4 套技能源码与 HTML/CSS/JS 构建模板  
- **CC BY-NC-SA 4.0**：作者原创文档、演进记录与阅读指南、KP 图谱/结构卡片、组块词表、原创 `pick / link / family / transfer` 策略与迁移卡、高斯老师伴读数据、概念图结构与自绘 SVG/分步解析  
- **第三方引用素材**：走查 JSON/Markdown 中引用的习题题干（含 Q20、Q11 案例）及 `flashcard_builder/assets/m-q*.jpg` 共 10 张题图（与 HTML 内嵌副本）**不归本仓库 MIT/CC 许可**；著作权属原权利人；仅限非商业研究/教学引用；权利人异议请提 GitHub Issue 或联系维护者，将及时删除或替换  

详见 [LICENSE](LICENSE)（含「第三方引用素材说明」）· 版权 **netrobin**（2026）。

---

*更新日期：2026-12-23 · SmartNote 第 4 代（纯净学生版数学 35 卡 ＋ 物理概念图建构工作台 ＋ 4 套可移植技能 · 已脱敏分享副本）*
