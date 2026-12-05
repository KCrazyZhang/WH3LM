# WH3LM V0.6.2 测试报告

> 本报告只记录**实际执行过**的测试。未执行的项目一律标注为「待实机验证」，不虚构结果。

- 测试日期：2026-12-06
- 测试环境：Windows 11 x64（10.0.26300）、Python 3.12.10 (64-bit)、PyInstaller 6.22.3
- 依赖版本：zstandard 0.25.0、lz4 4.4.5、Pillow 13.0.0、pywebview 6.2.1

## 1. 自动测试

```bat
python -m unittest discover -p "test_*.py" -v
```

| 项目 | 结果 |
| --- | --- |
| 测试数量 | **91** |
| 通过 | **91** |
| 失败 / 错误 / 跳过 | 0 / 0 / 0 |
| 退出码 | 0 |

覆盖范围（对应测试文件）：

- `test_engine.py`、`test_v032.py`、`test_v042.py`、`test_v043.py`、`test_v046.py` — PACK 扫描、LOC 解析、KEY 匹配、共享 KEY、额外词条、部署与备份。
- `test_generator.py`、`test_explicit_collection.py` — 汉化计划、合并、缺失词条导出、人工译文、显式合集（不做隐式自动加入）。
- `test_collection.py`、`test_manual.py`、`test_playset_sources.py` — 合集持久化、人工主来源、Wyccc / WHMM（legacy 与 `games.wh3` 紧凑结构）/ 官方 `.twmods` 读取。
- `test_image_cache.py`、`test_web_backend.py` — 图片缓存与 pywebview 后端桥接（扫描 → 选择来源 → 生成 → 回读、DEBUG 预览失效、无效来源拒绝）。

所有测试均使用**临时目录 + 合成 PACK + 合成播放集**，不读取用户真实游戏数据、播放集或缓存。

### 发布前修复的 3 处问题

自动测试在 Windows 上首次运行时有 13 项失败/错误，另外在 GitHub Actions 的
`windows-latest` 上还暴露出 1 项路径比较问题。均为**路径与文件句柄**层面的可移植性问题，
与汉化匹配规则、生成逻辑、界面和数据格式无关：

1. `test_web_backend.py` — 使用 `with sqlite3.connect(...)` 创建夹具数据库。该写法只提交事务、**不关闭连接**，
   在 Windows 上文件句柄仍被占用，导致 `TemporaryDirectory` 清理时抛出 `WinError 32`，连带 12 项继承测试报错。
   改为显式 `commit()` + `close()`。
2. `test_explicit_collection.py`、`test_v032.py` — `Path.read_text()` / `write_text()` 未指定编码，
   在中文 Windows 上使用 GBK，与产品写入的 UTF-8 不一致，导致乱码与 `UnicodeDecodeError`。改为显式 `encoding='utf-8'`。
3. `report_details.py` — `latest_manifest()` 直接用调用方传入的父目录字符串做 glob，
   而 `generator.export_bundle()` 会对父目录调用 `Path.resolve()`。当临时目录中含 8.3 短名
   （如 CI 上的 `C:\Users\RUNNER~1\...`）时，两者返回的同一目录会变成不同字符串。
   已在 `latest_manifest()` 中统一 `resolve()`，对应测试改为比较 `resolve()` 后的路径。
   **仅影响报告目录的路径显示，不影响生成内容。**

前两项只涉及测试文件；第 3 项属于只读展示层的路径归一化，未改变生成、匹配或数据结构。

## 2. Windows 可执行文件构建

```bat
python -m PyInstaller --noconfirm --clean --windowed --onefile --name WH3LM ^
  --collect-all zstandard --collect-all lz4 --collect-all PIL ^
  --add-data "frontend;frontend" --collect-all webview --collect-all pythonnet --collect-all clr_loader web_main.py
```

| 项目 | 结果 |
| --- | --- |
| 模式 | PyInstaller **单文件**（`--onefile --windowed`，无控制台窗口） |
| 产物 | `dist\WH3LM.exe` |
| 大小 | 25,145,685 字节（约 24.0 MiB） |
| 前端资源 | `frontend/` 通过 `--add-data` 打入，运行时经 `sys._MEIPASS` 加载 |
| 启动 | ✅ 成功。进程保持运行，主窗口标题为 `WH3LM · 汉化MOD管理器 V0.6.2` |

启动截图（由发布版 EXE 实际运行后抓取）：[`docs/screenshots/main-window.png`](docs/screenshots/main-window.png)

从截图可确认：三栏界面、顶部播放集选择与「读取MOD目录 / 开始扫描 / DEBUG / 设置」按钮、
底部状态栏与「生成汉化合集」按钮均正常渲染，说明 WebView2 + 前端资源打包正确。

