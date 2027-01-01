# 更新记录 · Changelog

版本号规则：`MAJOR.MINOR.PATCH`。新增功能升 MINOR，问题修复、文案与数据刷新升 PATCH。
详细的技术说明、验证记录与限制见 [README.md](README.md)；英文概览见 [README.en.md](README.en.md)。

## [1.9.6] - 2027-01-01

新增功能：量子跃迁三段式（飞船页充能卡 → 全屏量子航行页 → 中断过场，进度条端点显示当前舰船全息模型）、火控岗位换岗页、副屏二维码连接；飞船页按用户样图定稿（量子卡去除量子燃料行、航向带缩宽与飞船控制卡加高、加力余量改量子充能式平滑圆角条）。无遥测协议变化。

## [1.9.5] - 2026-12-31

航向与高度修复：深空无行星参考时官方遥测 heading 冻结，归一化改为 null，罗盘显示「无航向数据」并附说明，接近行星恢复实时航向；深空 radar_altitude/altitude 的 FLT_MAX 占位值归一化为空，不再显示 3.4e38 米的离谱数值。无遥测协议变化。

## [1.9.4] - 2026-12-31

更新提示修复：设置页「检查更新」的新版本弹窗改为精简摘要（只取本版改动要点、去 Markdown 符号、限长），不再显示整篇 Release 原文；完整说明点「打开发布页」。无遥测协议变化。

## [1.9.3] - 2026-12-31

修复版：① 卸载入口——注册表卸载命令改由主程序 `星巡者·星枢.exe --uninstall` 启动；开始菜单新增「卸载 星巡者·星枢」快捷方式；安装目录增加可双击的 `卸载星巡者·星枢.cmd`；卸载脚本改名 `uninstall.ps1` 并增加置顶确认框、错误提示与切出安装目录处理；真实桌面路径修正（`桌面` 而非空壳 `Desktop`）。② 待机页显示条件——恢复/死亡/舰船损毁/重生加载等「游戏中」无 actor/vehicle 子帧时不再退回「等待遥测数据」待机窗口，留在驾驶舱并清空缺失数值；只有启动等待连接与游戏回到主菜单（GAME_STATE_FRONT_END）时才显示待机页；数据超时也不再切回待机页。无遥测协议变化。

## [1.9.2] - 2026-12-31

修复版：系统页游戏时间改为本机可读时间（`YYYY-MM-DD HH:MM:SS`）并新增宇宙时间行；分片区域只保留由 `shard_id` 前缀推断的结果，去掉与游戏内不一致的「分片 020」；分片名称标注「未上报（游戏客户端未发送该字段）」，说明官方遥测不含在线人数；最小窗口下系统页启用竖向滚动、指标数值自动缩字，消除文字重叠；修复待机窗口锁最大尺寸导致驾驶舱最大化按钮不可用。无遥测协议变化。

## [1.9.1] - 2026-12-30

更名维护版：产品中文名由“星寻者·星枢”更正为“星巡者·星枢”（英文标识 StarHelm 不变）。界面标题、安装向导、卸载脚本、快捷方式、默认安装目录（`%LOCALAPPDATA%\Programs\星巡者·星枢`）、卸载登记、i18n、README/发布文档与仓库文件同步更新；功能与 v1.9.0 相同，无遥测协议变化。因更名重新发布，版本号升至 1.9.1。

## [1.9.0] - 2026-12-30

首个 1.9 系列发布：合并 2026-12-30 工作区批次的全部改动（飞船页重排与亮灯飞船按钮/45 项按钮页、语音自定义告警与音色设置、官方 StarDeck 语义对齐、悬浮窗 148 项字段、人物合约详情修复、客户端更新检查）。

### 飞船页
- 压缩顶部仪表/面板最小高度并重排最小窗口布局：1180×720 窗口下，系统状态 7 行全部可见，**雷达不再被裁掉**。
- 按用户第二次截图反馈再调：航速/氢/量子仪表紧凑到 320px 固定框内；氢燃料、量子燃料名称不再画进表盘，改为表盘下方的彩色名称，油箱图标与 SCU 读数紧随其下；加力/过载面板缩到 104px，窄宽度下航向只显示每 30° 的刻度数字避免重叠。
- 移除重复的「余量」卡（护盾已有中央弧形显示）；**船体血量条移入舰载识别卡底部**。按钮区可滚动以容纳玩家选择的任意数量按钮。
- 按用户给出的旧版布局截图（红框 = 整行仪表带 + 右侧竖排两卡）恢复布局：顶部仪表带**占满整页宽度并恢复旧版整行比例**（航速/氢/量子表组 47.5% / 加力 13% / 过载 13% / 方向 26.5%，按用户要求方向带再向左延伸一点）；原先固定 320/104/104/288 宽度的紧凑版会让整组缩在左侧、中间留出大段空白，现取消这些固定宽度，并按旧版整行比例重新铺开对齐到整行（最小宽度降到 110/200，在页面约 1004 宽的最小窗口下也能完整放下）；氢/量子名称仍按用户此前要求在表盘下方。右列按旧版竖排 **「飞船控制」+「武备与对抗措施」** 两张卡，整列与「舰船识别」上下对齐、总高度完全一致（回退上一版把武备挪到底排的临时做法）；底排恢复旧版三张卡（告警灯/高度/位置）。已补回归断言：罗盘右缘对齐页边距 16px、右列上下边界与舰船识别一致、两卡上下叠放不重叠、底排三卡同排同高。**新版功能保留**（45 项飞船按钮、亮灯按钮、船体条在舰船识别卡底部等）。
- 按钮使用 `ship_actions.py` 解析官方动作，只在 `ListTriggerableActions` 实际列出、已登舰且状态可判定时启用；默认 6 个：门锁开关、舱门开关、呼叫空管、外部灯光、起落架、扫描脉冲。
- 按钮改为告警灯风格：深色=关闭，亮色+LED 光晕=开启；亮灭由当前遥测驱动，玩家在游戏里手动开门/开灯/放起落架也会亮。点击有 2.5 秒乐观反馈，遥测确认或超时后回到真实状态；被拒绝的动作不会留下假亮灯。呼叫空管、扫描脉冲等无持续状态的动作为瞬时亮起，约 1.2 秒后熄灭。
- 删除旧普通 `QPushButton` 状态后缀；完整状态与解析原因放进悬停提示，避免按钮文字因“未上报”等后缀变长。
- 点击按钮经既有 `TriggerGameAction` 通道发送，结果回填到飞船页；不注入按键、不读游戏内存。
- 新增侧栏页 **「飞船按钮」**（在「悬浮窗」下方、「设置」上方）：`ship_buttons_page.py` 用可选灯钮列出 **45 项**官方动作候选，分组为舱门/飞行与能源/供电/IFCS/武器与扫描/通讯与工具；可搜索、全选当前、清空当前、保存并应用、恢复默认。配置写入 `config.json` 的 `ship_buttons`（空数组表示全部隐藏），启动时应用；`ShipPage.set_visible_buttons()` 按配置重建按钮，未知键丢弃、重复键去重。
- 对照官方 `cig-oss/sc-stardeck-plugin` 的 `state_toggle.rs` / `fields.toml` 修正状态语义：IFCS 按钮亮灯按 `Availability.enabled`（驾驶员设置）而不是 `active`；缺失的 Availability 保持 unknown（`core.normalize` 不再把未上报字段补成 `enabled=false/active=false`）；缺失设置不生成假“关闭”。万向节按钮改为官方反向语义——亮=万向节自由/未锁（`gimbals_locked=false`）；同时新增灯光增强（`v_light_amplification_toggle`，优先 turret 值，回退 flight 设置）、总电源（9 个供电布尔全开才亮）和 6 个官方武器设置开关（交错射击/精确瞄准线/单准星/滞后准星/准星淡出/武器界面放大）。
- 武器/炮塔/力反馈归一化改为尊重 protobuf 消息 presence：`weapons`、`turret`、`force_feedback` 未上报时不再生成空对象或全 0 字段，避免按钮/悬浮窗显示假 0。

### 人物合约
- 修复合约详情缓存：仅在**同一 revision** 复用 details；新 revision 尚未带详情时不会把旧合约当成新合约显示。
- 面板显示官方 `ContractDetails` 的全部字段：标题、发布方、当前目标、完成数/总数、截止剩余时间、合约编号、revision 与是否同修订缓存；若游戏没有可见目标则明确说明。官方协议不提供完整描述、奖励或未追踪合约，界面不再让玩家误以为内容被 UI 截断。

### 语音
- 新增 `voice_commands.py`：Windows System.Speech 本机简体中文离线识别；不录音、不上传、不自动下载模型/语言包。缺少中文识别组件时明确提示。
- 支持关闭/语音演练/实飞指令、唤醒词/连续识别、可改唤醒词（2–8 个汉字）、置信度门槛（55–98%）。
- 42 条指令（191 个内置说法）：舱门/门锁、空管、起落架、三种供电、主模式、耦合/巡航、灯光、扫描、万向节、星图、MobiGlas、手电/头盔、6 类遥测查询；全部经同一状态/白名单校验。危险动作（弹射/自毁/紧急撤离/抛货）不开放语音。
- 支持在语音页逐行自定义说法（`指令 = 说法1，说法2`），自定义说法不会绕过白名单；可随时删除。原自定义 SAPI 发音人和本地 TTS 命令设置保留。
- **真正的自定义告警**：新增 `custom_alerts.py`，玩家可在「提示文字与自定义告警」卡点 **「＋ 新增告警 / 播报文字」**，自选监测项目（护盾/船体/氢/量子燃料/加力/G/速度/高度/垂直速度/生命/血氧/食物/水分/心率/体温/辐射/外部温度/诱饵弹/噪声弹/信用点/跃迁准备/校准/ETA/距离等 34 项数值，以及量子状态/起落架/VTOL/舱门/门锁/外部灯光/主模式/操作模式/三项供电/着陆状态等状态项）、条件（低于/低于或等于/高于/高于或等于，等于/不等于）、阈值、冷却时间、告警名称与播报文字，可启用/暂停、编辑、删除、试听；规则从“不满足”变为“满足”时播报一次，恢复后再次满足才再播报，缺失遥测不会触发，播报文字支持 `{name}`、`{value}`、`{unit}`。配置写入 `config.json["custom_alerts"]`，启动时加载并在 `_voice_alerts` 中与内置告警一起送入语音队列；进入等待窗口时重置边沿状态。
- 内置告警从 16 项扩展到 **22 项**（新增船体受损、接近警报、着陆前检查起落架、诱饵弹不足、噪声弹不足、已着陆），均有默认播报与悬停说明。
- 语音页新增**音调**（`voice_pitch`，-10..10，SSML prosody，0 不启用 SSML）、**测试命令**按钮（真实执行一次自定义 TTS 命令，检查退出码或 `{out}` 生成的 wav，并在界面显示成功/失败原因）、**填入模板**、**打开系统语音设置**（`ms-settings:speech`）、**刷新音色**与 **「如何添加/切换音色？」** 五节说明对话框（音色来源、如何安装更多 Windows 语音包、切换与试听、只有一个音色时怎么办、自定义 TTS 命令是什么）。音色来源为「系统音色」时列出本机已安装 SAPI5 音色并显示检测数量；为「自定义 TTS 命令」时明确说明系统音色/语速/音调/音量不作用于该命令，可在模板中使用 `{voice}`、`{rate}`、`{pitch}`、`{volume}`。命令模板为空时保存会被阻止并给出提示。
- 语音页自定义告警行改为与下方内置告警一致的三列对齐：左列（启用勾选 + 告警名称/条件）、中列播报文字 QLineEdit（可直接修改，同 `_save` 一起持久化）、右列 56px「试听」按钮；「编辑」「删除」改为右列下方的小链接，不破坏主列对齐。自定义行与内置行共享第 0 列宽度，输入框与试听按钮上下对齐（回归断言已校验）。
- 实测本机 SAPI 仅检测到 Microsoft Huihui Desktop 与 Microsoft Zira Desktop；OneCore 注册表中的 Kangkang/Yaoyao 无法通过 WinRT `SpeechSynthesizer` 初始化（Internal Speech Error），因此界面明确说明并引导安装语音包，不混淆“系统里存在注册表项”和“SAPI 可用音色”。试听失败会显示失败信息；语音页面新增英文词条（en.json 增加 81 条）。新增 `build/_test_voice_customization.py` 回归（22 项内置告警、自定义规则边沿/冷却/状态匹配/非法规则剔除、界面状态、真实 TTS 探针、增删改规则、保存持久化、对话框预填/切换、主窗口接入）。

