# WH3LM V0.6.3 测试报告

> 本报告只记录**实际执行过**的测试。未执行的项目一律标注为「待实机验证」，不虚构结果。

- 测试日期：2026-12-06
- 测试环境：Windows 11 x64（10.0.26300）、Python 3.12.10 (64-bit)、PyInstaller 6.22.3、Node.js 24.21.0
- 依赖版本：zstandard 0.25.0、lz4 4.4.5、Pillow 13.0.0、pywebview 6.2.1

## 1. 自动测试

```bat
python -m unittest discover -p "test_*.py" -v
node --check frontend/app.mjs
```

| 项目 | 结果 |
| --- | --- |
| Python 测试数量 | **114**（V0.6.2 的 91 项 + 更新器 23 项） |
| 通过 | **114** |
| 失败 / 错误 / 跳过 | 0 / 0 / 0 |
| 退出码 | 0 |
| 前端 JS 语法 | `app.mjs`、`workshopBbcode.mjs`、`demo.mjs` 均通过 `node --check` |

更新器专项测试（`test_updater.py`，23 项）覆盖：语义化版本比较（含 `-rc.N`）、正式/Beta 渠道过滤、
忽略版本、草稿与非 GitHub 资产拒绝、禁止降级、`SHA256SUMS.txt` 解析、HTTPS/域名白名单、
哈希不符拒绝替换、启动失败回滚、下载重试（连接被重置）、流被截断后重试、**UTF-8 BOM 兼容**、
写回不带 BOM、更新清单解析与拒绝（错误 app / schema / sha / size / 文件名）、stable 与 beta 渠道选择、
Gitee 镜像「已声明但未启用」、清单哈希与 `SHA256SUMS.txt` 交叉校验、镜像地址回退、
`MZ`+`PE` 文件头检查、含中文与空格的路径下替换失败回滚。

## 2. 更新器实机测试（Windows）

### 2.1 单文件 EXE 的替换 / 重启 / 回滚 —— 用**真实冻结 EXE** 实测

用 PyInstaller 单文件构建出 25,164,335 字节的 `WH3LM.exe`，在隔离目录 + 隔离 `%LOCALAPPDATA%` 下，
按 `updater.install()` 的真实产物（`new.exe` / `helper.exe` / `manifest.json`）驱动
`WH3LM.exe --wh3lm-update-helper <token>`：

| 用例 | 结果 |
| --- | --- |
| 正常升级 | ✅ helper 退出码 **0**；`ready` 写入 `0.6.3`；原 EXE 被替换为新版本；`.bak` 保留旧 EXE 且哈希一致；无 `.pending` 残留；新进程窗口标题 `WH3LM · 汉化MOD管理器 V0.6.3` |
| **manifest 带 UTF-8 BOM**（本次上报的缺陷） | ✅ 修复后成功：helper 退出码 0，`ready` 写入，EXE 替换完成，`.bak` 正确 |
| 期望哈希不符 | ✅ helper 退出码 **1**；原 EXE 未被替换；未产生 `.bak`；错误写入 `error.txt`（`更新文件或目标无效`）并弹窗提示 |
| 新 EXE 启动即失败（用会立即退出的 `where.exe` 冒充） | ✅ 自动回滚：原 EXE 逐字节还原、`.bak` 被移回、旧版本重新启动、`error.txt` 记录 `新版本启动失败`，helper 退出码 1 |
| 用户配置隔离 | ✅ 更新前后 `%LOCALAPPDATA%\WH3LM\preferences.json`（含 `collections_v041` 合集）哈希完全一致 |

说明：失败用例会弹出「WH3LM 更新」提示框（设计如此），测试中由脚本自动关闭，因此测试过程中桌面上
短暂出现的错误对话框属于**预期测试行为**。

### 2.2 下载与校验 —— 真实 26 MB 资产 + 真实 socket

用本地 socket 服务器托管**真实发布资产**（V0.6.2 Release 的 `WH3LM_V0.6.2_Windows_x64.exe`，
26,080,040 字节，SHA256 `93a01a84…fcc5`），直接调用 `updater.download_file()`：

| 用例 | 结果 |
| --- | --- |
| 普通下载 | ✅ 收到 26,080,040 字节，SHA256 与清单一致，`MZ` 头正确 |
| 首次连接在 1 MB 处被切断 | ✅ 自动重试后完整下载成功，哈希一致 |
| 长度正确但 SHA256 不符 | ✅ 立即判定失败，**不重试**（安全失败） |
| 实际字节少于声明长度 | ✅ 判定为截断，重试 3 次后报错 |

### 2.3 真实 GitHub 网络

- ✅ **完整真实链路通过**：用应用同一份 `updater` 代码（未冻结）在 Windows 上执行
  `check → download`，对真实仓库 `KCrazyZhang/WH3LM` 生效：
  - `GET /repos/KCrazyZhang/WH3LM/releases` 返回 `v0.6.2`，`size=26080040`，
    `digest=sha256:93a01a84…fcc5`（与 `SHA256SUMS.txt` 一致）；
  - 下载 `WH3LM_V0.6.2_Windows_x64.exe` **26,080,040 字节全部完成**，状态 `ready`，
    `SHA256SUMS.txt` 校验通过，`MZ` 头正确。
