# V0.5.1 测试报告

环境：Linux/Xvfb、Python/Tkinter、Pillow；模拟 PACK 文件及 Wyccc 状态，不读取用户游戏文件。

- `python -m unittest discover -q`：77 项核心测试全部通过。
- `xvfb-run -a python gui_smoke_v051.py`：通过设置窗口、三栏联动、封面显示、独立简介、前三位排序（100%、75%、50%，25%通过完整候选窗口查看）、完整候选窗口、客户端跳转、DEBUG 隐藏/显示、自动加入和移除、行内 +/-、配置持久化。
- `xvfb-run -a python gui_smoke_v046.py`：共享/冲突/额外词条报告入口及最终译文、替代译文、受影响原 MOD 显示通过。
- 核心引擎只添加 UTC 创建/更新时间显示字段；原日期排序、匹配函数、生成器、安装器、人工补译模块保持原样。
- 实际 Windows EXE 未构建或验证；真实 Wyccc 数据与游戏测试需要用户在本机运行。封面和简介使用本地缓存；无图片显示占位文字。
