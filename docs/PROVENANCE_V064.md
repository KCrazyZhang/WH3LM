# V0.6.4 代码来源审查

基准：用户上传的 GitHub main ZIP，ZIP comment 为 `83200c385db1e1e613317c6523b3bf3f27f19a41`。
对照：用户此前上传的 Wyccc 源码 ZIP。

- 对全部文件做 SHA256 完全一致性检查，发现 `pack_reader.py` 与 Wyccc `backend/pack_reader.py` 完全相同，另有应保留的 `LICENSE-Wyccc.txt`。原 `engine.py` 文件头也注明了 PACK reader 改编来源。
- `frontend/workshopBbcode.mjs` 原本明确标注改编自 Wyccc。V0.6.4 以标签白名单、受限树渲染及 URL 校验替换实现，参考 Steam 文本格式帮助：https://steamcommunity.com/comment/ForumTopic/formattinghelp 。
- PACK 索引读取器改用独立的文件头读取、索引边界校验、BytesIO 记录迭代；保留接口及历史 PFH2–6/MFH 支持。参考公开格式文档：https://github.com/TotalWar-Modding/docs/blob/master/pack%20file%20format.md 及 https://docs.rs/rpfm_lib/latest/rpfm_lib/files/pack/index.html 。PFH2–6 的旧有行为用合成样例覆盖，未验证所有实际旧游戏 PACK。
- 对同名或具有匹配文件头的源码进行了辅助行相似度筛查；并非完整逐行版权取证，也不是隔离式 clean-room 开发。
- 播放集数据格式兼容及更新机制设计参考保留；本次不重写正式更新器，不改原核心匹配、译文合并逻辑。
- 仍保留 Wyccc 许可证与历史声明（包含打包流程原有许可文件），不宣称已完成法律意义上的完全独立性审查。历史 Release 不修改。