- ⚠️ 本机网络（代理/TLS）不稳定：期间多次出现
  `CERTIFICATE_VERIFY_FAILED: unable to get issuer certificate` 与
  `SSL: UNEXPECTED_EOF_WHILE_READING`（curl 走 Windows schannel 正常，Python/OpenSSL 时好时坏）。
  这既解释了 V0.6.3 增加“下载断线重试”的必要性，也说明**在干净网络下仍建议再验证一次**。
- ⚠️ 待实机验证：断网、磁盘写满、权限不足、杀毒软件拦截更新替换。

## 3. 发布流程

- ✅ `git apply --check` 与 `git apply` 干净应用 V0.6.3 补丁，产物与作者提供的
  `WH3LM_V0.6.3_Windows_App_Source.zip` 中同名文件**逐字节一致**。
- ✅ `web_main.py` 用 `Merge_Web_Main.py` 合并后保留 V0.6.2 的错误日志机制，行尾统一为 LF，
  diff 仅 4 行新增 / 1 行修改。
- ✅ 版本一致性：`web_backend.VERSION='0.6.3'`、`frontend/index.html` 标题、`CHANGELOG.md` 标题一致。
- ✅ `Build_Windows_EXE.bat` 单文件构建成功（25,164,335 字节）。
- ✅ GitHub Actions 改为草稿优先发布（见 CHANGELOG），本次由 Actions 构建并发布 v0.6.3。
- ✅ 发布成功后由 Actions 生成 `update/update-manifest.json`（只写 `beta` 槽位，因为本轮为 Pre-release），
  并提交到 `main`；客户端优先读取该清单，失败时回退 Releases API。
- ✅ `docs/UPDATER.md` 记录了与 Wyccc 更新器在版本发现、下载、校验、替换、重启、回滚六个维度的对比。

## 4. 未验证 / 待实机验证

- 在真实《全面战争：战锤 III》中加载生成的 PACK 检查汉化效果。
- 真实 Wyccc / WHMM / 官方播放集的完整工坊库扫描与耗时。
- WebView2 中手工点击「版本更新」页、系统确认对话框、以及点击「安装并重启」后 `window.destroy()`
  的真实交互（本次通过直接驱动 helper 进程验证了其后的全部动作）。
- Windows 10 环境。
- 杀毒软件 / SmartScreen 对未签名 EXE 与更新替换的拦截。

## 5. 安全与隐私检查

- 仓库不含用户绝对路径、Steam 账号、播放集、扫描缓存、图片缓存、生成的 PACK 或游戏文件。
- 更新器只从 `github.com` / `api.github.com` / `release-assets.githubusercontent.com` 等白名单域名
  下载，拒绝非 HTTPS、带用户名密码、非 443 端口与未知主机的跳转；不执行任何用户提供的命令。
- 更新只替换 EXE 自身与 `%LOCALAPPDATA%\WH3LM\updates` 下的暂存文件，不触碰个人合集、游戏文件与外部管理器配置。
- 无数字签名：SHA256 仅证明与同一 Release 的清单一致，不能抵抗发布账号被攻破。

## 6. 发布后核验（V0.6.3 Release）

- ✅ Release `v0.6.3`：`draft=false`、`prerelease=true`、6 个资产齐全，由 Actions 以「草稿 → 上传 → 校验 → 发布」流程产生。
- ✅ 三方哈希一致：Release API `digest` = `SHA256SUMS.txt` 中该行 = `update/update-manifest.json` 的
  `download.sha256` = `f09ccd357896ead39587559c68490e466cab808b5d9e4b4a7244de7610a2f79f`，
  大小均为 `26,100,446` 字节；下载后本地计算一致。
- ✅ Actions 在发布后自动生成并提交 `update/update-manifest.json`（commit `cad16c3`，带 `[skip ci]`），
  `beta` 槽位记录 `0.6.3`、下载地址、sha256、size 与更新日志。
- ✅ 用真实数据验证清单优先路径：`UpdateService('0.6.2').check()` 得到
  `source=manifest, channel=beta, tag=v0.6.3, size=26100446`（不再走 Releases API）。
- ✅ 用**发布版 EXE**（从 Release 下载、SHA256 校验通过）重跑更新 helper 四个用例：
  正常替换 + 就绪握手（退出码 0、`ready=0.6.3`、`.bak` 保留）、BOM 清单、哈希不符拒绝（退出码 1、原 EXE 未动）、
  新版本启动失败自动回滚并重启旧版本；用户 `preferences.json` 全程未变。
- ⚠️ 本机对 `release-assets.githubusercontent.com` 的 Python TLS 校验间歇失败
  （`CERTIFICATE_VERIFY_FAILED`），因此 26 MB 资产改用 Windows schannel（curl）下载后做哈希核对；
  下载代码本身已在 §2.2 用真实 26 MB 资产 + 真实 socket 验证，并在 §2.3 有过一次真实 GitHub 完整下载成功的记录。
