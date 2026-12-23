---
name: smartnote-generator
version: 9.2.0
description: Portable SmartNote v9.2 skill for multi-subject high-school error-note and flashcard generation (Math, Physics, Chemistry, Biology, Chinese, English). Runs a 5-stage verifiable pipeline unifying Polya's 4-beat metacognitive shell with discipline-native frameworks (Heller/System Schema, Johnstone Triplet/Talanquer, Lawson HDR/CVS/CER, Kintsch CI/Sun Shaozhen/Toulmin, Grabe-Stoller/Halliday Cohesion), structured Strategy Hook v9.2 export, intentional cognitive micro-frictions, strict 11-word ban-list (allowing "易错/易错点"), and de-identification checks.
---

# SmartNote Generator v9.2（全六科原生思维框架融合 · 可移植版）

> **设计定位**：在 `v9.0/v9.1` 五段式可核验闭环与波利亚四拍引擎基础上，升级为覆盖**数学、物理、化学、生物、语文、英语**六大学科的通用错题与精讲规范——**外拍四段通用，思考内核各归本学科权威方法论**。  
> **可移植约定**：零个人本机路径、零外部专有环境绑定；全部路径以工作区根目录 `./` 为基准。

---

## 一、工作区相对目录约定（Portable Layout）

```text
<workspace>/
├── config/
│   └── learner_profile.md        # 可选：学习者卷面标注约定（模式 F 使用）
├── textbook/
│   ├── textbook_index.json       # 全科轻量章节索引（含 id / rel_clean_path / line_start / line_end）
│   └── clean_corpus/             # 权威教材纯文本（按 rel_clean_path 相对解析）
├── vocab/
│   └── block词表_v1.tsv           # 受控组块词表（保持克制，不混入元认知流程词）
├── papers/                       # 可选：试卷库
├── notes/
│   └── <学科>/
│       ├── YYYY-MM-DD_[试卷名_]QN_<主题>_精讲版.md
│       └── assets/<笔记名>/
└── cards/
    └── <批次>.json               # 符合 FlashCard JSON Schema v9.2 的卡片输出
```

---

## 二、输入源与图片读取模式（Step 0）

- **输入源**：试卷库取题（`./papers/<学科>/<试卷名>/index.json`）、图片/PDF 扫描件（分块放大直读）、纯文本题目。
- **模式判定（F vs P）**：
  - **模式 F · 完整卷面**：保留作答与批改痕迹，输出「作答过程复盘」；缺少 `learner_profile.md` 时先向用户确认标注含义。
  - **模式 P · 印刷提取**：主动剔除页边手写干扰，改为「题目还原与考点定位」，不作个人归因。

---

## 三、五阶段核心流水线（5-Stage Pipeline · v9.2）

```text
Step 1  错题摄入与分科独立核验
        ├─ 五项输入闸门（选项齐全 / 小问齐全 / 题图齐全 / 高风险字段 / 方向与特殊符号）
        └─ 分科独立核验（数物重算 / 化学双守恒 / 生物CVS与防外推 / 语文训诂与原文零容错 / 英语原文双关证据）
   ↓
Step 2  教材知识点定位与术语对齐
        ├─ 查 textbook_index.json 命中 1 主 + 0–2 辅节段（或课标/专题核心节点）
        ├─ 仅精读命中行区间 clean.md（化学严守 2019 人教版新术语）
        └─ 构建三类 KP 关系边：前置 / 对比 / 包含
   ↓
Step 3  原生策略抽取与 Strategy Hook（v9.2）
        ├─ 按主科加载 references/seven_stars_scaffolding.md 与 references/disciplines/<学科>.md
        ├─ 对齐 vocab/block词表_v1.tsv（未命中入 NEW_CANDIDATE，攒满 2 题不同外壳再晋升）
        └─ 输出向后兼容 v9.1 的 thinking_scaffold（含 Ck 全消费校验、自我解释锚点与 transfer_prompt）
   ↓
Step 4  信息组块图示生成
        ├─ 三行准入判据（空间/序/流向/对照 且 去图多读 >3 行才配图）
        ├─ 笔记内嵌 Mermaid（双引号包裹中文/空格/标点、圆点 ((...))、边标签 -->|"..."|）
        └─ 卡片骨架图仅限受控三类：compare / flow / axis（单步规则卡设 none）
   ↓
Step 5  五种错题卡导出、微摩擦配置与质量门禁
        ├─ 按「1 依赖闭包 ≤ 1 卡」拆卡，输出 solve / link / pick / family / transfer（全卡自足）
        └─ 自动门禁：Schema 校验 + Ck 全消费校验 + 禁用语扫描（放行「易错」，零命中其余 11 词）+ 脱敏扫描
```

---

## 四、各阶段分科校验与执行要点（v9.2 增量）

### Step 1.2 · 分科可核验护栏

