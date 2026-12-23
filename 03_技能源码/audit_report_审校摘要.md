# Independent Cross-Review & Coherence Audit (`04_review`)

**Auditor:** Worker 4 (Independent Reviewer & Privacy/Math Auditor)  
**Scope:** `_public_release_preview/01_textbook_kp/`, `02_smartnote_v9/`, `03_flashcard_demo/`  
**Date:** 2026-12-10

## Overall Verdict

**READY FOR PEER SHARE (bundle sanitized)**

The three-pillar loop is mathematically sound, block-aligned, and the offline demo HTML is delivery-ready. Remaining issues are **schema/coherence gaps between pillar 2 and pillar 3**, and **internal monorepo path strings** in pillar 1/2 artifacts (outside the mandatory privacy grep list, but visible in a public bundle).

---

## Summary Checklist

| Dimension | Checks run | Result | Key counts |
|-----------|------------|--------|------------|
| **1. Cross-pillar coherence** | KP section alignment; block ⊆ 词表; HTML UI features; 02↔03 schema compare | **WARN** | 35 demo cards; 0 KP section mismatches; 0 invalid blocks; 5/5 modes present |
| **2. Mathematical correctness** | Python recompute Q20(I–III), Q11, T1/T2/T3, worked transfer | **PASS** | 7/7 spot checks match card claims |
| **3. Privacy / de-identification** | Mandatory pattern scan (all `01_*`–`03_*`, excl. `.jpg`) | **PASS** | 0 hits on required patterns |
| **3b. Path exposure (extended)** | 内部教材树路径字符串 | **FIXED in share bundle** | 分享包内已改为 `教材文本/…` |
| **4. Banned tutor words** | 11-word scan (allowing「易错/易错点」paired with criteria; excl. ban-list spec docs) | **PASS** | 0 hits in card/demo content |
| **5. UI / asset integrity** | `img` ↔ `assets/`; base64 in built HTML; external deps | **PASS** | 27 refs / 10 files; 27 `data:image/jpeg`; 0 external `<script src>` / `<link href>` |

---

## Mandatory Audit Evidence

### 1. Cross-Pillar Coherence

**KP alignment (`03_flashcard_demo/cards/*.json` ↔ `01_textbook_kp/math_ch1_kp_cards.json`)**

- All 35 cards carry `kp.primary.section` in `{1.1.1, 1.1.2, 1.1.3, 1.2.1, 1.2.2, 1.2.3, 1.2.4, 1.2.5}` — full coverage of the declared `1.1.1–1.2.5` range.
- Programmatic scan: **0** cards with invalid or missing section IDs.
- `related` edges use types `前置` / `对比` / `包含` only; **47** distinct `(type, title)` pairs; **no** identical `related` signature repeated ≥3 times (template repetition threshold not triggered).
- Most frequent edge: `前置 · 平面的法向量（1.2.2）` (10 cards) — expected for distance/angle cluster, not empty boilerplate.

**Block alignment (`block词表_v1.tsv`)**

- Flashcard demo: **0** unknown blocks across 35 cards.
- `02_smartnote_v9/worked_cards_q20_q11.json`: **0** unknown blocks across 4 cards.

**Preview UI (`preview_template.html` / `错题卡_空间向量演示版.html`)**

- **KP + relation badges:** `kprow()` renders mode pill, `kp.primary` (`section` + title), `related` edges (`前置/对比/包含`), and `c.block` tags (`preview_template.html` ~L381–394).
- **Block filtering:** `#blockflt` select + `FLT` filter in card visibility (~L567–598, ~L808–811).
- **Five modes:** pills for `solve`, `link`, `pick`, `family`, `transfer`; counts after `build_preview.py`: 23 / 2 / 3 / 4 / 3 = 35 total.

**`02_smartnote_v9/worked_cards_q20_q11.json` vs `03_flashcard_demo`**

