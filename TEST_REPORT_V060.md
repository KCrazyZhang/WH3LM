# WH3LM V0.6.0 验证记录

- `python -m unittest discover -q`：80 项通过。新增真实临时 SQLite 播放集及 PACK 的扫描、手动来源保存、重复自动添加保护、生成及回读、DEBUG 预览失效、无效来源拒绝测试。
- Chromium 离线 DOM smoke：详情原位切换、四个来源保留、双向拖拽、手动来源、排序、DEBUG、设置，以及 1080×680 底部生成按钮可见。浏览器以离线 fixture 注入实际前端代码并使用模拟 API，未测试真实桌面 JS bridge。
- 核心文件与 V0.5.5 比对一致：engine.py、generator.py、deployment.py、collection.py、cache.py、pack_reader.py、manual.py、resources.py、report_details.py。
- JS 语法校验通过。未测试真实 Steam CDN、Windows WebView2、系统对话框、RPFM、EXE 构建、游戏实机。
- 运行浏览器 smoke 需另行安装 playwright 和 Chromium，示例：`set CHROMIUM_PATH=C:\path\chrome.exe` 后 `py -3 browser_smoke.py`。
