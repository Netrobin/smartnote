# Strategy Hook 规范与卡片映射契约（v9.1）

> 本文档是 `smartnote-generator` v9.1 Step 3 与 Step 5 的机器可读接口规范，用于约束「教材知识点（KP）→ 受控策略组块（block）→ 波利亚四阶思考契约 → FlashCard JSON」的结构化转换，防止跳过知识体系直接从题面提炼口诀。

---

## 一、设计原则

1. **KP 先行**：每个 `Strategy Hook` 必须先锚定权威教材 `textbook_index.json` 节点及 KP 关系边，再绑定策略组块。
2. **受控词表优先**：`block_match` 必须先检索 `vocab/block词表_v1.tsv`（受控 70 词）；未命中时才进入 `NEW_CANDIDATE` 候选池。
3. **正向动作化**：所有触发条件、行动链与边界条件必须写成可观察信号与正向动作；允许明确指出「易错 / 易错点」（须附可操作判据），严格禁用其余 11 个禁用语。
4. **M5 迁移闭环**：每道母题必须产出至少一条 `transfer_prompt`，为「同结构、换载体」的 `transfer` 迁移卡提供直接种子。

---

## 二、Strategy Hook YAML Schema

每篇精讲笔记末尾必须附加如下 YAML 块（若一道解答题包含多个并列独立子结构，如 Q20 的（Ⅰ）（Ⅱ）（Ⅲ），应以 `strategy_hooks:` 列表形式逐结构列出）：

```yaml
strategy_hook:
  # 1. 教材锚点（必填）：来自 textbook_index.json / KP 图谱，1 个主节点 + 0–2 个辅节点
  textbook_nodes:
    primary: "M-X1-1.2.4-K01"           # 主 KP ID（格式：<学科首字母>-<册次>-<节号>-K<序号> 或节号）
    secondary:                          # 0–2 个辅节点
      - "M-X1-1.1.3-K03"
      - "M-X1-1.2.2-K01"

  # 2. KP 关系边（必填）：显式声明 前置 / 对比 / 包含 三类知识网络边
  kp_relations:
    - type: "前置"                      # 枚举：前置 | 对比 | 包含
      from: "M-X1-1.2.2-K01"
      to: "M-X1-1.2.4-K01"
      note: "先求出两个平面的法向量，才能计算法向量夹角"
    - type: "对比"
      from: "M-X1-1.2.4-K01"
      to: "M-X1-1.2.3-K01"
      note: "二面角用 cos 且须判锐钝；线面角用 sin 且结果唯一非负"

  # 3. 组块词表匹配（必填）：严格匹配 vocab/block词表_v1.tsv 第 1 列；未命中填 "NEW_CANDIDATE"
  block_match: "向量法求二面角（判锐钝）"

  # 4. 组块层级（必填）：枚举 "结构"（有槽位可迁移） | "规则"（无槽单步结论）
  block_level: "结构"

  # 5. 候选名称（条件必填）：仅当 block_match == "NEW_CANDIDATE" 时填写；否则留空 ""
  #    写法约束：带动词、含可替换槽位的一句话（<= 16 字）
  candidate_name: ""

  # 6. 可观察触发信号（必填，2–3 条）：题干或图形中可直接看到的客观特征
  when_triggers:
    - "求两个相交平面所成的二面角（或余弦值/正弦值）"
    - "几何体含三条两两垂直的棱或线面垂直条件，便于建立空间直角坐标系"

  # 7. 最小行动链（必填，3–5 步）：动词开头、顺序不可逆的最小执行步骤
  action_chain:
    - "1. 证明三条棱两两垂直，选交点作原点建立空间直角坐标系"
    - "2. 写出关键点坐标，分别求两个平面的法向量（坐标全为 0 的平面直接取坐标轴方向）"
    - "3. 计算两法向量夹角余弦值 cos⟨n₁, n₂⟩ = (n₁·n₂) / (|n₁||n₂|)"
    - "4. 结合图形判断所求二面角为锐角还是钝角，确定最终余弦值符号"

  # 8. 边界条件与易错点（必填）：说明本策略成立的边界、易错分岔与应对动作（允许提“易错”，禁用其余 11 禁用语）
  boundary_condition: "法向量夹角可能等于二面角或其补角；若题目问“平面 α 与平面 β 所成角（夹角）”则范围约定为 [0°, 90°]，余弦取非负值；若问指定二面角 A-l-B 则须结合图形判定锐钝以定符号。"

  # 9. 骨架图草稿（必填）：遵循三行准入判据；kind 仅限 compare | flow | axis | none
  fig_draft:
    kind: "compare"                     # compare | flow | axis | none
    title: "两个平面的法向量：捷径与通法"
    a:
      label: "平面落在坐标平面内"
      items:
        - "三点同一坐标全为 0（如 x = 0）"
        - "直接取对应坐标轴单位向量 (1, 0, 0)"
    b:
      label: "一般斜平面"
      items:
        - "找平面内两个不共线向量"
        - "解两个点积为 0 的方程并取最简整数解"
    note: "先查是否共坐标平面再列方程，减少计算步骤。"

  # 10. 迁移变式种子（必填）：为 M5 transfer 迁移卡提供「同结构、换外壳」题目构想
  transfer_prompt: "【变式构想】改用四棱锥（PA ⊥ 直角梯形底面），要求计算一个钝角二面角的余弦值，并求顶点到斜截面的距离，检验「判锐钝定符号」与「点面距不写平面方程」的联合迁移。"

  # 11. 波利亚×七星四阶思考脚手架（v9.1 扩展，向后兼容旧版 entry_focus/stuck_fallback）
  thinking_scaffold:
    schema_version: "9.1"
    discipline_role: "数学老师-高斯老师（逻辑基石）"
    polya_s1_understand:
      target: "二面角 B-MC-A1 的余弦值"
      given_conditions:
        - { id: "C1", text: "正三棱柱侧棱垂直底面且底面为正三角形" }
        - { id: "C2", text: "M 为 AC 中点及各棱长数值" }
      implicit_conditions: ["正三角形底边中线 BM ⊥ AC", "指定二面角范围 [0, π] 须判锐钝"]
      visual_keypoints: ["原点 M 处三条两两垂直棱", "半平面 A1CM 落在坐标面 x=0"]
    polya_s2_plan:
      backward_anchor: "盯住目标 cos⟨n1, n2⟩：先求两半平面法向量 n1、n2；先定三轴直角坐标系"
      auxiliary_element: { item: "以 M 为原点建空间直角坐标系", why: "把空间角转化为坐标点积，避开几何找垂面" }
      related_problem: "先看底面正三角形 BM ⊥ AC，再补侧棱垂直构成三垂棱"
      condition_coverage: ["C1 → Step 1（建系三垂直）", "C2 → Step 2（标点坐标与法向量）"]
      alt_routes: ["几何法：过顶点向棱作垂线构造二面角平面角"]
    polya_s3_carry_out:
      step_checks:
        - { step: 2, basis: "n·AB=0 且 n·AC=0（平面内两不共线向量）", compression_tip: "坐标平面 x=0 直接取 (1,0,0) 免列方程" }
    polya_s4_look_back:
      self_check: "10秒自检：① 取点回代验点积为0；② 对照图形目测二面角锐钝定余弦正负"
      alt_method: "射影面积法（cosθ = S_射影 / S_原面）可作独立交叉验算"
      transfer_recipe: { invariant_core: "向量法求二面角（判锐钝）", operator: "换载体", seed: "改为 PA⊥直角梯形四棱锥并刻意构造钝角二面角" }
    scoring_anchor: "建系垂直证明、法向量方程、结合图形判锐钝定符号"
```

