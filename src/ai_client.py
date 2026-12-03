# -*- coding: utf-8 -*-
"""轻记 · AI 接口（OpenAI 兼容 Chat Completions，纯标准库）。

设计要点：
- 只用 urllib，不给打包增加任何第三方依赖；flet/PIL 完全不依赖。
- 所有函数纯逻辑、可离屏单测；网络失败一律返回安全默认值，绝不抛到界面线程。
- base_url 自动补全：填 https://api.deepseek.com → /v1/chat/completions；
  填完整 endpoints 则原样使用。兼容 DeepSeek / OpenAI / 通义 / 智谱等。
- 返回内容做 markdown 代码围栏 / 前后废话容错，尽最大努力解析 JSON。
"""
import json
import re
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


def trim_cfg(cfg):
    """规范化配置，返回 (base_url, api_key, model)；缺 key 返回空串。"""
    cfg = cfg or {}
    base = str(cfg.get("ai_base_url") or DEFAULT_BASE).strip().rstrip("/")
    key = str(cfg.get("ai_api_key") or "").strip()
    model = str(cfg.get("ai_model") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if not base:
        base = DEFAULT_BASE
    return base, key, model


def is_configured(cfg):
    base, key, model = trim_cfg(cfg)
    return bool(key and base and model)


def endpoint(base):
    b = base.rstrip("/")
    low = b.lower()
    if low.endswith("/chat/completions"):
        return b
    # 已经带版本号路径（/v1、/v4、/api/paas/v4 等）就只补 chat/completions，
    # 不能再无条件加 /v1，否则智谱这类 /v4 接口会变成 /v4/v1/chat/completions。
    if re.search(r"/v\d+$", low):
        return b + "/chat/completions"
    # 常见域名根地址默认补 /v1；自定义完整路径（含 chat/completions）已上面处理
    return b + "/v1/chat/completions"


def chat(cfg, system, user, timeout=20, max_tokens=700, temperature=0.3):
    """调用兼容接口，返回文本；失败返回 (None, 错误信息)。"""
    base, key, model = trim_cfg(cfg)
    if not key:
        return None, "未填写 API Key"
    url = endpoint(base)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": str(system or "")},
            {"role": "user", "content": str(user or "")},
        ],
        "temperature": temperature,
        "max_tokens": int(max_tokens),
        "stream": False,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {key}",
            "User-Agent": "Qingji/2.5 (+AI supervisor)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=max(3, int(timeout))) as resp:
            body = resp.read().decode("utf-8", "replace")
        obj = json.loads(body)
        choices = obj.get("choices") or []
        if not choices:
            return None, "接口未返回内容"
        msg = choices[0].get("message") or {}
        text = msg.get("content") or choices[0].get("text") or ""
        if isinstance(text, list):
            text = "".join(
                str(x.get("text", "")) if isinstance(x, dict) else str(x)
                for x in text
            )
        text = str(text).strip()
        if not text:
            return None, "接口返回为空"
        return text, None
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:180]
        except Exception:
            detail = ""
        return None, f"HTTP {e.code} {detail}"
    except urllib.error.URLError as e:
        return None, f"网络错误：{str(getattr(e, 'reason', e))[:100]}"
    except Exception as e:
        return None, f"调用失败：{str(e)[:100]}"


_JSON_BLOCK = re.compile(r"```(?:json)?\s*(\{[\s\S]*?\}|\[[\s\S]*?\])\s*```", re.I)


def parse_json(text):
    """从可能带围栏/前后废话的文本里解析 JSON；失败返回 None。"""
    if not text:
        return None
    s = str(text).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    m = _JSON_BLOCK.search(s)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    # 退而求其次：截取第一个 { 到最后一个 }，或 [ 到 ]
    for op, cl in (("{", "}"), ("[", "]")):
        i, j = s.find(op), s.rfind(cl)
        if i >= 0 and j > i:
            try:
                return json.loads(s[i:j + 1])
            except Exception:
                pass
    return None


SYS_RECOMMEND = (
    "你是 Windows 应用使用管家。只输出严格 JSON，不要任何解释文字。"
    "字段：apps，数组，每项含 name（Windows 进程名，不含 .exe，小写）、"
    "side（white 或 black）、why（8-16 字中文理由）。"
    "name 必须是真实常见 Windows 进程名，例如 chrome/msedge/wechat/qq/"
    "code/douyin/bilibili/steam/excel/word/obsidian/idea/pycharm/spotify。"
    "最多 8 条，避免系统进程。"
)


