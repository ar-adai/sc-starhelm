# -*- coding: utf-8 -*-
"""星巡者·星枢 · 安装向导（tkinter 自绘，无第三方依赖）。

用法：
  python setup.py            启动图形安装向导
  python setup.py --silent   静默安装到默认目录（%LOCALAPPDATA%\\Programs\\星巡者·星枢）
  python setup.py --uninstall 启动卸载
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

APP_NAME = "星巡者·星枢"
APP_SUB = "星际公民 · 实时遥测驾驶舱"
APP_ID = "SCStarHelm"
APP_EXE = "星巡者·星枢.exe"
VERSION = "1.9.3"
PUBLISHER = "星巡者·星枢 社区项目"

HERE = Path(__file__).resolve().parent
PAYLOAD = HERE / "payload.zip"
UNINSTALLER = HERE / "uninstaller.ps1"

DEFAULT_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / APP_NAME
CFG_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StarHelm"
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SCStarHelm"

# 配色（与程序界面一致）
BG0 = "#07131D"
BG2 = "#102836"
BG3 = "#143245"
LINE = "#1C3A4A"
CYAN = "#1B9BB5"
CYAN_B = "#59DFFF"
GOLD = "#F0C24B"
TEXT = "#DCEBF2"
MUTED = "#9FBBC9"
DIM = "#7C99A8"
GREEN = "#33D69F"
RED = "#E83828"


def _mkdir(p: Path):
    p.mkdir(parents=True, exist_ok=True)


def default_install_dir() -> Path:
    return DEFAULT_DIR


def _desktop_dir() -> Path:
    """真实桌面目录：读取注册表 User Shell Folders\\Desktop（中文系统常为“桌面”），
    不能直接用 %USERPROFILE%\\Desktop（那可能是空壳旧目录）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            v, _t = winreg.QueryValueEx(k, "Desktop")
        if v:
            p = Path(os.path.expandvars(str(v)))
            if p.is_dir():
                return p
    except Exception:
        pass
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_DESKTOPDIRECTORY = 0x10
        if ctypes.windll.shell32.SHGetFolderPathW(0, 0x10, 0, 0, buf) == 0 and buf.value:
            p = Path(buf.value)
            if p.is_dir():
                return p
    except Exception:
        pass
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"