---

## 三、字段校验规则（Machine Validation Rules）

| 字段 | 类型 | 校验规则 |
|---|---|---|
| `textbook_nodes.primary` | `string` | 非空，且能在 `textbook_index.json` 或学科 KP 图谱中解析 |
| `textbook_nodes.secondary` | `string[]` | 长度 `0..2`，不与 `primary` 重复 |
| `kp_relations` | `object[]` | 至少 1 条；每条 `type ∈ {"前置", "对比", "包含"}`，`from`、`to`、`note` 均非空 |
| `block_match` | `string` | 必须等于 `block词表_v1.tsv` 现存条目之一，或精确等于 `"NEW_CANDIDATE"` |
| `block_level` | `string` | 严格枚举 `"结构"` 或 `"规则"`；命中已有词表时须与词表第 2 列一致 |
| `candidate_name` | `string` | 当 `block_match == "NEW_CANDIDATE"` 时必填且长度 4–20 字；否则必须为 `""` |
| `when_triggers` | `string[]` | 长度 `2..3`，每条为题干/图形可观察事实 |
| `action_chain` | `string[]` | 长度 `3..5`，每步以编号 + 动词开头 |
| `boundary_condition` | `string` | 非空，写清边界与应对动作（允许含「易错」），**零命中其余 11 禁用语** |
| `fig_draft.kind` | `string` | 严格枚举 `"compare" | "flow" | "axis" | "none"`；非 `none` 时必须具备对应图型必填字段 |
| `transfer_prompt` | `string` | 非空，需明确「改变的表层载体/条件」与「保留的深层结构」 |
| `thinking_scaffold` | `object`（可选，v9.1 推荐） | 若存在，须对齐 `seven_stars_scaffolding.md`；v9.1 版含 `polya_s1_understand`（`target`/`given_conditions` `[Ck]`/`implicit_conditions`/`visual_keypoints`）、`polya_s2_plan`（`backward_anchor`/`auxiliary_element`/`related_problem`/`condition_coverage`/`alt_routes`）、`polya_s3_carry_out`、`polya_s4_look_back`（`self_check`/`alt_method`/`transfer_recipe`）与 `scoring_anchor`；**强校检：`given_conditions` 中每条 `Ck` 均须在 `condition_coverage` 消费** |

