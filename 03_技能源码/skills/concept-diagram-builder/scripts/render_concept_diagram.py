#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic zero-dependency SmartNote diagram builder.

Generates:
  1. <id>_full.svg          (complete vector diagram)
  2. <id>_blank.svg         (printable fill-in-the-blank diagram)
  3. <id>.mmd               (verified Mermaid diagram source)
  4. <id>_interactive.html  (standalone zero-CDN blank/reveal interactive card)
  5. <id>_guide.md          (1-question-1-step guided drawing script)

Modes:
  - structure: left-to-right hierarchical knowledge structure map (知识结构图)
  - concept:   layered Novak concept map with linking phrases (带关系连词概念图)
"""

from __future__ import annotations

import argparse
import html
import json
import math
import pathlib
import re
import sys
from typing import Dict, List, Tuple

BANNED_WORDS = [
    "陷阱", "坑", "诊断", "你可能会", "常见错",
    "误区", "小心", "别忘", "其实", "很简单", "显然",
]
PREACH_WORDS = ["偷懒", "不认真", "粗心", "马虎", "低级错误"]
PRIVACY_PATTERNS = ["/" + "Users/", "/" + "Volumes/", "C:\\" + "Users\\"]

THEMES = {
    "ebook": {
        "bg": "#ffffff",
        "canvas": "#f8fafc",
        "ink": "#0f172a",
        "muted": "#475569",
        "subtle": "#94a3b8",
        "line": "#cbd5e1",
        "border": "#e2e8f0",
        "root_fill": "#1e3a8a",
        "root_stroke": "#1e3a8a",
        "root_text": "#ffffff",
        "palette": [
            ("#eff6ff", "#2563eb", "#1e40af"),  # blue
            ("#ecfdf5", "#059669", "#065f46"),  # emerald
            ("#fff7ed", "#d97706", "#92400e"),  # amber
            ("#f5f3ff", "#7c3aed", "#5b21b6"),  # violet
        ],
        "edge_cause": "#2563eb",
        "edge_contrast": "#d97706",
        "edge_cross": "#dc2626",
        "blank_fill": "#fffbeb",
        "blank_stroke": "#d97706",
        "blank_text": "#92400e",
    },
    "scroll": {
        "bg": "#f3eee4",
        "canvas": "#f7f3ea",
        "ink": "#2c241b",
        "muted": "#5d5042",
        "subtle": "#8a7c6c",
        "line": "#c8bba8",
        "border": "#ddd3c3",
        "root_fill": "#8d2f2a",
        "root_stroke": "#6e221e",
        "root_text": "#faf6ee",
        "palette": [
            ("#f8f1e5", "#8d2f2a", "#6e221e"),
            ("#eef1ea", "#4a6354", "#32473a"),
            ("#f4eee0", "#9e6b2e", "#6e481a"),
            ("#f1ece6", "#6b5446", "#4a382d"),
        ],
        "edge_cause": "#8d2f2a",
        "edge_contrast": "#9e6b2e",
        "edge_cross": "#4a6354",
        "blank_fill": "#fbf7ee",
        "blank_stroke": "#9e6b2e",
        "blank_text": "#6e481a",
    },
}

FONT_STACK = '"PingFang SC", "Noto Sans CJK SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif'


def visual_len(s: str) -> float:
    """Approximate display width in em units."""
    total = 0.0
    for ch in s:
        if ord(ch) < 128:
            total += 0.56 if ch not in "WM" else 0.78
        elif ch in "（）—→＞＜≥≤·×÷≈…":
            total += 0.72
        else:
            total += 1.0
    return total


def wrap_lines(text: str, max_em: float) -> List[str]:
    """Simple clean line wrapper supporting explicit newlines and CJK/ASCII text."""
    out: List[str] = []
    for raw in text.split("\n"):
        raw = raw.strip()
        if not raw:
            continue
        cur = ""
        cur_w = 0.0
        for ch in raw:
            w = visual_len(ch)
            if cur and cur_w + w > max_em:
                out.append(cur)
                cur = ch
                cur_w = w
            else:
                cur += ch
                cur_w += w
        if cur:
            out.append(cur)
    return out or [""]


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def scan_redlines(data: dict) -> List[str]:
    errors: List[str] = []
    blob = json.dumps(data, ensure_ascii=False)
    for w in BANNED_WORDS:
        if w in blob:
            errors.append(f"命中禁用语：{w}")
    for w in PREACH_WORDS:
        if w in blob:
            errors.append(f"命中说教词：{w}")
    for p in PRIVACY_PATTERNS:
        if p in blob:
            errors.append(f"命中隐私/绝对路径：{p}")
    return errors


def validate_spec(data: dict, max_nodes: int) -> None:
    mode = data.get("mode")
    if mode not in ("structure", "concept"):
        raise ValueError(f"Unsupported mode: {mode!r} (expected 'structure' or 'concept')")
    if not data.get("id") or not data.get("title"):
        raise ValueError("Missing required top-level 'id' or 'title'")

    if mode == "structure":
        root = data.get("root")
        if not root or not root.get("label"):
            raise ValueError("structure mode requires 'root.label'")
        branches = root.get("children", [])
        if not (2 <= len(branches) <= 5):
            raise ValueError(f"structure mode recommends 2-5 top branches, got {len(branches)}")
        cnt = 1
        for b in branches:
            cnt += 1 + len(b.get("children", []))
        if cnt > max_nodes:
            raise ValueError(f"Too many nodes ({cnt} > {max_nodes}); split into overview + sub-maps")
    else:
        nodes = data.get("nodes", [])
        edges = data.get("edges", [])
        if not nodes or not edges:
            raise ValueError("concept mode requires non-empty 'nodes' and 'edges'")
        if len(nodes) > max_nodes:
            raise ValueError(f"Too many nodes ({len(nodes)} > {max_nodes}); split into overview + sub-maps")
        ids = {n["id"] for n in nodes}
        if len(ids) != len(nodes):
            raise ValueError("Duplicate node ids in concept mode")
        for n in nodes:
            if not n.get("label"):
                raise ValueError(f"Node {n.get('id')} missing label")
        for e in edges:
            if e.get("from") not in ids or e.get("to") not in ids:
                raise ValueError(f"Edge references unknown node: {e}")
            if not str(e.get("label", "")).strip():
                raise ValueError(f"Novak concept map edge missing linking phrase 'label': {e}")

    red = scan_redlines(data)
    if red:
        raise ValueError("Redline scan failed: " + "; ".join(red))


def svg_header(width: int, height: int, theme: dict, title: str, subtitle: str) -> List[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{esc(title)}">',
        "<defs>",
        '  <filter id="cardShadow" x="-8%" y="-8%" width="116%" height="122%">',
        '    <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0f172a" flood-opacity="0.06"/>',
        "  </filter>",
        f'  <marker id="arr-cause" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1.2 L 9.5 5 L 0 8.8 z" fill="{theme["edge_cause"]}"/></marker>',
        f'  <marker id="arr-contrast" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1.2 L 9.5 5 L 0 8.8 z" fill="{theme["edge_contrast"]}"/></marker>',
        f'  <marker id="arr-cross" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1.2 L 9.5 5 L 0 8.8 z" fill="{theme["edge_cross"]}"/></marker>',
        "</defs>",
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="16" fill="{theme["canvas"]}" stroke="{theme["border"]}" stroke-width="1.5"/>',
        f'<text x="34" y="42" font-family=\'{FONT_STACK}\' font-size="20" font-weight="700" fill="{theme["ink"]}">{esc(title)}</text>',
        f'<text x="34" y="65" font-family=\'{FONT_STACK}\' font-size="13" fill="{theme["muted"]}">{esc(subtitle)}</text>',
    ]


def draw_node_box(
    parts: List[str],
    x: float, y: float, w: float, h: float,
    label: str, sub: str,
    fill: str, stroke: str, text_color: str, sub_color: str,
    theme: dict,
    is_blank: bool = False,
    interactive_id: str = "",
    dashed: bool = False,
    font_size: int = 14,
    rx: int = 12,
    bold: bool = True,
    extra_attr: str = "",
) -> None:
    dash_attr = ' stroke-dasharray="6,4"' if (dashed or is_blank) else ""
    cls = ' class="dg-node dg-blank"' if is_blank else ' class="dg-node"'
    data_attr = f' data-blank-id="{esc(interactive_id)}" data-answer="{esc(label)}"' if (is_blank and interactive_id) else ""
    parts.append(f'<g{cls}{data_attr}{extra_attr} filter="url(#cardShadow)">')
    parts.append(f'  <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"{dash_attr}/>')
    shown_label = "？ 点击填入" if (is_blank and interactive_id) else ("＿＿＿＿" if is_blank else label)
    lines = wrap_lines(shown_label, max(5.5, (w - 24) / font_size))
    total_text_h = len(lines) * (font_size + 5) + (18 if (sub and not is_blank) else 0)
    ty = y + (h - total_text_h) / 2 + font_size
    for idx, ln in enumerate(lines):
        fw = "700" if bold else "600"
        tcls = ' class="dg-label"' if idx == 0 else ' class="dg-label-extra"'
        parts.append(
            f'  <text{tcls} x="{x + w/2:.1f}" y="{ty + idx*(font_size+5):.1f}" text-anchor="middle" '
            f'font-family=\'{FONT_STACK}\' font-size="{font_size}" font-weight="{fw}" fill="{text_color}">{esc(ln)}</text>'
        )
    if sub and not is_blank:
        sy = ty + (len(lines) - 1) * (font_size + 5) + 19
        parts.append(
            f'  <text class="dg-sub" x="{x + w/2:.1f}" y="{sy:.1f}" text-anchor="middle" '
            f'font-family=\'{FONT_STACK}\' font-size="11.5" fill="{sub_color}">{esc(sub)}</text>'
        )
    parts.append("</g>")


def render_structure_svg(data: dict, theme: dict, blank: bool, interactive: bool) -> Tuple[str, List[dict]]:
    root = data["root"]
    branches = root.get("children", [])
    pad_x = 34
    top_y = 92
    bottom_pad = 36

    root_w, root_h = 196, 86
    br_w, br_h = 194, 58
    leaf_w, leaf_h = 278, 56
    gap_col1, gap_col2 = 72, 68
    leaf_gap = 12
    branch_gap = 26

    # Measure vertical space per branch
    branch_heights = []
    for b in branches:
        ch = b.get("children", [])
        if ch:
            h_ch = len(ch) * leaf_h + (len(ch) - 1) * leaf_gap
            branch_heights.append(max(br_h, h_ch))
        else:
            branch_heights.append(br_h)

    total_body_h = sum(branch_heights) + max(0, len(branches) - 1) * branch_gap
    width = pad_x * 2 + root_w + gap_col1 + br_w + gap_col2 + leaf_w + 10
    height = top_y + total_body_h + bottom_pad

    # Center root
    root_x = pad_x
    root_y = top_y + (total_body_h - root_h) / 2
    br_x = root_x + root_w + gap_col1
    leaf_x = br_x + br_w + gap_col2

    subtitle = data.get("subtitle", "知识结构图 · 从核心主题逐层展开（可按枝自测回忆）")
    if blank:
        subtitle += " ｜ 挖空自测模式（先在脑中补全虚线框）"
    parts = svg_header(width, height, theme, data["title"], subtitle)

    blanks_meta: List[dict] = []
    # Compute positions & draw edges first
    edges_svg: List[str] = []
    nodes_svg: List[str] = []

    cur_y = top_y
    for i, b in enumerate(branches):
        fill, stroke, tcol = theme["palette"][i % len(theme["palette"])]
        bh = branch_heights[i]
        by = cur_y + (bh - br_h) / 2

        # Root -> Branch bezier
        x1, y1 = root_x + root_w, root_y + root_h / 2
        x2, y2 = br_x, by + br_h / 2
        cx = (x1 + x2) / 2
        edges_svg.append(
            f'<path d="M {x1:.1f} {y1:.1f} C {cx:.1f} {y1:.1f}, {cx:.1f} {y2:.1f}, {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="2.3" opacity="0.82"/>'
        )

        b_is_blank = bool(blank and b.get("blank", False))
        bid = f"b-{i}"
        if b_is_blank:
            blanks_meta.append({"id": bid, "kind": "node", "answer": b["label"], "hint": b.get("sub", "一级主枝")})
        draw_node_box(
            nodes_svg, br_x, by, br_w, br_h,
            b["label"], b.get("sub", ""),
            theme["blank_fill"] if b_is_blank else fill,
            theme["blank_stroke"] if b_is_blank else stroke,
            theme["blank_text"] if b_is_blank else tcol,
            theme["muted"], theme,
            is_blank=b_is_blank,
            interactive_id=bid if (b_is_blank and interactive) else "",
            font_size=14, rx=12,
        )

        ch_list = b.get("children", [])
        if ch_list:
            ch_total = len(ch_list) * leaf_h + (len(ch_list) - 1) * leaf_gap
            cy_start = cur_y + (bh - ch_total) / 2
            for j, leaf in enumerate(ch_list):
                ly = cy_start + j * (leaf_h + leaf_gap)
                lx1, ly1 = br_x + br_w, by + br_h / 2
                lx2, ly2 = leaf_x, ly + leaf_h / 2
                lcx = (lx1 + lx2) / 2
                edges_svg.append(
                    f'<path d="M {lx1:.1f} {ly1:.1f} C {lcx:.1f} {ly1:.1f}, {lcx:.1f} {ly2:.1f}, {lx2:.1f} {ly2:.1f}" '
                    f'fill="none" stroke="{stroke}" stroke-width="1.8" opacity="0.65"/>'
                )
                l_is_blank = bool(blank and leaf.get("blank", False))
                lid = f"l-{i}-{j}"
                if l_is_blank:
                    blanks_meta.append({"id": lid, "kind": "node", "answer": leaf["label"], "hint": leaf.get("sub", b["label"])})
                draw_node_box(
                    nodes_svg, leaf_x, ly, leaf_w, leaf_h,
                    leaf["label"], leaf.get("sub", ""),
                    theme["blank_fill"] if l_is_blank else "#ffffff",
                    theme["blank_stroke"] if l_is_blank else theme["line"],
                    theme["blank_text"] if l_is_blank else theme["ink"],
                    theme["muted"], theme,
                    is_blank=l_is_blank,
                    interactive_id=lid if (l_is_blank and interactive) else "",
                    font_size=13, rx=10, bold=True,
                )
        cur_y += bh + branch_gap

    # Root node on top
    draw_node_box(
        nodes_svg, root_x, root_y, root_w, root_h,
        root["label"], root.get("sub", ""),
        theme["root_fill"], theme["root_stroke"], theme["root_text"], "#dbeafe", theme,
        font_size=16, rx=14,
    )

    parts.extend(edges_svg)
    parts.extend(nodes_svg)
    parts.append(f'<text x="34" y="{height - 14}" font-family=\'{FONT_STACK}\' font-size="11.5" fill="{theme["subtle"]}">SmartNote · 知识结构图（人教版 2019 术语对齐）</text>')
    parts.append("</svg>")
    return "\n".join(parts), blanks_meta


def render_concept_svg(data: dict, theme: dict, blank: bool, interactive: bool) -> Tuple[str, List[dict]]:
    nodes = data["nodes"]
    edges = data["edges"]

    # Group nodes by rank (row)
    ranks: Dict[int, List[dict]] = {}
    for n in nodes:
        r = int(n.get("rank", 0))
        ranks.setdefault(r, []).append(n)
    sorted_ranks = sorted(ranks.keys())

    # Size each node cleanly based on label width
    node_pos: Dict[str, Tuple[float, float, float, float]] = {}
    node_map: Dict[str, dict] = {n["id"]: n for n in nodes}

    row_gap = 92
    col_gap = 56
    pad_x = 46
    top_y = 98
    legend_h = 44

    # Compute per-pair horizontal gap (widen cleanly when same-rank edges connect adjacent nodes)
    same_rank_pair_gap: Dict[Tuple[str, str], float] = {}
    for e in edges:
        nf, nt = node_map[e["from"]], node_map[e["to"]]
        if int(nf.get("rank", 0)) == int(nt.get("rank", 0)):
            pw = max(62.0, visual_len(e["label"]) * 12.0 + 22.0)
            req = max(col_gap, pw + 40.0)
            same_rank_pair_gap[(e["from"], e["to"])] = max(same_rank_pair_gap.get((e["from"], e["to"]), 0.0), req)
            same_rank_pair_gap[(e["to"], e["from"])] = max(same_rank_pair_gap.get((e["to"], e["from"]), 0.0), req)

    # Measure row widths
    max_row_w = 0.0
    row_widths: Dict[int, float] = {}
    row_heights: Dict[int, float] = {}
    row_gaps: Dict[int, List[float]] = {}
    node_sizes: Dict[str, Tuple[float, float]] = {}
    for r in sorted_ranks:
        items = sorted(ranks[r], key=lambda x: x.get("col", 0))
        ranks[r] = items
        w_sum = 0.0
        h_max = 56.0
        gaps_r: List[float] = []
        for idx_i, n in enumerate(items):
            lbl_w = max(visual_len(n["label"]) * 14.2, visual_len(n.get("sub", "")) * 11.4)
            nw = min(260.0, max(148.0, lbl_w + 34.0))
            if n.get("w"):
                nw = float(n["w"])
            nh = 62.0 if n.get("sub") else 48.0
            node_sizes[n["id"]] = (nw, nh)
            w_sum += nw
            h_max = max(h_max, nh)
            if idx_i > 0:
                prev_id = items[idx_i - 1]["id"]
                g = max(col_gap, same_rank_pair_gap.get((prev_id, n["id"]), col_gap))
                gaps_r.append(g)
                w_sum += g
        row_gaps[r] = gaps_r
        row_widths[r] = w_sum
        row_heights[r] = h_max
        max_row_w = max(max_row_w, w_sum)

    canvas_w = int(max(960, max_row_w + pad_x * 2 + 60))
    body_h = sum(row_heights[r] for r in sorted_ranks) + max(0, len(sorted_ranks) - 1) * row_gap
    canvas_h = int(top_y + body_h + legend_h + 26)

    cur_y = top_y
    for r in sorted_ranks:
        items = ranks[r]
        rh = row_heights[r]
        total_w = row_widths[r]
        start_x = (canvas_w - total_w) / 2
        cx = start_x
        for idx_i, n in enumerate(items):
            if idx_i > 0:
                cx += row_gaps[r][idx_i - 1]
            nw, nh = node_sizes[n["id"]]
            ny = cur_y + (rh - nh) / 2
            node_pos[n["id"]] = (cx, ny, nw, nh)
            cx += nw
        cur_y += rh + row_gap

    subtitle = data.get("subtitle", "概念图 · 每条连线把两个概念连成一句完整的话")
    if blank:
        subtitle += " ｜ 挖空自测模式（先想出虚线槽里的关系词或概念）"
    parts = svg_header(canvas_w, canvas_h, theme, data["title"], subtitle)

    blanks_meta: List[dict] = []
    edges_svg: List[str] = []
    labels_svg: List[str] = []
    nodes_svg: List[str] = []

    def edge_style(kind: str) -> Tuple[str, str, str]:
        if kind == "contrast":
            return theme["edge_contrast"], ' stroke-dasharray="6,4"', "url(#arr-contrast)"
        if kind == "cross":
            return theme["edge_cross"], ' stroke-dasharray="7,4"', "url(#arr-cross)"
        return theme["edge_cause"], "", "url(#arr-cause)"

    # Track label centers to avoid overlapping
    placed_labels: List[Tuple[float, float, float, float]] = []

    for idx, e in enumerate(edges):
        sx, sy, sw, sh = node_pos[e["from"]]
        tx, ty, tw, th = node_pos[e["to"]]
        scx, scy = sx + sw / 2, sy + sh / 2
        tcx, tcy = tx + tw / 2, ty + th / 2
        s_rank = int(node_map[e["from"]].get("rank", 0))
        t_rank = int(node_map[e["to"]].get("rank", 0))
        kind = e.get("kind", "cause")
        color, dash, marker = edge_style(kind)

        # Compute smart anchors & quadratic curve
        curve_offset = float(e.get("curve", 0))
        if s_rank == t_rank:
            # Horizontal edge on same row
            if tcx > scx:
                x1, y1 = sx + sw, scy
                x2, y2 = tx, tcy
            else:
                x1, y1 = sx, scy
                x2, y2 = tx + tw, tcy
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + (0 if curve_offset == 0 else curve_offset)
            d = f"M {x1:.1f} {y1:.1f} Q {mx:.1f} {my:.1f}, {x2:.1f} {y2:.1f}"
            lx, ly = mx, (y1 + y2) / 2 * 0.5 + my * 0.5
        elif abs(t_rank - s_rank) == 1:
            if t_rank > s_rank:
                x1, y1 = scx, sy + sh
                x2, y2 = tcx, ty
            else:
                x1, y1 = scx, sy
                x2, y2 = tcx, ty + th
            ctrl_x = (x1 + x2) / 2 + curve_offset
            ctrl_y = (y1 + y2) / 2
            d = f"M {x1:.1f} {y1:.1f} Q {ctrl_x:.1f} {ctrl_y:.1f}, {x2:.1f} {y2:.1f}"
            # Bezier midpoint t=0.5 (or custom label_t)
            lt = float(e.get("label_t", 0.5))
            lx = (1 - lt) ** 2 * x1 + 2 * (1 - lt) * lt * ctrl_x + lt ** 2 * x2
            ly = (1 - lt) ** 2 * y1 + 2 * (1 - lt) * lt * ctrl_y + lt ** 2 * y2
        else:
            # Multi-rank cross link — arc cleanly along outer side or explicit curve
            side = e.get("side", "right" if scx >= canvas_w / 2 else "left")
            if side == "right":
                x1, y1 = sx + sw, scy
                x2, y2 = tx + tw, tcy
                ctrl_x = max(sx + sw, tx + tw) + (90 if curve_offset == 0 else curve_offset)
            else:
                x1, y1 = sx, scy
                x2, y2 = tx, tcy
                ctrl_x = min(sx, tx) - (90 if curve_offset == 0 else curve_offset)
            ctrl_y = (y1 + y2) / 2
            d = f"M {x1:.1f} {y1:.1f} Q {ctrl_x:.1f} {ctrl_y:.1f}, {x2:.1f} {y2:.1f}"
            lt = float(e.get("label_t", 0.5))
            lx = (1 - lt) ** 2 * x1 + 2 * (1 - lt) * lt * ctrl_x + lt ** 2 * x2
            ly = (1 - lt) ** 2 * y1 + 2 * (1 - lt) * lt * ctrl_y + lt ** 2 * y2

        edges_svg.append(
            f'<path data-gd-edge="{idx}" d="{d}" fill="none" stroke="{color}" stroke-width="2.1"{dash} marker-end="{marker}" opacity="0.9"/>'
        )

        # Label pill
        lbl = e["label"]
        is_blank = bool(blank and e.get("blank", False))
        eid = f"e-{idx}"
        shown = "？ 关系词" if (is_blank and interactive) else ("＿＿＿＿" if is_blank else lbl)
        if is_blank:
            blanks_meta.append({
                "id": eid,
                "kind": "edge",
                "answer": lbl,
                "hint": f"{node_map[e['from']]['label']} → ？ → {node_map[e['to']]['label']}",
            })
        pw = max(62.0, visual_len(shown) * 12.0 + 18.0)
        ph = 24.0
        # Slight vertical nudge if overlapping prior label
        for _ in range(5):
            overlap = any(abs(lx - px) < (pw + ppw) / 2 - 4 and abs(ly - py) < (ph + pph) / 2 - 2
                          for px, py, ppw, pph in placed_labels)
            if not overlap:
                break
            ly += 24
        placed_labels.append((lx, ly, pw, ph))

        pill_fill = theme["blank_fill"] if is_blank else "#ffffff"
        pill_stroke = theme["blank_stroke"] if is_blank else color
        pill_text = theme["blank_text"] if is_blank else color
        p_dash = ' stroke-dasharray="4,3"' if is_blank else ""
        cls = ' class="dg-edge-label dg-blank"' if is_blank else ' class="dg-edge-label"'
        data_attr = f' data-blank-id="{esc(eid)}" data-answer="{esc(lbl)}"' if (is_blank and interactive) else ""
        labels_svg.append(f'<g{cls}{data_attr} data-gd-edge="{idx}" data-slot-id="e-{idx}" data-slot-kind="edge">')
        labels_svg.append(
            f'  <rect x="{lx - pw/2:.1f}" y="{ly - ph/2:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="12" '
            f'fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="1.3"{p_dash}/>'
        )
        labels_svg.append(
            f'  <text class="dg-label" x="{lx:.1f}" y="{ly + 4.3:.1f}" text-anchor="middle" '
            f'font-family=\'{FONT_STACK}\' font-size="11.8" font-weight="600" fill="{pill_text}">{esc(shown)}</text>'
        )
        labels_svg.append("</g>")

    # Nodes on top
    for i, n in enumerate(nodes):
        x, y, w, h = node_pos[n["id"]]
        group = int(n.get("group", 0))
        is_root = bool(n.get("root", False))
        is_blank = bool(blank and n.get("blank", False))
        nid = f"n-{n['id']}"
        if is_blank:
            blanks_meta.append({"id": nid, "kind": "node", "answer": n["label"], "hint": n.get("sub", "核心概念")})
        if is_root and not is_blank:
            fill, stroke, tcol, scol = theme["root_fill"], theme["root_stroke"], theme["root_text"], "#dbeafe"
        elif is_blank:
            fill, stroke, tcol, scol = theme["blank_fill"], theme["blank_stroke"], theme["blank_text"], theme["muted"]
        else:
            p_fill, p_stroke, p_tcol = theme["palette"][group % len(theme["palette"])]
            fill, stroke, tcol, scol = p_fill, p_stroke, p_tcol, theme["muted"]
        draw_node_box(
            nodes_svg, x, y, w, h,
            n["label"], n.get("sub", ""),
            fill, stroke, tcol, scol, theme,
            is_blank=is_blank,
            interactive_id=nid if (is_blank and interactive) else "",
            font_size=14.5 if is_root else 13.5,
            rx=14 if is_root else 12,
            extra_attr=(
                f' data-gd-node="{esc(n["id"])}" data-slot-id="n-{esc(n["id"])}"'
                f' data-slot-kind="node" data-cx="{x + w/2:.1f}" data-cy="{y + h/2:.1f}"'
            ),
        )

    parts.extend(edges_svg)
    parts.extend(nodes_svg)
    parts.extend(labels_svg)

    # Legend bar
    ly_bar = canvas_h - 22
    parts.append(f'<line x1="34" y1="{ly_bar - 4}" x2="62" y2="{ly_bar - 4}" stroke="{theme["edge_cause"]}" stroke-width="2.2"/>')
    parts.append(f'<text x="68" y="{ly_bar}" font-family=\'{FONT_STACK}\' font-size="11.5" fill="{theme["muted"]}">因果 / 决定 / 包含</text>')
    parts.append(f'<line x1="192" y1="{ly_bar - 4}" x2="220" y2="{ly_bar - 4}" stroke="{theme["edge_contrast"]}" stroke-width="2.2" stroke-dasharray="5,4"/>')
    parts.append(f'<text x="226" y="{ly_bar}" font-family=\'{FONT_STACK}\' font-size="11.5" fill="{theme["muted"]}">易混对照</text>')
    parts.append(f'<line x1="302" y1="{ly_bar - 4}" x2="330" y2="{ly_bar - 4}" stroke="{theme["edge_cross"]}" stroke-width="2.2" stroke-dasharray="6,4"/>')
    parts.append(f'<text x="336" y="{ly_bar}" font-family=\'{FONT_STACK}\' font-size="11.5" fill="{theme["muted"]}">跨枝对照（易错必查）</text>')
    parts.append(f'<text x="{canvas_w - 34}" y="{ly_bar}" text-anchor="end" font-family=\'{FONT_STACK}\' font-size="11.5" fill="{theme["subtle"]}">SmartNote · 概念图</text>')
    parts.append("</svg>")
    return "\n".join(parts), blanks_meta


def to_mermaid(data: dict) -> str:
    lines = ["```mermaid"]
    if data["mode"] == "structure":
        lines.append("flowchart LR")
        root = data["root"]
        lines.append(f'  ROOT["{root["label"]}"]')
        for i, b in enumerate(root.get("children", [])):
            bid = f"B{i+1}"
            lines.append(f'  {bid}["{b["label"]}"]')
            lines.append(f'  ROOT --> {bid}')
            for j, leaf in enumerate(b.get("children", [])):
                lid = f"L{i+1}_{j+1}"
                lbl = leaf["label"] + (f'（{leaf["sub"]}）' if leaf.get("sub") else "")
                lines.append(f'  {lid}["{lbl}"]')
                lines.append(f'  {bid} --> {lid}')
    else:
        lines.append("flowchart TD")
        for n in data["nodes"]:
            safe_id = re.sub(r"[^A-Za-z0-9_]", "_", n["id"])
            lbl = n["label"].replace('"', "'")
            if n.get("root"):
                lines.append(f'  {safe_id}(("{lbl}"))')
            else:
                lines.append(f'  {safe_id}["{lbl}"]')
        for e in data["edges"]:
            u = re.sub(r"[^A-Za-z0-9_]", "_", e["from"])
            v = re.sub(r"[^A-Za-z0-9_]", "_", e["to"])
            lbl = e["label"].replace('"', "'")
            arrow = "-.->" if e.get("kind") in ("contrast", "cross") else "-->"
            lines.append(f'  {u} {arrow}|"{lbl}"| {v}')
    lines.append("```")
    return "\n".join(lines)


def build_guide_md(data: dict) -> str:
    lines = [
        f"# {data['title']} · 白纸陪画脚本（先节点、后关系 · 1 问 1 步）",
        "",
        "> 使用约定：家长或 Agent 陪孩子亲手在白纸上画图时，**严禁提前亮出完整图或预设骨架**；每次只问 1 个问题、只走 1 步，等孩子回应后再发下一步。",
        "",
    ]
    construct = data.get("construct")
    if construct and data.get("mode") == "concept":
        nmap = {n["id"]: n for n in data["nodes"]}
        lines.append("## 阶段 1：概念海采（只列节点，不画线、不给框架）")
        lines.append("")
        lines.append(f"- **起手问法**：{construct.get('pool_prompt', '先合上书，把你脑海里本章有关的物理量、规律和典型现象随手列在白纸左侧（不限顺序）。')}")
        lines.append("- **情境钓词追问库（仅当孩子漏了对应概念时，每次只挑 1 句追问，绝不直接报答案）**：")
        for n in data["nodes"]:
            probe = n.get("probe_q") or f"还有哪个与「{n.get('sub') or n['label']}」直接相关的核心概念？"
            lines.append(f"  - 漏掉 `{n['label']}` 时问：{probe}")
        if construct.get("distractors"):
            lines.append("- **干扰词边界说明（孩子误写相邻章节概念时用 1 句话划界）**：")
            for d in construct["distractors"]:
                lines.append(f"  - `{d['label']}`：{d['reason']}")
        lines.append("")
        lines.append("## 阶段 2：概念归类与排辈分（从孩子自己列的词里定层级）")
        lines.append("")
        lines.append("- **第 1 问（找总开关）**：盯着你刚才列出的这堆词，如果只能挑 **1 个词放最顶上当总开关**（它不变，后面一切都不会发生），你会选谁？")
        lines.append("- **第 2 问（分阵营定层）**：剩下的词如果分成 2 层（核心物理量/基本定律 vs 方向/受力/应用现象），你会怎么排？先用铅笔抄到白纸主区，**此时仍不画箭头**。")
        lines.append("")
        lines.append("## 阶段 3：两两造句连线（先定箭头方向，再写关系连词）")
        lines.append("")
        lines.append("- **追问模板**：每次只抓孩子排好的相邻 2 个词问：“在【A】和【B】之间画箭头，从谁指向谁？线上必须写清什么条件或规律，这句话才严谨？”")
        for e in data["edges"]:
            if e.get("kind") == "cross":
                continue
            u_lbl = nmap[e["from"]]["label"]
            v_lbl = nmap[e["to"]]["label"]
            lines.append(f"  - `{u_lbl}` → `{v_lbl}`（参考关系词：`{e['label']}`；判据：{e.get('criterion', '')}）")
        lines.append("")
        lines.append("## 阶段 4：跨枝整合 ＋ 拍照对勘（元认知复盘）")
        lines.append("")
        lines.append("- **跨枝追问**：主干连完后，在不同分支之间找 1–2 处相通或易混联系，拉一条虚线写上辨析词：")
        for e in data["edges"]:
            if e.get("kind") != "cross":
                continue
            u_lbl = nmap[e["from"]]["label"]
            v_lbl = nmap[e["to"]]["label"]
            lines.append(f"  - 跨枝边 `{u_lbl}` -.-> `{v_lbl}`（参考关系词：`{e['label']}`；判据：{e.get('criterion', '')}）")
        lines.append("- **拍照核验收尾**：孩子画完拍照上传后，先肯定其合理构图，再逐条核查「漏词 / 方向 / 漏条件 / 跨枝」，最后亮出参考图请孩子自己总结“哪条关系是我一开始最容易忽略的”。")
        lines.append("")
        return "\n".join(lines)

    guide = data.get("guide_steps", [])
    if guide:
        for i, st in enumerate(guide, 1):
            lines.append(f"## 第 {i} 步：{st['title']}")
            lines.append("")
            lines.append(f"- **只问这一句**：{st['q']}")
            if st.get("options"):
                lines.append("- **可选提示（降低输入门槛）**：")
                for opt in st["options"]:
                    lines.append(f"  - {opt}")
            lines.append(f"- **画纸动作**：{st['action']}")
            lines.append(f"- **核对参考**：{st['check']}")
            lines.append("")
    else:
        lines.append("（未提供自定义 `guide_steps`，请按默认四拍：概念海采 → 定层归类 → 两两连线造句 → 跨枝对勘。）")
    return "\n".join(lines)


def scope_svg_defs(svg_str: str, prefix: str) -> str:
    """Namespace <defs> IDs (filter/marker) so multiple inline SVGs in tabs never collide when one is display:none."""
    for def_id in ("cardShadow", "arr-cause", "arr-contrast", "arr-cross"):
        svg_str = svg_str.replace(f'id="{def_id}"', f'id="{prefix}-{def_id}"')
        svg_str = svg_str.replace(f'url(#{def_id})', f'url(#{prefix}-{def_id})')
    return svg_str


def inject_svg_zoom_lightbox(html_str: str, theme: dict, file_id: str) -> str:
    """Attach zero-CDN inline SVG zoom (-/100%/+) and fullscreen lightbox viewer to every diagram stage."""
    zoom_css = f"""
  /* Diagram zoom bar & fullscreen lightbox */
  .svg-zoom-bar {{
    display: flex; align-items: center; justify-content: flex-end; gap: 6px;
    flex-wrap: wrap; margin-bottom: 8px;
  }}
  .svg-zoom-btn {{
    cursor: pointer; border-radius: 7px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 4px 9px; font-size: 12px;
    font-family: inherit; line-height: 1.3;
  }}
  .svg-zoom-btn:hover {{ border-color: {theme["edge_cause"]}; color: {theme["edge_cause"]}; background: #f8fafc; }}
  .svg-zoom-pct {{ font-size: 12px; color: {theme["muted"]}; min-width: 42px; text-align: center; font-weight: 600; }}
  .svg-lbx {{
    position: fixed; inset: 0; z-index: 9999; background: rgba(15, 23, 42, 0.78);
    display: flex; flex-direction: column; padding: 18px;
  }}
  .svg-lbx.hidden {{ display: none !important; }}
  .svg-lbx-bar {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    background: #fff; border-radius: 12px; padding: 8px 14px; margin-bottom: 12px;
  }}
  .svg-lbx-body {{
    flex: 1; overflow: auto; background: #fff; border-radius: 14px; padding: 16px;
    display: flex; align-items: flex-start; justify-content: center;
  }}
  .svg-lbx-body svg {{ display: block; height: auto; }}
  @media print {{
    .svg-zoom-bar, .svg-lbx {{ display: none !important; }}
  }}
"""
    zoom_html_js = f"""
<div id="svgLightbox" class="svg-lbx hidden" role="dialog" aria-modal="true" aria-label="全屏放大查看图示">
  <div class="svg-lbx-bar">
    <b style="font-size:14px;">全屏高清放大查看（矢量无损缩放）</b>
    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
      <button type="button" class="svg-zoom-btn" id="lbxZoomOut">－ 缩小</button>
      <span class="svg-zoom-pct" id="lbxZoomPct">100%</span>
      <button type="button" class="svg-zoom-btn" id="lbxZoomIn">＋ 放大</button>
      <button type="button" class="svg-zoom-btn" id="lbxZoomReset">还原</button>
      <button type="button" class="svg-zoom-btn" id="lbxExportSvg">导出高清 SVG</button>
      <button type="button" class="svg-zoom-btn" id="lbxClose" style="background:{theme["edge_cause"]};color:#fff;border-color:{theme["edge_cause"]};">关闭 (Esc)</button>
    </div>
  </div>
  <div class="svg-lbx-body" id="lbxBody"></div>
</div>
<script>
(function() {{
  var STEPS_PCT = [75, 100, 125, 150, 180, 220];
  var lbx = document.getElementById('svgLightbox');
  var lbxBody = document.getElementById('lbxBody');
  var lbxPctEl = document.getElementById('lbxZoomPct');
  var lbxPct = 100;
  var lbxRawSvg = '';

  function findActiveSvg(stage) {{
    var svgs = stage.querySelectorAll('svg');
    for (var i = 0; i < svgs.length; i++) {{
      var p = svgs[i].parentElement;
      if (!p || !p.classList || !p.classList.contains('hidden')) return svgs[i];
    }}
    return svgs[0] || null;
  }}

  function applyZoom(svg, pct) {{
    if (!svg) return;
    svg.style.width = pct + '%';
    svg.style.minWidth = pct > 100 ? '0' : '';
    svg.style.maxWidth = 'none';
  }}

  function scopeLbxSvg(raw) {{
    return raw.replace(/id="([a-zA-Z0-9_-]+)"/g, function(m, id) {{
      if (/^(cardShadow|arr-cause|arr-contrast|arr-cross)$/.test(id) || /^[a-z]+-(cardShadow|arr-cause|arr-contrast|arr-cross)$/.test(id)) {{
        return 'id="lbx-' + id + '"';
      }}
      return m;
    }}).replace(/url\\(#([a-zA-Z0-9_-]+)\\)/g, function(m, id) {{
      if (/^(cardShadow|arr-cause|arr-contrast|arr-cross)$/.test(id) || /^[a-z]+-(cardShadow|arr-cause|arr-contrast|arr-cross)$/.test(id)) {{
        return 'url(#lbx-' + id + ')';
      }}
      return m;
    }});
  }}

  function openLightbox(svg) {{
    if (!svg || !lbx || !lbxBody) return;
    var raw = svg.outerHTML || '';
    lbxRawSvg = raw;
    lbxPct = 100;
    lbxBody.innerHTML = scopeLbxSvg(raw);
    var cloned = lbxBody.querySelector('svg');
    if (cloned) {{
      cloned.removeAttribute('id');
      cloned.style.width = '100%';
      cloned.style.maxWidth = '1280px';
    }}
    if (lbxPctEl) lbxPctEl.textContent = '100%';
    lbx.classList.remove('hidden');
  }}

  function setLbxZoom(pct) {{
    lbxPct = pct;
    var cloned = lbxBody ? lbxBody.querySelector('svg') : null;
    if (cloned) {{
      cloned.style.width = pct + '%';
      cloned.style.maxWidth = pct > 100 ? 'none' : '1280px';
    }}
    if (lbxPctEl) lbxPctEl.textContent = pct + '%';
  }}

  function stepPct(cur, delta) {{
    var idx = STEPS_PCT.indexOf(cur);
    if (idx === -1) idx = 1;
    var next = Math.max(0, Math.min(STEPS_PCT.length - 1, idx + delta));
    return STEPS_PCT[next];
  }}

  document.querySelectorAll('.stage').forEach(function(stage) {{
    if (!stage.querySelector('svg')) return;
    var curPct = 100;
    var bar = document.createElement('div');
    bar.className = 'svg-zoom-bar';
    bar.innerHTML =
      '<button type="button" class="svg-zoom-btn" data-zact="out">－</button>'
      + '<span class="svg-zoom-pct" data-zpct="1">100%</span>'
      + '<button type="button" class="svg-zoom-btn" data-zact="in">＋</button>'
      + '<button type="button" class="svg-zoom-btn" data-zact="reset">还原</button>'
      + '<button type="button" class="svg-zoom-btn" data-zact="full">全屏放大看图</button>';
    stage.insertBefore(bar, stage.firstChild);
    var pctSpan = bar.querySelector('[data-zpct]');
    bar.querySelectorAll('[data-zact]').forEach(function(btn) {{
      btn.addEventListener('click', function() {{
        var act = btn.getAttribute('data-zact');
        var svg = findActiveSvg(stage);
        if (act === 'full') {{ openLightbox(svg); return; }}
        if (act === 'out') curPct = stepPct(curPct, -1);
        else if (act === 'in') curPct = stepPct(curPct, 1);
        else curPct = 100;
        stage.querySelectorAll('svg').forEach(function(s) {{ applyZoom(s, curPct); }});
        if (pctSpan) pctSpan.textContent = curPct + '%';
      }});
    }});
  }});

  var bOut = document.getElementById('lbxZoomOut');
  var bIn = document.getElementById('lbxZoomIn');
  var bReset = document.getElementById('lbxZoomReset');
  var bExp = document.getElementById('lbxExportSvg');
  var bClose = document.getElementById('lbxClose');
  if (bOut) bOut.addEventListener('click', function() {{ setLbxZoom(stepPct(lbxPct, -1)); }});
  if (bIn) bIn.addEventListener('click', function() {{ setLbxZoom(stepPct(lbxPct, 1)); }});
  if (bReset) bReset.addEventListener('click', function() {{ setLbxZoom(100); }});
  if (bClose) bClose.addEventListener('click', function() {{ lbx.classList.add('hidden'); }});
  if (lbx) lbx.addEventListener('click', function(ev) {{ if (ev.target === lbx) lbx.classList.add('hidden'); }});
  if (bExp) bExp.addEventListener('click', function() {{
    if (!lbxRawSvg) return;
    var blob = new Blob([lbxRawSvg], {{ type: 'image/svg+xml;charset=utf-8' }});
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = '{esc(file_id)}_zoom.svg';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function() {{ URL.revokeObjectURL(url); }}, 500);
  }});
  if (typeof window !== 'undefined' && window.addEventListener) {{
    window.addEventListener('keydown', function(ev) {{
      if (ev.key === 'Escape' && lbx && !lbx.classList.contains('hidden')) lbx.classList.add('hidden');
    }});
  }}
}})();
</script>
"""
    html_str = html_str.replace("</style>", zoom_css + "\n</style>", 1)
    html_str = html_str.replace("</body>", zoom_html_js + "\n</body>", 1)
    return html_str


def build_interactive_html(data: dict, full_svg: str, blank_svg: str, blanks_meta: List[dict], theme_name: str) -> str:
    theme = THEMES[theme_name]
    title = data["title"]
    blank_svg = scope_svg_defs(blank_svg, "iblk")
    full_svg = scope_svg_defs(full_svg, "iful")
    props_html = ""
    if data["mode"] == "concept":
        nmap = {n["id"]: n["label"] for n in data["nodes"]}
        items = []
        for e in data["edges"]:
            items.append(
                f'<li><b>{esc(nmap[e["from"]])}</b>'
                f' <span class="p-rel">— {esc(e["label"])} →</span> '
                f'<b>{esc(nmap[e["to"]])}</b></li>'
            )
        props_html = '<details class="props"><summary>核对全部核心命题（共 ' + str(len(items)) + ' 条）</summary><ul>' + "".join(items) + '</ul></details>'

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · SmartNote 图示自测卡</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 24px; background: {theme["bg"]}; color: {theme["ink"]};
    font-family: {FONT_STACK}; line-height: 1.5;
  }}
  .wrap {{ max-width: 1120px; margin: 0 auto; }}
  .toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; margin-bottom: 16px; padding: 12px 16px;
    background: #ffffff; border: 1px solid {theme["border"]}; border-radius: 12px;
  }}
  .toolbar-left b {{ font-size: 15px; }}
  .toolbar-left .hint {{ font-size: 12.5px; color: {theme["muted"]}; margin-left: 8px; }}
  .btns {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  button {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 6px 12px; font-size: 13px;
    font-family: inherit;
  }}
  button.primary {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]};
  }}
  .stage {{
    background: #fff; border-radius: 16px; padding: 8px;
    border: 1px solid {theme["border"]}; overflow-x: auto;
  }}
  .stage svg {{ display: block; width: 100%; height: auto; min-width: 720px; }}
  .dg-blank {{ cursor: pointer; }}
  .dg-blank.revealed rect {{ fill: #ecfdf5; stroke: #059669; stroke-dasharray: none; }}
  .dg-blank.revealed text {{ fill: #065f46; }}
  .hidden {{ display: none; }}
  .status {{ font-size: 12.5px; color: {theme["muted"]}; margin-top: 10px; }}
  details.props {{
    margin-top: 14px; background: #fff; border: 1px solid {theme["border"]};
    border-radius: 12px; padding: 10px 16px; font-size: 13.5px;
  }}
  details.props summary {{ cursor: pointer; font-weight: 600; }}
  details.props ul {{ margin: 8px 0 2px; padding-left: 20px; }}
  details.props li {{ margin: 4px 0; }}
  .p-rel {{ color: {theme["edge_cause"]}; font-weight: 600; }}
  @media print {{
    body {{ padding: 0; background: #fff; }}
    .toolbar, .status, details.props {{ display: none; }}
    .stage {{ border: none; padding: 0; }}
    .stage svg {{ min-width: 0; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="toolbar">
    <div class="toolbar-left">
      <b>{esc(title)}</b>
      <span class="hint">挖空自测模式点击虚线框逐个核对</span>
    </div>
    <div class="btns">
      <button type="button" id="btnBlank" class="primary">挖空自测（{len(blanks_meta)} 处）</button>
      <button type="button" id="btnFull">完整参照图</button>
      <button type="button" id="btnRevealAll">全部揭晓</button>
      <button type="button" id="btnReset">重新遮蔽</button>
    </div>
  </div>
  <div class="stage">
    <div id="viewBlank">{blank_svg}</div>
    <div id="viewFull" class="hidden">{full_svg}</div>
  </div>
  <div class="status" id="statusBar">已核对：0 / {len(blanks_meta)}</div>
  {props_html}
</div>
<script>
(function() {{
  var total = {len(blanks_meta)};
  var btnBlank = document.getElementById('btnBlank');
  var btnFull = document.getElementById('btnFull');
  var btnRevealAll = document.getElementById('btnRevealAll');
  var btnReset = document.getElementById('btnReset');
  var viewBlank = document.getElementById('viewBlank');
  var viewFull = document.getElementById('viewFull');
  var statusBar = document.getElementById('statusBar');

  function updateCount() {{
    var done = viewBlank.querySelectorAll('.dg-blank.revealed').length;
    statusBar.textContent = '已核对：' + done + ' / ' + total + (done === total && total > 0 ? '（全部完成！）' : '');
  }}

  function setMode(isBlank) {{
    viewBlank.classList.toggle('hidden', !isBlank);
    viewFull.classList.toggle('hidden', isBlank);
    btnBlank.classList.toggle('primary', isBlank);
    btnFull.classList.toggle('primary', !isBlank);
  }}

  viewBlank.querySelectorAll('.dg-blank').forEach(function(el) {{
    el.addEventListener('click', function() {{
      var ans = el.getAttribute('data-answer') || '';
      var t = el.querySelector('.dg-label');
      if (!el.classList.contains('revealed')) {{
        el.classList.add('revealed');
        if (t) t.textContent = ans;
      }} else {{
        el.classList.remove('revealed');
        if (t) t.textContent = el.classList.contains('dg-edge-label') ? '？ 关系词' : '？ 点击填入';
      }}
      updateCount();
    }});
  }});

  btnBlank.addEventListener('click', function() {{ setMode(true); }});
  btnFull.addEventListener('click', function() {{ setMode(false); }});
  btnRevealAll.addEventListener('click', function() {{
    setMode(true);
    viewBlank.querySelectorAll('.dg-blank').forEach(function(el) {{
      el.classList.add('revealed');
      var t = el.querySelector('.dg-label');
      if (t) t.textContent = el.getAttribute('data-answer') || '';
    }});
    updateCount();
  }});
  btnReset.addEventListener('click', function() {{
    setMode(true);
    viewBlank.querySelectorAll('.dg-blank').forEach(function(el) {{
      el.classList.remove('revealed');
      var t = el.querySelector('.dg-label');
      if (t) t.textContent = el.classList.contains('dg-edge-label') ? '？ 关系词' : '？ 点击填入';
    }});
    updateCount();
  }});
}})();
</script>
</body>
</html>
"""