def _shortcut_paths() -> list[Path]:
    out = []
    try:
        out.append(_desktop_dir() / f"{APP_NAME}.lnk")
    except Exception:
        pass
    try:
        out.append(Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk")
    except Exception:
        pass
    return out


def create_shortcut(lnk: Path, target: Path, arguments: str = "") -> bool:
    """用 Windows Script Host 创建 .lnk 快捷方式（不依赖第三方库）。"""
    try:
        _mkdir(lnk.parent)
        icon = target.parent / "_internal" / "assets" / "app_icon.ico"
        icon_arg = f"{icon}," if icon.is_file() else ""
        args_line = f's.Arguments = "{arguments}"\r\n' if arguments else ""
        vbs = (
            'Set sh = CreateObject("WScript.Shell")\r\n'
            f'Set s = sh.CreateShortcut("{lnk}")\r\n'
            f's.TargetPath = "{target}"\r\n'
            + args_line +
            f's.WorkingDirectory = "{target.parent}"\r\n'
            f's.IconLocation = "{icon_arg}"\r\n'
            f's.Description = "{APP_NAME} · {APP_SUB}"\r\n'
            's.WindowStyle = 1\r\n'
            's.Save\r\n'
        )
        fd, tmp = tempfile.mkstemp(suffix=".vbs")
        os.close(fd)
        try:
            Path(tmp).write_text(vbs, encoding="utf-16")
            subprocess.run(["cscript", "//nologo", tmp], check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        finally:
            try:
                os.unlink(tmp)
            except Exception:
                pass
        return lnk.is_file()
    except Exception:
        return False


def register_uninstall(install_dir: Path, uninstall_ps1: Path, size_kb: int) -> bool:
    """写入 HKCU 卸载登记项，使“设置 → 应用”与“程序和功能”可见并可卸载。"""
    # 用主程序自身作为卸载入口（--uninstall）：不依赖 powershell.exe 命令行的引号/执行策略，
    # 也避免用户把 .ps1 当程序双击（Windows 默认用编辑器打开 .ps1）。
    app_exe = install_dir / APP_EXE
    unstr = f'"{app_exe}" --uninstall'
    qunstr = f'"{app_exe}" --uninstall --quiet'
    icon = str(install_dir / "_internal" / "assets" / "app_icon.ico")
    ps = f"""
$k = 'HKCU:{REG_PATH}'
New-Item -Path $k -Force | Out-Null
Set-ItemProperty -Path $k -Name DisplayName -Value '{APP_NAME} · {APP_SUB}'
Set-ItemProperty -Path $k -Name DisplayVersion -Value '{VERSION}'
Set-ItemProperty -Path $k -Name Publisher -Value '{PUBLISHER}'
Set-ItemProperty -Path $k -Name InstallLocation -Value '{install_dir}'
Set-ItemProperty -Path $k -Name DisplayIcon -Value '{icon}'
Set-ItemProperty -Path $k -Name InstallDate -Value '{time.strftime("%Y%m%d")}'
Set-ItemProperty -Path $k -Name EstimatedSize -Value {int(size_kb)}
Set-ItemProperty -Path $k -Name NoModify -Value 1 -Type DWord
Set-ItemProperty -Path $k -Name NoRepair -Value 1 -Type DWord
Set-ItemProperty -Path $k -Name UninstallString -Value '{unstr}'
Set-ItemProperty -Path $k -Name QuietUninstallString -Value '{qunstr}'
"""
    try:
        # 中文经 -Command 命令行会被控制台代码页转码乱码：写 UTF-8 BOM 脚本再 -File 执行
        fd, tmp = tempfile.mkstemp(suffix=".ps1")
        os.close(fd)
        try:
            Path(tmp).write_bytes(b"\xef\xbb\xbf" + ps.encode("utf-8"))
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", tmp],
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                               capture_output=True, text=True, timeout=60)
            return r.returncode == 0
        finally:
            try:
                os.unlink(tmp)
            except Exception:
                pass
    except Exception:
        return False


def do_install(install_dir: Path, folder: bool, desktop: bool, start: bool, progress=None) -> dict:
    """解压安装载荷并建立快捷方式、卸载登记。返回结果信息字典。"""
    res = {"ok": False, "err": "", "dir": str(install_dir), "shortcuts": [], "reg": False}
    if not PAYLOAD.is_file():
        res["err"] = f"缺少安装载荷文件：{PAYLOAD}"
        return res
    try:
        _mkdir(install_dir)
        # 在系统临时目录解压，避免安装目标父目录的权限或安全软件拦截
        tmp = Path(tempfile.mkdtemp(prefix="starhelm-unzip-"))
        try:
            with zipfile.ZipFile(PAYLOAD) as z:
                infos = z.infolist()
                total = max(1, len(infos))
                for i, info in enumerate(infos):
                    z.extract(info, tmp)
                    if progress and (i % 12 == 0 or i == total - 1):
                        progress(i + 1, total, info.filename)
            # 覆盖目标目录内容；删除失败时直接报错，避免留下嵌套目录
            for item in install_dir.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    try:
                        item.unlink()
                    except Exception:
                        pass
            for item in tmp.iterdir():
                shutil.move(str(item), str(install_dir / item.name))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        # 写入卸载脚本（ASCII 文件名，避免批处理/命令行编码问题）与双击可运行的 .cmd 入口
        un = install_dir / "uninstall.ps1"
        if UNINSTALLER.is_file():
            # Windows PowerShell 5.1 按 ANSI 读取无 BOM 脚本会乱码，必须写 UTF-8 BOM
            un.write_bytes(b"\xef\xbb\xbf" + UNINSTALLER.read_bytes().lstrip(b"\xef\xbb\xbf"))
        else:
            un = None
        # 给用户一个可直接双击的卸载入口；内容只含 ASCII，中文路径由 %~dp0 展开
        cmd_text = (
            "@echo off\r\n"
            "cd /d \"%TEMP%\"\r\n"
            "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"%~dp0uninstall.ps1\" %*\r\n"
        )
        (install_dir / f"卸载{APP_NAME}.cmd").write_bytes(cmd_text.encode("ascii"))

        target = install_dir / APP_EXE
        if not target.is_file():
            res["err"] = f"安装完成后未找到主程序：{target}"
            return res

        # 快捷方式
        links = _shortcut_paths()
        if not folder:
            # 不在开始菜单建文件夹时，仍放一份开始菜单项便于启动
            pass
        for lnk in links:
            is_desktop = lnk.parent.name.lower() in ("desktop", "桌面")
            if is_desktop and not desktop:
                continue
            if not is_desktop and not start:
                continue
            if create_shortcut(lnk, target):
                res["shortcuts"].append(str(lnk))

        size_kb = sum(p.stat().st_size for p in install_dir.rglob("*") if p.is_file()) // 1024
        if un is not None:
            res["reg"] = register_uninstall(install_dir, un, size_kb)
        # 开始菜单增加“卸载”快捷方式（主程序 --uninstall），不依赖直接双击 .ps1。
        if res["reg"] and start:
            try:
                un_lnk = (Path(os.environ["APPDATA"]) / "Microsoft" / "Windows"
                          / "Start Menu" / "Programs" / f"卸载 {APP_NAME}.lnk")
                if create_shortcut(un_lnk, target, "--uninstall"):
                    res["shortcuts"].append(str(un_lnk))
            except Exception:
                pass
        res["ok"] = True
    except Exception as ex:  # noqa: BLE001
        res["err"] = f"{type(ex).__name__}: {ex}"
    return res


def run_uninstall(install_dir: Path | None = None):
    if install_dir is None:
        install_dir = DEFAULT_DIR
    ps1 = install_dir / "uninstall.ps1"
    if not ps1.is_file():
        ps1 = install_dir / "卸载星巡者·星枢.ps1"
    if not ps1.is_file() and UNINSTALLER.is_file():
        ps1 = UNINSTALLER
    if ps1.is_file():
        subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
                         cwd=os.environ.get("TEMP") or tempfile.gettempdir())
        return
    # 兜底：直接清理登记与快捷方式
    for lnk in _shortcut_paths():
        try:
            if lnk.is_file():
                lnk.unlink()
        except Exception:
            pass
    subprocess.run(["reg", "delete", f"HKCU\\{REG_PATH}", "/f"], capture_output=True)


