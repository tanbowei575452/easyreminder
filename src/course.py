# -*- coding: utf-8 -*-
"""轻记 · 课表（数据结构 + Excel 智能列识别 + AI 解析 + 周视图）。

设计要点：
- 纯逻辑优先，Flet/UI 无关，可离屏单测。
- 课程存 24×7：day 1-7（周一~周日），start/end 为 0-24 的小时浮点（支持 1.5 节）。
- Excel 用 openpyxl 读，智能识别常见教务表头（星期/节次/课程/教师/地点/周数），
  支持「节次表」与「列表式课表」两种常见布局。
- AI 解析：给教务链接/文本，让 AI 输出严格 JSON，parse 后统一成课程列表。
"""
import re
from datetime import datetime

DAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
# 常见高校每节课时间（第1~12节），节次→(开始,结束)小时
PERIODS = [
    (8.0, 8.85), (8.95, 9.8), (10.0, 10.85), (10.95, 11.8),
    (13.0, 13.85), (13.95, 14.8), (15.0, 15.85), (15.95, 16.8),
    (17.0, 17.85), (17.95, 18.8), (19.0, 19.85), (19.95, 20.8),
]

# 表头关键词（用于智能列识别）
# 注意：「周次」只属于周数，不能放进星期列关键词，否则表头「周次」会被认成
# 星期列，真正的周数信息丢失。
H_NAME = ("课程", "课程名", "课程名称", "科目", "课名", "名称", "course", "name")
H_DAY = ("星期", "周几", "day", "礼拜", "天")
H_PERIOD = ("节次", "节", "第几节", "课时", "period", "时间", "起止", "节数")
H_TEACHER = ("教师", "老师", "任课", "授课", "teacher")
H_PLACE = ("地点", "教室", "上课地点", "教学地点", "room", "place", "位置")
H_WEEKS = ("周数", "周次", "起止周", "教学周", "weeks", "周")


def normalize_course(raw):
    """规范化单条课程 dict；无效返回 None。"""
    if not isinstance(raw, dict):
        return None
    try:
        name = str(raw.get("name") or raw.get("title") or "").strip()
    except Exception:
        return None
    if not name:
        return None
    try:
        day = int(raw.get("day", 0))
    except Exception:
        day = 0
    if day < 1 or day > 7:
        return None
    try:
        start = float(raw.get("start", 8.0))
        end = float(raw.get("end", start + 1.0))
    except Exception:
        start, end = 8.0, 9.0
    if end <= start:
        end = min(24.0, start + 1.0)
    start, end = max(0.0, min(24.0, start)), max(0.0, min(24.0, end))
    return {
        "id": str(raw.get("id") or ""),
        "name": name[:40],
        "day": day,
        "start": round(start, 2),
        "end": round(end, 2),
        "teacher": str(raw.get("teacher") or "")[:30],
        "place": str(raw.get("place") or "")[:30],
        "weeks": str(raw.get("weeks") or "")[:30],
        "color": str(raw.get("color") or "#34B892")[:16],
    }


def dedup(courses):
    """按 天+时间+名称 去重。"""
    seen, out = set(), []
    for c in (courses or []):
        c = normalize_course(c)
        if not c:
            continue
        key = (c["day"], c["start"], c["end"], c["name"])
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out


def period_range(token):
    """'1-2' / '3' / '第5节' → (start,end)；解析失败 None。"""
    if token is None:
        return None
    s = str(token).strip()
    nums = re.findall(r"\d+", s)
    if not nums:
        return None
    nums = [int(x) for x in nums]
    if len(nums) >= 2:
        a, b = nums[0], nums[1]
    else:
        a = b = nums[0]
    if 1 <= a <= 12 and 1 <= b <= 12 and b >= a:
        return PERIODS[a - 1][0], PERIODS[b - 1][1]
    # 已是小时制（如 '8:00-9:30'）
    return None


def clock_to_hour(s):
    """'8:00' / '8.5' / '08:30' → 小时浮点；失败 None。"""
    if s is None:
        return None
    s = str(s).strip()
    m = re.match(r"^(\d{1,2})[:：](\d{1,2})", s)
    if m:
        h, mm = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 24 and 0 <= mm < 60:
            return round(h + mm / 60.0, 2)
    try:
        v = float(s)
        return v if 0 <= v <= 24 else None
    except Exception:
        return None