| Aspect | Demo (03) | Worked (02) | Severity |
|--------|-----------|-------------|----------|
| Top-level shape | `{subject, batch, cards[]}` per file | Bare JSON array | WARN |
| `kp` field | Object `{primary, related}` with section strings | String array of `kp_id` (incl. `M-B4-*` cross-book IDs) | WARN |
| Q20 packaging | Three `solve` cards (Ⅰ/Ⅱ/Ⅲ) | One combined `M-Q20-SOLVE` | INFO (intentional split) |
| Extra cards | — | `link` + `transfer` showcase for v9 pipeline | INFO |
| Figures | `assets/*.jpg` | Inline SVG in `front` | INFO |
| Cross-check depth | Q20(Ⅲ) single path to `1/3` | Dual projection + volume check | INFO |

Blocks and numeric answers for Q20/Q11 align between pillars; **kp encoding is not isomorphic** — coordinator should document or normalize before claiming a single schema.

### 2. Mathematical Correctness (Python verification)

| Item | Claim in artifacts | Independent result | Status |
|------|-------------------|-------------------|--------|
| Q20(Ⅱ) | cos dihedral = **2/3** | `cos⟨(1,0,0),(2,2,1)⟩ = 2/3` | PASS |
| Q20(Ⅲ) | distance = **1/3** | `\|A₁B·n\|/\|n\| = 1/3` | PASS |
| Q11 | cos = **√3/3** | `OG/AG = 1/√3` | PASS |
| T1 (03) line-line | **√3/3** | `≈ 0.5774` | PASS |
| T1 line-plane | **√3/3** | `≈ 0.5774` | PASS |
| T1 dihedral | **1/2** | `cos⟨n₁,n₂⟩ = 0.5` | PASS |
| T2 (03) | **−√2/2** (obtuse) | `−0.7071…` | PASS |
| T3 (03) | **√2/2** | `≈ 0.7071` | PASS |
| Worked `M-TRANSFER-PYRAMID-VEC` | **−2/3**, dist **4/3** | `cos_raw = 2/3` (sign from geometry); `d = 4/3` | PASS |

**Official-answer typo leak (Q20(Ⅲ)):** `03_flashcard_demo/cards/01_solve.json` card `数学 Q20(Ⅲ) · 点到平面的距离` states **1/3** throughout (`back.segs[2]`, flow step 5). No erroneous **2/3** or other swapped official values found in demo cards.

### 3. Privacy, De-identification & Path Leak Scan

**Mandatory privacy patterns**（见 `README_同行阅读指南.md` 清单）: **0 matches** in shipped share-folder copies (2026-12-10 re-scan).

**Offline HTML (`错题卡_空间向量演示版.html`)**

- `<script src=` / `<link href=` external URLs: **none**
- Only `http://` occurrence: SVG namespace inside **inline** `data:image/svg+xml` dropdown chevron (not a network fetch).
- `build_preview.py` run succeeds: 35 cards, 10 images inlined, `node --check` passed.

**Extended path exposure (not in mandatory list; recommend fix for public bundle)**

| File | Issue |
|------|--------|
| `01_textbook_kp/textbook_index.json` | Many `rel_clean_path` / `rel_structure_path` → `教材文本/...` |
| `build_textbook_index.py`（分享包副本） | 已改为 `TEXTBOOK_ROOT = SHARE_ROOT / "教材文本"` |
| `02_全链路走查案例_Q20与Q11精算.md` | KP 表已改为 `教材文本/…/clean.md` 逻辑路径 |

演示构建器输出表面从未携带内部 monorepo 路径字符串。

### 4. Banned Tutor Words

Scan of JSON/MD/HTML in all three pillars, **excluding** `02_smartnote_v9/SKILL.md` and `02_smartnote_v9/references/strategy_hook_spec.md` (which document the ban list itself): **0** occurrences of the 11 banned words (2026-12 修订口径：放行「易错 / 易错点」并配正向动作判据，其余 11 禁用语继续严格拦截):

