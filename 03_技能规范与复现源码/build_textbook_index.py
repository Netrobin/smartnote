#!/usr/bin/env python3
"""Scan 教材文本/ under the share bundle and emit textbook_index.json (example paths)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SHARE_ROOT = Path(__file__).resolve().parents[1]
TEXTBOOK_ROOT = SHARE_ROOT / "教材文本"  # 例：教材文本/数学/人教B版-数学-选择性必修第一册/clean.md
OUTPUT_PATH = Path(__file__).resolve().parent / "textbook_index.json"

SUBJECT_MAP = {
    "数学B版": "数学",
    "物理": "物理",
    "化学": "化学",
    "生物": "生物",
}

CN_DIGIT = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

CHAPTER_RE = re.compile(
    r"^#\s+第\s*([0-9一二三四五六七八九十]+)\s*章\s*(.*)$"
)
SEC3_RE = re.compile(r"^###\s+(\d+\.\d+\.\d+)\s+(.+)$")
SEC2_RE = re.compile(r"^##\s+(\d+\.\d+)\s+(.+)$")
SEC_PHYS_RE = re.compile(r"^##\s+(\d+)\s+(.+)$")
SEC_BIO_RE = re.compile(r"^##\s+第\s*(\d+)\s*节\s+(.+)$")
SEC_CHEM_CN_RE = re.compile(r"^##\s+第\s*([一二三四五六七八九十\d]+)\s*节\s*(.*)$")


def rel_path(path: Path) -> str:
    return path.relative_to(SHARE_ROOT).as_posix()


def parse_chapter_number(raw: str) -> int | None:
    raw = raw.strip()
    if raw.isdigit():
        return int(raw)
    if raw in CN_DIGIT:
        return CN_DIGIT[raw]
    if len(raw) == 2 and raw[0] == "十" and raw[1] in CN_DIGIT:
        return 10 + CN_DIGIT[raw[1]]
    if len(raw) == 2 and raw[0] in CN_DIGIT and raw[1] == "十":
        return CN_DIGIT[raw[0]] * 10
    return None


def chapter_title_line(line: str) -> tuple[int | None, str]:
    m = CHAPTER_RE.match(line.strip())
    if not m:
        return None, ""
    num_raw, rest = m.group(1), m.group(2).strip()
    num = parse_chapter_number(num_raw)
    title = f"第{num_raw}章"
    if rest:
        title = f"{title} {rest}" if "章" not in rest[:3] else f"第{num_raw}章{rest}"
    # Normalize titles like "第一章物质及其变化"
    if rest and not title.endswith(rest):
        title = f"第{num_raw}章 {rest}".replace("第第", "第")
    return num, title.strip()


def collect_section_headings(chapter_lines: list[tuple[int, str]], chapter_num: int | None) -> list[dict[str, Any]]:
    """Pick the best-grain section headings available inside one chapter."""
    candidates: list[tuple[str, str, int, int]] = []  # priority, id, title, line

    for line_no, line in chapter_lines:
        stripped = line.strip()
        m3 = SEC3_RE.match(stripped)
        if m3:
            candidates.append(("3", m3.group(1), m3.group(2).strip(), line_no))
            continue
        m2 = SEC2_RE.match(stripped)
        if m2:
            candidates.append(("2", m2.group(1), m2.group(2).strip(), line_no))
            continue
        mb = SEC_BIO_RE.match(stripped)
        if mb and chapter_num is not None:
            sid = f"{chapter_num}.{int(mb.group(1))}"
            candidates.append(("bio", sid, mb.group(2).strip(), line_no))
            continue
        mc = SEC_CHEM_CN_RE.match(stripped)
        if mc and chapter_num is not None:
            sec_n = parse_chapter_number(mc.group(1)) or int(mc.group(1))
            sid = f"{chapter_num}.{sec_n}"
            title = mc.group(2).strip() or f"第{mc.group(1)}节"
            candidates.append(("chem", sid, title, line_no))
            continue
        mp = SEC_PHYS_RE.match(stripped)
        if mp and chapter_num is not None:
            sid = f"{chapter_num}.{int(mp.group(1))}"
            candidates.append(("phys", sid, mp.group(2).strip(), line_no))

    if not candidates:
        return []

    priorities = {c[0] for c in candidates}
    if "3" in priorities:
        use = [c for c in candidates if c[0] == "3"]
    elif "2" in priorities:
        use = [c for c in candidates if c[0] == "2"]
    elif "bio" in priorities:
        use = [c for c in candidates if c[0] == "bio"]
    elif "chem" in priorities:
        use = [c for c in candidates if c[0] == "chem"]
    else:
        use = [c for c in candidates if c[0] == "phys"]

    use.sort(key=lambda x: x[3])
    sections: list[dict[str, Any]] = []
    for _, sid, title, line_start in use:
        sections.append({"id": sid, "title": title, "line_start": line_start, "line_end": 0})
    return sections


def parse_clean_md(clean_path: Path) -> list[dict[str, Any]]:
    lines = clean_path.read_text(encoding="utf-8").splitlines()
    chapters: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    buf: list[tuple[int, str]] = []

    def flush() -> None:
        nonlocal current, buf
        if not current:
            return
        sections = collect_section_headings(buf, current.get("chapter_num"))
        for i, sec in enumerate(sections):
            if i + 1 < len(sections):
                sec["line_end"] = sections[i + 1]["line_start"] - 1
            else:
                sec["line_end"] = current["chapter_line_end"]
        current["sections"] = sections
        current.pop("chapter_num", None)
        current.pop("chapter_line_end", None)
        chapters.append(current)
        current = None
        buf = []

    for idx, line in enumerate(lines, start=1):
        ch_num, ch_title = chapter_title_line(line)
        if ch_num is not None or (line.startswith("# 第") and "章" in line):
            if ch_num is None:
                # fallback: strip markdown heading marks only
                ch_title = line.lstrip("# ").strip()
                m = re.search(r"第\s*([0-9一二三四五六七八九十]+)\s*章", ch_title)
                ch_num = parse_chapter_number(m.group(1)) if m else len(chapters) + 1
            flush()
            current = {
                "chapter": ch_title,
                "chapter_num": ch_num,
                "chapter_line_end": len(lines),
                "sections": [],
            }
            buf = []
            continue
        if current is not None:
            buf.append((idx, line))

    flush()
    return chapters


def scan_books() -> list[dict[str, Any]]:
    books: list[dict[str, Any]] = []
    for subject_dir in sorted(TEXTBOOK_ROOT.iterdir()):
        if not subject_dir.is_dir():
            continue
        subject = SUBJECT_MAP.get(subject_dir.name, subject_dir.name)
        for book_dir in sorted(subject_dir.iterdir()):
            if not book_dir.is_dir():
                continue
            structure_path = book_dir / "structure.md"
            clean_path = book_dir / "clean.md"
            if not structure_path.is_file() or not clean_path.is_file():
                continue
            line_count = len(clean_path.read_text(encoding="utf-8").splitlines())
            chapters = parse_clean_md(clean_path)
            books.append(
                {
                    "subject": subject,
                    "book_title": book_dir.name,
                    "rel_structure_path": rel_path(structure_path),
                    "rel_clean_path": rel_path(clean_path),
                    "line_count": line_count,
                    "chapters": chapters,
                }
            )
    return books


def build_index() -> dict[str, Any]:
    books = scan_books()
    subjects = sorted({b["subject"] for b in books})
    total_sections = sum(
        len(ch["sections"]) for book in books for ch in book["chapters"]
    )
    return {
        "summary": {
            "total_books": len(books),
            "subjects": subjects,
            "total_sections": total_sections,
        },
        "books": books,
    }


def main() -> int:
    index = build_index()
    OUTPUT_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {OUTPUT_PATH.name}: "
        f"{index['summary']['total_books']} books, "
        f"{index['summary']['total_sections']} sections"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())