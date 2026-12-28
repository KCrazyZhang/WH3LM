# KCrazyZ的汉化MOD管理器 / WH3LM

**Warhammer III Localization Manager** · 当前版本 **V0.7.1 (Public Beta / Pre-release)**

[English README](README_EN.md) · [更新日志](CHANGELOG.md) · [测试报告](TEST_REPORT.md) · [第三方声明](THIRD_PARTY_NOTICES.md)

WH3LM 是一款专为《全面战争：战锤 III》（Total War: WARHAMMER III）设计的**独立桌面工具**，不是游戏内 MOD。
它扫描你本地已经下载的 MOD 与汉化资源，帮你判断哪个汉化补丁最适合某个 MOD，并把多个汉化补丁**整合成一个个人的汉化 PACK**，从而减少重复汉化资源与潜在冲突。

- 只处理**你自己电脑上已有**的 MOD 与汉化文件，不提供任何汉化补丁下载。
- 不修改游戏原始文件，不修改 Wyccc / WHMM / 官方 MOD 管理器的配置。
- 生成的是一个新的个人 PACK，是否停用原汉化补丁由你自己审核决定。

![WH3LM V0.6.4 历史截图](docs/screenshots/main-window-v064.png)

![WH3LM V0.6.3 历史截图](docs/screenshots/main-window.png)

> WH3LM 是独立的社区工具，与 Creative Assembly、SEGA 及 Games Workshop 无任何官方关联。
> Total War、WARHAMMER 及相关名称与商标归其各自所有者所有。

---

## 主要功能

| 能力 | 说明 |
| --- | --- |
| 自动匹配汉化资源 | 按 LOC KEY 比对原 MOD 与本地汉化补丁，估算覆盖率 |
| 覆盖率估算 | 显示每个候选汉化能覆盖多少词条，避免“看起来是汉化其实没多少” |
| 自动 / 手动选择来源 | 可整批自动选优，也可逐个 MOD 指定汉化来源 |
| 多 MOD 汉化合并 | 把多个汉化补丁合并成单个个人汉化 PACK |
| 个人汉化合集 | 按播放集保存“原 MOD → 汉化来源”的对应关系，可反复复用 |
| 共享 KEY 与冲突处理 | 同一 KEY 只选择一个译文；若原文跨不同 LOC 目录，同一译文写入每个相关目录；手动来源优先于自动 |
| 缺失词条导出 | 输出未被覆盖的 KEY，方便后续人工补译 |
| 人工译文导入 | 支持把人工翻译的文本合并进生成结果 |
| 播放集来源 | 支持 **Wyccc**、**WHMM / WH3 Mod Manager**、**官方 MOD 管理器已保存的 `.twmods`** |
| MOD 展示 | 本地缩略图、大封面、创意工坊 BBCode 简介富文本渲染 |
| 交互 | 双向拖拽、批量添加 / 移除、右键菜单、分页 |
| DEBUG 调试模式 | 先在游戏目录之外的空目录生成 PACK 并检查报告，再写入游戏 |
| 应用内更新（V0.6.3+） | 从 GitHub Release 检测新版本、下载单文件 EXE、`SHA256` 校验、确认后替换并重启，失败自动回滚 |
| 安全边界 | 创意工坊简介按纯文本 / 受限富文本渲染，不可信 HTML 无法调用本地文件接口 |

## V0.7.1：启动更新提醒与版本文件名

- 每次打开应用时后台检查（默认开启），有更新时自动弹出独立窗口，展示版本、说明与下载/安装按钮；离线或已是最新版本不打扰。可稍后、忽略版本或关闭自动检查。
- 安装后使用发布资产的版本化名称，旧 EXE 保留为 .bak；若目标版本文件已存在则拒绝覆盖，不修改个人设置或其他程序。
- V0.7.0 及更早版本在第一次升级时仍由旧更新器完成替换；若沿用过时的官方版本化文件名，下次正常启动 V0.7.1 会自动纠正并重启。也可直接下载新版 EXE；手动创建的快捷方式可能需要重新指向新文件名。

## V0.7.0：兼容性测试版

- LOC 输出不再统一放进 `text/db`。按活动原 MOD 英文 KEY 的实际内部目录分组，包括 `text/`、`text/db/` 和更深子目录；额外 KEY 跟随所选汉化来源目录。不覆盖原文件的 basename，因此不会整张替换未翻译的原表。
- 设置 → 基础设置 → **按播放集生成独立汉化合集**。默认关闭以兼容现有用户；启用后根据播放集名称与稳定 ID 生成独立文件，并可为当前已扫描播放集设置自定义英文/数字名称。中文名称会净化为安全的英文 slug（纯中文时默认 `playset`）。旧包保留，切换播放集只启用对应生成包；不会修改 Wyccc 的配置或自动启用/停用 PACK。
- 双击无反应时运行便携包中的 `Start_Diagnostics.bat`，打开 `%LOCALAPPDATA%\WH3LM\logs\startup_error.log`（不可写时尝试 `%TEMP%\WH3LM\logs`）。若没有日志可能在 Python 启动前已经失败；请检查 Windows 安全中心保护历史、文件完整性和 WebView2 Runtime，不要关闭安全防护。诊断模式仅检查导入及前端资源，不代表 WebView2 UI 已实测。
- 仍需使用实际 WH3 游戏与用户出现的原 MOD/汉化补丁验证覆盖效果；测试文件为合成 PACK。

