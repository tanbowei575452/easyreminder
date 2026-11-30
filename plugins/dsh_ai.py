# name: dsh_ai
# desc: 把轻记的 AI 通道接到 DSH 本地 AI 网关（dsh-plugin-qingji-ai），无需自填 API Key
# -*- coding: utf-8 -*-
"""轻记 · DSH AI 网关插件（可选接入方式 B）。

和「方式 A：把内置 AI 通道指向网关」的区别：
  A 只改轻记设置的三个字段（base_url / key / model），任何版本都可用，推荐。
  B 走插件协议 chat(cfg, system, user)，适合想把「取 AI」这件事自己接管的人
    （例如按功能分流、加日志、换 prompt）。需要上层代码把 cfg["ai_plugin"]
    设为 "dsh_ai.py" —— 轻记当前面板只列出插件、不负责选中，所以 B 属于进阶用法。

用法：
  1) 在 DSH 里安装并启用 dsh-plugin-qingji-ai（它会在用户级目录写 bridge 文件）。
  2) 把本文件放进轻记的 plugins 目录。
  3) 让调用方把 cfg["ai_plugin"] 设为 "dsh_ai.py"（或直接 import 本模块：

     import dsh_ai; text, err = dsh_ai.chat({}, "你是助手", "你好")

  bridge 文件查找顺序（可移植，不写死路径）：
     ① cfg["dsh_bridge_file"]（显式指定）
     ② 环境变量 QINGJI_AI_BRIDGE_DIR 下的 bridge.json
     ③ 用户级目录：Windows=%LOCALAPPDATA%\\dsh-qingji-ai\\bridge.json
                    macOS/Linux=$XDG_DATA_HOME/dsh-qingji-ai/bridge.json
     ④ 兼容老位置：<轻记目录>/.qingji_data/dsh_ai_bridge.json

  纯标准库（urllib），不新增依赖；任何失败都返回 (None, 错误信息)，不抛到界面线程。
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

CFG_KEY = "dsh_bridge_file"


def _user_bridge_dir():
    env = os.environ.get("QINGJI_AI_BRIDGE_DIR")
    if env:
        return Path(env)
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "dsh-qingji-ai"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "dsh-qingji-ai"


def _candidates(cfg):
    p = str((cfg or {}).get(CFG_KEY) or "").strip()
    out = []
    if p:
        out.append(Path(p))
    out.append(_user_bridge_dir() / "bridge.json")
    # 兼容：插件位于 <app_data_dir>/plugins/，老版网关写在 <app_data_dir>/.qingji_data/
    out.append(Path(__file__).resolve().parent.parent / ".qingji_data" / "dsh_ai_bridge.json")
    return out


def _load_bridge(cfg):
    tried = []
    for path in _candidates(cfg):
        tried.append(str(path))
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception as e:
                raise RuntimeError("bridge 文件损坏：%s（%s）" % (path, e))
    raise RuntimeError(
        "找不到 DSH 网关 bridge 文件。请先在 DSH 启用 dsh-plugin-qingji-ai；"
        "已查找：%s" % " | ".join(tried)
    )


def chat(cfg, system, user, timeout=30, max_tokens=700, temperature=0.3):
    """对齐 ai_providers 插件协议：返回 (text, err)。"""
    try:
        bridge = _load_bridge(cfg)
        url = str(bridge.get("url") or "").rstrip("/")
        token = str(bridge.get("token") or "")
        if not url or not token:
            return None, "bridge 文件缺少 url/token"
        payload = {
            "system": str(system or ""),
            "user": str(user or ""),
            "max_tokens": int(max_tokens or 700),
            "temperature": float(temperature if temperature is not None else 0.3),
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url + "/chat",
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Authorization": "Bearer " + token,
                "User-Agent": "Qingji/dsh-ai-plugin",
            },
        )
        with urllib.request.urlopen(req, timeout=max(5, int(timeout))) as resp:
            body = resp.read().decode("utf-8", "replace")
        obj = json.loads(body)
        text = str(obj.get("text") or "").strip()
        if not obj.get("ok", bool(text)) and not text:
            return None, "网关返回为空"
        return text, None
    except Exception as e:  # noqa: BLEND0651 - 与 ai_client 一致，异常不外抛
        return None, "调用 DSH 网关失败：%s" % str(e)[:160]


if __name__ == "__main__":
    print("候选 bridge:", [str(p) for p in _candidates({})])
    print("test:", chat({}, "你是轻记桌宠，说话短、口语。", "嗨，用一句话跟我打个招呼"))
