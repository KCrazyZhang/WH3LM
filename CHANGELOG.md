# 更新日志

本项目遵循“每版一个 Git Tag、每版一个 GitHub Release”的发布方式，历史版本与源码不会被覆盖。

---

## [V0.7.0] — Compatibility Beta (2026-12-28)

- 修复 LOC 导出路径统一写入 `text/db` 的缺陷：按目标原 MOD 的实际 LOC 目录拆分；共享 KEY 跨目录时使用同一个胜出译文，保留原文未覆盖的行。
- 新增可选的按播放集独立命名模式，支持当前播放集自定义名称标签、稳定 ID 区分、旧合集保留和启用提醒。固定命名模式仍为默认。
- 扩展生成包识别与覆盖检查，阻止不同播放集的 WH3LM 合集被当成汉化来源。
- 将后端和 WebView 导入纳入启动异常捕获，添加 `startup_error.log`、启动阶段记录、`--diagnose` 与 `Start_Diagnostics.bat`。
- 保留原有用户配置、汉化优先级、源文件保护和自动更新功能；尚未在真实 WH3 对应 MOD 播放集中实测，建议先用测试播放集验证。

---

## [V0.6.4] — Public Beta

- 主窗口、网页标题和关于页面显示「KCrazyZ的汉化MOD管理器」；内部项目名 WH3LM、EXE 名及配置目录保持不变。
- 默认生成文件名为 `!!!!!WH3CN_Custom_Mod_Compilation.pack`；识别旧生成包并排除其作为汉化来源，保留旧包且提醒人工停用。
- 替换历史复用的 BBCode 解析器及 PACK 索引读取器；保持现有接口、只读安全边界与格式兼容，新增专项测试。
- 保留 V0.6.3 正式更新器、更新清单（待 CI 发布成功后更新）与 GitHub 发布流程。
- 保留第三方许可及历史声明；详见代码来源审查报告。

---

## [V0.6.3] — 2026-12-06 · Public Beta

### 新增

- **应用内版本更新**（设置 → 版本更新）：
  - 手动检查，以及启动时自动检查（24 小时一次，可关闭）；正式 / Beta 渠道可切换，可忽略指定版本。
  - **独立更新清单** `update/update-manifest.json`：`main` 分支上由 GitHub Actions 在 Release
    发布且 6 个资产全部校验通过后自动生成并提交，按 `stable` / `beta` 两个渠道分别记录版本、
    SHA256、大小、下载地址与更新日志；客户端优先读清单，失败时回退 GitHub Releases API。
  - 只从本仓库 Release 的固定地址下载 `WH3LM_V<版本>_Windows_x64.exe`；清单 `sha256`、
    同一 Release 的 `SHA256SUMS.txt`、GitHub API 的 `digest` 必须三者一致。拒绝非 GitHub 域名、拒绝降级。
  - 下载后校验文件大小与 `MZ` + `PE\0\0` 文件头，安装前对暂存文件再次做 SHA256 校验。
  - 下载地址支持多镜像顺序回退：当前只启用 GitHub，`gitee` 字段与代码路径已预留但不在白名单内。
  - 仅**单文件 Windows EXE** 支持原位安装：用户确认 → 旧进程退出 → 临时副本完成替换 →
    启动新版本并由新进程回报界面已就绪 → 旧 EXE 保留为 `.bak` 备份。
  - 下载不完整 / 哈希不符 / 不是 PE 文件时拒绝安装；已替换但新程序未确认启动时**不强制结束**，
    保留备份并提示手动恢复；新程序启动失败则自动还原备份并重启旧版本。
- **一键发布脚本** `Publish_GitHub_Release.bat`（调用 `publish_release.py`）：检查干净 `main`、`origin`
  是否正式仓库、`VERSION` 与 `CHANGELOG.md` 标题是否一致、Tag 是否已被占用、本地是否包含远程 `main`，
  运行完整测试后要求手动输入版本号确认，最后用 `git push --atomic` 同时推送提交与 Tag。禁止强推。
- 新增 `test_updater.py`（23 项）：版本比较、渠道过滤、忽略版本、草稿/非 GitHub 资产、禁止降级、
  校验文件解析、哈希不符拒绝、启动失败回滚、下载重试与断流、UTF-8 BOM 兼容、更新清单解析与校验、
  stable/beta 渠道选择、Gitee 镜像预留、清单与 SHA256SUMS 交叉校验、镜像回退、PE 文件头、中文路径回滚。

### 变更

- 设置窗口新增「版本更新」页；发现新版本时标题栏显示「发现新版」入口。
- GitHub Actions 发布流程改为**草稿优先**：先创建 Draft Release → 逐个上传资产（不覆盖已存在文件）→
  校验 6 个资产的名称与大小 → 才取消草稿并标记 Pre-release。已完整发布的同名 Tag 会被**跳过而不是覆盖**，
  已发布但资产不全的 Tag 会让流程失败并提示人工处理。
- 版本号统一为 `0.6.3`（后端 `VERSION`、前端标题、发布说明一致）。
- 「版本更新」页显示本次信息的来源（更新清单 / Releases API）、渠道与发布时间。

### 修复