def recommend_apps(cfg, goal, whitelist=None, blacklist=None, timeout=25):
    """按用户目标推荐应用名单。返回 (apps, error)。"""
    if not is_configured(cfg):
        return None, "请先在设置里填 API Key"
    wl = ", ".join((whitelist or [])[:20]) or "（空）"
    bl = ", ".join((blacklist or [])[:20]) or "（空）"
    prompt = (
        f"用户目标：{goal or '提升专注力'}\n"
        f"现有白名单：{wl}\n现有黑名单：{bl}\n"
        "请推荐应加入白名单（目标所需）和黑名单（容易分心）的应用，"
        "只给出未在现有名单中的新应用。"
    )
    text, err = chat(cfg, SYS_RECOMMEND, prompt, timeout=timeout, max_tokens=900)
    if err:
        return None, err
    obj = parse_json(text)
    if isinstance(obj, dict):
        arr = obj.get("apps") or obj.get("items") or []
    elif isinstance(obj, list):
        arr = obj
    else:
        arr = []
    out = []
    seen = set()
    for it in arr:
        if not isinstance(it, dict):
            continue
        raw_name = str(it.get("name") or "").strip().lower()
        if raw_name.endswith(".exe"):
            raw_name = raw_name[:-4]
        # 先去掉 .exe 再清非法字符，否则 "chrome.exe" 会变成 "chromeexe"，
        # 后面 endswith(".exe") 永远为假，名单里存进去也匹配不到进程。
        name = re.sub(r"[^a-z0-9_\-\u4e00-\u9fff]", "", raw_name)
        side = str(it.get("side") or "").strip().lower()
        if not name or side not in ("white", "black") or name in seen:
            continue
        seen.add(name)
        why = str(it.get("why") or "AI 推荐")[:40]
        out.append({"name": name, "side": side, "why": why})
    if not out:
        return None, "AI 没给出可用应用，换个目标描述再试"
    return out[:8], None


SYS_JUDGE = (
    "你是专注监督员。判断当前窗口是否让用户偏离目标。"
    "只输出严格 JSON：{\"violate\": true/false, \"reason\": \"12 字内中文理由\", "
    "\"level\": 0-3}。level 0=完全贴合，1=轻微无关，2=明显分心，3=严重游戏/短视频。"
    "只依据进程名和窗口标题判断，不臆测。"
)


def judge_focus(cfg, goal, name, title, phase="focus", timeout=12):
    """判断当前窗口是否分心。返回 (result_dict, error)。"""
    if not is_configured(cfg):
        return None, "未配置 AI"
    prompt = (
        f"专注/约束目标：{goal or '完成手头任务'}\n"
        f"当前阶段：{'专注' if phase == 'focus' else '休息'}\n"
        f"进程名：{name}\n窗口标题：{(title or '')[:120]}\n"
        "请判断是否偏离目标。"
    )
    text, err = chat(cfg, SYS_JUDGE, prompt, timeout=timeout,
                     max_tokens=200, temperature=0.1)
    if err:
        return None, err
    obj = parse_json(text)
    if not isinstance(obj, dict):
        return None, "AI 判定格式异常"
    try:
        level = int(obj.get("level", 0))
    except Exception:
        level = 0
    return {
        "violate": bool(obj.get("violate")) or level >= 2,
        "level": max(0, min(3, level)),
        "reason": str(obj.get("reason") or "偏离目标")[:30],
    }, None


SYS_REVIEW = (
    "你是温和高效的专注教练。根据数据给 2-3 句中文复盘点评，"
    "先肯定做到的，再指出一个可改进点，最后给一句具体建议。不要 markdown 标题，"
    "不要列表符号，总长 80 字以内。"
)


def review(cfg, goal, records=None, focus_minutes=0, violations=0, timeout=20):
    """生成复盘点评。返回 (text, error)。"""
    if not is_configured(cfg):
        return None, "未配置 AI"
    recs = records or []
    recent = []
    for r in recs[-8:]:
        if not isinstance(r, dict):
            continue
        ended = r.get("end")
        try:
            # focus.make_record 写的是 int 时间戳，直接切片会 TypeError
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ended)))
        except Exception:
            when = "?"
        mins = r.get("min", r.get("minutes", r.get("duration", "?")))
        recent.append(f"{when} 专注{mins}分钟 {r.get('status', '')}")
    prompt = (
        f"目标：{goal or '保持稳定专注'}\n"
        f"今日专注分钟：{focus_minutes}\n近几次记录：\n" + "\n".join(recent) + "\n"
        f"本次违规次数：{violations}\n请给简短复盘。"
    )
    return chat(cfg, SYS_REVIEW, prompt, timeout=timeout,
                max_tokens=350, temperature=0.6)


def list_candidates(exclude=None, limit=40):
    """列出运行中进程名候选（WMI 轻量 Query，失败回空），供手动勾选。"""
    out = []
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        # 64 位句柄必须声明 restype，否则默认 c_int 会把句柄截断成 32 位
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        # CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS=2)
        snap = k.CreateToolhelp32Snapshot(2, 0)
        if not snap or snap == 0xFFFFFFFFFFFFFFFF:
            return []
        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260),
            ]
        entry = PROCESSENTRY32()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
        ok = k.Process32FirstW(snap, ctypes.byref(entry))
        ex = {str(x).strip().lower() for x in (exclude or [])}
        while ok:
            n = str(entry.szExeFile).strip().lower()
            if n and n not in ex:
                out.append(n)
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            ok = k.Process32NextW(snap, ctypes.byref(entry))
        k.CloseHandle(snap)
    except Exception:
        return []
    # 过滤系统/自身进程，按名字排序
    try:
        import app_guard as _ag
        out = [_ag.normalize(n) for n in out]
        out = [n for n in out if n and not _ag.is_safe(n)
               and not n.startswith("[")]
    except Exception:
        out = [n for n in out if n and not n.startswith("[")]
    return sorted(set(out))[:limit]


if __name__ == "__main__":
    import sys
    cfg = {"ai_api_key": sys.argv[1] if len(sys.argv) > 1 else "",
           "ai_base_url": DEFAULT_BASE, "ai_model": DEFAULT_MODEL}
    print("configured:", is_configured(cfg))
    print("endpoint:", endpoint(DEFAULT_BASE))
    print("candidates:", list_candidates()[:10])
