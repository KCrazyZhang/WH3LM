# V0.5.0 测试记录

- `python -m unittest discover -q`：77 项测试通过（原 V0.4.6 核心规则、缓存、生成、部署、人工补译等）。
- `xvfb-run -a python gui_smoke_v050.py`：三栏同时可见，原 MOD/来源跳转，DEBUG 隐藏与显示，自动加入、移除、行内加减操作，左右详情联动及配置保存通过。扫描结果来自临时合成 PACK；未访问实际游戏。
- `xvfb-run -a python gui_smoke_v046.py`：共享/冲突/额外词条报告及最终译文显示通过。
- Windows EXE 构建脚本已提供，但未在 Windows 实际运行；没有交付预编译 EXE。
