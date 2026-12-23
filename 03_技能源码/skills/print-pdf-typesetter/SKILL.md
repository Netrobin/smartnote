---
name: print-pdf-typesetter
description: Convert SmartNote Markdown study guides, worked solutions, and reading stories into print-ready A4 PDFs using Pandoc MathML + Headless Chrome. Enforces strict family-printing typography: A4 paper, minimum 12pt (小四号) font across all elements, 1.2 line-height, Chinese Songti + English/numeral Times New Roman, 2em paragraph first-line indent, and per-document standalone PDF output under ./output/print_pdf/ (configurable via --out-dir). Trigger when the user asks to print, typeset, or convert Markdown study documents into printable PDFs.
---

# Print PDF Typesetter（SmartNote 打印版 PDF 排版技能）

用于将工作区内的学科学习讲义、精解笔记、真题分析或对话体精读文档批量转为**适合家用打印机直接双面/单面打印的 A4 PDF**。

## 1. 固化排版规范（未经主人明确修改不得降格）

| 排版维度 | 强制标准 | 实现细则 |
|---|---|---|
| **默认输出目录** | `./output/print_pdf/`（可通过 `--out-dir` 指定） | 每篇文档输出为**独立 PDF**，文件名清晰标明科目与主题（如 `01_物理_...pdf`） |
| **纸张与页边距** | A4（`210mm × 297mm`） | `@page { size: A4; margin: 19mm 20mm 21mm 20mm; }`；页脚居中显示「第 X 页 / 共 Y 页」 |
| **最小字号底线** | **小四号（`12pt`）** | 正文、列表、引用块、表格单元格、内联代码、代码块、MathML 公式、图注、页脚**全部保底 `12pt`**，严禁出现任何小于 `12pt` 的字号 |
| **标题层级** | 递进加粗 | `h1: 18pt` 居中带底线；`h2: 15pt` 左色条；`h3: 13.5pt`；`h4: 12pt`；均加 `break-after: avoid` |
| **行间距** | **`1.2` 倍** | 全局 `line-height: 1.2` |
| **中英字体** | **中文宋体 ＋ 英文/数字 Times New Roman** | `font-family: "Times New Roman", "Songti SC", "STSong", "SimSun", serif;`（Times New Roman 在前确保西文与数字精确匹配，中文自动回落宋体） |
| **首行缩进** | **段落首行缩进 2 字符（`2em`）** | 正文与引用块内段落 `text-indent: 2em`；列表项内部、表格单元格、独立图片/公式居中行不缩进 |
| **防断页与防压线** | 打印级版面保护 | 表头 `thead { display: table-header-group; }`、表行 `tr { break-inside: avoid; }`；长代码块 `<pre>` 允许自然跨页；图片居中限高 `92mm` |

---

## 2. 一键转换命令

脚本位置：`scripts/md_to_print_pdf.py`（依赖本机 `pandoc` 与 Chrome，默认路径 `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`，亦可通过环境变量 `CHROME_BIN` 指定）。

- **单篇或多篇转换（默认输出到 `./output/print_pdf/`）**：
  ```bash
  python3 ./skills/print-pdf-typesetter/scripts/md_to_print_pdf.py \
    --out-dir "./output/print_pdf" \
    "<doc1.md>" "<doc2.md>"
  ```
- **自定义输出文件名（用 `输出名=源文件` 映射）**：
  ```bash
  python3 ./skills/print-pdf-typesetter/scripts/md_to_print_pdf.py \
    --out-dir "./output/print_pdf" \
    --map "09_数学_空间向量精讲.pdf=./path/to/note.md"
  ```

---

## 3. 交付前必跑的三项自检

1. **公式与图片零遗漏**：检查 Markdown 中的相对图片路径均已转为 `file://` 绝对路径且文件真实存在；检查 Pandoc `--mathml` 转换后正文无残余未渲染的 `$` 公式符号。
2. **页数与纸型核验**：对每份生成 PDF 运行 `pdfinfo`，确认页数为正整数且页面尺寸为 `A4`（`594.96 x 841.92 pts`）。
3. **视觉抽样审看**：对含公式、插图、长表格或流程图的文档，用 `pdftoppm -png -r 130` 渲染关键页后查看，确认**无文字与箭头重叠、无字号过小、无图片裁剪或长代码块整页截断**。
