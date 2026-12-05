# WH3LM V0.6.1 测试报告

## 根因
V0.6.0 将 IntersectionObserver 绑定到带 hidden 属性的 img（CSS display:none），没有布局面积，列表无法触发图片请求。详情直接调用 thumbnail；原接口持有全局 API 锁执行图片磁盘读取、解码和编码。

## 已验证
- `python -m unittest discover -q`：82 项通过（原有 80 项及 2 项图片专项）。
- 图片专项：真实临时本地 PNG 生成 128/640 尺寸、持久缓存命中、源图片更新后失效、无图片返回空、图片读取阻塞时详情接口仍可执行。
- Chromium smoke（模拟桥接、实际 DOM）：资源区与合集区真实图片元素完成解码、封面显示、双向拖拽、手动来源、排序、设置、DEBUG、1080×680 底栏。
- JS 语法检查通过。engine.py、generator.py 与 V0.6.0 一致。

## 限制
- 未在 Windows / WebView2 / 用户真实 460 个 MOD 环境下测速，也未生成 EXE。
- 无本地封面的 MOD 仍使用占位图；本次不新增 Steam CDN 请求或修改简介网络图片逻辑。
- 旧版测试文档是各历史版本记录。