### 悬浮窗
- 项目由 16 项扩展到 **148 项**，覆盖协议里的角色体征/环境/位置、追踪合约、舰船、飞行仪表/IFCS、电源、护盾面、10 个告警灯、量子、武器/反制、炮塔、游戏状态、调试/网络/服务器性能、事件、角/线反馈三轴的阻力与阻尼、遥测序号等。
- 页面提供搜索、「全选当前」「清空当前」、分组双列；配置仍按 `overlay_items` 保存，未知项目自动丢弃。没有上报的字段继续跳过、不补造 0；悬浮窗仍默认穿透、置顶、不抢焦点。
- 归一化补充了 `force_feedback.angular/linear` 与 `game.debug.universe_time`（官方 schema 已有，之前未显示）。

### 客户端更新
- 设置页新增「版本与更新」与「检查更新」；启动后 3.5 秒自动检查（测试窗口/隐藏窗口不弹窗）。
- 发现新版本后弹窗：下载并安装 / 复制镜像链接 / 打开发布页 / 稍后提醒 / 跳过此版本。
- 先用 GitHub Releases API；失败后按配置的镜像前缀尝试 `update-manifest.json` 和镜像 API。下载安装包后强制校验 SHA-256；缺失或不匹配拒绝安装。校验通过后启动已下载的安装向导，主程序退出。
- 新工具 `tools/make_update_manifest.py` 生成发布附件清单；发布时必须把 `update-manifest.json` 上传到同一 Release，镜像回退才可用。v1.9.0 的 Release 已上传该附件。

### 调研与验证
- 新增 [docs/research/sc-telemetry-community-2026-12-30.md](docs/research/sc-telemetry-community-2026-12-30.md)：官方 SDK/StarDeck 当前发布核对、128 个社区仓库分类、星桥专项与官方边界。
- 新增 `build/_test_upgrade_batch.py`，覆盖缩放布局、合约缓存、对话口令/演练/实飞、148 项悬浮窗、镜像清单与 SHA-256 下载；并重跑原有项目回归。未对安装版注入任何模拟遥测，未修改用户配置。
- 本版本发布为 **v1.9.0**；`theme.py` / `installer/setup.py` / Windows 版本资源均已升至 1.9.0。

### 安全软件误报与签名
- 核对确认当前主程序、安装向导和旧构建全部 `NotSigned`，本机证书库没有代码签名证书。**不能承诺 360/Windows Defender/SmartScreen 不拦截**。
- 两个 PyInstaller spec 增加 Windows 版本资源（`assets/windows/starhelm_version.txt`、`installer/version_setup.txt`）：FileDescription/ProductName/CompanyName/FileVersion/ProductVersion/OriginalFilename；不改版本号。
- 新增 `tools/sign_release.ps1`（PFX 导入或已有证书指纹、SHA-256、RFC3161 时间戳、逐 EXE 验证）与 `tools/check_release_security.ps1`（报告签名/版本资源/SHA-256，`-RequireSigned` 作为发布门禁，退出码 2）。
- 新增 [docs/security-and-signing.md](docs/security-and-signing.md)：说明 PyInstaller 未签名误报原因、构建后签名顺序、签名必须先于打 payload ZIP、360 误报反馈与 Microsoft 文件提交入口、SmartScreen 信誉积累与不能保证的事项。
- 本机 Windows Defender 命令行扫描未能运行（`0x80004005`），360 无可命令行调用状态；因此本轮没有“杀毒全绿”结论，需要真实签名和厂商复核后才能评估。

## [1.8.2] - 2026-12-29（含同版本修订；版本号未变）

### 移除人物页「人员记录」卡中的赞助入口
- 用户圈出人物页人员记录卡底部的旧入口并说明那不是要求放置的位置。v1.8.1 在新增侧栏入口时错误保留了 v1.7.0 的卡内入口；本版改正为**只在左侧栏底部保留一个「❤ 自愿赞助」入口**（`app.Sidebar.btn_sponsor`，所有页面常驻）。
- `pages2.RecordsPanel` 不再创建 `SponsorButton`；`CharacterPage` 不再连接 `records.btn_sponsor`，删除 `_open_sponsor()`；`pages2.py` 移除 `from sponsor import SponsorButton`。赞助弹窗仍由 `MainWindow._open_sponsor()` 打开，内容与完全自愿声明不变。
- 人物页不再有任何赞助按钮或入口；侧栏入口仍是 150×34，位于版本标签上方，最小窗口 1180×720 下完整可见。

### 同版本修订：完全移除人物页药物浓度 OCR（版本号保持 1.8.2）
- 按用户选择，人物页药物浓度**只显示官方遥测 `intoxication_level` 的 0–3 级**，完全移除 OCR：删除「读取药物浓度（游戏面板）」按钮、「自动（15 秒）」复选框、OCR 状态行，以及 `pages2.py` 中的 `_DRUG_OCR_ROI`、`_DRUG_PCT_RE`、`_DRUG_LABEL_RE`、`_DrugOcrBridge`、`parse_drug_ocr_result()`、`VitalsBoard.set_drug_ocr()` / `_drug_ocr`、`CharacterPage.drug_ocr_changed` 与相关状态、桥接、定时器、读取/自动方法、`showEvent`/`hideEvent` 和草稿语言重译。
- 保留扫描页的本机 OCR；`QGuiApplication`、`scan_reader` 仅从人物页相关代码移除。版本号按用户要求不变（`theme.py`、`installer\setup.py` 仍为 `1.8.2`）。
- 更新 `build\_test_character_live.py`（移除 OCR 解析与模拟读取测试，改为断言控件、属性、方法与提示中均无药物 OCR；输出 `CHARACTER / VITALS / STARMAP TRACK TEST OK`）。同版本修订后的完整回归全部通过。
- 真实游戏实测：安装版 v1.8.2（pid 24248）连接运行中的 `StarCitizen.exe` 真实遥测（约 20 帧/秒），人物页显示真实 85% 生命、59 次/分钟、0 级药物浓度，且没有 OCR 行；实机截图 `docs/screenshots/character_no_ocr_live_v182.png`。
- 重新构建并覆盖安装（版本号仍为 1.8.2）：exe **4,029,208 B**（SHA-256 `e175b322085cec66b06710959350bcd2194c6ce44d786f4f5034879473399b6c`）、payload **172,608,226 B**（SHA-256 `7ab88f374e94ee48d4e49a6bd9349d94bfdbc7326b565aaf7c383454936e46de`）、安装向导重新构建（1,968,221 B）、归档 `StarHelm-v1.8.2-installer-win64.zip` **183,610,095 B**（SHA-256 `cdf573c8e68fb80bdd671f2d262486f469f6c64463fff90626fad462150906e0`）。覆盖安装保留用户配置。
- 教程视频重做：神经语音旁白（`zh-CN-YunxiNeural`，-12%）、8:36、全部实机画面取自本次运行中游戏的真实遥测、去除中段赞助与药物 OCR 讲解、仅片尾保留指定赞助声明。新版已发布到 B 站：<https://www.bilibili.com/video/BV1822czXEiR>（BV1822czXEiR，2026-12-29 01:53:23）；旧稿已删除。

### 同版本修订 2：修复安装向导图形界面崩溃（版本号保持 1.8.2）
- 用户安装时，安装向导启动即报 `TclError: expected integer but got "9.5"`。原因是 `installer/setup.py` 的 Tk 字体大小使用了浮点数 `9.5`，Tk 要求整数；此前只验证过静默安装，没有覆盖 GUI。
- 修复：说明标签、浏览按钮、三个复选框的 `font=("Microsoft YaHei UI", 9.5)` 全部改为整数 `9`。版本号仍为 `1.8.2`。
- 加固：`do_install()` 改为在系统临时目录创建 `starhelm-unzip-*` 解压并在 `finally` 清理；清空旧安装目录时若删除失败不再静默忽略，避免 `_internal\_internal` 嵌套。
- 验证：隐藏源码窗口构建 GUI 通过；重新打包后实际启动向导并通过 GUI 完成一次覆盖安装（“安装完成”）。打包版 `--silent` 从本地 Temp 路径运行返回 `INSTALL_OK`（退出码 0），安装 680 文件，主程序哈希与 dist 一致，注册表 `DisplayVersion=1.8.2`、`EstimatedSize=403642` KB，用户配置保留。若从工作区路径直接运行被安全软件拦截，可能出现 `WinError 5`；将安装包移到本地路径、关闭旧实例并允许安全软件放行后重试。
- 重新打包：安装向导 exe **1,968,221 B**（SHA-256 `1f7a56776f88a978a9a380ffe5865d10f260f410ef766e34199a8d50452c9394`）；归档 `StarHelm-v1.8.2-installer-win64.zip` **183,610,095 B**（SHA-256 `cdf573c8e68fb80bdd671f2d262486f469f6c64463fff90626fad462150906e0`）；`SHA256SUMS-v1.8.2.txt` 已更新，GitHub Release 附件与说明同步替换。

