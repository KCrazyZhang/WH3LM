# V0.6.4 合并及发布说明

本源码基于用户上传的 GitHub main 快照 `83200c385db1e1e613317c6523b3bf3f27f19a41`，不是此前 LOCAL_TEST 源码。

1. 在正式本地 Git 仓库中执行 `git fetch origin --tags`，确认 main 已同步并工作区干净。若远端已有后续提交，按差异合并，勿覆盖。
2. 将随附的 Git 补丁应用到此基准：`git apply --check WH3LM_V0.6.4.patch`，成功后 `git apply WH3LM_V0.6.4.patch`。或使用完整源码包逐项合并。
3. 执行 `python -m unittest discover -p "test_*.py"`、`node test_workshop_bbcode.mjs`，在 Windows 进行实际 EXE 构建、真实 MOD 扫描及新 PACK 回读验证。保留旧生成包，不同时启用。
4. 复核 `git diff`，提交新版本。执行 `Publish_GitHub_Release.bat`（已保留现有脚本），输入 `v0.6.4` 确认，触发 GitHub Actions。CI 成功后将自动发布 Release 和更新清单。
5. 用正式 V0.6.3 单文件 EXE 测试应用内检测、下载、安装、重启及配置保存。不要覆盖历史 Tag/Release；如已有 v0.6.4 发布，则先协调版本号。

本地未实际上传或发布，未编译 Windows EXE。
