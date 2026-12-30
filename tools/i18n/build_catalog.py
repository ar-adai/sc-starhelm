# -*- coding: utf-8 -*-
"""Build assets/i18n/en.json from UI string literals.

Uses the public Google Translate web endpoint only at build time to get a base
English translation, then applies project terminology overrides. Runtime is
fully offline; the generated JSON is committed/shipped.
"""
from __future__ import annotations

import ast
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = ["app.py", "theme.py", "widgets.py", "pages.py", "pages2.py", "scan_page.py",
         "starmap_view.py", "voice_page.py", "voice.py", "mining_assist.py", "scan_reader.py",
         "alert_engine.py", "localization.py", "ore_blueprints.py", "core.py", "log.py"]
CJK = re.compile(r"[\u4e00-\u9fff]")


def _docstring_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) \
                    and isinstance(node.body[0].value.value, str):
                ids.add(id(node.body[0].value))
    return ids


def collect():
    exact = {}
    templates = {}
    for fn in FILES:
        tree = ast.parse((ROOT / fn).read_text(encoding="utf-8"), filename=fn)
        docs = _docstring_ids(tree)

        class V(ast.NodeVisitor):
            def visit_Constant(self, node):
                if id(node) in docs:
                    return
                v = node.value
                if isinstance(v, str) and CJK.search(v) and len(v) <= 900:
                    exact.setdefault(v, set()).add(fn)

            def visit_JoinedStr(self, node):
                parts = []
                idx = 0
                for x in node.values:
                    if isinstance(x, ast.Constant) and isinstance(x.value, str):
                        parts.append(x.value)
                    elif isinstance(x, ast.FormattedValue):
                        parts.append("{" + str(idx) + "}")
                        idx += 1
                        self.visit(x.value)
                        if x.format_spec is not None:
                            self.visit(x.format_spec)
                tpl = "".join(parts)
                if idx > 0 and CJK.search(tpl) and len(tpl) <= 900:
                    templates.setdefault(tpl, set()).add(fn)

        V().visit(tree)
    return exact, templates


