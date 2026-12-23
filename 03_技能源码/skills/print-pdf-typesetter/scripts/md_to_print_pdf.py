#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generic Markdown -> A4 Print-Ready PDF converter for SmartNote.

Enforces:
- Paper: A4
- Minimum font size: 12pt (小四号) across body, tables, blockquotes, code, math, footer
- Line height: 1.2
- Fonts: English/digits Times New Roman, Chinese Songti (Songti SC / STSong / SimSun)
- Paragraph first-line indent: 2em
- Per-document standalone PDF output
"""

import argparse
import html as html_lib
import os
import re
import subprocess
import sys
import tempfile

DEFAULT_OUT_DIR = os.path.join(os.getcwd(), "output", "print_pdf")
CHROME_BIN = os.environ.get(
    "CHROME_BIN",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)

PRINT_CSS = r"""
@page {
  size: A4;
  margin: 19mm 20mm 21mm 20mm;
  @bottom-center {
    content: "第 " counter(page) " 页 / 共 " counter(pages) " 页";
    font-family: "Times New Roman", "Songti SC", "STSong", "SimSun", serif;
    font-size: 12pt;
    color: #444444;
  }
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  background: #ffffff;
  color: #111111;
  font-family: "Times New Roman", "Songti SC", "STSong", "SimSun", serif;
  font-size: 12pt;
  line-height: 1.2;
}
.doc-wrap { width: 100%; }
h1, h2, h3, h4 {
  font-family: "Times New Roman", "Songti SC", "STSong", "SimSun", serif;
  font-weight: bold;
  line-height: 1.2;
  color: #111111;
  break-after: avoid;
  page-break-after: avoid;
}
h1 {
  font-size: 18pt;
  text-align: center;
  margin: 0 0 12pt 0;
  padding-bottom: 7pt;
  border-bottom: 1.5pt solid #222222;
  letter-spacing: 0.04em;
}
h2 {
  font-size: 15pt;
  margin: 14pt 0 7pt 0;
  padding-left: 8pt;
  border-left: 3.5pt solid #2c4a6f;
  color: #162940;
}
h3 {
  font-size: 13.5pt;
  margin: 11pt 0 5pt 0;
  color: #243b55;
}
h4 {
  font-size: 12pt;
  margin: 8pt 0 4pt 0;
  color: #2c4a6f;
}
p {
  font-size: 12pt;
  line-height: 1.2;
  text-indent: 2em;
  margin: 4pt 0;
  text-align: justify;
  word-break: break-word;
}
p.img-wrap, p.math-wrap {
  text-indent: 0;
  text-align: center;
  margin: 7pt 0;
  break-inside: avoid;
}
ul, ol {
  margin: 4pt 0 6pt 0;
  padding-left: 2.2em;
  font-size: 12pt;
  line-height: 1.2;
}
li {
  margin: 3pt 0;
  font-size: 12pt;
  line-height: 1.2;
}
li > p { text-indent: 0; margin: 2pt 0; }
blockquote {
  margin: 7pt 0;
  padding: 6pt 10pt;
  border-left: 3pt solid #6b7b8c;
  background: #f7f8fa;
  font-size: 12pt;
  line-height: 1.2;
}
blockquote p { margin: 3pt 0; text-indent: 2em; }
blockquote p.img-wrap { text-indent: 0; }
table {
  width: 100%;
  border-collapse: collapse;
  margin: 7pt 0 9pt 0;
  font-size: 12pt;
  line-height: 1.2;
  table-layout: auto;
}
thead { display: table-header-group; }
tr { break-inside: avoid; page-break-inside: avoid; }
th, td {
  border: 0.75pt solid #555555;
  padding: 5pt 7pt;
  font-size: 12pt;
  line-height: 1.2;
  text-align: left;
  vertical-align: top;
}
th {
  background: #edf1f6;
  font-weight: bold;
  color: #111111;
}
td p, th p { text-indent: 0; margin: 2pt 0; }
code, pre, kbd, samp {
  font-family: "Times New Roman", "Songti SC", "STSong", "SimSun", serif;
  font-size: 12pt;
  line-height: 1.2;
}
code {
  background: #f3f4f6;
  padding: 0 3pt;
  border-radius: 2pt;
}
pre {
  background: #f6f7f9;
  border: 0.75pt solid #cccccc;
  padding: 7pt 9pt;
  margin: 6pt 0;
  white-space: pre-wrap;
  word-break: break-word;
}
math {
  font-family: "Times New Roman", "Songti SC", "STSong", "SimSun", serif;
  font-size: 12pt;
}
hr {
  border: none;
  border-top: 0.75pt solid #bbbbbb;
  margin: 10pt 0;
}
img {
  max-width: 92%;
  max-height: 92mm;
  height: auto;
  display: block;
  margin: 4pt auto;
  border: 0.5pt solid #d8d8d8;
}
.mermaid-card {
  margin: 8pt 0;
  padding: 8pt 10pt;
  border: 0.75pt solid #b8c4d0;
  background: #fbfcfd;
  break-inside: avoid;
}
.mermaid-cap {
  font-size: 12pt;
  font-weight: bold;
  color: #162940;
  margin-bottom: 5pt;
  text-align: center;
}
"""


def parse_mermaid_flowchart_to_svg(code_str: str) -> str:
    """Lightweight offline layered-DAG SVG renderer for Mermaid flowchart TD/TB blocks."""
    lines = [ln.strip() for ln in code_str.splitlines() if ln.strip() and not ln.strip().startswith("%%")]
    if not lines or not re.match(r"^(flowchart|graph)\s+(TD|TB)\b", lines[0], re.I):
        # Fallback to styled preformatted block (still >= 12pt)
        return f"<pre>{html_lib.escape(code_str)}</pre>"

    nodes = {}  # id -> (label, shape)
    edges = []  # (src, dst, label)

    def reg_node(token: str) -> str:
        token = token.strip()
        m = re.match(r'^([A-Za-z0-9_]+)\s*([\[\{\(]+)\s*"?(.+?)"?\s*([\]\}\)]+)$', token)
        if m:
            nid, open_b, lbl, _ = m.groups()
            shape = "diamond" if "{" in open_b else "rect"
            nodes[nid] = (lbl, shape)
            return nid
        m2 = re.match(r"^([A-Za-z0-9_]+)$", token)
        if m2:
            nid = m2.group(1)
            if nid not in nodes:
                nodes[nid] = (nid, "rect")
            return nid
        return ""

    for ln in lines[1:]:
        if "-->" in ln:
            # Handle optional |label|
            m_edge = re.match(r'^(.+?)\s*-->(?:\s*\|"?([^"|]+)"?\|)?\s*(.+)$', ln)
            if m_edge:
                left, elbl, right = m_edge.groups()
                u = reg_node(left)
                v = reg_node(right)
                if u and v:
                    edges.append((u, v, (elbl or "").strip()))
        else:
            reg_node(ln)

    if not nodes or not edges:
        return f"<pre>{html_lib.escape(code_str)}</pre>"

    # Topological layering
    indeg = {nid: 0 for nid in nodes}
    adj = {nid: [] for nid in nodes}
    for u, v, _ in edges:
        adj[u].append(v)
        indeg[v] += 1

    layer = {nid: 0 for nid in nodes}
    queue = [nid for nid, d in indeg.items() if d == 0]
    if not queue:
        queue = [next(iter(nodes))]
    visited = set()
    idx = 0
    while idx < len(queue):
        u = queue[idx]
        idx += 1
        if u in visited:
            continue
        visited.add(u)
        for v in adj[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            queue.append(v)

    by_layer = {}
    for nid in nodes:
        by_layer.setdefault(layer[nid], []).append(nid)

    W = 680
    layer_h = 88
    box_h = 46
    top_pad = 12
    H = top_pad + len(by_layer) * layer_h + 10

    pos = {}  # nid -> (cx, cy, w, h)
    for ly in sorted(by_layer):
        row = by_layer[ly]
        col_w = (W - 24) / len(row)
        for i, nid in enumerate(row):
            bw = min(col_w - 14, 420)
            cx = 12 + col_w * (i + 0.5)
            cy = top_pad + ly * layer_h + box_h / 2
            pos[nid] = (cx, cy, bw, box_h)

    def wrap_text(txt: str, max_chars: int):
        if len(txt) <= max_chars:
            return [txt]
        mid = len(txt) // 2
        return [txt[:mid], txt[mid:]]

    parts = [
        '<div class="mermaid-card">',
        '<div class="mermaid-cap">【思维导图】</div>',
        f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" '
        'style="font-family:\'Times New Roman\',\'Songti SC\',\'STSong\',serif;font-size:15px;">',
        '<defs><marker id="arrG" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
        '<path d="M0,1 L7,4 L0,7 Z" fill="#2c4a6f"/></marker></defs>',
    ]

    for u, v, elbl in edges:
        x1, y1, _, h1 = pos[u]
        x2, y2, _, h2 = pos[v]
        sy = y1 + h1 / 2
        ey = y2 - h2 / 2 - 2
        parts.append(f'<path d="M{x1:.1f},{sy:.1f} L{x2:.1f},{ey:.1f}" stroke="#2c4a6f" stroke-width="1.3" fill="none" marker-end="url(#arrG)"/>')
        if elbl:
            mx, my = (x1 + x2) / 2, (sy + ey) / 2
            lw = max(44, len(elbl) * 14 + 10)
            parts.append(f'<rect x="{mx - lw/2:.1f}" y="{my - 10:.1f}" width="{lw:.1f}" height="18" fill="#fbfcfd"/>')
            parts.append(f'<text x="{mx:.1f}" y="{my + 4:.1f}" text-anchor="middle" fill="#2c4a6f" font-size="14">{html_lib.escape(elbl)}</text>')

    for nid, (lbl, shape) in nodes.items():
        cx, cy, bw, bh = pos[nid]
        fill = "#fffdf6" if shape == "diamond" else "#f4f7fb"
        stroke = "#6d4e12" if shape == "diamond" else "#2c4a6f"
        parts.append(f'<rect x="{cx - bw/2:.1f}" y="{cy - bh/2:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
        max_c = max(10, int(bw / 16))
        lines_t = wrap_text(lbl, max_c)
        if len(lines_t) == 1:
            parts.append(f'<text x="{cx:.1f}" y="{cy + 5:.1f}" text-anchor="middle" fill="#111">{html_lib.escape(lines_t[0])}</text>')
        else:
            parts.append(f'<text x="{cx:.1f}" y="{cy - 4:.1f}" text-anchor="middle" fill="#111">{html_lib.escape(lines_t[0])}</text>')
            parts.append(f'<text x="{cx:.1f}" y="{cy + 15:.1f}" text-anchor="middle" fill="#111">{html_lib.escape(lines_t[1])}</text>')

    parts.append("</svg></div>")
    return "\n".join(parts)


def preprocess_markdown(md_text: str, src_dir: str) -> str:
    md_text = re.sub(r"```mermaid\s*\n(.*?)```", lambda m: parse_mermaid_flowchart_to_svg(m.group(1)), md_text, flags=re.S)

    def repl_img(m):
        alt = m.group(1)
        rel = m.group(2).strip()
        if rel.startswith(("http://", "https://", "file://", "data:")):
            return m.group(0)
        abs_p = os.path.abspath(os.path.join(src_dir, rel))
        return f"![{alt}](file://{abs_p})"

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, md_text)


def postprocess_html(body_html: str) -> str:
    body_html = re.sub(r"<p>\s*(<img\b[^>]*>)\s*</p>", r'<p class="img-wrap">\1</p>', body_html)
    body_html = re.sub(r'<p>\s*(<math display="block"[\s\S]*?</math>)\s*</p>', r'<p class="math-wrap">\1</p>', body_html)
    return body_html


def convert_markdown_to_pdf(src_md: str, out_pdf: str) -> None:
    src_md = os.path.abspath(src_md)
    if not os.path.exists(src_md):
        raise FileNotFoundError(f"Markdown not found: {src_md}")

    with open(src_md, "r", encoding="utf-8") as f:
        md_text = f.read()

    md_proc = preprocess_markdown(md_text, os.path.dirname(src_md))
    res = subprocess.run(
        ["pandoc", "-f", "markdown+tex_math_dollars+pipe_tables+task_lists+strikeout", "--mathml", "-t", "html"],
        input=md_proc,
        text=True,
        capture_output=True,
        check=True,
    )
    body_html = postprocess_html(res.stdout)
    title = os.path.splitext(os.path.basename(out_pdf))[0]

    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{html_lib.escape(title)}</title>
<style>{PRINT_CSS}</style>
</head>
<body>
<div class="doc-wrap">
{body_html}
</div>
</body>
</html>
"""
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(full_html)
        html_path = tf.name

    try:
        subprocess.run(
            [
                CHROME_BIN,
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                "--allow-file-access-from-files",
                "--no-pdf-header-footer",
                f"--print-to-pdf={out_pdf}",
                f"file://{html_path}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        os.remove(html_path)

    info = subprocess.run(["pdfinfo", out_pdf], capture_output=True, text=True).stdout
    pages = [ln.split(":")[1].strip() for ln in info.splitlines() if ln.startswith("Pages:")]
    print(f"OK: {out_pdf} | pages={pages[0] if pages else '?'} | {os.path.getsize(out_pdf)} bytes")


def main():
    parser = argparse.ArgumentParser(description="Convert Markdown docs to A4 print-ready PDFs.")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Output directory for standalone PDFs")
    parser.add_argument("--map", action="append", default=[], help="Explicit output_name.pdf=/path/to/doc.md mapping")
    parser.add_argument("inputs", nargs="*", help="Input .md file paths")
    args = parser.parse_args()

    jobs = []
    for item in args.map:
        if "=" not in item:
            print(f"Invalid --map argument: {item}", file=sys.stderr)
            sys.exit(1)
        out_name, src = item.split("=", 1)
        jobs.append((src.strip(), os.path.join(args.out_dir, out_name.strip())))

    for src in args.inputs:
        base = os.path.splitext(os.path.basename(src))[0] + ".pdf"
        jobs.append((src, os.path.join(args.out_dir, base)))

    if not jobs:
        parser.print_help()
        sys.exit(1)

    for src, dst in jobs:
        convert_markdown_to_pdf(src, dst)


if __name__ == "__main__":
    main()
