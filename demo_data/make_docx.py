# -*- coding: utf-8 -*-
"""将 demo_data/团队演示方案.md 转为 Word docx"""
import sys
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

SRC = Path(r"C:\Users\SCEACE\Easyreminder\demo_data\团队演示方案.md")
DST = Path(r"C:\Users\SCEACE\Easyreminder\demo_data\团队演示方案.docx")

doc = Document()

# 全局字体设置
style = doc.styles['Normal']
font = style.font
font.name = 'Microsoft YaHei'
font.size = Pt(10.5)
style.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

# 标题样式
for i in range(1, 4):
    hs = doc.styles[f'Heading {i}']
    hf = hs.font
    hf.name = 'Microsoft YaHei'
    hf.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    if i == 1:
        hf.size = Pt(18)
        hf.bold = True
    elif i == 2:
        hf.size = Pt(14)
        hf.bold = True
    else:
        hf.size = Pt(12)
        hf.bold = True

def add_para(text, bold=False, italic=False, size=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    run.font.name = 'Microsoft YaHei'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return p

def add_code(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = 'Consolas'
    run.font.size = Pt(9)
    run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')
    pPr = p._element.get_or_add_pPr()
    shd = pPr.makeelement(qn('w:shd'), {
        qn('w:val'): 'clear',
        qn('w:color'): 'auto',
        qn('w:fill'): 'F5F5F5'
    })
    pPr.append(shd)
    p.paragraph_format.left_indent = Inches(0.3)
    return p

def add_quote(text):
    p = doc.add_paragraph(style='Quote')
    run = p.add_run(text)
    run.font.name = 'Microsoft YaHei'
    run.font.size = Pt(10)
    run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    run.italic = True
    return p

def add_table(headers, rows):
    table = doc.add_table(rows=len(rows)+1, cols=len(headers))
    table.style = 'Light Grid Accent 1'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    # header
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.name = 'Microsoft YaHei'
                r.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    # data
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = table.rows[ri+1].cells[ci]
            cell.text = str(val)
            for p in cell.paragraphs:
                for r in p.runs:
                    r.font.name = 'Microsoft YaHei'
                    r.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return table

# ─── 正文解析 ───
lines = SRC.read_text(encoding='utf-8').splitlines()
i = 0
while i < len(lines):
    line = lines[i].rstrip()
    i += 1

    # 空行
    if not line:
        continue

    # 水平分割线
    if line == '---':
        doc.add_paragraph('_' * 40).paragraph_format.space_after = Pt(6)
        continue

    # 标题
    if line.startswith('# '):
        add_para(line[2:], bold=True, size=18)
        continue
    if line.startswith('## '):
        add_para(line[3:], bold=True, size=14)
        continue
    if line.startswith('### '):
        add_para(line[4:], bold=True, size=12)
        continue
    if line.startswith('#### '):
        add_para(line[5:], bold=True, size=11)
        continue

    # 引用块 >
    if line.startswith('> '):
        add_quote(line[2:])
        continue

    # 代码块 ```
    if line.startswith('```'):
        code_lines = []
        while i < len(lines) and not lines[i].startswith('```'):
            code_lines.append(lines[i])
            i += 1
        if i < len(lines):
            i += 1  # skip closing ```
        add_code('\n'.join(code_lines))
        continue

    # 无序列表 -
    if line.startswith('- '):
        p = doc.add_paragraph()
        p.style = 'List Bullet'
        run = p.add_run(line[2:])
        run.font.name = 'Microsoft YaHei'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
        run.font.size = Pt(10.5)
        continue

    # 有序列表 1.
    if line.startswith(('1. ', '2. ', '3. ', '4. ', '5. ', '6. ', '7. ', '8. ', '9. ')):
        p = doc.add_paragraph()
        p.style = 'List Number'
        run = p.add_run(line[line.index('. ')+2:])
        run.font.name = 'Microsoft YaHei'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
        run.font.size = Pt(10.5)
        continue

    # 表格：找连续的 |...| 行
    if line.startswith('|') and '---' not in line:
        # 收集表头 + 分隔行 + 数据行
        table_lines = [line]
        while i < len(lines) and lines[i].startswith('|'):
            table_lines.append(lines[i])
            i += 1
        # 解析
        if len(table_lines) >= 3:
            def parse_row(r):
                return [c.strip() for c in r.strip('|').split('|')]
            headers = parse_row(table_lines[0])
            data_rows = [parse_row(r) for r in table_lines[2:]]
            add_table(headers, data_rows)
        continue

    # 普通段落（含 **bold** 和 `code` 标记）
    # 简单处理：保留粗体和行内代码
    p = doc.add_paragraph()
    # 用简单正则替换
    import re
    # 粗体
    parts = re.split(r'(\*\*[^*]+\*\*|`[^`]+`)', line)
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            run = p.add_run(part[2:-2])
            run.bold = True
            run.font.name = 'Microsoft YaHei'
            run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
        elif part.startswith('`') and part.endswith('`'):
            run = p.add_run(part[1:-1])
            run.font.name = 'Consolas'
            run.font.size = Pt(9.5)
            run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')
        else:
            run = p.add_run(part)
            run.font.name = 'Microsoft YaHei'
            run.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
            run.font.size = Pt(10.5)
    continue

doc.save(DST)
print(f"saved: {DST}")
print(f"size: {DST.stat().st_size} bytes")
