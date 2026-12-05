# V0.5.3 测试报告

环境：Linux/Xvfb、Tkinter，临时合成 PACK 和模拟播放集，图片下载函数由本地测试图片替代。

- `python -m unittest discover -q`：77/77 通过。
- `xvfb-run -a -s '-screen 0 1920x1080x24' python gui_smoke_v053.py`：通过。覆盖设置分页、DEBUG 工具显隐、来源详情联动与原 MOD 恢复、标题/粗体/链接和嵌入图片、两栏排序菜单和 ID 保留、两栏右键菜单、拖拽浮动卡片、目标高亮、双向拖拽、Esc 取消、无效区域、无候选、重复加入、手动来源保护、多选批量移除、持久化和行内按钮。
- 图片为模拟下载，未验证真实工坊 CDN 或第三方图床；右键菜单检查未启动外部 RPFM、Steam 或资源管理器。Windows EXE 未编译或实机验证。
- V0.5.2 核心模块字节校验见下方。
- engine.py: unchanged
- generator.py: unchanged
- collection.py: unchanged
- cache.py: unchanged
- deployment.py: unchanged
- manual.py: unchanged
- pack_reader.py: unchanged
- resources.py: unchanged
- report_details.py: unchanged
- steam_links.py: unchanged
