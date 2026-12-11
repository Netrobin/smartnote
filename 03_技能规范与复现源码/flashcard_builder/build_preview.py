#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把第一章卡片内联成单文件公开演示页。

用法（在本目录）：
    python3 build_preview.py
    python3 build_preview.py --out 某文件名.html
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CARDS_DIR = os.path.join(HERE, "cards")
ASSETS_DIR = os.path.join(HERE, "assets")
TEMPLATE = os.path.join(HERE, "preview_template.html")
VOCAB = os.path.join(HERE, "block词表_v1.tsv")
DEFAULT_OUT = os.path.join(HERE, "错题卡_空间向量公开演示版.html")

MODES = ("solve", "link", "pick", "family", "transfer")
EDGE_TYPES = ("前置", "对比", "包含")
SECTION_RE = re.compile(r"^1\.(1\.[1-3]|2\.[1-5])$")
ASSET_RE = re.compile(r"assets/([A-Za-z0-9_\-\.]+\.(?:jpg|jpeg|png|gif|webp|svg))", re.I)

MIME = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "gif": "image/gif", "webp": "image/webp", "svg": "image/svg+xml",
}


def _w(*codes):
    return "".join(chr(c) for c in codes)


# 卡片正文里不允许出现的词。扫描前先拿掉一种合法表述，避免子串误报。
BANNED = [
    _w(0x9677, 0x9631),
    _w(0x5751),
    _w(0x6613, 0x9519),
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
EASY = _w(0x5BB9, 0x6613, 0x9519)
LEAKS = [
    "ss" + "q",
    "ss" + "y",
    "Dav" + "id",
    "Bru" + "ce",
    _w(0x5317, 0x5E08, 0x5927),
    "/" + "Users" + "/",
]


def hits(text):
    scan = text.replace(EASY, "\u0000")
    found = []
    for w in BANNED:
        if w in scan:
            found.append("banned:" + w)
    low = text.lower()
    for w in LEAKS:
        if w.lower() in low or w in text:
            found.append("leak:" + w)
    return found


def load_vocab():
    if not os.path.isfile(VOCAB):
        sys.exit("找不到组块词表：" + os.path.basename(VOCAB))
    names = []
    with open(VOCAB, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            names.append(line.split("\t")[0].strip())
    if not names:
        sys.exit("组块词表是空的")
    return set(names)


def load_meta():
    path = os.path.join(CARDS_DIR, "_meta.json")
    with open(path, encoding="utf-8") as f:
        meta = json.load(f)
    for key in ("title", "sub", "panel"):
        if not str(meta.get(key, "")).strip():
            sys.exit("_meta.json 缺少 " + key)
    return meta


def load_cards():
    files = sorted(
        fn for fn in os.listdir(CARDS_DIR)
        if fn.endswith(".json") and not fn.startswith("_")
    )
    if not files:
        sys.exit("cards/ 下没有卡片文件")
    all_cards, report = [], []
    for fn in files:
        with open(os.path.join(CARDS_DIR, fn), encoding="utf-8") as f:
            data = json.load(f)
        cards = data.get("cards", [])
        subject = data.get("subject", "")
        batch = data.get("batch", "")
        if subject != "数学":
            sys.exit(fn + " 的 subject 不是「数学」")
        for c in cards:
            c.setdefault("source_subject", subject)
            c.setdefault("source_batch", batch)
            mode = c.get("mode", "solve")
            c.setdefault("card_cat", "题" if mode == "solve" else "策略")
        all_cards.extend(cards)
        report.append((fn, subject, batch, len(cards)))
    order = []
    for c in all_cards:
        s = c["source_subject"]
        if s not in order:
            order.append(s)
    all_cards.sort(key=lambda c: (
        order.index(c["source_subject"]),
        0 if c["card_cat"] == "题" else 1,
    ))
    return all_cards, report


def validate(cards, vocab):
    errs = []
    ids = {}
    for n, c in enumerate(cards):
        tag = c.get("id") or ("cards[%d]" % n)
        cid = c.get("id")
        if not cid:
            errs.append(tag + " 缺 id")
        else:
            if cid in ids:
                errs.append("id 重复：" + cid)
            ids[cid] = n
        mode = c.get("mode", "solve")
        if mode not in MODES:
            errs.append(tag + " mode 不在五种问法里：" + str(mode))
        if not c.get("front"):
            errs.append(tag + " 缺 front")
        if not c.get("title"):
            errs.append(tag + " 缺 title")
        blk = c.get("block")
        if not isinstance(blk, list) or not blk:
            errs.append(tag + " 缺 block")
        else:
            for b in blk:
                if not isinstance(b, str) or not b.strip():
                    errs.append(tag + " block 里有空项")
                elif b not in vocab:
                    errs.append(tag + " 的组块不在词表里：" + b)
        kp = c.get("kp")
        if not isinstance(kp, dict):
            errs.append(tag + " 缺 kp")
        else:
            primary = kp.get("primary") or {}
            sec = primary.get("section", "")
            title = primary.get("title", "")
            if not SECTION_RE.match(str(sec)):
                errs.append(tag + " kp.primary.section 不合法：" + str(sec))
            if not str(title).strip():
                errs.append(tag + " kp.primary.title 为空")
            related = kp.get("related")
            if not isinstance(related, list) or not related:
                errs.append(tag + " kp.related 必须是非空数组")
            else:
                for i, edge in enumerate(related):
                    if not isinstance(edge, dict):
                        errs.append(tag + " related[%d] 不是对象" % i)
                        continue
                    if edge.get("type") not in EDGE_TYPES:
                        errs.append(tag + " related[%d] type 必须是前置、对比或包含" % i)
                    if not str(edge.get("title", "")).strip():
                        errs.append(tag + " related[%d] title 为空" % i)
        back = c.get("back") or {}
        segs = back.get("segs")
        if not segs:
            errs.append(tag + " 缺 back.segs")
        else:
            for k, sg in enumerate(segs):
                if not sg.get("h") or not sg.get("t"):
                    errs.append(tag + " segs[%d] 的 h/t 为空" % k)
        fig = back.get("fig")
        if fig:
            kind = fig.get("kind")
            if kind not in ("compare", "axis", "flow"):
                errs.append(tag + " fig.kind 未知：" + str(kind))
            elif kind == "compare":
                if not (fig.get("a", {}).get("l") and fig.get("b", {}).get("l")):
                    errs.append(tag + " compare 缺 a.l / b.l")
            elif kind == "flow":
                if not fig.get("steps"):
                    errs.append(tag + " flow 缺 steps")
            elif kind == "axis":
                if not fig.get("points"):
                    errs.append(tag + " axis 缺 points")
        blob = json.dumps(c, ensure_ascii=False)
        if "</script" in blob.lower():
            errs.append(tag + " 含有会截断页面脚本的标记")
        for item in hits(blob):
            errs.append(tag + " " + item)
    return errs


def referenced_assets(cards):
    blob = json.dumps(cards, ensure_ascii=False)
    return sorted(set(ASSET_RE.findall(blob)))


def check_assets(names):
    errs = []
    on_disk = set()
    if os.path.isdir(ASSETS_DIR):
        on_disk = set(os.listdir(ASSETS_DIR))
    for name in names:
        if name not in on_disk or not os.path.isfile(os.path.join(ASSETS_DIR, name)):
            errs.append("缺图：" + name)
    extra = sorted(on_disk - set(names))
    for name in extra:
        errs.append("assets/ 里有未被卡片引用的文件：" + name)
    return errs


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
    meta = load_meta()
    for item in hits(json.dumps(meta, ensure_ascii=False)):
        sys.exit("_meta.json " + item)
    cards, report = load_cards()
    errs = validate(cards, vocab)
    errs.extend(check_assets(referenced_assets(cards)))
    if errs:
        print("结构自检未通过：")
        for e in errs:
            print("  - " + e)
        sys.exit(1)

    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    for marker in ("metaRow", "MODE_FLT", "blockflt", "教材知识点（KP）定位与关联", "__SUB__", "__PANEL__", "__DATA__"):
        if marker not in tpl:
            sys.exit("模板缺少：" + marker)
    for item in hits(tpl):
        sys.exit("模板 " + item)

    batch_line = "　｜　".join(
        "%s %s（%d 张）" % (s, b, n) for _, s, b, n in report
    )
    sub = meta["sub"] + "<br><span style=\"color:#9A9A93\">本页卡源：" + batch_line \
        + "，共 " + str(len(cards)) + " 张</span>"
    data_js = json.dumps(cards, ensure_ascii=False, separators=(",", ":"))
    html = (tpl
            .replace("__TITLE__", meta["title"])
            .replace("__SUB__", json.dumps(sub, ensure_ascii=False))
            .replace("__PANEL__", json.dumps(meta["panel"], ensure_ascii=False))
            .replace("__DATA__", data_js))
    for token in ("__TITLE__", "__SUB__", "__PANEL__", "__DATA__"):
        if token in html:
            sys.exit("替换后仍残留占位符 " + token)
    if re.search(r"https?://(?!www\.w3\.org)", html):
        sys.exit("页面含有外部地址")

    one, names, missing, raw = inline_assets(html)
    if missing:
        print("下列图片无法内联：")
        for m in missing:
            print("  - " + m)
        sys.exit(1)
    if re.search(r"assets/[A-Za-z0-9_\-\.]+\.(?:jpg|jpeg|png|gif|webp|svg)", one, re.I):
        sys.exit("单文件里仍有未内联的 assets/ 路径")
    # 内联后的 data URI 是 ASCII，中文禁用词与学校名不会被 base64 伪装成原文。
    # 只在内联前的页面文本上查人名与绝对路径，避免误伤图片编码。
    for item in hits(html):
        sys.exit("页面 " + item)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(one)

    # 从成品里再解析一次 DATA，确认内联后的脚本仍是合法 JSON。
    m = re.search(r"var DATA = (\[.*?\]);\nvar SUB = ", one)
    if not m:
        sys.exit("成品里找不到 DATA 赋值")
    parsed = json.loads(m.group(1))
    if len(parsed) != len(cards):
        sys.exit("成品卡片数与源数据不一致")

    node = shutil.which("node")
    probe = os.path.join(HERE, ".build_probe.js")
    if node:
        try:
            with open(probe, "w", encoding="utf-8") as f:
                f.write("var DATA = " + data_js + ";\n")
            r = subprocess.run([node, "--check", probe], capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stderr.strip())
                sys.exit("内联数据的 JS 语法检查未通过")
        finally:
            if os.path.exists(probe):
                os.remove(probe)

    modes = {m: 0 for m in MODES}
    blocks = set()
    for c in cards:
        modes[c.get("mode", "solve")] += 1
        for b in c["block"]:
            blocks.add(b)
    print("已生成 " + os.path.basename(out_path))
    print("卡片 %d 张" % len(cards))
    for mode in MODES:
        print("  %s %d" % (mode, modes[mode]))
    print("组块 %d 个" % len(blocks))
    print("内联图片 %d 张，原图 %.0f KB，单文件 %.2f MB" % (
        len(names), raw / 1024.0, len(one.encode("utf-8")) / 1048576.0))
    if not node:
        print("未找到 node，已用 JSON 解析确认数据，未做 node --check")
    else:
        print("node --check 通过")
    for fn, subject, batch, n in report:
        print("  %s  %s %s  %d" % (fn, subject, batch, n))
    return modes, blocks, names


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    build(args.out)
