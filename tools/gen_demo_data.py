# -*- coding: utf-8 -*-
"""生成轻记演示数据，用于演示所有功能。

产物写在本项目 demo_data/ 目录，绝不触碰 D:\\轻记\\.qingji_data。
如需演示：先备份原 qingji_data.json，再把本文件产物复制过去；演示完恢复备份即可。
"""
import json
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "demo_data" / "qingji_data.json"

NOW_MS = int(time.time() * 1000)
DAY = 86400_000
HOUR = 3600_000


def ago(days=0, hours=0):
    return NOW_MS - int(days * DAY + hours * HOUR)


def daystr(days=0):
    return time.strftime("%Y-%m-%d", time.localtime((NOW_MS - days * DAY) / 1000))


def at(hour, minute=0, days=0):
    """某天 HH:MM 的毫秒时间戳。"""
    base = time.localtime((NOW_MS - days * DAY) / 1000)
    return int(time.mktime((base.tm_year, base.tm_mon, base.tm_mday,
                            hour, minute, 0, 0, 0, -1)) * 1000)


def remind(hour, minute=0, days=0):
    base = time.localtime((NOW_MS - days * DAY) / 1000)
    return f"{base.tm_year}-{base.tm_mon:02d}-{base.tm_mday:02d} {hour:02d}:{minute:02d}"


def item(iid, title, typ="todo", imp=True, urg=False, pinned=False, done=False,
         tags=None, created_days=0, done_days=None, **extra):
    d = {
        "id": iid,
        "pinned": pinned,
        "createdAt": ago(created_days),
        "title": title,
        "type": typ,
        "tagIds": tags or [],
        "important": imp,
        "urgent": urg,
    }
    if done:
        d["done"] = True
        d["doneAt"] = ago(done_days if done_days is not None else created_days)
    d.update(extra)
    return d


items = []

# ——— 待办 todo：覆盖四象限、今天/今晚分段、已完成（统计热力图）———
items += [
    item("d_q1_1", "提交季度产品方案终稿", imp=True, urg=True, pinned=True,
         tags=["t_work"], created_days=3,
         remindAt=remind(10, 0), durationNum=2, durationUnit="hour"),
    item("d_q1_2", "回复客户合同确认邮件", imp=True, urg=True,
         tags=["t_work"], created_days=1,
         remindAt=remind(11, 30), durationNum=1, durationUnit="hour"),
    item("d_q1_3", "去医院取体检报告", imp=True, urg=True,
         tags=["t_life"], created_days=2,
         remindAt=remind(19, 0), durationNum=1, durationUnit="hour"),

    item("d_q2_1", "准备下周部门分享 PPT", imp=True, urg=False, pinned=True,
         tags=["t_work", "t_study"], created_days=5,
         remindAt=remind(20, 30), durationNum=3, durationUnit="hour"),
    item("d_q2_2", "读完《深度工作》第四章", imp=True, urg=False,
         tags=["t_study"], created_days=4,
         remindAt=remind(9, 0), durationNum=1, durationUnit="hour"),
    item("d_q2_3", "规划年底旅行行程", imp=True, urg=False,
         tags=["t_life"], created_days=6, durationNum=2, durationUnit="hour"),

    item("d_q3_1", "帮同事取快递", imp=False, urg=True,
         tags=["t_life"], created_days=0,
         remindAt=remind(16, 0), durationNum=1, durationUnit="hour"),
    item("d_q3_2", "缴纳本月物业费", imp=False, urg=True,
         tags=["t_life"], created_days=2,
         remindAt=remind(18, 30), durationNum=1, durationUnit="hour"),

    item("d_q4_1", "整理手机相册", imp=False, urg=False,
         tags=["t_life"], created_days=7, durationNum=2, durationUnit="hour"),
    item("d_q4_2", "看看新出的机械键盘", imp=False, urg=False,
         created_days=8, durationNum=1, durationUnit="hour"),

    # 已完成若干——分布在过去两周，让统计热力图有内容
    item("d_done_1", "晨会同步项目进度", tags=["t_work"],
         created_days=1, done=True, done_days=1, remindAt=remind(9, 0, days=1)),
    item("d_done_2", "完成每日代码 Review", tags=["t_work"],
         created_days=2, done=True, done_days=2, remindAt=remind(14, 0, days=2)),
    item("d_done_3", "健身房力量训练", tags=["t_health"],
         created_days=3, done=True, done_days=3, remindAt=remind(19, 30, days=3)),
    item("d_done_4", "整理书桌和文件", tags=["t_life"],
         created_days=4, done=True, done_days=4),
    item("d_done_5", "提交周报", tags=["t_work"],
         created_days=5, done=True, done_days=5, remindAt=remind(17, 0, days=5)),
    item("d_done_6", "预约牙医洗牙", tags=["t_health"],
         created_days=7, done=True, done_days=7),
    item("d_done_7", "读完《深度工作》第三章", tags=["t_study"],
         created_days=9, done=True, done_days=9),
    item("d_done_8", "给家人打电话", tags=["t_life"],
         created_days=12, done=True, done_days=12),
]

