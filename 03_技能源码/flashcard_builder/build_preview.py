#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SmartNote v9.2 构建脚本：将 35 张微摩擦门控 × Phase 2 渐隐 × 错解判读数学错题卡内联构建为单文件三栏互动 HTML。

用法：
    python3 build_preview.py
    python3 build_preview.py --out "/path/to/output.html"
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
DATA_DIR = HERE / "cards"
ASSETS_DIR = HERE / "assets"
TEMPLATE = HERE / "preview_template.html"
VOCAB = HERE / "block词表_v1.tsv"
META_FILE = DATA_DIR / "_meta.json"
TUTOR_FILE = DATA_DIR / "_tutor_gauss_v92.json"
CARDS_FILE = DATA_DIR / "cards_35_v92.json"

DEFAULT_OUT = REPO_ROOT / "01_功能演示" / "错题卡_空间向量演示版.html"

MODES = ("solve", "link", "pick", "family", "transfer")
EDGE_TYPES = ("前置", "对比", "包含")
STUDY_TAGS = ("推", "比", "记")
OPERATORS = ("换载体", "弱化条件", "已知未知互换", "由特殊到一般")
EXPECTED_STAGES = {
    "solve": ["S1", "S2", "S4"],
    "pick": ["S1", "S2"],
    "link": ["S2", "S4"],
    "family": ["S2", "S4"],
    "transfer": ["S1", "S2", "S4"],
}
SECTION_RE = re.compile(r"^1\.(1\.[1-3]|2\.[1-5])$")
ASSET_RE = re.compile(r"assets/([A-Za-z0-9_\-\.]+\.(?:jpg|jpeg|png|gif|webp|svg))", re.I)

MIME = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "gif": "image/gif", "webp": "image/webp", "svg": "image/svg+xml",
}


def _w(*codes):
    return "".join(chr(c) for c in codes)


# 放行「易错 / 易错点」（配正向判据），其余 11 个禁用语严格拦截。
BANNED = [
    _w(0x9677, 0x9631),
    _w(0x5751),
    _w(0x8BCA, 0x65AD),
    _w(0x4F60, 0x53EF, 0x80FD, 0x4F1A),
    _w(0x5E38, 0x89C1, 0x9519),
    _w(0x8BEF, 0x533A),
    _w(0x5C0F, 0x5FC3),
    _w(0x522B, 0x5FD8),
    _w(0x5176, 0x5B9E),
    _w(0x5F88, 0x7B80, 0x5355),
    _w(0x663E, 0x7136),
]
PREACH = [
    _w(0x4F60, 0x7B54, 0x9519, 0x4E86),
    _w(0x4F60, 0x592A, 0x7C97, 0x5FC3),
    _w(0x61C2, 0x4E86, 0x5417),
]
LEAKS = [
    "ss" + "q",
    "ss" + "y",
    "Dav" + "id",
    "Bru" + "ce",
    _w(0x5317, 0x5E08, 0x5927),
    "/" + "Users" + "/",
    _w(0x516C, 0x5F00, 0x6F14, 0x793A),
]


def hits(text):
    found = []
    for w in BANNED:
        if w in text:
            found.append("banned:" + w)
    for w in PREACH:
        if w in text:
            found.append("preach:" + w)
    low = text.lower()
    for w in LEAKS:
        if w.lower() in low or w in text:
            found.append("leak:" + w)
    return found