def validate_build_steps(data: dict) -> None:
    steps = data.get("build_steps")
    if not steps:
        return
    if data.get("mode") != "concept":
        raise ValueError("build_steps currently supports 'concept' mode only")
    node_ids = {n["id"] for n in data["nodes"]}
    n_edges = len(data["edges"])
    for idx, st in enumerate(steps, 1):
        if not st.get("title") or not st.get("q"):
            raise ValueError(f"build_steps[{idx}] missing title or q")
        opts = st.get("options", [])
        if len(opts) < 2 or not any(o.get("ok") for o in opts):
            raise ValueError(f"build_steps[{idx}] must have >=2 options and >=1 ok=true")
        for nid in st.get("reveal_nodes", []):
            if nid not in node_ids:
                raise ValueError(f"build_steps[{idx}] unknown reveal_node: {nid}")
        for ei in st.get("reveal_edges", []):
            if not (0 <= ei < n_edges):
                raise ValueError(f"build_steps[{idx}] reveal_edge index out of range: {ei}")


def build_blank_levels(data: dict) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    """Build v0.3 3-tier scaffolding levels (L1 links / L2 hubs+links / L3 root-only full rebuild)."""
    nodes = data["nodes"]
    edges = data["edges"]
    nmap = {n["id"]: n for n in nodes}
    deg: Dict[str, int] = {n["id"]: 0 for n in nodes}
    for e in edges:
        deg[e["from"]] += 1
        deg[e["to"]] += 1

    all_node_labels = [n["label"] for n in nodes if not n.get("root")]
    all_edge_labels = [e["label"] for e in edges]

    slots: Dict[str, dict] = {}
    for n in nodes:
        sid = f"n-{n['id']}"
        d_list = list(n.get("distractors", []))
        for cand in all_node_labels:
            if len(d_list) >= 2:
                break
            if cand != n["label"] and cand not in d_list:
                d_list.append(cand)
        in_raw = [{"from": e["from"], "edge": f"e-{i}"} for i, e in enumerate(edges) if e["to"] == n["id"]]
        out_raw = [{"to": e["to"], "edge": f"e-{i}"} for i, e in enumerate(edges) if e["from"] == n["id"]]
        slots[sid] = {
            "id": sid,
            "kind": "node",
            "answer": n["label"],
            "sub": n.get("sub", ""),
            "rank": int(n.get("rank", 0)) + 1,
            "is_root": bool(n.get("root", False)),
            "degree": deg[n["id"]],
            "in_refs": in_raw[:2],
            "out_refs": out_raw[:2],
            "distractors": d_list[:2],
            "criterion": n.get("criterion", f"结合上下游关系验证：该位置概念核心特征为「{n.get('sub') or n['label']}」。"),
        }

    for idx, e in enumerate(edges):
        sid = f"e-{idx}"
        d_list = list(e.get("distractors", []))
        for cand in all_edge_labels:
            if len(d_list) >= 2:
                break
            if cand != e["label"] and cand not in d_list:
                d_list.append(cand)
        u_lbl = nmap[e["from"]]["label"]
        v_lbl = nmap[e["to"]]["label"]
        slots[sid] = {
            "id": sid,
            "kind": "edge",
            "answer": e["label"],
            "sub": "",
            "from_id": f"n-{e['from']}",
            "to_id": f"n-{e['to']}",
            "is_root": False,
            "degree": 1,
            "edge_kind": e.get("kind", "cause"),
            "distractors": d_list[:2],
            "criterion": e.get("criterion", f"把关系词放进整句读一遍：「{u_lbl} {e['label']} {v_lbl}」必须逻辑严密。"),
        }

    l1_ids = [f"e-{i}" for i in range(len(edges))]
    l2_node_ids = [
        f"n-{n['id']}" for n in nodes
        if not n.get("root") and (n.get("hub") or deg[n["id"]] >= 3 or n.get("blank") or int(n.get("rank", 0)) == 1)
    ]
    # Keep at least 1 non-root endpoint visible in L2 when possible so contextual constraints exist
    if len(l2_node_ids) >= len([n for n in nodes if not n.get("root")]) and len(l2_node_ids) > 2:
        l2_node_ids = l2_node_ids[:-1]
    l2_ids = l2_node_ids + l1_ids
    l3_ids = [f"n-{n['id']}" for n in nodes if not n.get("root")] + l1_ids

    levels = {
        "L1": {
            "short": "第 1 档",
            "name": "第 1 档 · 练关系词",
            "desc": "保留全部概念，专门练每条连线上的关系词（提供 3 个参考词）",
            "mode": "choice",
            "ids": l1_ids,
        },
        "L2": {
            "short": "第 2 档",
            "name": "第 2 档 · 概念＋关系",
            "desc": "根据前后连线关系，同时补出中间概念和关系词（提供 3 个参考词）",
            "mode": "choice",
            "ids": l2_ids,
        },
        "L3": {
            "short": "第 3 档",
            "name": "第 3 档 · 全图默想重建",
            "desc": "不给参考词，只留最顶 1 个起点，先默想再翻开核对，没想起来的标红重测",
            "mode": "recall",
            "ids": l3_ids,
        },
    }
    return slots, levels