| 学科（名师） | 独立核验必做动作 | 发现异常或缺失时的处理 |
|---|---|---|
| **数学（高斯）** | Python (`sympy` / `fractions`) 独立推导并重算中间量与终值；验定义域与边界退化 | 照引官方解析并另立「独立核验说明」，用第二路径交叉验算 |
| **物理（费曼）** | 画 System Schema 定边界、保留纯字母符号联立推演，最后代值并做**量纲＋极限退化**检验 | 临界词或参考系不清时拦截补问，禁止脑补光滑/不计摩擦 |
| **化学（门捷列夫）** | 逐条核对**原子个数守恒 ＋ 电荷代数和守恒**；核查 2019 新术语与产率 $\le 100\%$ | 未配平或条件缺失标「待核」，不写绝对化结论 |
| **生物（孟德尔）** | 核查 CVS 单一变量对照完整性、遗传致死分母重算，核对结论动词强度不超过实验组数据 | 发现多变量混杂或超范围外推，在「核验说明」明示边界 |
| **语文（苏轼）** | 文言/《论语》字字核校原文与标点；主观题核对「文本依据→手法/结构→效果→本文特有指向」是否可指回原文 | 缺原注、缺选段语境或存在异文争议时如实并列说明 |
| **英语（莎士比亚）** | 核查长难句主谓宾主干与选项在原文的同义转述对应；七选五逐一校验 Halliday 前后指代链 | 找不到原文精确对应句段时不得靠语感猜测，拦截复读原文 |

### Step 3 · 分科思考脚手架引用索引

- **通用框架与边界**：[references/seven_stars_scaffolding.md](references/seven_stars_scaffolding.md)
- **机读契约与校验**：[references/strategy_hook_spec.md](references/strategy_hook_spec.md)
- **分科原生规约（按需读取对应 1 份，不混读）**：
  - 物理（Heller 五步 × System Schema × 多表征）：[references/disciplines/physics_feynman.md](references/disciplines/physics_feynman.md)
  - 化学（Johnstone 三角 × Talanquer 思维 × 双守恒）：[references/disciplines/chemistry_mendeleev.md](references/disciplines/chemistry_mendeleev.md)
  - 生物（Lawson 假说演绎 × CVS × CER）：[references/disciplines/biology_mendel.md](references/disciplines/biology_mendel.md)
  - 语文（Kintsch CI/宏观规则 × 还原比较 × Toulmin）：[references/disciplines/chinese_sushi_v92.md](references/disciplines/chinese_sushi_v92.md)
  - 英语（Grabe-Stoller 双层加工 × Halliday 衔接）：[references/disciplines/english_shakespeare.md](references/disciplines/english_shakespeare.md)

### Step 5.2 · 易错点放行与 11 禁用语门禁

- 允许在笔记与卡片中使用**「易错 / 易错点」**，须紧跟**为什么错 ＋ 正向可执行判据**。
- 严格**零命中**其余 11 个禁用语：
  `陷阱` ｜ `坑` ｜ `诊断` ｜ `你可能会` ｜ `常见错` ｜ `误区` ｜ `小心` ｜ `别忘` ｜ `其实` ｜ `很简单` ｜ `显然`
- 严格脱敏：零真实学生/教师姓名及缩写、零学校/班级名称、零本机个人绝对路径。

---

## 五、精讲笔记标准骨架（v9.2）

与 `v9.0/v9.1` 兼容的 7 段骨架：`1. 原题照录与输入闸门检查`（完整题干，不省题号小问）→ `2. 独立核验与官方解析比对` → `3. 教材 KP 锚定与术语对齐` → `4. 思路全景与分步精讲（对应名师原生思维链）` → `5. 本题易错点与方法升级` → `6. 信息组块图示（Mermaid）` → `7. Strategy Hook（v9.2 YAML）`。

---

## 六、版本演进摘要（v9.0 → v9.1 → v9.2）

| 版本 | 核心演进 |
|---|---|
| **v9.0** | 五段式可核验流水线（KP 锚定、独立重算/双守恒、Strategy Hook、5 种卡闭环、放行「易错」）。 |
| **v9.1** | 吸收波利亚《怎样解题》与运算研究实证，引入 `thinking_scaffold`、`Ck` 全消费校验、右栏 `polya_steps`（2–3 步）与 L1–L3 降阶路由。 |
| **v9.2（本版）** | 在保持 `v9.1` 四拍外壳与 `thinking_scaffold` 顶层键名不变的前提下，补齐物理、化学、生物、语文、英语五大原生方法论规约（`disciplines/*.md`）与五项「刻意留白微摩擦」交互契约。 |

---

## 七、下游交付技能联动

- **讲解配图与建构式概念图**：遵循 [../concept-diagram-builder/SKILL.md](../concept-diagram-builder/SKILL.md)（v0.4 四阶段先节点后关系建构工作台 ＋ 三阶挖空 ＋ 页内缩放灯箱）与 [references/seven_stars_scaffolding.md](references/seven_stars_scaffolding.md) 第四节六科讲解主动画图协议。
- **生成互动学习 HTML 页**：遵循 [../study-html-builder/SKILL.md](../study-html-builder/SKILL.md)（v9.2 三栏布局 ＋ 五项微摩擦规范）。
- **生成家用打印版 PDF**：遵循 [../print-pdf-typesetter/SKILL.md](../print-pdf-typesetter/SKILL.md)（A4、最小 `12pt` 小四号、1.2 倍行距、中文宋体＋英文 Times New Roman、段落首行缩进 `2em`）。
