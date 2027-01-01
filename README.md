# 星巡者·星枢 v1.9.6

[English](README.en.md) · [下载最新安装包](https://github.com/ar-adai/sc-starhelm/releases/latest) · [v1.9.6 更新说明](docs/releases/v1.9.6.md) · [历史详解与数据口径](docs/CHANGELOG_ARCHIVE.md)

[![星巡者·星枢飞船页实机画面：三表、全息舰影、四面护盾弧与告警灯矩阵](docs/screenshots/ship_zh.png)](docs/screenshots/ship_zh.png)

## 你只管飞，答案已经在屏幕上。

量子还剩几秒？哪一面盾最薄？刚才那一炮落在哪儿？

**不用记键位，也不用手动翻页。看向屏幕，读数就在那里。**

星巡者·星枢是《星际公民》的实时遥测驾驶舱。只读本机 `127.0.0.1:2942` 的官方遥测服务（gRPC，SDK 5.0 协议 `sc.game.telemetry.v1`）；不读游戏内存、不注入代码、不修改游戏文件、不上传数据。

**未收到真实遥测前只显示等待窗口，不臆造、不模拟任何数值。**  
手机 / 平板 / 第二台显示器连同一 Wi-Fi，扫码即可打开只读副屏驾驶舱。

> **Windows x64 · v1.9.6（已发布）**　[下载安装包](https://github.com/ar-adai/sc-starhelm/releases/latest) · [GitHub Release](https://github.com/ar-adai/sc-starhelm/releases/tag/v1.9.6)
> QQ群：1136648128 / oopz：203931 · 网盘：[星际公民遥测显示](https://pan.baidu.com/s/1_NTfW64sHHzbZ9fb5zkAFA?pwd=31c3)（提取码 `31c3`）

## 从坐进驾驶席的那一刻起

[![飞船页实机画面：顶部三表与罗盘、中央全息舰影与四面护盾弧、武器与对抗措施、告警灯](docs/screenshots/ship_zh.png)](docs/screenshots/ship_zh.png)

顶部航速 / 氢 / 量子三表与实时罗盘，中央全息舰影配四面护盾弧，左侧系统状态与 IFCS，右侧武器、诱饵弹 / 噪声场与船体护盾余量，底部 2×5 告警灯矩阵。v1.9.6 可按船型自适应量程，加力余量与游戏 HUD 加力条同口径。

## 人物状态，从合约到心跳

[![人物页实机画面：合约、骨骼图、生命血氧水分食物环与心率心电波形](docs/screenshots/character_no_ocr_live_v182.png)](docs/screenshots/character_no_ocr_live_v182.png)

[![追踪合约长标题与进度缓存](docs/screenshots/character_contract_zh.png)](docs/screenshots/character_contract_zh.png)

左侧追踪合约与人员记录，右侧骨骼图与生命 / 血氧 / 水分 / 食物 / 药物等级环。心电波形随真实心率逐拍绘制；百分比按游戏面板整数截断，药物浓度只显示遥测的 0–3 级，不做 OCR、不猜百分比。

## 这一跳，到哪儿、还剩多远

[![量子跃迁星图：起点到目的地、插值位置、进度与 ETA](docs/screenshots/starmap_quantum_tracking_zh.png)](docs/screenshots/starmap_quantum_tracking_zh.png)

[![可交互星图：斯坦顿 / 派罗 / 尼克斯 284 个公开节点与当前位置](docs/screenshots/starmap_zh.png)](docs/screenshots/starmap_zh.png)

跃迁中自动画出起点 → 目的地、插值位置、进度条与 ETA；平时可拖动平移、滚轮缩放、搜索筛选，并定位「我」。v1.9.6 另提供三段式量子界面：飞船页充能卡 → 全屏量子航行页 → 中断过场。

## 扫描、矿脉与蓝图对照

[![扫描页实机画面：官方作业动作、本机 OCR 与矿石蓝图离线查询](docs/screenshots/scan_zh.png)](docs/screenshots/scan_zh.png)

作业模式按钮通过官方 `TriggerGameAction` 触发；扫描面板读数由本机离线 OCR 识别并人工校正；37 种矿石 / 1717 项蓝图离线查询。未读取扫描面板时显示 SCMDB 离线理论档案，明确标注非实时。

## 手机、平板、第二台显示器，扫码就连接

[![v1.9.6 等待遥测窗口右侧的副屏连接二维码](docs/screenshots/standby_second_screen_qr_v196.png)](docs/screenshots/standby_second_screen_qr_v196.png)

[![副屏只读驾驶舱网页：火控、量子跃迁、飞船状态与位置](docs/screenshots/second_screen_web_v196.png)](docs/screenshots/second_screen_web_v196.png)

电脑与手机 / 平板连同一 Wi-Fi，启动程序即可在等待窗口右侧看到二维码，扫码打开只读副屏驾驶舱；浏览器直接输入显示的地址也可以。二维码只编码 `http://<局域网IP>:<端口>/?t=<临时令牌>`，**绝不包含游戏遥测口令**；接口校验令牌，无令牌返回 403，网页只读、不接受任何控制指令。副屏跟随岗位换岗：坐进炮塔时火控区置顶，回到驾驶席恢复飞行概览。局域网传输未加密，请只在可信网络使用。

## 把想看的字段贴在屏幕角落

[![悬浮窗设置页：字段勾选、屏幕角落、边距、字号与不透明度](docs/screenshots/overlay_zh.png)](docs/screenshots/overlay_zh.png)

| 实时悬浮窗渲染（真实样本帧） | 临时拖动模式 |
| --- | --- |
| ![置顶悬浮窗实时渲染](docs/screenshots/overlay_preview_zh.png) | ![金色边框与自动锁定提示](docs/screenshots/overlay_drag_mode_zh.png) |

默认置顶且鼠标穿透，148 项真实遥测字段自由勾选，不抢焦点；所有开关都在主界面设置，拖动后自动锁定并恢复穿透。

## 该响的时候才响

[![语音提示设置：SAPI 或自定义 TTS、16 条告警文案逐条试听](docs/screenshots/voice_zh.png)](docs/screenshots/voice_zh.png)

16 条告警文案可逐条改写并试听，顶栏一键开关。护盾受击、导弹来袭、量子跃迁、燃料不足、生命体征危急、断线等只在真实事件触发时播报；主动关盾与量子校准期间静默，燃料不足须连续低值 2 秒才报。

## 外观、语言与连接，一处设置

[![设置页：遥测连接、主题强调色、界面语言与诊断包导出](docs/screenshots/settings_zh.png)](docs/screenshots/settings_zh.png)

四种主题与自定义强调色即时生效，简体中文 / English 离线切换；口令自动从游戏配置只读发现，无需手填；日志与诊断包可一键导出用于提 Issue。

## 不连游戏也能先看看

[![等待遥测窗口：口令自检与离线入口](docs/screenshots/standby_offline_entry_zh.png)](docs/screenshots/standby_offline_entry_zh.png)

[![离线系统页与左侧栏常驻自愿赞助入口](docs/screenshots/offline_system_sidebar_sponsor_v182.png)](docs/screenshots/offline_system_sidebar_sponsor_v182.png)

未开游戏时可直接进入人物 / 系统 / 设置等离线页面，实时数值一律显示「— / 未上报」，绝不生成模拟数据；真实遥测到达后自动切回驾驶舱。

## 与游戏 HUD 同口径

| 游戏内加力 HUD | 游戏内对抗措施 HUD |
| --- | --- |
| ![游戏加力条](docs/screenshots/game_hud_boost_live.png) | ![游戏诱饵弹与噪声场读数](docs/screenshots/game_hud_countermeasures_live.png) |

加力余量取官方 `boost.reserves`（即游戏 HUD 加力条），对抗措施按官方 `Countermeasures` 汇总为「诱饵弹 · 噪声场」，与游戏内显示一致。

---

## 三步开始

1. 下载并解压 [最新安装包](https://github.com/ar-adai/sc-starhelm/releases/latest)，双击 `星巡者·星枢安装向导.exe`（默认安装到 `%LOCALAPPDATA%\Programs\星巡者·星枢`）。
2. 游戏内 **Options → Comms, FOIP, VR & Head Tracking → 滚到最下方**，将 **Game Telemetry** 设为 Yes；建议同时开启 **Game Telemetry Actions** 与 **Game Telemetry Debug Info**。
3. 启动星巡者·星枢，口令自动发现，收到真实遥测立即切入驾驶舱。若提示 `UNAUTHENTICATED` 为口令不符，`UNAVAILABLE` 为游戏内遥测开关未开。

## 边界与来源

- 只读本机官方遥测；不读内存、不注入、不修改游戏文件、不上传数据。
- 星图节点、矿脉与蓝图为社区公开离线数据；分片区域由分片 ID 推断；官方服务器状态取自 RSI Status 公开状态页。完整字段说明与逐版本修订记录见 [历史详解与数据口径](docs/CHANGELOG_ARCHIVE.md) 与 [CHANGELOG.md](CHANGELOG.md)。
- 非官方社区工具，与 Cloud Imperium Games / Roberts Space Industries 无隶属或背书关系。

联系方式：QQ群：1136648128 / oopz：203931  
通过网盘分享的文件：星际公民遥测显示  
链接: https://pan.baidu.com/s/1_NTfW64sHHzbZ9fb5zkAFA?pwd=31c3 提取码: 31c3

*注：驾驶舱画面取自 v1.6–v1.8 实机遥测截图；等待窗口副屏二维码与副屏网页为 v1.9.6 实拍。v1.9.6 还新增量子三段式、火控换岗页与飞船页样式定稿，实际界面以最新版为准。*
