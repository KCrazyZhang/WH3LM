# WH3LM 更新器设计说明（V0.6.3）

> V0.7.1 补充：每次启动后台检查（可关闭），发现新版自动弹窗；新 EXE 使用发布版本文件名，禁止覆盖已存在的目标，旧 EXE 留存为备份。兼容旧 helper 的 target 握手，旧版本化文件名会在下一次正常启动时迁移。本页其余内容为 V0.6.3 历史设计。

本文说明 WH3LM 应用内更新器的工作方式，并与参考实现
[Wyccc Mod Manager](https://github.com/scnjwyc/wyccc-warhammer-mod-manager)（MIT，© Wyccc）
的更新机制做对比。WH3LM 只借鉴其「独立清单 + 多渠道 + 多镜像回退」的思路，
下载来源、替换流程、就绪确认与备份策略仍按 WH3LM 自身需求实现。

## 1. 版本发现

两级来源，**都只允许本项目自己的 GitHub 仓库**：

1. **更新清单（主）** — `https://raw.githubusercontent.com/KCrazyZhang/WH3LM/main/update/update-manifest.json`
   - 由 `.github/workflows/build-windows.yml` 在 Release **发布且 6 个资产逐一校验通过之后**生成并提交到 `main`；
     清单提交带 `[skip ci]`，不会重复触发构建。
   - 结构（`schema_version: 1`）：

     ```json
     {
       "schema_version": 1,
       "app": "WH3LM",
       "channels": {
         "beta": {
           "version": "0.6.3",
           "published_at": "2026-12-06T…Z",
           "changelog": "…",
           "download": {
             "url": "https://github.com/KCrazyZhang/WH3LM/releases/download/v0.6.3/WH3LM_V0.6.3_Windows_x64.exe",
             "mirrors": { "github": "…", "gitee": "" },
             "filename": "WH3LM_V0.6.3_Windows_x64.exe",
             "sha256": "…",
             "size": 26080040
           }
         },
         "stable": { }
       }
     }
     ```

2. **GitHub Releases API（兼容回退）** — 清单取不到、解析失败或清单里没有当前渠道的版本时，
   回退到 `releases?per_page=100`，按语义化版本比较、过滤草稿与非当前渠道的预发布。
   这保证 V0.6.3 之前发布的旧版本、以及 raw.githubusercontent.com 不可达时仍能更新。

渠道：`beta`（默认）接受预发布版本；关闭后只认 `stable`。选择规则是「在当前允许的渠道里取版本号最大者」，
所以正式版比 Beta 新时也会被 Beta 用户看到。

本轮所有 Release 都标记为 Pre-release，因此实际只会写入 `beta` 渠道；`stable` 槽位留给将来的正式版。

## 2. 下载与校验

1. 下载地址固定为本仓库 Release 资产 `WH3LM_V<版本>_Windows_x64.exe`，任何解析出的地址都必须通过
   `allowed()`：仅 `https`、无用户名密码、默认 443 端口，且主机属于
   `github.com` / `api.github.com` / `raw.githubusercontent.com` / `release-assets.githubusercontent.com` 等 GitHub 域名。
2. **三方哈希一致**才继续：更新清单 `download.sha256`、同一 Release 的 `SHA256SUMS.txt`、
   GitHub API 的 `digest`（若提供）。
3. `download_file()` 流式写入并边写边算 SHA256：
   - 连接被重置 → 最多重试 3 次；
   - 实际字节少于声明大小 → 按「截断」重试；
   - 字节数正确但哈希不符 → **立即失败，不重试**（安全失败）。
4. 下载完成后：
   - 文件大小必须等于清单 `size`；
   - `MZ` 头 + `e_lfanew` 处的 `PE\0\0` 必须成立（比只看 `MZ` 更严）；
   - 写入 `manifest.json`（tag / sha / size / channel / source）。

镜像：`download.urls` 依次尝试。当前只有 GitHub；`gitee` 字段会被读取，
但 `gitee.com` 尚未加入 `allowed()`，因此**现在不会真的去 Gitee 下载**。将来启用只需两处改动：
白名单加域名、清单里填 `mirrors.gitee`。

## 3. 安装、重启与回滚

仅在 **Windows 单文件 PyInstaller EXE** 上可用（`onefile()` 判定 `sys.frozen` + `_MEIPASS` + `.exe`）。

1. 用户在应用内确认 → `install()`：
   - 再次校验暂存文件：PE 头、SHA256、大小；
   - 记录 `target` / `pid` / `oldsha`；
   - 把**当前正在运行的 EXE** 复制为 `helper.exe`，以隐藏参数
     `--wh3lm-update-helper <token>` 启动。
2. `helper_main()`：
   - 校验 `sys.executable` 必须是暂存目录里的 `helper.exe`；
   - 校验 `target` 是绝对路径 `.exe`、不是符号链接，且 `oldsha` 与当前目标、helper 自身一致；
   - `wait_parent(pid)` 等旧进程退出（OpenProcess + WaitForSingleObject，60 秒超时）。
3. `replace_and_launch()`：
   - 先写 `<目标名>.<token>.pending` 副本并**再次**校验 SHA256 与 PE 头；
   - 目标 → `.bak` 的改名带 20 秒 `PermissionError` 重试（应对 Windows 文件占用）；
   - `.pending` → 目标；
   - 以 `PYINSTALLER_RESET_ENVIRONMENT=1` 和 `WH3LM_UPDATE_READY=<token>` 启动新版本；
   - **等待新进程写入 `ready` 文件**（新版本启动后由前端调用 `update_ready` 端点写出）才算成功。
4. 成功：保留 `.bak`（用于手动回滚），不主动删除。
   失败：新进程已退出 → 把 `.bak` 改回目标并重启旧版本；
   新进程仍在运行但未确认就绪 → **不强制结束**，保留 `.bak` 并提示手动恢复。

中文路径：全程使用 `pathlib` + 字符串路径，不经过命令行拼接；测试覆盖含空格与中文的目录。

## 4. 与 Wyccc Mod Manager 的机制对比

| 维度 | Wyccc Mod Manager 1.4.x | WH3LM V0.6.3 |
| --- | --- | --- |
| 版本发现 | 独立 `update-manifest.json`（每个渠道一个 URL），Gitee 优先、GitHub 回退 | 独立 `update/update-manifest.json`（单文件含 `stable`/`beta` 两槽位），raw.githubusercontent 优先、GitHub Releases API 回退 |
| 渠道 | 按系统语言选择 Gitee/GitHub 源 | 按用户设置选择 stable/beta 渠道，取允许渠道中的最高版本 |
| 下载源 | 清单里的 `download.url` + `mirrors`，逐镜像回退 | 固定为本仓库 Release 资产名，`urls` 逐镜像回退；Gitee 字段预留但白名单未放开 |
| 完整性校验 | 清单 `sha256` + `size` + `MZ` | 清单 `sha256` == `SHA256SUMS.txt` == GitHub `digest`（三方）+ `size` + `MZ`/`PE` 头 |
| 断线处理 | 无重试，失败即换镜像 | 同一 URL 最多重试 3 次（连接重置/截断），哈希不符不重试 |
| 替换执行者 | 生成的 PowerShell 脚本（`Start-Process`） | 复制自身为 helper 进程（无脚本、无外部命令），`--wh3lm-update-helper` 参数区分角色 |
| 旧版本等待 | 轮询 `Get-Process -Id` | `OpenProcess` + `WaitForSingleObject`，60 秒超时 |
| 成功判定 | 启动后 1.5 秒未退出即视为成功 | 新版本必须**回报前端已就绪**（`ready` 文件）才算成功 |
| 备份 | `.update-backup`，成功 1.5 秒后删除 | `.bak`，**成功也保留**，供用户手动回滚 |
| 失败恢复 | 复制/启动异常时回滚并重启旧版本 | 启动失败自动回滚并重启；已替换但未确认时保留备份并提示，不强杀进程 |
| 错误呈现 | `install-error.log`（utf-8-sig），前端消费 | `error.txt`（UTF-8）+ 原生消息框 + `wh3lm_error.log`（启动异常） |
| 配置/清单读取 | `utf-8-sig` | `load_json()` 统一 `utf-8-sig`，写回不带 BOM |

## 5. 安全边界

- 不接受用户输入的下载地址，不执行用户提供的命令或脚本。
- 拒绝非 HTTPS、带凭据、非 443、未知主机的地址，并校验重定向目标。
- 更新只写 `%LOCALAPPDATA%\WH3LM\updates\<token>\` 和 EXE 同目录的 `.bak` / `.pending`；
  不触碰个人合集、扫描缓存、游戏文件或其他管理器配置。
- 没有数字签名：SHA256 只能证明「与同一 Release 的清单一致」，无法抵御发布账号本身被攻破。

## 6. 许可与致谢

- [Wyccc Warhammer Mod Manager](https://github.com/scnjwyc/wyccc-warhammer-mod-manager)，
  MIT License，© Wyccc。本项目的更新清单/渠道设计参考其 `backend/update_service.py`，
  未复制其代码；许可证原文见 [`LICENSE-Wyccc.txt`](../LICENSE-Wyccc.txt)。
