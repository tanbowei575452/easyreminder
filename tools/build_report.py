# -*- coding: utf-8 -*-
"""生成《轻记 · 应用设计报告》docx：功能清单 + 美工规范 + 技术架构 + 已知限制。"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = r"C:\Users\SCEACE\Easyreminder"
OUT = os.path.join(ROOT, "轻记-应用设计报告.docx")

PRIMARY = RGBColor(0x2F, 0x8F, 0x76)
DARK = RGBColor(0x26, 0x33, 0x2D)
GRAY = RGBColor(0x7C, 0x8C, 0x85)


def set_font(run, size=None, bold=None, color=None, name="微软雅黑"):
    run.font.name = name
    r = run._element.rPr.rFonts
    r.set(qn("w:eastAsia"), name)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin = sec.bottom_margin = Cm(2.0)

normal = doc.styles["Normal"]
normal.font.name = "微软雅黑"
normal.font.size = Pt(10.5)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_after = Pt(4)

# ---------------- 封面 ----------------
for _ in range(4):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("轻记"), size=40, bold=True, color=PRIMARY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("把要做的事，轻轻放下"), size=15, color=GRAY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("应用设计报告"), size=22, bold=True, color=DARK)

for _ in range(2):
    doc.add_paragraph()
for line in ("版本 v2.0（2026-11-18）", "桌面端 · Windows · Python 3.13 + Flet + Tkinter",
             "含：功能清单 / 交互流程 / 美工规范 / 技术架构 / 已知限制"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(line), size=11, color=GRAY)

doc.add_page_break()


def H(text, level=1):
    h = doc.add_heading(text, level=level)
    for r in h.runs:
        set_font(r, size=16 if level == 1 else 13, bold=True, color=PRIMARY if level == 1 else DARK)
    return h


def P(text, indent=True, size=10.5, color=None):
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Pt(21)
    set_font(p.add_run(text), size=size, color=color)
    return p


def bullet(text):
    p = doc.add_paragraph(style="List Bullet")
    set_font(p.add_run(text), size=10.5)
    return p


def table(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        set_font(hdr[i].paragraphs[0].add_run(h), size=9.5, bold=True, color=DARK)
        shade(hdr[i], "E7F8F2")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            set_font(cells[i].paragraphs[0].add_run(str(v)), size=9)
    if widths:
        for r in t.rows:
            for i, w in enumerate(widths):
                r.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


# ---------------- 1 概述 ----------------
H("一、产品概述")
P("轻记是一款面向个人日常事务的桌面提醒工具。它把「记下来—到点提醒—看到进展」这条最常用的链路做小做轻："
  "主界面是一扇紧凑的小窗，四象限一眼看清轻重缓急；关掉窗口后，桌面上还留着一只吉祥物，"
  "点开就是今日清单，需要更深的操作再展开主界面。")
P("设计取向是「陪伴而非工具」：界面用浅薄荷渐变与圆角白卡，动效克制，吉祥物会在你完成任务时替你高兴，"
  "在逾期太多时替你委屈，久坐时会提醒你起身。")

H("产品定位与目标用户", 2)
table(["项目", "说明"], [
    ["产品名", "轻记（Qingji）"],
    ["形态", "Windows 桌面应用：主界面小窗 + 常驻桌面桌宠"],
    ["核心价值", "轻量记录、准时提醒、一眼看清优先级，并且有人格化的陪伴感"],
    ["目标用户", "课业 / 学习任务密集的学生、需要日程提醒但不想装重型项目管理工具的人"],
    ["设计原则", "① 一次只呈现一个焦点 ② 交互不超过两步 ③ 视觉柔和、留白充足 ④ 提醒一定要被看见"],
], [4, 12])

H("功能总览", 2)
table(["模块", "功能点", "说明"], [
    ["事项管理", "四象限今日视图", "重要/紧急四张卡片，一次显示一个象限，带各象限未完成数"],
    ["", "清单 / 全部", "按完成态排序查看全部事项"],
    ["", "六类事项", "待办、日常习惯、约束（每周期最多 N 次）、课程、比赛事项、纪念日"],
    ["", "新建 / 编辑 / 删除", "底部抽屉编辑，删除进回收站可恢复"],
    ["", "完成进度", "面板顶部进度条 + 已勾/总数"],
    ["提醒", "一次性提醒", "日期 + 时间，今天/明天/1 小时后快捷填入"],
    ["", "周期性提醒", "习惯每日固定时间；课程按星期 + 上课时间"],
    ["", "浮窗提醒", "独立进程弹出置顶浮窗，含吉祥物、事项名、三个操作按钮"],
    ["", "快捷键响应", "默认 A 完成 / D 稍后 10 分钟 / K 知道了，可自定义组合键"],
    ["", "多通道兜底", "提示音 + 任务栏闪动 + 可选 Windows 系统通知"],
    ["", "漏提醒补发", "程序未运行时到点的提醒，启动后浮窗补发"],
    ["", "开机自启", "写入当前用户启动项"],
    ["桌宠", "独立桌宠程序", "透明背景，只显示吉祥物；可拖到屏幕任意位置，位置记忆"],
    ["", "今日卡片", "单击弹出待办小卡，双击 / 菜单打开主界面"],
    ["", "互动", "换装、打盹、摸头、亲密度台词、情绪随任务状态变化"],
    ["", "AI 问答", "接入 DeepSeek，可问「我今天还剩什么」，会带上当前清单上下文"],
    ["个性化", "皮肤预设", "薄荷清爽 / 樱花少女 / 夜空静谧 / 奶油暖阳 / 森林散步 / 晴空蓝调"],
    ["", "自定义配色", "输入 #RRGGBB 自定主色，全局联动"],
    ["", "字体", "系统字体 + 加载本机 ttf/otf 字体文件"],
    ["", "吉祥物", "内置 10 张 + 上传自定义图片"],
    ["", "浮窗样式", "四角位置、大小、吉祥物大小、停留时长、快捷键"],
    ["", "主界面尺寸", "小 / 中 / 大三档"],
    ["通用", "主题 / 字体全局面板", "所有文字、进度条、按钮跟随主题色"],
    ["", "数据便携", "数据默认存放于程序目录 .qingji_data，整个文件夹可带走"],
], [2.6, 3.6, 10.2])

doc.add_page_break()

# ---------------- 2 功能设计 ----------------
H("二、功能设计详解")

H("2.1 主界面布局", 2)
P("主界面为无边框小窗，默认 620×360（逻辑像素）。整体分三栏：")
bullet("顶部拖拽条（30px）：左侧三个圆点（关闭 / 最小化 / 置顶），中间拖拽区，右侧设置、外观、回收站、桌宠四个图标。")
bullet("左侧导航（92px）：品牌「轻记」与「把要做的事，轻轻放下」，及今日 / 清单 / 目标 / 统计四个入口。")
bullet("主面板（约 450px 宽）：圆角白卡，含标题、进度条、四象限小卡与事项列表。")
bullet("右侧圆钮（42px 宽）：待办、习惯、约束、课程四个快捷新建入口，颜色对应该类事项的语义色。")
bullet("右下角：吉祥物，可点击互动、长按摸头、拖到四角吸附。")

H("2.2 四象限今日视图", 2)
P("「今日」是默认页，也是产品的核心页面。顶部一行四张小卡分别代表重要且紧急、重要不紧急、不重要但紧急、"
  "不重要不紧急，每张卡右上角显示该象限未完成数量，当前选中的那张使用该象限的主题色描边与浅底。")
P("由于界面空间有限，一次只显示一个象限的列表，点哪张卡看哪块。首次进入时会自动落在「有未完成事项」"
  "的那个象限，避免一打开就是空页面；若全部象限都为空，则回到「重要且紧急」并给出引导文案。")

H("2.3 事项与提醒", 2)
P("新建事项时先选类型，不同题型展示不同字段：")
table(["类型", "附加字段", "提醒行为"], [
    ["待办", "持续时长 + 提醒日期时间", "到点触发一次浮窗"],
    ["日常习惯", "每日提醒时间", "每天该时刻触发，勾选完成后当天不再提醒"],
    ["约束", "周期（天/周/月）+ 最多次数", "在目标页以进度条展示本期剩余次数，不做定时提醒"],
    ["课程", "星期 + 上课时间", "对应星期到点提醒"],
    ["比赛事项 / 纪念日", "无", "可设置一次性提醒"],
], [3.4, 6.0, 7.0])
P("提醒到点时，主程序启动 independent 的浮窗进程，把窗口置顶在屏幕指定角落，播放提示音并闪动任务栏。"
  "浮窗上有三个动作：完成（勾掉事项）、稍后 10 分钟（重新排定提醒）、知道了（关闭）。"
  "除鼠标点击外，窗口获得焦点后可直接按键：A 完成、D 稍后、K 知道了，组合键可在设置中通过真实按键捕获重新绑定。")

H("2.4 桌宠模式", 2)
P("桌宠是独立的第二个程序（pet_app.py），与主程序共享同一份数据文件。它以透明背景显示吉祥物本体，"
  "可拖动到屏幕任意位置并记忆坐标，支持置顶开关、打盹、换装、右键菜单。"
  "单击弹出今日待办小卡，双击或选择「打开轻记」唤出主界面。"
  "桌宠还接入了 DeepSeek 接口：右键「问问小轻」，提问时会自动携带今日清单概况，返回答案以宠物口吻呈现。")

H("2.5 个性化体系", 2)
P("外观面板分四个页签：")
bullet("皮肤：六套预设（配色 + 字体 + 吉祥物的组合），一键换装；同页含六个基础配色与自定义主色输入框。")
bullet("字体：系统默认、微软雅黑、黑体、宋体、楷体、Arial、Comic Sans，以及「加载字体文件」从本机选 ttf/otf 注册给界面。")
bullet("吉祥物：内置十张表情，可上传自定义图片，并控制是否在主界面显示。")
bullet("浮窗：浮窗四角位置、浮窗大小、浮窗内吉祥物大小、停留时间、以及主界面尺寸三档。")

H("2.6 数据与可移植", 2)
P("数据以单个 JSON 文件保存（items / trash / tags / 主题 / 字体 / 吉祥物 / 浮窗 / 快捷键等）。"
  "数据目录优先使用程序目录下的 .qingji_data，因此把整个程序文件夹复制到另一台 Windows 电脑，"
  "双击 run.bat 即可带着全部事项继续使用；若程序目录不可写，会依次回退到用户主目录与临时目录，"
  "并做一次性只读导入，避免旧数据「消失」。")

doc.add_page_break()

# ---------------- 3 美工 ----------------
H("三、美工与视觉规范")

H("3.1 设计语言", 2)
P("整体风格为「轻拟物 + 大圆角 + 低饱和」。背景使用从左上的纯白到右下的浅主色渐变，营造柔和的空间感；"
  "内容承载在白色圆角卡片上，靠极浅的描边与柔和的投影分层，几乎不用深色分隔线。"
  "吉祥物作为唯一的「有表情的元素」出现在右下角，与规整的界面形成对比，承担情绪表达。")

H("3.2 色彩规范", 2)
table(["用途", "颜色", "说明"], [
    ["主色（薄荷绿）", "#3FC9A0", "按钮、进度条、选中态、强调图标"],
    ["主色浅底", "#E7F8F2", "选中卡片底色、标签底色"],
    ["页面渐变", "#FFFFFF → #E7F8F2 → 主色 12%", "左上到右下"],
    ["正文文字", "#26332D", "偏墨绿的黑，比纯黑柔和"],
    ["次要文字", "#7C8C85", "说明、副标题"],
    ["弱化文字", "#A6B4AE", "占位、时间戳"],
    ["分割线 / 描边", "#EFF4F1", "卡片描边、列表分隔"],
    ["待办色", "#3D8DF5", "四象限外的事项类型色"],
    ["习惯色", "#2FCE6B", "日常习惯"],
    ["约束色", "#A268F2", "约束、目标"],
    ["课程色", "#27D8C8", "课程"],
    ["危险色", "#D9636B", "删除、逾期"],
], [4.0, 4.6, 7.4])
P("六套主题（薄荷绿、天空蓝、樱花粉、暖阳橙、薰衣草、森林绿）只改变主色与主色浅底，其余文字色保持不变，"
  "保证任何主题下对比度都够用。")

H("3.3 字体与字号", 2)
table(["层级", "字号", "字重", "用途"], [
    ["品牌", "19sp", "Bold", "侧栏「轻记」"],
    ["面板标题", "12.5sp", "Semibold", "今天 / 全部 / 目标 / 统计"],
    ["正文", "12sp", "Regular", "事项标题"],
    ["辅助信息", "9–10sp", "Regular", "提醒时间、标签、说明文字"],
    ["吉祥物台词", "10sp", "Regular", "气泡中的对话"],
], [3.4, 2.4, 3.0, 7.2])
P("默认字体为系统字体（优先微软雅黑），支持用户加载任意 ttf/otf 后全局替换，字号层级保持不变。")

H("3.4 尺寸与间距", 2)
bullet("窗口默认 620×360，可切到 560×330 / 720×420 三档；内容随窗口真实视口自适应，不留白边。")
bullet("主面板圆角 20px，内部卡片圆角 11–13px，按钮圆角 9–15px，浮窗圆角 14–16px。")
bullet("面板内边距 12px，卡片间距 7px，事项行高 48px，四象限小卡高 44px。")
bullet("提醒浮窗宽 340px（中号），吉祥物 48 / 68 / 92px 三档，停留 15 / 30 / 60 / 120 秒可选。")

H("3.5 组件规范", 2)
table(["组件", "视觉规则"], [
    ["事项行", "白底、13px 圆角、1px 浅描边、7px 柔投影；左侧圆形勾选框，右侧类型标签"],
    ["四象限小卡", "未选中为浅灰白底 + 细描边；选中为该象限色浅底 + 1.5px 同色描边"],
    ["圆钮", "直径 30px，纯色填充，带同色系投影，图标白色"],
    ["标签 Chip", "9–10.5sp 文字，类型色文字 + 类型色浅底，圆角 7–9px"],
    ["进度条", "高 3–4px，圆角 2px，主色填充 + 主色 14% 轨道"],
    ["抽屉", "从底部上滑 220ms，顶部两角 20px 圆角，浅遮罩 26% 黑"],
    ["轻提示", "深墨绿 94% 底、白字、14px 圆角，1.9 秒后淡出"],
], [3.6, 12.8])

H("3.6 吉祥物与动效", 2)
P("吉祥物为黄色小恐龙形象，共十种表情（平常、开心、比心、探头、打盹、冲冲、拍拍、委屈、生气、哭哭）。"
  "它出现的场合包括：主界面右下角、空状态插画、提醒浮窗、桌宠本体。")
bullet("点一下：冒出白色圆角气泡说一句话，按时段、逾期数量、完成进度变换台词。")
bullet("长按：摸头，三次变委屈，五次比心。")
bullet("完成事项：立刻换成开心表情并夸奖一句，约 1.8 秒后恢复。")
bullet("逾期：两件以上未完成过点事项时，自动换成委屈脸。")
bullet("空闲：八分钟无操作进入打盹，鼠标一动就醒。")

doc.add_page_break()

# ---------------- 4 技术 ----------------
H("四、技术架构与实现")

H("4.1 技术选型", 2)
table(["层", "技术", "选择理由"], [
    ["主界面", "Flet 0.24.1（Flutter 渲染）", "Python 直接写 UI，控件丰富，圆角/阴影/渐变表现力好"],
    ["桌宠 / 提醒浮窗", "Tkinter + Pillow", "可作为独立小进程启动，渲染自绘 PNG，透明背景稳定"],
    ["数据", "单文件 JSON", "零依赖、可直接拷走、便于人工排查"],
    ["AI", "DeepSeek Chat API（HTTPS）", "官方接口，OpenAI 兼容格式，仅需一个 Key"],
    ["用户加载资源", "数据目录下 fonts/ 与 mascots/", "随数据一起迁移"],
], [3.4, 5.0, 8.0])

H("4.2 模块划分", 2)
table(["文件", "职责"], [
    ["src/main.py", "主程序：窗口、四象限主界面、事项编辑、皮肤、设置、提醒调度"],
    ["src/bubble.py", "提醒浮窗：独立进程渲染，写回用户选择"],
    ["src/pet_app.py", "桌宠：透明窗口、拖拽、今日卡片、互动、DeepSeek 问答"],
    ["tools/*.py", "开发期补丁与截图脚本（不参与运行）"],
    ["run.bat / run_pet.bat", "启动器"],
], [4.6, 11.8])

H("4.3 关键流程", 2)
P("① 提醒流程：主程序每 15 秒扫描一次事项；命中提醒条件后写入 firedAt 去重，拉起 bubble.py 子进程，"
  "浮窗显示并置顶，同时响提示音、闪任务栏、按设置决定是否补发系统通知。用户选择后由浮窗写入结果文件，"
  "主程序轮询读取并更新事项状态。")
P("② 桌宠流程：主界面点爪印后拉起 pet_app.py 并关闭主窗口；桌宠读取同一份数据文件展示今日清单，"
  "双击或菜单回主界面。桌宠通过 PID 锁文件保证系统中只有一只。")
P("③ AI 流程：桌宠右键「问问小轻」，输入问题后携带「事项总数 / 已完成 / 未完成标题」作为系统提示，"
  "以 HTTPS 调用 DeepSeek，答案以对话气泡呈现；Key 保存在本机配置文件，仅在调用时发送给官方接口。")

H("4.4 兼容性处理", 2)
bullet("窗口尺寸：统一按 Windows 客户区 + DPI 缩放测量，再重排布局，避免高分屏下露出白边。")
bullet("数据目录：依次尝试程序目录、用户主目录、临时目录，并在目录切换时做一次性只读导入。")
bullet("无边框窗口：拖拽区与可点击控件分层，避免拖拽手势吞掉按钮点击。")

doc.add_page_break()

# ---------------- 5 限制与后续 ----------------
H("五、已知限制与后续规划")
table(["类别", "现状", "后续方向"], [
    ["打包", "目前以源码 + 启动脚本方式运行，dist 下 exe 为旧版本", "重新用 PyInstaller 打包，内嵌 assets 与桌宠入口"],
    ["系统通知", "本机 Windows 通知总开关默认关闭时会静默丢弃", "首次运行时引导开启，或改为应用内气泡"],
    ["AI", "需用户自备 DeepSeek API Key", "可增加常用指令集、语音朗读答案"],
    ["桌宠交互", "双击换装、右键菜单在部分前台窗口抢焦点时需先点一下", "改为分层窗口 + 全局热键"],
    ["数据同步", "单机单文件", "可选导出/导入、云同步"],
], [3.2, 7.2, 6.0])

H("附录：启动方式", 2)
P("主界面：双击 run.bat，或命令行 python src/main.py", indent=False)
P("桌宠：双击 run_pet.bat，或命令行 python src/pet_app.py", indent=False)
P("依赖：pip install -r requirements.txt（flet==0.24.1、pillow）", indent=False)

doc.save(OUT)
print("saved:", OUT)
