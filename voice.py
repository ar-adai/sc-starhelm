# -*- coding: utf-8 -*-
"""语音提示：可切换 Windows SAPI 发音人/语速/音量，也可接自己的本地 TTS 模型命令。

SAPI 用一个常驻 PowerShell(System.Speech) 子进程逐行读 UTF-8 文本朗读；
自定义模型用命令模板（`{text}` 必填，可选 `{out}` 自动播放生成的 wav）。
speak(text,key,cooldown=...) 做按键去抖；全部本机能力，不上传任何数据。
"""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import tempfile
import threading
import time

import i18n

DEBOUNCE = 30.0
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_CFG = {"backend": "sapi", "voice": "", "rate": 1, "volume": 100, "command": ""}
_enabled = True
_q: "queue.Queue" = queue.Queue()
_last: dict = {}
_proc = None
_proc_key = None
_thread = None
_lock = threading.Lock()
_voices_cache = None


def default_config() -> dict:
    return dict(_CFG)


def configure(cfg: dict | None = None, **kw) -> dict:
    """更新语音引擎配置（发音人/语速/音量/后端/自定义命令）。"""
    if isinstance(cfg, dict):
        kw = {**(cfg or {}), **kw}
    for k in ("backend", "voice", "command"):
        if k in kw:
            _CFG[k] = str(kw.get(k) or "")
    for k, lo, hi, default in (("rate", -10, 10, 1), ("volume", 0, 100, 100)):
        if k in kw:
            try:
                _CFG[k] = max(lo, min(hi, int(kw.get(k))))
            except (TypeError, ValueError):
                _CFG[k] = default
    if _CFG["backend"] not in ("sapi", "command"):
        _CFG["backend"] = "sapi"
    return dict(_CFG)


def get_config() -> dict:
    return dict(_CFG)


def set_enabled(on: bool):
    global _enabled
    _enabled = bool(on)


def is_enabled() -> bool:
    return _enabled


def _beep():
    try:
        import winsound
        winsound.Beep(880, 160)
        winsound.Beep(660, 160)
    except Exception:
        pass


def installed_voices(force: bool = False) -> list[str]:
    """读取系统已安装 SAPI 发音人（只读 System.Speech，不联网）。"""
    global _voices_cache
    if _voices_cache is not None and not force:
        return list(_voices_cache)
    script = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "Add-Type -AssemblyName System.Speech;"
        "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices()"
        " | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, timeout=20,
                           creationflags=CREATE_NO_WINDOW)
        txt = (r.stdout or b"").decode("utf-8", errors="replace")
        entries = []
        seen = set()
        for line in txt.splitlines():
            line = line.strip()
            if "|" in line:
                n, culture = line.split("|", 1)
                n, culture = n.strip(), culture.strip()
                if n and n not in seen:
                    seen.add(n)
                    entries.append((n, culture))
        # 优先当前界面语言（zh → zh-*，en → en-*）的发音人；没有匹配时保留系统顺序。
        lang = i18n.get_language()
        pref = [n for n, c in entries if c.lower().startswith(lang)]
        if not pref and lang == "zh":
            pref = [n for n, _ in entries
                    if any(x in n for x in ("Huihui", "Kangkang", "Yaoyao"))]
        rest = [n for n, _ in entries if n not in pref]
        _voices_cache = pref + rest
    except Exception:
        _voices_cache = []
    return list(_voices_cache)


def _ps_script() -> str:
    voice = str(_CFG.get("voice") or "").replace("'", "''")
    rate = int(_CFG.get("rate", 1))
    volume = int(_CFG.get("volume", 100))
    return r'''
[Console]::InputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Rate = __RATE__
$s.Volume = __VOLUME__
$want = '__VOICE__'
if($want){ try { $s.SelectVoice($want) } catch {} }
if(-not $want -or $s.Voice.Name -ne $want){
    try { foreach($v in $s.GetInstalledVoices()){ if($v.VoiceInfo.Culture.Name -like '__LANG__*'){ $s.SelectVoice($v.VoiceInfo.Name); break } } } catch {}
}
while(($line=[Console]::In.ReadLine()) -ne $null){ $t=$line.Trim(); if($t){ try{$s.Speak($t)}catch{} } }
'''.replace("__RATE__", str(rate)).replace("__VOLUME__", str(volume)) \
    .replace("__VOICE__", voice).replace("__LANG__", i18n.get_language())