`陷阱`, `坑`, `诊断`, `你可能会`, `常见错`, `误区`, `小心`, `别忘`, `其实`, `很简单`, `显然`

(`build_preview.py` also enforces the same 11-word list + negative preaching & de-identification checks at build time.)

### 5. UI / Asset Integrity

| Check | Result |
|-------|--------|
| `cards/*.json` `img src="assets/..."` | 27 references, **10** unique files, all present under `assets/` |
| Built HTML | **0** remaining `assets/` paths in `DATA`; **27** `data:image/jpeg;base64,` payloads |
| Asset set | `m-q3`, `m-q7`, `m-q8`, `m-q10`, `m-q11`, `m-q12`, `m-q18`, `m-q20`, `m-q21` (×2) — **10** files |

---

## Findings List (actionable)

| ID | Sev | Location | Finding | Suggested fix |
|----|-----|----------|---------|---------------|
| F-01 | WARN | `02_smartnote_v9/worked_cards_q20_q11.json` | `kp` is `string[]` of IDs; demo uses `{primary, related}` objects | Add a short schema note in `02_smartnote_v9/SKILL.md` or emit a parallel `kp` object for export parity |
| F-02 | WARN | `01_textbook_kp/textbook_index.json`, `worked_example_Q20_Q11.md`, `build_textbook_index.py` | Repo-internal `教材文本/...` paths | Strip or redact to logical IDs only in **public** drop; keep full paths in private/dev copy |
| F-03 | INFO | `03_flashcard_demo/cards/01_solve.json` Q20(Ⅲ) vs `worked_cards` Q20(Ⅲ) | Demo omits secondary distance checks present in worked example | Optional: add one-line cross-check in demo back matter |
| F-04 | INFO | `math_ch1_kp_cards.json` relations vs flashcard `kp.related` | Textbook graph uses `kp_id` targets; cards use human titles — both valid, not auto-linked | Future: optional `kp_id` on demo cards for machine join |

No **FAIL**-severity defects identified.

---

## Strengths (highlights)

1. **Closed loop:** Textbook KP cards → block词表 → flashcard `block` + `kp` → single-file HTML with filters demonstrates the intended pedagogy pipeline end-to-end.
2. **Math discipline:** Q20(Ⅲ) correctly retains **1/3** after independent verification; transfer cards (T1–T3) and worked migration card match recomputation.
3. **Build gate:** `build_preview.py` validates blocks, bans, leaks, inlines assets, and runs `node --check` — strong release engineering for pillar 3.
4. **Relation quality:** Flashcard `前置/对比/包含` labels are section-specific (47 unique pairs), supporting navigation rather than filler.
5. **Offline-first demo:** No CDN dependencies; images fully inlined (~0.53 MB single file).

---

## Verification commands (reproducible)

```bash
# Rebuild demo HTML (inside this share folder)
cd SmartNote_同行分享包/03_技能源码/flashcard_builder
python3 build_preview.py --out ../../01_功能演示/错题卡_空间向量演示版.html
```

Independent math checks were run via Python 3 + NumPy in the audit session (results in table §2).

---

*End of audit report.*

---

## Bundle follow-up (`SmartNote_同行分享包`)

| ID | Status in share folder |
|----|------------------------|
| F-01 | Addressed: `02_Q20与Q11精算卡片_worked_cards.json` adds `kp_ids` + `kp_detail`; `smartnote_v9_SKILL.md` §5.1.1 documents both shapes |
| F-02 | Addressed: internal textbook tree paths redacted to `教材文本/<学科>/<书名>/clean.md` in copied MD/PY; full index not shipped |
| F-03 | INFO unchanged (demo vs worked depth) |
| F-04 | INFO unchanged |

---

## v4 Clean Student-UI & 4-Skill Release Verification (2026-12-23)