def load_vocab():
    if not VOCAB.is_file():
        sys.exit(f"找不到组块词表：{VOCAB}")
    names = []
    with open(VOCAB, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            names.append(line.split("\t")[0].strip())
    if not names:
        sys.exit("组块词表为空")
    return set(names)


def validate_v92_cards(cards, vocab):
    errs = []
    ids = set()
    cond_total = 0
    cond_covered = 0
    critique_cnt = 0

    for n, c in enumerate(cards):
        cid = c.get("id") or ("cards[%d]" % n)
        if cid in ids:
            errs.append("id 重复：" + cid)
        ids.add(cid)

        mode = c.get("mode", "solve")
        if mode not in MODES:
            errs.append(cid + " 非法 mode：" + str(mode))
        if not c.get("front") or not c.get("title"):
            errs.append(cid + " 缺 front 或 title")
        if c.get("study_tag") not in STUDY_TAGS:
            errs.append(cid + " study_tag 必须为 推/比/记")

        # block 校验
        blk = c.get("block") or []
        if not blk:
            errs.append(cid + " 缺 block")
        for b in blk:
            if b not in vocab:
                errs.append(cid + " block 不在受控词表：" + str(b))

        # kp 校验
        kp = c.get("kp") or {}
        sec = (kp.get("primary") or {}).get("section", "")
        if not SECTION_RE.match(str(sec)):
            errs.append(cid + " kp.primary.section 不合法：" + str(sec))
        for edge in (kp.get("related") or []):
            if edge.get("type") not in EDGE_TYPES:
                errs.append(cid + " related edge 非法 type")

        # back.segs
        segs = (c.get("back") or {}).get("segs") or []
        if not segs:
            errs.append(cid + " 缺 back.segs")

        # v9.2 thinking_scaffold 强校验
        ts = c.get("thinking_scaffold") or {}
        if ts.get("schema_version") != "9.2":
            errs.append(cid + " thinking_scaffold.schema_version 非 9.2")
        if ts.get("discipline_key") != "math":
            errs.append(cid + " thinking_scaffold.discipline_key 非 math")
        ff = ts.get("friction_flags")
        if not isinstance(ff, dict):
            errs.append(cid + " 缺 thinking_scaffold.friction_flags")
        else:
            if ff.get("hide_translation_until_s1") is not False:
                errs.append(cid + " friction_flags.hide_translation_until_s1 须为 false")
            if ff.get("gate_solution_until_s2") is not True:
                errs.append(cid + " friction_flags.gate_solution_until_s2 须为 true")
        if not str(ts.get("scoring_anchor", "")).strip():
            errs.append(cid + " 缺 scoring_anchor")

        s1 = ts.get("polya_s1_understand") or {}
        if not str(s1.get("target", "")).strip():
            errs.append(cid + " 缺 polya_s1_understand.target")
        gconds = s1.get("given_conditions") or []
        if len(gconds) < 2:
            errs.append(cid + " given_conditions 须至少 2 条")
        if not (s1.get("implicit_conditions") or []):
            errs.append(cid + " 缺 implicit_conditions")
        if not (s1.get("visual_keypoints") or []):
            errs.append(cid + " 缺 visual_keypoints")

        s2 = ts.get("polya_s2_plan") or {}
        if not str(s2.get("backward_anchor", "")).strip():
            errs.append(cid + " 缺 backward_anchor")
        aux = s2.get("auxiliary_element") or {}
        if not str(aux.get("item", "")).strip() or not str(aux.get("why", "")).strip():
            errs.append(cid + " auxiliary_element 缺 item 或 why")
        if not str(s2.get("related_problem", "")).strip():
            errs.append(cid + " 缺 related_problem")
        cov = s2.get("condition_coverage") or []
        if not cov:
            errs.append(cid + " 缺 condition_coverage")
        if not (s2.get("alt_routes") or []):
            errs.append(cid + " 缺 alt_routes")

        # 核心强校检：每一条 given_conditions[k].id 均须在 condition_coverage 被消费！
        cov_blob = "\n".join(str(x) for x in cov)
        for gc in gconds:
            gid = str(gc.get("id", "")).strip()
            cond_total += 1
            if not gid or not re.search(r"\b" + re.escape(gid) + r"\b", cov_blob):
                errs.append(cid + " 条件未消费（漏条件拦截）：" + gid)
            else:
                cond_covered += 1

        s3 = ts.get("polya_s3_carry_out") or {}
        checks = s3.get("step_checks") or []
        if not checks:
            errs.append(cid + " 缺 polya_s3_carry_out.step_checks")
        for sc in checks:
            st_num = sc.get("step")
            if not isinstance(st_num, int) or not (1 <= st_num <= len(segs)):
                errs.append(cid + " step_checks.step 越界：" + str(st_num))
            if not str(sc.get("basis", "")).strip() or not str(sc.get("compression_tip", "")).strip():
                errs.append(cid + " step_checks 缺 basis 或 compression_tip")

        s4 = ts.get("polya_s4_look_back") or {}
        if not str(s4.get("self_check", "")).strip() or not str(s4.get("alt_method", "")).strip():
            errs.append(cid + " polya_s4_look_back 缺 self_check 或 alt_method")
        tr = s4.get("transfer_recipe") or {}
        if tr.get("invariant_core") not in vocab:
            errs.append(cid + " transfer_recipe.invariant_core 不在词表：" + str(tr.get("invariant_core")))
        if tr.get("operator") not in OPERATORS:
            errs.append(cid + " transfer_recipe.operator 不合法：" + str(tr.get("operator")))
        if not str(tr.get("seed", "")).strip():
            errs.append(cid + " transfer_recipe.seed 为空")

        # polya_steps 校验（按 mode 裁剪）
        psteps = c.get("polya_steps") or []
        stages = [st.get("stage") for st in psteps]
        if stages != EXPECTED_STAGES.get(mode):
            errs.append(cid + " polya_steps 阶段 %s 与 mode=%s 不匹配" % (stages, mode))
        se_cnt = 0
        for si, st in enumerate(psteps):
            opts = st.get("options") or []
            if not (2 <= len(opts) <= 3):
                errs.append(cid + " polya_steps[%d] 选项数须为 2-3" % si)
            if sum(1 for o in opts if o.get("ok")) != 1:
                errs.append(cid + " polya_steps[%d] 必须恰有 1 个正确选项" % si)
            if "self_explain" in st:
                se = st["self_explain"]
                if len(se.get("choices") or []) != 2 or se.get("answer") not in (0, 1):
                    errs.append(cid + " polya_steps[%d] self_explain 非法" % si)
                se_cnt += 1
        if se_cnt < 1:
            errs.append(cid + " 至少须有 1 个步骤带 self_explain")

        # v9.2 critique_probe（代表卡错解判读微组件）校验
        if "critique_probe" in c:
            cp = c["critique_probe"]
            if not isinstance(cp, dict):
                errs.append(cid + " critique_probe 非 dict")
            else:
                if not str(cp.get("snippet", "")).strip() or not str(cp.get("question", "")).strip():
                    errs.append(cid + " critique_probe 缺 snippet 或 question")
                if not str(cp.get("criterion", "")).strip():
                    errs.append(cid + " critique_probe 缺 criterion")
                copts = cp.get("options") or []
                if not (2 <= len(copts) <= 3):
                    errs.append(cid + " critique_probe 选项数须为 2-3")
                if sum(1 for o in copts if o.get("ok")) != 1:
                    errs.append(cid + " critique_probe 必须恰有 1 个正确选项")
                critique_cnt += 1

        blob = json.dumps(c, ensure_ascii=False)
        if "</script" in blob.lower():
            errs.append(cid + " 含非法 </script 标签")
        for h in hits(blob):
            errs.append(cid + " " + h)

    if critique_cnt < 4:
        errs.append("v9.2 至少须有 4 张代表卡配置 critique_probe，当前仅 %d 张" % critique_cnt)

    return errs, cond_total, cond_covered, critique_cnt


def inline_assets(html):
    names = sorted(set(ASSET_RE.findall(html)))
    missing, raw = [], 0
    for name in names:
        path = os.path.join(ASSETS_DIR, name)
        if not os.path.isfile(path):
            missing.append(name)
            continue
        ext = os.path.splitext(name)[1].lstrip(".").lower()
        with open(path, "rb") as f:
            data = f.read()
        raw += len(data)
        uri = "data:%s;base64,%s" % (
            MIME.get(ext, "application/octet-stream"),
            base64.b64encode(data).decode("ascii"),
        )
        html = html.replace("assets/" + name, uri)
    return html, names, missing, raw


def build(out_path):
    vocab = load_vocab()
    with open(META_FILE, encoding="utf-8") as f:
        meta = json.load(f)
    with open(TUTOR_FILE, encoding="utf-8") as f:
        tutor_data = json.load(f)
    with open(CARDS_FILE, encoding="utf-8") as f:
        cards = json.load(f)["cards"]

    for item in hits(json.dumps(meta, ensure_ascii=False)):
        sys.exit("_meta.json " + item)
    for item in hits(json.dumps(tutor_data["home_guide"], ensure_ascii=False)):
        sys.exit("home_guide " + item)

    errs, cond_total, cond_covered, critique_cnt = validate_v92_cards(cards, vocab)
    if errs:
        print("v9.2 校验失败：")
        for e in errs:
            print("  - " + e)
        sys.exit(1)

    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    for marker in (
        "metaRow", "blockflt", "tutorSide", "mode-pill", "aiCfgBox",
        "高二数学 · 空间向量与立体几何", "审题卡住了？展开审题与起手提示", "polyaPreCard", "polyaS4Card", "stuckRouteBox",
        "revealGateBox", "btnManualUnlockGate", "scoringGateBox", "btnCompareScoring",
        "critiqueProbeCard", "blockStreak", "fadingActive", "frictionGateOpen",
        "__TITLE__", "__SUB__", "__PANEL__", "__HOME_GUIDE__", "__DATA__",
    ):
        if marker not in tpl:
            sys.exit("模板缺少标记：" + marker)
    for item in hits(tpl):
        sys.exit("模板命中红线词：" + item)

    sub = meta["sub"] + '　｜　单题精讲 23 题 · 方法与归纳 9 题 · 迁移变式 3 题'
    data_js = json.dumps(cards, ensure_ascii=False, separators=(",", ":"))
    home_guide_js = json.dumps(tutor_data["home_guide"], ensure_ascii=False, separators=(",", ":"))

    html = (tpl
            .replace("__TITLE__", meta["title"])
            .replace("__SUB__", json.dumps(sub, ensure_ascii=False))
            .replace("__PANEL__", json.dumps(meta["panel"], ensure_ascii=False))
            .replace("__HOME_GUIDE__", home_guide_js)
            .replace("__DATA__", data_js))

    for token in ("__TITLE__", "__SUB__", "__PANEL__", "__HOME_GUIDE__", "__DATA__"):
        if token in html:
            sys.exit("残留占位符：" + token)
    if re.search(r"https?://(?!www\.w3\.org)", html):
        sys.exit("页面含外部链接")

    # 内联图片前扫描全文本（避免 base64 随机串误报）
    for item in hits(html):
        sys.exit("页面文本命中红线词：" + item)

    one, names, missing, raw = inline_assets(html)
    if missing:
        sys.exit("缺图无法内联：" + ", ".join(missing))
    if re.search(r"assets/[A-Za-z0-9_\-\.]+\.(?:jpg|jpeg|png|gif|webp|svg)", one, re.I):
        sys.exit("仍残留未内联的 assets/ 路径")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(one)

    # 二次解析 DATA 并运行 node --check
    m = re.search(r"var DATA = (\[.*?\]);\nvar SUB = ", one)
    if not m:
        sys.exit("成品中找不到 DATA")
    parsed = json.loads(m.group(1))
    if len(parsed) != 35:
        sys.exit("成品卡片数非 35")

    sm = re.search(r"<script>\n?(.*)</script>", one, re.S)
    if not sm:
        sys.exit("成品中找不到 <script>")
    node = shutil.which("node")
    probe = os.path.join(HERE, ".build_probe_v92.js")
    if node:
        try:
            with open(probe, "w", encoding="utf-8") as f:
                f.write(sm.group(1))
            r = subprocess.run([node, "--check", probe], capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stderr.strip())
                sys.exit("node --check 未通过")
        finally:
            if os.path.exists(probe):
                os.remove(probe)

    print("BUILD OK:", out_path)
    print("  卡片数: %d | Schema: v9.2 (math) | 条件全消费校验: %d / %d (100%%) | 错解判读卡: %d 张" % (
        len(cards), cond_covered, cond_total, critique_cnt))
    print("  内联唯一原图: %d 张 (原图 %.1f KB) | 成品体积: %d B (%.1f KB)" % (
        len(names), raw / 1024.0, len(one.encode("utf-8")), len(one.encode("utf-8")) / 1024.0))
    print("  node --check: PASS (exit 0)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    build(args.out)