### 验证
- `build\_test_offline_pages.py` 改为断言人物页 `findChildren(sponsor.SponsorButton) == []`、`records` 无 `btn_sponsor`、人物页无 `_open_sponsor`；侧栏入口可见并仍能打开隐藏 `SponsorDialog`；输出 `OFFLINE PAGES TEST OK`。
- `build\_test_sponsor.py` 重写为隐藏 `MainWindow` 回归：进入离线人物页后验证人物页无赞助入口、侧栏唯一入口打开同一收款码窗口，并核对中英文文案与两张收款码；输出 `SPONSOR DIALOG TEST OK`。
- 本次实际运行通过：`python -m py_compile`（根目录全部 `.py`）、`build\_test_offline_pages.py`、`build\_test_sponsor.py`、`build\_verify_i18n.py`、`_verify_ui.py`、`build\_test_character_live.py`、`build\_test_telemetry_semantics.py`、`build\_test_weapon_localization.py`。悬浮窗逻辑未改动。
- 安装版 v1.8.2 实测（游戏未运行、无任何模拟遥测）：启动日志 `2026-12-29 01:30:22,181 INFO === 启动 v1.8.2 pid=24248 ===`；离线人物页无障碍树中只有一个 `Cockpit.Sidebar.SponsorButton`「自愿赞助」、侧栏 `v1.8.2 · 非官方社区工具`；人员记录卡内没有赞助按钮；离线系统页侧栏入口仍在。无假遥测服务。
- 构建（本机 v1.8.2）：exe **4,029,208 B**，SHA-256 `e175b322085cec66b06710959350bcd2194c6ce44d786f4f5034879473399b6c`；dist 679 文件 / 394.2 MB；catalog 89,062 B（SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`）；payload **172,608,226 B**（SHA-256 `7ab88f374e94ee48d4e49a6bd9349d94bfdbc7326b565aaf7c383454936e46de`）；安装向导 **1,968,221 B**（SHA-256 `1f7a56776f88a978a9a380ffe5865d10f260f410ef766e34199a8d50452c9394`）；静默安装 `INSTALL_OK`；注册表 `DisplayVersion=1.8.2`、`EstimatedSize=403642` KB；安装目录 680 文件；安装副本 exe 哈希与 dist 一致。
- 覆盖安装未重置用户配置；`overlay_enabled=False` 仍为用户此前自行关闭悬浮窗的状态。
- 本机归档 `release\StarHelm-v1.8.2-installer-win64.zip`：**183,610,095 B**，SHA-256 `cdf573c8e68fb80bdd671f2d262486f469f6c64463fff90626fad462150906e0`；`release\SHA256SUMS-v1.8.2.txt` 已生成。
- **已发布到 GitHub**：tag `v1.8.2`，Release <https://github.com/ar-adai/sc-starhelm/releases/tag/v1.8.2>，附件 `StarHelm-v1.8.2-installer-win64.zip` 与 `SHA256SUMS-v1.8.2.txt`。v1.8.1 / v1.8.0 / v1.7.0 / v1.6.1 / v1.6.0 本机构建均已被取代，未发布。

### 限制
- 赞助只有左侧栏底部一个入口，只显示本地收款码图片；不支持动态金额、订单状态、支付结果校验或赞助状态保存，完全自愿且不影响任何功能。
- 离线页面仍只提供界面、离线档案、设置与赞助，实时数值是占位符；真实遥测到达会自动切回在线驾驶舱（系统页），不保留离线页面停留位置。

## [1.8.1] - 2026-12-29（本机构建，已被 v1.8.2 取代，未发布）

### 左侧栏底部常驻「❤ 自愿赞助」
- `app.Sidebar` 新增 `sponsor_clicked = Signal()` 与底部 `SponsorButton`（`btn_sponsor`，粉色矢量爱心 +「自愿赞助」，150×34，位于版本标签上方）。**所有页面**（飞船、系统、人物、星图、扫描、表情、语音、悬浮窗、设置及等待窗口进入的离线页面）都可见，不再只有人物页能打开赞助。
- 点击侧栏入口经 `MainWindow._open_sponsor()` 打开模态 `SponsorDialog`（支付宝 / 微信支付收款码、完全免费声明）。该版本当时还错误保留了人物页人员记录卡底部原入口；v1.8.2 已将其移除。
- 1440×900 下按钮几何 `(13,834,150,34)`；最小窗口 1180×720 下为 `(13,654,150,34)`，仍在侧栏内且不遮挡版本标签。
- 英文标签为 `Voluntary Support`。赞助仍完全自愿：不联网、不参与支付、不校验付款、不保存赞助状态、不锁定任何功能。

### 清理假遥测测试痕迹（图一 `sponsor-test` / `123,456 aUEC`）
- 之前 v1.7.0 安装版验证时，为了让游戏关闭的安装版进入人物页，临时启动过本机假遥测服务 `build\_mock_telemetry_server.py`。该服务把测试用户名 `sponsor-test` 与虚构余额 `123,456 aUEC` 写进遥测帧，结果出现在用户实际运行的安装版顶栏；这不是游戏遥测或产品数据。测试方式不当，给用户造成干扰，抱歉。
- 该服务已停止，脚本已删除，端口 2942 已确认没有监听，配置中没有 `sponsor-test` 残留。v1.8.0 / v1.8.1 的安装版验证只使用等待窗口和无需遥测的离线页面，**没有注入假遥测**。以后不再向安装版注入测试数据；只用真实游戏遥测，或运行不会显示到桌面的源码离线测试。
- 源码页面测试继续在 `show()` 前设置 `Qt.WA_DontShowOnScreen`；赞助弹窗测试使用隐藏子类，不在桌面弹出 `python` 测试窗口。

### 验证
- `build\_test_offline_pages.py` 扩展并通过：
  - 离线系统页 `w.cockpit.sidebar.btn_sponsor` 可见、有图标、文本「自愿赞助」；`QTest` 点击打开 `SponsorDialog`（隐藏测试子类），确认能打开并关闭；
  - 1440×900 几何 `(13,834,150,34)`；1180×720 几何 `(13,654,150,34)`，完整位于侧栏内；英文为 `Voluntary Support`；输出 `OFFLINE PAGES TEST OK`。
- v1.8.1 实际运行通过：`python -m py_compile`（根目录全部 `.py`）、`build\_test_offline_pages.py`、`build\_test_sponsor.py`、`build\_verify_i18n.py`、`_verify_ui.py`、`build\_test_character_live.py`、`build\_test_telemetry_semantics.py`、`build\_test_weapon_localization.py`。悬浮窗逻辑本次未改动（v1.8.0 已通过其专项回归）。
- 安装版 v1.8.1 实测（游戏未运行、无任何模拟遥测）：启动日志 `2026-12-29 00:44:17,288 INFO === 启动 v1.8.1 pid=24148 ===`；等待窗口显示 v1.8.1 与三个离线页面按钮；离线系统页无障碍树可见侧栏 `SponsorButton`「自愿赞助」、`v1.8.1 · 非官方社区工具` 与顶栏「等待窗口」；点击侧栏入口成功打开「自愿赞助 · 星巡者·星枢」，无障碍树确认支付宝/微信支付收款码与文案，点「关闭」返回。全程没有启动假遥测服务。
- 构建（本机 v1.8.1）：exe **4,037,902 B**，SHA-256 `450fea83a030af12211f09e5bde1a12f910e5182f355f4e826f860e86a67e3c4`；dist 679 文件 / 394.2 MB；`ship_weapon_catalog.json` 89,062 B（SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`）；payload **172,616,219 B**（SHA-256 `e3db64485e57d38ecd1d820b40c077dfa5abe92d9b9d05b3d9e83cc93d41ad3d`）；安装向导 **1,968,229 B**（SHA-256 `c57d109c020d6ca9c5622a5c69a05f1e7ec210a58f0f3653a426b46a5732ba78`），构建目录 989 文件 / 189.7 MB；静默安装 `INSTALL_OK`；注册表 `DisplayVersion=1.8.1`、`EstimatedSize=403651` KB；安装目录 680 文件；安装副本 exe 哈希与 dist 一致。
- 覆盖安装未重置用户配置；`overlay_enabled=False` 仍为用户此前自行关闭悬浮窗的状态。
- 本机归档 `release\StarHelm-v1.8.1-installer-win64.zip`：**183,619,092 B**，SHA-256 `77b73c092d6887544480e650e0be857ccb9fc885fc81a565ce22f8390e1cfc91`；`release\SHA256SUMS-v1.8.1.txt` 已生成。
- **尚未上传 GitHub**：未 push、未打 tag、未创建/修改 Release、未上传资产；GitHub 最新已发布为 v1.8.2。v1.8.0 / v1.7.0 / v1.6.1 / v1.6.0 本机构建均已被取代，未发布。

### 限制
- 该版本曾同时存在侧栏入口与人物页入口；v1.8.2 已移除人物页旧入口。两个入口原本都只显示本地收款码图片，完全自愿且不影响任何功能。
- 离线页面仍只提供界面、离线档案、设置与赞助，实时数值是占位符；真实遥测到达会自动切回在线驾驶舱（系统页），不保留离线页面停留位置。

## [1.8.0] - 2026-12-29（本机构建，已被后续版本取代，未发布）

### 等待遥测窗口：无需遥测直接打开页面
- 等待遥测窗口内容高度 360→410（窗口约 562×442），新增「无需遥测，可直接打开页面：」标题和三个按钮：**人物 / 赞助**、**设置**、**全部页面**。`StandbyContent` 新增 `open_page = Signal(str)`，`MainWindow._show_offline_pages(key)` 负责离线切换：
  - `character` → 人物页（离线），人员记录卡底部「❤ 自愿赞助」仍可打开收款码窗口；
  - `settings` → 设置页（离线）；
  - `""` → 进入完整驾驶舱外壳（默认系统页），侧栏全部页面可切换；表情/扫描动作因没有实时动作列表而不可用。
- 离线进入前清空 `_last_frame`、`_frame_times`、悬浮窗和旧状态；以空数据刷新所有页面，实时数值显示「— / 未上报」，不显示旧帧、模拟数据或编造数值。
- 离线页面模式下，顶栏新增 **「等待窗口」** 按钮（`TopBar.set_offline(True)`，仅离线模式可见），点击返回等待窗口；真实遥测到达时 `_show_cockpit` 隐藏该按钮并恢复在线驾驶舱。离线模式不持久化、不写配置。
- 英文：`Character / Support`、`All Pages`、`Waiting Window` 等已翻译；离线页面标题为 `Offline Pages (waiting for telemetry)`。
- 新增/调整：`pages2.StandbyContent` 按钮与 `open_page` 信号、`app.TopBar.back_to_wait` 信号与 `set_offline()`、`MainWindow._show_offline_pages()`；等待窗口尺寸在 `MainWindow` 初始化 / 待机切换中统一为 560×410。

### 修正源码测试弹出的 `python` 独立人物页
- 用户看到的标题为 `python`、没有侧栏的独立人物页，是源码验证脚本 `CharacterPage.show()` 弹出的测试窗口，不是安装版功能或第二个应用窗口。现已把所有页面类源码测试改为在 `show()` 前设置 `Qt.WA_DontShowOnScreen`，赞助弹窗测试使用隐藏的测试子类，不再出现在桌面；安装版正常只显示主窗口，点击赞助时才打开模态收款码窗口。

### 验证
- 新增 `build\_test_offline_pages.py`（隐藏窗口的源码页面测试）：
  - 等待窗口 560×410、三个按钮存在且可见；点击「人物 / 赞助」进入驾驶舱栈页，人物页 `records.btn_sponsor` 可见，`_last_frame is None`、`_data_live=False`，顶栏「等待窗口」按钮可见，标题含「离线页面（等待遥测）」；
  - 顶栏「等待窗口」返回等待窗口；「设置」进入离线设置页；「全部页面」进入系统页且侧栏全部按钮可见；英文按钮为 `Character / Support / Settings / All Pages`、顶栏为 `Waiting Window`；输出 `OFFLINE PAGES TEST OK`。
