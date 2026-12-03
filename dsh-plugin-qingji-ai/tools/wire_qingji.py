# -*- coding: utf-8 -*-
"""轻记 · DSH 网关接线工具（可选，方式 A 的一键版）

作用：把「轻记内置 AI 通道」的三个字段写到轻记的数据文件里，指向本机 DSH 网关：
    ai_base_url = http://127.0.0.1:8731
    ai_api_key  = <网关令牌，从 bridge 文件读>
    ai_model    = deepseek-flash（可改）
    ai_preset   = 当前软件/自定义

用法（Windows / macOS / Linux 都一样，纯标准库）：
    python wire_qingji.py            # 自动找轻记数据文件并写入（会先备份）
    python wire_qingji.py --print    # 只打印三个值，自己贴进轻记「设置 → AI 接入」
    python wire_qingji.py --data "D:\\轻记\\.qingji_data\\qingji_data.json"
    python wire_qingji.py --model my-model --restore

注意：写入用无 BOM 的 UTF-8。带 BOM 的 JSON 会让轻记 read_ai_config() 抛异常，
界面上表现为「未填写 API Key」——这是真实踩过的坑。
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

BASE_URL = "http://127.0.0.1:8731"
PRESET = "当前软件/自定义"


def _utf8_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def bridge_candidates():
    out = []
    env = os.environ.get("QINGJI_AI_BRIDGE_DIR")
    if env:
        out.append(Path(env) / "bridge.json")
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        out.append(Path(base) / "dsh-qingji-ai" / "bridge.json")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        out.append(Path(base) / "dsh-qingji-ai" / "bridge.json")
    return out


def read_bridge():
    tried = []
    for p in bridge_candidates():
        tried.append(str(p))
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8")), str(p)
    raise SystemExit(
        "找不到 DSH 网关 bridge 文件，先在 DSH 里安装并启用 dsh-plugin-qingji-ai。\n已查找：\n  "
        + "\n  ".join(tried)
    )


def data_candidates():
    """轻记数据文件可能的落点：源码根目录 / exe 同级 / 常见安装位置。"""
    home = Path.home()
    cands = [
        Path.cwd() / ".qingji_data" / "qingji_data.json",
        home / "Easyreminder" / ".qingji_data" / "qingji_data.json",
        home / "Desktop" / "Easyreminder" / ".qingji_data" / "qingji_data.json",
    ]
    if sys.platform.startswith("win"):
        la = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        cands += [
            # 主程序在只读目录安装时会退到这里（main.py._pick_data_dir）
            Path(la) / "轻记" / "data" / "qingji_data.json",
            Path(la) / "轻记" / ".qingji_data" / "qingji_data.json",
            Path(la) / "Programs" / "轻记" / ".qingji_data" / "qingji_data.json",
            Path(la) / "Programs" / "Easyreminder" / ".qingji_data" / "qingji_data.json",
            home / "AppData" / "Local" / "Programs" / "轻记" / ".qingji_data" / "qingji_data.json",
        ]
    return cands


def find_data(explicit):
    if explicit:
        p = Path(explicit).expanduser()
        if not p.exists():
            raise SystemExit("指定的数据文件不存在：%s" % p)
        return p
    found = []
    seen = set()
    for p in data_candidates():
        if not p.exists():
            continue
        rp = str(p.resolve())
        if rp in seen:
            continue
        seen.add(rp)
        found.append(p)
    if len(found) == 1:
        return found[0]
    if not found:
        raise SystemExit(
            "没找到轻记数据文件，请用 --data 指定，例如：\n"
            '  python wire_qingji.py --data "D:\\\\轻记\\\\.qingji_data\\\\qingji_data.json"'
        )
    raise SystemExit(
        "找到多个数据文件，请用 --data 指定要写哪一个：\n  "
        + "\n  ".join(str(p) for p in found)
    )


def latest_backup(data_path):
    backups = sorted(data_path.parent.glob(data_path.name + ".bak-dsh-*"))
    return backups[-1] if backups else None


def write_json_no_bom(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def selftest(url, token):
    """不依赖轻记源码的自检：走 /health + /chat，确认网关与模型都可用。"""
    import urllib.error
    import urllib.request

    def call(path, payload=None):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url + path,
            data=data,
            method="POST" if data else "GET",
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Authorization": "Bearer " + token,
            },
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))

    health = call("/health")
    print("  /health : ok=%s provider=%s model=%s" % (health.get("ok"), health.get("provider"), health.get("model")))
    out = call("/chat", {"system": "你是自检助手，回答简短。", "user": "请回复：网关可用", "max_tokens": 50})
    text = (out.get("text") or "").strip()
    print("  /chat   : %s" % (text or "（模型返回空文本，但网关与鉴权正常）"))
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="把轻记内置 AI 通道接到 DSH 网关")
    ap.add_argument("--data", help="轻记数据文件路径（qingji_data.json）")
    ap.add_argument("--model", default="deepseek-flash", help="写入的模型名（默认 deepseek-flash）")
    ap.add_argument("--print", dest="print_only", action="store_true", help="只打印三个值，不写文件")
    ap.add_argument("--selftest", action="store_true", help="不写文件，只测网关与模型是否可用")
    ap.add_argument("--restore", action="store_true", help="用最近一次备份恢复 AI 配置")
    args = ap.parse_args(argv)

    bridge, bridge_path = read_bridge()
    url = str(bridge.get("url") or "").rstrip("/") or BASE_URL
    token = str(bridge.get("token") or "")
    if not token:
        raise SystemExit("bridge 文件里没有 token，网关可能没启动")

    if args.selftest:
        print("网关自检（%s）：" % url)
        return 0 if selftest(url, token) else 1

    if args.print_only:
        print("把下面三个值填进 轻记 → 设置 → AI 接入，然后点保存：\n")
        print("  接口地址 base_url : %s" % url)
        print("  API Key          : %s" % token)
        print("  模型名 model      : %s" % args.model)
        print("\n（bridge 文件：%s）" % bridge_path)
        return 0

    data_path = find_data(args.data)
    data = json.loads(data_path.read_text(encoding="utf-8-sig"))

    if args.restore:
        bak = latest_backup(data_path)
        if not bak:
            raise SystemExit("没有找到备份文件（*.bak-dsh-*），无法恢复")
        old = json.loads(bak.read_text(encoding="utf-8-sig"))
        for k in ("ai_base_url", "ai_api_key", "ai_model", "ai_preset"):
            if k in old:
                data[k] = old[k]
        write_json_no_bom(data_path, data)
        print("已从备份恢复 AI 配置：%s" % bak)
        return 0

    bak = data_path.with_name(data_path.name + ".bak-dsh-" + time.strftime("%Y%m%d-%H%M%S"))
    bak.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    data["ai_base_url"] = url
    data["ai_api_key"] = token
    data["ai_model"] = args.model
    data["ai_preset"] = PRESET
    write_json_no_bom(data_path, data)

    print("已接入 DSH 网关")
    print("  数据文件 : %s" % data_path)
    print("  备份     : %s" % bak)
    print("  base_url : %s" % url)
    print("  model    : %s" % args.model)
    print("\n下一步：打开轻记 → 设置 → AI 接入，确认三项无误后点「保存」，")
    print("       再打开想用的功能开关（AI 监督 / AI 复盘 / 桌宠对话）。")
    print("回滚：python wire_qingji.py --restore --data \"%s\"" % data_path)
    return 0


if __name__ == "__main__":
    _utf8_stdout()
    sys.exit(main())
