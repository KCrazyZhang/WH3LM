# V0.6.2 测试报告

- 91 项 Python unittest 通过（V0.6.1 的 82 项、6 项新增专项、3 项继承回归）。
- 测试使用临时文件模拟 WHMM 旧版和紧凑版配置以及官方实际格式的 .twmods，并实际扫描临时 PACK；官方来源通过选择来源、生成 PACK 流程。
- 原配置只读验证、重名缺失提示、播放集切换失效、旧版排序与新版数组顺序测试通过。
- 核心 engine.py、generator.py、collection.py、cache.py 和 image_cache.py 未修改。
- 参考 Shazbot WH3-Mod-Manager v2.16.14 src/appConfigFunctions.ts 与 modSortingHelpers.ts、master config/migrateAppConfig.ts 和 presetEntries.ts；官方格式参考已上传 Wyccc MIT 源码 backend/mod_profiles.py 与其测试 fixture。
- 没有用户真实 config.json 或 .twmods 文件，尚未在 Windows 实机验证。WHMM 额外规则未重算；官方未保存当前列表、旧版启动器数据库暂不支持。

- Chromium 离线交互测试：三种播放集来源设置切换及原有拖拽、排序、详情和 DEBUG 功能通过。
