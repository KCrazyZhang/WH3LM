# V0.5.2 测试报告

环境：Linux/Xvfb + Python/Tkinter，使用临时合成 PACK 文件与模拟 Wyccc 播放集，不接触用户真实游戏数据。

- `python -m unittest discover -q`：77 项全部通过。
- `xvfb-run -a -s '-screen 0 1600x1000x24' python gui_smoke_v052.py`：双向拖拽（Tk 按下/移动/释放事件）、目标高亮与恢复、Esc 取消、无效区域取消、无候选拦截、重复添加保护、手动来源保留、右侧多选及全选拖出、配置持久化、PACK 文件保留、左栏工坊入口、行内 +/−，均通过。
- `xvfb-run -a -s '-screen 0 1600x1000x24' python gui_smoke_v051.py`：此前三栏 UI、封面、简介、前三项来源、设置与 DEBUG 回归通过。
- `xvfb-run -a python gui_smoke_v046.py`：共享/冲突/额外词条报告入口和译文细节通过。
- `python -m compileall -q .`：通过。
- 对比 V0.5.1：engine.py、generator.py、collection.py、cache.py、deployment.py、manual.py、pack_reader.py、resources.py、report_details.py 字节完全一致。新增 dragdrop.py，仅 main.py 与 dark_theme.py 有界面及交互修改。
- Windows EXE 未编译或验证；拖拽实机表现仍须在 Windows 上检查。程序截图使用模拟数据。
