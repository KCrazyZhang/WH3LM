# 第三方代码与依赖声明

本文件列出 WH3LM 复用/改编的第三方代码，以及运行和构建时依赖的第三方组件及其许可证。
WH3LM 自身代码采用 MIT License（见 [`LICENSE`](LICENSE)），版权归 KCrazyZ 所有。

---

## 一、复用或改编的源代码

### 1. Wyccc Warhammer Mod Manager

- 项目：<https://github.com/scnjwyc/wyccc-warhammer-mod-manager>
- 参考提交：`580f6fb524760bd280df858fac0bba135f18950d`
- 许可证：**MIT License**，Copyright (c) 2026 Wyccc
- 许可证全文：[`LICENSE-Wyccc.txt`](LICENSE-Wyccc.txt)

**历史复用与当前兼容范围（V0.6.4）**

| WH3LM 文件 | 来源 | 说明 |
| --- | --- | --- |
| `frontend/workshopBbcode.mjs` | 历史版本的 Wyccc BBCode 解析器 | V0.6.4 已替换为新实现 |
| `pack_reader.py` | 历史版本的 Wyccc `backend/pack_reader.py` | 原文件完全一致；V0.6.4 已替换为新实现 |
| `engine.py`（`load_state` 等读取逻辑） | Wyccc 播放集数据结构的**格式** | 仅按格式只读解析 `state.db` / `settings.json`，未复制其实现代码 |
| 工坊元数据缓存字段（`workshop_cache.json`） | Wyccc 缓存**格式** | 只读兼容读取，用于补充 MOD 标题与简介 |

本次审查发现上述两个已知复用文件并替换；并不构成对其余源码来源的法律认证。保留原许可文件及版权声明，详见 [来源审查](docs/PROVENANCE_V064.md)。
WH3LM 在运行时**不会**写入 Wyccc 的任何文件。

### 2. Wyccc 的更新机制（设计参考，未复制代码）

- 参考文件：`backend/update_service.py`、`packaging/update-manifest.json`、`scripts/package_release.ps1`
- WH3LM 的 `updater.py` 参考其「独立更新清单 + stable/beta 渠道 + 多镜像回退」设计，
  重新实现为使用自身暂存目录、就绪握手与备份保留策略的版本（对比见 `docs/UPDATER.md`）。
- 未复制其源代码；对方仍为 MIT License，© Wyccc，全文见 [`LICENSE-Wyccc.txt`](LICENSE-Wyccc.txt)。

### 3. Shazbot WH3 Mod Manager

- 项目：<https://github.com/shazbot/wh3-mod-manager>
- 参考版本：v2.16.14
- 参考内容：`config.json` 的 legacy / `games.wh3` 紧凑结构、预设条目结构、官方 `.twmods` 文件格式。
- **未复制其源代码**，仅依据其公开的数据结构实现兼容读取。若后续引入其代码，将在此处补充许可证声明。

---

## 二、运行时依赖

| 组件 | 版本 | 许可证 | 用途 |
| --- | --- | --- | --- |
| [pywebview](https://pywebview.flowrl.com/) | 6.2.1 | BSD 3-Clause | 桌面窗口与 JS ↔ Python 桥接 |
| [pythonnet](https://pythonnet.github.io/) | 3.2.1 | MIT | pywebview 在 Windows 上访问 WebView2 / .NET |
| [clr_loader](https://github.com/pythonnet/clr-loader) | 0.3.1 | MIT | .NET 运行时加载 |
| [bottle](https://bottlepy.org/) | 0.13.5 | MIT | pywebview 内置的本地 HTTP 服务 |
| [proxy_tools](https://pypi.org/project/proxy-tools/) | 0.1.0 | MIT | pywebview 依赖 |
| [Pillow](https://python-pillow.org/) | 13.0.0 | MIT-CMU (HPND) | MOD 缩略图与封面解码、缩放 |
| [zstandard](https://github.com/indygreg/python-zstandard) | 0.25.0 | BSD 3-Clause | 读取 zstd 压缩的 PACK 数据块 |
| [lz4](https://github.com/python-lz4/python-lz4) | 4.4.5 | BSD 3-Clause | 读取 LZ4 压缩的 PACK 数据块 |
| [typing_extensions](https://pypi.org/project/typing-extensions/) | 4.16.0 | PSF-2.0 | 类型标注兼容层 |

### Microsoft Edge WebView2 Runtime

WH3LM 通过 pywebview 使用系统已安装的 **Microsoft Edge WebView2 Runtime** 渲染界面。
该运行时**不随本仓库或发布包分发**，由用户系统提供（Windows 11 通常已内置），其使用受 Microsoft 的许可条款约束。

## 三、构建期依赖（不随程序分发）

| 组件 | 版本 | 许可证 |
| --- | --- | --- |
| [PyInstaller](https://pyinstaller.org/) | 6.22.3 | GPLv2-or-later **附带特殊例外**，允许用它构建并分发非自由/商业程序 |
| [altgraph](https://pypi.org/project/altgraph/) | 0.17.5 | MIT |
| [pefile](https://pypi.org/project/pefile/) | 2024.8.26 | MIT |
| [packaging](https://pypi.org/project/packaging/) | 26.4 | Apache-2.0 OR BSD-2-Clause |
| [setuptools](https://pypi.org/project/setuptools/) | 84.2.1 | MIT |

---

## 四、未包含的第三方内容

本仓库与发布包**不包含**：

- 《全面战争：战锤 III》的任何游戏原始文件或资源；
- 任何第三方汉化补丁、MOD 文件或创意工坊内容；
- 任何 Steam 账号信息、用户播放集、个人汉化合集或本地扫描/图片缓存；
- 任何用于绕过游戏或平台授权的工具。

WH3LM 只处理用户本机上已经存在的文件，不提供游戏或汉化内容的下载。

---

WH3LM 是独立的社区工具，与 Creative Assembly、SEGA 及 Games Workshop 无官方关联。
Total War、WARHAMMER 及相关名称与商标归其各自所有者所有。
