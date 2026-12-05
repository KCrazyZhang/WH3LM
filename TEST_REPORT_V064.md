# WH3LM V0.6.4 测试报告

基准：GitHub main 源码快照 `83200c385db1e1e613317c6523b3bf3f27f19a41`（用户上传）。
环境：Linux 容器，Python、Node.js、Chromium；非 Windows 实机。

| 检查 | 结果 |
|---|---|
| 原正式版 Python 114 项 + 命名/旧包 3 项 + PACK 索引 11 项 | 128/128 通过 |
| BBCode Node 专项 | 31 项检查通过 |
| Chromium 离线浏览器回归 | 通过：详情、滚动、拖拽、手动来源、排序、DEBUG、设置及缩略图 |
| 新 PACK 生成、LOC 回读、旧包字节不变 | 通过 |
| PFH2–6 / MFH 合成索引（40 个布局组合）及异常边界 | 通过 |
| Windows EXE 构建 / WebView2 实机 | 尚未执行 |
| V0.6.3 → V0.6.4 真实应用内下载和安装 | 尚未执行；V0.6.4 未发布 |
| 真实大型 MOD 库 / 实际游戏加载及优先级 | 尚未验证 |

`updater.py`、`test_updater.py`、`update/update-manifest.json`、`publish_release.py`、Windows 构建和启动脚本保留正式基准；CI 仅新增前端专项测试。更新清单仍指向实际发布的 V0.6.3，必须由 Actions 在 V0.6.4 发布成功后更新。

旧生成包不自动删除；请在 MOD 管理器中手动停用旧包。五个感叹号的名称不保证游戏实际加载优先级。

旧版 Windows 测试记录见 `TEST_REPORT_V063.md`。来源审查见 `docs/PROVENANCE_V064.md`。