def day_of(token):
    """'周一'/'1'/'星期三'/'Mon' → 1-7；失败 0。"""
    if token is None:
        return 0
    s = str(token).strip()
    if s in DAYS:
        return DAYS.index(s) + 1
    for i, d in enumerate(DAYS, 1):
        if d[1] in s or s.startswith(d):
            return i
    if "一" in s and "周" in s:
        return 1
    if "日" in s or "天" in s:
        return 7
    if re.search(r"[二2]", s) and not re.search(r"[一二三四五六日天1-7]", s.replace("二", "")):
        return 2
    m = re.match(r"^\s*([1-7])\s*$", s)
    if m:
        return int(m.group(1))
    lower = s.lower()
    for i, en in enumerate(("mon", "tue", "wed", "thu", "fri", "sat", "sun"), 1):
        if en in lower:
            return i
    return 0


def _match_header(text, keys):
    """表头单元格是否命中关键词组。"""
    s = str(text or "").strip().lower().replace(" ", "")
    return any(str(k).lower() in s for k in keys)


def _find_header_row(rows):
    """在前 8 行里找表头行，返回 (行索引, {列名:列索引})。"""
    for ri, row in enumerate(rows[:8]):
        cols = {}
        for ci, val in enumerate(row):
            if _match_header(val, H_NAME):
                cols["name"] = ci
            elif _match_header(val, H_DAY):
                cols["day"] = ci
            elif _match_header(val, H_PERIOD):
                cols["period"] = ci
            elif _match_header(val, H_TEACHER):
                cols["teacher"] = ci
            elif _match_header(val, H_PLACE):
                cols["place"] = ci
            elif _match_header(val, H_WEEKS):
                cols["weeks"] = ci
        if "name" in cols and ("day" in cols or "period" in cols):
            return ri, cols
    return -1, {}


def parse_matrix(rows):
    """解析「节次 × 星期」方阵表（第一列节次、第一行星期）。"""
    out = []
    if not rows:
        return out
    # 找星期表头行
    day_cols = {}
    header_ri = -1
    for ri, row in enumerate(rows[:8]):
        found = {}
        for ci, val in enumerate(row):
            d = day_of(val)
            if not d:
                continue
            # 第一格若是「节次/时间/第N节」等，是行标题不是星期列
            if ci == 0 and _match_header(val, H_PERIOD):
                continue
            found[d] = ci
        if len(found) >= 3:
            day_cols, header_ri = found, ri
            break
    if header_ri < 0:
        return out
    for row in rows[header_ri + 1:]:
        if not row:
            continue
        rng = period_range(row[0] if row else None)
        if not rng:
            continue
        start, end = rng
        for d, ci in day_cols.items():
            if ci >= len(row):
                continue
            cell = str(row[ci] or "").strip()
            if not cell or cell in ("-", "—", "/", "无"):
                continue
            # 单元格可能含 "课程名\n教师\n地点"
            parts = [p.strip() for p in re.split(r"[\n\r]+", cell) if p.strip()]
            out.append({
                "name": parts[0][:40],
                "day": d, "start": start, "end": end,
                "teacher": parts[1][:30] if len(parts) > 1 else "",
                "place": parts[2][:30] if len(parts) > 2 else "",
                "weeks": "",
            })
    return dedup(out)


def parse_table(rows):
    """主入口：输入二维数组（openpyxl 读出的单元格值），自动识别两种布局。"""
    if not rows:
        return [], "表格为空"
    # 先试「节次×星期」方阵
    matrix = parse_matrix(rows)
    if matrix:
        return matrix, ""
    # 再试「列表式」（有明确表头）
    ri, cols = _find_header_row(rows)
    if ri < 0:
        return [], "没识别出课表格式，建议用内置模板或内置网格手动排课"
    out = []
    for row in rows[ri + 1:]:
        if not row or all(x is None or str(x).strip() == "" for x in row):
            continue
        def cell(key):
            ci = cols.get(key)
            return row[ci] if ci is not None and ci < len(row) else None
        name = cell("name")
        if not name or not str(name).strip():
            continue
        if "day" not in cols:
            return [], "课表缺少「星期」列，无法判断每节课是周几；建议用内置模板"
        d = day_of(cell("day"))
        if not d:
            # 有星期列但这一行没填/填错：跳过，不要静默塞进周一
            continue
        rng = None
        ptoken = cell("period")
        if ptoken is not None:
            rng = period_range(ptoken)
            if not rng:
                # 尝试 "8:00-9:30" / "8:00~9:30"
                pieces = re.split(r"[-~～至到]", str(ptoken))
                if len(pieces) >= 2:
                    a, b = clock_to_hour(pieces[0]), clock_to_hour(pieces[1])
                    if a is not None and b is not None and b > a:
                        rng = (a, b)
        if not rng:
            rng = (8.0, 9.0)
        out.append({
            "name": str(name).strip()[:40],
            "day": d,
            "start": rng[0], "end": rng[1],
            "teacher": str(cell("teacher") or "").strip()[:30],
            "place": str(cell("place") or "").strip()[:30],
            "weeks": str(cell("weeks") or "").strip()[:30],
        })
    out = dedup(out)
    if not out:
        return [], "表头认出来了，但没读到课程数据"
    return out, ""