> 构建脚本 `Build_Windows_EXE.bat` 默认使用单文件模式；加参数 `onedir` 可改为目录模式（此时必须整目录分发）。

## 3. 逐项功能核对

| 功能 | 状态 | 依据 |
| --- | --- | --- |
| 应用启动、三栏界面渲染 | ✅ 已验证 | 本机启动 EXE + 截图 |
| 设置窗口打开 | ⚠️ 待实机验证 | 本次未在 EXE 中逐项点击 |
| 游戏目录 / 工坊目录可配置 | ✅ 逻辑已验证 | `test_web_backend` 保存设置、校验路径 |
| 未设置路径时合理提示 | ✅ 逻辑已验证 | `load()` / `scan()` 拒绝无效配置 |
| 不依赖开发者原有配置 | ✅ 已验证 | 测试在临时 `LOCALAPPDATA` 下运行；配置写在 `%LOCALAPPDATA%\WH3LM` |
| Wyccc 播放集读取 | ✅ 逻辑已验证 | `test_web_backend`、`test_playset_sources` |
| WHMM 播放集读取（legacy + 紧凑） | ✅ 逻辑已验证 | `test_whmm_legacy_and_current`、`test_whmm_compact` |
| 官方 `.twmods` 读取 | ✅ 逻辑已验证 | `test_official_real_format_scan`、`test_official_invalid` |
| PACK 扫描与 KEY 匹配 | ✅ 已验证 | `test_engine`、`test_v0xx` 系列 |
| MOD 搜索与排序 | ✅ 逻辑已验证 | 前端排序 / 匹配度排序（离线 DOM 测试由作者在早期版本执行） |
| 自动 / 手动选择汉化来源 | ✅ 逻辑已验证 | `test_collection`、`test_explicit_collection`、`test_web_backend` |
| 双向拖拽、批量添加/移除 | ⚠️ 待实机验证 | 需要 WebView2 中的人工交互，本次未执行 |
| 个人汉化合集保存 | ✅ 已验证 | `test_collection`、`preferences.json` 往返 |
| 个人汉化 PACK 生成及回读 | ✅ 已验证 | `test_generator`、`test_web_backend` |
| MOD 缩略图 / 大封面 | ✅ 逻辑已验证 | `test_image_cache`（解码、缩放、缓存失效） |
| 工坊简介富文本与图片 | ✅ 逻辑已验证 | `rich_description` / `workshopBbcode.mjs`（离线 DOM 测试） |
| 右键菜单、DEBUG 模式 | ⚠️ 待实机验证 | 需要人工交互 |
| 文件目录与 RPFM 跳转 | ⚠️ 待实机验证 | 依赖本机安装路径 |
| 不修改外部管理器配置 | ✅ 已验证 | 测试断言读取前后文件字节一致 |
| 不删除第三方 MOD / 不禁用用户 MOD | ✅ 已验证 | 生成只写自己的 PACK 与清单 |
| 不向外部服务器上传配置 | ✅ 已验证 | 代码中无上传逻辑，仅 WebView2 加载简介图片 |
| 简介中的不可信 HTML/JS 无法调用本地接口 | ✅ 逻辑已验证 | JS 桥接仅暴露固定方法白名单，简介按受限节点渲染 |

## 4. 未验证 / 待实机验证

以下项目本次**没有**实际运行，发布说明中不得声称已验证：

- 在真实《全面战争：战锤 III》中加载生成的 PACK 并检查汉化显示效果。
- 使用真实 Wyccc / WHMM / 官方播放集（含数千 MOD 的完整工坊库）扫描，及其耗时。
- Windows 文件选择器、RPFM 跳转、系统浏览器打开工坊页面。
- 在 WebView2 中手工完成拖拽、右键菜单、批量操作、设置保存的端到端交互。
- Windows 10 环境（本次仅在 Windows 11 上构建与启动）。
- 杀毒软件 / SmartScreen 对未签名 EXE 的拦截行为。

## 5. 安全与隐私检查

- 仓库中**不含**任何用户绝对路径、Steam 账号、播放集、扫描缓存、图片缓存、生成的 PACK 或游戏文件。
- 本次检查的源码目录（68 个文件）中没有硬编码的 `C:\Users\...`、`F:\WH3LM\...`、API Key 或 Token。
- `.gitignore` 已排除 `__pycache__/`、`.venv/`、`build/`、`dist/`、`.env`、本地配置与缓存、`*.twmods`、生成清单等。
- 崩溃日志仅写入 `%LOCALAPPDATA%\WH3LM\logs\wh3lm_error.log`，不会上传。
