# 星际公民遥测生态调研：社区项目与 CIG 官方发布物

**StarHelm 独立调研报告**  
**核对日期：2026-12-30（Asia/Shanghai）**  
**适用基线：StarHelm v1.8.2（据仓库 README，仅作对照，不代表本报告修改了任何应用代码）**

> 范围说明：本报告只新增本文件；没有改动 StarHelm 应用源码、安装器、游戏文件或用户配置，也没有安装或运行任何第三方程序。报告中的社区项目信息主要来自本地 2026-12-23 的只读快照与项目 README，属于“作者自述 + 目录/源码静态阅读”层面，不代表逐项实机验证。

<a id="toc"></a>
## 目录

- [结论先行](#summary)
- [1. 口径、日期与证据](#s1)
  - [1.1 什么算“遥测”](#s1-1)
  - [1.2 本地快照与检索口径](#s1-2)
  - [1.3 在线核对记录](#s1-3)
  - [1.4 分类与统计](#s1-4)
  - [1.5 局限说明](#s1-5)
- [2. 社区项目分类整理](#s2)
  - [2.1 桌面仪表 / 驾驶舱](#s2-1)
  - [2.2 叠加层与直播](#s2-2)
  - [2.3 手机 / 平板 / 硬件 / Stream Deck / ESP32](#s2-3)
  - [2.4 数据转发 / 桥接 / MQTT / Home Assistant / 导出](#s2-4)
  - [2.5 语音](#s2-5)
  - [2.6 日志 / 合约 / 任务 / 经济 / AI 工具](#s2-6)
  - [2.7 模拟器 / 录制回放 / 测试](#s2-7)
  - [2.8 SDK / 协议 / 语言绑定 / 开发资料](#s2-8)
  - [2.9 力反馈（FFB）/ 触觉 / SimHub](#s2-9)
  - [2.10 旁支项目与边界案例](#s2-10)
- [3. 星桥专项对照](#s3)
  - [3.1 身份与架构](#s3-1)
  - [3.2 语音副驾驶](#s3-2)
  - [3.3 按键、舱门与安全动作](#s3-3)
  - [3.4 悬浮窗与屏幕随动](#s3-4)
  - [3.5 其他能力、更新与许可](#s3-5)
  - [3.6 与 StarHelm 的逐项对照](#s3-6)
- [4. CIG 官方遥测体系与发布物](#s4)
  - [4.1 官方体系组成](#s4-1)
  - [4.2 官方仓库与 Release 在线核对](#s4-2)
  - [4.3 官方是否还发布了其他遥测相关物](#s4-3)
  - [4.4 官方规则、数据边界与文档漂移](#s4-4)
- [5. 对 StarHelm 的启发与风险](#s5)
  - [5.1 建议保留 / 强化的底线](#s5-1)
  - [5.2 值得借鉴的功能与交互](#s5-2)
  - [5.3 不建议照搬的做法](#s5-3)
  - [5.4 优先级建议](#s5-4)
- [6. 主要来源与复核方法](#s6)
- [附录 A：本地快照 128 个仓库索引](#appendix-a)
- [附录 B：官方版本时间线](#appendix-b)

<a id="summary"></a>
## 结论先行

1. **官方公开仓库只有两个**：截至 2026-12-30 在线核对，`cig-oss` 组织公开仓库为 `cig-oss/starcitizen-sdk` 与 `cig-oss/sc-stardeck-plugin`，没有发现第三个公开仓库。官方遥测是**游戏内本机 gRPC 服务**，不是云端 API；SDK 5.0.5 的 schema 与 5.0.4 相同，说明里只包含重连与保活修复。
2. **GitHub Releases 比开发者文档站更新**：SDK 最新 Release 是 **`sc-5.0.5`**（2026-12-28 UTC），StarDeck 最新稳定 Release 是 **`v1.0.1`**，另有预发布 **`v1.1.0-beta.1`**（2026-12-28 UTC）。但 `developers.robertsspaceindustries.com` 在核对日仍写着“5.0.4 是唯一已发布版本”，StarDeck 文档变更日志甚至只列到 `0.1.0 (Unreleased)`。**应以 GitHub Releases 和对应 tag 的源码为准，文档站只作说明参考。**
3. **社区生态已经形成一套共同架构**：本机 gRPC 遥测（约 20 Hz）→ 桌面/托盘桥接程序 → 本机 HTTP/WebSocket/SSE 或 MQTT → 第二屏、手机平板、Stream Deck/Stream Dock/ESP32、OBS、Home Assistant；多数项目同时读取 `Game.log` 补足日志、合约、装备、钱包等数据。
4. **“只读为主、动作可选”是主流**：大量项目默认只读，动作需要玩家主动点击；官方 `ListTriggerableActions` / `TriggerGameAction` 才是安全的动作通道。少数老项目用键盘注入或自己的键位来实现游戏没有暴露的动作，这类做法 StarHelm 不应跟进。
5. **对 StarHelm 最有价值的借鉴**：一个遥测订阅扇出多个输出（仪表、悬浮窗、语音、日志）；按座位/载具/操作模式自动切页并提供手动覆盖；明显的 OFFLINE / STALE 状态；可配置布局与预飞检查；流媒体/仅告警/隐私模式；本地会话日志与复盘；离线语音播报和可选 PTT 指令。
6. **最常见的三个坑**：把演示/模拟数据当实时数据（或断线自动回退到假数据）；把界面和文档写成第三方项目或官方的“背书”；只读一次 `ActorContract.details` 就丢掉，或忽略 `revision`、字段存在性（presence）和断线重连后的状态重置。
7. **星桥（Geang-yy/xingqiao-star-citizen-panel）是“重控制”路线**：444 条语音口令/150 组、119 个候选按键含 34 个表情、多台妙联宝 Stream Dock 共享一条订阅和一个动作通道；舱门/门锁通过官方动作白名单执行；危险动作二次确认；只提供“量子 HUD 箭头”这一种游戏内叠加，不是通用遥测悬浮窗。它和 StarHelm 的“重仪表 + 通用遥测悬浮窗”路线可以互补对照。
8. **数据边界必须继续讲清楚**：核对 SDK 5.0.4 的 proto 与字段目录，没有货舱/矿物/扫描目标/矿石成分字段，只有 `actor.state.operator_mode` 的扫描/采矿/打捞模式枚举；药物只有 `intoxication_level` 0–3 级；`force_feedback` 在 schema 中虽有字段，但官方开发者文档在核对日标注为 “Not filled yet”。这些数据缺口不能靠“看起来很确定”的界面掩盖。

<a id="s1"></a>
## 1. 口径、日期与证据

### 1.1 什么算“遥测”

<a id="s1-1"></a>

本报告把数据源分为以下几类，正文分类时会明确标注，避免把“日志分析”“屏幕 OCR”“硬件性能遥测”混为同一件事：

| 简称 | 含义 | 典型数据 | 与本报告关系 |
|---|---|---|---|
| **官方遥测** | 《星际公民》客户端在 `127.0.0.1:2942` 提供的 `sc.game.telemetry.v1.GameTelemetryService`（gRPC） | 载具、飞行仪表、角色体征、武器、量子、合约、事件、FFB 帧等 | 本报告核心 |
| **Game.log** | 游戏安装目录 `StarCitizen\<channel>\Game.log` 文本日志 | 装备、钱包变动、任务事件、击杀、地点、聊天/系统消息等 | “日志/合约/任务”类及多数混合项目的补充源 |
| **屏幕读取** | 读取游戏右上角调试文本、截图 OCR、扫描面板识别等 | 精确位置/朝向、矿石质量/抗性/成分、扫描信号等 | 本报告列为“屏幕/OCR”，不算遥测 |
| **硬件性能** | 客户端 FPS/GPU、系统进程、MangoHud 等 | 性能、显存、帧时间、硬件负载 | 旁支；官方遥测的 `game.debug` 也含一部分性能信息，但需开启 Debug Info |
| **其他** | Discord Presence、市场数据（UEX 等）、社区星图数据 | 外部数据 | 仅作为周边生态 |

**“游戏内遥测”不是“性能遥测”**。很多 GitHub 搜索命中的项目只是性能监控、日志面板、外设控制或通用 HOTAS 软件；本报告在附录中标记为“旁支/边界”，不计入遥测直接相关项目。官方 SDK 的 `README` 也明确说它用于“从自己的游戏客户端读取实时遥测”，不是给云端聚合用的。

### 1.2 本地快照与检索口径

<a id="s1-2"></a>

- 快照目录：`E:\工作区\sc-telemetry-libs\repos`，共 **128** 个浅克隆仓库。
- 清单：`E:\工作区\sc-telemetry-libs\download_report.json`、`DOWNLOAD_REPORT.md`、`sc_repos.json`、`sc_repo_p1.json`、`sc_repo_p2.json`。
- 下载报告日期：**2026-12-23**；目标 128、成功 128（含 6 个串行补下）、失败 0。
- 来源构成：GitHub 搜索结果 **123** 个唯一仓库 + 手工补充 **5** 个（`cig-oss/starcitizen-sdk`、`cig-oss/sc-stardeck-plugin`、`Sokren/sc-telemetry-deck`、`zolij/verse-data-gateway`、`loggood22/sc-signature`）。手工补充项的 `stars` 在快照里记为 `-1`，即**未采集**，不是真实星数。
- 搜索快照：`sc_repo_p1.json` 的 `total_count=123`，第 1 页 100 条；`sc_repo_p2.json` 第 23 条，合计 123。`sc_repos.json` 中 123 个条目没有 archived、fork 标记。
- **检索口径的缺口**：本地快照没有保存当时使用的精确搜索关键词；只能确认它来自 GitHub 仓库搜索并命中了大量 `telemetry` / Star Citizen 相关描述。2026-12-23 之后新出现或新改名的社区项目不在统计内，因此本报告是**截至快照日的代表性清单，不是“全网所有项目”的数学全集**。
- 快照星数、语言、描述均以 2026-12-23 的 `download_report.json` 为准；正文项目表不再用星数排序，附录列出快照星数供参考。**星数仅代表检索时的社区热度，不代表质量、安全性或兼容性。**

### 1.3 在线核对记录

<a id="s1-3"></a>

2026-12-30 使用 GitHub API 与官网页面核对，实际可访问的端点与结果如下：

| 核对对象 | 实际查看 | 结果摘要 |
|---|---|---|
| `cig-oss` 组织 | `https://api.github.com/orgs/cig-oss` | 验证徽章组织；公开仓库 `public_repos=2`；创建于 2026-12-18T02:27:59Z |
| 组织仓库列表 | `https://api.github.com/orgs/cig-oss/repos?per_page=100` | 仅 `starcitizen-sdk`、`sc-stardeck-plugin` |
| SDK Releases | `https://api.github.com/repos/cig-oss/starcitizen-sdk/releases?per_page=100`、`.../releases/latest` | 5 个 Release：`sc-5.0.1`–`sc-5.0.5`；最新 `sc-5.0.5`（2026-12-28）；stable、非 prerelease |
| StarDeck Releases | `https://api.github.com/repos/cig-oss/sc-stardeck-plugin/releases?per_page=100`、`.../releases/latest` | `v1.0.0`、`v1.0.1`、`v1.1.0-beta.1`；`latest` 返回 `v1.0.1`；beta 为 prerelease |
| SDK 文档站 | `https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/`、`.../download/` | 页面标注 “Release 5.0.4 · This is the only published release.”，并给出 5.0.4 下载链接 |
| 开发者资源页 | `https://developers.robertsspaceindustries.com/resources/` | 资源只有 Star Citizen SDK 与 StarDeck；StarDeck 文档标注 `v0.1.0` |
| StarDeck 文档 Changelog | `https://developers.robertsspaceindustries.com/resources/streamdeck/changelog/` | 只列 `0.1.0 (Unreleased)`，明显落后于 GitHub Releases |
| 官方公告 | `https://robertsspaceindustries.com/en/comm-link/transmission/21500-Introducing-Telemetry-StarDeck` | 页面标题可确认；正文在本次抓取中未完整返回 |
| Elgato 官方页面 | `https://www.elgato.com/us/en/explorer/products/stream-deck/star-citizen-stream-deck-plugin/` | 可访问，确认 StarDeck 为 CIG 与 Elgato/Corsair 合作产品、可在 Elgato Marketplace 获取 |
| RSI Support 文章 | 搜索结果显示《StarDeck - Using Stream Deck With Star Citizen》，直接抓取返回 403/Cloudflare | **未核对正文**，仅作为线索，不作为事实依据 |

> 说明：`web_fetch` 看到的 GitHub API 返回时间是 UTC；报告正文在需要精确到日时同时给出 UTC 与北京时间（UTC+8）。Star 数、Fork 数、下载数等是 2026-12-30 在线读取的瞬时值，之后会变化。

### 1.4 分类与统计

<a id="s1-4"></a>

附录 A 按**主分类**统计（一个项目只归一类，即使它跨多类；正文会补充其跨类特征）：

| 代码 | 分类 | 数量 | 说明 |
|---|---|---:|---|
| A | 桌面仪表 / 驾驶舱 | 30 | 第二屏、桌面窗口、托盘、自托管 Web 仪表 |
| B | 叠加层与直播 | 9 | 游戏内叠加、OBS、直播/HUD 叠加 |
| C | 手机 / 平板 / 硬件 / Stream Deck / ESP32 | 29 | 含星桥、Stream Deck/Stream Dock/OpenDeck、Android/iPad、ESP32 面板 |
| D | 数据转发 / 桥接 / MQTT / Home Assistant / 导出 | 18 | MQTT、HA Discovery、REST、Prometheus、云端共享、车队广播 |
| E | 语音 | 6 | TTS 播报、PTT 语音指令、语音副驾 |
| F | 日志 / 合约 / 任务 / 经济 / AI 工具 | 8 | Game.log、记录与复盘、MCP、AI 辅助 |
| G | 模拟器 / 录制回放 / 测试 | 3 | 合成遥测、录制回放、测试桥 |
| H | SDK / 协议 / 语言绑定 / 开发资料 | 8 | C#/Python 客户端、proto 资料、示例、逆向文档 |
| I | FFB / 触觉 / SimHub | 8 | 力反馈工具、SimHub 插件、低音震子 |
| J | 旁支 / 边界案例 | 7 | 通用 HOTAS、性能、Presence、发布仓库、采矿伴生 |
| O | 官方 | 2 | `cig-oss` 的两个公开仓库 |
|  | **合计** | **128** | 与本地快照一致 |

**分类是“主用途”而非排他标签**。例如 `pinadesignjp/sc-telemetry` 同时有语音、MFD、Stream Deck 和 FFB，本表按桌面仪表归 A；星桥同时有 Stream Dock、语音和悬浮 HUD，本表按硬件/多端归 C，并在第 3 节单列。分类计数由本报告的静态判断得出，不代表项目自称的类别。

### 1.5 局限说明

<a id="s1-5"></a>

1. **未逐项实机验证**：除官方仓库/文档在线核对与本地源码静态阅读外，没有安装社区程序、没有连接真实游戏、没有逐项运行。项目 README 中的功能、兼容版本、性能、安全性均为作者自述；引用时会写“据 README/描述”。
2. **快照较核对日早 7 天**：社区快照为 2026-12-23，之后可能新增功能、修复、改名或下架；官方信息则于 2026-12-30 在线核对。因此本报告不能保证任何社区项目当前仍可用。
3. **不是“全网所有项目”**：检索口径未保存精确关键词，GitHub 之外（论坛、Discord、Reddit、Spectrum、Patreon、非 GitHub 发布页）的项目没有系统覆盖。本报告是**代表性清单 + 128 仓库快照索引**，不是穷举证明。
4. **版本兼容性未复核**：不少项目写“LIVE 4.10 / PTU 5.0”“SDK 5.0.4”“1.0”“beta”，这些是作者声明；没有逐个核对它们对 2026-12-30 的游戏版本是否仍然有效。
5. **部分仓库为空/无 README/未采集元数据**：例如手工补充项的星数未知、少数仓库只有描述或安装包。附录会明确标注“—/需细读”，不替作者补全。
6. **许可只作提示**：官方 SDK 是 source-available（免费、非商业），社区项目许可各异（MIT、GPL、AGPL、自定义非商业等）。本报告不构成法律意见；任何代码、图标、布局或数据复用都应逐仓库核对 LICENSE/NOTICE。
7. **官方文档与 GitHub 不同步**：核对日的开发者文档站落后于 GitHub Releases；本报告以 GitHub Release/API 为准，并对文档站现象作记录，不替官方解释原因。

<a id="s2"></a>
## 2. 社区项目分类整理

> 阅读约定：以下表格中的“技术栈/数据源”来自 README、仓库语言字段或可见目录；“亮点”是项目公开功能；“对 StarHelm 的启发”是本报告判断，并非项目作者建议。所有项目均非官方（除非明确写“官方”）。

<a id="s2-1"></a>
### 2.1 桌面仪表 / 驾驶舱（A，30 个）

这一类是社区生态的最大头：本地 gRPC 读流，原生桌面窗口或本机 Web 页面显示，重点在仪表、告警、第二屏和舰况。很多项目同时读取 `Game.log` 作为补充。

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**pinadesignjp/sc-telemetry**](https://github.com/pinadesignjp/sc-telemetry) | Python；gRPC 官方遥测；MFD 用 Chrome/Edge 显示；对接 Stream Deck、FFB 脚本 | 自称“SC Telemetry Hub”：一次读流，同时输出语音呼叫、MFD 页面（Thrustmaster Cougar、WinWing/MOZA 风格、任意显示器）、Stream Deck 键和 FFB 脚本。语音含进近高度 500→10 m、SINK RATE、CHECK GEAR。**可借鉴“单订阅、多输出”的产品结构**；它通过键盘按键注入 MFD/面板按键，StarHelm 应优先官方 `TriggerGameAction`，不要把这个当动作方案。 |
| [**NoctiluxM5/MERIDIAN**](https://github.com/NoctiluxM5/MERIDIAN) | JavaScript；gRPC；第二屏/手机平板；Windows 托盘 | 960×640 第二屏只读飞行仪表；手机扫码连接；按状态自动切飞行/步行/炮塔；四面护盾、导弹/地形告警、服务器 FPS 低值提示、合同进度；内置演示和离线截图。**启发：只读默认、自动场景、第二屏/手机同一套数据。** |
| [**bradqui/starglance**](https://github.com/bradqui/starglance) | Python；gRPC + `Game.log`；Windows Agent；Docker 组织 Hub；FleetYards.net 数据 | 第二屏/平板/手机驾驶舱；Agent 还读日志中的位置、合同、击杀、量子路线；组织舰队页由自托管 Hub 提供，FleetYards 3D 模型。**启发：本机 Agent 与可选自托管 Hub 分离；多源数据要标注来源。** |
| [**PhatBLOKE/Starboard**](https://github.com/PhatBLOKE/Starboard) | C#；gRPC；自动从 profile 找口令；Windows + 平板/手机 | 高可配仪表（约 45 个值、14 种样式）、拖拽布局、按活动/舰型存布局、预飞检查、MISSING/CAUTION 告警队列、语音呼叫、边缘告警；断线保留/灰显。**启发：布局编辑器、舰型专属布局、预飞清单、告警优先级。** 护盾面/配电没有官方动作，它用“自己的键位一次”实现，StarHelm 不应效仿这种绕过。 |
| [**NiteForge/StarCitizen-Telemetry**](https://github.com/NiteForge/StarCitizen-Telemetry) | C#；官方 SDK 5.0.0/5.0.4；Playnite 插件 | 三页：Flight Deck（飞行仪表/体征/护盾/量子/动作）、Performance & Network（客户端/服务器性能）、Flight Log & Tools（自动会话日志 + JSON/Markdown、累计 KPI、RSI 状态）。**启发：把“仪表”做成宿主插件可触达新用户；日志与复盘是低成本高价值功能。** |
| [**Na0f3l/Sc-companion**](https://github.com/Na0f3l/Sc-companion) | Vue；gRPC；第二屏/平板/手机 | 舰船/人物两屏自动切换、告警音、会话分析、内存泄漏检测；命令面板默认关闭、需显式开启，只对白名单动作。**启发：可选写能力（opt-in）与告警音设计。** |
| [**h2mCoreAi/mobiCockpit**](https://github.com/h2mCoreAi/mobiCockpit) | Python；gRPC + `Game.log`；第二屏/悬浮窗/平板 | 明确只读；飞行/步行两套界面；合同、负载、地点、体征、武器/对抗措施；`--mock` 仅用于截图/测试并明确说明。**启发：清楚的只读与假数据用途；从日志补装备；从生命值变化推断“受击/恢复”时必须标为推断。** |
| [**dembadger/star-citizen-mobiglass**](https://github.com/dembadger/star-citizen-mobiglass) | C#/.NET 10；gRPC；Winwing/宽屏 MFD 模板 | 自动发现显示器，最多五个可配置 MFD 窗口；XML 面板模板；按舰船/地面载具/步行/EVA 自动切；配套独立模拟器；键盘/摇杆绑定翻页。**启发：多显示器 MFD 槽位、模板化与独立测试工具。** |
| [**tkjjc/FlightPanel**](https://github.com/tkjjc/FlightPanel) | C# 桥接；Android APK、Web/PWA、iOS 源 | Windows 桥 + 多端；预发布说明诚实写明“尚未真机/实机验证”；模拟器可切飞行/护盾/步行/菜单/断连；动作目录/收藏。**启发：多端布局、明确实验状态。** 对 StarHelm 的桌面单机路线来说，多端不是短期必需。 |
| [**liq60072-cmd/GES2953-COCKPIT**](https://github.com/liq60072-cmd/GES2953-COCKPIT) | HTML/Windows 桌面封装；gRPC；第二屏/手机平板 | 稳定 5.0.1；可将仪表移到第二屏/手机/平板，离线试布局；有安装器、启动检查更新、LAN 配对/证书/防火墙帮助。**启发：离线布局预览、更新与网络配对的产品化。** |

**同类补充**：`Maethorin/sc-acs`（Python Web 外部 MFD）、`mhwlng/dashboard_sc`（Blazor/.NET 11，自动找游戏目录并从 `attributes.xml` 取口令）、`Narack1735/Star-Panel`（Linux/Windows 状态窗 + 精炼/蓝图 + OpenDeck）、`sammgelfond/citizen-telemetry`（Svelte，PC/手机仪表与座舱面板）、`BeeNooZee/sc-telemetry-hub`（Rust）、`arcopante/sc-companion`、`city028/sc-telemetry`、`vizionfox/StarCompanion`、`lordtempis/sc-cockpit` 等；完整名单见附录 A。

**本类观察**：

- **自动场景切换**几乎成为标配（飞行/步行/EVA/炮塔/矿船），但“自动切页”容易和玩家手动浏览冲突。Noctilux/StarCitizen-Telemetry 一类做法是“玩家手动页保持，直到场景变化”；StarHelm 的星图自动切页也应保留“结束后只在仍停留时返回”的规则。
- **布局编辑器与舰型专属布局**（Starboard、CitizenDeck、SeatDeck）能显著提升长期使用价值，但实现成本高；对 StarHelm，优先做“每屏/每类页面显示项可选”比完整自由拖拽更划算。
- **预飞检查、会话日志、复盘**在多个项目中反复出现；这些是“不增加游戏动作风险、却增加留存”的功能。
- **不要把“自动推断”说成遥测**：mobiCockpit 明确说伤害是从生命值变化推断，Telemetry OBS 的告警也是推断；StarHelm 的护盾颜色/充能、星图插值位置同理，需要持续标注估算。

<a id="s2-2"></a>
### 2.2 叠加层与直播（B，9 个）

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**dedmuus/sc-hud-extras**](https://github.com/dedmuus/sc-hud-extras) | Rust；官方 gRPC；置顶叠加窗 | 量子旅行计时（离座仍保留、到达横幅）、导弹/低燃料/护盾/低氧/内存告警、货运合同路线合并、死亡原因弹窗、笔记/精炼计时、下舰复盘、按飞行/步行/乘员存布局、Minimal/Alert-only/Streamer（隐藏地点/钱/玩家名）；可选手机配对和 UEX 价格。**启发：Streamer 隐私模式、仅告警模式、会话复盘、货运路线合并。** |
| [**normalRocket/nr-hud**](https://github.com/normalRocket/nr-hud) | Python + GLFW/OpenGL；gRPC；透明置顶 | 冷战/经典两套 HUD；20 Hz 栅格内容 + 60 Hz 顶点矩阵变换，降低重绘；鼠标穿透；读 opentrack FreeTrack 共享内存做头追；暂停菜单/前台不是游戏时自动隐藏；SSE 局域网广播；断线保留最后一帧并显示 SIGNAL LOST。**启发：叠加层的性能架构、前台/菜单自动隐藏、断线态、SSE。** |
| [**graffic316/telemetry-obs-overlay-for-star-citizen**](https://github.com/graffic316/telemetry-obs-overlay-for-star-citizen) | Node.js 桥接；HTML；OBS Browser Source | 游戏 PC 上跑桥，推流 PC 的 OBS 用浏览器源跨机取数据；只读、明确不发送动作；量子旅行时 ETA/目的地替换高度/航向；不在游戏时显示纯黑条；`config.json` 被 git 忽略，口令不进仓库。**启发：OBS 叠加可以是轻量只读的“桥+网页”，不必塞进主程序。** |
| [**gerardomange/StatsCitizen**](https://github.com/gerardomange/StatsCitizen) | TypeScript；gRPC + `Game.log`；OBS Browser Source | HUD + 12 个 OBS widget：合同、收益、直播目标、体征、舰船、飞行、死亡、事件、下三分之一、位置、结束总结、开场动画；可编辑位置/大小/样式；英文/西班牙语。**启发：面向主播的“收益/目标/高光时刻”是差异化场景。** |
| [**Klauensprung/StarCitizen-Telemetry-HUD**](https://github.com/Klauensprung/StarCitizen-Telemetry-HUD) | C# WPF；通过 `ROBdk97.ScLocalTelemetry` 库读 gRPC | 自定义 HUD 小组件、配置器、分组、护盾指示；社区库复用案例。**启发：社区有可复用的 C# 库，但 StarHelm 自身不要依赖未经长期维护的第三方库。** |
| [**scitizen-net/scop-agent**](https://github.com/scitizen-net/scop-agent) | Go；gRPC；桌面叠加 + 第二屏 + 平板操作 | 游戏上叠加速度/高度/燃料/护盾/生命等；可在浏览器打开第二屏并远程动作；要求登录 SCOP 云端。**启发：跨端体验完整；但云端账号/共享是 StarHelm 应避免的默认路径。** |
| [**VeeLume/sc-nav**](https://github.com/VeeLume/sc-nav) | Rust；官方遥测 + 屏幕调试叠加；定位/导航 | 从调试叠加读位置、结合遥测定向导航；适合做导航叠加/航线辅助。**启发：屏幕读取可用于导航，但必须标注“非遥测位置”。** 星桥也走这条路线。 |
| [**GrakePch/star-big-title**](https://github.com/GrakePch/star-big-title) | JavaScript；官方遥测 | 电影感地点标题叠加（Control 风格）。**启发：低开发成本的仪式感/沉浸感功能。** |
| [**IJOL/scDashBoard**](https://github.com/IJOL/scDashBoard) | Python；遥测叠加 + `Game.log` 事件 + 共享参与者视图 | 把叠加、日志事件与多人共享视图合在一起。**启发：叠加不必只显示数值，也可显示事件流。** |

**本类观察**：

- StarHelm 已有可选的 16 项遥测悬浮窗（置顶、默认鼠标穿透、可临时拖动、收到真实帧才显示），基础形态已经覆盖社区多数需求。**下一步值得加的不是更多数值，而是模式**：Streamer/隐私（隐藏位置、aUEC、玩家名）、仅告警/极简、断线占位、前景/菜单自动隐藏。
- **OBS 叠加**在社区中是独立的高频需求，通常用“本地只读桥 + 浏览器源”实现，不需要主程序额外写屏。StarHelm 若做，应默认关闭、仅本机监听；跨机分享需显式开启并提示未加密。
- 屏幕读取类叠加（星桥量子 HUD、VeeLume 导航）会带来“读到的是屏幕还是遥测”的混淆；StarHelm 目前把 OCR 限定在用户主动截屏的扫描面板，这个边界应保持，不要做常驻屏幕采集。

<a id="s2-3"></a>
### 2.3 手机 / 平板 / 硬件 / Stream Deck / ESP32（C，29 个）

这一类的两条主线是：**浏览器桥接**（PC 起本地 HTTP，手机/平板浏览器打开，扫码/配对码）和**实体按键/旋钮**（Stream Deck、MiraBox Stream Dock、OpenDeck、Ulanzi、ESP32 触摸屏）。官方 StarDeck 也在此列（见第 4 节）。

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**lawnd4rt/SeatDeck**](https://github.com/lawnd4rt/SeatDeck) | TypeScript；Stream Deck 插件；gRPC；本地 HTTP 2943 仪表/OBS | 一个插件同时做 Stream Deck 键/钮、仪表盘、OBS 叠加；Telemetry Link 键负责找游戏与连接；按键/状态/模式/告警/量子；dashboard 可放第二屏/触摸屏/Corsair Xeneon Edge；共享数据需在 Telemetry Link 设置中显式勾选。**启发：一个连接器 + 可选本地数据分享；OBS/第二屏复用同一 HTTP 输出；按需开启而非默认广播。** |
| [**Sokren/sc-telemetry-deck**](https://github.com/Sokren/sc-telemetry-deck) | TypeScript/Node；Stream Deck 插件 + 独立 Web 应用；gRPC；插件 API | 不装 Stream Deck 也可在浏览器/平板/手机用同样按钮；支持 Stream Deck + 旋钮显示体征；为 VoiceAttack 和第三方插件提供文档化 API；本地快照为 v0.5.4（2026-12-20 提交），快照未采集星数。**启发：把“本地 API”做成生态接口，可让 StarHelm 的遥测被其他工具消费；但必须限定本机、只读优先、版本化。** |
| [**pcanilho/edge-cockpit**](https://github.com/pcanilho/edge-cockpit) | JavaScript；触屏；gRPC + `Game.log` | 任意触屏/平板/手机变成控制台；按自己的键位发送，且不抢游戏焦点；页面构建器、舰船角色页、地图、日志、Verse 数据；Microsoft Store 发布、安全徽章。**启发：触屏/多端的成熟产品化；但它用自有键位而非官方动作，StarHelm 不要照搬。** |
| [**TheAlexPG/sc-control-deck**](https://github.com/TheAlexPG/sc-control-deck) | Kotlin/Jetpack Compose（Android）+ 浏览器；Windows 侧 Rust + Tauri | 14 种厂商风格座舱，登船自动切换；护盾四向、来袭方向、量子旅程动画；支持最多 191 个官方动作；Android 与浏览器双端。**启发：厂商主题/自动情绪的完成度高；动作数量以运行时白名单为准（“最多 191”是作者在该版本观察到的数量，不是固定常量）。** |
| [**Ando-lm/starpanels**](https://github.com/Ando-lm/starpanels) | Kotlin Android；Windows/Linux Host；gRPC | Android 飞行控制台 + 本机 Host；支持 Linux 以及 Wine/Proton 下的游戏；LAN 配对、告警中心、多语言（英/意）。**启发：Linux Host 是差异化；StarHelm 目前是 Windows/PyQt 路线，是否支持 Linux 要看用户需求。** |
| [**bmigette/CitizenDeck**](https://github.com/bmigette/CitizenDeck) | Rust；gRPC；本地 Web 仪表/远程按钮 | 自动切换 Command 标签（步行/飞行/量子/战斗/采矿/打捞）；舰况/体征/钱包/合同/量子/事件日志；UEX 交易建议；多客户端布局同步；会先询问再改 `user.cfg` 打开遥测。**启发：先询问再改游戏配置；交易建议属于外部数据，应与遥测分开标注。** |
| [**loggood22/sc-signature**](https://github.com/loggood22/sc-signature) | iOS/Android；屏幕读取 + 遥测；键位发送 | iPad/iPhone/Android 解码扫描信号（岩石类型/数量）+ 舰况；读屏幕和遥测，只发送玩家按下的键。**启发：扫描类数据确实只能靠屏幕/OCR；但“读屏解码”应明确不是官方遥测，且识别不确定。** |
| [**jade-on-mesh/StarScreen**](https://github.com/jade-on-mesh/StarScreen) | C；ESP32 触摸屏 + Windows 桥；gRPC | Waveshare 7"、CYD 4.0"、CrowPanel 3.5" 等 ESP32 多点触控 MFD；硬件/固件维护成本高。**启发：硬件路线可作远期生态，不是 StarHelm 当前重点。** |
| [**jsenecal/sc-lvgl-displays**](https://github.com/jsenecal/sc-lvgl-displays) | Python；ESPHome/LVGL；经 `sc-telemetry-bridge` 转 MQTT | Guition ESP32-P4 面板；与 MQTT 桥配套。**启发：仪表可以被当作家居/硬件生态的一部分，StarHelm 未必需要自己下场。** |
| [**halsoy/OrbitDock**](https://github.com/halsoy/OrbitDock) | Rust；MiraBox Stream Dock 293S/N3/N1 | 实时仪表、动作图标、配置档案；非 Elgato 设备。**启发：硬件碎片化严重，专注一个官方生态更可控。** |
| [**Iakona986/sc-opendeck-plugin**](https://github.com/Iakona986/sc-opendeck-plugin) / [**Wild-Knight-Squadron/OrbitPanel**](https://github.com/Wild-Knight-Squadron/OrbitPanel) | Rust；Linux/OpenDeck | 开源 Stream Deck 兼容生态，支持 OpenDeck；OrbitPanel 提供 Stream Deck XL 自动布局；Iakona 声明不打包 CIG 美术资源。**启发：许可证与品牌边界要提前设计，不能把官方布局/图标直接打包。** |
| [**AlexDeveOp/EdgeCockpit**](https://github.com/AlexDeveOp/EdgeCockpit) | Rust；官方 StarDeck 的非官方 fork | 为 Corsair Xeneon Edge 做完整 8×4 profile。**启发：官方代码可 fork，但官方许可要求改名、明确非官方；StarHelm 不应直接使用 StarDeck 名称/图标。** |
| [**Geang-yy/xingqiao-star-citizen-panel**](https://github.com/Geang-yy/xingqiao-star-citizen-panel) | Python；妙联宝 Stream Dock；全部官方动作白名单 | 详见第 3 节。 |

**同类补充**：`MJCSStudios/Delvionics`（C# ASP.NET Core 托盘 + 可安装 PWA/手机平板）、`vbelgrano/star-citizen-telemetry`（C#，Windows/Android/Linux）、`ByteProductions/VectorCockpit`（C#，Corsair Xeneon Edge 触屏）、`CptHawk/sc-telemetry-dash`、`HUANYING121/web-of-star-controller`、`Jordessey/SCTA`（Rust，串口驾驶舱仪表）、`jimbo0270/mobiLink`（Moza AMPCD）、`LogiC-LC/PilotDeck-Ulanzi`（Ulanzi，22 控件/8 语言）、`toluen-kodekrets/cockpit-kiosk`（浏览器版 StarDeck 键）、`tarsmahan26/wizardly-flight-deck`（Stream Dock VSD Craft）、`RogueTech1/starpanel-bridge`（ESP32/Arduino/DCSBIOSKit）、`SyrNitram/starcommand`、`CptHawk` 等。

**本类观察**：

- **单订阅、多设备**是星桥/StarDeck 一类项目的核心工程经验：一台设备只读流会造成重复连接与状态不一致，应该由一个连接任务扇出。StarHelm 目前是一体式桌面程序，若未来支持手机/第二屏，应复用同一个 gRPC 流，而不是每个窗口各连一次。
- **动作权限分层**很重要：手机/平板默认只读、逐设备授权、断开重连需重新授权（星桥、Helm）。StarHelm 若做远程端，不能只靠“同局域网”当作授权。
- **官方 StarDeck 已占据 Stream Deck 生态**，StarHelm 不必重复造硬件插件；更高性价比的路线是本地只读 Web API + OBS/浏览器，或让玩家用已有 StarDeck/星桥，StarHelm 专注仪表与悬浮窗。
- **许可证和商标风险**：官方 SDK 是 source-available，不是任意开源；第三方 fork（EdgeCockpit）都强调非官方/改名。StarHelm 已有自己的名字与美术，应继续保持独立命名，不把官方或社区项目名字放进 UI/图标。

<a id="s2-4"></a>
### 2.4 数据转发 / 桥接 / MQTT / Home Assistant / 导出（D，18 个）

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**jsenecal/sc-telemetry-bridge**](https://github.com/jsenecal/sc-telemetry-bridge) | Rust；官方 SDK crates（`sc-telemetry-client`、`field-catalog`、mock）；MQTT；Linux/Windows | 把 Alpha 5.0 遥测桥到 MQTT，供 Home Assistant/ESP32 触摸屏；SDK 作为 git submodule 并 pin 到与游戏匹配的 tag；用官方 mock 做测试；静态单文件发布（Linux musl、Windows 交叉编译）。**启发：以官方 crates + 官方 mock 为底座，版本可追溯；这是 StarHelm 做“外部集成”时最值得参考的工程结构。** |
| [**meitscha/SC-HA-Bridge**](https://github.com/meitscha/SC-HA-Bridge) | Rust + Tauri v2；gRPC；MQTT Auto-Discovery | 完整 5.0 gRPC 集成；传感器/二进制传感器/按钮/事件自动发现；**按 bridge/game/actor/vehicle 分层可用性主题**，下船时舰船实体自动 unavailable；可配置 500 ms 发布间隔与变化检测，防 20–30 Hz 流淹没 HA；动作冷却；自动找口令；还集成 HA Assist 语音。**启发：可用性/上下文建模与节流，比“把所有字段高频发出去”专业得多。** |
| [**toluen-kodekrets/cockpit2mqtt**](https://github.com/toluen-kodekrets/cockpit2mqtt) | Python；官方 SDK；MQTT Discovery；Home Assistant | 角色/舰船/位置/合同传感器 + 由动作驱动的按钮与开关；ESP32 小屏显示告警灯与警告数；用 HA MQTT discovery。**启发：把“读”和“写”在实体层面显式分开；按钮映射官方动作，不偷发键。** |
| [**PupFidget/SuitLink-2-MQTT**](https://github.com/PupFidget/SuitLink-2-MQTT) | Python（Windows Bridge + Home Assistant App）；SDK 5.0.4 | Windows 遥测桥 + HA App 两组件；Bridge→HA 使用 256-bit Bearer Token；HA 端 Lovelace 仪表；MQTT discovery；Windows 11。**启发：桥到 HA 的认证与组件拆分；相比直接把 MQTT broker 暴露给游戏 PC，更清晰。** |
| [**h0useRus/ScMon**](https://github.com/h0useRus/ScMon) | Rust；gRPC；本地 REST/OpenAPI 3.1；ScCoPilot 仪表 | 把遥测暴露成**本机 REST API**，供 Stream Deck、脚本、座舱、自建仪表使用；OpenAPI 3.1；Windows/Linux。**启发：StarHelm 若要被其他工具集成，一个本机只读 REST/SSE 接口比给每个工具发 SDK 更通用；但要注意认证与仅 loopback。** |
| [**scpages/telemetry**](https://github.com/scpages/telemetry) | C#；gRPC；HTTP 转发或内建 HTTP 服务器 | Integrator 采集、富化、转 JSON，可 POST 到任意 HTTP，也可自己当服务器供设备读取。**启发：“采集—富化—转发”职责分离；数据格式和传输解耦。** |
| [**dodoslavn/StarCitizen_Telemetry**](https://github.com/dodoslavn/StarCitizen_Telemetry) | C#/.NET；从 `StarCitizen.exe` 读 protobuf schema；手写 gRPC；HTTP POST | 极简托盘程序，零第三方依赖，先读 exe 内 schema 再解码，转发 JSON 到配置的 URL；端口 50051 示例。**启发：patch 后自适配 schema 思路很巧，但依赖可执行文件内部布局，官方无兼容承诺；StarHelm 应坚持官方 proto 与版本锁定，不把 exe 解析当主路径。** |
| [**wpueschel/sc-telemetry-exporter**](https://github.com/wpueschel/sc-telemetry-exporter) | Go；gRPC；Prometheus `/metrics` :9842 | 只调用 `TelemetryStream`，从不 `TriggerGameAction`；Grafana 仪表；测试于 Windows 5.0.205；`/metrics` 无认证是明确提醒。**启发：只读导出的边界和“指标端口不能默认裸奔”；StarHelm 若做导出，默认关闭并只监听本机。** |
| [**Shinigami92/sc-analytics**](https://github.com/Shinigami92/sc-analytics) | Rust；官方 SDK；Prometheus :9942；Grafana | 在两次 scrape 之间累计事件、活动时长、载具距离、量子旅行等；只读。**启发：仪表适合“即时值”，分析适合“区间聚合”；两种都在本机做，不要上传云端才算分析。** |
| [**notdevblue/sc-fleet-telemetry**](https://github.com/notdevblue/sc-fleet-telemetry) | Rust；SDK 5.0.4 submodule；设计/骨架 | 舰队实时广播：客户端读本地遥测并过滤上传，服务端按房间只分发最新字节，tickets 认证，适配器隔离。README 明确说 MVP 运行时尚不存在。**启发：舰队/多人共享的架构参考，但目前不是成熟产品；StarHelm 近期不必做。** |
| [**voidput/sc-telemetry**](https://github.com/voidput/sc-telemetry) | Python + FastAPI/SSE；gRPC；录制回放 | 客户端、文档、实时仪表与 FastAPI SSE；支持 LIMITED 写（白名单 `TriggerGameAction`）；从自己的 `StarCitizen.exe` 运行时提取 schema，按 build 缓存；支持 LIVE 4.10/PTU 5.0。**启发：文档/SSE/录制回放好，但 exe 提取 schema 属于高级且脆弱的路径，StarHelm 不必采用。** |
| [**Hexadian-Corporation/hexadian-telemetry-bridge**](https://github.com/Hexadian-Corporation/hexadian-telemetry-bridge) | Rust；本地 gRPC；Web 应用同机 | 只转发 Web 应用请求的字段，不处理/不存储/不上传出本机；设计阶段。**启发：最小数据面（least data）与“读而不存”。** |
| [**TheBanjolorian/7hills-link**](https://github.com/TheBanjolorian/7hills-link) | Python；gRPC + `Game.log` + 屏幕调试区；7Net 云 | 桌面客户端把本机遥测发到 7Net，手机/第二屏查看；用户按按钮才开启游戏遥测（写 user.cfg）；口令每 PC 生成；支持 Wine/Proton；精确位置可由屏幕调试区得到；从凭据管理器存账号密钥。**启发：云端共享/精确位置都带来隐私风险；若 StarHelm 做共享，必须默认关闭、预览、可撤回，且不能把口令上传。** |
| [**eggmastadev/wyvern-telemetry-client**](https://github.com/eggmastadev/wyvern-telemetry-client) | JavaScript；gRPC + 选定的 Game.log 事件；活动共享 | 活动期间 opt-in 分享；本地预览读数；用户手动开始/停止；更新检查但**不静默安装**；先展示将共享的内容。**启发：分享前预览、停止开关、非静默更新是 StarHelm 可借鉴的透明度做法。** |
| [**toluen-kodekrets/cockpit-kiosk**](https://github.com/toluen-kodekrets/cockpit-kiosk) | Rust；StarDeck 键的浏览器化；第二屏/HA | 把 StarDeck 插件键位搬到浏览器，供第二屏和 Home Assistant 场景。**启发：官方/社区插件的界面布局可以被本地 Web 复刻；许可证需注意。** |
| [**MrMaco/sc-cockpit-relay**](https://github.com/MrMaco/sc-cockpit-relay) | Python；遥测中继 | 描述很简短，定位为遥测中继。**启发：可作轻量桥接的对照，但成熟度未知。** |
| [**zolij/verse-data-gateway**](https://github.com/zolij/verse-data-gateway) | C#/.NET（据仓库目录）；gRPC → 本机手机/平板 MFD + 可选 WebSocket 聚合转发 | Windows 网关，将选定游戏数据变成可定制 MFD；可选向 WebSocket 接收端转发**单独选择、聚合后的**遥测；文档称 PTU 口令验证可用，但实际运行时兼容性尚未完全验证。**启发：默认只本地 MFD、转发单独 opt-in；把“采集”与“外发”拆开。** |
| [**srjwebster/tonight-telemetry**](https://github.com/srjwebster/tonight-telemetry) | Go；托盘；无 README 细读 | 把实时位置、CrimeStat、舰船、钱包、追踪合同共享给 Tonight。**启发：外部服务共享的典型；隐私边界要用户可控。** |

**本类观察**：

- 如果 StarHelm 要对外集成，推荐顺序是：**本机只读 HTTP/SSE（loopback）→ OBS 浏览器源 → MQTT/HA**。官方 SDK 只提供 Rust，但协议是标准 protobuf/gRPC，Python 侧用生成绑定同样可行；关键是 pin 版本与用官方 mock 做回归。
- **节流、变化检测、可用性建模**是 MQTT 类项目最有价值的技术点；直接转发 20 Hz 全量数据会让 HA/LLM/手机端过载。
- **无认证端口是常见坑**：Prometheus `/metrics`、HTTP 仪表如果监听 0.0.0.0 会暴露游戏状态甚至动作入口；至少仅 loopback + 可选 token。
- **云端共享默认关**的项目（Wyvern、Xingqiao 的静默检查更新）更值得学习；7hills 这类默认上传/精确位置的做法不适合作为 StarHelm 的默认设计。

<a id="s2-5"></a>
### 2.5 语音（E，6 个）

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**sammgelfond/citizen-telemetry-voices**](https://github.com/sammgelfond/citizen-telemetry-voices) | Python；Kokoro 离线语音模型；为 Citizen Telemetry 生成自定义语音 | 把主程序内置 49 句“Shields down / Fuel low / Quantum drive ready”扩展成用户自定义句；同一批音色；本地离线生成、一键加入主程序；模型约 206 MB 只下载一次；GPL-3.0。**启发：StarHelm 已有自定义文本+本机 TTS；可考虑“离线语音包/音色包”，但要注意模型体积、许可、首次下载与磁盘占用。** |
| [**JamieSandalls-PTS/helm-sc-console**](https://github.com/JamieSandalls-PTS/helm-sc-console) | JavaScript/Electron 类桌面；gRPC；离线语音 | 完整舰况控制台 + PTT 语音指令；**一次按键最多一个动作**；自毁/弹射/紧急撤离/抛弃货物需要再次点击，默认没有语音口令（除非用户自己加）；Whisper（内置小模型）或 Windows 离线识别；自带模拟器；动作最多“191”是作者在 5.0.4 观察值。**启发：PTT + 单次动作 + 危险动作禁用语音/二次确认，是语音动作的正确安全模型。** |
| [**meitscha/SC-Bordcomputer**](https://github.com/meitscha/SC-Bordcomputer) | Rust；gRPC；Windows 语音/Phonon 本地声音 | 从传感器/事件出发生成告警句；默认含地点/健康/口渴/导弹/受击/量子出发与到达；可组合文本与传感器值；托盘、可选自动更新。**启发：结构化“条件→句子”编辑比固定 16 条更灵活；StarHelm 可在不引入语音识别的前提下先做规则化播报。** |
| [**Skill2Cochon/Oracle**](https://github.com/Skill2Cochon/Oracle) | Windows；gRPC 20 Hz 语音/战术副驾；P2P 小队 | 法语语音副驾，定位 VoiceAttack 的替代；全息舰影、护盾、EVA、小队 overlay；作者所称低资源占用。**启发：语音副驾可以做“战术面板/队友状态”，但 StarHelm 近期不必扩展到 P2P/小队。** |
| [**RevvedUpVeteran/sc-telemetry-suite**](https://github.com/RevvedUpVeteran/sc-telemetry-suite) | 本地桥 + HUD + VoiceAttack 配置 + 键位 | 提供 `/api/va/readout/...` 让 VoiceAttack 查询航向/速度/飞行状态；修复 VoiceAttack 配置无效动作类型；Stream Deck 配置包。**启发：与 VoiceAttack 的“查询接口”集成很低成本，适合已有语音用户的习惯；但许可/署名要遵守。** |
| [**RavenVoiceLink/RavenVoiceLink.github.io**](https://github.com/RavenVoiceLink/RavenVoiceLink.github.io) | HTML 站点；语音控制/自适应键位/叠加 | 项目站点介绍语音控制、动态键位与遥测叠加；未见具体运行方式。**启发：语音+键位+overlay 的组合是社区长期方向。** |

> 另：`pinadesignjp/sc-telemetry` 的进近语音、`PhatBLOKE/Starboard` 的 TTS 告警、`Oracle`、`Xingqiao` 都是语音能力，但主分类不同。StarHelm v1.8.2 已有 16 条固定 TTS 告警；社区显示下一步可扩展的是**进近/低氧/辐射/预飞/自定义告警句**，而非立刻做“全双工 AI 语音”。

**本类观察**：

- 语音能力分三层：**TTS 播报**（最成熟、风险低）→ **PTT 语音指令**（一次按键一个动作，需离线识别和权限）→ **常驻监听/声纹/LLM 对话**（体验强但隐私、误识别、资源占用风险高）。StarHelm 可先做第一层扩展，第二层作为显式可选实验。
- **动作安全比识别率更重要**：Helm 把危险动作排除在语音之外，星桥把应急口令做成两句确认；StarHelm 如果加语音动作，必须复用官方白名单、单次触发、冷却、断线/切页取消。
- 语音模型（SenseVoice/Paraformer/Kokoro/Whisper）会增大安装包；StarHelm 现在依赖 Windows SAPI + 自定义本地命令是轻量方案，新增模型应做成可选下载/导入，而不是强制捆绑。

<a id="s2-6"></a>
### 2.6 日志 / 合约 / 任务 / 经济 / AI 工具（F，8 个）

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**theseuscz-cmyk/sc-telemetry**](https://github.com/theseuscz-cmyk/sc-telemetry) | Python；gRPC + `Game.log` | aUEC 余额/收支追踪：会话、按分区的交易、交易跑、精炼等；把遥测的钱包与日志事件合成“账本”。**启发：遥测只给当前余额，历史变化需要自己采样或读日志；做财务统计必须标注数据来源与时间。** |
| [**Kleon-KL/dsh-sc-telemetry**](https://github.com/Kleon-KL/dsh-sc-telemetry) | JS；DeepSeek Harness 插件；只读 gRPC | 侧栏 MFD、6 个仪表页；`sc_status`/`sc_live`/`sc_alerts`/`sc_record`/`sc_recap` 工具；gzip JSONL 录制；告警 0.5 s 去抖+回差；断线/换船/换座重置；同型号换船区分；明确从不调用 `TriggerGameAction`/不模拟键鼠、不上传。**启发：读取侧的工程细节（数据年龄、去抖、回差、重连重置、轨迹式记录）非常值得 StarHelm 的告警状态机参考；但 StarHelm 不应做“AI 可写动作”通路。** |
| [**ShipBit/wingman-star-citizen-data**](https://github.com/ShipBit/wingman-star-citizen-data) | Python；Game.log 规则、物品名、遥测数据 | Wingman AI Core 下载的数据仓库。**启发：LLM/AI 助手生态已经在消费遥测与日志；把规则/术语/字段做成显式数据资产，可减少硬编码。** |
| [**jasonfuchs/starcitizen-mcp**](https://github.com/jasonfuchs/starcitizen-mcp) | Rust；tonic/prost gRPC；rmcp（stdio MCP） | 把直播遥测和可触发动作暴露给 MCP 客户端（Pi、Claude Desktop、MCP Inspector 等）；源自 Yoyo 语音助手的遥测集成。**启发：MCP 可作未来“AI 问舰况”的接口，但暴露 `TriggerGameAction` 给模型会放大误触发风险；StarHelm 若做只能默认只读、动作需人工确认。** |
| [**eugenebednik/sc-blackbox-mcp**](https://github.com/eugenebednik/sc-blackbox-mcp) | Rust；MCP server/skill/指南 | 帮 AI 编程代理基于 CIG SDK 构建 Star Citizen 应用；不是运行时遥测客户端。**启发：项目提供“给编码代理的 SDK 知识包”，可参考其文档组织方式；不构成 StarHelm 功能需求。** |
| [**dnielsen1942/IrregularsToolkit**](https://github.com/dnielsen1942/IrregularsToolkit) | C#；`Game.log` + OCR + UEX | 桌面工具：日志驱动/OCR/UEX 数据，非纯遥测。**启发：OCR+日志只适合作为可选辅助，必须人工复核；StarHelm 目前仅扫描面板 OCR，边界更清楚。** |
| [**miumiult/sc-status-panel**](https://github.com/miumiult/sc-status-panel) | Python；仅 `Game.log` | 六张卡片 + 实时事件流；只读、不注入；双击即用。**启发：如果只做日志，也能服务一批用户；但不应把其称为遥测面板。** |
| [**apeirodev/Apeirogon-Logistics**](https://github.com/apeirodev/Apeirogon-Logistics) | Python；合约终端截图 + AI 助手（Claude/ChatGPT/Gemini/本地 LLM 等） | 货运规划：根据合约终端截图建议接哪些、如何堆叠、如何卸货；无需安装；适合“截图询问 AI”的工作流。**启发：明确不是遥测直读；如果 StarHelm 未来做货运助手，最好用离线规则/可选 AI，不要假装实时数据。** |

**本类观察**：

- `Game.log` 的强项是**事件与历史**（装备、钱包交易、任务动态、击杀、地点），官方遥测的强项是**实时状态**（舰况、飞行、体征、量子、追踪合同）。两者互补，但来源必须分别标注。
- 社区在“合约/任务”上的需求集中在：追踪合同详情、任务动态、战斗记录、会话收益、飞行日志、舰船档案/装备核验。StarHelm 已有追踪合同缓存与扫描/采矿辅助，若再加“本地飞行日志/复盘”，应优先用遥测快照 + 可选日志，而不是只靠文本日志猜。
- **AI 集成**在 2026 年明显增多（MCP、技能、日志数据包、截图代理）。对 StarHelm 最稳妥的定位是：**只读、本地、用户主动提问**；不要默认把遥测/口令交给云端或让模型自动触发动作。

<a id="s2-7"></a>
### 2.7 模拟器 / 录制回放 / 测试（G，3 个）

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**dembadger/star-citizen-telemetry-simulator**](https://github.com/dembadger/star-citizen-telemetry-simulator) | C#/.NET 10；在 `127.0.0.1:2942` 提供合成 gRPC 帧 | 可切换步行/EVA/舰船与厂商/型号；`ships.json` 扩展船队；可注入高辐射、醉酒、低气压/低重力、缺失字段；可“Exercise all fields”覆盖已知全字段；钱包、地点、司法、量子、事件可改；支持无头与 `--parity-log` 自动化。**启发：这是 StarHelm 做 UI/告警/边界测试时最有参考价值的社区工具；但模拟器必须独立于正式运行，绝不能成为无声回退。** |
| [**Strenky/sc-telemetry-panel**](https://github.com/Strenky/sc-telemetry-panel) | Python Docker 桥；iPad 触屏；gRPC | 测试桥在未连游戏时回退 mock，面板徽标始终显示当前是 live 还是 mock；Docker compose 一键跑。**启发：“徽标显示 live/mock”是比静默回退好得多的设计；StarHelm 的更严格做法应是：正式版根本不回退，模拟仅测试构建。** |
| [**bastianh/sc-blackbox**](https://github.com/bastianh/sc-blackbox) | Rust；官方 SDK；gRPC 录制/回放 | 录制自己的遥测流，用独立回放服务器让应用“像连真实游戏一样”连接；时间线、书签、图表、帧检查器；明确提醒录制包含玩家姓名/位置/余额，需自行脱敏。**启发：回归测试、bug 复现、UI 性能测试的极佳材料；录制文件要视为敏感数据。** |

> 官方 SDK 自带 `sc-telemetry-mock`（可回放 capture、模拟失败），并支持 `capture` 录帧；社区 simulator/blackbox 与官方 mock 是同一类需求的不同实现。**StarHelm 应优先用官方 mock + 自己的最小测试帧；不要开发“自动演示/回退”作为正式产品行为。**

<a id="s2-8"></a>
### 2.8 SDK / 协议 / 语言绑定 / 开发资料（H，8 个）

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**ROBdk97/star-citizen-local-telemetry**](https://github.com/ROBdk97/star-citizen-local-telemetry) | C#；本地 gRPC；NuGet `ROBdk97.ScLocalTelemetry` | 非官方 .NET 库：把载具/武器/角色/事件流成 C# record；支持发现与触发动作；目标 .NET Standard 2.1/.NET 10/.NET 11；强调查阅开发者条款/玩家主动请求。被多个面板/插件使用（如 dashboard_sc、Klauensprung HUD）。**启发：C# 生态有可复用的非官方库；StarHelm 若不是 C#，不必引入，但可参考其 API 分期（流/动作/字段类型）。** |
| [**Wild-Knight-Squadron/sc-telemetry**](https://github.com/Wild-Knight-Squadron/sc-telemetry) | Python；本地 gRPC | 非官方 Python 客户端（早期开发）。**启发：Python 社区客户端存在，但 StarHelm 直接用官方 proto 生成绑定更可控。** |
| [**zoomphoto/Star-Citizen-Telemetry**](https://github.com/zoomphoto/Star-Citizen-Telemetry) | Python；gRPC；从 `StarCitizen.exe` 提取 proto | Python 客户端 + protobuf 提取器；使用 `grpc.client.server.port = 50051` 等旧式配置示例。**启发：历史/版本适配资料；官方 5.0 的端口与口令以官方文档为准，不照抄旧 cfg。** |
| [**voidput/sc-telemetry**](https://github.com/voidput/sc-telemetry) | Python；FastAPI/SSE；schema 运行时提取 | 另有较完整的 API 规范/字段表/发现笔记，支持录制回放；见 2.4。**启发：好文档能显著降低接入成本；StarHelm 若要公开“遥测字段语义/来源”，是好的产品资产。** |
| [**dodoslavn/StarCitizen_Telemetry**](https://github.com/dodoslavn/StarCitizen_Telemetry) | C#；exe 提取 schema；手写 gRPC；HTTP JSON | 零第三方依赖的转发器；见 2.4。**启发：补丁适应性 vs 脆弱性/许可证风险的权衡。** |
| [**Moonded/Star-Citizen-Telemetry-Proto-Files**](https://github.com/Moonded/Star-Citizen-Telemetry-Proto-Files) | TypeScript；各版本 proto；自动 diff | 列出各版本 telemetry proto，并在新 proto 出现时自动与上一版 diff；生成器来自 Purzifal/sc_make_proto。**启发：版本差异追踪是兼容性测试的关键；StarHelm 可维护“支持版本 → proto/字段”的兼容表。** |
| [**magmahindenburg/StarCitizenTelemetry**](https://github.com/magmahindenburg/StarCitizenTelemetry) | 文档/Proto；5.0 PTU 逆向笔记 | 记录服务端点、gRPC `h2c`、protobuf、动作过滤（如武器动作被排除）等观察；有一个 `proto` 目录。**启发：历史资料可用于交叉验证，但必须明确“观察/推断”，不能替代官方规范。** |
| [**eugenebednik/sc-blackbox-mcp**](https://github.com/eugenebednik/sc-blackbox-mcp) | Rust；MCP + skill + 文档 | 给 AI 编码代理的“如何基于 CIG SDK 构建应用”知识包；含迁移/验证指南。**启发：对贡献者体验有价值；不是 StarHelm 的运行时依赖。** |

**同类/补充**：`NoNaNelson/StarCitizenTelemetryServerExample`（Python，5.0 PTU 服务器示例）、`greenygh0st/sc-telemetry`（Python 示例/信息）、`scpages/telemetry`（C#，见 2.4）、`zoomphoto`、`Moonded`、`magmahindenburg` 都是“协议资料/绑定”而非完整应用。

**本类观察**：

- 官方只提供 **Rust** SDK；C#/Python/Go/JS 的客户端均为社区维护。协议本身是标准 protobuf/gRPC，但**认证 metadata（Bearer passphrase）、字段 presence、版本变化**要自己正确处理。
- 一些项目通过读取 `StarCitizen.exe` 自动提取 schema 来抵御补丁，这在技术上很聪明但**不在官方支持范围、可能涉及许可证/条款风险**；StarHelm 应继续以官方 proto + 固定 SDK 版本为准。
- 若 StarHelm 想扩大贡献者，公开“字段到 UI 的映射 + 数据来源 + 已知边界”的开发者文档会很有价值；这比开放内部代码更重要。

<a id="s2-9"></a>
### 2.9 力反馈（FFB）/ 触觉 / SimHub（I，8 个）

> 重要前提：官方开发者文档在核对日（2026-12-30）的 Telemetry API 表格中把 `force_feedback` 标为 **“Not filled yet”**（尚未填充）；SDK 的 `ForceFeedbackFrame` message 虽存在（角/线性反馈、gunfire、stick_shaker），但不能假定运行时一定有数据。社区 FFB 项目大多用飞行仪表（G 值、速度、大气密度、boost、告警）**合成**力反馈，或针对较早构建/自有硬件做映射。

| 项目 | 技术栈 / 数据源 | 亮点与对 StarHelm 的启发 |
|---|---|---|
| [**sharxbyte/star-citizen-gforce-ffb**](https://github.com/sharxbyte/star-citizen-gforce-ffb) | Python；gRPC；HID PID | 按 G 值用对数曲线调整 HID PID **Device Gain**（固件总增益），不注入游戏；适用于任意 HID PID FFB 设备；离开舰船/退出恢复满增益；测试于 SideWinder FFB2 + LIVE 4.10.3。**启发：最克制的 FFB 形态——只改现有 FFB 强度，不假装有完整触觉遥测。** |
| [**sharxbyte/SC_FFB_FX**](https://github.com/sharxbyte/SC_FFB_FX) | Python；gRPC；FFB/SimHub | G 值缩放、开火后坐（按武器大小/数量）、导弹发射、受击、坠毁/爆炸、5.0+ stick shaker 通道；可把效果送 SimHub 低音震子；README 记录了 2026-11 时某些 5.0 PTU 构建未启动 telemetry server。**启发：效果映射可参考；但 StarHelm 不应依赖 `force_feedback` 字段做承诺。** |
| [**CitizenFFB/CitizenFFB**](https://github.com/CitizenFFB/CitizenFFB) | C#；MOZA AB6；DirectInput | 18 个可独立调的效果（摩擦/阻尼/弹簧/气流/boost/开火/失速/起落架/量子/受击等）+ 可选 RGB；281 个 class/variant 映射到 4 种尺寸档案；离线预览不同舰型/大气密度。**启发：舰型/尺寸档案与“按状态变化而非每帧噪声”的效果编排；StarHelm 若做 FFB 应作为独立可选模块。** |
| [**pinadesignjp/starcitizen-moza-ffb**](https://github.com/pinadesignjp/starcitizen-moza-ffb) | Python；MOZA AB6；gRPC | 起落架收放、触地（按下沉率）、VTOL 过渡、贴地悬停的发动机/风道震动、boost、加速惯性；按船学习起落架行程时间。**启发：用状态机/时间序列推导效果；学习型时序必须可回退。** |
| [**Subs-Curated-Bindings/SC-FFB**](https://github.com/Subs-Curated-Bindings/SC-FFB) | JavaScript；MOZA AB6 | 只读遥测生成弹簧、G 值、boost、推力、大气抖动、开火、受击、导弹告警；5.0 版本需要读取口令，作者说明仍在测试。**启发：只读遥测生成触觉是社区主流；StarHelm 暂不需要。** |
| [**L0ngh0st/sc-telemetry-for-simhub**](https://github.com/L0ngh0st/sc-telemetry-for-simhub) | Python；SimHub bridge/plugin；gRPC | HUD、LED 灯带、低音震子；SimHub 通过插件驱动硬件；自带 demo。**启发：SimHub 是触觉/灯光的成熟生态；若要支持，做桥插件比自写驱动更现实。** |
| [**Purzifal/star_telemetry_simhub**](https://github.com/Purzifal/star_telemetry_simhub) | C#；SimHub External Sim Integration | 345 个 readings；只读；SimHub 在游戏更新出现新字段时自动显示；有更新检查。**启发：声明“读数由 schema 驱动自动增长”是一种降低维护成本的产品设计。** |
| [**BearFighter/cockpit-citizen**](https://github.com/BearFighter/cockpit-citizen) | Python；gRPC；FFB/输入合并 | 脚手架阶段：遥测驱动 FFB、物理输入合并到虚拟设备、按场景切配置，未来运动模拟输出。**启发：方向完整但成熟度低，不构成 StarHelm 依赖。** |

**本类观察**：FFB/触觉是社区里“技术含量高、硬件依赖强、兼容承诺弱”的分支。StarHelm 可观察但不必在近期投入；如果未来做，应坚持：独立可选模块、仅用已证实有数据的字段、画面/语音不依赖 FFB、硬件断开自动恢复安全状态。

<a id="s2-10"></a>
### 2.10 旁支项目与边界案例（J，7 个）

| 项目 | 为什么列为旁支 | 对 StarHelm 的提醒 |
|---|---|---|
| [**muchimi/JoystickGremlinEx**](https://github.com/muchimi/JoystickGremlinEx) | 通用 HOTAS/摇杆重映射，含语音、触摸、XInput/DInput、OSC、虚拟摇杆；遥测只是“输入之一”。快照星数 138，不能当作“遥测项目热度”。 | 不要把“Star Citizen”关键词命中的通用工具当成遥测直接竞品。 |
| [**raidoudou/star-citizen-rpc**](https://github.com/raidoudou/star-citizen-rpc) | Game.log + 遥测的 Discord Rich Presence（开发中）。 | 社交状态是轻量插件场景，但不能替代真实数据源标注。 |
| [**Lordkoii/Cosmic-Pulse**](https://github.com/Lordkoii/Cosmic-Pulse) | 性能/可靠性取证，私有 alpha，非游戏遥测。 | 区分“客户端性能遥测”和“游戏状态遥测”。 |
| [**clem176/sc-cockpit-companion-releases**](https://github.com/clem176/sc-cockpit-companion-releases) | 仅安装包/更新发布仓库，无源码可审。 | 社区项目常有“发布仓库 + 主程序不公开”的情况；不要把它当可复用代码源。 |
| [**Garulf/star-presence**](https://github.com/Garulf/star-presence) | 两行 Discord Rich Presence 编辑器（舰船/地点）。 | 价值在社交/沉浸，不在遥测。 |
| [**Slipknut/sc-telemetry**](https://github.com/Slipknut/sc-telemetry) | 把 MangoHud 捕获日志变成性能仪表；非游戏遥测。 | 名称都叫 telemetry，但数据源完全不同。 |
| [**Sokren/wingrock**](https://github.com/Sokren/wingrock) | SC Telemetry Deck 的采矿伴生插件；输入矿石质量/抗性，使用**社区拟合公式**，作者明确说不是官方公式。 | 与 StarHelm 的矿头助手类似：公式是社区拟合、结果可错，必须标“参考/非官方”。 |

<a id="s3"></a>
## 3. 星桥专项对照

> 项目：**[Geang-yy/xingqiao-star-citizen-panel](https://github.com/Geang-yy/xingqiao-star-citizen-panel)**  
> 定位：非官方社区工具，Windows x64，Python 3.12 便携版，中文多屏控制中心，主要面向妙联宝（MiraBox）Stream Dock 系列；本地 README 版本 **v2.0.0**（git 提交 2026-12-22），快照星数 1（2026-12-23，仅作参考）。  
> 声明：与 RSI/Cloud Imperium Games 无隶属关系、未获背书；仅限免费非商业分享；使用官方 SDK 5.0.4 的协议与动作定义，并保留官方/第三方许可声明。

<a id="s3-1"></a>
### 3.1 身份与架构

- **技术**：自带 Python 3.12、Pillow、grpcio、protobuf、Tcl/Tk；使用 MiraBox StreamDock Device SDK；本地浏览器通过 Edge/Chrome 显示 MFD（电脑仪表）；控制中心是桌面窗口/托盘程序。
- **数据流**：游戏 `TelemetryStream` → 本机订阅 → 解码/状态机 → 分发给控制中心、电脑仪表、手机/平板、多台 Stream Dock；动作经一个共享动作通道，走官方 `ListTriggerableActions`/`TriggerGameAction`。
- **多设备**：不同型号甚至同型号多台可同时运行，**共用一条本机遥测订阅和一个动作通道**；逐台独立布局、按键路由、状态、画面缓存、图标目录与配置。热插拔只影响单台；设备身份用序列号/USB 端口路径的短哈希，重启后恢复命名/模式。
- **凭据**：游戏遥测口令通过“连接代码”对话框输入，经当前 Windows 用户 **DPAPI** 保护存到 `%LOCALAPPDATA%\XingQiaoPanel\share\connection.dat`；`hub_config.json` 不保存口令/密钥；UI 只提示这是遥测口令，不是 RSI 账号密码。
- **权限**：默认只读；手机/平板局域网共享默认关闭，开启后默认只读，需要逐设备在电脑端核对 IP 后“允许操作”；断开重连需重新授权；HTTP 未加密，仅限可信内网。
- **对 StarHelm 的启发**：单订阅/多设备扇出、DPAPI、默认只读、逐设备授权，都是值得借鉴的架构/安全做法。StarHelm 目前单机单用户，若未来做多端，可以复用这些原则，而不必复制妙联宝硬件支持。

<a id="s3-2"></a>
### 3.2 语音副驾驶

| 项目 | 星桥 v2.0.0 的具体做法 |
|---|---|
| 规模 | **444 条口令，分为 150 组**（README 自述）；普通动作/查询可各加最多 5 个自定义说法，每个 2–14 个汉字；应急和确认不能改名。 |
| 触发方式 | 唤醒词（默认“星桥”，可设置 2–8 个汉字，允许同音“新桥”）、**按住右 Ctrl 约半秒**、连续识别；后两种省略唤醒词。称呼和指令一句话说完；播报结束后再说下一句。 |
| 语音识别 | 默认 **SenseVoice Small · CPU**（本地离线）；完整资源可用时可选 Paraformer；没有离线模型时可手动选 Windows 中文识别（已安装系统引擎时）；声纹启用后必须有离线模型。识别失败/听不清/口令不匹配/声纹拒绝时不换模型重试。 |
| 声纹 | **CAM++** 声纹验证（可选，默认不开启）；录入五句；每条口令单独验证；失败不发送；作者明确声纹不能防录音回放/模仿，建议先演练。 |
| 语音合成/提醒 | 使用 Windows PowerShell、桌面中文朗读声音和默认音频设备；支持导航语音（单独控制、可选音色）；自动提醒可分离控制（导弹、受击、接近、低空起落架、船体、护盾、燃料、反制弹药、量子结束、着陆等）；最近匹配/提醒仅驻留内存，不保存录音。 |
| 安全 | 区分“语音演练”和“实飞指令”；演练只检查识别、不向游戏发送动作，但状态查询/自动提醒仍用真实遥测；应急口令（自毁、弹射、紧急撤离、抛弃易爆货物）需**两句匹配**（“准备弹射”→“确认弹射”）且 9 秒内；说“取消”只取消待确认，不撤回已发操作；断线/换船/离座/其他已识别口令/超时取消。 |
| 作用域 | 作者明确：仅玩家主动点按/说出匹配口令后，通过官方白名单执行单次操作；不自动飞行/瞄准/开火，不注入按键。 |

**对 StarHelm 的启发/风险**：

- 星桥把语音从“TTS 告警”扩展成“命令 + 查询 + 复核 + 演练”，这是 StarHelm 当前 16 条固定告警之外最明显的功能差距；但它的识别/声纹/离线模型复杂度远高于 StarHelm 现有 SAPI 方案。
- **最值得先抄的是安全流程**：演练/实飞分离、危险动作两句确认、取消条件（断线/换船/离座/超时/其他命令）、每条口令单独声纹验证。StarHelm 若加语音指令，应先做 PTT（避免常驻监听）和只读查询，再考虑写动作。
- **不必抄的**：常驻唤醒词可能带来隐私与误触发成本；CAM++ 声纹对普通玩家不是必需；离线模型体积/许可证/中英文覆盖需要单独评估。
- 星桥语音口令是“精确匹配/完整口令”，不走 AI 猜测；这比把语音交给 LLM 自动理解更可控。StarHelm 也应坚持“匹配到明确命令才执行”。

<a id="s3-3"></a>
### 3.3 按键、舱门与安全动作

- **按键规模**：电脑触摸屏/平板/手机“操控台”有 9 组（常用/飞行/能源/战术/通讯/人物/作业/社交/应急），**119 个候选键，含 34 个表情**；可自定义常用页（最多 45 个，增删/移动/加宽）。电脑布局保存在本机个人目录，移动端保存在当前浏览器/地址下，可能随地址/端口变化丢失。
- **实体面板**：支持 293V2、293V3、293s、293s V3、M18、M3、N1（15 主键）、Mini/N3/K1 Pro（6 键）、XL（32 键）、H1 Pro（12 键，仅单页常用）等；**只有 293V2 做实物行序校准**，其他型号建议先跑“检查按键方向”。妙联宝的旋钮/副屏/触条/拨杆不发送动作；N4/N4 Pro 暂不支持；不支持 Elgato 硬件。
- **舱门/门锁**：`app/scripts/mk2_pages.py`、`deck_panel.py` 等把 `VehicleDoorState` 的 `open_state` / `lock_state` 映射为门状态；动作候选包括 `v_toggle_all_doors`、`v_toggle_all_doorlocks`、`v_lock_all_doors`、`v_unlock_all_doors`、`v_toggle_all_portlocks`（以及官方动作列表中的其他门控动作）。语音词例如“打开舱门/关闭舱门/锁定舱门/解锁舱门”。动作仍须先通过游戏运行时白名单；当前页/飞船状态不符时不发送。
- **危险动作**：电脑触控/实体面板同一屏先点一次进入“已锁/确认?”，约半秒后、首次点按起 4 秒内再按同一键才发送；切页、失去授权、遥测失效取消；模式选择“单页常用”默认不自动填充危险动作。应急组保留自毁、弹射、紧急撤离、抛弃易爆货物。
- **按键安全规则**：未连接、数据过期（5 秒）、动作不在游戏白名单、当前页已变、缺少飞船数据时不发送；断线/重连/跨页丢弃旧事件；未授权绝不显示“成功”；长按/按住类动作在松开时按实际物理时长发送一次 `hold_ms`（最长 10 秒）；“已发送”只代表指令已发出，不等同游戏状态已变。
- **反馈**：表情等动作有真实回执（约 1.5 秒；已发送/不支持/冷却中/未授权/未连接/超时等）；官方动作列表与当前状态共同决定可用。
- **对 StarHelm 的启发**：

  - 星桥的“多种失败状态不发送 + 回执分类”比 StarHelm 简单“已发送/冷却中/不支持/不可用”更细；可在 StarHelm 的按钮提示中保留“已发送，等待游戏确认”的语义，避免把发送当成功。
  - 危险动作二次确认与 4 秒窗口值得借鉴；StarHelm 目前的表情/扫描按钮多是低风险，但若未来加入自毁/弹射等，必须做同等确认。
  - `hold_ms` 应在松开时按实际按住时长提交一次，不要循环发送；这与官方“按压/最长 10 秒”的约束一致。
  - 页面切换/断线/换船取消待确认与释放状态，适合 StarHelm 的页签/场景切换架构。

<a id="s3-4"></a>
### 3.4 悬浮窗与屏幕随动

- **星桥没有通用遥测悬浮窗**。它的“电脑仪表 MFD”是 Edge/Chrome 显示的本机网页/窗口，不是游戏上方透明叠加；控制中心是普通桌面窗口。唯一与“悬浮/叠加”相关的是可选的 **“量子 HUD 箭头”**（README 与源码 `app/scripts/quantum_hud.py`）。
- **量子 HUD 箭头**：
  - 用途：实时飞行导航时，在游戏视野内显示“下一跳”方向的开口准星/箭头；目标出屏时显示方向箭头。
  - 实现：原生 Win32 **layered popup**，预乘 alpha 图标原子更新；不抢焦点/被动显示；只在选定的原生游戏窗口位于前台、非最小化、可见时显示；预览、量子飞行中、位置失效或游戏不在前台时隐藏。
  - 位置/方向来源：从游戏右上角调试区（需 `r_displayinfo 3`）**屏幕读取最多 680×400 像素**，结合镜头/朝向/视角读数和导航目标计算；不是官方遥测的连续坐标。
  - 菜单/窗口守卫：若窗口尺寸/位置变化、游戏不在前台或读数不完整，会隐藏；README 说明“镜头方向不一定等于船头方向”。
- **与 StarHelm 对比**：StarHelm v1.8.2 的悬浮窗是**16 项真实遥测**（生命、血氧、食物、水分、药物等级、心率、体温、航速、氢/量子燃料、加力余量、过载 G、船体、护盾、位置、司法管辖）的自定义置顶/鼠标穿透/拖动锁定窗口；星桥的是导航方向箭头，不是状态仪表。**StarHelm 在“通用遥测悬浮窗”上明显更强，星桥在“游戏内导航箭头”上有可借鉴的自动隐藏/前台守卫/屏幕读取边界。**
- **屏幕读取的启发与风险**：星桥把屏幕读取限制在调试区并本机处理，不保存、不上传；这是在官方遥测没有连续坐标时的一种补充。StarHelm 的星图目前用“遥测位置层级 + 跃迁距离/ETA 插值”，并明确标注“估算”，这条路线比常驻屏幕读取更稳定、侵入性更低；应继续保持不把屏幕读取做成默认能力。

<a id="s3-5"></a>
### 3.5 其他能力、更新与许可

- **导航/星图**：静态地图、分区图、城市交通、空间站、星图/星球、航线规划；支持 Stanton/Pyro/Nyx；位置可来自遥测层级或屏幕随动；导航资源 AES-256-GCM 加密并校验完整性，导航原稿/生成器不公开。**启发：地图作为静态参考时，要像星桥一样写清“不是实时坐标/不代表动态障碍”；StarHelm 已用社区公开星图并标注坐标是节点坐标，应保留。**
- **任务与战斗日志**：读取本机 `Game.log`（中文任务通知适配），显示当前目标/任务动态/战斗记录；仅本机保存摘要，不把原始日志/角色编号发给配对设备；最近 24 条任务动态、32 条飞船摧毁记录。**启发：多端共享时只发摘要、不发原始日志/标识符，值得 StarHelm 未来做多端时参照。**
- **飞船档案/装船核验/装备保险**：通过日志匹配实体、比对驾驶座遥测武器清单；区分“日志中的请求”与“游戏真实状态”；没有记录不证明没有/为空；仅本机。**启发：这是“多源推断”的优秀边界说明；StarHelm 若做装备/采矿档案，应同样区分“遥测确认”“日志记录”“用户输入”。**
- **复盘/记录**：本机保存飞行/生命/合约摘要；可暂停/清空；最多 96 份档案、每份最多 32 次请求；配对设备只能查看当前实时/摘要，不能管理档案。**启发：把日志/复盘做为本地隐私资产，并提供清空与权限隔离。**
- **更新**：自动检查更新可关闭；每天最多一次请求 GitHub 最新正式版信息；不发送连接代码/坐标/游戏画面；**不自动安装**。**启发：这是 StarHelm “无法直连 GitHub”更新的重要参考——检查频率、可关闭、只 check 不静默安装。**
- **许可/来源**：包含官方 SDK/StarDeck 的许可与第三方声明；StreamDock 为 MIT；明确无官方图标/模型/贴图；官方 profile 布局/字段/动作定义被参考并汉化/独立绘制。**启发：如果 StarHelm 借用星桥的 UI 结构/字段表，要注意其声明与官方素材许可；只借鉴概念，不直接复制其代码/美术/官方 profile 资源。星桥本身不是 GPL 通用开源；其分发许可与第三方声明要逐项读。**

<a id="s3-6"></a>
### 3.6 与 StarHelm 的逐项对照

> StarHelm 列只依据 v1.8.2 README；未列出的能力不代表一定没有，只代表 README 未描述。

| 能力 | 星桥 v2.0.0 | StarHelm v1.8.2（README） | 启发 |
|---|---|---|---|
| 实时数据源 | 官方 5.0.4 gRPC；本机 `127.0.0.1:2942` | 官方 5.0 gRPC；`127.0.0.1:2942`；SDK 5.0 协议 | 两者同源；StarHelm 可继续关注 SDK 5.0.5 的重连/保活修复 |
| 语音告警 | Windows TTS；多种自动提醒（导弹/受击/低氧等） | 16 条可自定义 TTS 告警；SAPI 或本地 TTS 命令 | StarHelm 可先扩充告警规则/进近高度，再做语音识别 |
| 语音指令 | 444 条/150 组；唤醒词/按住右 Ctrl/连续；SenseVoice/Paraformer；CAM++ 可选声纹；危险两句确认 | README 未描述语音指令（只有告警 TTS） | 若做，优先 PTT + 只读查询 + 危险动作禁语音/二次确认 |
| 多端 | 多台妙联宝 Stream Dock、电脑触屏、手机/平板（LAN，默认只读） | 桌面 Qt + 悬浮窗；README 未描述手机/平板/Stream Deck | StarHelm 可做“可选本机 Web 只读面板”，不必做硬件插件 |
| 悬浮窗 | 仅“量子 HUD 箭头”（导航方向，屏幕读取） | 16 项真实遥测；置顶/穿透/拖动锁定；只在真实帧时显示 | StarHelm 更强；可借鉴星桥的前台守卫/自动隐藏 |
| 舱门/按键 | 119 键含 34 表情；多型号 Stream Dock；门锁/舱门动作；危险确认；hold_ms；回执 | 34 个表情 + 扫描/飞行等官方动作按钮；白名单；hold_ms=0；未描述危险动作二次确认 | 若 StarHelm 扩到舱门/危险动作，加入二次确认与更细回执 |
| 数据边界 | 遥测 + 屏幕调试区 + Game.log；明确标注 | 遥测 + 星图社区数据 + 扫描面板 OCR；明确区分 | 两者都应坚持“非遥测数据不当遥测展示” |
| 隐私/凭据 | DPAPI；默认只读；LAN 显式开启；不自动安装更新 | 只读 `attributes.xml` 发现口令；本机；悬浮窗不回传 | StarHelm README 未展开口令存储方式；建议审计是否采用 DPAPI/凭据保护，并核对更新安全 |
| 更新 | GitHub 每日最多一次检查；不自动安装 | GitHub Releases（README） | StarHelm 需考虑 GitHub 不可达时的镜像/离线更新 |

<a id="s4"></a>
## 4. CIG 官方遥测体系与发布物

<a id="s4-1"></a>
### 4.1 官方体系组成

官方不是“一个 SDK”，而是一套从游戏内服务到消费工具的完整链路，核对日可确认的组成如下：

| 层级 | 官方物 | 核对到的范围/事实 |
|---|---|---|
| 游戏内服务 | `GameTelemetryService`（`sc.game.telemetry.v1`） | 游戏客户端本机 gRPC；默认关闭；开启后默认 `127.0.0.1:2942`；默认约 20 Hz（`stream.interval.ms=50`）；每个调用需 `authorization: Bearer <passphrase>`；Local Services Access 默认 Local Only；可改端口/外网可连，但连接不加密。 |
| RPC | `TelemetryStream`、`ListTriggerableActions`、`TriggerGameAction` | 前两者只读/枚举；后者触发或按住（`hold_ms`，最长 10 秒），只在 Game Telemetry Actions 开启时可用；运行时返回状态，重复同动作 200 ms 内/按住中可能被限流，菜单/过场等可能被过滤。 |
| 协议 | `api.proto`、`types.proto` | 本地 SDK 5.0.4: 帧含 `header`、`game`、`vehicle`、`weapons`、`turret`、`actor`、`events`、`force_feedback`，除 header/game 外按玩家状态可选；`header.sequence` 逐帧 +1，可检测断流；`ActorContract.details` 每个 revision 只发一次；`actor` 缺失表示无玩家（主菜单），不是断线。 |
| 字段显示定义 | `crates/sc-field-catalog/fields.toml` | 本地 SDK 5.0.4 快照中 **139 个 `[[field]]`**；统一字段 id、标签、单位、范围、显示规则、ReadOnly/Toggle 映射；StarDeck 与 Viewer 共用，避免同一个值显示不一致。 |
| SDK Rust crates | `sc-telemetry-proto`、`sc-telemetry-client`、`sc-telemetry-mock`、`sc-field-catalog` | 4 个 crate；已生成 protobuf 类型、客户端流/重连/动作、模拟服务器（可回放 capture、模拟失败）、字段目录。crates 不在 crates.io，需按 git tag pin（例 `sc-5.0.0`）。 |
| 官方 Viewer | `tools/telemetry-viewer`；发布包内 `bin/telemetry-viewer.exe` | Tauri 2、Rust + TypeScript；Dashboard（仪表）+ Raw Data（原始字段与图表）；也能触发动作；也是参考客户端。Windows 需要 WebView2；发布 ZIP 内提供可执行文件。 |
| 官方 mock | `sc-telemetry-mock`；StarDeck 也有自己的 fake server | 用假游戏服务器/回放测试，不依赖真实游戏；StarDeck README 还提供 `capture` 录制与 `deckview` 浏览器演示。 |
| 官方 StarDeck | `sc-stardeck-plugin`；Elgato Marketplace | Rust Stream Deck 插件；键/旋钮/触条显示遥测并触发动作；多型号 profile 与自动页切换；本地 loopback，无服务器/账号；状态 OFFLINE/STALE/红 tint；有 demo “Fake data”模式和 `deckview` 浏览器演示。 |
| 文档/入口 | `developers.robertsspaceindustries.com/sc/sdk/5.0.0/`、`/resources/` | SDK 概述、Telemetry API、Downloads、API Reference、Resources；StarDeck 页面/Features/Options/Changelog；下载和 GitHub 链接。 |
| 公告/分发 | Comm-Link、Elgato/Corsair 文章、Elgato Marketplace、GitHub Releases | 官方公告《Introducing Telemetry & StarDeck》；Elgato 官方介绍确认与 CIG 合作；GitHub Release ZIP + SHA256SUMS。 |

**Rust crates 的职责**（来自官方 `docs/rust-crates.md`）：

| crate | 用途 |
|---|---|
| `sc-telemetry-proto` | protobuf 生成的消息类型与 gRPC 客户端；其他 crate 的基础 |
| `sc-telemetry-client` | 用口令连接、取流、重连、触发动作；`GameTask::reconnect_now`、`Dial::fast_until` 等可用于 5.0.5 的连接优化 |
| `sc-field-catalog` | 读取字段值并按 label/单位/限制/显示规则格式化；与 Viewer、StarDeck 共用 |
| `sc-telemetry-mock` | 无游戏测试：假服务器、回放、故障模拟 |

<a id="s4-2"></a>
### 4.2 官方仓库与 Release 在线核对

**组织与仓库（2026-12-30 在线读取）**：

| 仓库 | 描述/语言 | 创建时间 | Stars / Forks（在线瞬时） | 最新 Release | 结论 |
|---|---|---|---:|---|---|
| [cig-oss/starcitizen-sdk](https://github.com/cig-oss/starcitizen-sdk) | Star Citizen SDK；Rust；`fork=false`；创建的公开仓库 | 2026-12-18T02:30:32Z | 127 / 19 | **sc-5.0.5**（2026-12-28T02:15:37Z UTC） | 官方 SDK、proto、Viewer、mock、字段目录 |
| [cig-oss/sc-stardeck-plugin](https://github.com/cig-oss/sc-stardeck-plugin) | Star Citizen StreamDeck Plugin；Rust；`fork=false` | 2026-12-18T02:31:02Z | 200 / 41 | **v1.0.1**（最新非预发布）；另外 **v1.1.0-beta.1**（2026-12-28T23:36:29Z UTC，prerelease） | 官方 Stream Deck 插件源码 |

> 组织 `public_repos=2`；GitHub 页面显示为已验证的 Cloud Imperium Games 组织。Stars/Forks 为 2026-12-30 抓取瞬时值；下载数与星数会变，不应当作质量结论。

**SDK Release 列表核对**（GitHub API，UTC）：

| Release tag | 发布时间（UTC） | 发布时间（北京时间） | 资产/备注 |
|---|---|---|---|
| `sc-5.0.1` | 2026-12-18 06:27:36 | 2026-12-18 14:27:36 | 无资产；crates 0.2.0 / Viewer 0.2.0；Game Alpha 5.0.0；schema `sc.game.telemetry.v1` |
| `sc-5.0.2` | 2026-12-18 06:32:41 | 2026-12-18 14:32:41 | `starcitizen-sdk-sc-5.0.2.zip` + `SHA256SUMS` |
| `sc-5.0.3` | 2026-12-18 06:39:49 | 2026-12-18 14:39:49 | ZIP + SHA256SUMS |
| `sc-5.0.4` | 2026-12-18 16:13:24 | 2026-12-19 00:13:24 | ZIP + SHA256SUMS；crates 0.2.0 / Viewer 0.2.0；开发者文档站目前仍只指向这个版本 |
| `sc-5.0.5` | 2026-12-28 02:15:37 | 2026-12-28 10:15:37 | ZIP + SHA256SUMS；crates 0.2.1 / Viewer 0.2.1；schema 与 5.0.4 相同；修复慢失败连接的重连间隔与断网检测，增加 KEEPALIVE 常量；README 文档更新 |

**SDK 5.0.5 Release notes 要点**（2026-12-28，作者 cig-oss-bot）：

- schema 与 5.0.4 相同；
- `sc-telemetry-client` 增加慢失败（例如 Windows 游戏未运行时）重连等待，避免从约 1 秒被拖到最长约 36 秒；需要更早连接可调用 `GameTask::reconnect_now` 或设置 `Dial::fast_until`；
- 客户端与 Viewer 能检测“游戏电脑断网但链路未正常关闭”的丢失连接：静默 10 秒后探测，Linux 约 30 秒无响应结束，Windows 使用自身探测次数；
- 导出 `KEEPALIVE_IDLE`、`KEEPALIVE_INTERVAL`、`KEEPALIVE_PROBES`；
- README 增加官方/开发者站点入口与参与说明；
- proto 来源：`api.proto` 为 Perforce 13359035 + pending 13422319 的注释修正；`types.proto` 为 13267051。

**StarDeck Release 列表核对**（GitHub API，UTC）：

| Release tag | 发布时间（UTC） | 发布时间（北京时间） | 性质/资产/备注 |
|---|---|---|---|
| `v1.0.0` | 2026-12-18 16:30:32 | 2026-12-19 00:30:32 | 稳定；无资产 |
| `v1.0.1` | 2026-12-18 17:05:54 | 2026-12-19 01:05:54 | 稳定；`StarDeck-v1.0.1.zip` + `SHA256SUMS`；`latest` 返回此版本 |
| `v1.1.0-beta.1` | 2026-12-28 23:36:29 | 2026-12-29 07:36:29 | **预发布**；ZIP + `SHA256SUMS`；新增“游戏在另一台电脑”（远程连接不加密、键盘快捷键不可用、建议私有网络）、自定义 profile 页面导航/自动切换、8×4/5×3/3×4/3×2 等更多 Mobile/Virtual deck 尺寸；修复退出游戏释放设备、数字小键盘快捷键、连接重试等待等问题 |

**重要口径差异**：

- 开发者站 `sc/sdk/5.0.0/` 在核对日写着 **“Release 5.0.4 · This is the only published release.”**，Download 页也只给 5.0.4；但 GitHub 已有 `sc-5.0.5`。这是文档站滞后，不代表 5.0.5 不存在。
- 开发者站 StarDeck 资源页版本仍写 `v0.1.0`，Changelog 只列 `0.1.0 (Unreleased)`；GitHub 已有 v1.0.0/v1.0.1/v1.1.0-beta.1。再次说明：**以 GitHub Releases 为准**。
- SDK tag 的 `5.0.x` 是 SDK 发布号，不等于游戏补丁号；这几版 Release 都标注 Game version Alpha 5.0.0。

<a id="s4-3"></a>
### 4.3 官方是否还发布了其他遥测相关物

**答：除游戏内服务和 SDK 外，官方的“其他东西”主要是：**

1. **Telemetry Viewer**（随 SDK Release 的 `bin/telemetry-viewer.exe`，源码在 `tools/telemetry-viewer`）：官方参考客户端，Dashboard + Raw Data；不是独立仓库。
2. **SDK 内的 mock 服务器与字段目录**：`sc-telemetry-mock`、`sc-field-catalog/fields.toml`；StarDeck 也自带 `sc-telemetry-mock` 副本和 capture/deckview 测试工具。
3. **StarDeck**：官方 Elgato Stream Deck 插件（免费），由 CIG 与 Elgato/Corsair 合作；GitHub 源码 + Elgato Marketplace 分发；`v1.1.0-beta.1` 开始支持游戏与面板分处两台电脑（注意远程连接不加密）。
4. **开发者文档与 API Reference**：`developers.robertsspaceindustries.com` 的 SDK 概述、Telemetry API、Downloads、API Reference、Resources，以及 StarDeck 的 Features/Options/Changelog 子页。
5. **公告/合作文章**：官方 Comm-Link《Introducing Telemetry & StarDeck》、Elgato 官方介绍页/文章、Corsair 相关文章（搜索结果可见，未逐页验证）；RSI Support 的 StarDeck 使用文章搜索结果可见，但抓取 403，正文未核对。
6. **游戏内开关本身**：Game Telemetry / Game Telemetry Actions / Game Telemetry Debug Info / Game Telemetry Passphrase / Regenerate；这些是官方遥测体系的一部分。

**没有发现的官方物（截至核对日）**：

- `cig-oss` 没有第三个公开遥测仓库；没有发现官方公开的“云端遥测 API/玩家统计 API/官方网页 dashboard/官方服务器聚合/官方 Discord bot/官方手机 App/官方 MQTT 桥”。官方设计是**本机 loopback**，外网模式只是把本地服务暴露到网卡，且文档警告不加密、会泄露口令与遥测。
- 没有发现官方提供“矿物/货舱/扫描目标/扫描成分”字段或云端补全；官方字段目录与 proto 中没有这些数据（只有 `operator_mode` 的扫描/采矿/打捞模式枚举）。
- 没有发现官方发布独立的 FFB/触觉 SDK；`force_feedback` 只是遥测帧中的一类（文档标记未填充）。

**同组织但非遥测的“其它项目”**：在 `cig-oss` 的公开列表中，两个仓库都与遥测直接相关（SDK 与 StarDeck 消费者），没有看到纯其他项目。若把范围扩大到 Cloud Imperium 的其他官方渠道，本次未系统核对；本结论仅限 `cig-oss` 组织与开发者站/公告/合作页。

<a id="s4-4"></a>
### 4.4 官方规则、数据边界与文档漂移

**许可与使用规则（重点）**：

- SDK 是 **source-available**，许可为《Star Citizen Developer Terms and Licence》：可免费使用/改编/分享用于 **非商业 Star Citizen 项目**；连接到游戏时第 4–5 节适用；公开 fork/社区发行必须明确 **unofficial/independent**，不得暗示 RSI/CIG 背书；fork 必须使用不同名称（`TRADEMARKS.md`）。
- 第 4 节（Approved interfaces and player control）要求：**玩家控制每个动作**；只显示允许的玩家自己的数据；只发送文档化的、玩家主动发起的命令（例如实体按钮/可访问输入）；显示可以因遥测自动更新，**但显示更新绝不能触发游戏动作**；不得自动化游戏、使用机器人/受禁宏、改游戏文件/状态、绕过安全、拦截通信、抓取服务、连接非官方服务器、访问隐藏/他人数据；不得过载服务、分发恶意软件、干扰玩家或用于赌博/博彩/抽奖。
- 第 5 节（Player data and security）与 README/开发者文档的 “Acceptable use” 一致：用于硬件集成、伙伴应用/设备；不允许自动游戏、获得不公平优势、滥用游戏/玩家、破解游戏；官方可移除被滥用的 API 部分。
- 资产（`assets/`、图标、UI、logo）有单独的非商业使用许可；不得因为是“开源 SDK”就认为可以任意用于 StarHelm 的商标/美术。
- **官方开发者文档明确**：Telemetry API 可能随游戏版本变化，当前**不保证向后兼容**；每个游戏版本有对应 SDK；要按玩家游戏版本更新 proto 并重新生成客户端。

**数据边界（核对本地 5.0.4 SDK + 官方开发者文档；5.0.5 schema 未变）**：

| 需求 | 官方遥测是否提供 | 说明 |
|---|---|---|
| 舰船/飞行仪表、护盾、船体、燃料、boost、量子、热量/电源/告警、武器、对抗措施、角色体征、合同、位置层级、司法、aUEC、事件、性能（Debug Info） | 是（按上下文） | 具体字段以 proto/字段目录为准；很多字段有 presence，不能把缺失当 0 |
| 追踪合约 | 是 | `ActorContract.details` 每个 revision 只发一次；缓存最后一次，后续帧只有 revision；不再追踪时清空 |
| 护盾颜色、充能中、具体受损部位/弹着点/攻击者 | 否 | 可由数值/指示灯推断或自己配色；必须标为推断/表现，不是官方字段 |
| 药物百分比 | 否 | 只有 `intoxication_level` 0–3 级（清醒/轻度/中毒/过量） |
| 矿石质量/抗性/成分/扫描目标、货舱/库存、采矿当前矿头 | 否（SDK 5.0.4/5.0.5 schema 与字段目录未发现） | 只有 `actor.state.operator_mode` 的 SCANNING/MINING/SALVAGE 等模式；StarHelm 用 OCR/离线档案是合理的，但必须标 OCR 与人工校正 |
| 步行时的弹药/武器/耐力/护甲 | 否 | 官方 `ActorVitals` 是 health/oxygen/hunger/thirst/body_temperature/heart_rate/gravity/pressure/intoxication_level；部分工具明确说“游戏不提供这些值” |
| `force_feedback` 的轴反馈/后坐/摇杆抖动 | schema 有字段；开发者文档写 “Not filled yet” | 不能假定 5.0 运行时一定有；社区 FFB 多靠飞行数据合成或旧构建 |
| 连续实时坐标 | 否（只有位置层级/量子目标/距离/ETA 等） | 屏幕调试区可得到更细位置，但属屏幕读取；星桥/7hills 这么做，StarHelm 应保持“非遥测”标注 |

**官方来源（可直接打开）**：

- [SDK GitHub](https://github.com/cig-oss/starcitizen-sdk)
- [SDK Releases](https://github.com/cig-oss/starcitizen-sdk/releases)
- [StarDeck GitHub](https://github.com/cig-oss/sc-stardeck-plugin)
- [StarDeck Releases](https://github.com/cig-oss/sc-stardeck-plugin/releases)
- [开发者站 Telemetry API](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/)
- [开发者站 SDK 下载](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/download/)
- [开发者站 API Reference](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/)
- [开发者站 Resources](https://developers.robertsspaceindustries.com/resources/)
- [StarDeck 文档](https://developers.robertsspaceindustries.com/resources/streamdeck/)
- [官方公告 Comm-Link](https://robertsspaceindustries.com/en/comm-link/transmission/21500-Introducing-Telemetry-StarDeck)
- [Elgato 官方介绍](https://www.elgato.com/us/en/explorer/products/stream-deck/star-citizen-stream-deck-plugin/)
- [官方 SDK LICENSE（本地快照）](E:/工作区/sc-telemetry-libs/repos/cig-oss__starcitizen-sdk/LICENSE)

<a id="s5"></a>
## 5. 对 StarHelm 的启发与风险

> StarHelm v1.8.2 已经具备“不造假”的等待窗口、官方 gRPC 口令发现、16 项遥测悬浮窗、16 条语音告警、官方动作白名单、合约 details 缓存、字段 presence 处理、扫描面板 OCR 人工校正、双语界面等基础。下面的建议区分“保持底线”和“新增能力”，避免把已在做的事说成缺口。

<a id="s5-1"></a>
### 5.1 建议保留 / 强化的底线

| 底线 | 社区/官方证据 | 对 StarHelm 的具体建议 |
|---|---|---|
| **绝不把假遥测当真实数据** | 官方 StarDeck 有明确的 “Demo mode: Fake data / deckview”；官方 SDK 提供 mock；社区 Strenky 的测试桥在断线时回退 mock 但始终显示 live/mock 徽标；Finnderman 的 SCGI 默认以 Demo simulation 启动；StarHelm 自己的 README 记录过测试期接入假遥测并显示 `sponsor-test`、`123,456 aUEC` 的教训（已移除）。 | 把“等待真实帧 → 显示 —/未上报”做成不可绕过的状态机；测试 mock 只存在于测试入口/独立工具，不进入发布构建的自动回退；如果未来做演示，必须是可见的 `演示数据` 标识、不能写用户记录/不能触发动作、不能与真实遥测混用；发布前用脚本检查 exe 中是否包含 mock 数据/路径。 |
| **动作必须玩家主动、白名单、单次** | 官方许可第 4 节：玩家控制每个动作；显示更新绝不能触发玩法动作；只发送玩家主动发起的文档化命令。官方限流：同动作 200 ms 内重复/按住中会 `RATE_LIMITED`，菜单/过场会 `FILTERED`。Helm：一次 PTT 最多一个动作，危险动作默认无语音口令；星桥：危险动作 4 秒内二次确认；StarDeck：运行时查询 `ListTriggerableActions`，按键才发送。 | 保持“只读展示不写动作”；动作始终先查运行时列表；不要加循环/定时/自动 Combo；危险动作（自毁、弹射、紧急撤离、抛弃货物等）加二次确认并取消于切页/断线/换船/超时；`hold_ms` 松开提交一次；把 `已发送` 与“游戏状态已确认”区分；错误地假设列表固定为 191 个，会随上下文变化。 |
| **界面不署第三方名、不暗示官方背书** | 官方许可与商标要求公开 fork/社区版必须标 unofficial/independent、fork 必须改名；多个社区项目在 README 首屏声明“非官方”；StarHelm v1.8.2 已清理旧社区名称并把星图源改为“玩家社区公开导出的数据”。 | UI 功能名只用中性词（如“官方遥测”“玩家社区数据”“本地 OCR 估算”）；不要写“StarDeck/星桥/CIG Viewer 数据”或把第三方作者名放进功能标签；文档可以写明兼容/参考来源，但要同时声明无隶属/背书；不要打包 CIG/其他项目的 logo、图标、官方 profile 资源；继续使用自己的名称与美术。 |
| **数据来源、推断与 OCR 全部显式标注** | 社区常见推断：护盾颜色/充能、受击/伤害（mobiCockpit 明说从生命值变化推）、屏幕调试区位置（星桥/7hills/VeeLume）、扫描信号（loggood22）、采矿碎裂（WingRock 明说社区公式）；StarHelm 的护盾配色/充能、星图插值“我（估算）”、OCR 扫描读数也属于此类。 | 保持现有标签/说明；任何“看起来像遥测”的值，都要能回答“来自哪个 proto 字段/哪种推导”；OCR 结果必须先人工确认，不能自动写回遥测状态；星图插值、舰船身份匹配、社区公式都要保留“估算/非官方”提示；未来加 AI/统计功能时同样标注。 |
| **合约 revision 与 presence** | 官方文档：`ActorContract.details` 每个 revision 只发一次，客户端应保留最后值；`actor` 缺失只表示无玩家，不等于断线；`header.sequence` 不增可判断流冻结。StarHelm README 已说明其 details 缓存与字段 presence 处理。 | 继续保留“缺 details 时显示上次详情、revision 变化先显示同步中、不再追踪/重连时清空”；所有 gauge 用 presence，不把缺失当 0；断线重连后重置合约缓存、警报去抖、确认状态；用 header.sequence 做冻结检测而非只看时间戳。 |
| **凭据、隐私与网络最小化** | 官方连接不加密、口令为 Bearer；Local Only 为默认，External 警告可被截获；StarDeck 不写口令日志、不发服务器；星桥用 DPAPI、默认只读；SeatDeck 的本地分享需显式开启；HA 类项目用 token/可用性分层。 | StarHelm README 未展开口令存储方式：建议审计是否 DPAPI/凭据保护、是否可能进入日志/诊断包；保持仅 loopback；若未来做 LAN 分享，默认关闭、配对码、默认只读、逐设备授权、HTTP 未加密警告、可撤销、断线重连重授权；不要把口令/坐标发到任何遥测/统计服务。 |
| **协议与游戏版本兼容** | 官方明确不保证向后兼容；每版游戏对应 SDK；社区有 proto 按版本 diff、从 exe 提取 schema 等不同应对；SDK 5.0.5 虽 schema 未变，但重连/保活行为变了。 | 固定 StarHelm 所用的官方 proto/SDK 版本并在“关于/诊断”里显示；每次游戏更新后用官方 mock/新 proto 做回归；处理 `UNAUTHENTICATED`（口令被 Regenerate）、`UNAVAILABLE`（服务未开/无口令）、`RESOURCE_EXHAUSTED`（连错惩罚）；采用 5.0.5 的重连退避思路，不要因游戏尚未启动而频繁轰炸/长时间卡住；不要依赖 exe 提取。 |
| **更新分发要能离线/弱网可用** | 社区多在 GitHub Releases 分发；星桥每天最多检查一次、只取版本信息、不自动安装；Wyvern 明确不静默安装；官方 Release 提供 `SHA256SUMS`；多数项目没有国内镜像/离线增量。 | 建议保留“离线可用”原则：启动不等更新检查；检查频率上限（例如每天一次）与可关闭；只通知、不静默安装；升级包校验哈希/签名；无法直连 GitHub 时允许手工离线包和可配置镜像；PyInstaller onedir 升级前要求退出主程序再覆盖；更新失败不损坏现有配置；不要依赖 GitHub API 在运行时可访问。 |
| **代码/资产复用先看许可** | 官方 SDK 是 source-available 非商业；StarDeck 的 profile/actions/fields 与 art 有各自许可；社区项目有 GPL/AGPL/MIT/自定义；星桥仅免费非商业并含官方/第三方声明。 | 只借鉴公开的交互模式/字段语义；不直接复制未核对许可的代码/文本/图标/布局；如复用社区代码，逐仓库检查 LICENSE/NOTICE 并保留声明；不使用 CIG 美术或官方 StarDeck 图标/布局；如从官方 StarDeck 学代码，保留其许可并改名/声明非官方。 |

<a id="s5-2"></a>
### 5.2 值得借鉴的功能与交互

以下按“对 StarHelm 的性价比”排序，均为社区已有做法的抽象，不是要求照搬实现：

1. **悬浮窗的“模式”比“项目数量”更有价值**（`sc-hud-extras`、`nr-hud`）  
   在现有 16 项选择之上增加：`仅告警`、`极简/单行`、`Streamer（隐藏位置/aUEC/玩家名）`；游戏菜单打开、非前台、断流时自动隐藏/显示断线占位；保留当前鼠标穿透与拖动锁定。对 StarHelm 来说这是最低风险、最直接的 UX 提升。
2. **一个订阅、多个输出**（`pinadesignjp/sc-telemetry`、`xingqiao`、`SeatDeck`）  
   StarHelm 的页面/悬浮窗/语音应共享同一份已规范化帧与连接状态，避免每个模块各自重连；未来做本机 Web/OBS 时也复用同一数据面。这能减少重复状态机与口径不一致。
3. **自动上下文 + 手动保持**（`MERIDIAN`、`SeatDeck`、`CitizenDeck`）  
   飞行/步行/EVA/炮塔/采矿/打捞自动切页，同时允许玩家手动锁定；手动页在场景稳定前不被切走，之后按“回到自动”或超时恢复。StarHelm 的星图自动切页已有类似考虑，可扩展到其它页面。
4. **预飞检查清单**（`Starboard`）  
   落座后根据游戏状态自动勾选：电源、生命维持、冷却、推进、护盾、舱门、燃料、船体等，并给 `Ready for take-off`。这是纯展示、无动作风险、玩家价值高的功能，且与 StarHelm 的仪表数据高度重合。
5. **本地会话日志 + 复盘**（`NiteForge`、`sc-hud-extras`、`Kleon-KL`、`xingqiao`）  
   记录本次会话的舰船、地点、合同、死亡、量子跳、收益变化、最低生命/护盾、告警时间线；支持暂停/清空/导出；不上传。StarHelm 可先做“本机 JSONL/摘要”，默认只写本机配置目录，提供清空入口；不要把它做成云端档案。
6. **语音播报从“固定 16 条”扩展到“规则/场景”**（`pinadesignjp`、`SC-Bordcomputer`、`PhatBLOKE`）  
   先不引入语音识别：增加进近高度 callout（如 500/100/50/20/10 m，用户可关）、SINK RATE/CHECK GEAR、低氧/辐射/预飞/合同时间等；允许用户自定义告警句与触发阈值；保留冷却/去抖/回差，避免速度/燃料噪声刷屏。
7. **可选 PTT 语音指令**（`Helm`、`xingqiao`）  
   若做，第一版只做“按住键说话 → 单条只读查询（汇报舰况/燃料/高度/护盾）或单个普通动作”，识别离线、默认关闭、不要唤醒词常驻；危险动作默认不提供语音入口，若用户显式启用则要求二次确认；所有动作仍走白名单与断线/切页取消。
8. **多端/手机第二屏**（`Starglance`、`Starboard`、`xingqiao`、`SeatDeck`、`FlightPanel`）  
   最经济的是本机只读 Web 页面（二维码/短时配对），不是原生 App；默认关闭、loopback 绑定，LAN 时要有配对码/授权；只发送展示所需数据，默认不暴露动作与原始日志。如果人力有限，优先级低于悬浮窗模式/语音/日志。
9. **本地只读 API / 插件接口**（`Sokren/sc-telemetry-deck`、`ScMon`、`SeatDeck`）  
   若有外部工具/用户脚本需求，提供一个版本化、loopback、只读、可关闭的 API，并在文档中明确字段/时间戳/数据年龄；不要先做 MQTT/HA/云。
10. **测试工具链**（官方 `sc-telemetry-mock`、`dembadger` simulator、`bastianh/sc-blackbox`）  
    用录制的真实帧/合成帧覆盖：主菜单无 actor、无载具、步行、EVA、炮塔、断流、口令被换、合同无 details、字段缺失、语言切换、多屏 DPI；测试窗口不要出现在正式发布构建的用户路径中。

<a id="s5-3"></a>
### 5.3 不建议照搬的做法

| 做法 | 代表项目 | 为什么不建议 StarHelm 照搬 |
|---|---|---|
| 断线自动回退 mock / 启动即 Demo | Strenky、Finnderman SCGI | 对多数用户无法分辨真假；StarHelm 的“不造假”是核心信任资产。模拟器要有显式的独立入口和标识，不能成为正式回退。 |
| 用键盘注入/自有键位绕过官方动作 | pinadesignjp（MFD 按钮）、pcanilho（键位）、Starboard（护盾面/配电） | 会抢焦点、依赖键位、违反“只发送文档化命令、玩家主动”的边界，且无法承诺跨补丁稳定。StarHelm 应继续只用官方 `ListTriggerableActions`/`TriggerGameAction`；游戏没有的动作就明确显示不可用。 |
| 从 `StarCitizen.exe` 运行时提取 schema | dodoslavn、voidput、zoomphoto、7hills 等 | 高级但不官方、易受打包/签名/版本影响，可能涉及条款/许可风险；StarHelm 已有官方 proto 生成绑定，没必要冒这个风险。 |
| 默认云端共享、登录账号、上传遥测 | 7hills、SCOP Agent；Starglance 的 Hub 至少是可选自托管 | 与“本机、私密、只读”路线冲突；若未来做组织共享，也应默认关闭、可预览、可撤回，并明确数据范围。 |
| 把动作暴露给 LLM/MCP/语音自动执行 | jasonfuchs/starcitizen-mcp、部分 AI 语音助手、MCP 写接口 | 模型误触发/提示注入会直接变成游戏动作；StarHelm 若做 AI，只读问答/本地摘要优先，动作需要人工确认。 |
| 常驻唤醒词、声纹、全双工语音 | xingqiao（可选）、Oracle | 隐私/误触发/资源占用/模型体积成本高；StarHelm 可用 PTT + 离线告警作为更克制的第一步。 |
| 同时支持所有硬件生态 | Stream Dock 多型号、Elgato、OpenDeck、Ulanzi、ESP32、SimHub | 维护矩阵巨大；StarHelm 是单人/小团队时就尽量“桌面 + 悬浮窗 + 可选本机 Web”，把硬件/车模/力反馈留给插件生态。 |
| 把性能遥测/硬件监控混成游戏遥测 | Cosmic-Pulse、MangoHud 工具、通用 HOTAS 工具 | 会让用户误解数据来源，也会稀释 StarHelm 的产品定位；如要显示 FPS/帧时间，标明来自 `game.debug` 或本机性能采样。 |

<a id="s5-4"></a>
### 5.4 优先级建议（仅供 StarHelm 规划）

| 优先级 | 建议 | 理由 | 风险控制 |
|---|---|---|---|
| **P0：保持/加固** | 不造假状态机；动作白名单/单次/危险确认；数据来源标签；合约 revision/presence；口令/隐私；版本 pin | 这些是信任与合规底线，社区里踩坑最多；一旦出问题比其他功能缺失更严重 | 发布前检查 mock 路径；审计日志/诊断包是否含口令；用官方 mock 做回归 |
| **P1：高价值、低风险** | 悬浮窗模式（Streamer/仅告警/极简）；会话日志/复盘；预飞检查；进近/告警语音扩充；离线更新/镜像 | 直接提升留存与安全感，几乎不扩展攻击面 | 全部默认关闭或仅本地；语音播报不引入麦克风；日志提供暂停/清空/导出 |
| **P2：中等投入** | 可选手动锁定场景切页；每舰型布局；只读本机 Web/手机面板；本地 REST/SSE API；PTT 只读查询 | 扩大使用场景，但需要新 UI/网络/权限边界 | loopback 默认、配对码、默认只读；API 版本化、可关闭、无写动作；优先做只读 |
| **P3：暂缓/生态** | PTT 写动作；OBS 浏览器源；MQTT/HA；多设备硬件；FFB/SimHub；车队/云共享；多语言语音识别 | 硬件/云端/力反馈维护成本高，或官方数据/协议尚未稳定 | 若做，拆成可选插件；官方 `force_feedback` 填充前不做 FFB 承诺；云端/共享必须显式 opt-in |
| **不建议** | 键盘注入、exe 提取 schema、常驻监听、AI 自动动作、官方/第三方品牌作为卖点 | 与 StarHelm 的“本机、只读优先、独立品牌、诚实数据”冲突 | 保持产品边界，宁可少做 |

<a id="s6"></a>
## 6. 主要来源与复核方法

### 6.1 官方来源（2026-12-30 在线核对）

- GitHub 组织与仓库：<https://github.com/cig-oss>、<https://api.github.com/orgs/cig-oss/repos?per_page=100>
- SDK 仓库：<https://github.com/cig-oss/starcitizen-sdk>；Releases：<https://github.com/cig-oss/starcitizen-sdk/releases>；5.0.5 Release：<https://github.com/cig-oss/starcitizen-sdk/releases/tag/sc-5.0.5>
- StarDeck 仓库：<https://github.com/cig-oss/sc-stardeck-plugin>；Releases：<https://github.com/cig-oss/sc-stardeck-plugin/releases>；1.1.0-beta.1：<https://github.com/cig-oss/sc-stardeck-plugin/releases/tag/v1.1.0-beta.1>
- 开发者站：<https://developers.robertsspaceindustries.com/>；Telemetry API：<https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/>；Downloads：<https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/download/>；API Reference：<https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/>；Resources：<https://developers.robertsspaceindustries.com/resources/>；StarDeck 文档：<https://developers.robertsspaceindustries.com/resources/streamdeck/>
- 官方公告：<https://robertsspaceindustries.com/en/comm-link/transmission/21500-Introducing-Telemetry-StarDeck>（标题抓取成功，正文未完整抓取）
- Elgato 官方介绍：<https://www.elgato.com/us/en/explorer/products/stream-deck/star-citizen-stream-deck-plugin/>（可访问）
- GitHub API 端点（核对时实际使用）：`/orgs/cig-oss`、`/orgs/cig-oss/repos?per_page=100`、两个仓库的 `/releases?per_page=100` 与 `/releases/latest`

### 6.2 本地快照与文件

> 路径均只读引用；这些文件的日期/内容属于 2026-12-23 的本地准备结果，不是本报告生成的。

- `E:\工作区\sc-telemetry-libs\DOWNLOAD_REPORT.md`（128 仓库清单，检索时间 2026-12-23）
- `E:\工作区\sc-telemetry-libs\download_report.json`（128 条元数据：full_name、stars、language、description、local_dir、updated_at）
- `E:\工作区\sc-telemetry-libs\sc_repos.json`（123 条 GitHub 搜索结果；无 archived/fork）
- `E:\工作区\sc-telemetry-libs\sc_repo_p1.json`、`sc_repo_p2.json`（total_count=123，items 100+23）
- `E:\工作区\sc-telemetry-libs\download_all.py`（123 条搜索结果 + 5 条 EXTRA 手工补充）
- `E:\工作区\sc-telemetry-libs\repos\`（128 个浅克隆仓库）
- `E:\工作区\sc-telemetry-libs\repos\cig-oss__starcitizen-sdk\`（本地 SDK snapshot：`README.md`、`SDK_VERSION.md`、`SCHEMAS.md`、`LICENSE`、`docs/telemetry-service.md`、`docs/rust-crates.md`、`docs/telemetry-viewer.md`、`crates/sc-field-catalog/fields.toml`、proto 等；git HEAD 为 `sc-5.0.4`）
- `E:\工作区\sc-telemetry-libs\repos\cig-oss__sc-stardeck-plugin\`（本地 StarDeck snapshot；git HEAD 为 `v1.0.1`；`actions.toml`、`assets.toml`、`profiles/`、README 等）
- `E:\工作区\sc-telemetry-libs\repos\Geang-yy__xingqiao-star-citizen-panel\`（本地星桥 v2.0.0 源码快照；README.md、使用说明.txt、app/scripts 等；git HEAD `97b963c…`，2026-12-22）
- `E:\工作区\.workbuddy\memory\2026-12-22.md` 等日志（会话/历史调研记录；仅作背景，不替代源码/官方核对）

### 6.3 关键数字的复核口径

| 数字 | 来源/算法 |
|---|---|
| 128 个仓库 | `download_report.json` 数组长度；`DOWNLOAD_REPORT.md` 目标/成功 128 |
| 123 个搜索结果 | `sc_repo_p1.json.total_count` = 123；`sc_repo_p1.items` = 100、`sc_repo_p2.items` = 23；`download_all.py` 中 123 + EXTRA 5 |
| 官方公开仓库 2 个 | `GET https://api.github.com/orgs/cig-oss` 的 `public_repos=2`；仓库列表实际两项 |
| 139 个字段 | 本地 SDK 5.0.4 `crates/sc-field-catalog/fields.toml` 中 `[[field]]` 出现次数 |
| 193 个动作定义 | 本地 StarDeck v1.0.1 `actions.toml` 中 `[[action]]` 出现次数；**这是插件动作目录条目数，不等同于任一时点游戏 `ListTriggerableActions` 返回数** |
| 3 个 RPC | 本地 `api.proto` 的 `rpc` 行：`TelemetryStream`、`TriggerGameAction`、`ListTriggerableActions` |
| 官方 Release 数 | API 返回的 SDK 5 个（5.0.1–5.0.5）；StarDeck 3 个（1.0.0、1.0.1、1.1.0-beta.1） |

### 6.4 本次未做/不可核实的事项

- 没有安装或运行任何 StarHelm 或第三方安装器；没有修改游戏/用户配置；没有连接真实游戏；没有测试任何社区项目的可运行性、兼容性、安全性。
- 没有对 128 个社区仓库逐个执行 `git fetch` 或查看 2026-12-23 之后的提交；没有重新采集社区 stars；没有核对每个社区的 release 资产/签名。
- 没有核对 RSI Support StarDeck 文章正文（403）；没有完整抓取 Comm-Link 正文；没有逐页核对 Corsair/Elgato 所有文章；没有系统检查 CIG 除 `cig-oss` 之外的其它 GitHub 组织/账号、GitHub Packages、Elgato Marketplace 的具体版本页。
- 没有逐个复核社区项目的许可证兼容性；报告只提示风险，不构成法律意见。
- 星桥和 StarHelm 的对照以各自 README 为限；StarHelm 未在 README 说明的功能不视为“没有”，只是“未核对”。

<a id="appendix-a"></a>
## 附录 A：本地快照 128 个仓库索引

> - 快照时间：**2026-12-23**；星数为 `download_report.json` 中的快照值，**不是 2026-12-30 的实时值**，未在线复核。
> - `—` 表示手工补充项未采集（原值为 `-1`）或没有可用元数据；语言为 GitHub 快照 `language` 字段，少数项目无语言字段或据仓库判断会写作“—”。
> - 分类是主分类，按本报告 1.4 的口径；项目可以跨类。多数项目“非官方”。
> - 条目链接均为 GitHub 仓库主页；README/描述较简略的项目，备注只写能确认的信息，不替作者补功能。

<a id="appendix-a1"></a>
### A.1 桌面仪表 / 驾驶舱（30）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [pinadesignjp/sc-telemetry](https://github.com/pinadesignjp/sc-telemetry) | 17 | Python | 本地遥测中枢：MFD/StreamDeck/语音/FFB 多输出 |
| [liq60072-cmd/GES2953-COCKPIT](https://github.com/liq60072-cmd/GES2953-COCKPIT) | 11 | HTML | 桌面/手机平板驾驶舱，离线布局、安装器与更新 |
| [NoctiluxM5/MERIDIAN](https://github.com/NoctiluxM5/MERIDIAN) | 8 | JavaScript | 第二屏/手机只读飞行仪表，自动场景切换 |
| [Narack1735/Star-Panel](https://github.com/Narack1735/Star-Panel) | 6 | HTML | 状态窗 + 精炼/蓝图 + 日志 + OpenDeck |
| [sammgelfond/citizen-telemetry](https://github.com/sammgelfond/citizen-telemetry) | 6 | Svelte | PC/手机直播仪表与座舱面板 |
| [bradqui/starglance](https://github.com/bradqui/starglance) | 4 | Python | 第二屏/平板，FleetYards 3D，自托管组织 hub |
| [Na0f3l/Sc-companion](https://github.com/Na0f3l/Sc-companion) | 3 | Vue | 第二屏/手机，告警、会话分析、可选命令面板 |
| [TirolaBua/Starmetry](https://github.com/TirolaBua/Starmetry) | 2 | C# | Blazor Server 局域网仪表与动作 |
| [dembadger/star-citizen-mobiglass](https://github.com/dembadger/star-citizen-mobiglass) | 2 | C# | 多 MFD 窗口、XML 模板、自研模拟器 |
| [h2mCoreAi/mobiCockpit](https://github.com/h2mCoreAi/mobiCockpit) | 2 | Python | LIVE 4.10 只读；第二屏/悬浮/平板；日志补装备 |
| [BeeNooZee/sc-telemetry-hub](https://github.com/BeeNooZee/sc-telemetry-hub) | 1 | Rust | 使用官方 5.0 遥测的配套应用 |
| [Maethorin/sc-acs](https://github.com/Maethorin/sc-acs) | 1 | Python | Web 外部 MFD / 飞行仪表 |
| [Nay-on/Star-Citizen-MFD](https://github.com/Nay-on/Star-Citizen-MFD) | 1 | Python | Python/PyQt6 外部 MFD |
| [NiteForge/StarCitizen-Telemetry](https://github.com/NiteForge/StarCitizen-Telemetry) | 1 | C# | Playnite 插件；三页仪表 + 动作 + 飞行日志 |
| [arcopante/sc-companion](https://github.com/arcopante/sc-companion) | 1 | Python | 跨平台 HUD + 动作条 |
| [cariboudundee/sc-telemetry-local](https://github.com/cariboudundee/sc-telemetry-local) | 1 | Go | 100% 本地只读，PC/手机 |
| [city028/sc-telemetry](https://github.com/city028/sc-telemetry) | 1 | HTML | 实时遥测 + 游戏动作 |
| [lordtempis/sc-cockpit](https://github.com/lordtempis/sc-cockpit) | 1 | Python | 系统托盘遥测应用 |
| [vizionfox/StarCompanion](https://github.com/vizionfox/StarCompanion) | 1 | Go | 舰船/人物、会话统计、Discord 卡片 |
| [zyllagaming/SC-Telemetry](https://github.com/zyllagaming/SC-Telemetry) | 1 | Go | 实时遥测显示 |
| [Finnderman9919/SCGI](https://github.com/Finnderman9919/SCGI) | 0 | JavaScript | Windows + 安卓横屏；默认先进入 Demo simulation |
| [Ganjy92/HoloPiP](https://github.com/Ganjy92/HoloPiP) | 0 | JavaScript | 本地遥测仪表 |
| [KilianMahe/stardashboard](https://github.com/KilianMahe/stardashboard) | 0 | TypeScript | Rust bridge + Svelte MFD；按状态适配 |
| [PhatBLOKE/Starboard](https://github.com/PhatBLOKE/Starboard) | 0 | C# | 高可配仪表、平板触控、预飞检查、语音呼叫 |
| [Tarik-INC/sc-telemetry-hud](https://github.com/Tarik-INC/sc-telemetry-hud) | 0 | JavaScript | MFD + 动作 + 网络电台 |
| [TripleJumpStudios/SC-Companion](https://github.com/TripleJumpStudios/SC-Companion) | 0 | Python | 侧边窗口：位置/舰船/体征/记录 |
| [mhwlng/dashboard_sc](https://github.com/mhwlng/dashboard_sc) | 0 | C# | Blazor .NET 11；自动找目录/口令 |
| [mjochum64/verse-cockpit](https://github.com/mjochum64/verse-cockpit) | 0 | Python | 驾驶舱面板 + 会话/性能日志 |
| [smudge6441-a11y/verse-quartermaster](https://github.com/smudge6441-a11y/verse-quartermaster) | 0 | Python | Linux 综合助手 + 座舱数据屏；社区数据 + 日志 + 遥测 |
| [xGattoMattox/HoloTelemetry](https://github.com/xGattoMattox/HoloTelemetry) | 0 | Pascal | 遥测 MFD |

<a id="appendix-a2"></a>
### A.2 叠加层与直播（9）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [GrakePch/star-big-title](https://github.com/GrakePch/star-big-title) | 6 | JavaScript | 电影感地点标题叠加（官方遥测） |
| [gerardomange/StatsCitizen](https://github.com/gerardomange/StatsCitizen) | 1 | TypeScript | HUD + OBS 12 widgets + 日志统计 |
| [IJOL/scDashBoard](https://github.com/IJOL/scDashBoard) | 0 | Python | 遥测叠加 + Game.log 事件 + 参与者视图 |
| [Klauensprung/StarCitizen-Telemetry-HUD](https://github.com/Klauensprung/StarCitizen-Telemetry-HUD) | 0 | C# | WPF 自定义 HUD，基于 ScLocalTelemetry |
| [VeeLume/sc-nav](https://github.com/VeeLume/sc-nav) | 0 | Rust | 调试叠加 + 遥测定向导航 |
| [dedmuus/sc-hud-extras](https://github.com/dedmuus/sc-hud-extras) | 0 | Rust | 置顶 HUD；量子计时/告警/货运/复盘 |
| [graffic316/telemetry-obs-overlay-for-star-citizen](https://github.com/graffic316/telemetry-obs-overlay-for-star-citizen) | 0 | HTML | OBS 浏览器源；跨机桥接；只读 |
| [normalRocket/nr-hud](https://github.com/normalRocket/nr-hud) | 0 | Python | OpenGL 透明 HUD，头部追踪，SSE 手机 |
| [scitizen-net/scop-agent](https://github.com/scitizen-net/scop-agent) | 0 | Go | 叠加 + 第二屏 + 平板动作；SCOP 云账户 |

<a id="appendix-a3"></a>
### A.3 手机 / 平板 / 硬件 / Stream Deck / ESP32（29）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [pcanilho/edge-cockpit](https://github.com/pcanilho/edge-cockpit) | 4 | JavaScript | 任意触屏控制台；自有键位；Game.log + 遥测 |
| [Jordessey/SCTA](https://github.com/Jordessey/SCTA) | 2 | Rust | 串口驾驶舱仪表代理 |
| [Modeaus/star-citizen-ship-panel](https://github.com/Modeaus/star-citizen-ship-panel) | 2 | HTML | Linux 触屏 MFD |
| [jimbo0270/mobiLink](https://github.com/jimbo0270/mobiLink) | 2 | JavaScript | Moza AMPCD 外部 MFD |
| [lawnd4rt/SeatDeck](https://github.com/lawnd4rt/SeatDeck) | 2 | TypeScript | Stream Deck + 本地仪表 + OBS（2943） |
| [vbelgrano/star-citizen-telemetry](https://github.com/vbelgrano/star-citizen-telemetry) | 2 | C# | PC + Android/Linux 实时面板 |
| [Geang-yy/xingqiao-star-citizen-panel](https://github.com/Geang-yy/xingqiao-star-citizen-panel) | 1 | Python | 妙联宝 Stream Dock 多屏中文控制中心（见第 3 节） |
| [HUANYING121/web-of-star-controller](https://github.com/HUANYING121/web-of-star-controller) | 1 | JavaScript | 双语键控台；iPad 局域网/Windows |
| [MJCSStudios/Delvionics](https://github.com/MJCSStudios/Delvionics) | 1 | C# | ASP.NET Core 托盘 + 可安装手机/平板仪表 |
| [RogueTech1/starpanel-bridge](https://github.com/RogueTech1/starpanel-bridge) | 1 | JavaScript | ESP32/Arduino/DCSBIOSKit 面板桥 |
| [tkjjc/FlightPanel](https://github.com/tkjjc/FlightPanel) | 1 | C# | Windows bridge + Android/PWA/iOS 源；预发布 |
| [AlexDeveOp/EdgeCockpit](https://github.com/AlexDeveOp/EdgeCockpit) | 0 | Rust | 非官方 StarDeck fork；Xeneon Edge 8×4 |
| [Ando-lm/starpanels](https://github.com/Ando-lm/starpanels) | 0 | Kotlin | Android 控制台 + Windows/Linux host |
| [ByteProductions/VectorCockpit](https://github.com/ByteProductions/VectorCockpit) | 0 | C# | Windows 触屏；适配 Xeneon Edge |
| [CptHawk/sc-telemetry-dash](https://github.com/CptHawk/sc-telemetry-dash) | 0 | HTML | 第二屏舰船仪表 + 手机按键 |
| [Iakona986/sc-opendeck-plugin](https://github.com/Iakona986/sc-opendeck-plugin) | 0 | Rust | Linux/OpenDeck 遥测控制插件 |
| [LogiC-LC/PilotDeck-Ulanzi](https://github.com/LogiC-LC/PilotDeck-Ulanzi) | 0 | JavaScript | Ulanzi Studio 22 控件/8 语言 |
| [SyrNitram/starcommand](https://github.com/SyrNitram/starcommand) | 0 | HTML | Python host + 浏览器 deck/routines/PTT |
| [TheAlexPG/sc-control-deck](https://github.com/TheAlexPG/sc-control-deck) | 0 | Kotlin | Android/浏览器；14 厂商主题；最多 191 动作 |
| [Wild-Knight-Squadron/OrbitPanel](https://github.com/Wild-Knight-Squadron/OrbitPanel) | 0 | Rust | OpenDeck Linux + Stream Deck XL 布局 |
| [bmigette/CitizenDeck](https://github.com/bmigette/CitizenDeck) | 0 | Rust | 自动场景仪表 + 远程按键；UEX 交易建议 |
| [halsoy/OrbitDock](https://github.com/halsoy/OrbitDock) | 0 | Rust | MiraBox Stream Dock 293S/N3/N1 |
| [jade-on-mesh/StarScreen](https://github.com/jade-on-mesh/StarScreen) | 0 | C | ESP32 触摸 MFD + Windows bridge |
| [jsenecal/sc-lvgl-displays](https://github.com/jsenecal/sc-lvgl-displays) | 0 | Python | ESPHome LVGL 面板（配 bridge） |
| [kaneda-fr/sc-flight-manager](https://github.com/kaneda-fr/sc-flight-manager) | 0 | Python | 遥测 → VKB SEM/EVO LED 与宏 |
| [tarsmahan26/wizardly-flight-deck](https://github.com/tarsmahan26/wizardly-flight-deck) | 0 | JavaScript | Stream Dock（VSD Craft）插件 |
| [toluen-kodekrets/cockpit-kiosk](https://github.com/toluen-kodekrets/cockpit-kiosk) | 0 | Rust | StarDeck 键的浏览器版；第二屏/HA |
| [Sokren/sc-telemetry-deck](https://github.com/Sokren/sc-telemetry-deck) | — | — | Stream Deck + Web 应用；VoiceAttack/插件 API |
| [loggood22/sc-signature](https://github.com/loggood22/sc-signature) | — | — | iPad/iPhone/Android；扫描信号解码 + 舰况；读屏 + 遥测 |

<a id="appendix-a4"></a>
### A.4 数据转发 / 桥接 / MQTT / Home Assistant / 导出（18）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [TheBanjolorian/7hills-link](https://github.com/TheBanjolorian/7hills-link) | 5 | Python | 本机遥测上传 7Net；Game.log/调试区；云端共享 |
| [eggmastadev/wyvern-telemetry-client](https://github.com/eggmastadev/wyvern-telemetry-client) | 3 | JavaScript | 活动遥测按需共享；先预览再开启 |
| [h0useRus/ScMon](https://github.com/h0useRus/ScMon) | 2 | Rust | 本地 REST API/OpenAPI + ScCoPilot |
| [scpages/telemetry](https://github.com/scpages/telemetry) | 2 | C# | 遥测采集/富化；HTTP 转发或内建服务器 |
| [MrMaco/sc-cockpit-relay](https://github.com/MrMaco/sc-cockpit-relay) | 1 | Python | 遥测中继 |
| [jsenecal/sc-telemetry-bridge](https://github.com/jsenecal/sc-telemetry-bridge) | 1 | Rust | 官方 SDK → MQTT/HA/ESP32 |
| [srjwebster/tonight-telemetry](https://github.com/srjwebster/tonight-telemetry) | 1 | Go | 托盘共享位置/舰船/钱包/合约 |
| [voidput/sc-telemetry](https://github.com/voidput/sc-telemetry) | 1 | Python | 客户端 + 文档 + FastAPI/SSE + 录制回放 |
| [Hexadian-Corporation/hexadian-telemetry-bridge](https://github.com/Hexadian-Corporation/hexadian-telemetry-bridge) | 0 | Rust | 只转发 Web 应用请求的字段；设计阶段 |
| [PupFidget/SuitLink-2-MQTT](https://github.com/PupFidget/SuitLink-2-MQTT) | 0 | Python | Windows bridge + HA App；MQTT discovery |
| [Shinigami92/sc-analytics](https://github.com/Shinigami92/sc-analytics) | 0 | Rust | Prometheus/Grafana；只读 |
| [dodoslavn/StarCitizen_Telemetry](https://github.com/dodoslavn/StarCitizen_Telemetry) | 0 | C# | exe 提取 schema；手写 gRPC；JSON POST |
| [libreshard/sc-connector](https://github.com/libreshard/sc-connector) | 0 | JavaScript | LibreShard 本机连接器：遥测 + 动作 |
| [meitscha/SC-HA-Bridge](https://github.com/meitscha/SC-HA-Bridge) | 0 | Rust | Tauri v2；HA MQTT discovery；节流/冷却/可用性 |
| [notdevblue/sc-fleet-telemetry](https://github.com/notdevblue/sc-fleet-telemetry) | 0 | Rust | 5.0 舰队实时广播（设计/骨架） |
| [toluen-kodekrets/cockpit2mqtt](https://github.com/toluen-kodekrets/cockpit2mqtt) | 0 | Python | 官方 SDK → MQTT/HA；按钮/开关；ESP32 |
| [wpueschel/sc-telemetry-exporter](https://github.com/wpueschel/sc-telemetry-exporter) | 0 | Go | Prometheus exporter；只读 |
| [zolij/verse-data-gateway](https://github.com/zolij/verse-data-gateway) | — | — | Windows gateway → 手机/平板 MFD；可选 WS 聚合转发 |

<a id="appendix-a5"></a>
### A.5 语音（6）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [sammgelfond/citizen-telemetry-voices](https://github.com/sammgelfond/citizen-telemetry-voices) | 3 | Python | Kokoro 离线生成自定义语音告警 |
| [JamieSandalls-PTS/helm-sc-console](https://github.com/JamieSandalls-PTS/helm-sc-console) | 0 | JavaScript | 控制台 + PTT 语音；Whisper/Windows 离线 |
| [RavenVoiceLink/RavenVoiceLink.github.io](https://github.com/RavenVoiceLink/RavenVoiceLink.github.io) | 0 | HTML | 语音控制/自适应键位/遥测叠加站点 |
| [RevvedUpVeteran/sc-telemetry-suite](https://github.com/RevvedUpVeteran/sc-telemetry-suite) | 0 | — | HUD + VoiceAttack + 键位 + 本地遥测桥 |
| [Skill2Cochon/Oracle](https://github.com/Skill2Cochon/Oracle) | 0 | — | 法语语音/战术副驾；小队 P2P |
| [meitscha/SC-Bordcomputer](https://github.com/meitscha/SC-Bordcomputer) | 0 | Rust | 遥测告警全自动语音播报；Windows/Phonon |

<a id="appendix-a6"></a>
### A.6 日志 / 合约 / 任务 / 经济 / AI 工具（8）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [theseuscz-cmyk/sc-telemetry](https://github.com/theseuscz-cmyk/sc-telemetry) | 2 | Python | aUEC 收支/会话/交易；遥测 + Game.log |
| [komandio-labs/komandio-mobisync](https://github.com/komandio-labs/komandio-mobisync) | 1 | C# | 日志监控 + 遥测仪表；硬件/合约 |
| [Kleon-KL/dsh-sc-telemetry](https://github.com/Kleon-KL/dsh-sc-telemetry) | 0 | JavaScript | DSH 只读插件：工具/侧栏/告警/录制/复盘 |
| [ShipBit/wingman-star-citizen-data](https://github.com/ShipBit/wingman-star-citizen-data) | 0 | Python | Wingman AI 数据：日志规则/物品/遥测 |
| [apeirodev/Apeirogon-Logistics](https://github.com/apeirodev/Apeirogon-Logistics) | 0 | Python | 合约终端截图 + AI 货运规划（非遥测直读） |
| [dnielsen1942/IrregularsToolkit](https://github.com/dnielsen1942/IrregularsToolkit) | 0 | C# | Game.log + OCR + UEX 桌面工具 |
| [jasonfuchs/starcitizen-mcp](https://github.com/jasonfuchs/starcitizen-mcp) | 0 | Rust | MCP 暴露遥测 + 可触发动作 |
| [miumiult/sc-status-panel](https://github.com/miumiult/sc-status-panel) | 0 | Python | 仅 Game.log 六卡 + 事件流 |

<a id="appendix-a7"></a>
### A.7 模拟器 / 录制回放 / 测试（3）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [dembadger/star-citizen-telemetry-simulator](https://github.com/dembadger/star-citizen-telemetry-simulator) | 1 | C# | 2942 合成 gRPC 仿真；全字段/事件/钱包；无头测试 |
| [Strenky/sc-telemetry-panel](https://github.com/Strenky/sc-telemetry-panel) | 0 | Python | iPad 面板 + 测试桥；断线回退 mock 但徽标标明 |
| [bastianh/sc-blackbox](https://github.com/bastianh/sc-blackbox) | 0 | Rust | 录制/回放遥测；时间线/书签/帧检查 |

<a id="appendix-a8"></a>
### A.8 SDK / 协议 / 语言绑定 / 开发资料（8）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [ROBdk97/star-citizen-local-telemetry](https://github.com/ROBdk97/star-citizen-local-telemetry) | 5 | C# | 非官方 .NET gRPC 库；NuGet；流 + 动作 |
| [eugenebednik/sc-blackbox-mcp](https://github.com/eugenebednik/sc-blackbox-mcp) | 4 | Rust | MCP/技能/指南；帮助 AI 编码代理使用 SDK |
| [Moonded/Star-Citizen-Telemetry-Proto-Files](https://github.com/Moonded/Star-Citizen-Telemetry-Proto-Files) | 2 | TypeScript | 各版本 proto 列表与 diff |
| [magmahindenburg/StarCitizenTelemetry](https://github.com/magmahindenburg/StarCitizenTelemetry) | 2 | — | 5.0 PTU 逆向文档 + proto |
| [NoNaNelson/StarCitizenTelemetryServerExample](https://github.com/NoNaNelson/StarCitizenTelemetryServerExample) | 1 | Python | 5.0 PTU 遥测服务器示例 |
| [Wild-Knight-Squadron/sc-telemetry](https://github.com/Wild-Knight-Squadron/sc-telemetry) | 1 | Python | 非官方 Python gRPC 客户端（早期） |
| [greenygh0st/sc-telemetry](https://github.com/greenygh0st/sc-telemetry) | 1 | Python | 遥测接入示例与信息 |
| [zoomphoto/Star-Citizen-Telemetry](https://github.com/zoomphoto/Star-Citizen-Telemetry) | 0 | Python | Python 客户端 + 从 exe 提取 proto |

<a id="appendix-a9"></a>
### A.9 力反馈 / 触觉 / SimHub（8）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [sharxbyte/star-citizen-gforce-ffb](https://github.com/sharxbyte/star-citizen-gforce-ffb) | 5 | Python | 按 G 值调 HID PID Device Gain；任意 HID PID FFB |
| [sharxbyte/SC_FFB_FX](https://github.com/sharxbyte/SC_FFB_FX) | 4 | Python | G 值、开火、导弹、受击、坠毁、摇杆抖动；可转 SimHub |
| [CitizenFFB/CitizenFFB](https://github.com/CitizenFFB/CitizenFFB) | 2 | C# | MOZA AB6；18 效果 + RGB；281 舰型档案 |
| [L0ngh0st/sc-telemetry-for-simhub](https://github.com/L0ngh0st/sc-telemetry-for-simhub) | 1 | Python | SimHub bridge/plugin；HUD/LED/低音震子 |
| [Purzifal/star_telemetry_simhub](https://github.com/Purzifal/star_telemetry_simhub) | 1 | C# | SimHub External Sim；345 readings；只读 |
| [Subs-Curated-Bindings/SC-FFB](https://github.com/Subs-Curated-Bindings/SC-FFB) | 1 | JavaScript | MOZA AB6；遥测 → 杆力；5.0 版本进行中 |
| [BearFighter/cockpit-citizen](https://github.com/BearFighter/cockpit-citizen) | 0 | Python | FFB + 输入合并/绑定助手 + 未来运动模拟；脚手架 |
| [pinadesignjp/starcitizen-moza-ffb](https://github.com/pinadesignjp/starcitizen-moza-ffb) | 0 | Python | MOZA AB6 起落架/触地/VTOL/boost；按船学习行程 |

<a id="appendix-a10"></a>
### A.10 旁支 / 边界案例（7）

| 仓库（链接） | 快照★ | 语言 | 一行备注 |
|---|---:|---|---|
| [muchimi/JoystickGremlinEx](https://github.com/muchimi/JoystickGremlinEx) | 138 | Python | 通用 HOTAS 重映射；语音/触摸/OSC/遥测，非专为遥测 |
| [raidoudou/star-citizen-rpc](https://github.com/raidoudou/star-citizen-rpc) | 3 | Rust | Game.log + 遥测的 Discord Rich Presence |
| [Lordkoii/Cosmic-Pulse](https://github.com/Lordkoii/Cosmic-Pulse) | 1 | — | 性能/可靠性取证（私有 alpha，非游戏遥测） |
| [clem176/sc-cockpit-companion-releases](https://github.com/clem176/sc-cockpit-companion-releases) | 1 | — | Cockpit Companion 安装包/更新仓库 |
| [Garulf/star-presence](https://github.com/Garulf/star-presence) | 0 | Rust | Discord Rich Presence 两行编辑 |
| [Slipknut/sc-telemetry](https://github.com/Slipknut/sc-telemetry) | 0 | Python | MangoHud 日志 → 性能仪表；非游戏遥测 |
| [Sokren/wingrock](https://github.com/Sokren/wingrock) | 0 | TypeScript | SC Telemetry Deck 采矿伴生插件；社区碎裂公式 |

<a id="appendix-a11"></a>
### A.11 官方（2）

| 仓库（链接） | 在线星数（2026-12-30） | 语言 | 一行备注 |
|---|---:|---|---|
| [cig-oss/starcitizen-sdk](https://github.com/cig-oss/starcitizen-sdk) | 127 | Rust | 官方 SDK；proto/4 crates/Viewer/mock/fields |
| [cig-oss/sc-stardeck-plugin](https://github.com/cig-oss/sc-stardeck-plugin) | 200 | Rust | 官方 StarDeck Stream Deck 插件 |

> 附录 A 合计核对：30 + 9 + 29 + 18 + 6 + 8 + 3 + 8 + 8 + 7 + 2 = **128**。官方两行的星数来自 2026-12-30 在线 API，不是本地快照值；其余星数为 2026-12-23 本地快照。

<a id="appendix-b"></a>
## 附录 B：官方版本时间线

> 时间均为 UTC；括号内为北京时间（UTC+8）。来源：2026-12-30 实际读取的 GitHub API 返回与开发者站页面。

| 时间（UTC / 北京时间） | 事件 |
|---|---|
| 2026-12-18 02:27:59 / 10:27:59 | `cig-oss` 组织创建（GitHub API） |
| 2026-12-18 02:30:32 / 10:30:32 | `starcitizen-sdk` 仓库创建 |
| 2026-12-18 02:31:02 / 10:31:02 | `sc-stardeck-plugin` 仓库创建 |
| 2026-12-18 06:27–06:39 / 14:27–14:39 | SDK `sc-5.0.1`、`sc-5.0.2`、`sc-5.0.3` 依次发布 |
| 2026-12-18 16:13:24 / 2026-12-19 00:13:24 | SDK `sc-5.0.4` 发布（后续开发者站长期指向此版本） |
| 2026-12-18 16:30:32 / 2026-12-19 00:30:32 | StarDeck `v1.0.0` 发布 |
| 2026-12-18 17:05:54 / 2026-12-19 01:05:54 | StarDeck `v1.0.1` 发布（当前最新非预发布） |
| 2026-12-28 02:15:37 / 10:15:37 | SDK `sc-5.0.5` 发布（schema 与 5.0.4 相同；crates/Viewer 0.2.1；重连/保活修复） |
| 2026-12-28 23:36:29 / 2026-12-29 07:36:29 | StarDeck `v1.1.0-beta.1` 预发布（跨机游戏、自定义页面、更多 deck 尺寸、退出释放设备等） |
| 2026-12-30（核对日） | 开发者站 `/sc/sdk/5.0.0/` 仍写 Release 5.0.4 为唯一已发布版本；StarDeck 文档仍写 `v0.1.0` / `0.1.0 (Unreleased)`；GitHub Releases 已如上方所示更新 |

**核对时的官方资产名**：

- SDK `sc-5.0.5`：`starcitizen-sdk-sc-5.0.5.zip`、`SHA256SUMS`。
- SDK `sc-5.0.4`：`starcitizen-sdk-sc-5.0.4.zip`、`SHA256SUMS`。
- StarDeck `v1.0.1`：`StarDeck-v1.0.1.zip`、`SHA256SUMS`。
- StarDeck `v1.1.0-beta.1`：`StarDeck-v1.1.0-beta.1.zip`、`SHA256SUMS`。

---

**报告结束。** 本报告为独立调研，不构成对任何社区项目/官方产品的安全性、兼容性或法律合规背书；使用前请以项目最新 LICENSE/NOTICE、官方当前文档与自己的实机测试为准。