### Scope of v4 Upgrade
1. **Live Demos (`index.html` & `01_功能演示/`)**：
   - 保留第 3 代 `ef3196e` 三栏初版原貌于 `01_功能演示/历史对照/第3代_错题卡_空间向量_三栏初版.html`；
   - 升级根目录 `index.html` 与 `01_功能演示/错题卡_空间向量演示版.html` 为第 4 代纯净学生版（35 张卡、字节一致、91/91 条件全消费、先想后看温和门控、同类连稳 2 题自动撤提示、5 张代表卡纠错微组件、单题首屏默认折叠审题卡零剧透）；
   - 新增第 4 代物理选必 2 第二章概念图建构工作台 `01_功能演示/概念图_物理电磁感应演示版.html`（四阶段自主建构 ＋ 三阶挖空自测 ＋ 完整参照图与无损缩放灯箱）。
2. **Evolution Docs (`02_原理说明/`)**：
   - 保留原有 5 份数学与化学原理文件不动；新增已脱敏的 `04_项目演进简版_两页纸.md` 与 `05_项目演进全记录_用学习科学推动技术进步.md`。
3. **4 Portable Skills & Clean Builder (`03_技能源码/`)**：
   - 归并为 4 套零本机路径可移植技能 `03_技能源码/skills/`：`smartnote-generator`（v9.2 主规约 ＋ 5 份分科原生方法论 ＋ `seven_stars_scaffolding.md` 含第四节六科画图触发协议 ＋ `strategy_hook_spec.md`）、`study-html-builder`、`concept-diagram-builder`（v0.4 零第三方依赖画图脚本）与 `print-pdf-typesetter`（A4 打印脚本）；移除顶层旧版重复文件 `smartnote_v9_SKILL.md` 与 `strategy_hook_spec.md`；
   - `03_技能源码/flashcard_builder/` 同步第 4 代构建器与 `verify_v92_clean.mjs`，脚本路径全部改为基于 `Path(__file__).resolve().parent` 的相对路径，开箱可直接重编译并与 `index.html` 字节一致。

### Automated Release Gate Results (2026-12-23)

| Verification Gate | Method | Result |
|---|---|---|
| **Copyright & Forbidden Files** | 扫描全仓 0 `.pdf`/`.pptx`、0 教材/第三方教辅或内部投稿文件与关键字 | **PASS** |
| **Privacy & Local Paths** | 全仓文本/JSON/代码/HTML（剥离 base64 图片负载）扫描本机绝对路径、私有目录名、个人标识、校名与 Key 前缀 | **PASS (0 unintended hits)** |
| **11 Banned Words & Terminology** | 扫描用户向文档与演示 HTML：11 禁用语 0 命中（放行配正向判据的「易错 / 易错点」），术语红线词 0 命中；仅技能规约与校验脚本的禁词表定义保留规则条目 | **PASS** |
| **Python Compilation** | `python3 -W error -m py_compile` 检查 `03_技能源码/` 全部 `.py` 文件 | **PASS (all exit 0)** |
| **HTML `<script>` & Parity** | `node --check` 校验 4 个 HTML 内嵌脚本；`cmp` 校验 `index.html` 与 `01_功能演示/错题卡_空间向量演示版.html` 及 `build_preview.py` 重编译产物完全一致 | **PASS (byte-identical)** |
| **Node VM Interactive & Zero-Jargon** | `node 03_技能源码/flashcard_builder/verify_v92_clean.mjs` 验证 35/35 卡、91/91 条件、96 引导步、300 份交互 DOM 快照 24 项前台黑话全部 0 命中 | **PASS (0 jargon hits)** |
| **Relative Markdown Links** | 校验 `README.md`、`README_同行阅读指南.md`、`01_功能演示/演示使用说明.md` 与 `02_原理说明/*.md` 所有相对链接均指向真实存在文件 | **PASS (0 broken links)** |