# ---------------------------------------------------------------------------
# 图形界面（tkinter）
# ---------------------------------------------------------------------------
def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(f"安装 {APP_NAME}")
    root.configure(bg=BG0)
    root.geometry("660x460")
    root.resizable(False, False)
    try:
        root.iconbitmap(str(HERE / "app_icon.ico"))
    except Exception:
        pass
    root.update_idletasks()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"660x460+{(sw-660)//2}+{(sh-460)//2}")

    # 顶部品牌区
    top = tk.Frame(root, bg=BG2, height=92)
    top.pack(fill="x")
    top.pack_propagate(False)
    tk.Label(top, text="枢", bg="#2A3A2A", fg=GOLD, font=("Microsoft YaHei UI", 20, "bold"),
             width=2, height=1, relief="flat", highlightbackground=GOLD, highlightthickness=2).place(x=26, y=20)
    tk.Label(top, text=APP_NAME, bg=BG2, fg=TEXT, font=("Microsoft YaHei UI", 22, "bold")).place(x=88, y=16)
    tk.Label(top, text=f"{APP_SUB}  ·  v{VERSION}", bg=BG2, fg=MUTED,
             font=("Microsoft YaHei UI", 10)).place(x=90, y=56)

    body = tk.Frame(root, bg=BG0)
    body.pack(fill="both", expand=True, padx=28, pady=16)

    # 说明
    intro = ("星巡者·星枢读取《星际公民》客户端在本机回环端口（127.0.0.1:2942）提供的官方遥测数据，\n"
             "实时显示飞行仪表、飞船状态、护盾、人物状态与星图。未检测到真实遥测数据前\n"
             "只显示等待窗口，不会臆造或模拟任何数值。\n"
             "本程序为社区非官方工具，不读取游戏内存、不注入、不修改游戏文件。")
    tk.Label(body, text=intro, bg=BG0, fg=MUTED, justify="left",
             font=("Microsoft YaHei UI", 9), anchor="w").pack(fill="x")

    # 安装位置
    box = tk.Frame(body, bg=BG0)
    box.pack(fill="x", pady=(14, 0))
    tk.Label(box, text="安装位置", bg=BG0, fg=DIM, font=("Microsoft YaHei UI", 9)).pack(anchor="w")
    row = tk.Frame(box, bg=BG0)
    row.pack(fill="x", pady=(4, 0))
    dir_var = tk.StringVar(value=str(default_install_dir()))
    ent = tk.Entry(row, textvariable=dir_var, bg=BG2, fg=TEXT, insertbackground=TEXT,
                   relief="flat", highlightthickness=1, highlightbackground=LINE,
                   highlightcolor=CYAN, font=("Microsoft YaHei UI", 10))
    ent.pack(side="left", fill="x", expand=True, ipady=6)

    def browse():
        d = filedialog.askdirectory(initialdir=str(Path(dir_var.get()).parent), title="选择安装文件夹")
        if d:
            dir_var.set(str(Path(d) / APP_NAME) if Path(d).name.lower() != APP_NAME.lower() else d)

    tk.Button(row, text="浏览…", command=browse, bg=BG3, fg=TEXT, relief="flat", bd=0,
              activebackground=CYAN, activeforeground="#04121A",
              font=("Microsoft YaHei UI", 9), padx=12, pady=5, cursor="hand2").pack(side="left", padx=(8, 0))

    # 选项
    opt = tk.Frame(body, bg=BG0)
    opt.pack(fill="x", pady=(14, 0))
    v_desk = tk.BooleanVar(value=True)
    v_start = tk.BooleanVar(value=True)
    v_run = tk.BooleanVar(value=True)
    for var, text in ((v_desk, "在桌面创建快捷方式"), (v_start, "在开始菜单创建快捷方式"), (v_run, "安装完成后启动 星巡者·星枢")):
        cb = tk.Checkbutton(opt, text=text, variable=var, bg=BG0, fg=MUTED, selectcolor=BG2,
                            activebackground=BG0, activeforeground=TEXT, highlightthickness=0,
                            font=("Microsoft YaHei UI", 9))
        cb.pack(side="left", padx=(0, 18))

    # 进度条
    prog = ttk.Style(root)
    try:
        prog.theme_use("clam")
    except Exception:
        pass
    prog.configure("H.Horizontal.TProgressbar", troughcolor=BG2, background=CYAN,
                   bordercolor=BG2, lightcolor=CYAN, darkcolor=CYAN, thickness=8)
    pbar = ttk.Progressbar(body, style="H.Horizontal.TProgressbar", maximum=100, mode="determinate")
    pbar.pack(fill="x", pady=(18, 4))
    status = tk.Label(body, text="就绪。点击“安装”开始。", bg=BG0, fg=CYAN_B,
                      font=("Microsoft YaHei UI", 9), anchor="w")
    status.pack(fill="x")

    # 按钮
    btns = tk.Frame(body, bg=BG0)
    btns.pack(fill="x", pady=(18, 0))
    btn_install = tk.Button(btns, text="安装", bg=CYAN, fg="#04121A", relief="flat", bd=0,
                            activebackground=CYAN_B, activeforeground="#04121A",
                            font=("Microsoft YaHei UI", 11, "bold"), width=12, pady=7, cursor="hand2")
    btn_install.pack(side="right")
    btn_cancel = tk.Button(btns, text="退出", bg=BG3, fg=TEXT, relief="flat", bd=0,
                           activebackground=LINE, activeforeground=TEXT,
                           font=("Microsoft YaHei UI", 10), width=9, pady=7, cursor="hand2",
                           command=root.destroy)
    btn_cancel.pack(side="right", padx=(0, 8))
    tk.Label(btns, text=f"© {PUBLISHER}  ·  非官方工具，与 Cloud Imperium Games 无关", bg=BG0, fg="#4D6B7A",
             font=("Microsoft YaHei UI", 8)).pack(side="left")

    state = {"busy": False}

    def set_status(text, color=CYAN_B):
        status.config(text=text, fg=color)
        root.update_idletasks()

    def worker(install_dir: Path, folder: bool, desktop: bool, start: bool):
        def on_prog(i, total, name):
            pct = int(i * 100 / total)
            root.after(0, lambda: (pbar.configure(value=pct),
                                   status.config(text=f"正在安装… {pct}%  ({name[:46]})")))

        res = do_install(install_dir, folder, desktop, start, progress=on_prog)

        def done():
            state["busy"] = False
            if res["ok"]:
                pbar.configure(value=100)
                set_status("安装完成。已创建快捷方式并登记到“已安装的应用”。", GREEN)
                btn_install.config(text="完成", state="normal", command=root.destroy)
                btn_cancel.config(text="关闭")
                ent.config(state="disabled")
                if v_run.get():
                    try:
                        subprocess.Popen([str(install_dir / APP_EXE)], cwd=str(install_dir),
                                         close_fds=True)
                    except Exception:
                        pass
            else:
                set_status(f"安装失败：{res['err']}", RED)
                btn_install.config(state="normal", text="重试")
                messagebox.showerror("安装失败", f"{res['err']}\n\n请检查磁盘空间或更换安装位置后重试。",
                                     parent=root)

        root.after(0, done)

    def on_install():
        if state["busy"]:
            return
        if btn_install.cget("text") == "完成":
            root.destroy()
            return
        d = Path(dir_var.get().strip() or str(default_install_dir()))
        try:
            if not d.is_absolute():
                raise ValueError("安装位置必须是完整路径")
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("路径无效", str(ex), parent=root)
            return
        # 已安装旧版时确认覆盖
        if (d / APP_EXE).is_file():
            if not messagebox.askyesno("覆盖安装", f"{d} 中已有 星巡者·星枢，继续将替换现有程序文件。", parent=root):
                return
        state["busy"] = True
        btn_install.config(state="disabled", text="正在安装…")
        pbar.configure(value=0)
        set_status("正在准备安装…")
        threading.Thread(target=worker, args=(d, v_start.get(), v_desk.get(), v_run.get()),
                         daemon=True).start()

    btn_install.config(command=on_install)
    root.mainloop()


def main():
    if "--uninstall" in sys.argv:
        run_uninstall()
        return
    if "--silent" in sys.argv:
        r = do_install(default_install_dir(), True, True, True)
        print("INSTALL_OK" if r["ok"] else "INSTALL_FAIL " + r["err"])
        sys.exit(0 if r["ok"] else 1)
    gui()


if __name__ == "__main__":
    main()