## 系统要求

- Windows 10 / Windows 11 **x64**
- **Microsoft Edge WebView2 Runtime**（Windows 11 通常已内置；Windows 10 若缺少请从微软官网安装）
- 已安装《全面战争：战锤 III》
- 使用发布包中的 `WH3LM_V0.7.1_Windows_x64.exe` 时**无需安装 Python**

## 安装与使用

1. 前往本仓库的 **Releases** 页面。
2. 下载 `WH3LM_V0.7.1_Windows_x64.zip`（便携版），并核对 `SHA256SUMS.txt`。
3. 解压到任意目录（**支持中文路径和中文用户名**，但请勿直接在压缩包内运行）。
4. 双击 `WH3LM_V0.7.1_Windows_x64.exe`。
5. 打开「设置」，选择播放集来源（Wyccc / WHMM / 官方），并核对：
   - 对应管理器的配置路径；
   - **游戏目录**（包含 `Warhammer3.exe`）；
   - **创意工坊 / MOD 目录**。
6. 读取播放集，选择要处理的播放集，然后开始扫描 MOD。
7. 在左侧待汉化列表中把需要的 MOD 加入个人合集，并确认每个 MOD 的汉化来源。
8. **退出游戏**，然后生成个人汉化 PACK，默认文件名为 `!!!!!WH3CN_Custom_Mod_Compilation.pack`。旧 `WH3LM_Custom_CN` 系列生成包保留不删除，请人工停用旧包，勿同时启用。
9. 在游戏 MOD 管理器中启用生成的个人汉化 PACK，并把它排在原 MOD 之后。

> ⚠️ 生成报告会列出“可考虑停用”的原汉化补丁。请**人工审核**后再决定是否停用，不要盲目批量禁用。
> 建议先在 DEBUG 模式下生成到临时目录验证一次，确认无误后再写入游戏 DATA。

### 应用内更新（V0.6.3 起）

> 机制细节、与 Wyccc 更新器的对比见 [docs/UPDATER.md](docs/UPDATER.md)。

打开「设置 → 版本更新」可以：

- **检查更新**：优先读取本仓库 `main` 分支上的 `update/update-manifest.json`
  （由 GitHub Actions 在 Release 资产全部上传并校验后才生成），失败时回退到 GitHub Releases API，
  按语义化版本比较，不会降级。
- **渠道**：`stable`（正式版）与 `beta`（预发布）分开记录，默认接收 Beta；关闭后只认正式版。
  当前所有发布都是 Pre-release，因此只会进入 Beta 通道。
- **启动时检查**：每次启动后台检查，有新版时主动弹出窗口；可关闭，「忽略此版本」会跳过指定版本。
- **下载**：只从本仓库 Release 的固定地址下载 `WH3LM_V<版本>_Windows_x64.exe`。
  更新清单的 `sha256`、同一 Release 的 `SHA256SUMS.txt`、GitHub API 的 `digest` 三者必须一致；
  下载后再校验文件大小与 `MZ`/`PE` 文件头，安装前对暂存文件**再次**做 SHA256 校验。
- **安装**：仅在**单文件 EXE** 上可用。确认后程序退出，由临时副本完成替换并重启新版本；
  新 EXE 使用对应版本的文件名，不覆盖已有同名文件；旧 EXE 保留为 `<旧文件名>.exe.<token>.bak`，方便手动回滚。

注意：

- **V0.6.2 没有更新器**，第一次升级到 V0.6.3 必须手动下载（之后才能应用内更新）。
- 源码运行、目录版（`--onedir`）不支持原位替换，请从 Releases 手动升级。
- 更新包**没有数字签名**，SHA256 只能证明“文件与同一 Release 的清单一致”，
  不能抵抗发布账号本身被攻破；请以本仓库 Release 页面为唯一来源。

### 从源码运行（开发者）

```bat
:: 需要 Python 3.11 或 3.12 (64 位)
Install_Web_Dependencies.bat   :: 创建 .venv 并安装依赖（需要网络）
Start_WH3LM.bat                :: 启动桌面版
```

- `Start_Browser_Preview.bat`：只绑定本机的浏览器预览模式，用模拟数据检查界面，不暴露真实文件操作。
- `Start_Legacy_Tkinter.bat`：启动 V0.5.5 的旧 Tkinter 界面（需要旧版依赖），说明见 `README_Legacy_V055.md`。

### 自行构建 EXE

```bat
Build_Windows_EXE.bat            :: 默认单文件 -> dist\WH3LM.exe
Build_Windows_EXE.bat onedir     :: 目录模式 -> dist\WH3LM\（必须整目录分发）
```

