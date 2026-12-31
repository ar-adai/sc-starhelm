# 客户端更新与镜像回退

适用范围：StarHelm 源码工作区 2026-12-30 之后的版本（版本号仍由维护者发布时决定）。

## 玩家端行为

1. 启动后约 3.5 秒自动检查一次更新；也可在「设置 → 版本与更新」点「检查更新」。
2. 先请求 GitHub Releases API：`https://api.github.com/repos/ar-adai/sc-starhelm/releases/latest`。
3. GitHub API 不可用时，依次通过 `update_mirrors` 中的镜像前缀读取：
   - `.../releases/latest/download/update-manifest.json`
   - `.../releases/latest` 的 API 转发地址
4. 只有远端版本号高于当前 `theme.VERSION` 才提示；可用「稍后提醒」或「跳过此版本」。
5. 选「下载并安装」后：下载安装包 → 校验 SHA-256 → 解压到临时目录 → 启动安装向导 → 主程序退出。
6. GitHub 无法访问时，更新弹窗可「复制镜像链接」到浏览器手动下载；手动包仍应核对 SHA-256。

自动安装**拒绝没有 SHA-256 校验值的更新包**。镜像只负责传输，最终以哈希为准；但哈希值本身也来自
Release/清单，因此应尽量使用可信镜像，并在关键版本用 Release 页面公布的哈希二次核对。

## 发布新版本时必须上传的三个附件

- `StarHelm-vX.Y.Z-installer-win64.zip`
- `SHA256SUMS-vX.Y.Z.txt`
- `update-manifest.json`

`update-manifest.json` 用仓库工具生成：

```powershell
python tools\make_update_manifest.py `
  --tag vX.Y.Z `
  --checksum release\SHA256SUMS-vX.Y.Z.txt `
  --notes docs\releases\vX.Y.Z.md `
  --out release\update-manifest.json
```

把生成的 `update-manifest.json` 作为同一 GitHub Release 的普通附件上传。清单里的安装包 URL 使用相对文件名，
客户端会基于清单实际所在 URL（直连或镜像）拼出下载地址，因此不会写死单一镜像。

## 配置项（可选手工配置，程序不会清空其它设置）

在 `%LOCALAPPDATA%\StarHelm\config.json` 中：

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `update_check_on_start` | 未设置视为 `true` | 启动后自动检查 |
| `update_manifest_url` | 空 | 自定义静态清单地址；设置后优先使用它 |
| `update_mirrors` | 未设置使用内置两项 | 字符串或数组；每项是镜像前缀，会直接拼在完整 GitHub URL 前 |
| `update_skipped_version` | 空 | 用户跳过的版本号 |

内置镜像（第三方公共服务，可能变更或失效）：

- `https://gh-proxy.com/`
- `https://ghfast.top/`

它们不属于本项目，传输可用性不由本项目保证；镜像看到的是对公开 Release 文件的请求。涉及组织网络策略时，
可以把它改为自建 GitHub 反向代理前缀，或使用 `update_manifest_url` 指向自己可信的静态清单。

## 当前核对（2026-12-31）

- 公开最新 Release 为 `v1.9.5`。
- 该 Release 已上传 `StarHelm-v1.9.5-installer-win64.zip`、`SHA256SUMS-v1.9.5.txt` 与 `update-manifest.json`，
  GitHub API 直连与镜像清单回退均可使用。
- GitHub API 返回安装包资产带有 `digest: sha256:...`，客户端可直接使用。

## 未完成 / 不在本客户端范围内

- 更新器不自行提权，不静默安装，不自动重启主程序；由安装向导完成覆盖安装。
- 不做增量差分更新，下载的是完整安装包（约 175 MB）。
- 未实现数字签名密钥轮换；发行方可用 SHA-256 与 Release 说明做人工复核。
