"""组装发布目录：便携版文件夹 + payload.zip + 便携版分发 zip。

前置：已用 轻记.spec 打包出 dist/轻记/（onedir）。
"""
import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "dist" / "轻记"
DIST = ROOT / "dist"
VERSION = "3.9.1"


def log(msg):
    print(f"[release] {msg}", flush=True)


def copy_assets():
    src = ROOT / "assets"
    dst = APP_DIR / "assets"
    # 不再整目录 rmtree：覆盖复制即可，爱莉希雅与奶龙两套素材都要带。
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.jpg"),
                    dirs_exist_ok=True)
    log(f"素材已复制：{dst}")


def copy_data():
    """发布包只带空数据目录，绝不把开发机上的待办数据打进安装包。"""
    dst = APP_DIR / ".qingji_data"
    try:
        if dst.exists():
            shutil.rmtree(dst)
    except Exception as e:
        log(f"清理旧发布数据失败：{e}")
    dst.mkdir(parents=True, exist_ok=True)
    log(f"已准备空数据目录：{dst}")


def write_docs():
    note = APP_DIR / "使用说明.txt"
    note.write_text(
        f"轻记 v{VERSION} · 事项提醒与桌宠（爱莉希雅 / 奶龙）\n"
        "========================================\n\n"
        "【启动】双击「轻记.exe」。首次启动会打开新手引导。\n\n"
        "【便携】本文件夹可整体拷贝到其他 Windows 电脑，待办数据\n"
        "        保存在同目录的 .qingji_data 文件夹，跟着一起走。\n"
        "        建议放在非系统目录（如 D:\\轻记）以获得写入权限。\n\n"
        "【AI】设置 → AI 接入，选预设（DeepSeek / OpenAI / 通义 /\n"
        "        智谱 / Ollama / LM Studio）填 Key 即可；也可用本包附带的\n"
        "        dsh-plugin-qingji-ai 借用 DSH 当前模型（免第二份 Key），\n"
        "        步骤见 dsh-plugin-qingji-ai\\README.md。\n\n"
        "【桌宠】只保留两套形象：爱莉希雅（17 款动态）与奶龙（10 款表情）。\n"
        "        默认不显示桌宠，到「外观 → 吉祥物」主动选择后才会出现。\n"
        "        主题不再自动改桌宠，桌宠也不再自动改主题，二者完全独立。\n"
        "        右下角桌宠：单击摸头，双击唤起 AI 对话，拖动移动；\n"
        "        右键只保留关键功能（今日待办/打开主界面/换表情/隐藏/退出）。\n"
        "        透明度、大小、置顶、鼠标穿透、待机动作、整点提醒、归位\n"
        "        已移到「设置 → 桌面桌宠」，改完即时同步给桌宠。\n"
        "        全局热键：Ctrl+Alt+P 穿透、Ctrl+Alt+H 显隐、\n"
        "                  Ctrl+Alt+R 复位到右下角。\n\n"
        "【界面】今日页统一清爽布局：大日期 + 完成度进度条 +\n"
        "        四象限宫格（重要/紧急两级交叉），点象限放大该组清单。\n"
        "【按钮字号】设置 → 界面 →「按钮字号」可选 小 / 标准 / 大 / 特大，\n"
        "        胶囊、按钮、外观页选项会立刻跟着变，不用重启。\n"
        "        按钮文字默认常规字重，只有选中项才加粗，不再整片发黑。\n"
        "【新建事项】「新建事项」抽屉重排了分区：主色小竖条标题 + 名称 / 类型 /\n"
        "        提醒时间 / 更多设置，底部改为「取消 + 保存」，新建也能直接退。\n"
        "【桌面整理】顶部「桌面整理（DeskBox）」或托盘同名项进入格子视图。\n"
        "        全局热键：F7 显示/隐藏格子，Ctrl+Alt+S 整理桌面。\n"
        "        本版修复：打包版点「桌面整理」没有反应（tkinter 运行时没打进包），\n"
        "        现在 exe 已自带 tkinter / Tcl-Tk，格子能正常打开。\n"
        "【主题】旧主题全部删除，只保留三套新美术方案：\n"
        "        A 宣纸清单（暖纸白 + 苔绿）/ B 云朵工作台（云朵白 + 系统蓝）/\n"
        "        C 奶油手账（奶油白 + 低饱和粉）。文字、卡片、进度、选中态、\n"
        "        设置抽屉、提醒浮窗、完成弹窗与桌面整理模式统一使用同一套令牌。\n"
        "        字号按 15 页标题 / 13 分组 / 12 正文 / 11 辅助的层级排布。\n\n"
        "【托盘】关闭窗口后程序驻留在系统托盘；重复双击只会唤回已有窗口，\n"
        "        不会开第二个；右键托盘图标可退出，也可随时恢复网络。\n\n"
        "【卸载】便携版直接删除整个文件夹即可。\n"
        "        安装版请用「设置 → 应用」或安装目录的卸载程序。\n\n"
        "演示流程见同目录「3分钟演示脚本.txt」。\n"
        "完整功能请见 zip 同级「功能介绍.docx」（Word 文档）。\n\n"
        f"打包时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        encoding="utf-8-sig",
    )

    # bat 用 GBK 写，中文路径才不会乱码
    bat = APP_DIR / "Start.bat"
    bat.write_bytes(
        '@echo off\r\nstart "" "%~dp0\轻记.exe"\r\n'.encode("gbk")
    )
    log("说明与启动脚本已写入")


