"""轻记 · 安装向导（单 exe）。

打包后从 sys._MEIPASS/payload.zip 解压便携版内容到用户选择的目录，
创建桌面/开始菜单快捷方式并写入卸载信息。支持 --uninstall 卸载。

用 -EncodedCommand 调 PowerShell 建快捷方式，彻底绕开中文路径编码问题。
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import zipfile
from pathlib import Path

APP = "轻记"
EXE = "轻记.exe"
REG_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\QingJi"
PRODUCT_VERSION = "3.9.0"


def payload_path():
    base = getattr(sys, "_MEIPASS", None)
    if base:
        # spec 的 datas 目标目录可能是 payload/ 或直接根目录，两处都兼容
        for p in (Path(base) / "payload" / "payload.zip", Path(base) / "payload.zip"):
            if p.exists():
                return p
    return Path(__file__).resolve().parent.parent / "dist" / "payload.zip"


def default_install_dir():
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return str(Path(local) / APP)


def ps_run(script):
    """用 UTF-16LE + EncodedCommand 执行 PowerShell，中文路径不会乱码。"""
    enc = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    try:
        return subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
            capture_output=True, timeout=25,
            encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None


def ps_quote(s):
    return str(s).replace("'", "''")


def make_shortcut(link, target, workdir, desc):
    link = Path(link)
    link.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        "$sc = $ws.CreateShortcut('{link}'); "
        "$sc.TargetPath = '{target}'; "
        "$sc.WorkingDirectory = '{work}'; "
        "$sc.IconLocation = '{target},0'; "
        "$sc.Description = '{desc}'; "
        "$sc.Save()"
    ).format(link=ps_quote(link), target=ps_quote(target),
             work=ps_quote(workdir), desc=ps_quote(desc))
    ps_run(script)
    return link.exists()


def shortcut_paths(target_dir):
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
    start = (Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
             / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    # 只建开始菜单顶层快捷方式，不再套一层子目录（该目录在部分环境无写权限）
    return ([desktop / f"{APP}.lnk"], [start / f"{APP}.lnk"])


def read_reg():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            return {n: winreg.QueryValueEx(k, n)[0] for n in
                    ("InstallLocation", "DisplayVersion")}
    except Exception:
        return {}


def write_reg(target_dir, uninstall_exe=None):
    import winreg
    try:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY)
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, PRODUCT_VERSION)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(Path(target_dir) / EXE))
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(target_dir))
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, APP)
        # 卸载入口必须指向真实存在的文件：复制卸载器失败时退回主程序 exe，
        # 否则「设置 → 应用」里的卸载项会指向一个不存在的 exe。
        un = Path(uninstall_exe) if uninstall_exe else Path(target_dir) / EXE
        if not un.exists():
            un = Path(target_dir) / EXE
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ,
                          f'"{un}" --uninstall')
        winreg.CloseKey(key)
    except Exception:
        pass


def del_reg():
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_KEY)
    except Exception:
        pass


def install(target_dir, desktop, startmenu, log):
    """返回 (成功, 消息)。"""
    target = Path(target_dir)
    src = payload_path()
    if not src.exists():
        return False, f"找不到安装包内容：{src}"
    try:
        target.mkdir(parents=True, exist_ok=True)
        log(f"解压到：{target}")
        target_resolved = target.resolve()
        with zipfile.ZipFile(src) as z:
            bad = z.testzip()
            if bad:
                return False, f"安装包损坏：{bad}"
            # 防 zip-slip：即使 payload.zip 被替换，也不能把文件写到安装目录之外
            for name in z.namelist():
                dest = (target / name).resolve()
                try:
                    dest.relative_to(target_resolved)
                except ValueError:
                    return False, f"安装包包含非法路径：{name}"
            z.extractall(target)
    except Exception as e:
        return False, f"解压失败：{e}"

    # 把安装器自身复制一份进安装目录，作为固定卸载入口；
    # 复制失败时写注册表要退回真实存在的 exe，不能指向不存在的文件。
    uninstaller_exe = target / "卸载轻记.exe"
    try:
        uninstaller = Path(sys.executable).resolve()
        if uninstaller.exists():
            shutil.copy2(uninstaller, uninstaller_exe)
    except Exception as e:
        log(f"卸载器复制失败：{e}")
    if not uninstaller_exe.exists():
        uninstaller_exe = target / EXE

    made = []
    try:
        dsk, stm = shortcut_paths(target)
        exe = str(target / EXE)
        if desktop:
            for p in dsk:
                if make_shortcut(p, exe, str(target), f"{APP} · 事项提醒与桌面陪伴宠"):
                    made.append(str(p))
        if startmenu:
            for p in stm:
                if make_shortcut(p, exe, str(target), f"{APP} · 事项提醒与桌面陪伴宠"):
                    made.append(str(p))
    except Exception as e:
        log(f"快捷方式创建异常：{e}")

    write_reg(target, uninstaller_exe)
    return True, f"安装完成：{target}\n快捷方式 {len(made)} 个\n可从「设置 → 应用」或安装目录的「卸载轻记.exe」卸载。"


def finish_uninstall(target_dir):
    """延迟清理进程：等主卸载器退出后再删目录。"""
    target = Path(target_dir)
    for _ in range(40):
        try:
            shutil.rmtree(target)
            break
        except Exception:
            time.sleep(0.25)
    # 清理自身临时副本
    try:
        p = Path(sys.argv[0]).resolve()
        if p.parent == Path(tempfile.gettempdir()):
            p.unlink(missing_ok=True)
    except Exception:
        pass


def uninstall(log):
    reg = read_reg()
    target = Path(reg.get("InstallLocation", "")) if reg.get("InstallLocation") else None
    if not target or not target.exists():
        return False, "未检测到已安装的轻记，或安装目录已被删除。"

    # 删快捷方式
    try:
        dsk, stm = shortcut_paths(target)
        for p in list(dsk) + list(stm):
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass
    except Exception:
        pass
    del_reg()

    # 用户数据另存一份，卸载不丢待办
    try:
        data = target / ".qingji_data"
        if data.exists():
            # 必须放在安装目录之外：默认安装目录就是 LOCALAPPDATA/轻记，
            # 旧实现把备份放回安装目录里，随后 rmtree 会连备份一起删掉。
            local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
            backup_root = local / f"{APP}卸载备份"
            backup_root.mkdir(parents=True, exist_ok=True)
            backup = backup_root / "卸载前数据备份"
            if backup.exists():
                backup = backup_root / f"卸载前数据备份-{int(time.time())}"
            shutil.copytree(data, backup, dirs_exist_ok=True)
            log(f"待办数据已备份到：{backup}")
    except Exception as e:
        log(f"数据备份失败：{e}")

    # 复制自身到临时目录，启动延迟清理，当前进程先退出
    try:
        tmp = Path(tempfile.gettempdir()) / "qj_uninstall_helper.exe"
        shutil.copy2(sys.executable, tmp)
        subprocess.Popen([str(tmp), "--finish-uninstall", str(target)],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        return True, f"已注销，但自动删除目录失败：{e}\n请手动删除：{target}"
    return True, "卸载完成（含数据备份）。"


# ---------------- GUI ----------------

def build_gui():
    root = tk.Tk()
    root.title(f"{APP} 安装向导 v{PRODUCT_VERSION}")
    root.geometry("520x340")
    root.resizable(False, False)
    try:
        ico = Path(sys.executable) if getattr(sys, "frozen", False) else None
        if ico:
            root.iconbitmap(str(ico))
    except Exception:
        pass

    tk.Label(root, text=f"轻记 · 事项提醒与桌面陪伴宠", font=("Microsoft YaHei UI", 17, "bold")).pack(pady=(22, 6))
    tk.Label(root, text="安装后会创建桌面与开始菜单入口，数据保存在安装目录内。",
             font=("Microsoft YaHei UI", 9), foreground="#667").pack()

    frm = tk.Frame(root)
    frm.pack(fill="x", padx=28, pady=18)
    tk.Label(frm, text="安装位置：", font=("Microsoft YaHei UI", 10)).grid(row=0, column=0, sticky="w")
    path_var = tk.StringVar(value=default_install_dir())
    tk.Entry(frm, textvariable=path_var, font=("Microsoft YaHei UI", 10), width=38).grid(row=0, column=1, padx=6)

    def browse():
        d = tk.filedialog.askdirectory(title="选择安装目录")
        if d:
            path_var.set(d)

    tk.Button(frm, text="浏览…", command=browse, width=8).grid(row=0, column=2)

    desk = tk.BooleanVar(value=True)
    start = tk.BooleanVar(value=True)
    tk.Checkbutton(root, text="创建桌面快捷方式", variable=desk, font=("Microsoft YaHei UI", 10)).pack(anchor="w", padx=30)
    tk.Checkbutton(root, text="创建开始菜单快捷方式", variable=start, font=("Microsoft YaHei UI", 10)).pack(anchor="w", padx=30, pady=2)

    status = tk.StringVar(value="")
    tk.Label(root, textvariable=status, font=("Microsoft YaHei UI", 9),
             foreground="#2a8f6e", wraplength=460, justify="left").pack(pady=8)

    def do_install():
        btn.config(state="disabled")
        status.set("正在安装，请稍候…")
        root.update_idletasks()

        def task():
            ok, msg = install(path_var.get().strip(), desk.get(), start.get(), lambda s: None)
            root.after(0, lambda: (status.set(msg), btn.config(state="normal"),
                                   finish.config(text="完成", command=root.destroy)))

        import threading
        threading.Thread(target=task, daemon=True).start()

    btn = tk.Button(root, text="开始安装", command=do_install, width=16, height=2,
                    bg="#34B892", fg="white", activebackground="#228F6E",
                    font=("Microsoft YaHei UI", 11, "bold"), relief="flat")
    btn.pack(pady=6)
    finish = tk.Button(root, text="取消", command=root.destroy, width=10, relief="flat")
    finish.pack()

    # 已安装时给出提示
    reg = read_reg()
    if reg.get("InstallLocation"):
        status.set(f"检测到已安装：{reg['InstallLocation']}\n重新安装会覆盖程序文件，待办数据会保留。")

    root.mainloop()


def main():
    args = sys.argv[1:]
    if args and args[0] == "--finish-uninstall":
        raw = args[1] if len(args) > 1 else ""
        if raw:
            target = Path(raw).resolve()
            # 绝不删当前目录 / 盘符根目录 / 用户主目录
            if target.is_dir() and target not in {
                    Path(target.anchor).resolve(), Path.home().resolve(),
                    Path.cwd().resolve()}:
                finish_uninstall(str(target))
        return 0
    if args and args[0] == "--uninstall":
        root = tk.Tk()
        root.withdraw()
        ok, msg = uninstall(lambda s: print(s))
        from tkinter import messagebox
        messagebox.showinfo("卸载轻记", msg)
        root.destroy()
        return 0 if ok else 1
    build_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())
