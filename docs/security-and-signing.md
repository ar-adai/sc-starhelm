# 发布安全、数字签名与安全软件误报

核对日期：2026-12-30。

## 先说结论

- **没有哪个客户端能通过改代码“让 360 一定把软件列为安全”**。安全软件是否拦截由厂商的云端规则、文件哈希信誉、
  数字签名、行为启发式和用户举报决定；只有安全厂商能解除误报或给文件加白。
- 当前仓库里没有代码签名证书，也**没有对任何公开安装包做数字签名**。本机检查结果（2026-12-30）：
  - `build\batch_dist\星巡者·星枢\星巡者·星枢.exe`：`NotSigned`
  - `installer\dist_setup\星巡者·星枢安装向导\星巡者·星枢安装向导.exe`：`NotSigned`
  - `dist\星巡者·星枢\星巡者·星枢.exe`：`NotSigned`
  - `Cert:\CurrentUser\My`、`Cert:\LocalMachine\My` 的 CodeSigning 证书：空。
- 本机 Windows Defender 服务不可用，命令行扫描返回 `0x80004005`，因此本轮**没有**得到任何“杀毒全绿”的结论。
  360 在本机也不是可命令行调用的状态。不能把“源码没恶意行为”当作“360 不会误报”。
- 本轮做了能做的工程改进：为主程序/安装向导加入 Windows 版本资源（公司、产品、版本、描述），提供可执行文件签名脚本、
  发布安全门禁脚本和正式误报申诉流程。真正发布前仍需要一把**受信任的代码签名证书**。

## 为什么 PyInstaller 程序容易被误报

StarHelm 是 PyInstaller 打包的 Python/Qt 桌面程序，安装向导也是 PyInstaller 打包的 Tk 程序，且目前全部未签名。
这类程序常见触发因素：

1. **无发布者签名**：SmartScreen 会显示“Windows 已保护你的电脑/未知发布者”；360 等也会把新哈希、低信誉文件当可疑样本。
2. **打包运行时的行为特征**：自解压、大量临时文件、子进程（`ocr_worker.exe`、Windows PowerShell 语音识别）、本地网络端口
   （127.0.0.1:2942）。这些是正常功能，但启发式扫描可能报警。
3. **每次构建哈希都变**：新版本没有下载/使用信誉，不能沿用旧哈希的白名单。
4. **压缩包内嵌安装向导**：用户下载的是 ZIP，解压后才能看到 EXE，压缩包本身也没有签名概念；压缩包里的 EXE 仍是未签名。

不建议的“解决办法”：让玩家关闭杀毒、默认加入白名单、声称“绝对无毒/已经被 360 认证”。本项目不这样做。

## 发布前必须做的安全步骤

### 1. 购买/取得受信任的代码签名证书

- 面向外部分发，优先选择受 Windows 信任的 **OV 或 EV 代码签名证书**（证书颁发机构通常要求企业/个人身份验证）。
- EV 证书通常能更快建立 SmartScreen 信誉；OV/新的发布者身份仍可能需要一段下载信誉积累期。
- 自签名证书不能解决其他玩家的警告：它只适合本地测试签名流程，不能替代 CA 证书。

### 2. 给所有随包 EXE 签名并加时间戳

在构建完主程序、OCR worker、安装向导后、**压缩 ZIP 之前**签名。例如：

```powershell
# 只签名主程序和安装向导（路径按实际构建调整）
.\tools\sign_release.ps1 `
  -PfxPath 'C:\secure\starhelm-codesign.pfx' `
  -Path 'build\batch_dist\星巡者·星枢\星巡者·星枢.exe',
        'installer\dist_setup\星巡者·星枢安装向导\星巡者·星枢安装向导.exe'
```

如果证书已安装到证书库，可改用 `-Thumbprint`。脚本会遍历目录里的 EXE、调用
`Set-AuthenticodeSignature`（SHA-256 + RFC3161 时间戳）并要求结果为 `Valid`。

> 注意：`installer\payload.zip` 内的主程序也必须先签名再打 ZIP；只签最外层安装向导不够。
> 如果 OCR worker 也有 EXE，也一起签。

### 3. 发布前跑安全门禁

```powershell
.\tools\check_release_security.ps1 -RequireSigned `
  -Path 'build\batch_dist\星巡者·星枢',
        'installer\dist_setup\星巡者·星枢安装向导',
        'release\StarHelm-vX.Y.Z-installer-win64.zip',
        'release\SHA256SUMS-vX.Y.Z.txt',
        'release\update-manifest.json'
```

它会列出每个 EXE 的 Authenticode 状态、签名者、FileVersion/ProductVersion/CompanyName 和全部文件的 SHA-256。
`-RequireSigned` 在任一 EXE 未签名/签名无效时退出码为 2，适合放进发布脚本。

### 4. 向安全厂商提交误报复核（而不是“买一个安全标识”）

发布后若玩家看到拦截，收集：拦截截图（含引擎名称/时间）、文件 SHA-256、文件大小、下载 URL、数字签名状态。
然后让用户或维护者提交：

- **360**：软件误报反馈页 <https://open.soft.360.cn/report.php>；
  360 Total Security 可疑/误报文件上传 <https://website.360totalsecurity.com/en/suspicion/false-positive/>
  （该页面通常有单文件大小限制；约 175 MB 的安装包更适合填写公开下载 URL + SHA-256，而不是硬塞上传）。
  若要以“厂商”身份持续处理，可在 360 软件开放平台登记并提交检测。
- **Microsoft Defender/SmartScreen**：<https://www.microsoft.com/en-us/wdsi/filesubmission>，
  选择误报/软件提交并请求复核。SmartScreen 的发布者信誉机制见
  <https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation>。
- **其他引擎**（如火绒/腾讯/卡巴等）：同样走各自官方样本误报申诉通道，附上签名状态与公开哈希。

提交材料要真实，不要把测试包/未发布临时文件拿去提交；优先提交最终签名的发布文件，避免不同哈希反复污染信誉。

### 5. 减少误报的工程习惯

- 所有发行 EXE 嵌入完整版本资源（已加入 `starhelm.spec` 和安装向导 spec）。
- 不使用 UPX（当前两个 spec 都是 `upx=False`）。
- 不混淆、不动态加载未知二进制；固定依赖版本并保留 `requirements.txt` / 锁定来源。
- 每次发布生成 SHA-256、`update-manifest.json`，并让更新器强制校验哈希。
- 若用户看到拦截：指导其“不要关闭杀毒”，核对哈希后提交误报；已签名版本再让用户检查数字签名发布者。

## 本轮已完成与仍不能保证的事项

已完成：

- 主程序/安装向导的 Windows 版本资源文件与 spec 接入；
- `tools/sign_release.ps1`、`tools/check_release_security.ps1`；
- 本文件与更新文档、发布说明中的安全提示。

不能保证：

- 不保证 360、Windows Defender、SmartScreen 或其它引擎不弹窗；
- 不保证提交误报后立即解除，也不保证所有地区/所有引擎结果一致；
- 未经用户授权不会购买证书、不会上传用户文件到第三方、不会把软件伪装成“官方认证”。
- 目前没有受信任证书，**因此本次不能把“安全软件放行”作为交付结果宣称**。
