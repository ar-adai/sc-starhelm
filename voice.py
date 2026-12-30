# -*- coding: utf-8 -*-
"""语音提示：可切换 Windows SAPI 发音人/语速/音调/音量，也可接自己的本地 TTS 模型命令。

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

_CFG = {"backend": "sapi", "voice": "", "rate": 1, "pitch": 0, "volume": 100, "command": ""}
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
    for k, lo, hi, default in (("rate", -10, 10, 1), ("pitch", -10, 10, 0),
                               ("volume", 0, 100, 100)):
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
    pitch = max(-10, min(10, int(_CFG.get("pitch", 0)))) * 10  # semitone step -> percent
    return r'''
[Console]::InputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Rate = __RATE__
$s.Volume = __VOLUME__
$pitch = __PITCH__
$want = '__VOICE__'
if($want){ try { $s.SelectVoice($want) } catch {} }
if(-not $want -or $s.Voice.Name -ne $want){
    try { foreach($v in $s.GetInstalledVoices()){ if($v.VoiceInfo.Culture.Name -like '__LANG__*'){ $s.SelectVoice($v.VoiceInfo.Name); break } } } catch {}
}
while(($line=[Console]::In.ReadLine()) -ne $null){
  $t=$line.Trim()
  if($t){
    try {
      if($pitch -ne 0){
        $esc=$t.Replace('&','&amp;').Replace('<','&lt;').Replace('>','&gt;')
        $sign=if($pitch -gt 0){'+'}else{''}
        $ssml='<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="__LANG__"><prosody pitch="'+$sign+$pitch+'%">'+$esc+'</prosody></speak>'
        $s.SpeakSsml($ssml)
      } else { $s.Speak($t) }
    } catch { try{$s.Speak($t)}catch{} }
  }
}
'''.replace("__RATE__", str(rate)).replace("__VOLUME__", str(volume)).replace("__PITCH__", str(pitch)) \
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
    key = (_CFG.get("voice"), int(_CFG.get("rate", 1)), int(_CFG.get("pitch", 0)),
           int(_CFG.get("volume", 100)))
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
                 .replace("{rate}", str(_CFG.get("rate", 1))) \
                 .replace("{pitch}", str(_CFG.get("pitch", 0))) \
                 .replace("{volume}", str(_CFG.get("volume", 100)))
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


def probe_command(template: str | None = None, text: str | None = None,
                  timeout: float = 20.0) -> tuple[bool, str]:
    """Run a custom TTS command once and report whether it really worked.

    If the template uses {out}, success requires a non-empty generated output
    file.  Otherwise success means the command exited with code 0.  The probe
    does not play the audio; the caller can then use the normal preview button.
    """
    tpl = str(template if template is not None else _CFG.get("command") or "").strip()
    if not tpl:
        return False, i18n.pick("自定义命令模板为空，请先填写。", "The custom command template is empty.")
    message = str(text or i18n.pick("这是星寻者·星枢的语音测试。",
                                    "This is a StarHelm voice test."))
    has_out = "{out}" in tpl
    out_path = os.path.join(tempfile.gettempdir(), f"starhelm_probe_{os.getpid()}.wav") if has_out else ""
    if out_path:
        try:
            if os.path.exists(out_path):
                os.remove(out_path)
        except OSError:
            pass
    try:
        t = message.replace('"', '\\"')
        cmd = tpl.replace("{text}", t).replace("{voice}", str(_CFG.get("voice") or "")) \
                 .replace("{rate}", str(_CFG.get("rate", 1))) \
                 .replace("{pitch}", str(_CFG.get("pitch", 0))) \
                 .replace("{volume}", str(_CFG.get("volume", 100)))
        if "{text}" not in tpl:
            cmd = cmd + ' "' + t + '"'
        if has_out:
            cmd = cmd.replace("{out}", out_path)
        try:
            r = subprocess.run(cmd, shell=True, timeout=max(3.0, float(timeout)),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               creationflags=CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired:
            return False, i18n.pick(
                f"测试超时（超过 {int(timeout)} 秒）；请检查命令是否会挂起或等待窗口输入。",
                f"Probe timed out after {int(timeout)} seconds; check whether the command waits for input.")
        except Exception as ex:  # noqa: BLE001
            return False, i18n.pick(f"命令启动失败：{type(ex).__name__}: {ex}",
                                    f"Could not start command: {type(ex).__name__}: {ex}")
        if has_out:
            try:
                size = os.path.getsize(out_path) if os.path.isfile(out_path) else 0
            except OSError:
                size = 0
            if size > 0:
                return True, i18n.pick(
                    f"命令执行成功并生成 {size // 1024 or 1} KB 音频；现在可点「试听当前音色」听效果。",
                    f"Command succeeded and produced {size // 1024 or 1} KB of audio; use Preview current voice to hear it.")
            err = (r.stderr or b"").decode("utf-8", errors="replace")[-160:].strip()
            return False, i18n.pick(
                f"命令已结束（退出码 {r.returncode}），但没有在 {{out}} 路径生成音频。"
                + (f" 错误：{err}" if err else ""),
                f"Command exited ({r.returncode}) but produced no audio at {{out}}."
                + (f" Error: {err}" if err else ""))
        if r.returncode == 0:
            return True, i18n.pick(
                "命令正常返回（退出码 0）。若命令自己负责播放，现在可点「试听当前音色」。",
                "Command returned 0. If it plays audio itself, use Preview current voice to hear it.")
        err = (r.stderr or b"").decode("utf-8", errors="replace")[-160:].strip()
        return False, i18n.pick(
            f"命令失败（退出码 {r.returncode}）。" + (f" 错误：{err}" if err else " 请检查程序路径和参数。"),
            f"Command failed (exit {r.returncode})." + (f" Error: {err}" if err else " Check the path and arguments."))
    finally:
        if out_path:
            try:
                os.remove(out_path)
            except OSError:
                pass


def shutdown():
    try:
        _q.put(None)
    except Exception:
        pass
    _stop_proc()