def copy_extras():
    """把 AI 相关扩展一起打包：轻记插件 + DSH 网关插件 + 完整功能文档。"""
    # 1) 轻记 Python 插件（进阶用法 B）
    src_plugins = ROOT / "plugins"
    if src_plugins.exists():
        dst_plugins = APP_DIR / "plugins"
        shutil.copytree(src_plugins, dst_plugins,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                        dirs_exist_ok=True)
        log(f"轻记插件已复制：{dst_plugins}")

    # 2) DSH 网关插件（方案 B：借用 DSH 模型）
    src_bundle = ROOT / "dsh-plugin-qingji-ai"
    if src_bundle.exists():
        dst_bundle = APP_DIR / "dsh-plugin-qingji-ai"
        shutil.copytree(src_bundle, dst_bundle,
                        ignore=shutil.ignore_patterns("node_modules", "__pycache__", "*.pyc"),
                        dirs_exist_ok=True)
        log(f"DSH 网关插件已复制：{dst_bundle}")

    # 3) 完整功能介绍：单独放在压缩包外面（和 zip 同级），方便不解压就能看
    doc = ROOT / "功能介绍.docx"
    if doc.exists():
        stale = APP_DIR / "功能介绍.docx"
        if stale.exists():
            stale.unlink()
        shutil.copy2(doc, DIST / "功能介绍.docx")
        log("功能介绍(docx) 已放到 zip 同级（不进压缩包）")

    # 4) 3 分钟演示脚本：包内和 zip 同级各留一份，演示时随手可取
    demo = ROOT / "3分钟演示脚本.txt"
    if demo.exists():
        shutil.copy2(demo, APP_DIR / "3分钟演示脚本.txt")
        shutil.copy2(demo, DIST / "3分钟演示脚本.txt")
        log("3分钟演示脚本已放入便携包与 zip 同级")


def zip_dir(src, out, top_dir=None, exclude=()):
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in src.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(src)
            if any(part in exclude for part in rel.parts):
                continue
            arc = Path(top_dir) / rel if top_dir else rel
            z.write(p, arc)
    log(f"压缩完成：{out.name} ({out.stat().st_size / 1024 / 1024:.1f} MB)")


def clean_strays():
    """清掉运行/打包过程留在发布目录里的杂项（flet 的 20 位随机临时文件、日志）。"""
    import re
    removed = 0
    for p in APP_DIR.iterdir():
        if p.is_file() and (re.fullmatch(r"[0-9A-Za-z]{20}", p.name) or p.name == "启动日志.txt"):
            p.unlink()
            removed += 1
    log(f"已清理杂项 {removed} 个")


def main():
    if not (APP_DIR / "轻记.exe").exists():
        raise SystemExit("找不到 dist/轻记/轻记.exe，请先运行 轻记.spec 打包")
    copy_assets()
    copy_data()
    write_docs()
    copy_extras()
    clean_strays()
    # 安装包 payload：不带顶层目录，解压即安装目录内容
    zip_dir(APP_DIR, DIST / "payload.zip", exclude=("payload.zip",))
    # 便携版分发包：带顶层目录，解压得到「轻记」文件夹
    zip_dir(APP_DIR, DIST / f"轻记-便携版-v{VERSION}.zip",
            top_dir="轻记", exclude=("payload.zip",))
    log("组装完成")


if __name__ == "__main__":
    main()