def _request(text):
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=zh-CN&tl=en&dt=t&q="
           + urllib.parse.quote(text))
    req = urllib.request.Request(url, headers={"User-Agent": "StarHelm-i18n-builder/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.load(r)
            return "".join(x[0] for x in d[0]) if d and d[0] else ""
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return ""


def translate_many(items, batch=24):
    out = {}
    items = list(items)
    for start in range(0, len(items), batch):
        chunk = items[start:start + batch]
        delim = "\n@@@\n"
        txt = _request(delim.join(chunk))
        parts = re.split(r"\n?@@@\n?", txt) if txt else []
        parts = [p.strip() for p in parts]
        ok = len(parts) == len(chunk) and all(parts)
        if not ok:
            parts = [_request(s).strip() for s in chunk]
        for src, dst in zip(chunk, parts):
            if dst and CJK.search(dst):
                # unresolved placeholder / engine refusal; keep source as fallback
                dst = dst
            out[src] = dst or src
        print(f"translated {min(start + batch, len(items))}/{len(items)}", flush=True)
        time.sleep(0.2)
    return out


OVERRIDES = {
    "星巡者·星枢": "StarHelm",
    "实时遥测驾驶舱": "Telemetry Cockpit",
    "星巡者·星枢 · 实时遥测驾驶舱": "StarHelm · Live Telemetry Cockpit",
    "星巡者·星枢 · 等待遥测数据": "StarHelm · Waiting for Telemetry",
    "系统": "Systems",
    "飞船": "Ship",
    "人物": "Character",
    "星图": "Star Map",
    "扫描": "Scan",
    "表情": "Emotes",
    "语音": "Voice",
    "设置": "Settings",
    "深青": "Deep Teal",
    "玄夜": "Midnight",
    "琥珀": "Amber",
    "极光": "Aurora",
    "遥测已连接": "Telemetry connected",
    "等待遥测服务": "Waiting for telemetry",
    "未连接": "Disconnected",
    "已连接": "Connected",
    "关闭": "Off",
    "待机": "Standby",
    "校准中": "Calibrating",
    "跃迁中": "Jumping",
    "冷却中": "Cooldown",
    "未指定": "Unspecified",
    "未知": "Unknown",
    "战斗 SCM": "Combat SCM",
    "导航 NAV": "Navigation NAV",
    "隐身 STEALTH": "Stealth STEALTH",
    "简体中文": "Simplified Chinese",
    "英语": "English",
    "刷新": "Refresh",
    "保存并重连": "Save and Reconnect",
    "恢复默认": "Reset Defaults",
    "打开日志目录": "Open Log Folder",
    "导出诊断包": "Export Diagnostics",
    "界面主题": "Interface Theme",
    "自定义强调色": "Custom Accent Color",
    "外观与主题": "Appearance & Theme",
    "遥测连接设置": "Telemetry Connection",
    "遥测服务地址": "Telemetry address",
    "端口": "Port",
    "遥测口令": "Telemetry passphrase",
    "应用": "Apply",
    "取消": "Cancel",
    "确定": "OK",
    "刷新发音人": "Refresh voices",
    "试听": "Test",
    "启用语音提示": "Enable voice prompts",
    "界面语言": "Interface Language",
    "显示语言": "Display Language",
    "语言已切换并保存": "Language switched and saved",
    "切换后立即生效并保存，无需重启。英文界面由程序内置的离线翻译提供，"
    "不会联网；部分游戏专有名词、玩家名或社区数据名可能仍保留中文。":
        "Switches immediately and is saved; no restart is needed. English text comes from an "
        "offline translation built into the app and never uses the network. Some in-game "
        "proper nouns, player names and community data names may remain in Chinese.",
    "自动（优先当前界面语言的发音人）": "Auto (prefer a voice matching the UI language)",
    "语音提示测试。星巡者·星枢，实时遥测驾驶舱。":
        "Voice prompt test. StarHelm, live telemetry cockpit.",
    "ZIP 压缩包 (*.zip)": "ZIP archive (*.zip)",
    # 常用界面术语与告警文案（游戏术语按 Star Citizen 英文习惯）
    "语音提示": "Voice Prompts",
    "发声引擎": "Speech Engine",
    "提示文字自定义": "Custom Prompt Text",
    "告警事件": "Alert Events",
    "语音后端": "Speech Backend",
    "系统发音人": "System Voice",
    "自定义命令模板": "Custom Command Template",
    "试听当前音色": "Preview Current Voice",
    "保存并应用语音设置": "Save and Apply Voice Settings",
    "恢复默认文字": "Restore Default Text",
    "告警": "Alerts",
    "护盾受击": "Shield hit",
    "护盾不足": "Shield low",
    "护盾塌陷": "Shield collapsed",
    "护盾回复": "Shield regenerating",
    "护盾恢复": "Shield restored",
    "导弹来袭": "Missile incoming",
    "量子跃迁开始": "Quantum jump started",
    "量子跃迁结束": "Quantum jump complete",
    "量子跃迁异常退出": "Quantum jump aborted",
    "氢燃料不足": "Hydrogen fuel low",
    "量子燃料不足": "Quantum fuel low",
    "遥测连续确认低于 20% 后；可用 {pct}":
        "After telemetry confirms below 20% for a sustained period; {pct} available",
    "生命体征危急": "Critical vitals",
    "角色倒地": "Character downed",
    "角色死亡": "Character died",
    "角色重生": "Character respawned",
    "遥测连接断开": "Telemetry connection lost",
    "导弹": "Missile",
    "护盾": "Shield",
    "护盾受击，{face}护盾剩余{face_pct}%": "Shield hit, {face} shield at {face_pct}%",
    "护盾不足，剩余{shield_pct}%": "Shield low, {shield_pct}% remaining",
    "护盾塌陷，等待护盾回复": "Shield collapse, waiting for regeneration",
    "护盾正在回复": "Shield regenerating",
    "护盾已恢复": "Shield restored",
    "量子跃迁开始，目标{destination}": "Quantum jump started, destination {destination}",
    "量子跃迁结束，已抵达{destination}": "Quantum jump complete, arrived at {destination}",
    "量子跃迁异常退出，剩余{distance}": "Quantum jump aborted, {distance} remaining",
    "氢燃料不足，剩余{pct}%": "Hydrogen fuel low, {pct}% remaining",
    "量子燃料不足，剩余{pct}%": "Quantum fuel low, {pct}% remaining",
    "生命体征危急，生命值{health}%": "Critical vitals, health at {health}%",
    "前": "Fore", "后": "Aft", "左": "Left", "右": "Right",
    "全向": "All sides",
    "是": "Yes", "否": "No", "有": "Yes", "无": "None",
    "航速": "Speed", "氢燃料": "Hydrogen", "量子燃料": "Quantum",
    "量子跃迁": "Quantum Jump", "船体": "Hull", "总护盾": "Total Shield",
    "在游戏里开启遥测": "Enable Telemetry in Game",
    "关于": "About", "程序日志": "Application Logs",
    "本地": "Local",
    "非官方社区工具": "Unofficial community tool",
    "等待遥测数据": "Waiting for telemetry",
    # 表情动作名（与游戏 emote_* 动作对应）
    "稍息": "At ease", "立正": "Attention", "唠叨": "Blah", "无聊": "Bored",
    "鞠躬": "Bow", "打嗝": "Burp", "欢呼": "Cheer", "胆小鬼": "Chicken",
    "鼓掌": "Clap", "过来": "Come here", "哭": "Cry", "跳舞": "Dance",
    "反对": "Disagree", "失败": "Failure", "秀肌肉": "Flex", "调情": "Flirt",
    "惊讶": "Gasp", "得意": "Gloat", "打招呼": "Greet", "大笑": "Laugh",
    "发射": "Launch", "指向": "Point", "无礼": "Rude", "敬礼": "Salute",
    "坐下": "Sit", "睡觉": "Sleep", "闻味": "Smell", "嘲讽": "Taunt",
    "威胁": "Threaten", "等待": "Wait", "挥手": "Wave", "吹口哨": "Whistle",
    "生气": "Angry", "同意": "Agree",
    # ---- 面板标题 / 页面标签 ----
    "余量": "Reserves", "武备与干扰": "Weapons and Countermeasures",
    "告警灯": "Annunciators", "位置与司法管辖": "Location and Jurisdiction",
    "舰船识别": "Ship Identification", "系统状态": "System Status",
    "角色表情": "Character Emotes", "动力与系统": "Power and Systems",
    "连接": "Connection", "客户端性能": "Client Performance", "数据流": "Data Flow",
    "官方服务器状态": "Official Server Status", "服务器与网络": "Servers and Networks",
    "游戏会话": "Game Session", "分片": "Shard", "分片名称": "Shard Name",
    "分片区域（由 ID 推断）": "Shard Region (inferred from ID)",
    "人员记录": "Personnel Records", "身体状况": "Physical Condition",
    "服装与环境状况": "Clothing and Environmental Conditions",
    "犯罪统计": "Crime Statistics", "医疗情况": "Medical Condition",
    "辐射暴露": "Radiation Exposure", "可呼吸大气": "Breathable Atmosphere",
    "操作模式": "Operating Mode", "当前状态": "Current Status",
    "机组角色": "Crew Role", "站点": "Site", "司法管辖": "Jurisdiction",
    "扫描结果": "Scan Results", "组成": "Composition", "不稳定性": "Instability",
    "抗性": "Resistance", "已选矿石": "Selected Ore",
    "制造商": "Manufacturer", "需求量": "Required",
    "蓝图名称": "Blueprint Name", "尺寸": "Size", "类别": "Category",
    # ---- 语音页 ----
    "语速": "Rate", "选中后可逐条试听": "Select a line to preview it",
    "启用语音提示（按下方告警规则实时播报）":
        "Enable voice prompts (alerts follow the rules below)",
    "只在真实遥测事件发生时播报：护盾必须受击掉盾才提示，玩家自己关盾或进入量子导致护盾关闭不会误报。":
        "Announces only real telemetry events. Shield alerts require an actual hit; disabling "
        "shields manually or entering quantum travel does not trigger false alarms.",
    "播报文字（花括号内为实时遥测值，可自行改写；保留占位符才会念出数值）":
        "Spoken text (braces hold live telemetry values; keep placeholders to speak the values)",
    # ---- 系统 / 动力 / IFCS / 告警灯术语 ----
    "电力": "Power", "武器": "Weapons", "推进器": "Thruster", "冷却": "Cooling",
    "量子引擎": "Quantum Drive", "雷达": "Radar", "反应堆": "Reactor",
    "主引擎": "Engines", "生命维持": "Life Support", "重力发生器": "Gravity Generator",
    "传感器": "Sensors", "护盾发生器": "Shield Generator", "护盾发射器": "Shield Emitter",
    "动力": "Power", "推进": "Thrust", "量子": "Quantum", "近距": "Prox",
    "受击": "Hit", "加力余量": "Boost Reserves", "加力": "Afterburner",
    # 官方 CountermeasureType：DECOY=诱饵弹，NOISE=噪声场（不要用旧自拟“热焰诱饵/箔条干扰”）。
    "诱饵弹": "Decoy", "噪声场": "Noise", "对抗措施": "Countermeasures",
    "干扰弹": "Countermeasures", "武备与对抗措施": "Weapons and Countermeasures",
    "在线": "Online", "离线": "Offline", "未上报": "Not reported",
    "启用中": "Active", "待命": "Standby", "就绪": "Ready", "未激活": "Inactive",
    "正常": "Normal", "关机": "Off", "开启": "Open", "已关闭": "Closed",
    "未锁": "Unlocked", "已锁": "Locked", "已收起": "Retracted", "展开中": "Deploying",
    "已展开": "Deployed", "收起中": "Retracting", "着陆": "Landed",
    "飞行中": "In flight", "良好": "Good", "受伤": "Injured", "危重": "Critical",
    "低剂量": "Low dose", "注意": "Caution", "超标": "Over limit",
    "驾驶员": "Pilot", "炮手": "Gunner", "机组": "Crew", "步行": "On foot",
    "就座": "Seated", "战斗": "Combat", "飞行": "Flight", "炮塔": "Turret",
    "采矿": "Mining", "打捞": "Salvage", "加油": "Refuel", "量子导航": "Quantum Nav",
    "耦合模式": "Coupled", "ESP 瞄准辅助": "ESP Assist", "重力补偿": "Gravity",
    "巡航控制": "Cruise Control", "限速器": "Speed Limiter", "近距辅助": "Prox. Assist",
    "着陆近距辅助": "Landing Assist", "稳定辅助": "Stability", "IFCS 核心": "IFCS Core",
    "风阻补偿": "Wind Comp", "指令姿态": "Cmd Attitude",
    # IFCS 面板使用的中文短标签（IFCS_SHORT）
    "耦合": "Coupled", "巡航": "Cruise", "限速": "Speed Lim.", "近距辅助": "Prox.",
    "着陆近距": "Landing", "稳定": "Stability", "核心": "Core",
    "风阻": "Wind", "指令姿态": "Attitude",
    "推力输出": "Boost Output", "过载 G": "G-Force", "无推力数据": "No afterburner data",
    "加力输出": "Boost Output", "无加力数据": "No afterburner data",
    "加力未启用": "Afterburner off", "加力启用": "Afterburner on",
    "加力临界": "Afterburner critical", "仅近行星上报": "Near planets only",
    # 扫描页官方动作按钮（SDK 5.0 ListTriggerableActions）
    "作业操作 · 官方遥测动作": "Operations · Official telemetry actions",
    "飞行模式": "Flight Mode", "触发扫描": "Trigger Scan",
    "切换采矿激光类型": "Toggle Mining Laser Type",
    "暂无事件": "No events yet", "未上报（仅就座时）": "Not reported (seated only)",
    "矿脉理论档案": "Ore Archive",
    "切换激光类型": "Laser Type", "扫描焦距 +": "Scan Focus +",
    "扫描焦距 -": "Scan Focus -", "牵引距离 +": "Tractor Distance +",
    "牵引距离 -": "Tractor Distance -", "打捞模式": "Salvage mode",
    "官方遥测（SDK 5.0）只上报 operator_mode，不提供扫描目标/矿石成分/扫描面板读数；"
    "扫描面板读数需点「读取扫描面板（OCR）」从屏幕或游戏截图读取（本机 OCR，需人工确认，可能误读）。"
    "下方作业按钮通过官方 ListTriggerableActions / TriggerGameAction 触发，需在游戏内开启 Game Telemetry Actions；"
    "游戏未提供的动作不会显示为可点击。未读取扫描面板时左栏为 SCMDB 离线理论档案，不是实时扫描结果。":
        "Official telemetry (SDK 5.0) reports only operator_mode; it does not provide scan targets, "
        "ore composition or scan-panel readings. Click Read scan panel (OCR) to read the scan panel from "
        "the screen or a game screenshot (local OCR, requires manual confirmation, can misread). The "
        "operation buttons below trigger official actions through ListTriggerableActions / "
        "TriggerGameAction; enable Game Telemetry Actions in the game. Actions the game does not "
        "provide are not clickable. Until a scan panel is read, the left card is the offline SCMDB "
        "ore theory archive, not a live scan result.",
    "点击按钮会通过官方 TriggerGameAction 触发一次（等同按下对应的游戏操作）。"
    "只有游戏列出、且当前已就座的飞船动作可点击；未就座或游戏拒绝时按钮置灰/显示回执。"
    "遥测没有扫描目标、矿石成分或扫描焦距读数，这些只能由上方 OCR 读取并人工核对。":
        "Clicking a button triggers the corresponding official game action once through "
        "TriggerGameAction (equivalent to pressing that control). Only ship actions listed by the "
        "game and usable while seated are clickable; when not seated or when the game rejects a "
        "request, the button is greyed out and a receipt is shown. Telemetry does not include scan "
        "targets, ore composition or scan focus values; those can only be read by the OCR button "
        "above and must be manually verified.",
    # 自愿赞助入口与收款码窗口
    "自愿赞助": "Voluntary Support",
    "完全免费；自愿赞助仅用于支持后续开发。点击查看支付宝 / 微信支付收款码。":
        "Completely free; voluntary sponsorship is used only to support future development. "
        "Click to view the Alipay / WeChat Pay QR codes.",
    "支持本软件的后续开发": "Support the continued development of this software",
    "本软件是完全免费。自愿赞助，仅用于后续开发,不赞助也能体验全部功能，":
        "This software is completely free. Sponsorship is voluntary and used only for future "
        "development; all features remain available without sponsoring,",
    "本软件完全免费": "This software is completely free",
    "支付宝": "Alipay", "微信支付": "WeChat Pay",
    "支付宝收款码": "Alipay QR code", "微信支付收款码": "WeChat Pay QR code",
    "收款码图片缺失": "QR image missing",
    # 等待遥测窗口：无需遥测直接打开页面
    "人物 / 赞助": "Character / Support",
    "全部页面": "All Pages",
    "无需遥测，可直接打开页面：": "No telemetry needed — open a page directly:",
    "不需要遥测连接，直接打开该页面；实时数值显示为「未上报」。":
        "Open this page without a telemetry connection; live values are shown as Not reported.",
    "等待窗口": "Waiting Window",
    "返回等待遥测窗口，不需要关闭游戏": "Return to the waiting window; no need to close the game.",
    "语音 开": "Voice On", "语音 关": "Voice Off",
    "语音提示已开启，点击关闭": "Voice prompts are on. Click to turn off.",
    "语音提示已关闭，点击开启": "Voice prompts are off. Click to turn on.",
    "遥测": "Telemetry",
    "星图坐标来自玩家社区公开导出的数据（284 节点/3 星系，仅作相对位置示意，非连续实时定位）。"
    "官方遥测只给层级地点与量子目标，故「我」/起点定位到已收录节点；剩余距离/ETA 为遥测原值。":
        "The star map coordinates come from publicly exported player-community data "
        "(284 nodes/3 galaxies, only relative position indication, non-continuous real-time positioning). "
        "The official telemetry only gives the level location and quantum target, so \"I\"/starting point "
        "is positioned to the included node; the remaining distance/ETA is the original telemetry value.",
    "轨道图为各星系天体相对位置示意图（数据来源：本地 assets/starmap.json 收录的玩家社区公开导出数据），"
    "不代表实时位置；金色圆环标记为角色当前所在星系内的匹配地点。":
        "The orbit map is a schematic diagram of the relative positions of celestial bodies in each galaxy "
        "(data source: player-community public export data collected in local assets/starmap.json) "
        "and does not represent real-time positions; the golden ring marks the matching location in the "
        "galaxy where the character is currently located.",
    "GPU 耗时": "GPU Time", "主菜单": "Main Menu", "加载中": "Loading",
    "游戏中": "In Game", "暂停菜单": "Pause Menu", "游戏状态": "Game State",
    "游戏模式": "Game Mode", "玩家": "Player",
    "未追踪合约": "Untracked Contract", "未命名合约": "Unnamed Contract",
    "RSI Status · 外部官网": "RSI Status · External site",
    "等待游戏上报可触发动作": "Waiting for triggerable actions",
    "加力余量（reserves）：剩余加力燃料，即游戏 HUD 的加力条；"
    "底部为当前加力推力输出（output）。\n"
    "字段来自官方遥测 vehicle.state.flight.instruments.boost；"
    "官方协议没有单独上报常规主推力。":
        "Boost reserves: remaining afterburner fuel, i.e. the game HUD's boost bar; the bottom "
        "readout is the current thrust output (output).\n"
        "Fields come from official telemetry vehicle.state.flight.instruments.boost. The official "
        "protocol does not report general main-engine thrust separately.",
    "清醒": "Sober", "轻度": "Mild", "中毒": "Intoxicated", "过量": "Overdosed",
    "「身体状态」右侧三个环从上到下：水分（thirst）、食物（hunger）、"
    "药物浓度（intoxication_level，原始等级数值 0–3）。\n"
    "右侧大 O₂ 环：血氧饱和度（ActorVitals.oxygen），不是服装氧气。\n"
    "药物浓度官方遥测只提供 0–3 等级，没有百分比；圆环按 等级/3 填充，"
    "界面显示原始等级数值，不伪造百分比。\n"
    "官方遥测没有「服装氧气」字段。":
        "Body Condition right-hand rings, top to bottom: Water (thirst), Food (hunger), "
        "drug concentration (intoxication_level, raw level value 0-3).\n"
        "The large O2 ring on the right shows blood oxygen saturation (ActorVitals.oxygen), "
        "not suit oxygen.\n"
        "Drug concentration is reported only as a 0-3 level, not a percentage; the ring is "
        "filled by level/3 and the caption shows the raw numeric level, without inventing a percentage.\n"
        "The official telemetry has no suit-oxygen field.",
    "高度": "Altitude", "武器就绪": "Weapons Ready", "安全": "Safe",
    "限速": "Limiter", "天体": "Celestial body", "空间站": "Space station",
    "拉格朗日点": "Lagrange point", "跃迁点": "Jump point", "区域": "Area",
    "就绪 {0}/{1} · 已通电 {2}/{3}": "Ready {0}/{1} · Powered {2}/{3}",
    "次/分钟": "bpm", "摄氏度": "°C", "帧/秒": "fps",
    # ---- f-string 模板单位/文案（正则模式替换）----
    "{0} 帧/秒": "{0} fps",
    "{0} 次/分钟": "{0} bpm",
    "{0} 摄氏度": "{0} °C",
    "在线 {0}%": "Online {0}%",
    "可触发 {0} / {1} 个表情动作": "Can trigger {0} / {1} emotes",
    "{0} · {1} 个地点 · 当前位置：{2}": "{0} · {1} locations · Current: {2}",
    "ETA {0} 秒": "ETA {0} s",
    # ---- 自定义置顶悬浮窗 ----
    "悬浮窗": "Overlay", "置顶悬浮窗": "Always-on-top overlay",
    "实时遥测": "Live Telemetry", "鼠标穿透 · 置顶": "Click-through · Always on top",
    "启用置顶悬浮窗（仅在实时遥测时显示）":
        "Enable always-on-top overlay (shown only with live telemetry)",
    "悬浮窗只显示当前真实遥测里已上报的项目；没有数据的项目自动跳过，"
    "所有选中项目都无数据时自动隐藏。\n"
    "为保证游玩时鼠标无法点到它，悬浮窗不接收任何鼠标事件，也不能在屏幕上拖动或点击；"
    "所有设置均在此页调整。\n"
    "提示：游戏请使用「窗口化」或「无边框全屏」。独占全屏模式下 Windows 不允许"
    "外部置顶窗口覆盖游戏。":
        "The overlay shows only items reported by the current live telemetry. Items without "
        "data are skipped automatically, and the overlay hides when none of the selected "
        "items has data.\n"
        "To keep it unclickable during play, the overlay accepts no mouse events and cannot "
        "be dragged or clicked on screen; all settings are adjusted on this page.\n"
        "Tip: run the game in Windowed or Borderless Fullscreen mode. Windows does not allow "
        "an external always-on-top window to cover exclusive fullscreen.",
    "显示项目": "Items to show",
    "人物状态": "Character", "载具状态": "Vehicle", "位置与管辖": "Location & jurisdiction",
    "生命": "Health", "血氧": "Oxygen", "食物": "Food", "水分": "Water",
    "药物浓度": "Drug concentration", "心率": "Heart rate", "体温": "Body temperature",
    "外观与位置": "Appearance & position", "屏幕角落": "Screen corner",
    "左上": "Top left", "右上": "Top right", "左下": "Bottom left", "右下": "Bottom right",
    "水平边距": "Horizontal margin", "垂直边距": "Vertical margin",
    "字体大小": "Font size", "不透明度": "Opacity", "主屏幕": "Primary screen",
    "边距以主屏幕像素为单位，从所选角落向内计算。":
        "Margins are in primary-screen pixels, measured inward from the selected corner.",
    "保存并应用悬浮窗设置": "Save and apply overlay settings",
    "至少选择一项要显示的内容": "Select at least one item to show",
    "已恢复默认并应用": "Defaults restored and applied",
    "当前状态：未启用": "Current status: disabled",
    "当前状态：已启用，正在等待实时遥测":
        "Current status: enabled, waiting for live telemetry",
    "当前状态：已启用，但当前没有可显示的已选遥测":
        "Current status: enabled, but none of the selected items currently has telemetry data",
    "悬浮窗只显示当前真实遥测里已上报的项目；没有数据的项目自动跳过，"
    "所有选中项目都无数据时自动隐藏。\n"
    "正常游玩时悬浮窗不接收鼠标事件，点击会穿透到游戏；需要移动时，在上方打开"
    "「允许拖动悬浮窗」，拖到想要的位置后松开鼠标会自动锁定并恢复穿透。\n"
    "提示：游戏请使用「窗口化」或「无边框全屏」。独占全屏模式下 Windows 不允许"
    "外部置顶窗口覆盖游戏。":
        "The overlay shows only items reported by the current live telemetry. Items without "
        "data are skipped automatically, and the overlay hides when none of the selected "
        "items has data.\n"
        "During normal play the overlay accepts no mouse events, so clicks pass through to "
        "the game. To move it, turn on Allow dragging the overlay above, drag it to the "
        "desired position, and release the mouse; it locks again and restores click-through "
        "automatically.\n"
        "Tip: run the game in Windowed or Borderless Fullscreen mode. Windows does not allow "
        "an external always-on-top window to cover exclusive fullscreen.",
    "允许拖动悬浮窗（拖动后自动锁定）":
        "Allow dragging the overlay (locks automatically after a drag)",
    "拖动模式：请拖动悬浮窗，松开鼠标后自动锁定":
        "Drag mode: drag the overlay; it locks automatically when you release the mouse",
    "拖动模式 · 松开后自动锁定": "Drag mode · locks on release",
    "悬浮窗显示时可勾选：临时解除鼠标穿透，拖到目标位置后松开鼠标即自动锁定；"
    "30 秒无操作也会自动锁定。":
        "Available while the overlay is visible: temporarily disables click-through so you "
        "can drag it, then locks again on mouse release; it also locks after 30 seconds "
        "without interaction.",
}


# 由 f-string 拼出的完整窗口标题不会作为常量出现在源码里，这里显式补入词典，
# 保证 setWindowTitle 存下的中文源串能在英文界面被完整替换。
EXTRA_EXACT = {
    "星巡者·星枢": "StarHelm",
    "星巡者·星枢 · 实时遥测驾驶舱": "StarHelm · Live Telemetry Cockpit",
    "星巡者·星枢 · 星际公民 · 实时遥测驾驶舱": "StarHelm · Star Citizen · Live Telemetry Cockpit",
    "星巡者·星枢 · 等待遥测数据": "StarHelm · Waiting for Telemetry",
}


def main():
    exact, templates = collect()
    print("exact", len(exact), "templates", len(templates))
    # strip fragments that are just pieces of f-strings? Keep all; some are labels.
    keys = sorted(exact.keys())
    tkeys = sorted(templates.keys())
    tr_exact = translate_many(keys)
    tr_tpl = translate_many(tkeys)
    for k, v in OVERRIDES.items():
        # 术语覆盖即使没有出现在本轮扫描结果里也保留（界面/告警会动态拼接）。
        tr_exact[k] = v
        if k in tr_tpl:
            tr_tpl[k] = v
    tr_exact.update(EXTRA_EXACT)
    # For f-string templates: build regex and replacement. Put into patterns list.
    patterns = []
    for tpl, dst in tr_tpl.items():
        if not dst or dst == tpl:
            continue
        # literal parts vs {n}
        pieces = re.split(r"(\{\d+\})", tpl)
        rx = []
        cap = 0
        for p in pieces:
            m = re.fullmatch(r"\{(\d+)\}", p)
            if m:
                rx.append("(.+?)")
                cap += 1
            else:
                rx.append(re.escape(p))
        if cap == 0:
            continue
        # Ensure replacement placeholders exist and are in range
        idxs = {int(x) for x in re.findall(r"\{(\d+)\}", dst)}
        if not idxs or max(idxs) >= cap:
            # machine translation lost placeholder; fall back to source-literal translation map
            continue
        patterns.append({"regex": "^" + "".join(rx) + "$", "replace": dst, "src": tpl})
    # Sort by literal length desc so specific patterns win
    patterns.sort(key=lambda p: -sum(len(x) for x in re.split(r"\{\d+\}", p["src"])))
    out = {
        "meta": {
            "language": "en",
            "generated_by": "tools/i18n/build_catalog.py (build-time machine translation + project overrides)",
            "note": "Runtime is offline. Translations may contain machine-translated wording; review welcome.",
        },
        "strings": tr_exact,
        "patterns": patterns,
    }
    dest = ROOT / "assets" / "i18n" / "en.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", dest, "strings", len(tr_exact), "patterns", len(patterns))
    # Save a review text for quick sampling
    Path(__file__).with_name("_i18n_review.txt").write_text(
        "\n".join(f"{k}\t{v}" for k, v in tr_exact.items()), encoding="utf-8")


if __name__ == "__main__":
    main()