- 安装版 v1.8.0 实测（游戏已退出、无遥测）：启动日志 `2026-12-29 00:37:43,472 INFO === 启动 v1.8.0 pid=24852 ===`；等待窗口显示 v1.8.0 与三个按钮；「人物 / 赞助」进入离线人物页（顶栏「等待窗口」、实时值为占位、底部「自愿赞助」可用）；点「自愿赞助」成功打开收款码窗口；关闭后点顶栏「等待窗口」返回；「设置」进入离线设置页；全程没有游戏或模拟遥测。
- 其他回归：`python -m py_compile`、`_verify_ui.py`、`build\_verify_i18n.py`、`build\_test_character_live.py`、`build\_test_telemetry_semantics.py`、`build\_test_sponsor.py`、`build\_test_overlay.py`、`build\_test_overlay_integration.py`、`build\_test_weapon_localization.py` 均通过；页面类测试不再弹窗。
- 构建（本机 v1.8.0）：exe **4,037,384 B**，SHA-256 `f6c62d0fd1e5cf100e6fcd0d65ae563d58d4754d53b349601ef3834879f928dc`；dist 679 文件 / 394.2 MB；`ship_weapon_catalog.json` 89,062 B（SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`）；payload **172,616,552 B**（SHA-256 `64a0e279c3ae65dba11d0c3cea15182dddd73ef37e005b2ffb7b25eb3506ebb7`）；安装向导 **1,968,229 B**（SHA-256 `d920db77a2172623f032aa3d45148630bad4181c3ec64d07efa9134943e0c228`），构建目录 989 文件 / 189.7 MB；静默安装 `INSTALL_OK`；注册表 `DisplayVersion=1.8.0`、`EstimatedSize=403650` KB；安装目录 680 文件；安装副本 exe 哈希与 dist 一致；两张赞助收款码仍在。
- 覆盖安装未重置用户配置；`overlay_enabled=False` 仍为用户此前自行关闭悬浮窗的状态。应用当前停在等待窗口，游戏未运行。
- 本机归档 `release\StarHelm-v1.8.0-installer-win64.zip`：**183,619,609 B**，SHA-256 `109cb44272b1e4ea4c1646e8ebe92d0d02db79565b011320ac982c3bd29076d2`；`release\SHA256SUMS-v1.8.0.txt` 已生成。
- **尚未上传 GitHub**：未 push、未打 tag、未创建/修改 Release、未上传资产；GitHub 最新已发布为 v1.8.2。v1.7.0 / v1.6.1 / v1.6.0 本机构建均已被取代，未发布。

### 限制
- 离线页面只提供界面、离线档案、设置和赞助入口；实时数值是占位符，表情/扫描动作因没有实时动作列表而不可用。真实遥测到达时会自动切回在线驾驶舱（系统页），不会保留离线页面的停留位置。
- 等待窗口变大到约 562×442；双击等待窗口空白处仍可重新连接。
- 页面类测试的 `WA_DontShowOnScreen` 仅用于源码验证，不影响安装版显示；安装版等待窗口、驾驶舱、赞助弹窗正常显示。

## [1.7.0] - 2026-12-29（本机构建，已被后续版本取代，未发布）

### 自愿赞助入口与收款码窗口
- 人物页左列「人员记录」卡底部左侧新增粉色矢量爱心 +「自愿赞助」入口，位置与用户图三蓝框一致。
- 点击打开模态窗口：顶部为爱心 +「自愿赞助」，并写入用户指定文案：
  - `支持本软件的后续开发`
  - `本软件是完全免费。自愿赞助，仅用于后续开发,不赞助也能体验全部功能，`
  - `本软件完全免费`
- 窗口并排显示支付宝（蓝色标题）与微信支付（绿色标题）两张收款码，分别使用 `assets/sponsor/alipay_qr.png`（630×712）与 `assets/sponsor/wechat_qr.png`（613×668）。两张图片裁剪自用户提供的原始收款码图片，保留二维码、头像/标识与收款方名称。
- 赞助完全自愿：不联网、不参与支付流程、不校验付款、不保存赞助状态、不锁定/解锁任何功能；收款码为本地静态图片。新增 `sponsor.py`（`heart_pixmap`、`SponsorButton`、`SponsorDialog`），`starhelm.spec` 增加 `assets/sponsor` 打包项。
- 英文界面：Voluntary Support / Alipay / WeChat Pay / Close 与英文说明均有翻译；收款码图片内的中文品牌/收款方/备注属于原图内容，不改动。
- 窗口尺寸：中文 720×577、英文 720×592；Esc 或「关闭」退出。

### 验证
- 新增 `build\_test_sponsor.py`（离线）：两张收款码存在且可加载；人物页入口为爱心 +「自愿赞助」，页面位置 `(32,813)`、尺寸 `150×34`，位于人员记录卡底部左侧；`QTest` 点击打开 `SponsorDialog`，核对标题、三行文案、支付宝/微信支付标题、两张收款码贴图（另有 1 个爱心贴图）和英文翻译；输出 `SPONSOR DIALOG TEST OK`。截图 `build\character_sponsor_zh.png`、`build\sponsor_dialog_zh.png`、`build\character_sponsor_en.png`、`build\sponsor_dialog_en.png`。
- 其他回归：`python -m py_compile`（全部根目录 `.py`）、`_verify_ui.py`、`build\_verify_i18n.py`、`build\_test_character_live.py`、`build\_test_telemetry_semantics.py`、`build\_test_overlay.py`、`build\_test_overlay_integration.py`、`build\_test_weapon_localization.py` 均通过。
- 安装版 v1.7.0：启动日志 `2026-12-29 00:27:12,407 INFO === 启动 v1.7.0 pid=15456 ===`；侧栏 `v1.7.0 · 非官方社区工具`；安装目录 680 文件；`_internal\assets\sponsor` 下两张收款码均存在。验证时游戏已退出，使用本机临时假遥测服务进入安装版人物页（只作 UI 验证，测试后已停止并删除，应用回到等待窗口）：点击「自愿赞助」成功打开「自愿赞助·星巡者·星枢」窗口，无障碍树确认全部中文文案与「支付宝收款码」「微信支付收款码」两个图像元素，点击「关闭」后窗口消失。该服务显示过 `sponsor-test` / `123,456 aUEC` 测试数据；这是已清理的测试事故，不是游戏数据，v1.8.0 / v1.8.1 不再使用假遥测。
- 安装 v1.7.0：exe **4,034,633 B**，SHA-256 `8ba1c04cb1596b215f889f3f27984f914d0a2de1c06ee0198499dcc2f51df212`；dist 679 文件 / 394.2 MB；目录文件 `ship_weapon_catalog.json` 89,062 B（SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`）；payload **172,614,088 B**（SHA-256 `d5addcdf6cc660ee1494629d9aafc551f70f72fdef088fbdee160c09977b50b3`）；安装向导 **1,968,229 B**（SHA-256 `356de03ccba5d2a3e499b5314da6505f009f4bbc976ef63a91e92950fa0669c9`），构建目录 989 文件 / 189.7 MB；静默安装 `INSTALL_OK`；注册表 `DisplayVersion=1.7.0`、`EstimatedSize=403647` KB；安装副本 exe 哈希与 dist 一致。
- 覆盖安装未重置用户配置；当前 `overlay_enabled=False` 是用户此前已关闭悬浮窗，本版本保持现状。
- 本机归档 `release\StarHelm-v1.7.0-installer-win64.zip`：**183,616,543 B**，SHA-256 `d5dc961a417e586bd629996bfa4e2c9f3a777f0367102512dac52c1826c3e274`；`release\SHA256SUMS-v1.7.0.txt` 已生成。
- **尚未上传 GitHub**：未 push、未打 tag、未创建/修改 Release、未上传资产。GitHub 最新已发布为 v1.8.2。v1.6.1 / v1.6.0 本机构建已被本版本取代，均未发布。

### 限制
- v1.7.0 时赞助入口只放在人物页，其他页面没有入口；v1.8.2 起只有左侧栏底部一个所有页面常驻的入口，人物页旧入口已移除。
- 收款码为静态图片，不支持动态金额、订单状态或支付结果校验；本程序不处理付款数据，也不要求赞助才能使用功能。若要更换收款码，替换 `assets\sponsor` 下两张图片并重新构建。
- 英文只翻译界面文案；图片中的中文品牌/收款方/备注保持原样。
- 当次安装版 UI 验证使用了临时假遥测服务并已停止/删除，不属于发行功能；它显示的 `sponsor-test` / `123,456 aUEC` 是测试数据，不是游戏数据。v1.8.0 / v1.8.1 不再使用假遥测。

## [1.6.1] - 2026-12-29（本机构建，已被后续版本取代，未发布）

