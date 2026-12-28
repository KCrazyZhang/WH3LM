# WH3LM V0.7.0 Beta — 兼容性修复测试报告

日期：2026-12-28。基准：V0.6.4 源码；更新提交前已按 GitHub main 的文件 SHA 核对代码，并保留后续历史测试记录和已发布更新清单。测试使用合成 PACK 与隔离的临时配置，未改动真实游戏目录或播放集。

## 修改与测试结论

| 检查 | 实际结果 |
|---|---|
| 原有 Python 回归测试 | 128/128 通过 |
| 新增及扩展 Python 测试 | 7/7 通过（合计 135/135） |
| LOC 路径测试 | 合成 PACK 保留 `text/`、`text/db/`、深层 `text/db/nested/`；共 4 个逻辑 KEY、5 条物理行，跨目录共享译文一致 |
| 输出文件名 & 播放集 | 固定名兼容、相同名称不同 ID 产生不同文件、可自定义名称标签、旧合集字节保持、同名非 WH3LM 文件拒绝覆盖 |
| 后端 API 播放集配置 | 从 Wyccc 模拟数据库扫描、保存配置、生成命名 PACK、验证安装结果通过 |
| 启动异常日志 | 注入 ImportError，`--diagnose` 返回 1，日志包含异常 |
| 前端 JS 语法检查 | 通过（`node --check frontend/app.mjs`） |
| Workshop BBCode 回归 | 31 项通过 |
| Python 源码诊断 | 0 退出码，成功导入后端、pywebview，发现前端页面 |
| PyInstaller Windows x64 单文件 EXE | 构建成功，大小 26,155,751 字节 |
| 打包后实际 EXE `--diagnose` | **退出码 0**，frozen=True，成功导入后端、pywebview，找到前端页面 |

测试环境：Windows，Python 3.12.10，PyInstaller 6.22.3，pywebview 6.2.1。首次运行因测试环境的临时目录原子重命名受限失败，将测试临时目录迁至可写工作区后全部通过。未连接真实游戏或外部管理器配置。

## 仍需验证

- 在 WH3 中对反馈者的 `text/` 和 `text/db/` 实际 MOD 验证游戏最终的 LOC 选择；合成 PACK 回读不能替代引擎实测。
- 实际 Windows WebView2 窗口渲染及反馈者机器的启动故障尚未复现。启动日志现在能捕获 Python 级故障；若 EXE 在 bootloader 或系统拦截阶段就退出，可能仍不会生成日志。诊断模式不尝试渲染 GUI。
- 真实 Wyccc 播放集切换后需要手动启用该播放集的合集并停用其他合集，应用不写入 Wyccc 配置。纯中文名称使用 `playset` + 稳定 ID，可手动指定 ASCII 标签。
- 真实 GitHub Release、应用内下载升级及自动更新清单需在 CI 发布成功后验收；发布前保留旧更新清单。EXE 未签名。

## 用户验收步骤

1. 下载并完整解压便携版；双击 `WH3LM.exe`。如果无反应，运行 `Start_Diagnostics.bat`，将日志末尾发送给开发者。不要关闭系统安全防护。
2. 设置中选择 Wyccc 并读取播放集，先开启 DEBUG 生成到游戏目录之外；使用 RPFM 查看输出 PACK 中是否同时有 `text/` 和 `text/db/` 下的生成 LOC。
3. 针对两个不同播放集启用「按播放集生成独立汉化合集」，分别扫描和生成。检查两个 PACK 仍存在且名字不同。在对应播放集中仅启用它的汉化合集。
4. 关闭游戏后再安装正式生成包；审核停用清单，并在测试存档验证文本覆盖情况。

## 本地复现测试

在完整源码根目录，Python 3.12 64 位安装 `requirements.txt`。然后运行：

```powershell
python -m unittest discover -p 'test_*.py' -v
node --check frontend/app.mjs
node test_workshop_bbcode.mjs
python web_main.py --diagnose
```

使用 `Build_Windows_EXE.bat` 生成单文件 EXE（或 `onedir` 生成目录型版本）。