def _stop_proc():
    global _proc, _proc_key
    p = _proc
    _proc, _proc_key = None, None
    if p is not None:
        try:
            p.stdin.close()
        except Exception:
            pass
        try:
            p.terminate()
        except Exception:
            pass


def _speak_sapi(text: str):
    global _proc, _proc_key
    key = (_CFG.get("voice"), int(_CFG.get("rate", 1)), int(_CFG.get("volume", 100)))
    if _proc is None or _proc.poll() is not None or _proc_key != key:
        _stop_proc()
        try:
            _proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", _ps_script()],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
            _proc_key = key
        except Exception:
            _proc = None
            _beep()
            return
    try:
        _proc.stdin.write((text + "\n").encode("utf-8"))
        _proc.stdin.flush()
    except Exception:
        _stop_proc()
        _beep()


def _speak_command(text: str, out_path: str | None = None):
    """调用用户自己的本地语音模型命令；{text} 必填，可选 {out} 写出 wav。"""
    tpl = str(_CFG.get("command") or "").strip()
    if not tpl:
        _beep()
        return
    has_out = "{out}" in tpl
    try:
        t = text.replace('"', '\\"')
        cmd = tpl.replace("{text}", t).replace("{voice}", str(_CFG.get("voice") or "")) \
                 .replace("{rate}", str(_CFG.get("rate", 1)))
        if has_out:
            cmd = cmd.replace("{out}", out_path or "")
        if "{text}" not in tpl:
            cmd = cmd + ' "' + t + '"'
        r = subprocess.run(cmd, shell=True, timeout=60, creationflags=CREATE_NO_WINDOW)
        if has_out and out_path and os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            try:
                import winsound
                winsound.PlaySound(out_path, winsound.SND_FILENAME | winsound.SND_SYNC)
            except Exception:
                _beep()
        elif r.returncode != 0:
            _beep()
    except Exception:
        _beep()
    finally:
        if has_out and out_path:
            try:
                os.remove(out_path)
            except OSError:
                pass


def _worker():
    while True:
        item = _q.get()
        if item is None:
            break
        try:
            text, backend = item
            if backend == "command":
                tpl = str(_CFG.get("command") or "")
                out = os.path.join(tempfile.gettempdir(), f"starhelm_voice_{os.getpid()}.wav") \
                    if "{out}" in tpl else None
                _speak_command(text, out)
            else:
                _speak_sapi(text)
        except Exception:
            _beep()


def _ensure():
    global _thread
    if _thread is None or not _thread.is_alive():
        _thread = threading.Thread(target=_worker, daemon=True, name="starhelm-voice")
        _thread.start()


def speak(text: str, key: str | None = None, force: bool = False, cooldown: float | None = None):
    """播报文本；同 key 默认 30 秒内不重复（可传 cooldown 指定）。force=True 试听。"""
    if not text:
        return
    if not force and not _enabled:
        return
    now = time.time()
    cd = DEBOUNCE if cooldown is None else max(0.0, float(cooldown))
    if key and cd > 0 and not force:
        with _lock:
            if now - _last.get(key, 0.0) < cd:
                return
            _last[key] = now
    _ensure()
    _q.put((str(text), _CFG.get("backend", "sapi")))


def reset_debounce():
    with _lock:
        _last.clear()


def reset_voice_choice():
    """让下一句重新按当前界面语言选择 SAPI 自动发音人（不打断正在播的句子）。"""
    global _proc_key
    _proc_key = None


def test(text: str | None = None):
    msg = text or i18n.tr("语音提示测试。星寻者·星枢，实时遥测驾驶舱。")
    speak(msg, "__test__", force=True)


def shutdown():
    try:
        _q.put(None)
    except Exception:
        pass
    _stop_proc()