脚本会创建 `.buildvenv`、安装 `requirements-build.txt` 中的依赖并用 PyInstaller 构建。
只有**单文件**产物支持应用内自动更新。

### 发布新版本（维护者）

```bat
Publish_GitHub_Release.bat
```

脚本会检查：位于干净 `main`、`origin` 是正式仓库、`web_backend.VERSION` 与 `CHANGELOG.md`
标题一致、Tag 未被占用、本地包含远程 `main`，然后跑完整测试，要求手动输入版本号确认，
最后用 `git push --atomic` 同时推送提交与 `vX.Y.Z` 标签；**不会强推，也不会覆盖已存在的标签**。
推送后由 GitHub Actions 构建并发布 Release。V0.7.0 也支持维护者明确使用 `[publish beta]` 提交标记触发同一预发布流程；普通 main 提交只构建，不发布。

## 已验证 / 待验证

- ✅ 135 项 Python 单元与集成测试、31 项 BBCode 专项检查通过（Python 3.12.10 / Windows x64）。
- ✅ 临时 PACK 的生成与回读验证、跨来源 KEY 合并、共享 KEY、缺失词条导出。
- ✅ V0.7.0 PyInstaller 单文件 EXE 构建成功，`--diagnose` 导入与前端资源检查通过；实际 WebView2 窗口渲染待验证。
- ✅ V0.6.4 更新器发布后已完成真实检测、校验及回滚测试，详见 [历史报告](TEST_REPORT_V064.md)；V0.7.0 的真实应用内升级待发布后验证。

详细结果见 [TEST_REPORT.md](TEST_REPORT.md)。**无法实机验证的项目一律标注为“待实机验证”，不虚构测试结论。**

## 已知限制

- 必须选择三种受支持的播放集来源之一，没有“无播放集全库扫描”模式。
- WHMM 的“始终启用”与额外加载顺序规则不会被重算。
- 官方 MOD 管理器的**未保存当前列表**和旧启动器内部数据库暂不支持。
- 报告窗口目前以结构化文本展示，旧 Tk 版的报告分页表格未完全复刻。
- 非 LOC 资源的审核仅在 DEBUG 模式下开放。
- 应用内更新只支持**单文件 EXE**；更新包无数字签名，`SHA256` 不等于签名验证。
- 未签名的 EXE 可能触发 Windows SmartScreen 提示；请用源码和 `SHA256SUMS.txt` 自行校验，**不建议为了运行而关闭系统安全防护**。

## 常见问题

**Q：生成的 PACK 会不会破坏我的存档？**
A：不会写入存档。但 PACK 会写入游戏 `data` 目录，建议先备份，并先在 DEBUG 模式下生成到临时目录验证。

**Q：为什么某个 MOD 没有可选的汉化来源？**
A：说明本地已有的汉化补丁里没有能匹配到该 MOD 文本 KEY 的条目。请确认汉化补丁已下载到创意工坊目录并重新扫描。

**Q：需要联网吗？**
A：扫描与生成完全在本地进行。联网只发生在两处：渲染创意工坊简介中的网络图片（可关闭），
以及「版本更新」检查/下载（可关闭启动时自动检查）。除此之外不会向任何服务器上传你的数据。

**Q：应用内更新失败 / 新版本打不开怎么办？**
A：旧 EXE 会保留在原目录，文件名为 `<旧文件名>.exe.<token>.bak`。退出程序后将备份改回原来的 EXE 文件名
即可恢复；也可以重新从 Releases 下载完整便携包覆盖。

**Q：能自动帮我停用旧的汉化补丁吗？**
A：不能，也不打算这么做。生成报告只给出建议清单，实际是否停用由你决定。

## 问题反馈

请使用 Issues 中的模板：Bug Report / Feature Request / MOD Compatibility Issue。
提交日志前请**脱敏**：删除 Windows 用户名、绝对路径、Steam 账号信息、播放集内容等个人数据。

## Credits

- [Wyccc Warhammer Mod Manager](https://github.com/scnjwyc/wyccc-warhammer-mod-manager) — 历史版本曾复用 BBCode 与 PACK 索引读取代码；V0.6.4 已替换这两个实现。保留历史版权声明与许可证，播放集兼容和更新设计参考仍保留，详见 [代码来源审查](docs/PROVENANCE_V064.md)。
- [Shazbot WH3 Mod Manager](https://github.com/shazbot/wh3-mod-manager) — 仅参考其 `config.json` 与播放集数据结构（v2.16.14）用于兼容读取，未复制其代码。
- 运行与构建依赖：pywebview、Pillow、zstandard、lz4、PyInstaller 等，许可证见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 许可证

WH3LM 自身代码采用 **MIT License**，版权归 **KCrazyZ** 所有，详见 [LICENSE](LICENSE)。
第三方组件与复用代码遵循其各自的许可证。

---

**免责声明**：本工具按“现状”提供，不附带任何担保。使用本工具生成或替换的 PACK 文件可能影响游戏稳定性，请在测试播放集上先行验证，并自行备份重要文件。
