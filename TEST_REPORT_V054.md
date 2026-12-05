# V0.5.4 测试报告

环境：Linux/Xvfb、Tkinter；模拟播放集及合成 PACK、模拟简介图片下载。

- `python -m unittest discover -q`：77/77 通过。
- `python -m py_compile *.py`：通过。
- `xvfb-run -a -s '-screen 0 1920x1080x24' python gui_smoke_v054.py`：通过。
- 在设置页面开启 DEBUG，顶部复选框同步；八个按钮同属一个 footer，垂直中心对齐；关闭后只隐藏四个 DEBUG 按钮。1160×690 最小窗口中全部八个按钮的宽度不小于各自请求宽度。实验性选项位于 DEBUG 设置页面。
- 点击汉化候选来源，原位更新相同详情控件，控件集合不变；名称、工坊ID、作者、简介和 Steam 跳转目标随选择切换；原 MOD 的候选列表保留，合集配置不变。实际鼠标再次点击相同原 MOD 后恢复原详情。原 V0.5.3 的排序、右键菜单、富文本、拖拽及持久化测试继续通过。
- 未在 Windows 实机或真实 Steam 网络环境测试；未编译 EXE。
- V0.5.3 已有 Python 文件仅 main.py、dark_theme.py 改动；新增 gui_smoke_v054.py。所有核心引擎模块逐字节一致。
