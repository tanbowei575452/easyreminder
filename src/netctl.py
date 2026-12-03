"""网络开关：专注完成后自动断网 / 一键恢复。

设计原则（安全第一）：
1. 只用 netsh 禁用“当前启用”的网卡，不碰本来就是禁用状态的。
2. 断网前把被禁用的网卡名写进状态文件，恢复时只启用这些名字，
   绝不误开用户自己关掉的网卡。
3. 需要管理员权限；无权限时返回明确错误，不崩溃、不静默失败。
4. 断网/恢复都写日志，方便排查。

Windows 专用；非 Windows 直接返回不支持。
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# 记录“被轻记断掉的网卡”，用于精确恢复
STATE_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "轻记-断网状态.json"
LOG_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "轻记-断网日志.log"


def _log(msg):
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except Exception:
        pass


def is_admin():
    """是否以管理员权限运行（netsh 改网卡必须管理员）。"""
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _run(netsh_args):
    """运行 netsh，返回 (ok, 输出文本)。隐藏窗口，避免弹黑框。"""
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(
            ["netsh", *netsh_args],
            capture_output=True, text=True,
            encoding="gbk", errors="replace",
            creationflags=flags, timeout=20,
        )
        out = (r.stdout or "") + (r.stderr or "")
        return r.returncode == 0, out.strip()
    except Exception as e:
        return False, str(e)


def list_adapters():
    """列出所有网卡及其启用状态：[(名称, 是否启用), ...]。"""
    ok, out = _run(["interface", "show", "interface"])
    if not ok:
        return []
    rows = []
    # 中文 netsh: "已启用  已连接  专用  以太网"
    # 英文 netsh: "Enabled  Connected  Dedicated  Ethernet"
    # 网卡名可能带空格，必须按第 4 列之后整体取，不能简单取 parts[-1]。
    pattern = re.compile(r"^\s*(已启用|已禁用|Enabled|Disabled)\s+\S+\s+\S+\s+(.+?)\s*$")
    for line in out.splitlines():
        m = pattern.match(line)
        if not m:
            continue
        state, name = m.group(1), m.group(2)
        rows.append((name, state in ("已启用", "Enabled")))
    return rows


def disconnect():
    """断网：禁用所有当前启用的网卡。返回 (ok, 提示)。"""
    if sys.platform != "win32":
        return False, "仅在 Windows 上支持自动断网"
    if not is_admin():
        return False, "需要以管理员身份启动轻记才能断网"
    adapters = list_adapters()
    if not adapters:
        return False, "没有找到可操作的网卡，或 netsh 读取失败"
    disabled = []
    failed = []
    for name, enabled in adapters:
        if not enabled:
            continue
        ok, out = _run(["interface", "set", "interface", f"name={name}", "admin=disabled"])
        if ok:
            disabled.append(name)
            _log(f"已禁用网卡: {name}")
        else:
            failed.append(name)
            _log(f"禁用网卡失败: {name} -> {out}")
    if not disabled:
        return False, "断网失败：没有网卡被成功禁用（可能权限不足）"
    # 状态文件写失败就必须回滚，否则断网后永远不知道该恢复哪些网卡
    try:
        tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
        tmp.write_text(
            json.dumps({"disabled": disabled, "at": datetime.now().isoformat()},
                       ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(STATE_FILE)
    except Exception as e:
        _log(f"写断网状态失败，回滚断网: {e}")
        for name in disabled:
            _run(["interface", "set", "interface", f"name={name}", "admin=enabled"])
        return False, "断网已回滚：无法保存恢复信息，请先检查数据目录写入权限"
    if failed:
        # 多网卡时只禁掉一部分不能报「已断网」，否则用户以为彻底断开了
        return True, (f"断网不完整：已禁用 {'、'.join(disabled)}，"
                      f"未成功 {'、'.join(failed)}（可能权限不足或网卡正忙）")
    return True, f"已断网，禁用网卡：{'、'.join(disabled)}"


def restore():
    """恢复网络：只启用被本模块禁用的网卡。返回 (ok, 提示)。"""
    if sys.platform != "win32":
        return False, "仅在 Windows 上支持恢复网络"
    if not STATE_FILE.exists():
        return False, "当前没有需要恢复的网络"
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        names = data.get("disabled") or []
    except Exception as e:
        _log(f"读断网状态失败: {e}")
        return False, "断网状态文件损坏，无法自动恢复"
    if not names:
        try:
            STATE_FILE.unlink()
        except Exception:
            pass
        return False, "当前没有需要恢复的网络"
    if not is_admin():
        return False, "需要以管理员身份启动轻记才能恢复网络"
    restored = []
    for name in names:
        ok, out = _run(["interface", "set", "interface", f"name={name}", "admin=enabled"])
        if ok:
            restored.append(name)
            _log(f"已恢复网卡: {name}")
        else:
            _log(f"恢复网卡失败: {name} -> {out}")
    # 全部尝试过再清状态；失败项保留下来，下次可重试
    if len(restored) == len(names):
        try:
            STATE_FILE.unlink()
        except Exception:
            pass
    else:
        try:
            data["disabled"] = [n for n in names if n not in restored]
            STATE_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    if restored:
        return True, f"已恢复网络：{'、'.join(restored)}"
    return False, "恢复失败，请手动启用网卡或重启电脑"


def is_disconnected():
    """是否处于“被轻记断网”状态（有状态文件且仍有待恢复网卡）。"""
    try:
        if not STATE_FILE.exists():
            return False
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return bool(data.get("disabled"))
    except Exception:
        return False
