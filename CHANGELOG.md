# 更新日志

本项目遵循“每版一个 Git Tag、每版一个 GitHub Release”的发布方式，历史版本与源码不会被覆盖。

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
