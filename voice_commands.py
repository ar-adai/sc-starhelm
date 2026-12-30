# -*- coding: utf-8 -*-
"""Offline voice-command catalogue, custom aliases and local SAPI recognition.

Recognition is performed by Windows System.Speech (the same local engine
family used by XingQiao's optional Windows backend).  No audio is recorded or
sent anywhere.  A recognised phrase is only a *request*: the caller still has
to resolve it against the live official action whitelist and the current
telemetry state before TriggerGameAction is invoked.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import unicodedata
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, Signal

import i18n
import ship_actions

DEFAULT_WAKE = "星巡者"
DEFAULT_MODE = "off"
DEFAULT_TRIGGER = "wake"
DEFAULT_THRESHOLD = 82
MODES = ("off", "drill", "live")
TRIGGERS = ("wake", "continuous")
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


@dataclass(frozen=True)
class Command:
    key: str
    label: str
    group: str
    op: str
    phrases: tuple[str, ...]
    target: Any = ship_actions.UNSET
    kind: str = "action"


def _c(key, label, group, op, phrases, target=ship_actions.UNSET, kind="action"):
    return Command(key, label, group, op, tuple(phrases), target, kind)


COMMANDS: tuple[Command, ...] = (
    # ---- doors / ATC ----
    _c("open_doors", "打开舱门", "舱门与通讯", "doors_open",
       ("打开舱门", "开舱门", "把舱门打开", "开门", "把门打开"), True),
    _c("close_doors", "关闭舱门", "舱门与通讯", "doors_open",
       ("关闭舱门", "关舱门", "把舱门关上", "关门", "把门关上"), False),
    _c("lock_doors", "锁定舱门", "舱门与通讯", "doors_lock",
       ("锁定舱门", "锁舱门", "锁门", "把门锁上", "上锁"), True),
    _c("unlock_doors", "解锁舱门", "舱门与通讯", "doors_lock",
       ("解锁舱门", "解锁", "开锁", "把门解锁"), False),
    _c("atc", "呼叫空管", "舱门与通讯", "atc",
       ("呼叫空管", "联系空管", "呼叫塔台", "叫塔台", "联系塔台",
        "申请降落", "申请着陆", "请求降落", "我要降落", "申请起飞",
        "请求起飞", "申请出港")),
    _c("target_hail", "呼叫目标", "舱门与通讯", "target_hail",
       ("呼叫目标", "联系目标", "呼叫对方")),
    _c("atc_loading", "申请装卸区", "舱门与通讯", "atc_loading",
       ("申请装卸区", "请求装卸区", "呼叫装卸区")),
    _c("docking_request", "申请对接", "舱门与通讯", "docking_request",
       ("申请对接", "请求对接", "我要对接")),

    # ---- flight / power ----
    _c("gear_down", "放下起落架", "飞行与能源", "gear",
       ("放下起落架", "放下轮子", "放轮子", "放起落架", "放轮"), True),
    _c("gear_up", "收起起落架", "飞行与能源", "gear",
       ("收起起落架", "收起轮子", "收轮子", "收起落架", "收轮"), False),
    _c("master_nav", "切换导航模式", "飞行与能源", "master_nav",
       ("切换导航模式", "导航模式", "切回导航", "进入导航模式")),
    _c("master_scm", "切换战斗模式", "飞行与能源", "master_scm",
       ("切换战斗模式", "战斗模式", "进入战斗模式", "切换战斗", "准备战斗")),
    _c("coupled_on", "开启耦合", "飞行与能源", "coupled",
       ("开启耦合", "打开耦合", "恢复耦合"), True),
    _c("coupled_off", "关闭耦合", "飞行与能源", "coupled",
       ("关闭耦合", "解除耦合", "关掉耦合"), False),
    _c("cruise_on", "开启巡航", "飞行与能源", "cruise",
       ("开启巡航", "打开巡航", "开始巡航", "自动巡航", "开巡航"), True),
    _c("cruise_off", "关闭巡航", "飞行与能源", "cruise",
       ("关闭巡航", "停止巡航", "取消巡航", "关巡航"), False),
    _c("engine_on", "打开引擎供电", "飞行与能源", "power_engines",
       ("打开引擎供电", "开启引擎供电", "打开引擎", "引擎通电", "开引擎"), True),
    _c("engine_off", "关闭引擎供电", "飞行与能源", "power_engines",
       ("关闭引擎供电", "关闭引擎", "引擎断电", "关引擎"), False),
    _c("weapons_on", "打开武器供电", "飞行与能源", "power_weapons",
       ("打开武器供电", "开启武器供电", "打开武器", "武器通电", "开武器", "开武器供电"), True),
    _c("weapons_off", "关闭武器供电", "飞行与能源", "power_weapons",
       ("关闭武器供电", "关闭武器", "武器断电", "关武器", "关武器供电"), False),
    _c("shields_on", "打开护盾供电", "飞行与能源", "power_shields",
       ("打开护盾供电", "开启护盾供电", "打开护盾", "护盾通电", "开护盾", "开护盾供电"), True),
    _c("shields_off", "关闭护盾供电", "飞行与能源", "power_shields",
       ("关闭护盾供电", "关闭护盾", "护盾断电", "关护盾", "关护盾供电"), False),
    _c("vtol", "切换 VTOL", "飞行与能源", "vtol",
       ("切换垂直起降", "切换垂直起降模式", "打开垂直起降", "关闭垂直起降")),
    _c("speed_limiter_up", "提高限速", "飞行与能源", "speed_limiter_up",
       ("提高限速", "增加限速", "限速加")),
    _c("speed_limiter_down", "降低限速", "飞行与能源", "speed_limiter_down",
       ("降低限速", "减少限速", "限速减")),

    # ---- lights / tools / scan ----
    _c("lights_on", "打开外部灯光", "灯光与作业", "lights",
       ("打开外部灯光", "打开外灯", "开外灯", "开大灯", "开灯", "打开灯", "把灯打开"), True),
    _c("lights_off", "关闭外部灯光", "灯光与作业", "lights",
       ("关闭外部灯光", "关闭外灯", "关外灯", "关大灯", "关灯", "关掉灯", "把灯关掉"), False),
    _c("ping", "主动扫描", "灯光与作业", "ping",
       ("发射扫描脉冲", "主动扫描", "扫描周围", "发个脉冲", "扫一下")),
    _c("scan_target", "扫描目标", "灯光与作业", "scan_target",
       ("扫描目标", "扫一下目标", "扫目标")),
    _c("scan_focus_up", "扫描焦距加", "灯光与作业", "scan_focus_up",
       ("扫描焦距加", "焦距增加", "拉近扫描")),
    _c("scan_focus_down", "扫描焦距减", "灯光与作业", "scan_focus_down",
       ("扫描焦距减", "焦距减少", "拉远扫描")),
    _c("gimbal", "切换武器万向节", "灯光与作业", "gimbal",
       ("切换武器万向节", "切换万向节", "锁定万向节", "解锁万向节")),

    # ---- character tools ----
    _c("starmap", "切换星图", "角色工具", "starmap",
       ("打开星图", "切换星图", "看星图", "打开地图", "切换地图")),
    _c("mobiglas", "打开 MobiGlas", "角色工具", "mobiglas",
       ("打开腕机", "打开 mobiglas", "切换腕机")),
    _c("flashlight", "切换手电筒", "角色工具", "flashlight",
       ("打开手电筒", "打开手电", "开手电", "关闭手电筒", "关闭手电", "关手电")),
    _c("helmet", "切换头盔", "角色工具", "helmet",
       ("切换头盔", "换头盔", "戴上头盔", "摘掉头盔")),

    # ---- spoken reports ----
    _c("report_ship", "汇报舰况", "语音查询", "", (), kind="report"),
    _c("report_fuel", "汇报燃料", "语音查询", "", (), kind="report"),
    _c("report_shield", "汇报护盾", "语音查询", "", (), kind="report"),
    _c("report_flight", "汇报飞行状态", "语音查询", "", (), kind="report"),
    _c("report_cm", "汇报反制措施", "语音查询", "", (), kind="report"),
    _c("report_gear", "汇报起落架", "语音查询", "", (), kind="report"),
)

REPORT_PHRASES = {
    "report_ship": ("汇报舰况", "飞船怎么样", "船怎么样了", "报一下船况", "看看船况"),
    "report_fuel": ("汇报燃料", "还剩多少油", "还有多少油", "油量多少", "看看油量"),
    "report_shield": ("汇报护盾", "盾还剩多少", "还有多少盾", "护盾怎么样"),
    "report_flight": ("汇报飞行状态", "飞多快了", "现在多高", "报一下速度", "飞行状态"),
    "report_cm": ("汇报反制措施", "还有多少诱饵", "反制还剩多少", "汇报干扰弹"),
    "report_gear": ("汇报起落架", "轮子放下了吗", "起落架收了吗"),
}
COMMANDS = tuple(
    Command(c.key, c.label, c.group, c.op,
            REPORT_PHRASES.get(c.key, c.phrases), c.target, c.kind)
    for c in COMMANDS
)
COMMAND_BY_KEY = {c.key: c for c in COMMANDS}


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).strip().lower()
    return re.sub(r"[\s，。！？、,.!?；;：:\"'“”‘’（）()\[\]【】]+", "", text)


def builtin_lookup() -> dict[str, str]:
    out: dict[str, str] = {}
    for cmd in COMMANDS:
        for phrase in cmd.phrases:
            key = normalize_text(phrase)
            if key and key not in out:
                out[key] = cmd.key
    return out


def command_labels() -> list[tuple[str, str, str]]:
    """(group, label, sample command) for the voice settings page."""
    out = []
    for cmd in COMMANDS:
        sample = cmd.phrases[0] if cmd.phrases else cmd.label
        out.append((cmd.group, cmd.label, sample))
    return out


def parse_aliases(text: str) -> tuple[dict[str, tuple[str, ...]], list[str]]:
    """Parse ``指令名称=说法1,说法2`` lines.

    Returns (aliases_by_command_key, errors).  Custom phrases are matched
    exactly after punctuation/whitespace normalisation, never as fuzzy
    substrings, so incidental speech cannot trigger a ship action.
    """
    aliases: dict[str, list[str]] = {}
    errors: list[str] = []
    seen: dict[str, str] = {}
    lookup = builtin_lookup()
    label_to_key = {normalize_text(c.label): c.key for c in COMMANDS}
    label_to_key.update({c.key: c.key for c in COMMANDS})
    for lineno, raw in enumerate(str(text or "").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"[=＝:：]", line, maxsplit=1)
        if len(parts) != 2:
            errors.append(i18n.pick(f"第 {lineno} 行缺少 = 或冒号", f"Line {lineno} lacks = or colon"))
            continue
        target = normalize_text(parts[0])
        key = label_to_key.get(target)
        if key is None:
            errors.append(i18n.pick(f"第 {lineno} 行未知指令：{parts[0].strip()}",
                                    f"Line {lineno}: unknown command {parts[0].strip()}"))
            continue
        if COMMAND_BY_KEY[key].kind not in ("action", "report"):
            continue
        for phrase in re.split(r"[\s，,、/]+", parts[1]):
            norm = normalize_text(phrase)
            if not norm:
                continue
            if not (2 <= len(norm) <= 16):
                errors.append(i18n.pick(f"第 {lineno} 行说法需为 2–16 个字：{phrase}",
                                        f"Line {lineno}: phrase must be 2–16 characters: {phrase}"))
                continue
            if not re.fullmatch(r"[\u4e00-\u9fffA-Za-z0-9]+", norm):
                errors.append(i18n.pick(f"第 {lineno} 行包含不支持的符号：{phrase}",
                                        f"Line {lineno}: unsupported symbol in {phrase}"))
                continue
            owner = seen.get(norm) or lookup.get(norm)
            if owner and owner != key:
                errors.append(i18n.pick(f"第 {lineno} 行“{phrase}”已属于其他指令",
                                        f"Line {lineno}: '{phrase}' already belongs to another command"))
                continue
            seen[norm] = key
            bucket = aliases.setdefault(key, [])
            if norm not in bucket:
                bucket.append(norm)
    return {k: tuple(v) for k, v in aliases.items()}, errors


def lookup_for_aliases(aliases: dict[str, tuple[str, ...]] | None) -> dict[str, str]:
    out = builtin_lookup()
    for key, phrases in (aliases or {}).items():
        for phrase in phrases:
            out[normalize_text(phrase)] = key
    return out


def grammar_phrases(lookup: dict[str, str], trigger: str, wake: str) -> list[str]:
    wake_n = normalize_text(wake)
    phrases = []
    for phrase in lookup:
        if not phrase:
            continue
        phrases.append((wake_n + phrase) if trigger == "wake" else phrase)
    return list(dict.fromkeys(phrases))


def match_heard(heard: str, lookup: dict[str, str], trigger: str, wake: str) -> str | None:
    text = normalize_text(heard)
    if trigger == "wake":
        wake_n = normalize_text(wake)
        if not wake_n or not text.startswith(wake_n):
            return None
        text = text[len(wake_n):]
    return lookup.get(text)


def check_config(cfg: dict | None) -> tuple[dict, list[str]]:
    cfg = cfg if isinstance(cfg, dict) else {}
    mode = str(cfg.get("cmd_mode") or DEFAULT_MODE)
    trigger = str(cfg.get("cmd_trigger") or DEFAULT_TRIGGER)
    wake = str(cfg.get("cmd_wake") or DEFAULT_WAKE).strip()
    errors: list[str] = []
    if mode not in MODES:
        mode, errors = DEFAULT_MODE, errors + [i18n.pick("语音指令模式无效", "Invalid command mode")]
    if trigger not in TRIGGERS:
        trigger, errors = DEFAULT_TRIGGER, errors + [i18n.pick("识别触发方式无效", "Invalid trigger")]
    if not re.fullmatch(r"[\u4e00-\u9fff]{2,8}", wake):
        wake, errors = DEFAULT_WAKE, errors + [i18n.pick("唤醒词需为 2–8 个汉字", "Wake word must be 2–8 Chinese characters")]
    try:
        threshold = max(55, min(98, int(cfg.get("cmd_threshold", DEFAULT_THRESHOLD))))
    except (TypeError, ValueError):
        threshold, errors = DEFAULT_THRESHOLD, errors + [i18n.pick("置信度门槛无效", "Invalid confidence threshold")]
    text = str(cfg.get("cmd_aliases") or "")
    aliases, alias_errors = parse_aliases(text)
    errors.extend(alias_errors)
    return {
        "cmd_mode": mode, "cmd_trigger": trigger, "cmd_wake": wake,
        "cmd_threshold": threshold, "cmd_aliases": text, "aliases": aliases,
    }, errors


def report(key: str, frame: dict | None) -> str:
    d = frame or {}
    v = d.get("vehicle") or {}
    if not v:
        return i18n.pick("未登舰", "Not in a vehicle")
    ins = ((v.get("flight") or {}).get("instruments") or {})
    sh = (v.get("shields") or {}).get("level")

    def pct(x):
        return i18n.pick("未知", "unknown") if x is None else f"{float(x):.0f}%"

    def num(x, unit=""):
        return i18n.pick("未知", "unknown") if x is None else f"{float(x):.1f}{unit}"

    if key == "report_fuel":
        return i18n.pick(f"氢燃料 {pct(ins.get('hydrogen_fuel'))}，量子燃料 {pct(ins.get('quantum_fuel'))}",
                         f"Hydrogen {pct(ins.get('hydrogen_fuel'))}, quantum {pct(ins.get('quantum_fuel'))}")
    if key == "report_shield":
        return i18n.pick(f"护盾 {pct(sh)}", f"Shield {pct(sh)}")
    if key == "report_flight":
        return i18n.pick(
            f"速度 {num(ins.get('speed'), ' 米每秒')}，雷达高度 {num(ins.get('radar_altitude'), ' 米')}，"
            f"航向 {num(ins.get('heading'), ' 度')}",
            f"Speed {num(ins.get('speed'), ' m/s')}, radar altitude {num(ins.get('radar_altitude'), ' m')}, "
            f"heading {num(ins.get('heading'), ' degrees')}")
    if key == "report_cm":
        cms = (d.get("weapons") or {}).get("countermeasures") or []
        amounts = {c.get("type"): c.get("amount") for c in cms}
        return i18n.pick(f"诱饵弹 {amounts.get('诱饵弹', '未知')}，噪声场 {amounts.get('噪声场', '未知')}",
                         f"Decoys {amounts.get('诱饵弹', 'unknown')}, noise {amounts.get('噪声场', 'unknown')}")
    if key == "report_gear":
        gear = ((v.get("flight") or {}).get("state") or {}).get("gear") or i18n.pick("未知", "unknown")
        return i18n.pick(f"起落架{gear}", f"Landing gear: {gear}")
    return i18n.pick(
        f"船体 {pct(v.get('health'))}，护盾 {pct(sh)}，氢燃料 {pct(ins.get('hydrogen_fuel'))}，"
        f"量子燃料 {pct(ins.get('quantum_fuel'))}",
        f"Hull {pct(v.get('health'))}, shield {pct(sh)}, hydrogen {pct(ins.get('hydrogen_fuel'))}, "
        f"quantum {pct(ins.get('quantum_fuel'))}")


# ---------------------------------------------------------------------------
# Windows local recognition subprocess
# ---------------------------------------------------------------------------
_PS_SCRIPT = r"""
$ErrorActionPreference='Stop'
$utf=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=$utf
$reader=[IO.StreamReader]::new([Console]::OpenStandardInput(),$utf)
function Emit($o){ [Console]::WriteLine((ConvertTo-Json -InputObject $o -Compress -Depth 3)) }
try {
  Add-Type -AssemblyName System.Speech
  $cfg=ConvertFrom-Json $reader.ReadLine()
  $rec=[System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
       Where-Object {$_.Culture.Name -eq 'zh-CN'} | Select-Object -First 1
  if(!$rec){Emit @{error='missing_zh_CN_recognizer'};exit 2}
  $engine=[System.Speech.Recognition.SpeechRecognitionEngine]::new($rec)
  $grammar=[System.Speech.Recognition.GrammarBuilder]::new()
  $grammar.Culture=$rec.Culture
  $choices=[System.Speech.Recognition.Choices]::new([string[]]$cfg.words)
  $grammar.Append($choices)
  $engine.LoadGrammar([System.Speech.Recognition.Grammar]::new($grammar))
  $engine.EndSilenceTimeout=[TimeSpan]::FromMilliseconds(230)
  $engine.EndSilenceTimeoutAmbiguous=[TimeSpan]::FromMilliseconds(420)
  $engine.BabbleTimeout=[TimeSpan]::FromSeconds(3)
  $engine.SetInputToDefaultAudioDevice()
  Emit @{ready=$true;engine='windows-sapi';culture=$rec.Culture.Name}
  while($true){
    $r=$engine.Recognize([TimeSpan]::FromMilliseconds(300))
    if($r -and $r.Text){Emit @{heard=$r.Text;score=$r.Confidence}}
  }
} catch {
  Emit @{error='engine_error';detail=$_.Exception.GetType().Name;line=$_.InvocationInfo.ScriptLineNumber}
} finally {
  if($engine){$engine.Dispose()}
}
"""


class VoiceRecognizer(QObject):
    """Runs the local recognizer and emits recognised phrases with confidence."""

    phrase = Signal(str, float)
    status = Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._proc = None
        self._thread = None
        self._stop = None
        self._generation = 0
        self._lock = threading.Lock()

    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self, words: list[str]):
        self.stop()
        if not words:
            return
        if sys.platform != "win32":
            self.status.emit(i18n.pick("离线语音识别目前仅支持 Windows 系统语音。",
                                       "Offline speech recognition currently uses Windows System.Speech."), False)
            return
        with self._lock:
            self._generation += 1
            generation = self._generation
            stop = threading.Event()
            self._stop = stop
        thread = threading.Thread(target=self._run, args=(generation, stop, list(words)),
                                  daemon=True, name="starhelm-voice-recognizer")
        self._thread = thread
        thread.start()

    def stop(self):
        with self._lock:
            self._generation += 1
            stop = self._stop
            proc = self._proc
            self._stop = None
            self._proc = None
        if stop is not None:
            stop.set()
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
            except Exception:
                pass
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        self._thread = None

    def _alive(self, generation: int, stop: threading.Event) -> bool:
        with self._lock:
            return not stop.is_set() and generation == self._generation

    def _run(self, generation: int, stop: threading.Event, words: list[str]):
        proc = None
        try:
            exe = (os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
                   if sys.platform == "win32" else "powershell")
            creation = CREATE_NO_WINDOW if sys.platform == "win32" else 0
            proc = subprocess.Popen(
                [exe, "-NoProfile", "-NonInteractive", "-NoLogo", "-Command", _PS_SCRIPT],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                cwd=os.path.dirname(exe) if os.path.isabs(exe) else None,
                creationflags=creation)
            with self._lock:
                if generation != self._generation:
                    proc.terminate()
                    return
                self._proc = proc
            try:
                proc.stdin.write(json.dumps({"words": words}, ensure_ascii=False) + "\n")
                proc.stdin.flush()
            except Exception:
                self.status.emit(i18n.pick("无法启动离线语音识别子进程。",
                                           "Could not start the offline speech recognizer."), False)
                return
            for line in proc.stdout:
                if not self._alive(generation, stop):
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if msg.get("error"):
                    if msg["error"] == "missing_zh_CN_recognizer":
                        text = i18n.pick(
                            "缺少 Windows 简体中文语音识别组件；请安装中文语音识别语言包后重试。",
                            "Windows Simplified Chinese speech recognition is missing. Install the language pack and retry.")
                    else:
                        text = i18n.pick("语音识别不可用：请检查默认麦克风、录音权限和中文语音包。",
                                         "Speech recognition unavailable: check the default microphone, recording permission and Chinese speech pack.")
                    self.status.emit(text, False)
                    return
                if msg.get("ready"):
                    if self._alive(generation, stop):
                        self.status.emit(i18n.pick(
                            f"离线识别已就绪（{msg.get('culture') or 'zh-CN'}，本机处理）",
                            f"Offline recognition ready ({msg.get('culture') or 'zh-CN'}, local)"), True)
                elif msg.get("heard"):
                    if self._alive(generation, stop):
                        try:
                            score = float(msg.get("score") or 0.0)
                        except (TypeError, ValueError):
                            score = 0.0
                        self.phrase.emit(str(msg["heard"]), score)
            if not stop.is_set() and self._alive(generation, stop):
                self.status.emit(i18n.pick("语音识别进程已退出。",
                                           "The speech recognition process exited."), False)
        except Exception as exc:  # noqa: BLE001
            if self._alive(generation, stop):
                self.status.emit(i18n.pick(f"语音识别启动失败：{type(exc).__name__}",
                                           f"Speech recognizer failed to start: {type(exc).__name__}"), False)
        finally:
            if proc is not None:
                try:
                    if proc.poll() is None:
                        proc.terminate()
                    proc.wait(timeout=1.0)
                except Exception:
                    pass
            with self._lock:
                if self._proc is proc:
                    self._proc = None