def read_excel(path):
    """读取 xlsx/xls 文件 → (courses, error)。"""
    try:
        import openpyxl
    except Exception:
        return [], "缺少 Excel 解析组件（openpyxl），请用内置网格排课"
    try:
        wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
        all_rows = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                all_rows.append(list(row))
            if all_rows:
                break  # 只读第一个有数据的 sheet
        try:
            wb.close()
        except Exception:
            pass
        return parse_table(all_rows)
    except Exception as e:
        return [], f"读取 Excel 失败：{str(e)[:80]}"


SYS_COURSE_AI = (
    "你是课表解析助手。从用户给的教务系统文本/链接内容里提取课程，"
    "只输出严格 JSON：{\"courses\":[{\"name\":\"课程名\",\"day\":1-7,"
    "\"start\":8.5,\"end\":10.0,\"teacher\":\"\",\"place\":\"\",\"weeks\":\"\"}]}。"
    "day 1=周一...7=周日；start/end 是 0-24 小时浮点（8.5=8:30）。"
    "读不到就返回 {\"courses\":[]}，不要编造。"
)


def ai_parse_prompt(content):
    """构造给 AI 的解析 prompt（content 为链接或复制的教务页面文本）。"""
    return (
        "下面是从教务系统复制的课表内容或链接，请提取所有课程：\n\n"
        + str(content or "")[:4000]
    )


def parse_ai_result(text):
    """解析 AI 返回的 JSON 文本 → (courses, error)。"""
    try:
        import ai_client as _ai
        obj = _ai.parse_json(text)
    except Exception:
        obj = None
    if not isinstance(obj, dict):
        return [], "AI 返回格式不对，请重试或改用内置网格"
    arr = obj.get("courses") or obj.get("items") or []
    out = dedup(arr)
    if not out:
        return [], "AI 没识别出课程，可以试试复制更完整的课表文字"
    return out, ""


def hour_label(v):
    """8.5 → '8:30'。"""
    try:
        v = float(v)
    except Exception:
        return str(v)
    h = int(v)
    m = int(round((v - h) * 60))
    if m >= 60:          # 8.999 → 8:60 要进位成 9:00
        h += 1
        m -= 60
    return f"{h}:{m:02d}"


def course_label(c):
    """课程短标签，用于周视图卡片。"""
    c = c or {}
    return f"{c.get('name', '')} {hour_label(c.get('start', 0))}-{hour_label(c.get('end', 0))}"


def next_course(courses, now=None):
    """返回接下来最近的一节课 dict（按当前星期+时间），没有返回 None。"""
    now = now or datetime.now()
    d = now.isoweekday()
    h = now.hour + now.minute / 60.0
    upcoming = []
    for c in (courses or []):
        c = normalize_course(c)
        if not c:
            continue
        delta = (c["day"] - d) * 24 + (c["start"] - h)
        end_delta = (c["day"] - d) * 24 + (c["end"] - h)
        # 已经下课的课不是「下一节」；正在上的课（end_delta > 0）仍返回
        if end_delta <= 0:
            continue
        if delta <= 24 * 7:
            upcoming.append((delta, c))
    if not upcoming:
        return None
    upcoming.sort(key=lambda x: x[0])
    return upcoming[0][1]


if __name__ == "__main__":
    demo = [
        ["周一", "周二", "周三", "周四", "周五"],
        ["1-2", "高等数学", "", "线性代数", "英语", ""],
        ["3-4", "", "计算机", "高等数学", "", "体育"],
    ]
    print(parse_table(demo))
