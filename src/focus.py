# -*- coding: utf-8 -*-
"""轻记 · 专注模式纯逻辑（无 UI 依赖，可离屏单测）。

时间统一用 epoch 秒（time.time()）。会话记录绝对 endAt，因此退出程序期间
时间照走；重启后按 endAt 判定：未到点恢复剩余，已过点标记中断。
"""
import time

PHASE_FOCUS = "focus"
PHASE_BREAK = "break"
ST_RUNNING = "running"
ST_PAUSED = "paused"

ST_DONE = "done"
ST_INTERRUPTED = "interrupted"
ST_ABANDONED = "abandoned"

RECORD_LIMIT = 500


def new_session(phase, minutes, now=None):
    """创建新会话。minutes 在此固化，之后改设置不影响本次。"""
    now = time.time() if now is None else now
    try:
        minutes = max(1, min(240, int(minutes)))
    except Exception:
        minutes = 25
    return {
        "phase": phase if phase in (PHASE_FOCUS, PHASE_BREAK) else PHASE_FOCUS,
        "status": ST_RUNNING,
        "startedAt": now,
        "endAt": now + minutes * 60,
        "remain": minutes * 60,
        "minutes": minutes,
    }


def remain_seconds(s, now=None):
    """剩余秒（非负整数）。暂停时返回冻结的 remain。"""
    if not s:
        return 0
    now = time.time() if now is None else now
    if s.get("status") == ST_PAUSED:
        try:
            return max(0, int(round(float(s.get("remain", 0)))))
        except Exception:
            return 0
    try:
        return max(0, int(round(float(s.get("endAt", now)) - now)))
    except Exception:
        return 0


def pause(s, now=None):
    """暂停：冻结剩余时间。"""
    if not s or s.get("status") != ST_RUNNING:
        return s
    now = time.time() if now is None else now
    s["remain"] = remain_seconds(s, now)
    s["status"] = ST_PAUSED
    return s


def resume(s, now=None):
    """恢复：以剩余时间重新计算绝对结束点。"""
    if not s or s.get("status") != ST_PAUSED:
        return s
    now = time.time() if now is None else now
    s["endAt"] = now + remain_seconds(s, now)
    s["status"] = ST_RUNNING
    return s


def make_record(s, status, now=None):
    """从会话生成一条记录。status: done / interrupted / abandoned。"""
    now = time.time() if now is None else now
    s = s or {}
    try:
        start = float(s.get("startedAt", now))
    except Exception:
        start = now
    elapsed = max(0.0, now - start)
    if status == ST_DONE:
        # 正常完成记配置时长，避免 1 秒舍入误差
        try:
            minutes = max(1, int(s.get("minutes", 0)))
        except Exception:
            minutes = 1
    elif status == ST_ABANDONED:
        minutes = 0
    else:
        minutes = int(round(elapsed / 60.0))
    return {
        "start": int(start),
        "end": int(now),
        "min": minutes,
        "status": status,
        "phase": s.get("phase", PHASE_FOCUS),
    }


def append_record(records, rec):
    """追加记录并限制上限，防止数据无限膨胀。"""
    records = records if isinstance(records, list) else []
    records.append(rec)
    if len(records) > RECORD_LIMIT:
        del records[:-RECORD_LIMIT]
    return records


def restore(s, now=None):
    """重启恢复：返回 (session_or_none, expired_record_or_none)。

    - 无会话 / 已结束状态：None, None
    - 暂停中：原样恢复（剩余冻结，不因退出而流逝）
    - 运行中未到点：原样恢复（按 endAt 继续递减）
    - 运行中已过点：None, 一条 interrupted 记录
    """
    if not s or not isinstance(s, dict):
        return None, None
    now = time.time() if now is None else now
    if s.get("status") == ST_PAUSED:
        return s, None
    if s.get("status") != ST_RUNNING:
        return None, None
    try:
        expired = now >= float(s.get("endAt", now))
    except Exception:
        expired = False
    if expired:
        # 用预定结束时刻而非重开时刻生成记录，避免关机多日后时长虚高
        try:
            end_at = float(s.get("endAt", now))
        except Exception:
            end_at = now
        return None, make_record(s, ST_INTERRUPTED, min(end_at, now))
    return s, None


def today_stats(records, now=None):
    """返回 (今日完成专注次数, 今日专注总分钟)。只统计专注(非休息)且完成。"""
    now = time.time() if now is None else now
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    count, mins = 0, 0
    for r in records or []:
        if not isinstance(r, dict) or r.get("status") != ST_DONE:
            continue
        if r.get("phase", PHASE_FOCUS) != PHASE_FOCUS:
            continue
        try:
            rday = time.strftime("%Y-%m-%d", time.localtime(float(r.get("end", 0))))
        except Exception:
            continue
        if rday != day:
            continue
        count += 1
        try:
            mins += max(0, int(r.get("min", 0)))
        except Exception:
            pass
    return count, mins


def format_clock(seconds):
    """秒 -> MM:SS（超过 60 分钟显示 HH:MM:SS 由调用方决定，这里只到分）。"""
    seconds = max(0, int(seconds))
    return "%02d:%02d" % (seconds // 60, seconds % 60)