# ——— 习惯 habit：带打卡记录 ———
items += [
    item("d_habit_1", "早起 6:30", typ="habit", imp=True, urg=False, pinned=True,
         tags=["t_health"], created_days=30, reminderTime="06:30",
         habitCategory="sport",
         checkinDays=[daystr(x) for x in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12]]),
    item("d_habit_2", "读书 30 分钟", typ="habit", imp=True, urg=False,
         tags=["t_study"], created_days=30, reminderTime="21:00",
         habitCategory="study",
         checkinDays=[daystr(x) for x in [0, 1, 3, 4, 6, 7, 9, 10, 12, 13]]),
    item("d_habit_3", "每天喝水 2 升", typ="habit", imp=False, urg=False,
         tags=["t_health"], created_days=30, reminderTime="10:00",
         habitCategory="food",
         checkinDays=[daystr(x) for x in range(0, 14)]),
    item("d_habit_4", "睡前不刷手机", typ="habit", imp=True, urg=False,
         tags=["t_health"], created_days=20, reminderTime="23:00",
         habitCategory="game",
         checkinDays=[daystr(x) for x in [1, 2, 4, 5, 8, 9, 11]]),
]

# ——— 约束 limit：每月/每周限额，带已用次数 ———
items += [
    item("d_limit_1", "每月最多喝 2 次奶茶", typ="limit", imp=False, urg=False,
         tags=["t_health"], created_days=20, reminderTime="15:00",
         limitPeriod="month", limitCount=2,
         limitUsages={time.strftime("%Y-%m"): [ago(3), ago(9)]}),
    item("d_limit_2", "每周外卖不超过 3 次", typ="limit", imp=False, urg=False,
         tags=["t_health"], created_days=20,
         limitPeriod="week", limitCount=3,
         limitUsages={daystr(1): [ago(1), ago(2)]}),
    item("d_limit_3", "每天游戏不超过 1 小时", typ="limit", imp=False, urg=False,
         tags=["t_game"], created_days=15, limitPeriod="day", limitCount=1,
         limitUsages={daystr(0): [ago(0, 2)]}),
]

# ——— 课程 course（事项里的课程提醒）———
items += [
    item("d_course_1", "项目管理课", typ="course", imp=True, urg=False,
         tags=["t_study"], created_days=40, weekdays=[1, 3], courseTime="14:50"),
    item("d_course_2", "英语口语课", typ="course", imp=True, urg=False,
         tags=["t_study"], created_days=40, weekdays=[2, 4], courseTime="10:15"),
]

# ——— 比赛 contest / 纪念日 anniversary ———
items += [
    item("d_contest_1", "校园程序设计大赛", typ="contest", imp=True, urg=False,
         tags=["t_study"], created_days=10, repeatYearly=True,
         remindAt=remind(9, 0, days=15)),
    item("d_anni_1", "结婚纪念日", typ="anniversary", imp=True, urg=False,
         tags=["t_life"], created_days=60, repeatYearly=True,
         remindAt="2026-12-20 09:00"),
    item("d_anni_2", "妈妈生日", typ="anniversary", imp=True, urg=False,
         tags=["t_life"], created_days=60, repeatYearly=True,
         remindAt="2026-12-25 09:00"),
]

# ——— 回收站 trash ———
trash = [
    item("d_trash_1", "过期的健身卡续费提醒", tags=["t_life"],
         created_days=20, deletedAt=ago(2)),
    item("d_trash_2", "旧版软件安装包", created_days=25, deletedAt=ago(6)),
]

# ——— 标签 tags ———
tags = [
    {"id": "t_work",   "name": "工作",   "color": "#7BA7E8"},
    {"id": "t_study",  "name": "学习",   "color": "#6E9DD1"},
    {"id": "t_life",   "name": "生活",   "color": "#5FC9A3"},
    {"id": "t_health", "name": "健康",   "color": "#4FB98A"},
    {"id": "t_game",   "name": "娱乐",   "color": "#9884C7"},
]