> **向后兼容说明**：v9.0 将早期草案中的 `boundary_or_trap` 正式定名为 `boundary_condition`，以彻底消除 `trap`（陷阱）带来的负面暗示语义。

---

## 四、词表匹配与候选晋升机制

### 4.1 匹配流程

1. 读取 `vocab/block词表_v1.tsv`，跳过 `#` 注释行，加载全部受控 `block` 名及其 `类型`（`结构`/`规则`）、`级`（`强`/`弱`/`规则`）。
2. 根据本题的**最小行动链核心动作**（而非表层题干载体，如“三棱柱”“刍甍”）检索词表：
   - 动作槽位一致 → 精确复用已有 `block` 名；
   - 属同一大类但公式/动作存在本质分岔（例如「向量法求二面角（判锐钝）」与「向量法求线面角（用 sin）」）→ 严禁合并，按分岔条目分别匹配；
   - 词表中无对应动作结构 → `block_match: "NEW_CANDIDATE"`，填写 `candidate_name`。

### 4.2 候选晋升纪律（Anti-Fragmentation Rule）

- 单题触发的 `NEW_CANDIDATE` 暂存于候选池，**不得直接写入** `block词表_v1.tsv`。
- 当同一深层结构累计出现 **≥2 道表层外壳不同的错题** 时：
  1. 人工或审核脚本合并命名，正式写入 `block词表_v1.tsv`（初始级别：`强`，`类型` 按是否有槽位定为 `结构` 或 `规则`）；
  2. 同步将两道母题的 `block` 字段更新为正式名称；
  3. 自动触发生成 1 张 `mode: "link"` 策略卡（将两道母题完整题源档案并置，提炼共同第一步或分岔判据）。
- **L1 禁令**：跨学科大观念（如“守恒与转化”）属于 L1 标签，禁止用于挂载 `link` 卡，避免策略卡退化为泛泛标签记忆。

---

## 五、Strategy Hook → FlashCard JSON 字段映射

| Strategy Hook 来源 | FlashCard JSON 目标字段 | 转换规则 |
|---|---|---|
| `textbook_nodes.primary` + `secondary` | `kp` (`string[]`) | 去重有序数组，供按教材章节筛选与知识图谱回链 |
| `block_match`（多 Hook 时合并去重） | `block` (`string[]`) | 非空字符串数组；若为 `NEW_CANDIDATE` 则暂写入 `["候补:" + candidate_name]` |
| `action_chain` + 精讲步骤 + 验算 | `back.segs` (`[{h, t}]`) | 每步转为一段 `{h: 标题, t: 正文}`，保留关键推导与交叉验算 |
| `fig_draft`（`kind != "none"`） | `back.fig` | `compare` 映射为 `{kind, t, a:{t,l}, b:{t,l}, note}`；`flow` 映射为 `{kind, t, steps, note}`；`axis` 映射为 `{kind, t, points, note}` |
| `when_triggers` + `boundary_condition` | `link` / `pick` 策略卡 `back.segs` | 用于构建跨题对照卡的“何时选路”与“边界判据”段落 |
| `transfer_prompt` | `transfer` 迁移卡（`mode: "transfer"`） | 展开为完整变式题干 + 同构映射说明 + 独立验算步骤 |
| `thinking_scaffold` | 三栏右侧伴读与微阶梯（`polya_steps`） | 按学科映射波利亚×七星思考链，生成右栏裁剪步数（2–3 步）引导问、自我解释微确认、L1–L3 卡壳降阶素材与「10 秒换法自检」 |

---

## 六、11 禁用语自动扫描规则（放行「易错」）

```python
BANNED_WORDS = [
    "陷阱", "坑", "诊断", "你可能会", "常见错",
    "误区", "小心", "别忘", "其实", "很简单", "显然",
]
```

- 对导出 JSON 的全部字符串字段（`title`、`front`、`back.segs[*].h`、`back.segs[*].t`、`back.fig` 全部文本）递归扫描。
- 任一字段命中任一禁用词 → 质检失败，禁止导出，必须改写为正向动作句或显式数学依据后重跑。