def build_guided_draw_html(
    data: dict, full_svg: str, blank_svg_inter: str, blanks_meta: List[dict], theme_name: str
) -> str:
    theme = THEMES[theme_name]
    title = data["title"]
    teacher = data.get("teacher", "学科老师")
    steps = data["build_steps"]
    total_nodes = len(data["nodes"])
    total_edges = len(data["edges"])
    slots_dict, levels_dict = build_blank_levels(data)

    # Prepare uniquely scoped SVGs so hidden tabs never break filter/marker paint servers
    guided_svg = scope_svg_defs(full_svg.replace("<svg ", '<svg id="guidedSvg" ', 1), "gdraw")
    dynamic_blank_svg = scope_svg_defs(full_svg.replace("<svg ", '<svg id="blankSvg" ', 1), "gblk")
    full_svg_tab = scope_svg_defs(full_svg, "gful")
    # Append a gentle centered placeholder text inside guided SVG (hidden once drawing starts)
    placeholder_g = (
        '<g id="gdPlaceholder" class="gd-placeholder">'
        f'  <rect x="260" y="185" width="440" height="120" rx="18" fill="#ffffff" stroke="{theme["line"]}" stroke-width="2" stroke-dasharray="8,6"/>'
        f'  <text x="480" y="236" text-anchor="middle" font-family=\'{FONT_STACK}\' font-size="16" font-weight="700" fill="{theme["muted"]}">画布已就绪 · 跟着右侧老师一步一步画</text>'
        f'  <text x="480" y="266" text-anchor="middle" font-family=\'{FONT_STACK}\' font-size="13" fill="{theme["subtle"]}">每次只答 1 个问题，答对就当场长出节点和关系连线</text>'
        '</g></svg>'
    )
    # Match viewBox center nicely for placeholder
    vb_m = re.search(r'viewBox="0 0 (\d+) (\d+)"', guided_svg)
    if vb_m:
        vw, vh = int(vb_m.group(1)), int(vb_m.group(2))
        pw, ph = 460, 124
        px, py = (vw - pw) / 2, (vh - ph) / 2 + 12
        placeholder_g = (
            '<g id="gdPlaceholder" class="gd-placeholder">'
            f'  <rect x="{px:.1f}" y="{py:.1f}" width="{pw}" height="{ph}" rx="18" fill="#ffffff" stroke="{theme["line"]}" stroke-width="2" stroke-dasharray="8,6"/>'
            f'  <text x="{vw/2:.1f}" y="{py + 52:.1f}" text-anchor="middle" font-family=\'{FONT_STACK}\' font-size="16.5" font-weight="700" fill="{theme["muted"]}">画布已就绪 · 跟着右侧{esc(teacher)}一步步画</text>'
            f'  <text x="{vw/2:.1f}" y="{py + 84:.1f}" text-anchor="middle" font-family=\'{FONT_STACK}\' font-size="13" fill="{theme["subtle"]}">每次只问 1 个问题，选对就当场长出节点与关系连线</text>'
            '</g></svg>'
        )
    guided_svg = guided_svg.replace("</svg>", placeholder_g, 1)

    nmap = {n["id"]: n["label"] for n in data["nodes"]}
    props_items = "".join(
        f'<li><b>{esc(nmap[e["from"]])}</b> <span class="p-rel">— {esc(e["label"])} →</span> <b>{esc(nmap[e["to"]])}</b></li>'
        for e in data["edges"]
    )
    steps_json = json.dumps(steps, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · 一步步引导画图</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: {theme["bg"]}; color: {theme["ink"]};
    font-family: {FONT_STACK}; line-height: 1.5;
  }}
  .topbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding: 12px 20px; background: #fff;
    border-bottom: 1px solid {theme["border"]};
  }}
  .topbar-title {{ font-size: 15.5px; font-weight: 700; }}
  .topbar-sub {{ font-size: 12px; color: {theme["muted"]}; margin-left: 8px; }}
  .tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .tab-btn {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 6px 12px; font-size: 13px;
    font-family: inherit;
  }}
  .tab-btn.active {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]};
    font-weight: 600;
  }}
  .main-grid {{
    display: grid; grid-template-columns: minmax(0, 1fr) 360px;
    gap: 16px; max-width: 1420px; margin: 16px auto; padding: 0 16px 24px;
    align-items: start;
  }}
  .single-wrap {{ max-width: 1180px; margin: 16px auto; padding: 0 16px 24px; }}
  .stage {{
    background: #fff; border-radius: 16px; padding: 10px;
    border: 1px solid {theme["border"]}; overflow-x: auto;
  }}
  .stage svg {{ display: block; width: 100%; height: auto; min-width: 680px; }}
  .canvas-meta {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px; margin-top: 10px; font-size: 12.5px; color: {theme["muted"]};
    padding: 0 4px;
  }}
  /* Guided reveal states */
  #guidedSvg [data-gd-node],
  #guidedSvg [data-gd-edge] {{
    opacity: 0;
    transition: opacity 0.45s ease;
    pointer-events: none;
  }}
  #guidedSvg .is-drawn {{
    opacity: 1 !important;
    pointer-events: auto;
  }}
  #guidedSvg .gd-placeholder {{ transition: opacity 0.35s ease; }}
  #guidedSvg .gd-placeholder.is-hidden {{ opacity: 0; pointer-events: none; }}
  /* Right coach panel */
  .coach {{
    background: #fff; border: 1px solid {theme["border"]}; border-radius: 16px;
    padding: 16px; position: sticky; top: 16px;
  }}
  .coach-hd {{
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px solid {theme["border"]};
  }}
  .coach-hd b {{ font-size: 14.5px; color: {theme["edge_cause"]}; }}
  .dots {{ display: flex; gap: 6px; }}
  .dot {{
    width: 22px; height: 22px; border-radius: 50%; font-size: 11.5px;
    display: inline-flex; align-items: center; justify-content: center;
    background: #f1f5f9; color: {theme["muted"]}; font-weight: 600;
  }}
  .dot.cur {{ background: {theme["edge_cause"]}; color: #fff; }}
  .dot.done {{ background: #dcfce7; color: #166534; }}
  .step-badge {{
    display: inline-block; font-size: 12px; font-weight: 600;
    color: {theme["edge_cause"]}; background: #eff6ff;
    padding: 3px 9px; border-radius: 999px; margin-bottom: 8px;
  }}
  .step-q {{ font-size: 14.5px; font-weight: 600; margin: 4px 0 12px; line-height: 1.55; }}
  .opt-list {{ display: flex; flex-direction: column; gap: 8px; }}
  .opt-btn {{
    text-align: left; cursor: pointer; padding: 10px 12px; border-radius: 10px;
    border: 1px solid {theme["line"]}; background: #fff; color: {theme["ink"]};
    font-size: 13.5px; line-height: 1.45; font-family: inherit;
    transition: border-color 0.15s, background 0.15s;
  }}
  .opt-btn:hover:not(:disabled) {{ border-color: {theme["edge_cause"]}; background: #f8fafc; }}
  .opt-btn.ok {{ border-color: #059669; background: #ecfdf5; color: #065f46; font-weight: 600; }}
  .opt-btn.bad {{ border-color: #d97706; background: #fffbeb; color: #92400e; }}
  .opt-btn:disabled {{ cursor: default; opacity: 0.92; }}
  .fb-box {{
    margin-top: 12px; padding: 10px 12px; border-radius: 10px; font-size: 13px;
    line-height: 1.5; border: 1px solid {theme["border"]}; background: #f8fafc;
  }}
  .fb-box.ok {{ background: #ecfdf5; border-color: #6ee7b7; color: #065f46; }}
  .fb-box.bad {{ background: #fffbeb; border-color: #fcd34d; color: #92400e; }}
  .hint-box {{
    margin-top: 10px; padding: 9px 12px; border-radius: 10px; font-size: 12.8px;
    background: #eff6ff; border: 1px dashed #93c5fd; color: #1e40af;
  }}
  .coach-actions {{
    margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center;
  }}
  .btn {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 7px 12px; font-size: 13px;
    font-family: inherit;
  }}
  .btn.primary {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]};
    font-weight: 600;
  }}
  .btn.ghost {{ border-style: dashed; color: {theme["muted"]}; font-size: 12.5px; }}
  .finish-card {{
    background: #ecfdf5; border: 1px solid #6ee7b7; border-radius: 12px;
    padding: 14px; color: #065f46;
  }}
  .finish-card b {{ font-size: 15px; display: block; margin-bottom: 6px; }}
  .finish-card p {{ font-size: 13px; margin: 0 0 12px; }}
  /* Blank interactive tab (3-level recall) */
  .lvl-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px; margin-bottom: 12px; padding: 10px 14px;
    background: #fff; border: 1px solid {theme["border"]}; border-radius: 12px;
  }}
  .lvl-btns {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .lvl-btn {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 6px 11px; font-size: 12.8px;
    font-family: inherit;
  }}
  .lvl-btn.active {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]}; font-weight: 600;
  }}
  .lvl-desc {{ font-size: 12.5px; color: {theme["muted"]}; margin-top: 6px; width: 100%; }}
  #blankSvg .slot-masked {{ cursor: pointer; }}
  #blankSvg .slot-masked rect {{
    fill: {theme["blank_fill"]} !important; stroke: {theme["blank_stroke"]} !important;
    stroke-dasharray: 5,4 !important; stroke-width: 1.9 !important;
  }}
  #blankSvg .slot-masked .dg-label {{ fill: {theme["blank_text"]} !important; }}
  #blankSvg .slot-masked .dg-sub,
  #blankSvg .slot-masked .dg-label-extra {{ opacity: 0; }}
  #blankSvg .slot-active rect {{
    stroke: {theme["edge_cause"]} !important; stroke-width: 2.8 !important;
  }}
  #blankSvg .slot-ok {{ cursor: pointer; }}
  #blankSvg .slot-ok rect {{
    fill: #ecfdf5 !important; stroke: #059669 !important; stroke-dasharray: none !important;
  }}
  #blankSvg .slot-ok .dg-label {{ fill: #065f46 !important; }}
  #blankSvg .slot-red {{ cursor: pointer; }}
  #blankSvg .slot-red rect {{
    fill: #fef2f2 !important; stroke: #dc2626 !important; stroke-dasharray: 5,3 !important;
  }}
  #blankSvg .slot-red .dg-label {{ fill: #991b1b !important; }}
  .quiz-panel {{
    margin-top: 12px; background: #fff; border: 1.5px solid #93c5fd;
    border-radius: 14px; padding: 14px 16px;
  }}
  .quiz-hd {{
    display: flex; align-items: center; justify-content: space-between;
    gap: 8px; margin-bottom: 8px;
  }}
  .quiz-clue {{ font-size: 14px; font-weight: 700; color: {theme["ink"]}; }}
  .quiz-opts {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }}
  .quiz-pill {{
    cursor: pointer; padding: 8px 14px; border-radius: 999px;
    border: 1.5px solid {theme["line"]}; background: #fff; color: {theme["ink"]};
    font-size: 13.5px; font-family: inherit; font-weight: 500;
  }}
  .quiz-pill:hover {{ border-color: {theme["edge_cause"]}; background: #eff6ff; }}
  .quiz-pill.bad {{ border-color: #d97706; background: #fffbeb; color: #92400e; }}
  .quiz-pill.ok {{ border-color: #059669; background: #ecfdf5; color: #065f46; font-weight: 600; }}
  .quiz-fb {{
    margin-top: 10px; padding: 8px 12px; border-radius: 8px; font-size: 13px;
  }}
  .quiz-fb.bad {{ background: #fffbeb; border: 1px solid #fcd34d; color: #92400e; }}
  .quiz-fb.ok {{ background: #ecfdf5; border: 1px solid #6ee7b7; color: #065f46; }}
  .recall-ans {{
    margin-top: 10px; padding: 10px 12px; border-radius: 10px;
    background: #f8fafc; border: 1px solid {theme["border"]}; font-size: 14px;
  }}
  .btn.warn {{ border-color: #fca5a5; color: #b91c1c; background: #fef2f2; }}
  .hidden {{ display: none !important; }}
  details.props {{
    margin-top: 14px; background: #fff; border: 1px solid {theme["border"]};
    border-radius: 12px; padding: 10px 16px; font-size: 13.5px;
  }}
  details.props summary {{ cursor: pointer; font-weight: 600; }}
  details.props ul {{ margin: 8px 0 2px; padding-left: 20px; }}
  .p-rel {{ color: {theme["edge_cause"]}; font-weight: 600; }}
  @media (max-width: 960px) {{
    .main-grid {{ grid-template-columns: 1fr; }}
    .coach {{ position: static; }}
  }}
</style>
</head>
<body>
<div class="topbar">
  <div>
    <span class="topbar-title">{esc(title)}</span>
    <span class="topbar-sub">三种学法自由切换</span>
  </div>
  <div class="tabs">
    <button type="button" class="tab-btn active" id="tabGuide">一步步画出来</button>
    <button type="button" class="tab-btn" id="tabBlank">挖空自测</button>
    <button type="button" class="tab-btn" id="tabFull">完整参照图</button>
  </div>
</div>

<!-- Mode 1: Guided Drawing -->
<div id="paneGuide" class="main-grid">
  <div>
    <div class="stage">{guided_svg}</div>
    <div class="canvas-meta">
      <span id="drawProgress">画布进度：已长出 0 / {total_nodes} 个节点、0 / {total_edges} 条关系边</span>
      <button type="button" class="btn ghost" id="btnResetGuide">从头重画一遍</button>
    </div>
    <details class="props hidden" id="propsAfterDone">
      <summary>核对全部核心命题（共 {total_edges} 条）</summary>
      <ul>{props_items}</ul>
    </details>
  </div>
  <aside class="coach">
    <div class="coach-hd">
      <b>向{esc(teacher)}学画图</b>
      <div class="dots" id="stepDots"></div>
    </div>
    <div id="coachBody"></div>
  </aside>
</div>

<!-- Mode 2: 3-Level Blank Recall (v0.3 Fading Scaffold, 2-col zero-scroll) -->
<div id="paneBlank" class="main-grid hidden">
  <div>
    <div class="lvl-bar">
      <div class="lvl-btns">
        <button type="button" class="lvl-btn active" id="btnLvl1" data-lvl="L1">第 1 档 · 练关系词（{len(levels_dict['L1']['ids'])} 空）</button>
        <button type="button" class="lvl-btn" id="btnLvl2" data-lvl="L2">第 2 档 · 概念＋关系（{len(levels_dict['L2']['ids'])} 空）</button>
        <button type="button" class="lvl-btn" id="btnLvl3" data-lvl="L3">第 3 档 · 全图默想（{len(levels_dict['L3']['ids'])} 空）</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn warn hidden" id="btnRetryRed">只重测标红空位（0）</button>
        <button type="button" class="btn" id="btnResetBlank">重新遮蔽本档</button>
      </div>
      <div class="lvl-desc" id="lvlDesc">{esc(levels_dict['L1']['desc'])}</div>
    </div>
    <div class="stage">{dynamic_blank_svg}</div>
    <div class="canvas-meta">
      <span id="blankStatus">当前：第 1 档 · 练关系词 ｜ 已过 0 / {len(levels_dict['L1']['ids'])} ｜ 标红 0</span>
    </div>
  </div>
  <aside class="coach">
    <div class="coach-hd">
      <b>挖空自测作答区</b>
      <span class="step-badge" style="margin:0;" id="blankLvlBadge">第 1 档</span>
    </div>
    <div id="blankQuizPanel"></div>
  </aside>
</div>

<!-- Mode 3: Full Reference -->
<div id="paneFull" class="single-wrap hidden">
  <div class="stage">{full_svg_tab}</div>
  <details class="props" open>
    <summary>全部核心命题（共 {total_edges} 条）</summary>
    <ul>{props_items}</ul>
  </details>
</div>

<script>
(function() {{
  var STEPS = {steps_json};
  var SLOTS = {json.dumps(slots_dict, ensure_ascii=False)};
  var LEVELS = {json.dumps(levels_dict, ensure_ascii=False)};
  var TOTAL_NODES = {total_nodes};
  var TOTAL_EDGES = {total_edges};
  var FULL_SVG_STR = {json.dumps(full_svg, ensure_ascii=False)};

  var tabGuide = document.getElementById('tabGuide');
  var tabBlank = document.getElementById('tabBlank');
  var tabFull = document.getElementById('tabFull');
  var paneGuide = document.getElementById('paneGuide');
  var paneBlank = document.getElementById('paneBlank');
  var paneFull = document.getElementById('paneFull');
  var guidedSvg = document.getElementById('guidedSvg');
  var gdPlaceholder = document.getElementById('gdPlaceholder');
  var drawProgress = document.getElementById('drawProgress');
  var stepDots = document.getElementById('stepDots');
  var coachBody = document.getElementById('coachBody');
  var propsAfterDone = document.getElementById('propsAfterDone');
  var btnResetGuide = document.getElementById('btnResetGuide');

  var state = {{
    stepIdx: 0,
    drawnNodes: {{}},
    drawnEdges: {{}},
    stepDone: false,
    allDone: false,
    wrongCount: 0,
    showHint: false,
    lastPick: -1,
    lastOk: false,
    lastFb: ''
  }};

  function switchTab(mode) {{
    tabGuide.classList.toggle('active', mode === 'guide');
    tabBlank.classList.toggle('active', mode === 'blank');
    tabFull.classList.toggle('active', mode === 'full');
    paneGuide.classList.toggle('hidden', mode !== 'guide');
    paneBlank.classList.toggle('hidden', mode !== 'blank');
    paneFull.classList.toggle('hidden', mode !== 'full');
  }}

  function countKeys(o) {{ return Object.keys(o).length; }}

  function syncCanvas() {{
    var nCnt = countKeys(state.drawnNodes);
    var eCnt = countKeys(state.drawnEdges);
    if (gdPlaceholder) {{
      gdPlaceholder.classList.toggle('is-hidden', nCnt > 0 || eCnt > 0);
    }}
    guidedSvg.querySelectorAll('[data-gd-node]').forEach(function(el) {{
      var nid = el.getAttribute('data-gd-node');
      el.classList.toggle('is-drawn', !!state.drawnNodes[nid]);
    }});
    guidedSvg.querySelectorAll('[data-gd-edge]').forEach(function(el) {{
      var eid = el.getAttribute('data-gd-edge');
      el.classList.toggle('is-drawn', !!state.drawnEdges[eid]);
    }});
    drawProgress.textContent = '画布进度：已长出 ' + nCnt + ' / ' + TOTAL_NODES + ' 个节点、' + eCnt + ' / ' + TOTAL_EDGES + ' 条关系边';
    propsAfterDone.classList.toggle('hidden', !state.allDone);
  }}

  function renderDots() {{
    var html = '';
    for (var i = 0; i < STEPS.length; i++) {{
      var cls = 'dot';
      if (state.allDone || i < state.stepIdx || (i === state.stepIdx && state.stepDone)) cls += ' done';
      else if (i === state.stepIdx) cls += ' cur';
      html += '<span class="' + cls + '">' + (i + 1) + '</span>';
    }}
    stepDots.innerHTML = html;
  }}

  function escHtml(s) {{
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }}

  function downloadSvg() {{
    var blob = new Blob([FULL_SVG_STR], {{ type: 'image/svg+xml;charset=utf-8' }});
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = '{esc(data["id"])}_my_map.svg';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function() {{ URL.revokeObjectURL(url); }}, 500);
  }}

  function renderCoach() {{
    renderDots();
    if (state.allDone) {{
      coachBody.innerHTML =
        '<div class="finish-card">'
        + '<b>整张图已由你亲手画完 ✓</b>'
        + '<p>一共长出 ' + TOTAL_NODES + ' 个核心概念和 ' + TOTAL_EDGES + ' 条关系连词边。趁热打铁切到「挖空自测」再过一遍，记忆最牢。</p>'
        + '<div class="coach-actions">'
        +   '<button type="button" class="btn primary" id="btnGoBlank">切到挖空自测巩固</button>'
        +   '<button type="button" class="btn" id="btnExportSvg">导出我画的图（SVG）</button>'
        +   '<button type="button" class="btn" id="btnRestartAll">再画一遍</button>'
        + '</div>'
        + '</div>';
      document.getElementById('btnGoBlank').addEventListener('click', function() {{ switchTab('blank'); }});
      document.getElementById('btnExportSvg').addEventListener('click', downloadSvg);
      document.getElementById('btnRestartAll').addEventListener('click', resetGuide);
      return;
    }}
    var st = STEPS[state.stepIdx];
    var optsHtml = '';
    for (var i = 0; i < st.options.length; i++) {{
      var opt = st.options[i];
      var cls = 'opt-btn';
      if (state.lastPick === i) cls += opt.ok ? ' ok' : ' bad';
      optsHtml += '<button type="button" class="' + cls + '" data-opt-idx="' + i + '"' + (state.stepDone ? ' disabled' : '') + '>' + escHtml(opt.label) + '</button>';
    }}
    var fbHtml = state.lastFb
      ? ('<div class="fb-box ' + (state.lastOk ? 'ok' : 'bad') + '">' + escHtml(state.lastFb) + '</div>')
      : '';
    var hintHtml = (state.showHint && st.hint && !state.stepDone)
      ? ('<div class="hint-box"><b>退半步提示：</b>' + escHtml(st.hint) + '</div>')
      : '';
    var actionsHtml = '<div class="coach-actions">';
    if (state.stepDone) {{
      var nextLbl = (state.stepIdx === STEPS.length - 1) ? '完成画图 ✓' : '继续画下一步 →';
      actionsHtml += '<button type="button" class="btn primary" id="btnNextStep">' + nextLbl + '</button>';
    }} else if (st.hint && !state.showHint) {{
      actionsHtml += '<button type="button" class="btn ghost" id="btnShowHint">给我一点提示</button>';
    }}
    actionsHtml += '</div>';

    coachBody.innerHTML =
      '<div class="step-badge">第 ' + (state.stepIdx + 1) + ' / ' + STEPS.length + ' 步 · ' + escHtml(st.title) + '</div>'
      + '<div class="step-q">' + escHtml(st.q) + '</div>'
      + '<div class="opt-list">' + optsHtml + '</div>'
      + fbHtml + hintHtml + actionsHtml;

    coachBody.querySelectorAll('[data-opt-idx]').forEach(function(btn) {{
      btn.addEventListener('click', function() {{
        var oi = parseInt(btn.getAttribute('data-opt-idx'), 10);
        pickOption(oi);
      }});
    }});
    var bNext = document.getElementById('btnNextStep');
    if (bNext) bNext.addEventListener('click', advanceStep);
    var bHint = document.getElementById('btnShowHint');
    if (bHint) bHint.addEventListener('click', function() {{ state.showHint = true; renderCoach(); }});
  }}

  function pickOption(oi) {{
    var st = STEPS[state.stepIdx];
    var opt = st.options[oi];
    if (!opt || state.stepDone) return;
    state.lastPick = oi;
    state.lastOk = !!opt.ok;
    state.lastFb = opt.fb || '';
    if (opt.ok) {{
      state.stepDone = true;
      (st.reveal_nodes || []).forEach(function(nid) {{ state.drawnNodes[nid] = true; }});
      (st.reveal_edges || []).forEach(function(eid) {{ state.drawnEdges[String(eid)] = true; }});
      syncCanvas();
    }} else {{
      state.wrongCount += 1;
      if (state.wrongCount >= 2 && st.hint) state.showHint = true;
    }}
    renderCoach();
  }}

  function advanceStep() {{
    if (state.stepIdx >= STEPS.length - 1) {{
      state.allDone = true;
      // Ensure every node/edge visible at completion
      guidedSvg.querySelectorAll('[data-gd-node]').forEach(function(el) {{
        state.drawnNodes[el.getAttribute('data-gd-node')] = true;
      }});
      guidedSvg.querySelectorAll('[data-gd-edge]').forEach(function(el) {{
        state.drawnEdges[el.getAttribute('data-gd-edge')] = true;
      }});
      syncCanvas();
    }} else {{
      state.stepIdx += 1;
      state.stepDone = false;
      state.wrongCount = 0;
      state.showHint = false;
      state.lastPick = -1;
      state.lastOk = false;
      state.lastFb = '';
    }}
    renderCoach();
  }}

  function resetGuide() {{
    state.stepIdx = 0;
    state.drawnNodes = {{}};
    state.drawnEdges = {{}};
    state.stepDone = false;
    state.allDone = false;
    state.wrongCount = 0;
    state.showHint = false;
    state.lastPick = -1;
    state.lastOk = false;
    state.lastFb = '';
    syncCanvas();
    renderCoach();
  }}

  /* Blank recall tab (v0.3: L1/L2 choice discrimination + L3 recall & red-retest) */
  var blankSvg = document.getElementById('blankSvg');
  var blankStatus = document.getElementById('blankStatus');
  var lvlDesc = document.getElementById('lvlDesc');
  var blankQuizPanel = document.getElementById('blankQuizPanel');
  var btnRetryRed = document.getElementById('btnRetryRed');
  var btnResetBlank = document.getElementById('btnResetBlank');
  var lvlBtns = {{
    L1: document.getElementById('btnLvl1'),
    L2: document.getElementById('btnLvl2'),
    L3: document.getElementById('btnLvl3')
  }};

  var bState = {{
    level: 'L1',
    targetIds: LEVELS.L1.ids.slice(),
    statusMap: {{}},   // sid -> 'masked' | 'ok' | 'red'
    activeSid: null,
    recallRevealed: false,
    wrongText: ''
  }};

  function makeShuffledChoices(slot) {{
    var arr = [slot.answer].concat(slot.distractors || []);
    // Deterministic stable shuffle by slot id hash so order isn't always option 0
    var h = 0;
    for (var i = 0; i < slot.id.length; i++) h = (h * 31 + slot.id.charCodeAt(i)) % 997;
    var out = arr.slice();
    for (var j = out.length - 1; j > 0; j--) {{
      var k = (h + j * 7) % (j + 1);
      var tmp = out[j]; out[j] = out[k]; out[k] = tmp;
    }}
    return out;
  }}

  function setSlotVisual(sid, st) {{
    var el = blankSvg.querySelector('[data-slot-id="' + sid + '"]');
    if (!el) return;
    var slot = SLOTS[sid];
    var lbl = el.querySelector('.dg-label');
    el.classList.remove('slot-masked', 'slot-ok', 'slot-red', 'slot-active');
    if (st === 'masked') {{
      el.classList.add('slot-masked');
      if (lbl) lbl.textContent = slot.kind === 'edge' ? '？ 关系词' : '？ 点击作答';
    }} else if (st === 'ok') {{
      el.classList.add('slot-ok');
      if (lbl) lbl.textContent = slot.answer;
    }} else if (st === 'red') {{
      el.classList.add('slot-red');
      if (lbl) lbl.textContent = slot.answer;
    }} else {{
      if (lbl) lbl.textContent = slot.answer;
    }}
    if (bState.activeSid === sid) el.classList.add('slot-active');
  }}

  function syncBlankCanvas() {{
    var okCnt = 0, redCnt = 0;
    Object.keys(SLOTS).forEach(function(sid) {{
      var st = bState.statusMap[sid] || 'open';
      setSlotVisual(sid, st);
      if (st === 'ok') okCnt += 1;
      if (st === 'red') redCnt += 1;
    }});
    var total = bState.targetIds.length;
    var lv = LEVELS[bState.level];
    blankStatus.textContent =
      '当前档位：' + lv.name + ' ｜ 已稳过 ' + okCnt + ' / ' + total
      + ' ｜ 标红待重测 ' + redCnt
      + (okCnt === total && total > 0 ? '（本档全部稳过！）' : '');
    btnRetryRed.textContent = '只重测标红空位（' + redCnt + '）';
    btnRetryRed.classList.toggle('hidden', redCnt === 0);
  }}

  function visibleName(sid) {{
    var s = SLOTS[sid];
    if (!s) return '（未知）';
    var st = bState.statusMap[sid];
    if (st === 'masked') return s.kind === 'edge' ? '？关系词' : '待重建概念';
    return s.answer;
  }}

  function buildDynamicClue(slot) {{
    if (slot.kind === 'edge') {{
      return '「' + visibleName(slot.from_id) + '」 —— [ ？ ] ——→ 「' + visibleName(slot.to_id) + '」';
    }}
    var parts = [];
    (slot.in_refs || []).forEach(function(r) {{
      parts.push('「' + visibleName('n-' + r.from) + '」—' + visibleName(r.edge) + '→ [ ？ ]');
    }});
    (slot.out_refs || []).forEach(function(r) {{
      parts.push('[ ？ ]—' + visibleName(r.edge) + '→「' + visibleName('n-' + r.to) + '」');
    }});
    return parts.length ? parts.slice(0, 2).join(' ； ') : ('第 ' + (slot.rank || 2) + ' 层核心概念位');
  }}

  function renderQuizPanel() {{
    var sid = bState.activeSid;
    var badge = document.getElementById('blankLvlBadge');
    var lv = LEVELS[bState.level];
    if (badge) badge.textContent = lv.short || bState.level;
    if (!sid || !SLOTS[sid]) {{
      var rem = bState.targetIds.filter(function(id) {{ return bState.statusMap[id] === 'masked'; }}).length;
      blankQuizPanel.innerHTML =
        '<div style="font-size:13.5px;color:{theme["muted"]};line-height:1.65;">'
        + '<p style="margin:0 0 8px;"><b>操作说明：</b>点击左侧图中任意<b style="color:{theme["blank_text"]};">黄色虚线槽</b>，这里会立刻出现对应的选择题或核对区。</p>'
        + '<p style="margin:0;">当前本档还剩 <b>' + rem + '</b> 个待填虚线槽。</p>'
        + '</div>';
      return;
    }}
    var slot = SLOTS[sid];
    var clueText = buildDynamicClue(slot);
    var kindTag = slot.kind === 'edge' ? '关系连词辨析' : '核心概念反推';

    if (lv.mode === 'choice') {{
      var choices = makeShuffledChoices(slot);
      var pills = choices.map(function(c, idx) {{
        return '<button type="button" class="opt-btn" data-quiz-choice="' + escHtml(c) + '" data-quiz-idx="' + idx + '">' + escHtml(c) + '</button>';
      }}).join('');
      var fb = bState.wrongText
        ? '<div class="quiz-fb bad">' + escHtml(bState.wrongText) + '</div>'
        : '';
      blankQuizPanel.innerHTML =
        '<div class="step-badge">' + kindTag + '</div>'
        + '<div class="quiz-clue">' + escHtml(clueText) + '</div>'
        + '<div class="opt-list" style="margin-top:10px;">' + pills + '</div>'
        + fb;
      blankQuizPanel.querySelectorAll('[data-quiz-choice]').forEach(function(btn) {{
        btn.addEventListener('click', function() {{
          var val = btn.getAttribute('data-quiz-choice');
          if (val === slot.answer) {{
            bState.statusMap[sid] = 'ok';
            bState.wrongText = '';
            bState.activeSid = null;
            syncBlankCanvas();
            renderQuizPanel();
          }} else {{
            bState.wrongText = '此处不填「' + val + '」——' + slot.criterion;
            renderQuizPanel();
          }}
        }});
      }});
    }} else {{
      // L3 active recall mode: think first -> reveal -> self-rate (ok vs red)
      var body = '';
      if (!bState.recallRevealed) {{
        body =
          '<div style="font-size:13.2px;color:{theme["muted"]};margin-top:8px;">先在脑中默想（或草稿纸写下）这个蓝色高亮空位的概念/关系词，想好再翻开核对：</div>'
          + '<div class="coach-actions"><button type="button" class="btn primary" id="btnRecallReveal">我想好了，翻开核对</button></div>';
      }} else {{
        var subNote = slot.sub ? ('<div style="font-size:12.5px;color:{theme["muted"]};margin-top:4px;">关键特征/前提：' + escHtml(slot.sub) + '</div>') : '';
        body =
          '<div class="recall-ans"><b>参考内容：</b>' + escHtml(slot.answer) + subNote + '</div>'
          + '<div class="coach-actions">'
          +   '<button type="button" class="btn primary" id="btnRateOk">我想对了 ✓</button>'
          +   '<button type="button" class="btn warn" id="btnRateRed">没想起来（标红重测）</button>'
          + '</div>';
      }}
      blankQuizPanel.innerHTML =
        '<div class="step-badge">第 3 档默想 · ' + kindTag + '</div>'
        + '<div class="quiz-clue">' + escHtml(clueText) + '</div>'
        + body;
      var bRev = document.getElementById('btnRecallReveal');
      if (bRev) bRev.addEventListener('click', function() {{ bState.recallRevealed = true; renderQuizPanel(); }});
      var bOk = document.getElementById('btnRateOk');
      if (bOk) bOk.addEventListener('click', function() {{
        bState.statusMap[sid] = 'ok'; bState.activeSid = null; bState.recallRevealed = false;
        syncBlankCanvas(); renderQuizPanel();
      }});
      var bRed = document.getElementById('btnRateRed');
      if (bRed) bRed.addEventListener('click', function() {{
        bState.statusMap[sid] = 'red'; bState.activeSid = null; bState.recallRevealed = false;
        syncBlankCanvas(); renderQuizPanel();
      }});
    }}
  }}

  function setBlankLevel(lvlKey, customIds) {{
    bState.level = lvlKey;
    bState.targetIds = (customIds || LEVELS[lvlKey].ids).slice();
    bState.statusMap = {{}};
    bState.targetIds.forEach(function(sid) {{ bState.statusMap[sid] = 'masked'; }});
    bState.activeSid = null;
    bState.recallRevealed = false;
    bState.wrongText = '';
    Object.keys(lvlBtns).forEach(function(k) {{
      if (lvlBtns[k]) lvlBtns[k].classList.toggle('active', k === lvlKey);
    }});
    lvlDesc.textContent = customIds
      ? '针对刚才标红的 ' + customIds.length + ' 处薄弱空位定向重测（其余已稳过项保留显示）'
      : LEVELS[lvlKey].desc;
    syncBlankCanvas();
    renderQuizPanel();
  }}

  blankSvg.querySelectorAll('[data-slot-id]').forEach(function(el) {{
    el.addEventListener('click', function() {{
      var sid = el.getAttribute('data-slot-id');
      var st = bState.statusMap[sid];
      if (st !== 'masked' && st !== 'red') return;
      bState.activeSid = sid;
      bState.wrongText = '';
      bState.recallRevealed = false;
      syncBlankCanvas();
      renderQuizPanel();
    }});
  }});

  Object.keys(lvlBtns).forEach(function(k) {{
    if (lvlBtns[k]) lvlBtns[k].addEventListener('click', function() {{ setBlankLevel(k); }});
  }});
  btnResetBlank.addEventListener('click', function() {{ setBlankLevel(bState.level); }});
  btnRetryRed.addEventListener('click', function() {{
    var reds = Object.keys(bState.statusMap).filter(function(sid) {{ return bState.statusMap[sid] === 'red'; }});
    if (reds.length) setBlankLevel(bState.level, reds);
  }});

  tabGuide.addEventListener('click', function() {{ switchTab('guide'); }});
  tabBlank.addEventListener('click', function() {{ switchTab('blank'); }});
  tabFull.addEventListener('click', function() {{ switchTab('full'); }});
  btnResetGuide.addEventListener('click', resetGuide);

  syncCanvas();
  renderCoach();
  setBlankLevel('L1');
}})();
</script>
</body>
</html>
"""


def validate_construct_spec(data: dict) -> None:
    construct = data.get("construct")
    if not construct:
        return
    if data.get("mode") != "concept":
        raise ValueError("construct workbench supports 'concept' mode only")
    tiers = construct.get("tiers", [])
    ranks_present = sorted({int(n.get("rank", 0)) for n in data["nodes"]})
    if tiers and len(tiers) < len(ranks_present):
        raise ValueError(f"construct.tiers count ({len(tiers)}) < node rank count ({len(ranks_present)})")
    for idx, d in enumerate(construct.get("distractors", []), 1):
        if not d.get("label") or not d.get("reason"):
            raise ValueError(f"construct.distractors[{idx}] missing label or reason")


def build_construct_workbench_html(data: dict, full_svg: str, theme_name: str) -> str:
    """Build v0.4 4-stage Novak Parking-Lot constructive workbench HTML (先节点后关系 + L1-L3挖空 + 参照图)."""
    theme = THEMES[theme_name]
    title = data["title"]
    teacher = data.get("teacher", "学科老师")
    construct = data["construct"]
    nodes = data["nodes"]
    edges = data["edges"]
    total_nodes = len(nodes)
    total_edges = len(edges)
    slots_dict, levels_dict = build_blank_levels(data)

    # Three uniquely scoped inline SVGs so hidden tabs never break SVG paint servers
    con_svg_raw = full_svg.replace("<svg ", '<svg id="constructSvg" ', 1)
    # Insert previewLayer right before the first node group so preview line stays beneath node text
    first_node_pos = con_svg_raw.find('<g class="dg-node"')
    if first_node_pos != -1:
        con_svg_raw = con_svg_raw[:first_node_pos] + '<g id="previewLayer"></g>\n' + con_svg_raw[first_node_pos:]
    else:
        con_svg_raw = con_svg_raw.replace("</svg>", '<g id="previewLayer"></g></svg>', 1)
    construct_svg = scope_svg_defs(con_svg_raw, "ccon")
    dynamic_blank_svg = scope_svg_defs(full_svg.replace("<svg ", '<svg id="blankSvg" ', 1), "cblk")
    full_svg_tab = scope_svg_defs(full_svg, "cful")

    nmap = {n["id"]: n["label"] for n in nodes}
    props_items = "".join(
        f'<li><b>{esc(nmap[e["from"]])}</b> <span class="p-rel">— {esc(e["label"])} →</span> <b>{esc(nmap[e["to"]])}</b></li>'
        for e in edges
    )

    # Prepare structured construct metadata for JS
    ranks_sorted = sorted({int(n.get("rank", 0)) for n in nodes})
    default_tiers = [
        {"rank": r, "title": f"第 {i+1} 层", "desc": "把属于这一抽象层级的概念放到这里"}
        for i, r in enumerate(ranks_sorted)
    ]
    tiers_cfg = construct.get("tiers") or default_tiers
    for t in tiers_cfg:
        r = int(t["rank"])
        t["target_count"] = sum(1 for n in nodes if int(n.get("rank", 0)) == r)

    nodes_payload = []
    for n in nodes:
        nodes_payload.append({
            "id": n["id"],
            "label": n["label"],
            "sub": n.get("sub", ""),
            "rank": int(n.get("rank", 0)),
            "root": bool(n.get("root", False)),
            "aliases": n.get("aliases", [n["label"]]),
            "probe_q": n.get("probe_q", f"再回想一下，本章还缺一个核心概念，它与「{n.get('sub') or '核心规律'}」直接相关——叫什么？"),
            "rank_ok_fb": n.get("rank_ok_fb", f"放得准！「{n['label']}」正好处在这一层。"),
            "rank_hint": n.get("rank_hint", f"想想「{n['label']}」在整个过程里是触发源头、核心定律，还是下游方向/应用？换一层试试。"),
        })

    edges_payload = []
    for idx, e in enumerate(edges):
        sid = f"e-{idx}"
        edges_payload.append({
            "idx": idx,
            "from": e["from"],
            "to": e["to"],
            "label": e["label"],
            "kind": e.get("kind", "cause"),
            "criterion": e.get("criterion", slots_dict[sid]["criterion"]),
            "distractors": slots_dict[sid]["distractors"],
            "accept_keywords": e.get("accept_keywords", []),
            "missing_cond_fb": e.get("missing_cond_fb", "方向和意思接近了！再检查一下有没有漏掉关键前提条件或核心动词，补全后再试试（也可点下方看 3 个参考词）。"),
            "start_prompt": e.get("start_prompt", f"观察高亮起点「{nmap[e['from']]}」，它往下或跨枝直接决定/关联哪一个概念？点击目标节点试试。"),
        })

    distractors_payload = construct.get("distractors", [])
    pool_prompt = construct.get(
        "pool_prompt",
        "先不画任何连线。合上书回想这一章学过的物理量、规律和典型现象，逐个输入或从下方混合抽屉中甄别收入「我的概念池」。"
    )
    reflect_prompt = construct.get(
        "reflect_prompt",
        "回头看看刚才搭出的全部连线：哪一条前提条件或跨枝关系是你一开始最容易漏掉的？点选标星，再切到第 3 档全图默想检验一遍。"
    )

    backbone_count = sum(1 for e in edges_payload if e["kind"] != "cross")
    cross_count = sum(1 for e in edges_payload if e["kind"] == "cross")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · 亲手搭概念图</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: {theme["bg"]}; color: {theme["ink"]};
    font-family: {FONT_STACK}; line-height: 1.5;
  }}
  .topbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding: 12px 20px; background: #fff;
    border-bottom: 1px solid {theme["border"]};
  }}
  .topbar-title {{ font-size: 15.5px; font-weight: 700; }}
  .topbar-sub {{
    display: inline-block; font-size: 11.5px; font-weight: 600;
    color: {theme["edge_cause"]}; background: #eff6ff;
    padding: 2px 8px; border-radius: 999px; margin-left: 8px;
  }}
  .tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .tab-btn {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 6px 12px; font-size: 13px;
    font-family: inherit;
  }}
  .tab-btn.active {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]};
    font-weight: 600;
  }}
  .main-grid {{
    display: grid; grid-template-columns: minmax(0, 1fr) 370px;
    gap: 16px; max-width: 1440px; margin: 16px auto; padding: 0 16px 24px;
    align-items: start;
  }}
  .single-wrap {{ max-width: 1180px; margin: 16px auto; padding: 0 16px 24px; }}
  .stage {{
    background: #fff; border-radius: 16px; padding: 14px;
    border: 1px solid {theme["border"]}; overflow-x: auto;
  }}
  .stage svg {{ display: block; width: 100%; height: auto; min-width: 680px; }}
  .stepper {{
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px; margin-bottom: 12px;
  }}
  .step-pill {{
    cursor: pointer; border-radius: 10px; border: 1.5px solid {theme["border"]};
    background: #fff; padding: 8px 10px; text-align: left; font-family: inherit;
    color: {theme["muted"]}; font-size: 12.5px;
  }}
  .step-pill b {{ display: block; font-size: 13px; color: {theme["ink"]}; margin-bottom: 1px; }}
  .step-pill.cur {{ border-color: {theme["edge_cause"]}; background: #eff6ff; color: #1e40af; }}
  .step-pill.cur b {{ color: {theme["edge_cause"]}; }}
  .step-pill.done {{ border-color: #6ee7b7; background: #ecfdf5; color: #065f46; }}
  .step-pill.done b {{ color: #065f46; }}
  .step-pill:disabled {{ cursor: not-allowed; opacity: 0.62; }}
  /* Stage 1: Parking lot pool */
  .pool-box {{ padding: 6px 4px; }}
  .pool-lead {{ font-size: 14px; color: {theme["ink"]}; margin: 0 0 12px; font-weight: 600; }}
  .input-row {{ display: flex; gap: 8px; margin-bottom: 12px; }}
  .text-input {{
    flex: 1; padding: 9px 12px; border-radius: 10px; border: 1.5px solid {theme["line"]};
    font-size: 14px; font-family: inherit; outline: none; color: {theme["ink"]};
  }}
  .text-input:focus {{ border-color: {theme["edge_cause"]}; }}
  .pool-area {{
    min-height: 128px; padding: 14px; border-radius: 14px;
    background: #f8fafc; border: 1.5px dashed {theme["line"]};
    margin-bottom: 12px;
  }}
  .pool-area-hd {{
    display: flex; justify-content: space-between; align-items: center;
    font-size: 12.5px; color: {theme["muted"]}; margin-bottom: 10px;
  }}
  .chip-wrap {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .pool-chip {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 7px 12px; border-radius: 10px; font-size: 13.5px; font-weight: 600;
    background: #eff6ff; border: 1.5px solid #93c5fd; color: #1e40af;
  }}
  .pool-chip .chip-sub {{ font-size: 11.5px; font-weight: 400; color: #475569; }}
  .drawer-wrap {{
    margin-top: 10px; padding: 12px; border-radius: 12px;
    background: #fff; border: 1px solid {theme["border"]};
  }}
  .drawer-chip {{
    cursor: pointer; padding: 7px 12px; border-radius: 999px;
    border: 1.5px solid {theme["line"]}; background: #fff; color: {theme["ink"]};
    font-size: 13px; font-family: inherit; transition: all 0.15s;
  }}
  .drawer-chip:hover:not(:disabled) {{ border-color: {theme["edge_cause"]}; background: #f8fafc; }}
  .drawer-chip.picked {{ background: #ecfdf5; border-color: #6ee7b7; color: #065f46; text-decoration: line-through; opacity: 0.7; cursor: default; }}
  .drawer-chip.rejected {{ background: #fef2f2; border-color: #fca5a5; color: #991b1b; opacity: 0.72; }}
  /* Stage 2: Tier ranking lanes */
  .lane-list {{ display: flex; flex-direction: column; gap: 12px; }}
  .tier-lane {{
    cursor: pointer; border-radius: 14px; border: 2px dashed {theme["line"]};
    background: #f8fafc; padding: 12px 14px; transition: all 0.15s;
    min-height: 92px;
  }}
  .tier-lane:hover {{ border-color: {theme["edge_cause"]}; background: #eff6ff; }}
  .tier-lane.full {{ border-style: solid; border-color: #6ee7b7; background: #ecfdf5; }}
  .lane-hd {{
    display: flex; justify-content: space-between; align-items: baseline;
    gap: 8px; margin-bottom: 6px;
  }}
  .lane-hd b {{ font-size: 14px; color: {theme["ink"]}; }}
  .lane-hd span {{ font-size: 12px; color: {theme["muted"]}; }}
  .lane-desc {{ font-size: 12.2px; color: {theme["muted"]}; margin-bottom: 8px; }}
  .rank-card {{
    width: 100%; text-align: left; cursor: pointer; padding: 9px 12px;
    border-radius: 10px; border: 1.5px solid {theme["line"]}; background: #fff;
    color: {theme["ink"]}; font-size: 13.5px; font-family: inherit; font-weight: 600;
  }}
  .rank-card:hover {{ border-color: {theme["edge_cause"]}; background: #f8fafc; }}
  .rank-card.selected {{ border-color: {theme["edge_cause"]}; background: #eff6ff; color: #1e40af; box-shadow: 0 0 0 2px rgba(37,99,235,0.16); }}
  /* Stage 3 & 4: Interactive Construct SVG */
  #constructSvg [data-gd-node] {{ cursor: pointer; transition: filter 0.15s; }}
  #constructSvg [data-gd-node].con-src rect {{ stroke: #2563eb !important; stroke-width: 3.4 !important; }}
  #constructSvg [data-gd-node].con-tgt rect {{ stroke: #059669 !important; stroke-width: 3.4 !important; }}
  #constructSvg [data-gd-node].con-hint rect {{ stroke: #d97706 !important; stroke-width: 3.2 !important; stroke-dasharray: 6,3 !important; }}
  #constructSvg [data-gd-edge] {{ opacity: 0; pointer-events: none; transition: opacity 0.45s ease; }}
  #constructSvg [data-gd-edge].is-drawn {{ opacity: 1 !important; pointer-events: auto; }}
  /* Coach panel */
  .coach {{
    background: #fff; border: 1px solid {theme["border"]}; border-radius: 16px;
    padding: 16px; position: sticky; top: 16px;
  }}
  .coach-hd {{
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px solid {theme["border"]};
  }}
  .coach-hd b {{ font-size: 14.5px; color: {theme["edge_cause"]}; }}
  .step-badge {{
    display: inline-block; font-size: 12px; font-weight: 600;
    color: {theme["edge_cause"]}; background: #eff6ff;
    padding: 3px 9px; border-radius: 999px; margin-bottom: 8px;
  }}
  .fb-box {{
    margin-top: 10px; padding: 10px 12px; border-radius: 10px; font-size: 13px;
    line-height: 1.55; border: 1px solid {theme["border"]}; background: #f8fafc;
  }}
  .fb-box.ok {{ background: #ecfdf5; border-color: #6ee7b7; color: #065f46; }}
  .fb-box.bad {{ background: #fffbeb; border-color: #fcd34d; color: #92400e; }}
  .fb-box.info {{ background: #eff6ff; border-color: #93c5fd; color: #1e40af; }}
  .opt-list {{ display: flex; flex-direction: column; gap: 8px; }}
  .opt-btn {{
    text-align: left; cursor: pointer; padding: 9px 12px; border-radius: 10px;
    border: 1px solid {theme["line"]}; background: #fff; color: {theme["ink"]};
    font-size: 13.5px; line-height: 1.45; font-family: inherit;
  }}
  .opt-btn:hover:not(:disabled) {{ border-color: {theme["edge_cause"]}; background: #f8fafc; }}
  .btn {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 7px 12px; font-size: 13px;
    font-family: inherit;
  }}
  .btn.primary {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]};
    font-weight: 600;
  }}
  .btn.primary:disabled {{ opacity: 0.45; cursor: not-allowed; }}
  .btn.ghost {{ border-style: dashed; color: {theme["muted"]}; font-size: 12.5px; }}
  .btn.warn {{ border-color: #fca5a5; color: #b91c1c; background: #fef2f2; }}
  .coach-actions {{ margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
  .canvas-meta {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px; margin-top: 10px; font-size: 12.5px; color: {theme["muted"]}; padding: 0 4px;
  }}
  .stat-grid {{
    display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px; margin: 10px 0 12px;
  }}
  .stat-cell {{
    background: #f8fafc; border: 1px solid {theme["border"]}; border-radius: 10px;
    padding: 8px; text-align: center;
  }}
  .stat-cell b {{ display: block; font-size: 16px; color: {theme["edge_cause"]}; }}
  .stat-cell span {{ font-size: 11.5px; color: {theme["muted"]}; }}
  .reflect-item {{
    cursor: pointer; display: block; width: 100%; text-align: left;
    padding: 8px 10px; margin-top: 6px; border-radius: 9px;
    border: 1px solid {theme["border"]}; background: #fff; font-size: 12.8px;
    font-family: inherit; color: {theme["ink"]};
  }}
  .reflect-item.marked {{ background: #fef2f2; border-color: #fca5a5; color: #991b1b; font-weight: 600; }}
  /* Blank interactive tab (3-level recall) */
  .lvl-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px; margin-bottom: 12px; padding: 10px 14px;
    background: #fff; border: 1px solid {theme["border"]}; border-radius: 12px;
  }}
  .lvl-btns {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .lvl-btn {{
    cursor: pointer; border-radius: 8px; border: 1px solid {theme["line"]};
    background: #fff; color: {theme["ink"]}; padding: 6px 11px; font-size: 12.8px;
    font-family: inherit;
  }}
  .lvl-btn.active {{
    background: {theme["edge_cause"]}; color: #fff; border-color: {theme["edge_cause"]}; font-weight: 600;
  }}
  .lvl-desc {{ font-size: 12.5px; color: {theme["muted"]}; margin-top: 6px; width: 100%; }}
  #blankSvg .slot-masked {{ cursor: pointer; }}
  #blankSvg .slot-masked rect {{
    fill: {theme["blank_fill"]} !important; stroke: {theme["blank_stroke"]} !important;
    stroke-dasharray: 5,4 !important; stroke-width: 1.9 !important;
  }}
  #blankSvg .slot-masked .dg-label {{ fill: {theme["blank_text"]} !important; }}
  #blankSvg .slot-masked .dg-sub,
  #blankSvg .slot-masked .dg-label-extra {{ opacity: 0; }}
  #blankSvg .slot-active rect {{ stroke: {theme["edge_cause"]} !important; stroke-width: 2.8 !important; }}
  #blankSvg .slot-ok {{ cursor: pointer; }}
  #blankSvg .slot-ok rect {{ fill: #ecfdf5 !important; stroke: #059669 !important; stroke-dasharray: none !important; }}
  #blankSvg .slot-ok .dg-label {{ fill: #065f46 !important; }}
  #blankSvg .slot-red {{ cursor: pointer; }}
  #blankSvg .slot-red rect {{ fill: #fef2f2 !important; stroke: #dc2626 !important; stroke-dasharray: 5,3 !important; }}
  #blankSvg .slot-red .dg-label {{ fill: #991b1b !important; }}
  .quiz-clue {{ font-size: 14px; font-weight: 700; color: {theme["ink"]}; line-height: 1.5; }}
  .quiz-fb {{ margin-top: 10px; padding: 8px 12px; border-radius: 8px; font-size: 13px; }}
  .quiz-fb.bad {{ background: #fffbeb; border: 1px solid #fcd34d; color: #92400e; }}
  .recall-ans {{
    margin-top: 10px; padding: 10px 12px; border-radius: 10px;
    background: #f8fafc; border: 1px solid {theme["border"]}; font-size: 14px;
  }}
  .hidden {{ display: none !important; }}
  details.props {{
    margin-top: 14px; background: #fff; border: 1px solid {theme["border"]};
    border-radius: 12px; padding: 10px 16px; font-size: 13.5px;
  }}
  details.props summary {{ cursor: pointer; font-weight: 600; }}
  details.props ul {{ margin: 8px 0 2px; padding-left: 20px; }}
  .p-rel {{ color: {theme["edge_cause"]}; font-weight: 600; }}
  @media (max-width: 960px) {{
    .main-grid {{ grid-template-columns: 1fr; }}
    .coach {{ position: static; }}
    .stepper {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}
</style>
</head>
<body>
<div class="topbar">
  <div>
    <span class="topbar-title">{esc(title)}</span>
    <span class="topbar-sub">先列关键词 · 再连关系</span>
  </div>
  <div class="tabs">
    <button type="button" class="tab-btn active" id="tabConstruct">亲手搭图</button>
    <button type="button" class="tab-btn" id="tabBlank">挖空自测</button>
    <button type="button" class="tab-btn" id="tabFull">完整参照图</button>
  </div>
</div>

<!-- Tab 1: 4-Stage Constructive Workbench -->
<div id="paneConstruct" class="main-grid">
  <div>
    <div class="stepper" id="cStepper">
      <button type="button" class="step-pill cur" id="stepBtn1" data-cstage="1"><b>① 先列关键词</b>不画线 · 先回想</button>
      <button type="button" class="step-pill" id="stepBtn2" data-cstage="2" disabled><b>② 分层摆位置</b>找源头 · 分层次</button>
      <button type="button" class="step-pill" id="stepBtn3" data-cstage="3" disabled><b>③ 连线写关系</b>点节点 · 写连词</button>
      <button type="button" class="step-pill" id="stepBtn4" data-cstage="4" disabled><b>④ 补跨枝复盘</b>查漏项 · 照全图</button>
    </div>

    <!-- Stage 1: Concept Parking Lot -->
    <div id="stagePool" class="stage">
      <div class="pool-box">
        <p class="pool-lead">{esc(pool_prompt)}</p>
        <div class="input-row">
          <input type="text" id="poolInput" class="text-input" placeholder="输入你想到的核心概念/物理量/规律（如：磁通量、感应电流、楞次定律…），回车加入" autocomplete="off">
          <button type="button" class="btn primary" id="btnPoolAdd">加入概念池</button>
        </div>
        <div class="pool-area">
          <div class="pool-area-hd">
            <b>我的概念池（已收集节点）</b>
            <span id="poolCount">0 / {total_nodes} 个核心节点</span>
          </div>
          <div class="chip-wrap" id="poolChips"></div>
        </div>
        <div class="coach-actions" style="margin-top:8px;">
          <button type="button" class="btn" id="btnToggleDrawer">卡住了？翻开备选词抽屉（含干扰词，需自己挑）</button>
          <button type="button" class="btn" id="btnCheckPool">我列好了，检查有没有漏掉关键词</button>
          <button type="button" class="btn primary" id="btnToStage2" disabled>关键词集齐 → 下一步：分层摆位置</button>
        </div>
        <div class="drawer-wrap hidden" id="mixedDrawer">
          <div style="font-size:12.5px;color:{theme["muted"]};margin-bottom:8px;">
            <b>备选词抽屉</b>（混有其他章节的干扰词，请只挑出属于本章的核心词）：
          </div>
          <div class="chip-wrap" id="drawerChips"></div>
        </div>
      </div>
    </div>

    <!-- Stage 2: Sorting & Ranking Lanes -->
    <div id="stageRank" class="stage hidden">
      <div style="font-size:13.5px;color:{theme["muted"]};margin-bottom:10px;">
        先在<b>右侧点选一张卡片</b>，再点击<b>左侧对应的层级区域</b>放进去（放错不代填，按提示再想想）。
      </div>
      <div class="lane-list" id="tierLanes"></div>
      <div class="coach-actions">
        <button type="button" class="btn primary" id="btnToStage3" disabled>分层完成 → 下一步：连线写关系</button>
      </div>
    </div>

    <!-- Stage 3 & 4: Interactive Linking Canvas -->
    <div id="stageLink" class="hidden">
      <div class="stage">{construct_svg}</div>
      <div class="canvas-meta">
        <span id="linkProgress">已连主干线：0 / {backbone_count} ｜ 跨枝线：0 / {cross_count}</span>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn primary hidden" id="btnToStage4">主干连完 → 下一步：补跨枝与复盘</button>
          <button type="button" class="btn ghost" id="btnResetConstruct">清空从第 1 步重来</button>
        </div>
      </div>
      <details class="props" id="builtPropsBox">
        <summary id="builtPropsSummary">我已连好的关系清单（0 / {total_edges}）</summary>
        <ul id="builtPropsList"></ul>
      </details>
    </div>
  </div>

  <!-- Right Coach Sidebar for Construct Workbench -->
  <aside class="coach">
    <div class="coach-hd">
      <b>{esc(teacher)} · 引导</b>
      <span class="step-badge" style="margin:0;" id="coachStageTag">第 1 步 · 先列关键词</span>
    </div>
    <div id="constructCoach"></div>
  </aside>
</div>

<!-- Tab 2: 3-Level Blank Recall (v0.3 Fading Scaffold) -->
<div id="paneBlank" class="main-grid hidden">
  <div>
    <div class="lvl-bar">
      <div class="lvl-btns">
        <button type="button" class="lvl-btn active" id="btnLvl1" data-lvl="L1">第 1 档 · 练关系词（{len(levels_dict['L1']['ids'])} 空）</button>
        <button type="button" class="lvl-btn" id="btnLvl2" data-lvl="L2">第 2 档 · 概念＋关系（{len(levels_dict['L2']['ids'])} 空）</button>
        <button type="button" class="lvl-btn" id="btnLvl3" data-lvl="L3">第 3 档 · 全图默想（{len(levels_dict['L3']['ids'])} 空）</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn warn hidden" id="btnRetryRed">只重测标红空位（0）</button>
        <button type="button" class="btn" id="btnResetBlank">重新遮蔽本档</button>
      </div>
      <div class="lvl-desc" id="lvlDesc">{esc(levels_dict['L1']['desc'])}</div>
    </div>
    <div class="stage">{dynamic_blank_svg}</div>
    <div class="canvas-meta">
      <span id="blankStatus">当前：第 1 档 · 练关系词 ｜ 已过 0 / {len(levels_dict['L1']['ids'])} ｜ 标红 0</span>
    </div>
  </div>
  <aside class="coach">
    <div class="coach-hd">
      <b>挖空自测作答区</b>
      <span class="step-badge" style="margin:0;" id="blankLvlBadge">第 1 档</span>
    </div>
    <div id="blankQuizPanel"></div>
  </aside>
</div>

<!-- Tab 3: Full Reference -->
<div id="paneFull" class="single-wrap hidden">
  <div class="stage">{full_svg_tab}</div>
  <details class="props" open>
    <summary>全部核心命题（共 {total_edges} 条）</summary>
    <ul>{props_items}</ul>
  </details>
</div>

<script>
(function() {{
  var NODES = {json.dumps(nodes_payload, ensure_ascii=False)};
  var EDGES = {json.dumps(edges_payload, ensure_ascii=False)};
  var TIERS = {json.dumps(tiers_cfg, ensure_ascii=False)};
  var DISTRACTORS = {json.dumps(distractors_payload, ensure_ascii=False)};
  var SLOTS = {json.dumps(slots_dict, ensure_ascii=False)};
  var LEVELS = {json.dumps(levels_dict, ensure_ascii=False)};
  var REFLECT_PROMPT = {json.dumps(reflect_prompt, ensure_ascii=False)};
  var FULL_SVG_STR = {json.dumps(full_svg, ensure_ascii=False)};

  var nodeById = {{}};
  NODES.forEach(function(n) {{ nodeById[n.id] = n; }});

  function escHtml(s) {{
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }}
  function normTxt(s) {{
    return String(s || '').toLowerCase().replace(/[\\s·，。、（）()\\-_=+→←]/g, '');
  }}
  function stableShuffle(arr, seedStr) {{
    var h = 17;
    for (var i = 0; i < seedStr.length; i++) h = (h * 31 + seedStr.charCodeAt(i)) % 997;
    var out = arr.slice();
    for (var j = out.length - 1; j > 0; j--) {{
      var k = (h + j * 11) % (j + 1);
      var tmp = out[j]; out[j] = out[k]; out[k] = tmp;
    }}
    return out;
  }}

  var tabConstruct = document.getElementById('tabConstruct');
  var tabBlank = document.getElementById('tabBlank');
  var tabFull = document.getElementById('tabFull');
  var paneConstruct = document.getElementById('paneConstruct');
  var paneBlank = document.getElementById('paneBlank');
  var paneFull = document.getElementById('paneFull');

  function switchTab(mode) {{
    tabConstruct.classList.toggle('active', mode === 'construct');
    tabBlank.classList.toggle('active', mode === 'blank');
    tabFull.classList.toggle('active', mode === 'full');
    paneConstruct.classList.toggle('hidden', mode !== 'construct');
    paneBlank.classList.toggle('hidden', mode !== 'blank');
    paneFull.classList.toggle('hidden', mode !== 'full');
  }}

  function downloadSvg() {{
    var blob = new Blob([FULL_SVG_STR], {{ type: 'image/svg+xml;charset=utf-8' }});
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = '{esc(data["id"])}_my_construct_map.svg';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function() {{ URL.revokeObjectURL(url); }}, 500);
  }}

  /* ================= v0.4 4-Stage Constructive State ================= */
  var drawerItems = stableShuffle(
    NODES.map(function(n) {{ return {{ kind: 'core', id: n.id, label: n.label }}; }}).concat(
      DISTRACTORS.map(function(d, idx) {{ return {{ kind: 'dist', id: 'd-' + idx, label: d.label, reason: d.reason, aliases: d.aliases || [d.label] }}; }})
    ),
    '{esc(data["id"])}_drawer'
  );
  var rankOrder = stableShuffle(NODES.map(function(n) {{ return n.id; }}), '{esc(data["id"])}_rank');

  var cState = {{
    stage: 1,              // 1=pool, 2=rank, 3=link, 4=reflect
    maxStage: 1,
    collected: {{}},        // nodeId -> true
    rejectedDist: {{}},     // distId -> true
    drawerOpen: false,
    poolFbKind: 'info',
    poolFbText: '先合上书凭记忆输入关键词；想不起来时，可以点「检查有没有漏掉关键词」听提示，或翻开备选词抽屉自己挑。',
    // Stage 2
    placed: {{}},           // nodeId -> rank
    selectedRankNode: null,
    rankFbKind: 'info',
    rankFbText: '先在下方选 1 张卡片，再点左侧对应的层级区域放进去。想想谁是触发整章的「总开关」？',
    rankErrors: 0,
    // Stage 3 & 4
    linkedEdges: {{}},      // edgeIdx -> 'typed' | 'choice'
    srcNode: null,
    activeEdgeIdx: null,
    showRelChoices: false,
    hintNodeId: null,
    linkFbKind: 'info',
    linkFbText: '现在 7 个节点都就位了（连线为 0）。请在左图依次点击「起点概念」→「终点概念」，亲手搭出它们之间的因果或辨析关系。',
    markedReflect: {{}}     // edgeIdx -> true
  }};

  var stagePool = document.getElementById('stagePool');
  var stageRank = document.getElementById('stageRank');
  var stageLink = document.getElementById('stageLink');
  var stepBtns = [
    document.getElementById('stepBtn1'),
    document.getElementById('stepBtn2'),
    document.getElementById('stepBtn3'),
    document.getElementById('stepBtn4')
  ];
  var coachStageTag = document.getElementById('coachStageTag');
  var constructCoach = document.getElementById('constructCoach');
  var poolInput = document.getElementById('poolInput');
  var btnPoolAdd = document.getElementById('btnPoolAdd');
  var poolChips = document.getElementById('poolChips');
  var poolCount = document.getElementById('poolCount');
  var btnToggleDrawer = document.getElementById('btnToggleDrawer');
  var mixedDrawer = document.getElementById('mixedDrawer');
  var drawerChips = document.getElementById('drawerChips');
  var btnCheckPool = document.getElementById('btnCheckPool');
  var btnToStage2 = document.getElementById('btnToStage2');
  var tierLanes = document.getElementById('tierLanes');
  var btnToStage3 = document.getElementById('btnToStage3');
  var constructSvg = document.getElementById('constructSvg');
  var previewLayer = document.getElementById('previewLayer');
  var linkProgress = document.getElementById('linkProgress');
  var btnToStage4 = document.getElementById('btnToStage4');
  var btnResetConstruct = document.getElementById('btnResetConstruct');
  var builtPropsSummary = document.getElementById('builtPropsSummary');
  var builtPropsList = document.getElementById('builtPropsList');

  function countKeys(o) {{ return Object.keys(o).length; }}
  function backboneDoneCount() {{
    return EDGES.filter(function(e) {{ return e.kind !== 'cross' && !!cState.linkedEdges[e.idx]; }}).length;
  }}
  function crossDoneCount() {{
    return EDGES.filter(function(e) {{ return e.kind === 'cross' && !!cState.linkedEdges[e.idx]; }}).length;
  }}
  var BACKBONE_TOTAL = EDGES.filter(function(e) {{ return e.kind !== 'cross'; }}).length;
  var CROSS_TOTAL = EDGES.filter(function(e) {{ return e.kind === 'cross'; }}).length;

  function setStage(st) {{
    cState.stage = st;
    if (st > cState.maxStage) cState.maxStage = st;
    cState.srcNode = null;
    cState.activeEdgeIdx = null;
    cState.showRelChoices = false;
    cState.hintNodeId = null;
    if (st === 2 && !cState.selectedRankNode) {{
      var firstUnplaced = rankOrder.find(function(id) {{ return cState.placed[id] === undefined; }});
      cState.selectedRankNode = firstUnplaced || null;
    }}
    if (st === 4 && crossDoneCount() < CROSS_TOTAL) {{
      cState.linkFbKind = 'info';
      cState.linkFbText = '主干连线已全部完成！现在找找跨分支的防混连线（还剩 ' + (CROSS_TOTAL - crossDoneCount()) + ' 条）：在左图不同分支之间点选起点和终点试试。';
    }}
    renderConstruct();
  }}

  function renderStepper() {{
    var tags = ['', '第 1 步 · 先列关键词', '第 2 步 · 分层摆位置', '第 3 步 · 连线写关系', '第 4 步 · 补跨枝与复盘'];
    coachStageTag.textContent = tags[cState.stage] || '';
    stepBtns.forEach(function(btn, idx) {{
      var sNum = idx + 1;
      btn.disabled = sNum > cState.maxStage;
      btn.classList.remove('cur', 'done');
      if (sNum === cState.stage) btn.classList.add('cur');
      else if (sNum < cState.maxStage || (sNum === 4 && countKeys(cState.linkedEdges) === EDGES.length)) btn.classList.add('done');
    }});
    stagePool.classList.toggle('hidden', cState.stage !== 1);
    stageRank.classList.toggle('hidden', cState.stage !== 2);
    stageLink.classList.toggle('hidden', cState.stage !== 3 && cState.stage !== 4);
  }}

  /* ---------- Stage 1: Pool ---------- */
  function matchPoolInput(raw) {{
    var q = normTxt(raw);
    if (!q) return null;
    // Pass 1: exact match on distractors first, then core nodes
    for (var d0 = 0; d0 < DISTRACTORS.length; d0++) {{
      var dd0 = DISTRACTORS[d0];
      var dc0 = [dd0.label].concat(dd0.aliases || []);
      for (var m0 = 0; m0 < dc0.length; m0++) {{
        if (normTxt(dc0[m0]) === q) return {{ kind: 'dist', dist: dd0, idx: d0 }};
      }}
    }}
    for (var i0 = 0; i0 < NODES.length; i0++) {{
      var n0 = NODES[i0];
      var c0 = [n0.label].concat(n0.aliases || []);
      for (var j0 = 0; j0 < c0.length; j0++) {{
        if (normTxt(c0[j0]) === q) return {{ kind: 'core', node: n0 }};
      }}
    }}
    // Pass 2: substring match (require >=2 chars on both sides so 1-char aliases never hijack other terms)
    if (q.length < 2) return null;
    for (var k = 0; k < DISTRACTORS.length; k++) {{
      var d = DISTRACTORS[k];
      var dc = [d.label].concat(d.aliases || []);
      for (var m = 0; m < dc.length; m++) {{
        var dn = normTxt(dc[m]);
        if (dn.length >= 2 && (q.indexOf(dn) !== -1 || dn.indexOf(q) !== -1)) {{
          return {{ kind: 'dist', dist: d, idx: k }};
        }}
      }}
    }}
    for (var i = 0; i < NODES.length; i++) {{
      var n = NODES[i];
      var cands = [n.label].concat(n.aliases || []);
      for (var j = 0; j < cands.length; j++) {{
        var c = normTxt(cands[j]);
        if (c.length >= 2 && (q.indexOf(c) !== -1 || c.indexOf(q) !== -1)) {{
          return {{ kind: 'core', node: n }};
        }}
      }}
    }}
    return null;
  }}

  function handlePoolSubmit() {{
    var raw = (poolInput.value || '').trim();
    if (!raw) return;
    var hit = matchPoolInput(raw);
    poolInput.value = '';
    if (!hit) {{
      cState.poolFbKind = 'bad';
      cState.poolFbText = '「' + raw + '」暂未匹配到本章核心主节点。可以换更贴近教材的标准概念名再试，或者翻开下方「混合概念抽屉」甄别。';
    }} else if (hit.kind === 'dist') {{
      cState.rejectedDist['d-' + hit.idx] = true;
      cState.poolFbKind = 'bad';
      cState.poolFbText = '「' + hit.dist.label + '」属于干扰概念，不收入本章核心池：' + hit.dist.reason;
    }} else {{
      if (cState.collected[hit.node.id]) {{
        cState.poolFbKind = 'info';
        cState.poolFbText = '「' + hit.node.label + '」已经在你的概念池里了，继续回想其他概念吧！';
      }} else {{
        cState.collected[hit.node.id] = true;
        var cnt = countKeys(cState.collected);
        cState.poolFbKind = 'ok';
        cState.poolFbText = '抓得准！已收入「' + hit.node.label + '」（当前 ' + cnt + ' / ' + NODES.length + '）。'
          + (cnt === NODES.length ? '全部核心词已集齐，可以进入下一步分层摆位置！' : '继续回想下一个词。');
      }}
    }}
    renderConstruct();
  }}

  function renderStage1() {{
    var cnt = countKeys(cState.collected);
    poolCount.textContent = cnt + ' / ' + NODES.length + ' 个核心节点';
    if (cnt === 0) {{
      poolChips.innerHTML = '<span style="font-size:13px;color:{theme["subtle"]};">概念池还是空的——在上方输入框敲出你脑海里的第一个概念试试！</span>';
    }} else {{
      poolChips.innerHTML = NODES.filter(function(n) {{ return !!cState.collected[n.id]; }}).map(function(n) {{
        return '<span class="pool-chip">' + escHtml(n.label) + '</span>';
      }}).join('');
    }}
    btnToStage2.disabled = cnt < NODES.length;
    if (cnt === NODES.length && cState.maxStage < 2) cState.maxStage = 2;

    mixedDrawer.classList.toggle('hidden', !cState.drawerOpen);
    btnToggleDrawer.textContent = cState.drawerOpen ? '收起备选词抽屉' : '卡住了？翻开备选词抽屉（含干扰词，需自己挑）';
    drawerChips.innerHTML = drawerItems.map(function(it) {{
      var cls = 'drawer-chip';
      var dis = '';
      if (it.kind === 'core' && cState.collected[it.id]) {{ cls += ' picked'; dis = ' disabled'; }}
      if (it.kind === 'dist' && cState.rejectedDist[it.id]) {{ cls += ' rejected'; }}
      return '<button type="button" class="' + cls + '" data-drawer-id="' + escHtml(it.id) + '" data-drawer-kind="' + it.kind + '"' + dis + '>' + escHtml(it.label) + '</button>';
    }}).join('');
    drawerChips.querySelectorAll('[data-drawer-id]').forEach(function(btn) {{
      btn.addEventListener('click', function() {{
        var kind = btn.getAttribute('data-drawer-kind');
        var did = btn.getAttribute('data-drawer-id');
        var item = drawerItems.find(function(x) {{ return x.id === did; }});
        if (!item) return;
        if (kind === 'dist') {{
          cState.rejectedDist[did] = true;
          cState.poolFbKind = 'bad';
          cState.poolFbText = '「' + item.label + '」不收入本章核心池：' + item.reason;
        }} else {{
          cState.collected[did] = true;
          var curCnt = countKeys(cState.collected);
          cState.poolFbKind = 'ok';
          cState.poolFbText = '辨别准确！已收入「' + item.label + '」（' + curCnt + ' / ' + NODES.length + '）。'
            + (curCnt === NODES.length ? '全部核心节点已集齐，点左侧蓝色按钮进入第 2 步！' : '');
        }}
        renderConstruct();
      }});
    }});

    constructCoach.innerHTML =
      '<div style="font-size:13.5px;color:{theme["muted"]};margin-bottom:8px;">'
      + '先自己把关键词想全，再动手连关系，记得最牢。'
      + '</div>'
      + '<div class="fb-box ' + cState.poolFbKind + '">' + escHtml(cState.poolFbText) + '</div>'
      + '<div style="margin-top:12px;font-size:12.5px;color:{theme["muted"]};">'
      + '进度：已收入 <b>' + cnt + ' / ' + NODES.length + '</b> 个核心概念。'
      + '</div>';
  }}

  /* ---------- Stage 2: Tier Ranking ---------- */
  function renderStage2() {{
    var placedCnt = countKeys(cState.placed);
    tierLanes.innerHTML = TIERS.map(function(t) {{
      var inLane = NODES.filter(function(n) {{ return cState.placed[n.id] === t.rank; }});
      var isFull = inLane.length >= t.target_count;
      var chips = inLane.length
        ? inLane.map(function(n) {{ return '<span class="pool-chip">' + escHtml(n.label) + '</span>'; }}).join('')
        : '<span style="font-size:12.5px;color:{theme["subtle"]};">点击此处把右侧选中的概念放到这一层</span>';
      return '<div class="tier-lane' + (isFull ? ' full' : '') + '" id="lane-' + t.rank + '" data-lane-rank="' + t.rank + '">'
        + '<div class="lane-hd"><b>' + escHtml(t.title) + '</b><span>' + inLane.length + ' / ' + t.target_count + '</span></div>'
        + '<div class="lane-desc">' + escHtml(t.desc) + '</div>'
        + '<div class="chip-wrap">' + chips + '</div>'
        + '</div>';
    }}).join('');

    tierLanes.querySelectorAll('[data-lane-rank]').forEach(function(laneEl) {{
      laneEl.addEventListener('click', function() {{
        var targetRank = parseInt(laneEl.getAttribute('data-lane-rank'), 10);
        if (!cState.selectedRankNode) return;
        var n = nodeById[cState.selectedRankNode];
        if (!n) return;
        if (n.rank === targetRank) {{
          cState.placed[n.id] = targetRank;
          cState.rankFbKind = 'ok';
          cState.rankFbText = n.rank_ok_fb;
          var nextId = rankOrder.find(function(id) {{ return cState.placed[id] === undefined; }});
          cState.selectedRankNode = nextId || null;
        }} else {{
          cState.rankErrors += 1;
          cState.rankFbKind = 'bad';
          cState.rankFbText = '「' + n.label + '」放这里不太合适——' + n.rank_hint;
        }}
        renderConstruct();
      }});
    }});

    btnToStage3.disabled = placedCnt < NODES.length;
    if (placedCnt === NODES.length && cState.maxStage < 3) cState.maxStage = 3;

    var unplacedIds = rankOrder.filter(function(id) {{ return cState.placed[id] === undefined; }});
    var cardsHtml = unplacedIds.length
      ? '<div class="opt-list" style="margin-top:8px;">' + unplacedIds.map(function(id) {{
          var n = nodeById[id];
          var cls = 'rank-card' + (cState.selectedRankNode === id ? ' selected' : '');
          return '<button type="button" class="' + cls + '" data-rank-card="' + escHtml(id) + '">' + escHtml(n.label) + '</button>';
        }}).join('') + '</div>'
      : '<div class="fb-box ok"><b>7 个概念全部定层完成 ✓</b><br>点击左侧蓝色按钮，进入第 3 步亲手点节点连线造句！</div>';

    constructCoach.innerHTML =
      '<div class="fb-box ' + cState.rankFbKind + '">' + escHtml(cState.rankFbText) + '</div>'
      + '<div style="margin-top:12px;font-size:12.5px;font-weight:600;color:{theme["muted"]};">待摆放卡片（剩余 ' + unplacedIds.length + ' 张）：</div>'
      + cardsHtml;

    constructCoach.querySelectorAll('[data-rank-card]').forEach(function(btn) {{
      btn.addEventListener('click', function() {{
        cState.selectedRankNode = btn.getAttribute('data-rank-card');
        renderConstruct();
      }});
    }});
  }}

  /* ---------- Stage 3 & 4: Linking & Reflection ---------- */
  function drawPreviewArrow(fromId, toId) {{
    if (!previewLayer) return;
    if (!fromId || !toId) {{ previewLayer.innerHTML = ''; return; }}
    var a = constructSvg.querySelector('[data-gd-node="' + fromId + '"]');
    var b = constructSvg.querySelector('[data-gd-node="' + toId + '"]');
    if (!a || !b) {{ previewLayer.innerHTML = ''; return; }}
    var x1 = a.getAttribute('data-cx'), y1 = a.getAttribute('data-cy');
    var x2 = b.getAttribute('data-cx'), y2 = b.getAttribute('data-cy');
    previewLayer.innerHTML =
      '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" '
      + 'stroke="#2563eb" stroke-width="2.6" stroke-dasharray="6,4" opacity="0.85"/>';
  }}

  function syncConstructSvg() {{
    var activeE = cState.activeEdgeIdx !== null ? EDGES[cState.activeEdgeIdx] : null;
    constructSvg.querySelectorAll('[data-gd-node]').forEach(function(el) {{
      var nid = el.getAttribute('data-gd-node');
      el.classList.toggle('con-src', nid === cState.srcNode || (activeE && nid === activeE.from));
      el.classList.toggle('con-tgt', !!(activeE && nid === activeE.to));
      el.classList.toggle('con-hint', nid === cState.hintNodeId && nid !== cState.srcNode);
    }});
    constructSvg.querySelectorAll('[data-gd-edge]').forEach(function(el) {{
      var eidx = parseInt(el.getAttribute('data-gd-edge'), 10);
      el.classList.toggle('is-drawn', !!cState.linkedEdges[eidx]);
    }});
    if (activeE) drawPreviewArrow(activeE.from, activeE.to);
    else drawPreviewArrow(null, null);

    var bDone = backboneDoneCount();
    var cDone = crossDoneCount();
    var allDone = countKeys(cState.linkedEdges);
    linkProgress.textContent =
      '已连主干线：' + bDone + ' / ' + BACKBONE_TOTAL + ' ｜ 跨枝线：' + cDone + ' / ' + CROSS_TOTAL;
    if (bDone === BACKBONE_TOTAL && cState.maxStage < 4) cState.maxStage = 4;
    btnToStage4.classList.toggle('hidden', !(cState.stage === 3 && bDone === BACKBONE_TOTAL));

    builtPropsSummary.textContent = '我已连好的关系清单（' + allDone + ' / ' + EDGES.length + '）';
    var items = EDGES.filter(function(e) {{ return !!cState.linkedEdges[e.idx]; }}).map(function(e) {{
      var tag = cState.linkedEdges[e.idx] === 'typed' ? '（自写通过）' : '（辨析通过）';
      return '<li><b>' + escHtml(nodeById[e.from].label) + '</b> <span class="p-rel">— '
        + escHtml(e.label) + ' →</span> <b>' + escHtml(nodeById[e.to].label) + '</b> <span style="font-size:11.5px;color:{theme["muted"]};">' + tag + '</span></li>';
    }});
    builtPropsList.innerHTML = items.length ? items.join('') : '<li style="color:{theme["subtle"]};">还没有连线——先在上方点选两个概念开始建构！</li>';
  }}

  function checkTypedRelation(edge, rawInput) {{
    var txt = normTxt(rawInput);
    if (!txt) return {{ ok: false, msg: '先试着用自己的话写 3–10 个字（写出因果动词或前提条件）。' }};
    var std = normTxt(edge.label);
    if (txt.indexOf(std) !== -1 || (txt.length >= 3 && std.indexOf(txt) !== -1 && txt.length >= Math.floor(std.length * 0.6))) {{
      return {{ ok: true }};
    }}
    var groups = edge.accept_keywords || [];
    if (groups.length > 0) {{
      var allGroupsHit = groups.every(function(grp) {{
        return grp.some(function(kw) {{ return txt.indexOf(normTxt(kw)) !== -1; }});
      }});
      if (allGroupsHit) return {{ ok: true }};
    }}
    return {{ ok: false, msg: edge.missing_cond_fb }};
  }}

  function handleNodeClickInLink(nid) {{
    if (countKeys(cState.linkedEdges) === EDGES.length) return;
    cState.hintNodeId = null;
    if (cState.activeEdgeIdx !== null) {{
      cState.activeEdgeIdx = null;
      cState.showRelChoices = false;
    }}
    if (!cState.srcNode) {{
      cState.srcNode = nid;
      cState.linkFbKind = 'info';
      cState.linkFbText = '已选起点「' + nodeById[nid].label + '」——现在点击左图里它指向的「终点概念」（再点一次起点可取消）。';
      renderConstruct();
      return;
    }}
    if (cState.srcNode === nid) {{
      cState.srcNode = null;
      cState.linkFbKind = 'info';
      cState.linkFbText = '已取消起点选择。重新点选你想连接的「起点概念」→「终点概念」。';
      renderConstruct();
      return;
    }}
    var fromId = cState.srcNode;
    var toId = nid;
    var exact = EDGES.find(function(e) {{ return e.from === fromId && e.to === toId; }});
    var rev = EDGES.find(function(e) {{ return e.from === toId && e.to === fromId; }});
    if (exact) {{
      if (cState.linkedEdges[exact.idx]) {{
        cState.srcNode = null;
        cState.linkFbKind = 'info';
        cState.linkFbText = '「' + nodeById[fromId].label + ' → ' + nodeById[toId].label + '」已经连好了，试着找另一对未连节点！';
      }} else {{
        cState.activeEdgeIdx = exact.idx;
        cState.showRelChoices = false;
        cState.srcNode = null;
        cState.linkFbKind = 'info';
        cState.linkFbText = '起点与终点选准了！现在先用你自己的话写出箭头上的「关系连词或前提条件」。';
      }}
    }} else if (rev && !cState.linkedEdges[rev.idx]) {{
      cState.srcNode = null;
      cState.linkFbKind = 'bad';
      cState.linkFbText = '因果方向反了！你点的是「' + nodeById[fromId].label + ' → ' + nodeById[toId].label + '」——仔细想想：究竟是「' + nodeById[toId].label + '」决定/引发「' + nodeById[fromId].label + '」，还是反过来？调换顺序再点一次！';
    }} else {{
      cState.srcNode = null;
      cState.linkFbKind = 'bad';
      cState.linkFbText = '「' + nodeById[fromId].label + '」与「' + nodeById[toId].label + '」在本图中没有直接主命题边（中间可能隔着枢纽节点）。换一对更直接的上下游概念试试，或点下方获取起点思路提示。';
    }}
    renderConstruct();
  }}

  function renderStage34Coach() {{
    syncConstructSvg();
    var allDone = countKeys(cState.linkedEdges) === EDGES.length;
    if (allDone) {{
      var typedCnt = Object.keys(cState.linkedEdges).filter(function(k) {{ return cState.linkedEdges[k] === 'typed'; }}).length;
      var choiceCnt = EDGES.length - typedCnt;
      var reflectHtml = EDGES.map(function(e) {{
        var marked = !!cState.markedReflect[e.idx];
        return '<button type="button" class="reflect-item' + (marked ? ' marked' : '') + '" data-ref-idx="' + e.idx + '">'
          + (marked ? '★ 已标重点：' : '☆ ') + escHtml(nodeById[e.from].label) + ' — ' + escHtml(e.label) + ' → ' + escHtml(nodeById[e.to].label)
          + '</button>';
      }}).join('');
      constructCoach.innerHTML =
        '<div class="fb-box ok"><b>整张概念图已由你独立搭完 ✓</b><br>从零列关键词、分层摆位置、连线写关系并补齐了跨枝对照！</div>'
        + '<div class="stat-grid">'
        +   '<div class="stat-cell"><b>' + typedCnt + '</b><span>自写连词通过</span></div>'
        +   '<div class="stat-cell"><b>' + choiceCnt + '</b><span>参考词通过</span></div>'
        +   '<div class="stat-cell"><b>' + cState.rankErrors + '</b><span>分层调整次数</span></div>'
        + '</div>'
        + '<div style="font-size:13px;color:{theme["ink"]};font-weight:600;margin-top:6px;">自查复盘：</div>'
        + '<div style="font-size:12.5px;color:{theme["muted"]};margin-bottom:6px;">' + escHtml(REFLECT_PROMPT) + '</div>'
        + '<div style="max-height:210px;overflow-y:auto;">' + reflectHtml + '</div>'
        + '<div class="coach-actions">'
        +   '<button type="button" class="btn primary" id="btnFinGoBlank">切到第 3 档全图默想检验</button>'
        +   '<button type="button" class="btn" id="btnFinGoFull">对照完整参照图</button>'
        +   '<button type="button" class="btn" id="btnFinExport">导出 SVG</button>'
        + '</div>';
      constructCoach.querySelectorAll('[data-ref-idx]').forEach(function(btn) {{
        btn.addEventListener('click', function() {{
          var ei = parseInt(btn.getAttribute('data-ref-idx'), 10);
          cState.markedReflect[ei] = !cState.markedReflect[ei];
          renderConstruct();
        }});
      }});
      document.getElementById('btnFinGoBlank').addEventListener('click', function() {{ switchTab('blank'); setBlankLevel('L3'); }});
      document.getElementById('btnFinGoFull').addEventListener('click', function() {{ switchTab('full'); }});
      document.getElementById('btnFinExport').addEventListener('click', downloadSvg);
      return;
    }}

    if (cState.activeEdgeIdx !== null) {{
      var edge = EDGES[cState.activeEdgeIdx];
      var choicesHtml = '';
      if (cState.showRelChoices) {{
        var opts = stableShuffle([edge.label].concat(edge.distractors || []), 'rel_' + edge.idx);
        choicesHtml =
          '<div style="font-size:12.5px;color:{theme["muted"]};margin:10px 0 6px;"><b>3 个参考词</b>（选错给判据不直接翻牌）：</div>'
          + '<div class="opt-list">' + opts.map(function(c) {{
              return '<button type="button" class="opt-btn" data-rel-opt="' + escHtml(c) + '">' + escHtml(c) + '</button>';
            }}).join('') + '</div>';
      }}
      constructCoach.innerHTML =
        '<div class="step-badge">' + (edge.kind === 'cross' ? '跨枝防混连线' : '主干关系连线') + '</div>'
        + '<div class="quiz-clue">「' + escHtml(nodeById[edge.from].label) + '」 —— [ ？ ] ——→ 「' + escHtml(nodeById[edge.to].label) + '」</div>'
        + '<div class="input-row" style="margin-top:10px;">'
        +   '<input type="text" id="relInput" class="text-input" placeholder="先用自己的话写关系词或前提条件…" autocomplete="off">'
        + '</div>'
        + '<div class="coach-actions" style="margin-top:0;">'
        +   '<button type="button" class="btn primary" id="btnCheckRel">检验我的关系连词</button>'
        +   (!cState.showRelChoices ? '<button type="button" class="btn ghost" id="btnShowRelChoices">词不达意？给我 3 个参考词</button>' : '')
        +   '<button type="button" class="btn ghost" id="btnCancelPair">重选节点</button>'
        + '</div>'
        + choicesHtml
        + '<div class="fb-box ' + cState.linkFbKind + '">' + escHtml(cState.linkFbText) + '</div>';

      var relInput = document.getElementById('relInput');
      var doRelCheck = function() {{
        var res = checkTypedRelation(edge, relInput ? relInput.value : '');
        if (res.ok) {{
          cState.linkedEdges[edge.idx] = 'typed';
          cState.activeEdgeIdx = null;
          cState.showRelChoices = false;
          cState.linkFbKind = 'ok';
          cState.linkFbText = '自主造句通过！标准凝练表达为「' + edge.label + '」——' + edge.criterion;
          if (cState.stage === 3 && backboneDoneCount() === BACKBONE_TOTAL && crossDoneCount() === CROSS_TOTAL) cState.stage = 4;
          renderConstruct();
        }} else {{
          cState.linkFbKind = 'bad';
          cState.linkFbText = res.msg;
          renderConstruct();
        }}
      }};
      document.getElementById('btnCheckRel').addEventListener('click', doRelCheck);
      if (relInput) relInput.addEventListener('keydown', function(ev) {{ if (ev.key === 'Enter') doRelCheck(); }});
      var bShow = document.getElementById('btnShowRelChoices');
      if (bShow) bShow.addEventListener('click', function() {{ cState.showRelChoices = true; renderConstruct(); }});
      document.getElementById('btnCancelPair').addEventListener('click', function() {{
        cState.activeEdgeIdx = null; cState.showRelChoices = false; renderConstruct();
      }});
      constructCoach.querySelectorAll('[data-rel-opt]').forEach(function(btn) {{
        btn.addEventListener('click', function() {{
          var val = btn.getAttribute('data-rel-opt');
          if (val === edge.label) {{
            cState.linkedEdges[edge.idx] = 'choice';
            cState.activeEdgeIdx = null;
            cState.showRelChoices = false;
            cState.linkFbKind = 'ok';
            cState.linkFbText = '辨析准确！边「' + edge.label + '」已连入概念图——' + edge.criterion;
            if (cState.stage === 3 && backboneDoneCount() === BACKBONE_TOTAL && crossDoneCount() === CROSS_TOTAL) cState.stage = 4;
            renderConstruct();
          }} else {{
            cState.linkFbKind = 'bad';
            cState.linkFbText = '此处不填「' + val + '」——' + edge.criterion;
            renderConstruct();
          }}
        }});
      }});
      return;
    }}

    var isCrossFocus = cState.stage === 4;
    var remText = isCrossFocus
      ? '还剩 <b>' + (CROSS_TOTAL - crossDoneCount()) + '</b> 条跨枝连线待发现（在左图不同分支的节点之间点选起点→终点）。'
      : '主干线已连 <b>' + backboneDoneCount() + ' / ' + BACKBONE_TOTAL + '</b> 条（跨枝线已连 ' + crossDoneCount() + ' / ' + CROSS_TOTAL + ' 条）。';

    constructCoach.innerHTML =
      '<div style="font-size:13.3px;color:{theme["muted"]};">' + remText + '</div>'
      + '<div class="fb-box ' + cState.linkFbKind + '">' + escHtml(cState.linkFbText) + '</div>'
      + '<div class="coach-actions">'
      +   '<button type="button" class="btn ghost" id="btnSuggestPair">' + (isCrossFocus ? '给我一条跨枝起点提示' : '没头绪？给我一个起点思路提示') + '</button>'
      + '</div>';

    document.getElementById('btnSuggestPair').addEventListener('click', function() {{
      var targetEdge = isCrossFocus
        ? EDGES.find(function(e) {{ return e.kind === 'cross' && !cState.linkedEdges[e.idx]; }})
        : EDGES.find(function(e) {{ return e.kind !== 'cross' && !cState.linkedEdges[e.idx]; }});
      if (!targetEdge) targetEdge = EDGES.find(function(e) {{ return !cState.linkedEdges[e.idx]; }});
      if (!targetEdge) return;
      cState.hintNodeId = targetEdge.from;
      cState.linkFbKind = 'info';
      cState.linkFbText = '思路提示（不直接连线）：' + targetEdge.start_prompt;
      renderConstruct();
    }});
  }}

  function renderConstruct() {{
    renderStepper();
    if (cState.stage === 1) renderStage1();
    else if (cState.stage === 2) renderStage2();
    else renderStage34Coach();
  }}

  btnPoolAdd.addEventListener('click', handlePoolSubmit);
  poolInput.addEventListener('keydown', function(ev) {{ if (ev.key === 'Enter') handlePoolSubmit(); }});
  btnToggleDrawer.addEventListener('click', function() {{ cState.drawerOpen = !cState.drawerOpen; renderConstruct(); }});
  btnCheckPool.addEventListener('click', function() {{
    var missing = NODES.filter(function(n) {{ return !cState.collected[n.id]; }});
    if (!missing.length) {{
      cState.poolFbKind = 'ok';
      cState.poolFbText = '全部 ' + NODES.length + ' 个核心词已集齐！点击蓝色按钮进入下一步分层摆位置。';
    }} else {{
      cState.poolFbKind = 'info';
      cState.poolFbText = '还漏了 ' + missing.length + ' 个核心节点（先不剧透名字），听一个情境追问：' + missing[0].probe_q;
    }}
    renderConstruct();
  }});
  btnToStage2.addEventListener('click', function() {{ setStage(2); }});
  btnToStage3.addEventListener('click', function() {{ setStage(3); }});
  btnToStage4.addEventListener('click', function() {{ setStage(4); }});
  stepBtns.forEach(function(btn) {{
    btn.addEventListener('click', function() {{
      var target = parseInt(btn.getAttribute('data-cstage'), 10);
      if (target <= cState.maxStage) setStage(target);
    }});
  }});
  constructSvg.querySelectorAll('[data-gd-node]').forEach(function(el) {{
    el.addEventListener('click', function() {{
      handleNodeClickInLink(el.getAttribute('data-gd-node'));
    }});
  }});
  btnResetConstruct.addEventListener('click', function() {{
    cState.stage = 1; cState.maxStage = 1;
    cState.collected = {{}}; cState.rejectedDist = {{}}; cState.drawerOpen = false;
    cState.placed = {{}}; cState.selectedRankNode = null; cState.rankErrors = 0;
    cState.linkedEdges = {{}}; cState.srcNode = null; cState.activeEdgeIdx = null;
    cState.showRelChoices = false; cState.hintNodeId = null; cState.markedReflect = {{}};
    cState.poolFbKind = 'info'; cState.poolFbText = '已清空，重新开始第 1 步列关键词！';
    cState.rankFbKind = 'info'; cState.rankFbText = '先在下方选 1 张卡片，再点左侧对应的层级区域放进去。';
    cState.linkFbKind = 'info'; cState.linkFbText = '请在左图依次点击「起点概念」→「终点概念」，亲手搭出关系。';
    renderConstruct();
  }});

  /* ================= Tab 2: Blank Recall (v0.3 L1/L2/L3 Engine) ================= */
  var blankSvg = document.getElementById('blankSvg');
  var blankStatus = document.getElementById('blankStatus');
  var lvlDesc = document.getElementById('lvlDesc');
  var blankQuizPanel = document.getElementById('blankQuizPanel');
  var btnRetryRed = document.getElementById('btnRetryRed');
  var btnResetBlank = document.getElementById('btnResetBlank');
  var lvlBtns = {{
    L1: document.getElementById('btnLvl1'),
    L2: document.getElementById('btnLvl2'),
    L3: document.getElementById('btnLvl3')
  }};
  var bState = {{
    level: 'L1',
    targetIds: LEVELS.L1.ids.slice(),
    statusMap: {{}},
    activeSid: null,
    recallRevealed: false,
    wrongText: ''
  }};

  function setSlotVisual(sid, st) {{
    var el = blankSvg.querySelector('[data-slot-id="' + sid + '"]');
    if (!el) return;
    var slot = SLOTS[sid];
    var lbl = el.querySelector('.dg-label');
    el.classList.remove('slot-masked', 'slot-ok', 'slot-red', 'slot-active');
    if (st === 'masked') {{
      el.classList.add('slot-masked');
      if (lbl) lbl.textContent = slot.kind === 'edge' ? '？ 关系词' : '？ 点击作答';
    }} else if (st === 'ok') {{
      el.classList.add('slot-ok');
      if (lbl) lbl.textContent = slot.answer;
    }} else if (st === 'red') {{
      el.classList.add('slot-red');
      if (lbl) lbl.textContent = slot.answer;
    }} else {{
      if (lbl) lbl.textContent = slot.answer;
    }}
    if (bState.activeSid === sid) el.classList.add('slot-active');
  }}

  function syncBlankCanvas() {{
    var okCnt = 0, redCnt = 0;
    Object.keys(SLOTS).forEach(function(sid) {{
      var st = bState.statusMap[sid] || 'open';
      setSlotVisual(sid, st);
      if (st === 'ok') okCnt += 1;
      if (st === 'red') redCnt += 1;
    }});
    var total = bState.targetIds.length;
    var lv = LEVELS[bState.level];
    blankStatus.textContent =
      '当前档位：' + lv.name + ' ｜ 已稳过 ' + okCnt + ' / ' + total
      + ' ｜ 标红待重测 ' + redCnt
      + (okCnt === total && total > 0 ? '（本档全部稳过！）' : '');
    btnRetryRed.textContent = '只重测标红空位（' + redCnt + '）';
    btnRetryRed.classList.toggle('hidden', redCnt === 0);
  }}

  function visibleName(sid) {{
    var s = SLOTS[sid];
    if (!s) return '（未知）';
    if (bState.statusMap[sid] === 'masked') return s.kind === 'edge' ? '？关系词' : '待重建概念';
    return s.answer;
  }}

  function buildDynamicClue(slot) {{
    if (slot.kind === 'edge') {{
      return '「' + visibleName(slot.from_id) + '」 —— [ ？ ] ——→ 「' + visibleName(slot.to_id) + '」';
    }}
    var parts = [];
    (slot.in_refs || []).forEach(function(r) {{
      parts.push('「' + visibleName('n-' + r.from) + '」—' + visibleName(r.edge) + '→ [ ？ ]');
    }});
    (slot.out_refs || []).forEach(function(r) {{
      parts.push('[ ？ ]—' + visibleName(r.edge) + '→「' + visibleName('n-' + r.to) + '」');
    }});
    return parts.length ? parts.slice(0, 2).join(' ； ') : ('第 ' + (slot.rank || 2) + ' 层核心概念位');
  }}

  function renderQuizPanel() {{
    var sid = bState.activeSid;
    var badge = document.getElementById('blankLvlBadge');
    var lv = LEVELS[bState.level];
    if (badge) badge.textContent = lv.short || bState.level;
    if (!sid || !SLOTS[sid]) {{
      var rem = bState.targetIds.filter(function(id) {{ return bState.statusMap[id] === 'masked'; }}).length;
      blankQuizPanel.innerHTML =
        '<div style="font-size:13.5px;color:{theme["muted"]};line-height:1.65;">'
        + '<p style="margin:0 0 8px;"><b>操作说明：</b>点击左侧图中任意<b style="color:{theme["blank_text"]};">黄色虚线槽</b>，这里会立刻出现对应的选择题或核对区。</p>'
        + '<p style="margin:0;">当前本档还剩 <b>' + rem + '</b> 个待填虚线槽。</p>'
        + '</div>';
      return;
    }}
    var slot = SLOTS[sid];
    var clueText = buildDynamicClue(slot);
    var kindTag = slot.kind === 'edge' ? '关系连词辨析' : '核心概念反推';

    if (lv.mode === 'choice') {{
      var choices = stableShuffle([slot.answer].concat(slot.distractors || []), slot.id);
      var pills = choices.map(function(c, idx) {{
        return '<button type="button" class="opt-btn" data-quiz-choice="' + escHtml(c) + '" data-quiz-idx="' + idx + '">' + escHtml(c) + '</button>';
      }}).join('');
      var fb = bState.wrongText ? '<div class="quiz-fb bad">' + escHtml(bState.wrongText) + '</div>' : '';
      blankQuizPanel.innerHTML =
        '<div class="step-badge">' + kindTag + '</div>'
        + '<div class="quiz-clue">' + escHtml(clueText) + '</div>'
        + '<div class="opt-list" style="margin-top:10px;">' + pills + '</div>'
        + fb;
      blankQuizPanel.querySelectorAll('[data-quiz-choice]').forEach(function(btn) {{
        btn.addEventListener('click', function() {{
          var val = btn.getAttribute('data-quiz-choice');
          if (val === slot.answer) {{
            bState.statusMap[sid] = 'ok'; bState.wrongText = ''; bState.activeSid = null;
            syncBlankCanvas(); renderQuizPanel();
          }} else {{
            bState.wrongText = '此处不填「' + val + '」——' + slot.criterion;
            renderQuizPanel();
          }}
        }});
      }});
    }} else {{
      var body = !bState.recallRevealed
        ? '<div style="font-size:13.2px;color:{theme["muted"]};margin-top:8px;">先在脑中默想（或草稿纸写下）这个蓝色高亮空位的概念/关系词，想好再翻开核对：</div>'
          + '<div class="coach-actions"><button type="button" class="btn primary" id="btnRecallReveal">我想好了，翻开核对</button></div>'
        : '<div class="recall-ans"><b>参考内容：</b>' + escHtml(slot.answer)
          + (slot.sub ? '<div style="font-size:12.5px;color:{theme["muted"]};margin-top:4px;">关键特征/前提：' + escHtml(slot.sub) + '</div>' : '')
          + '</div><div class="coach-actions">'
          + '<button type="button" class="btn primary" id="btnRateOk">我想对了 ✓</button>'
          + '<button type="button" class="btn warn" id="btnRateRed">没想起来（标红重测）</button>'
          + '</div>';
      blankQuizPanel.innerHTML =
        '<div class="step-badge">第 3 档默想 · ' + kindTag + '</div>'
        + '<div class="quiz-clue">' + escHtml(clueText) + '</div>'
        + body;
      var bRev = document.getElementById('btnRecallReveal');
      if (bRev) bRev.addEventListener('click', function() {{ bState.recallRevealed = true; renderQuizPanel(); }});
      var bOk = document.getElementById('btnRateOk');
      if (bOk) bOk.addEventListener('click', function() {{
        bState.statusMap[sid] = 'ok'; bState.activeSid = null; bState.recallRevealed = false;
        syncBlankCanvas(); renderQuizPanel();
      }});
      var bRed = document.getElementById('btnRateRed');
      if (bRed) bRed.addEventListener('click', function() {{
        bState.statusMap[sid] = 'red'; bState.activeSid = null; bState.recallRevealed = false;
        syncBlankCanvas(); renderQuizPanel();
      }});
    }}
  }}

  function setBlankLevel(lvlKey, customIds) {{
    bState.level = lvlKey;
    bState.targetIds = (customIds || LEVELS[lvlKey].ids).slice();
    bState.statusMap = {{}};
    bState.targetIds.forEach(function(sid) {{ bState.statusMap[sid] = 'masked'; }});
    bState.activeSid = null; bState.recallRevealed = false; bState.wrongText = '';
    Object.keys(lvlBtns).forEach(function(k) {{
      if (lvlBtns[k]) lvlBtns[k].classList.toggle('active', k === lvlKey);
    }});
    lvlDesc.textContent = customIds
      ? '针对刚才标红的 ' + customIds.length + ' 处薄弱空位定向重测（其余已稳过项保留显示）'
      : LEVELS[lvlKey].desc;
    syncBlankCanvas(); renderQuizPanel();
  }}

  blankSvg.querySelectorAll('[data-slot-id]').forEach(function(el) {{
    el.addEventListener('click', function() {{
      var sid = el.getAttribute('data-slot-id');
      var st = bState.statusMap[sid];
      if (st !== 'masked' && st !== 'red') return;
      bState.activeSid = sid; bState.wrongText = ''; bState.recallRevealed = false;
      syncBlankCanvas(); renderQuizPanel();
    }});
  }});

  Object.keys(lvlBtns).forEach(function(k) {{
    if (lvlBtns[k]) lvlBtns[k].addEventListener('click', function() {{ setBlankLevel(k); }});
  }});
  btnResetBlank.addEventListener('click', function() {{ setBlankLevel(bState.level); }});
  btnRetryRed.addEventListener('click', function() {{
    var reds = Object.keys(bState.statusMap).filter(function(sid) {{ return bState.statusMap[sid] === 'red'; }});
    if (reds.length) setBlankLevel(bState.level, reds);
  }});

  tabConstruct.addEventListener('click', function() {{ switchTab('construct'); }});
  tabBlank.addEventListener('click', function() {{ switchTab('blank'); }});
  tabFull.addEventListener('click', function() {{ switchTab('full'); }});

  renderConstruct();
  setBlankLevel('L1');
}})();
</script>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Build SmartNote structure/concept diagrams (SVG/HTML/Mermaid/Guide).")
    ap.add_argument("--input", required=True, help="Path to diagram JSON spec")
    ap.add_argument("--out-dir", required=True, help="Output directory")
    ap.add_argument("--theme", choices=["ebook", "scroll"], default="ebook")
    ap.add_argument("--max-nodes", type=int, default=12)
    args = ap.parse_args()

    in_path = pathlib.Path(args.input)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(in_path.read_text(encoding="utf-8"))
    validate_spec(data, max_nodes=args.max_nodes)
    validate_build_steps(data)
    validate_construct_spec(data)
    theme = THEMES[args.theme]
    did = data["id"]

    if data["mode"] == "structure":
        full_svg, _ = render_structure_svg(data, theme, blank=False, interactive=False)
        blank_svg_print, _ = render_structure_svg(data, theme, blank=True, interactive=False)
        blank_svg_inter, blanks_meta = render_structure_svg(data, theme, blank=True, interactive=True)
    else:
        full_svg, _ = render_concept_svg(data, theme, blank=False, interactive=False)
        blank_svg_print, _ = render_concept_svg(data, theme, blank=True, interactive=False)
        blank_svg_inter, blanks_meta = render_concept_svg(data, theme, blank=True, interactive=True)

    (out_dir / f"{did}_full.svg").write_text(full_svg, encoding="utf-8")
    (out_dir / f"{did}_blank.svg").write_text(blank_svg_print, encoding="utf-8")
    (out_dir / f"{did}.mmd").write_text(to_mermaid(data), encoding="utf-8")
    (out_dir / f"{did}_interactive.html").write_text(
        inject_svg_zoom_lightbox(
            build_interactive_html(data, full_svg, blank_svg_inter, blanks_meta, args.theme),
            theme, did,
        ),
        encoding="utf-8",
    )
    (out_dir / f"{did}_guide.md").write_text(build_guide_md(data), encoding="utf-8")

    extra = ""
    if data.get("build_steps"):
        (out_dir / f"{did}_guided_draw.html").write_text(
            inject_svg_zoom_lightbox(
                build_guided_draw_html(data, full_svg, blank_svg_inter, blanks_meta, args.theme),
                theme, did,
            ),
            encoding="utf-8",
        )
        extra += f", guided_steps={len(data['build_steps'])}"
    if data.get("construct"):
        (out_dir / f"{did}_v04_construct.html").write_text(
            inject_svg_zoom_lightbox(
                build_construct_workbench_html(data, full_svg, args.theme),
                theme, did,
            ),
            encoding="utf-8",
        )
        extra += f", construct_v04=1"

    print(f"OK [{data['mode']}] {did}: blanks={len(blanks_meta)}{extra} -> {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