# ——— 课表 courses（周视图，day 1-7，start/end 为小时浮点）———
courses = [
    {"id": "c1", "name": "高等数学",   "day": 1, "start": 8.0,  "end": 9.8,  "teacher": "王老师", "place": "教三 201", "weeks": "1-16", "color": "#6E9DD1"},
    {"id": "c2", "name": "大学英语",   "day": 1, "start": 13.0, "end": 14.8, "teacher": "李老师", "place": "外语楼 305", "weeks": "1-16", "color": "#4FB98A"},
    {"id": "c3", "name": "数据结构",   "day": 2, "start": 10.0, "end": 11.8, "teacher": "张老师", "place": "信息楼 402", "weeks": "1-16", "color": "#D59A5C"},
    {"id": "c4", "name": "线性代数",   "day": 2, "start": 15.0, "end": 16.8, "teacher": "陈老师", "place": "教二 108", "weeks": "1-16", "color": "#9884C7"},
    {"id": "c5", "name": "操作系统",   "day": 3, "start": 8.0,  "end": 9.8,  "teacher": "刘老师", "place": "信息楼 301", "weeks": "1-16", "color": "#4AAFA6"},
    {"id": "c6", "name": "概率论",     "day": 3, "start": 14.0, "end": 15.8, "teacher": "赵老师", "place": "教三 205", "weeks": "1-16", "color": "#D9869F"},
    {"id": "c7", "name": "计算机网络", "day": 4, "start": 10.0, "end": 11.8, "teacher": "周老师", "place": "信息楼 405", "weeks": "1-16", "color": "#6E9DD1"},
    {"id": "c8", "name": "体育",       "day": 4, "start": 16.0, "end": 17.8, "teacher": "吴老师", "place": "体育馆", "weeks": "1-16", "color": "#4FB98A"},
    {"id": "c9", "name": "编译原理",   "day": 5, "start": 8.0,  "end": 9.8,  "teacher": "孙老师", "place": "信息楼 203", "weeks": "1-16", "color": "#D59A5C"},
    {"id": "c10", "name": "人工智能导论", "day": 5, "start": 13.0, "end": 14.8, "teacher": "郑老师", "place": "信息楼 501", "weeks": "1-16", "color": "#9884C7"},
]

# ——— 专注记录：过去两周，覆盖 done / interrupted ———
focus_records = []
for d in [13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]:
    count = 1 if d % 3 == 0 else 2
    for j in range(count):
        start = at(9 + j * 2, 0, days=d)
        minutes = [25, 25, 50, 25][(d + j) % 4]
        focus_records.append({
            "start": int(start / 1000),
            "end": int((start + minutes * 60 * 1000) / 1000),
            "min": minutes,
            "status": "done" if not (d == 5 and j == 1) else "interrupted",
            "phase": "focus",
        })

# ——— 新美术方案：演示数据不激活自定义主题，外观页只展示 A/B/C ———
my_themes = []

data = {
    "items": items,
    "trash": trash,
    "tags": tags,
    "theme": "paper_ink",           # 演示 A 宣纸清单 + Things 3 新界面
    "theme_migrated": True,
    "mono_mascot_migrated": False,
    "theme_before_nailong": None,
    "custom_color_before_nailong": "",
    "active_theme_before_nailong": "",
    "btn_colors": {
        "done": "#3EAE8A", "edit": "#5B9FE8", "del": "#E0778B",
        "pin": "#F0A05F", "checkin": "#5FC9A3",
    },
    "font": "yahei",
    "mascot": "ely_01",
    "remind_front": True,
    "sys_toast": True,
    "bubble_pos": "br",
    "bubble_size": "m",
    "bubble_mascot": "l",
    "bubble_keep": 60,
    "bubble_keys": {"done": "a", "snooze": "d", "dismiss": "k"},
    "custom_color": "",
    "font_path": "",
    "font_name": "",
    "my_mascots": [],
    "my_themes": my_themes,
    "active_theme_id": "",
    "popup_accent": "#5B7566",
    "popup_title": "任务完成",
    "popup_bg": "",
    "bubble_accent": "#5B7566",
    "bubble_bg": "",
    "mascot_pos": "br",
    "mascot_hidden": False,
    "mascot_love": 12,
    "pet_mode": False,
    "onboarded": True,
    "pet_x": -1,
    "pet_y": -1,
    "ui_size": "m",
    "grid_cols": 4,
    "last_quadrant": "",
    "portrait": False,
    "killfeed": True,
    "killfeed_sound": True,
    "focus_min": 25,
    "break_min": 5,
    "focus_sound": True,
    "disconnect_on_focus_done": False,
    "focus_session": None,
    "focus_records": focus_records,
    "app_whitelist": ["code", "chrome", "notion"],
    "app_blacklist": ["bilibili", "weibo", "steam"],
    "app_guard_on": False,
    "focus_app_check": True,
    "focus_violations": 0,
    "ai_base_url": "https://api.deepseek.com",
    "ai_api_key": "",
    "ai_model": "deepseek-chat",
    "ai_preset": "DeepSeek",
    "focus_goal": "完成季度产品方案，准备部门分享",
    "ai_supervise": False,
    "ai_review": False,
    "last_review": "",
    "courses": courses,
    "schedule_term": "2026 秋",
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"OK -> {OUT}")
print(f"  items={len(items)} trash={len(trash)} tags={len(tags)} "
      f"courses={len(courses)} focus_records={len(focus_records)} "
      f"my_themes={len(my_themes)}")
