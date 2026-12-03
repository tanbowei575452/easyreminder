# -*- coding: utf-8 -*-
"""轻记 · 统一 AI 接入：服务商预设 + 本地插件协议 + 配置读取。

目标：一个配置项通吃所有 OpenAI 兼容服务（DeepSeek/OpenAI/通义/Ollama/
LM Studio/当前软件等），并支持 plugins 目录里的自定义插件扩展。

配置只存本地 JSON（ai_base_url / ai_api_key / ai_model）。
主程序与桌宠都通过 read_ai_config() 读同一份配置，共用 ai_client.chat 发请求。
"""
import json
import os
import sys
from pathlib import Path

# 服务商预设：name -> (base_url, model, 说明, 是否需要 Key)
PRESETS = {
    "DeepSeek": ("https://api.deepseek.com", "deepseek-chat", "国产性价比高，推荐", True),
    "OpenAI": ("https://api.openai.com", "gpt-4o-mini", "官方 GPT 系列", True),
    "通义千问": ("https://dashscope.aliyuncs.com/compatible-mode", "qwen-plus", "阿里云 OpenAI 兼容模式", True),
    "智谱 GLM": ("https://open.bigmodel.cn/api/paas/v4/chat/completions", "glm-4-flash", "智谱 OpenAI 兼容", True),
    "Ollama 本地": ("http://localhost:11434", "qwen2.5", "本地免费，需先装 Ollama", False),
    "LM Studio": ("http://localhost:1234", "local-model", "本地免费，需先开 LM Studio", False),
    "当前软件/自定义": ("", "", "填你自己的兼容接口地址与模型名", True),
}


def app_data_dir():
    """应用数据目录（打包=exe 同级，源码=项目根）。"""
    try:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent
    except Exception:
        pass
    return Path(__file__).resolve().parent.parent


def config_candidates():
    """主程序可能写入的数据文件位置，按可靠性排序。

    main.py._pick_data_dir() 在源码模式用 CWD、打包模式用 exe 同级，
    只读目录还会退到 %LOCALAPPDATA%\\轻记\\data。这里全部列出来，
    桌宠/桌面整理才能读到主程序真正在用的那份配置。
    """
    out = []

    def add(p):
        try:
            p = Path(p)
            if p not in out:
                out.append(p)
        except Exception:
            pass

    try:
        if getattr(sys, "frozen", False):
            add(Path(sys.executable).resolve().parent / ".qingji_data" / "qingji_data.json")
    except Exception:
        pass
    try:
        add(Path(os.path.abspath(".")) / ".qingji_data" / "qingji_data.json")
    except Exception:
        pass
    add(Path(__file__).resolve().parent.parent / ".qingji_data" / "qingji_data.json")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        add(Path(local) / "轻记" / "data" / "qingji_data.json")
        add(Path(local) / "轻记" / ".qingji_data" / "qingji_data.json")
    try:
        add(Path.home() / ".qingji" / "qingji_data.json")
    except Exception:
        pass
    return out


def config_path():
    """返回实际存在的那份数据文件；都不存在时返回首选路径。"""
    cands = config_candidates()
    for p in cands:
        try:
            if p.exists():
                return p
        except Exception:
            continue
    return cands[0] if cands else Path(".qingji_data") / "qingji_data.json"


def read_ai_config():
    """从主程序数据文件读 AI 配置；失败返回空字典（桌宠用）。"""
    try:
        p = config_path()
        if not p.exists():
            return {}
        d = json.loads(p.read_text(encoding="utf-8"))
        return {
            "ai_base_url": str(d.get("ai_base_url") or "").strip(),
            "ai_api_key": str(d.get("ai_api_key") or "").strip(),
            "ai_model": str(d.get("ai_model") or "").strip(),
            "ai_preset": str(d.get("ai_preset") or "").strip(),
        }
    except Exception:
        return {}


def plugins_dir():
    return app_data_dir() / "plugins"


def list_plugins():
    """列出 plugins 目录里的 *.py 插件（只列文件名，不执行）。"""
    d = plugins_dir()
    if not d.exists():
        return []
    return sorted(str(p.name) for p in d.glob("*.py"))


def plugin_info(path):
    """读取插件头部注释里的元信息（# name: / # desc:），不导入执行。"""
    info = {"file": str(path), "name": Path(path).stem, "desc": ""}
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines()[:20]:
            s = line.strip().lstrip("#").strip()
            if s.lower().startswith("name:"):
                info["name"] = s.split(":", 1)[1].strip()
            elif s.lower().startswith("desc:"):
                info["desc"] = s.split(":", 1)[1].strip()
    except Exception:
        pass
    return info


def load_plugin(path):
    """动态加载插件模块，要求提供 chat(cfg, system, user) -> (text, err)。"""
    import importlib.util
    p = Path(path)
    if not p.exists():
        return None, "插件文件不存在"
    try:
        spec = importlib.util.spec_from_file_location("qj_plugin_" + p.stem, str(p))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if not callable(getattr(mod, "chat", None)):
            return None, "插件缺少 chat(cfg, system, user) 函数"
        return mod, None
    except Exception as e:
        return None, f"插件加载失败：{str(e)[:80]}"


def unified_chat(cfg, system, user, timeout=25):
    """统一发消息入口：优先插件，否则用 ai_client 走 OpenAI 兼容接口。"""
    cfg = cfg or {}
    plugin = str(cfg.get("ai_plugin") or "").strip()
    if plugin:
        mod, err = load_plugin(plugins_dir() / plugin)
        if err:
            return None, err
        try:
            return mod.chat(cfg, system, user)
        except Exception as e:
            return None, f"插件调用失败：{str(e)[:80]}"
    try:
        import ai_client as _ai
        return _ai.chat(cfg, system, user, timeout=timeout)
    except Exception as e:
        return None, f"AI 调用失败：{str(e)[:80]}"


def chat_simple(cfg, question, persona="你是轻记桌宠小轻，说话短、口语、温柔，最多三句。", timeout=25):
    """桌宠/通用单轮问答快捷入口。"""
    return unified_chat(cfg, persona, question, timeout=timeout)


if __name__ == "__main__":
    print("presets:", list(PRESETS))
    print("config:", read_ai_config())
    print("plugins:", list_plugins())