### 按 CIG 5.0.0 官方文档/proto 复核遥测语义
- 对照 [CIG Telemetry API](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/)、[sc.game.telemetry.v1 API reference](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/sc-game-telemetry-v1/) 与 CIG 官方 [cig-oss/starcitizen-sdk](https://github.com/cig-oss/starcitizen-sdk)（Telemetry Viewer / field catalog / proto）：`TelemetryStream` 默认 20 帧/秒（`stream.interval.ms=50`）；`ListTriggerableActions` / `TriggerGameAction` 可触发游戏动作，需开启 Game Telemetry Actions、有频率限制，`hold_ms` 最长 10 秒且仅 holdable 动作有效。
- 官方 `VehicleThrusterBoost`：`reserves` 是剩余加力燃料（游戏 HUD 的加力条），`output` 是当前推力输出，`engaged` 是是否按住加力，`critical` 是余量临界。官方 Telemetry Viewer 的 `vehicle-boost.ts` 将 `OUTPUT` 与 `RESERVES` 分开展示。
- 官方 `Countermeasures.CountermeasureType` 为 `DECOY=1`、`NOISE=2`；游戏 `global.ini` 的中文名为 `hud_countermeasure_decoy=诱饵弹`、`hud_countermeasure_smokescreen=噪声场`。官方 Viewer 的 `CountermeasureAmount(DECOY/NOISE)` 会把同类型多个 pod 的 `amount` 求和。
- 官方 `ActorVitals` 只有 health/oxygen/hunger/thirst/body_temperature/heart_rate/gravity/pressure/`intoxication_level`（0–3），没有药物百分比；遥测也没有扫描目标、矿石成分或扫描焦距读数。`ActorState.operator_mode` 为 proto optional，只在就座时上报。

### 修复
- **加力**：`widgets.ThrustPanel` 主读数/主进度条改为 `reserves`（游戏 HUD 的加力余量），保留 1 位小数并取消平滑；底部显示 `output` 当前推力输出。英文面板用 `BOOST` / `OUTPUT`。`core.normalize` 新增 `output_raw` / `reserves_raw`。悬浮窗 `boost` 项改名为「加力余量」并使用 `reserves`（critical 红色、engaged 金色）。旧版以 `output` 为主读数，未按加力时显示 0%，与游戏 HUD 的「加力 100%」不符。
- **对抗措施**：`core.ENUM["countermeasure"]` 改为 `DECOY→诱饵弹`、`NOISE→噪声场`；新增 `core.countermeasure_totals()` 按类型汇总多个发射舱的数量，与官方 Viewer 的 `CountermeasureAmount` 一致。飞船页标题改为「武备与对抗措施」，行标签改为「对抗措施」，显示如「诱饵弹 60 · 噪声场 30」。旧自拟名「热焰诱饵 / 箔条干扰」及英文 Flares/Chaff 词条已移除。
- **扫描页操作模式**：`core.normalize` 新增 `operator_mode_present` / `operator_mode_code`。扫描页、人物页与旧版飞船摘要在 `operator_mode` 未上报时显示「未上报（仅就座时）」/ `Not reported (seated only)`，不再给“采矿模式”按钮默认金色激活样式；只有遥测明确报告该模式时才高亮。
- **扫描页官方动作**：移除旧版 10 个静态“作业按钮”，改为官方动作按钮：`v_set_flight_mode`（飞行模式）、`v_set_scan_mode`（扫描模式）、`v_scanning_trigger_scan`（触发扫描）、`v_set_mining_mode`（采矿模式）、`v_toggle_mining_laser_type`（切换激光类型）、`v_set_salvage_mode`（打捞模式）、`v_inc_scan_focus_level` / `v_dec_scan_focus_level`（扫描焦距 +/-）、`tractor_beam_vehicle_increase_distance` / `tractor_beam_vehicle_decrease_distance`（牵引距离 +/-）。`ListTriggerableActions` 结果同时分发给表情页和扫描页；只有游戏列出该动作且当前存在 `vehicle` 帧（已就座）时按钮可用；单击以 `TriggerGameAction` 发送（`hold_ms=0`），回执区分「已发送 / 冷却中 / 不支持 / 当前不可用」等；重连时清空旧动作列表。按钮使用的官方动作名全部来自本机实测的 191 项动作列表。
- **OCR 边界**：药物百分比与扫描面板内部读数继续由本机 OCR 读取（官方遥测没有字段），其余加力、对抗措施、操作模式、事件等全部来自遥测。未读取扫描面板时左栏标题改为「矿脉理论档案」（SCMDB 离线档案）；有 OCR 后才显示「扫描结果」。无事件时显示「暂无事件」，不再显示“未检测到扫描目标”。
- **英文字典**：更新 `assets/i18n/en.json` 与 `tools/i18n/build_catalog.py` 覆盖：诱饵弹→Decoy、噪声场→Noise、对抗措施→Countermeasures、加力余量→Boost Reserves、加力→Afterburner；补充扫描页动作按钮、提示与回执英文；移除热焰诱饵/Flares、箔条干扰/Chaff 旧词条。

### 验证
- 新增 `build\_test_telemetry_semantics.py`（离线，不触发真实游戏动作）：合成官方 proto 校验 `output/reserves` 原始值与百分比、DECOY(12)+NOISE(7)+DECOY(5)+UNSPECIFIED(99) 汇总为 17/7/99、`operator_mode=MINING` 映射和存在性标记、无 `operator_mode` 时的未上报语义；`ThrustPanel` 在 `reserves=100.0/output=0.0` 时捕获 `100.0`、`加力未启用`、`加力输出 0.0%`，在 `88.8/62.5` 时捕获 `88.8`、`加力启用`、`加力输出 62.5%`，`critical` 捕获 `加力临界`，英文捕获 `BOOST`/`OFF`/`OUTPUT 100.0%`；`ShipPage` 断言 `g_thrust._reserves=88.8`、`_output=62.5`；`ScanPage` 验证步行未上报不激活任何模式、动作按钮全部禁用，就座飞行仅飞行模式高亮、10/10 可用，点击只发信号（不调用游戏），采矿才高亮采矿，回执「采矿模式：已发送」，英文按钮/状态无中文。输出 `TELEMETRY SEMANTICS / SCAN ACTIONS TEST OK`。
- 其他回归：`python -m py_compile`（全部根目录 `.py`）、`_verify_ui.py`、`build\_verify_i18n.py`、`build\_test_overlay.py`、`build\_test_overlay_integration.py`、`build\_test_weapon_localization.py`、`build\_test_character_live.py` 均通过。
- 安装版 v1.6.1 实机核对（2026-12-29）：游戏在 DRAK Ironclad 驾驶位，遥测 20 帧/秒；游戏 HUD 显示「加力 100%」时同一时刻遥测 `reserves=100.0`、`output=0.0`、`engaged=false`；随后 `reserves` 变为 95.4，安装版主读数同步为 95.4%。游戏 MFD 显示「诱饵弹 60 / 噪声场 30」，遥测同为 60/30。安装版飞船页显示「加力余量 95.4% / 加力未启用 / 加力输出 0.0%」「对抗措施 诱饵弹 60 · 噪声场 30」；扫描页显示「当前操作模式：量子导航」「官方动作列表：已加载 191 项；本页可用 10/10 项」。侧栏 `v1.6.1 · 非官方社区工具`；启动日志 `2026-12-29 00:03:23,824 INFO === 启动 v1.6.1 pid=22028 ===`。
- 安装 v1.6.1：exe **4,028,131 B**，SHA-256 `18a170b61348732b9adf1795b45816edb19493209514f9e65c17d9713fa9a094`；dist 677 文件 / 393.9 MB；目录文件 `ship_weapon_catalog.json` 89,062 B（SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`）；payload **172,289,999 B**（SHA-256 `e740e9a9728530c611bf803a4ea69d160a85c0177122c6729b9d4967180338bc`）；安装向导 **1,968,229 B**（SHA-256 `00a602da483aefccfb0fd77b0b9d8487c16e6de2beab5a5fec7eed729abda032`），构建目录 989 文件 / 189.4 MB；静默安装 `INSTALL_OK`；注册表 `DisplayVersion=1.6.1`、`EstimatedSize=403327` KB；安装目录 678 文件；安装副本 exe 哈希与 dist 一致。
- 安装时保持用户配置与悬浮窗：`language=None`、`theme=极光`、`voice=False`、`overlay_enabled=True`、`overlay_corner=bottom_left`、`overlay_margin_x=4`、`overlay_margin_y=426`、`overlay_items=[speed, hydrogen, quantum, hull, shield, location]`；`StarHelm Overlay` 可见，位置 `(4,443,200,211)`、样式 `0x80800a8`。应用窗口恢复 `1312×875 @ (-1669,107)`；游戏未关闭。
- 本机归档 `release\StarHelm-v1.6.1-installer-win64.zip`：**183,293,362 B**，SHA-256 `65f465368b18fa1e557451e350eb4772a92b2bc0ec310b5396b10a1aac056448`；`release\SHA256SUMS-v1.6.1.txt` 已生成。
- **尚未上传 GitHub**：未 push、未打 tag、未创建/修改 Release、未上传资产。GitHub 最新已发布为 v1.8.2；等用户明确通知后再上传。v1.6.0 本机构建已被本版本取代，从未发布。

### 限制
- 现场对照覆盖未按加力状态（游戏 HUD「加力 100%」对 `reserves=100.0 / output=0.0`，直接否定旧版 output 主读数）；按住加力时的 `engaged`、余量下降与 `critical` 自动脱开尚未逐帧对照游戏 HUD，需继续实机验证。
- 官方扫描/采矿/打捞动作需开启 Game Telemetry Actions；动作列表未上报、动作未列出、未就座或游戏因过场/菜单/量子状态拒绝时按钮不可用并显示回执。当前全部为单击（`hold_ms=0`），未实现长按/蓄力；没有官方动作的“调节器 / 牵引光束开关”等旧按钮不再显示。
- `operator_mode` 只在就座时上报；步行/EVA 的「未上报（仅就座时）」不代表任何作业模式。`_verify_ui.py`/`_verify_i18n.py` 使用保存的非实时示教帧，安装版另用实时遥测核对。
- OCR 仅用于官方遥测没有的字段（药物百分比、扫描面板读数），分辨率/主屏/面板可见等限制不变，识别结果需人工核对。

## [1.6.0] - 2026-12-28（本机构建，已被后续版本取代，未发布；人物页药物 OCR 已在 v1.8.2 同版本修订移除）

### 人物页：药物浓度游戏面板 OCR（百分比原样显示）
- 官方遥测 `ActorVitals.intoxication_level` 只有 0–3 等级、没有百分比。人物页右列顶部新增「读取药物浓度（游戏面板）」按钮、「自动（15 秒）」复选框（默认关闭）和 OCR 状态行。
- `CharacterPage` 抓取主屏，按 1920×1080 人物面板的固定相对区域 (1120,470)–(1320,680) 裁剪，存到 `%LOCALAPPDATA%\StarHelm\ocr_cache`，后台线程调用随包 `ocr_worker`（RapidOCR，本机离线），解析后删除临时图。
- 新增 `parse_drug_ocr_result`：找到含「药/浓/drug/concen」的标签后，只接受标签下方带 `%` 的数字，忽略上方相邻格的 100%。紧裁剪会把 9% 误读成 996，因此用包含标签的宽区域。
- 有结果时药物浓度显示 OCR 原文（如「9%」），不四舍五入，圆环按 `pct/100` 填充；未读取时显示遥测等级「N 级」（英文 `Level N`）并按等级/3 填充。
- 自动读取仅在人物页可见时每 15 秒运行；读取失败如实提示。OCR 不上传、不读内存；当前未接入悬浮窗（悬浮窗仍显示遥测等级）。

### 人物页/悬浮窗：按游戏面板整数截断
- `core.gauge_floor(g)`：`int(current*100/max)`；`core.pressure_hpa(atm)`：`int(atm*1013)`。
- `core.normalize` 新增 `actor.vitals.heart_rate_raw`、`actor.vitals.pressure_raw`，保留 `heart_rate`/`pressure` 兼容。
- 人物页生命/血氧/食物/水分百分比用 `gauge_floor`；心率用 `heart_rate_raw` 截断（60.657→60）；气压用 `pressure_raw` 按 1013 hPa/atm 截断（0.99996→1012 HPA）；体温/舱外温度继续截断；不再四舍五入。
- 悬浮窗 `_pct_int` 改为 `int(float(pct))`；生命/血氧/食物/水分文本用 `gauge_floor`；心率用 `heart_rate_raw` 截断；药物回退文案改为「N 级」/`Level N`。

### 星图：量子跃迁实时位置（估算）
- `StarMapCanvas.set_quantum` 状态机：状态 1 关闭、2 待机、3 校准中、4 跃迁中、5 冷却中。待机/校准（以及任何非跃迁帧）只要遥测有 `destination`/`destination_id` 就记住终点；状态 2/3 且 distance>0 时记录跃迁前总距离，eta>0 时记录预跃迁 ETA。
- 跃迁中：总距离优先用跃迁前总距离，否则用第一帧剩余距离（详情标注「自本次跟踪」）；`progress = clamp(1 - distance/total)`，distance 缺失时用 ETA 比例；无可用数据时 `progress=None`。
- 起点优先用跃迁第一帧前冻结的上一个已知位置；星门/Gateway/Jump Point 目标按同 `code` 配对跃迁点/星门站（尼克斯星门 `rs_ext_stan-magnus_jp1` ↔ 斯坦顿—马格努斯跃迁点 `jumppoint_stanton_magnus`）。
- 绘制：航线上插值绘制青色移动标记与「我（估算）」/`Me (estimated)`；左上角实时进度条与百分比；跃迁中隐藏起终点长节点名和原「我」；详情行显示进度、剩余距离、ETA。结束或关闭时清理；跨星系/缺失节点只显示进度文字；不伪造连续坐标。
- 星图底部说明改为中英双语并随语言切换；明确移动标记是按剩余距离/ETA 的估算。

### 测试与验证
- 新增 `build\_test_character_live.py`（本地，被 `.gitignore` 忽略）：人物截断规则、OCR 解析（忽略上方 100%、拒绝无标签/标签上方百分比）、用用户 9% 人物面板截图走完整「截图→裁剪→OCR→解析→显示」流程、星图校准→跃迁 26.1%→55.6%→结束清理、真实校准时序 distance=0 与第一帧总距离来源标注；输出 `CHARACTER / DRUG OCR / STARMAP TRACK TEST OK`。
- `python -m py_compile`（全部根目录 `.py`）、`_verify_ui.py`、`build\_verify_i18n.py`、`build\_test_overlay.py`、`build\_test_overlay_integration.py`（一次独立运行曾因拖动开关收尾断言偶发失败，单独复跑及后续全量通过）、`build\_test_weapon_localization.py` 均通过。
- 渲染：人物页 1312×875 / 1180×700、中英文布局正常；星图合成帧标签不重叠。截图 `build\character_drug_ocr_zh.png`、`build\character_zh_min.png`、`build\character_en_normal.png`、`build\character_en_min.png`、`build\starmap_quantum_track_zh.png`；其中人物 OCR 与星图跃迁两张已复制到 `docs\screenshots`。
- 安装版 v1.6.0：主程序 exe 4,020,589 B，SHA-256 `16320f988b3bb0c0e464cae1ff8eb799af46de701c11f5548f01d427aa80c087`；dist 677 文件 / 393.9 MB；payload 172,281,494 B（SHA-256 `25e73f796db800eed4531a4580a10ee0e83ed97315fc2810d89b7ec4fbe6ffc3`）；安装向导 1,968,229 B（SHA-256 `90b3a21cf434a66bb7d546acdff6f6436bca2f85a0324207cdb9bb26f046c679`），构建目录 989 文件 / 189.4 MB；`python installer\setup.py --silent` → `INSTALL_OK`；`DisplayVersion=1.6.0`；安装目录 678 文件；安装副本 exe 哈希与 dist 一致；启动日志 `启动 v1.6.0 pid=19396`；安装版 OCR 助手对 9% 裁剪图输出 `9%` 并解析为 9%；安装版侧栏 `v1.6.0 · 非官方社区工具`；人物页 OCR 按钮/复选框/状态行可见；用户配置与悬浮窗保持不变。
- 本机归档 `release\StarHelm-v1.6.0-installer-win64.zip`：183,284,204 B，SHA-256 `8b934e2fdb3400ac3029455886357f78201bc3ed1e0c0fdb971ea888377ac15c`；`release\SHA256SUMS-v1.6.0.txt` 已生成。
- **尚未上传 GitHub**：未 push、未打 tag、未创建/修改 Release、未上传资产。GitHub 最新已发布为 v1.8.2。等到用户明确通知后再上传。

### 限制
- OCR 区域按 1920×1080 人物面板布局硬编码；其他分辨率/HUD 缩放/布局可能读不到；失败会提示；不支持自定义区域；OCR 可能读错数字，以游戏面板为准。
- 游戏须在主屏、人物面板须可见；游戏在星图/座舱时读取失败。
- 自动 OCR 默认关闭，开启后每 15 秒运行一次；当前悬浮窗药物浓度仍只显示遥测等级。
- 星图估算需在跃迁开始前（待机/校准）运行并捕获目的地；应用在跃迁中才启动且目的地为空时不画标记；总距离只能取第一帧时进度从 0% 开始并标注；跨星系只显示进度文字；跃迁位置是估算，不是连续坐标。
- 本次跃迁发生时应用是旧版启动，未捕获目的地且已结束，无法补测；源码 OCR 全流程与安装版 OCR 助手已用 9% 截图验证，安装版对真实人物面板的 OCR 按钮与下一次真实跃迁需要现场验证。

## [1.5.1] - 2026-12-28

### 舰载武器中文名修复
- 修复部分飞船的武器在中文界面仍显示英文的问题。遥测 `weapons.weapons[].name` 是实体类名加数字实例号；旧逻辑只剥离 8 位以上实例号，真实抓包中的 `KLWE_LaserRepeater_S5_1`、`BEHR_LaserCannon_S4_12057` 等无法匹配。
- 新增离线舰载武器目录 `assets/ship_weapon_catalog.json`（当前 Live `5.0.0-LIVE.13486822`，286 艘有武器的载具、269 个舰载武器类：181 枪炮、66 导弹、19 采矿激光、3 炸弹；其中 132 类为默认挂载，其余来自当前物品库，覆盖可购买/可更换/非默认武器）。中文名只取自官方 `assets/global.ini`；250 类有中文，19 类没有。
- 目录解决实体类名与 `item_Name` 不同名的情况：如 `RSI_Perseus_BallisticCannon_B_S8` → `item_NameRSI_BallisticCannon_S8`（RSI 美杜莎 加农炮）、`BEHR_BallisticGatling_S7` → SF7B 加特林、`Krig_LaserRepeater_Bespoke_S4` → 公理 L-22 激光速射炮、`RSI_BallisticCannon_S5_Meteor_Bespoke` → 狮子座加农炮。
- 运行时 `weapon_name(raw, ship_class)`：启动时预加载并缓存；先按「当前飞船 → 已装武器 → 汉化键」匹配，再按通用武器目录和 `item_Name`/`vehicle_Name` 查询；支持任意位数/多段数字实例号、大小写差异、`_SCItem`、`_short`、`MOX_`→`MXOX_` 与 `EntityClassDefinition.` 前缀。玩家换装、武器不在该船默认列表时仍可解析。
- 中文界面只取官方中文字行，英文界面只取英文行；占位符不作为译名。官方确实没有中文的 19 类（15 个采矿激光 + 剜度激光炮 + 其他 3 个物品）保留清理后的原类名，不猜译。已知但无中文的变体类名不会被继续剥离数字后误配到基础型号。
- `core.normalize` 的 `display`、飞船页 `ShipPage` 和旧版 `FlightPage` 摘要都传入当前飞船类名。
- 新增构建工具 `tools/build_weapon_catalog.py`，可用 `--fetch` 从公开载具 API 刷新数据并重新生成目录；运行时完全离线。

### 验证
- 自动测试 `build\_test_weapon_localization.py`：269 类逐一断言中英文与 1/5/13 位实例号；页面级用真实英仙座帧渲染 `ShipPage` 与旧版 `ShipBriefWidget`，中文显示 `RSI 美杜莎 加农炮`、`NDB-30 中子速射炮`，无中文采矿激光保留原类名；英文界面武器行无中文。`GMISL_S03_CS_FSKI_Arrester` 的 API 英文名虽写作 Argos，仍通过类名显示正确中文“逮捕者 III-G 导弹”。另验证 66 个有官方中文的社区样本武器类名可正确解析。
- `python -m py_compile`、`_verify_ui.py`、`build\_verify_i18n.py`、`build\_test_overlay.py`、`build\_test_overlay_integration.py` 通过。
- 安装 v1.5.1：exe 4,005,898 B，SHA-256 `62f587e47fbcf1a6cc873007abc8224d7589419794f7be23e0c5b85c644126c2`；dist 677 文件 / 393.8 MB；目录文件 89,062 B（SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`）；payload 172,266,863 B；安装向导 1,968,229 B；安装后主程序目录 678 文件 / 393.8 MB；注册表 `DisplayVersion=1.5.1`；启动日志 `启动 v1.5.1 pid=23020`；安装版无障碍树显示 `v1.5.1 · 非官方社区工具`；OCR 自检约 5.3 秒。
- 发布归档 `StarHelm-v1.5.1-installer-win64.zip`：183,269,501 B，SHA-256 `90eb940faa81a43f1d37dd0382d57f91f077ead4396503bfad1f2284e975c550`。已发布到 GitHub Release `v1.5.1`。

## [1.5.0] - 2026-12-28

### 悬浮窗临时拖动模式
- 「悬浮窗」页顶部新增「允许拖动悬浮窗（拖动后自动锁定）」开关；仅在悬浮窗当前可见时可用，默认关闭，不写入持久配置。
- 开启后临时移除 `WS_EX_TRANSPARENT` 与 `WA_TransparentForMouseEvents`，允许左键拖动；窗口继续置顶、分层、不激活，边框与底栏变为金色拖动提示。
- 拖动结束松开鼠标后，自动换算最近屏幕角落与水平/垂直边距，回填页面、保存配置、关闭开关并恢复鼠标穿透；30 秒无操作也会自动锁定。
- Windows 上不再使用 `Qt.WindowTransparentForInput`（它会阻止 Qt 在拖动阶段接收鼠标）；默认穿透改由 `WS_EX_TRANSPARENT` + `WA_TransparentForMouseEvents` 保证。
- 正常游玩仍保持鼠标穿透，锁定状态无任何可交互子控件。

### 验证
- 源码：拖动模式切换样式 `0x080800a8` → `0x08080088`，鼠标拖动移动窗口，松手后自动恢复 `0x080800a8` 并回写角落/边距；不抢焦点、无子控件。
- 安装版 v1.5.0：实时遥测下打开拖拽开关，窗口样式切为 `0x08080088`；Windows 鼠标消息拖动后窗口从 `(1616,110)` 移至 `(1346,15)`，松手恢复 `0x080800a8` 并保存 `top_right / 298 / 15`；测试后恢复原位置 `28 / 110`。
- `python -m py_compile`、`_verify_ui.py`、`build\_verify_i18n.py` 通过（中英文 9 页 + 待机页）。
- 安装 v1.5.0：exe 4,001,599 B，SHA-256 `e26716ac2c657313c82a5d1ce0c55eb1e5a841640bf1d558e759ff4a4a69d4ac`；dist 676 文件 / 393.8 MB；payload 172,253,302 B；安装向导文件夹 989 文件 / 189.4 MB；注册表 `DisplayVersion=1.5.0`；启动日志 `启动 v1.5.0 pid=20556`；OCR 自检约 5.6 秒。
- Release `StarHelm-v1.5.0-installer-win64.zip`：183,256,993 B（174.8 MB），SHA-256 `9e567122598c82ff5eb767627b72b542d103c635cc8098fec1928e3f471bb09e`。

## [1.4.2] - 2026-12-28

### 清理残留旧来源名与资源更名
- 「设置 → 关于」致谢行中的特定旧社区名称改为「玩家社区公开导出的数据」，与星图页、轨道图说明及公开文档保持一致。
- 删除 2 条不再使用的旧来源翻译词条及其英文翻译，更新「关于」段落的英文正则，确保英文界面完整翻译。
- 代码注释统一改为「社区参考」等通用表述；星图数据文件由旧名称更名为 `assets/starmap_community.json`，同步更新加载器、`starhelm.spec`、README 与第三方说明。
- 安装器会清理旧安装目录；安装后 `_internal/assets` 仅含新命名文件与兼容回退用的 `starmap.json`。
- 版本号 1.4.2；默认关闭的悬浮窗配置、已保存的项目选择与全部功能保持不变。

### 验证
- 受版本控制的当前文件不再含旧来源名、旧英文译名或旧资源文件名；星图仍加载 3 个星系；中英文「关于」完整翻译。
- `python -m py_compile`、`_verify_ui.py`、`build\_verify_i18n.py` 通过（9 页 + 待机页）。
- 安装 v1.4.2：exe 3,996,601 B，SHA-256 `c67b9b65ad6bf137b185363e704f384ee02f8c031afdb2a564aaabfba85c883c`；dist 676 文件 / 393.7 MB；payload 172,247,141 B；安装向导文件夹 989 文件 / 189.4 MB；注册表 `DisplayVersion=1.4.2`；启动日志 `启动 v1.4.2 pid=8764`；OCR 自检约 5.1 秒。安装版 About 标签已确认显示新表述。
- Release `StarHelm-v1.4.2-installer-win64.zip`：183,246,038 B（174.8 MB），SHA-256 `32104e0f1e07e1a3e31300427d18d7ca104f671300e03d4334ffca7b84c95a58`。

## [1.4.1] - 2026-12-28

### 修复悬浮窗复选框与状态提示
- 新增 `OverlayCheckBox`：深色主题下用清晰的高对比方框和勾号绘制复选框，支持悬停/焦点反馈，整行可点击，解决未勾选方框几乎不可见、点击空白区域无反应的问题。
- 顶部新增实时状态：“未启用 / 已启用，正在等待实时遥测 / 已启用，但当前没有可显示的已选遥测 / 悬浮窗正在显示（N 项）”。
- 保存并应用 / 恢复默认按钮固定在滚动区域下方，1180×720 最小窗口也无需滚动即可点击。
- 默认关闭、已保存的选择/位置/字号/不透明度保持不变；悬浮窗的置顶、鼠标穿透和数据真实性逻辑未改。
- 验证：源码真实鼠标事件点击整行空白可切换；安装版实时遥测中点击开关空白区域成功勾选，保存后状态显示 3 项并出现 `StarHelm Overlay` 窗口；中英文 9 页 + 待机页回归通过。
- 版本 1.4.1；安装版 exe 3,996,585 B，SHA-256 `f481dbb8ca201583bab78e7f69515b8f53ddcfdd2411575a0d5e0e01518c5102`；payload 172,245,609 B；安装向导 1,968,229 B；`DisplayVersion=1.4.1`。
- Release `StarHelm-v1.4.1-installer-win64.zip`：183,246,337 B（174.8 MB），SHA-256 `a62f6ad8ba420fd95426b6927e34947441fd73657ea261dcd1f38a218c93af6b`。

## [1.4.0] - 2026-12-28

### 自定义置顶、鼠标穿透的遥测悬浮窗
- 左侧导航新增「悬浮窗」页，默认关闭；玩家可从 16 项真实遥测中勾选显示内容，并设置主屏幕角落、水平/垂直边距、字号（9–24 px）与不透明度（35–100%）。
- 可选项：生命、血氧、食物、水分、药物浓度、心率、体温；航速、氢燃料、量子燃料、加力输出、过载 G、船体、护盾；当前位置、司法管辖。项目较多或字号较大时自动使用 2–4 列布局。
- 悬浮窗使用 Qt 透明输入/置顶标志与 Win32 `WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST`，定时重新确认置顶，始终不抢焦点；纯自绘、没有可交互子控件，游戏中鼠标点击直接穿透到游戏。
- 仅在实时遥测帧到达时显示；待机、超时、重连、空帧时自动隐藏。缺数据的项目逐项跳过，全部选中项目无数据时整窗隐藏。
- `core.normalize` 增加 `actor.reported`、`actor.vitals.gauge_present`、`vehicle.flight.instruments_reported`，区分真实 0 与未上报，避免把缺失字段显示为 0 或 0.0。
- 同步中英文界面词典、README/README.en、截图、Release Notes；版本号 1.4.0。

### 验证
- `python -m py_compile`、`_verify_ui.py`、`build\_verify_i18n.py` 通过；中文与英文 9 页 + 待机页。
- 悬浮窗专项与主窗口接入（临时 `%LOCALAPPDATA%`）验证通过：置顶样式、不抢焦点、鼠标命中穿透、空数据/禁用隐藏、保存与恢复默认、语言/主题切换、多列布局。
- 安装 v1.4.0：exe 3,992,449 B，SHA-256 `349389ba4b429be2486f755ebd5d481d8acba582715a1e84ca18b1c00d98a2f1`；dist 676 文件 / 393.7 MB；payload 172,240,278 B；安装向导文件夹 989 文件 / 189.4 MB；注册表 `DisplayVersion=1.4.0`。
- 安装版冻结实时验证：真实遥测下悬浮窗显示，扩展样式 `0x080800a8`，`WindowFromPoint` 命中下方窗口；通过界面关闭后窗口隐藏。启动日志 `启动 v1.4.0 pid=19684`；OCR 自检约 5.2 秒。
- Release `StarHelm-v1.4.0-installer-win64.zip`：183,243,408 B（174.8 MB），SHA-256 `b687ffb6a6b70cb8dbf144ca64fcb9926fca60f80558657c5fde7087b196f06a`。

## [1.3.10] - 2026-12-28

### 来源说明改为通用表述（并合并发布 v1.3.8–v1.3.10）
- 星图页底部说明与轨道图数据来源改为「玩家社区公开导出的数据」；英文对应 `publicly exported player-community data` / `player-community public export data`。
- 更新 `starmap_view.py`、`pages2.py`、i18n override 与 `assets/i18n/en.json`；同步清理 README、第三方说明及历史 Release Notes 中对特定社区名称的用户可见称呼。
- 本版汇总 v1.3.8（温度/辐射/位置标签/遥测帧率标签）、v1.3.9（药物浓度数值）与 v1.3.10（星图来源文案）三轮修复，并从 v1.3.7 直接发布为 v1.3.10。

### 验证
- 中文与英文星图页底部说明均显示通用来源表述；轨道图说明同步更新。
- `python -m py_compile`、`_verify_ui.py`、`build\_verify_i18n.py` 通过；中英文 8 页 + 待机页完整。
- 打包安装 v1.3.10：exe 3,966,541 B，SHA-256 `ba37775a64352ccec7e6380bf05d98e895c9e3df6c814defa2b6dbbe25d63d78`；dist 676 文件 / 393.7 MB；payload 172,216,810 B；安装向导文件夹 989 文件 / 189.3 MB；注册表 `DisplayVersion=1.3.10`。
- 安装副本启动日志 `启动 v1.3.10 pid=9520`；冻结版英文驾驶舱标题正常；OCR 自检 5714 ms。
- Release 资产：`StarHelm-v1.3.10-installer-win64.zip`（183,220,059 B / 174.7 MB，SHA-256 `fcb57d4ee75edac9c4b02300b075e88240ed4198768cd4234758636601d701d0`）。

## [1.3.9] - 2026-12-28

### 药物浓度改为显示数值
- 人物页胶囊环下方改为显示遥测原始等级数值 0 / 1 / 2 / 3，不再显示「清醒 / 轻度 / 中毒 / 过量」。
- 圆环仍按 `等级/3` 填充；官方遥测没有百分比，不伪造 `%`。VitalsBoard Tooltip 与中英文说明同步更新。
- 验证：实时帧 `intoxication_level=0` 显示 `0`；合成等级 2 显示 `2`、圆环 2/3；等级 3 同理。`_verify_ui.py`、`_verify_i18n.py` 通过。
- 本地安装版为后续 v1.3.10 所包含；未单独发布 Release。

## [1.3.8] - 2026-12-28

### 实时遥测与游戏面板对齐
- 体温与外部温度按游戏面板规则截断为整数：36.5 → 36 摄氏度；外部温度原始值 20.999994 → 20 摄氏度（不再是四舍五入的 21）。
- `core.normalize` 新增 `body_temperature_raw` / `external_temp_raw`；辐射 0 R/s 的状态文字从「低剂量」改为「正常」；人物页位置标签「站点」改为「当前位置」。
- 顶栏帧率改为「遥测 N 帧/秒」/「Telemetry N fps」，避免与游戏渲染 FPS 混淆。
- 对照实时角色帧确认生命 95%、O2 100%、心率约 60、1013 HPA、1.00 G、UEC 954,693、UEE 与游戏面板一致；当时无载具帧，飞船页未做本轮实时对照。
- 验证明细见本地 `NOTES_v1.3.8.md`；本地安装版为后续 v1.3.10 所包含，未单独发布 Release。

## [1.3.7] - 2026-12-28

### 人物页左列布局重排
- 用户标注左下空白区：把「人员记录」从左列中间移到左下角；「合约」向下扩展，解决合约显示文字被挡住。
- `CharacterPage` 左列：`contract` 加入布局时使用 stretch=1，占满上方剩余空间；`records` 保持 270 px 高度并固定贴在底部；删除原来的 `addStretch(1)`。
- `ContractPanel` 新增 `_wrap_text_lines` / `_paint_wrapped`：标题、发行方、目标、底部说明按卡片宽度折行。英文优先在空格/词边界换行，中文按字符换行；高度 ≥330 时最多显示标题 3 行、发行方 2 行、目标 3 行、说明 4 行，较小高度逐档减少行数。超出行数仅在最后一行加省略号，不再被卡片边界裁切。

### 验证
- 1440×900 整窗长合约测试：合约 534 px 高、人员记录固定在 y=558（高 270）；1180×720 最小窗口下合约 338 px、记录仍为 270 px；1020×654 页测试中合约 346 px、记录 y=370。
- 中文长标题/长目标、英文长说明换行均通过；英文不再从单词中间断开；底部说明完整显示。
- `python -m py_compile`、`python _verify_ui.py`、`python build\_verify_i18n.py` 通过；中英文 8 页 + 待机页完整。
- 打包并静默覆盖安装 v1.3.7：主程序 exe 3,966,159 B，SHA-256 `00313ed2a76e443edb81f5f00f6d93550d997ffa3eab733a568a5f373d593c80`；dist 676 文件 / 393.7 MB；payload 172,217,126 B；安装向导文件夹 989 文件 / 189.3 MB。
- 安装校验：注册表 `DisplayVersion=1.3.7`；安装副本 exe 哈希与 dist 一致；启动日志 `启动 v1.3.7 pid=17924`；当时游戏未运行，冻结版英文待机标题 `StarHelm · Waiting for Telemetry`；OCR 自检成功（约 5.5 秒）。
- Release 资产：`StarHelm-v1.3.7-installer-win64.zip`（183,219,952 B / 174.7 MB，SHA-256 `47222e23640f205d7046b37b980172e06e343e8009746585a5c8bfda7f4fcb77`）。
- 限制：只调整左列布局与合约文字折行，不改遥测字段/合约缓存；未追踪合约时合约卡保留较大空白；极端超长文本达到行数上限后仍以省略号收尾。

## [1.3.6] - 2026-12-27

### 顶栏语音快捷开关
- 驾驶舱顶栏新增胶囊开关，紧贴「遥测已连接 / 等待遥测服务」左侧：中文 `语音 开` / `语音 关`，英文 `Voice On` / `Voice Off`，并有本地化工具提示。
- 点击立即保存 `config.json` 的 `voice`、调用 `voice.set_enabled()` 生效、复位事件去抖，并同步「语音」页的「启用语音提示」复选框；在「语音」页修改并保存也会刷新顶栏按钮。无需重启。
- 顶栏开关宽度按实际文字计算并计入右侧排版空间；1440×900 与 1180×720 最小窗口下都不覆盖连接状态、玩家名或 aUEC。关闭语音只停播报，告警状态机继续运行，重新开启不补播旧告警。
- 新增 4 条 i18n 文案（按钮开 / 关与两条工具提示），中英文切换后同步刷新。

### 遥测矿船识别（核查，非本版新增功能）
- 遥测上报 `vehicle.state.class_name`，可识别具体矿船船型；本地已收录 `ARGO_MOLE*`（含 MOLE Teach）、`MISC_Prospector*`、`DRAK_Golem*` 共 11 个矿船 / 变体类名，并显示对应船名与舰影。`MISC_Fortune` 是打捞船，不计入矿船。
- 协议没有单独的“矿船 / 正在采矿 / 当前矿头”字段；矿船身份只能靠离线类名单判断，不能当作实时采矿状态。

### 验证
- 顶栏点击回归：`voice=True → False → True`，按钮文本/勾选、语音引擎状态与「语音」页复选框同步；`config.json` 持久化读回一致；语音页保存可反向刷新顶栏。
- 英文界面按钮为 `Voice On` / `Voice Off`，工具提示为对应的英文句子；切回中文恢复中文。
- 1440×900 按钮位于 (752,15)、宽 76；1180×720 位于 (567,15)、宽 76；未覆盖连接文字/玩家名。`py_compile`、`_verify_ui.py`、`build\_verify_i18n.py` 通过。
- 打包并静默覆盖安装 v1.3.6：主程序 exe 3,965,273 B，SHA-256 `1774ed6385e9b190fba360534b292d4da4f9dca08831e454d2b6e3396d8c41a6`；dist 676 文件 / 393.7 MB；payload 172,215,478 B；安装向导文件夹 989 文件 / 189.3 MB。
- 安装校验：注册表 `DisplayVersion=1.3.6`；安装副本 exe 哈希与 dist 一致；启动日志 `启动 v1.3.6 pid=26384`；冻结版英文标题 `StarHelm · Star Citizen · Live Telemetry Cockpit`；OCR 自检成功（约 5.6 秒）。
- Release 资产：`StarHelm-v1.3.6-installer-win64.zip`（183,217,390 B / 174.7 MB，SHA-256 `d3d9930300ed6e02572948526c09f459e04f53bea419bc889a51ab4dab2cc476`）。
- 限制：快捷开关仅在驾驶舱顶栏，未连接的待机窗口不显示；默认仍开启语音。本版未加入自动采矿模式或矿船专属联动。

## [1.3.5] - 2026-12-27

### 心跳图标按参考视频重做
- 用户提供 2.04 秒、720×1600、25 fps 的游戏内屏摄；逐帧确认游戏内效果为**白色支架固定、白色心电波形每拍从左到右绘制、短暂完整显示、再从左边擦除**，循环时没有粉色扫描带、扫描线或光晕。
- `pages2.VitalsBoard._heart_tile`：移除旧粉色扫描带、扫描线、QRS 径向光晕与呼吸光；改为固定 `heart_frame.png` + 白色 `heart_trace.png`，按相位裁剪出绘制 / 完整 / 擦除区域。`_HEART_DRAW_END=0.40`、`_HEART_HOLD_END=0.60`。
- `_beat_tick` 仍每 33 ms 按 `dt × 心率/60` 推进相位，59 bpm 约 1 秒一拍；无心率数据仍显示静态图标，不编造动画。`heart_trace_pink.png` 保留但不再引用。
- 更新 `docs/screenshots/heart_beat_phases.png`（phase 0.10 / 0.25 / 0.40 / 0.50 / 0.70 / 0.85 / 0.95）与人物页整窗截图。

### 验证
- 逐相位像素检查通过：亮像素数在绘制阶段 `6 → 100 → 197` 递增，完整阶段 `0.40/0.50/0.60` 均为 `200`，擦除阶段 `177 → 24 → 6` 递减；心电图标区域粉色像素数为 0；支架侧边像素各相位完全一致。
- `python -m py_compile`、`python _verify_ui.py`、`python build\_verify_i18n.py` 通过；中英文 8 页 + 待机页完整。
- 打包并静默覆盖安装 v1.3.5：主程序 exe 3,962,850 B，SHA-256 `614246aecb04742692dc131245356790e0cf1ecc6e6df2c85eee87156aee7372`；dist 676 文件 / 393.7 MB；payload 172,211,846 B；安装向导文件夹 989 文件 / 189.3 MB。
- 安装校验：注册表 `DisplayVersion=1.3.5`；安装副本 exe 哈希与 dist 一致；启动日志 `启动 v1.3.5 pid=6760`；冻结版英文标题 `StarHelm · Star Citizen · Live Telemetry Cockpit`；OCR 自检成功（约 6.2 秒）。
- Release 资产：`StarHelm-v1.3.5-installer-win64.zip`（183,211,619 B / 174.7 MB，SHA-256 `ad77a482b361b482f91079569921032498875173605a76b0f7945fdc2469b149`）。
- 限制：2 秒视频可确认擦除 / 重绘方向与样式，无法唯一反推游戏内部相位比例；本版按 40% 绘制 / 20% 停留 / 40% 擦除、59–60 bpm 约一秒一拍，并跟随真实心率。安装后未与游戏图标并排录屏。

## [1.3.4] - 2026-12-27

### 燃料不足语音防误报
- 根因：协议中的 `hydrogen_fuel` 是不可缺省的 float，刚上船 / 初始化时没有稳定读数的帧会变成 `0.0`；旧逻辑只要第一帧低于 20% 就立即播报，因而误报「氢燃料不足」。`quantum_fuel` 是 optional，缺失时为 `None`。
- `AlertEngine` 对氢 / 量子分别累计连续低值：只有在遥测连续 **2 秒且至少 5 帧**低于 20% 后才播报，并保留实际百分比；播报后不重复刷。
- 上船、下车、`class_name` 变化时重置燃料确认状态；非低值、缺失或非数字读数清除待确认状态；加油到 ≥25% 按既有回差重新武装；反应堆明确为 `False` 时不报燃料不足。
- 低于 20% 的阈值、播报文案、语音设备逻辑与告警灯逻辑均未改动；「语音」页两条说明及英文翻译更新为“遥测连续确认低于 20% 后”。

### 验证
- 燃料告警 7 组时序回归通过：上船瞬态 `0.0`→正常不报；氢 15.5% / 量子 12.0% 持续 2 秒后两条各报一次并带真实数值；单帧低值毛刺不报；真正持续 0.0% 会报；反应堆关闭不报、恢复后确认再报；加油到 ≥25% 后重武装；下船再上船重新确认。
- 发布前实时采样 94 帧 / 5 秒（RSI Perseus，氢 99.5%、量子 93.4%）无燃料不足误报；采样开始时角色已在船内，未捕获上船初始化瞬态。
- `python -m py_compile`、`python _verify_ui.py`、`python build\_verify_i18n.py` 通过；中英文 8 页 + 待机页完整。
- 打包并静默覆盖安装 v1.3.4：主程序 exe 3,963,470 B，SHA-256 `7e86d7354132104d908754fbe486b5576ac17948d02ab2e1d31a4319462a1935`；dist 676 文件 / 393.7 MB；payload 676 文件 / 164.2 MB；安装向导文件夹 989 文件 / 189.3 MB。
- 安装校验：注册表 `DisplayVersion=1.3.4`；安装副本 exe 哈希与 dist 一致；启动日志 `启动 v1.3.4 pid=25160`；冻结版英文标题 `StarHelm · Star Citizen · Live Telemetry Cockpit`；OCR 自检成功（约 5.6 秒）。
- Release 资产：`StarHelm-v1.3.4-installer-win64.zip`（183,211,946 B / 174.7 MB，SHA-256 `85866a451de1dd4fa82bda6120fd818be370ab5f8143ad5478e5356496b88be4`）。
- 限制：修复时角色在步行，未再次上船抓取真实初始化帧；依据协议语义、已保存真实载具帧与合成时序验证。真实低燃料的 2 秒确认延迟为有意行为；低油量阈值仍为 20%。

## [1.3.3] - 2026-12-27

### 告警灯双排布局
- 飞船页 10 个告警灯由单排 1 × 10 改为 **2 排 × 5 个**：第一排 PWR / WPN / THR / SHLD / COOL（动力 / 武器 / 推进 / 护盾 / 冷却），第二排 QDRV / RADR / PROX / HIT / MISL（量子 / 雷达 / 近距 / 受击 / 导弹）。
- `_AlertRow` 最小高度 64 → 96，绘制按 5 列自动分行并计算灯块高度、行距和名称位置；名称标签统一 10.5 号，英文界面仍按翻译显示。
- 未改动遥测字段、状态映射、颜色、闪烁（420 ms）与告警语音触发逻辑。

### 验证
- `python _verify_ui.py` 与 `python build\_verify_i18n.py` 均通过（v1.3.3）；1440×900 中文 / 英文整窗截图确认两排告警灯、底部高度与位置卡片完整显示、无裁切。
- 打包并静默覆盖安装 v1.3.3：主程序 exe 3,962,545 B，SHA-256 `dfdcb4497b358310d61a5273add1b40598e7ae6953b7681b1ec90c8c90167c12`；dist 676 文件 / 393.7 MB；payload 676 文件 / 164.2 MB；安装向导文件夹 989 文件 / 189.3 MB。
- 安装校验：注册表 `DisplayVersion=1.3.3`；安装副本 exe 哈希与 dist 一致；启动日志 `启动 v1.3.3 pid=27616`；冻结版英文标题 `StarHelm · Star Citizen · Live Telemetry Cockpit`；OCR 自检成功（约 6.7 秒）。
- Release 资产：`StarHelm-v1.3.3-installer-win64.zip`（183,210,218 B / 174.7 MB，SHA-256 `601632fd90760b9f35c339e0c74f4e0e336047ccc2031e6d93d54df7fd725010`）。
- 限制：只调整排布，未在游戏内逐项触发 10 个告警灯复测颜色 / 闪烁。

## [1.3.2] - 2026-12-27

### 体征字段修正（用户核对）
- 人物页「身体状况」右侧三环从上到下改为：**水分（thirst）/ 食物（hunger）/ 药物浓度（intoxication_level 0–3）**；此前错误地用 oxygen/food/water 绘制。
- 右侧大 O₂ 环显示 **血氧（ActorVitals.oxygen）**，不是服装氧气；恢复显示血氧数值（v1.2.1～v1.3.1 曾显示「未上报」）。
- 药物浓度按 0–3 级显示等级文字：清醒 / 轻度 / 中毒 / 过量（英文 Sober / Mild / Intoxicated / Overdosed）；圆环按 等级/3 填充，不伪造百分比。
- 更新 VitalsBoard Tooltip 与英文翻译；纠正对原始素材文件名的理解：oxygen_* 是水滴（水分），water_* 是胶囊（药物浓度），suit_o2_* 是 O₂（血氧）。

### 验证
- 实时角色帧（ARGO MOLE 内）：oxygen=100、hunger=98.8、thirst=78.2、intoxication=0 → 水分 78% / 食物 99% / 清醒 / O₂ 100%；英文对应 Sober。
- 样例帧更新：character_zh.png（26% / 64% / 清醒 / 100%）、character_en.png（26% / 64% / Sober / 100%）；中英文 8 页 + 待机页 UI 回归通过；Tooltip 与等级翻译测试通过。
- v1.3.2 安装：主程序 exe SHA-256 `d75d5ce5feb466d344da96f4de0bdeb2b2dae9abecd8cbb80d9bbee1a1051187`；注册表 DisplayVersion=1.3.2；日志 `启动 v1.3.2`；冻结版英文标题正常；OCR 自检约 5.1 秒。
- Release 资产：`StarHelm-v1.3.2-installer-win64.zip`（174.7 MB，SHA-256 `aa3c36440ab169c5ac2a3dd51a21d9492b0fa2b01683d3514cfb064ce0f47289`）。
- 未验证：游戏人物面板的精确药物浓度百分比（遥测只有 0–3 级，没有百分比）；开加力（engaged=True）与游戏 HUD 的实时对照。

## [1.3.1] - 2026-12-27

### 修正
- 飞船页右侧「余量」卡片去掉与顶部重复的「氢燃料 / 量子燃料 / 加力余量」三行，并移除卡片右上角重复的油箱容量文字；保留护盾/船体余量。
- 顶部「推力输出」更名为「加力输出」（英文 Boost Output），无数据时显示「无加力数据」；提示文字注明来源为遥测 `flight.instruments.boost.output` / `boost.reserves`，官方协议没有单独的常规主推力字段。
- 增补加力输出数据口径说明：`boost.output` / `boost.reserves` 为 0–1 比例，界面 ×100、平滑并四舍五入到整数百分比，不是按速度或物理模型推算。

### 本轮实时核对
- 用户反馈时连续采样 287 帧 / 15 秒：`vehicle=False`、`locomotion=步行`，所有帧都有 location 与 `jurisdiction=无政府`。无载具时航速/燃油/加力/G 等读数为空是正确行为；截图中「司法管辖 —」未在该采样中复现。
- 尚未取得真实载具/加力帧；进入飞船并开启加力后的 `boost.output` 与游戏 HUD 对照仍待实测。

### 验证
- 中文 8 页、英文 8 页 + 待机页 UI 回归通过；英文 `Boost Output` 标题不截断，右侧「Reserves」只保留 Shield/Hull 两行。
- v1.3.1 主程序 exe SHA-256 `838a41735077f6f704604122c2b5df9009ee5a3fb43b9dc55179f413f22578d6`；安装后 `DisplayVersion=1.3.1`；安装副本启动日志 `启动 v1.3.1`；冻结版英文标题正确；OCR 自检成功（约 6.2 秒）。
- Release 资产：`StarHelm-v1.3.1-installer-win64.zip`（174.7 MB，SHA-256 `a0149cf2820ced01ccda97b09030c2f89f9ff6e5ed00a721b796a91dbbabb70c`）。

## [1.3.0] - 2026-12-27

### 新增
- **界面语言**：设置 → 界面语言 → 简体中文 / English，离线即时切换并保存，无需重启或重连遥测；首次启动跟随 Windows 显示语言。
- **离线本地化层** `i18n.py` 与 `assets/i18n/en.json`（774 条字符串 + 101 条模板），运行时只读本地文件；覆盖导航、页面、面板、按钮、对话框、托盘/窗口标题和自绘文字。
- **语音本地化**：默认 16 条告警文案跟随界面语言；用户自定义文案保留；SAPI「自动」优先当前界面语言的发音人。
- **数据名双语**：舰船名、武器名、厂商、类别、星图地点、矿石名、蓝图名按界面语言选择官方中文/英文；星图与地点缺英文时用 `global.ini` 中英对照补齐。
- 英文界面排版适配：仪表标题按翻译宽度测量、余量标签列自适应、告警灯英文短标签缩小字号、按钮避免 `&` 助记符。
- 开发文档：`README.en.md`、`CHANGELOG.md`、`requirements.txt`、`requirements-ocr.txt`、`tools/i18n/` 构建脚本。
- 许可证：项目原创源代码与文档采用 MIT（`LICENSE`）；第三方游戏素材/本地化文件/社区数据不适用 MIT，见 `THIRD_PARTY_NOTICES.md`。

### 验证
- 中文 8 页 UI 回归通过；英文 8 页 + 待机页截图通过（仅语言下拉的原生名称未翻译）。
- en → zh → en 实时切换、配置文件持久化、主题 `userData` 保存、语音默认/自定义文案行为、告警英文模板测试通过。
- 打包安装 v1.3.0：安装副本 exe SHA-256 与 dist 一致；安装副本启动日志 `启动 v1.3.0`；冻结版英文启动标题为 `StarHelm · Star Citizen · Live Telemetry Cockpit`；OCR 自检成功（质量 4535 / 抗性 22.0 / 不稳定性 140.28 / 组成 15.29 SCU，约 6.4 秒）。

### 已知限制
- 基础英文为构建期机器翻译 + 术语覆盖；部分长句仍可能不自然。
- 仅内置简体中文和 English；部分玩家输入或仅含中文的社区数据可能保留中文。
- 英文游戏界面的 OCR 尚未验证；英文 SAPI 实际发声未在本环境试听；未重新上游戏做完整实机验证。
- 无自动更新器；需要从 Releases 下载新安装包覆盖安装。

## [1.2.3] - 2026-12-27

- 航速 + 氢/量子三只仪表加统一卡片框；燃油油箱图标与 `当前/容量 SCU` 移出表盘、放到表盘下方。
- 遥测连接断开语音每次程序启动最多 2 次。
- 护盾语音收紧：只在 `受击` annunciator 亮起且护盾供电正常时触发；量子 `校准中/跃迁中/冷却中`、玩家主动关盾、单纯护盾数值下降均不再误报。
- 修复受击首帧可能误报「护盾正在回复」。
- 新增「导弹来袭」告警（`annunciators["导弹"]`，Incoming missile warning），语音页共 16 条事件；不监听自身武器发射。
- 已知限制：遥测无单独“被锁定”字段，锁定/来袭共用告警灯；导弹告警灯语义未在真实游戏内验证。

## [1.2.2] - 2026-12-27

- 心电图标改为 ECG 监护式扫描：白色支架固定，中央波形逐段变粉；每扫描一次 = 一次心跳，速度跟随真实心率；QRS 尖峰（相位 0.50）触发粉色光晕；无心率数据时保持静态。
- 新增透明图层 `heart_frame.png`、`heart_trace.png`、`heart_trace_pink.png`。

## [1.2.1] - 2026-12-27

- 系统页新增服务器/分片信息与官方 RSI Status 外部状态面板（含 5 分钟自动刷新）。
- 恢复完整飞船页并加入航速/燃油/推力/过载/航向仪表；上船切飞船、下船切人物。
- 取消量子跃迁期间强制锁页；量子结束后仅当仍停在星图时才返回原页。
- 修复服装氧气误用血氧、合约详情只到首帧就丢失的问题；修正小油箱 SCU 小数位。
- 新增本机 OCR：「读取扫描面板」截屏/最新游戏截图/框选区域 → RapidOCR 识别 → 人工校正；独立 `ocr_worker` 助手随安装包分发。
- 已知限制：OCR 是屏幕识别，矿物名称易误读，必须人工确认；远程状态页只表示官方总体状态，不代表当前分片负载。

## [1.2.0] - 2026-12-27

- 推力改数字面板；飞行/飞船页面合并（隐藏旧飞行页）；人物页视觉重做；可交互星图；矿头助手；表情按钮放大。
- 新增 `localization.py` + `assets/global.ini`：舰船/武器/厂商/地点中文名称。
- 设置页拆分外观与独立语音页；重写 SAPI/自定义 TTS 命令后端；新增 15 条告警状态机，玩家关盾/量子关盾不误报。
- 已知限制：当时扫描数据只能手动输入；语音与游戏内联调未完整验证；主题未覆盖所有硬编码颜色。

## [1.1.2] - 2026-12-27

- 燃油 SCU 读数字号收小一档；加油机图标移到读数正下方底部居中，低油量时图标变红并带光晕。
- aUEC 顶栏预留固定槽位，金额永不截断；容量未收录提示改到 tooltip。

## [1.1.1] - 2026-12-26

- 飞行表盘去遮挡；顶栏防挤压；人物页生命体征视觉重做（13 个 SVG 图标、动态弧环）；扫描页按原版第 04 屏重做并加入矿石蓝图对照（37 种矿石 / 1717 项蓝图）。

> 更详细的历史与验证记录请见 README 中的修订章节。