- **更新器不再因 UTF-8 BOM 拒绝读取**：`settings.json`、`manifest.json` 统一用 `utf-8-sig` 读取
  （写回仍是不带 BOM 的 UTF-8）。此前若更新暂存目录中的 JSON 由第三方工具（如 PowerShell 的
  `Set-Content -Encoding utf8`）写入，会报 `Unexpected UTF-8 BOM (decode using utf-8-sig)` 并导致更新失败。
- **下载中断可重试**：连接被重置或流被截断时最多重试 3 次，只有“字节数正确但 SHA256 不符”才判定为
  安全失败并立即终止；此前一次 26 MB 下载中途断开就会直接失败。
- **更新 helper 的退出码真实反映结果**（0 成功 / 1 失败），便于日志与故障排查；此前窗口化进程恒返回 0。

### 说明

- **V0.6.2 没有更新器**，第一次升级到 V0.6.3 必须手动下载；从 V0.6.3 起才支持应用内更新。
- 源码运行与 `--onedir` 目录版不支持原位更新，请从 Releases 手动升级。
- 更新包**没有数字签名**；`SHA256` 只能证明“文件与同一 Release 的清单一致”，不能抵抗发布账号被攻破。
- 不修改汉化核心规则、数据格式与本地用户配置。

---

## [V0.6.2] — 2026-12-06 · Public Beta

首个公开发布版本。

### 新增

- **MOD 播放集来源**可在「设置 → 基础设置」中选择：
  - **Wyccc Mod Manager**：沿用原有 `state.db` / `settings.json` 只读读取。
  - **WHMM / WH3 Mod Manager**：读取 EXE 同目录的 `config.json` 或 `%APPDATA%/wh3mm/config.json`，
    支持 v2.16.14 的 legacy JSON 结构与新式 `games.wh3` 紧凑结构，可读取当前记录与已保存预设。
  - **官方 MOD 管理器**：默认读取 `%APPDATA%/The Creative Assembly/Warhammer3/modprofiles` 下已保存的 `.twmods` 文件，
    也可直接指定单个文件路径。
- 三种来源各自独立保存配置路径、预设与个人汉化合集，切换来源后需重新读取目录并扫描。
- 读取过程一律只读，**不修改**任何外部管理器的配置文件。

### 变更

- Wyccc 工坊元数据缓存改为**可选**的简介补充来源，播放集本身不再依赖其数据库。
- 播放集切换后清除旧扫描结果，避免跨来源复用错误状态。

### 修复

- 重名 MOD、缺失 MOD 文件时给出明确提示，而不是静默忽略。
- 官方 `.twmods` 按文件记录顺序读取（不保证与游戏内实际排序一致，已在界面与文档中说明）。

### 发布工程

- 新增 `.gitignore`、`LICENSE`（MIT）、`THIRD_PARTY_NOTICES.md`、`README_EN.md`、本更新日志。
- 新增 GitHub Actions 工作流 `.github/workflows/build-windows.yml`：手动触发 + Tag 触发，测试、构建、
  打包便携版与源码包、生成 `SHA256SUMS.txt`、上传 Artifacts，Tag 构建时自动创建 Pre-release。
- 新增 Issue 模板：Bug Report / Feature Request / MOD Compatibility Issue。
- 依赖版本固定到已验证的次版本（`requirements.txt`），构建依赖单独放在 `requirements-build.txt`。
- 修复测试代码在 Windows 上的可移植性问题（SQLite 夹具句柄未关闭、读写未指定 UTF-8），
  以及 `latest_manifest()` 在 8.3 短路径下的路径比较问题（仅影响报告目录显示）。详见 TEST_REPORT.md。

### 未包含

- 没有“无播放集全库扫描”模式。
- 不支持官方管理器的未保存当前列表与旧启动器内部数据库。

---

## 早期版本（摘要）

| 版本 | 主要变化 |
| --- | --- |
| V0.6.1 | 修复缩略图延迟加载（监听可见容器而非隐藏 `<img>`）；列表 128px / 详情 640px 独立缩放；图片读取与解码移出主 API 锁；本地图片缓存 `%LOCALAPPDATA%/WH3LM/artwork_v1`，约 96 MiB 上限。 |
| V0.6.0 | 迁移到 pywebview + Edge Chromium 的三栏网页界面；`web_main.py` / `web_backend.py` 桥接真实扫描、匹配、合集、生成与报告；保留原匹配规则。 |
| V0.5.5 | 界面修订：汉化资源区与合集区缩略图/顺序号；默认排序改为可添加项优先；左侧详情改为图文布局。 |
| V0.5.4 | Tkinter 界面稳定性与报告细节完善；77 项测试通过。 |
| V0.5.3 | 设置分页、DEBUG 工具显隐、来源详情联动、BBCode 富文本、右键菜单与双向拖拽完善。 |
| V0.5.2 | 双向拖拽、目标高亮、Esc 取消、重复添加保护、右侧多选拖出、配置持久化。 |
| V0.5.1 | 三栏联动、封面与简介显示、候选窗口、自动/手动加入与移除、配置持久化。 |
| V0.5.0 | 三栏布局重构、DEBUG 模式、行内加减、左右详情联动。 |
| V0.4.x | 共享 KEY、冲突处理、独立包额外词条、人工补译、报告分页、Windows 构建脚本。 |

各版本的详细测试记录见仓库中的 `TEST_REPORT_V0xx.md`。
