# 升级报告 v3（按 ChatGPT 审查 12 阶段路线）
日期 2026-12-25。零第三方依赖保留（Python 标准库 + SQLite）。当时测试 13/13 通过
（`python3 -m unittest discover -s tests -v`）。

> 更新注（2026-12-25 Batch2 文档同步）：本报告为 v3 升级当时快照，下表 13 项与
> 「备份恢复手动/无 CI/三角色 RBAC」等口径已被后续轮次 supersede——现行测试
> 25 项（Batch2 后口径，以 tests/test_template.py 实际方法数为准）；
> RBAC 已扩为七级注册分级；评论 API、账号自助导出/删除已落地；Batch1 已落地
> 默认 admin 强制改密、备份恢复脚本+迁移前自动备份、Docker/compose、CI 已启用
> 并跑绿、每模板 delivery 交付标注、ZIP SHA256 校验清单。现行口径见
> docs/ROADMAP_16_STAGES.md、docs/SPEC_15.md、docs/API.md。性能基线（本机 20 次均值）：
`/` 11.1ms、`/api/settings` 1.7ms、`/api/impact` 1.9ms、`/api/selfcheck` 2.2ms。

| 阶段 | 内容 | 完成度 | 证据/说明 |
|---|---|---|---|
|0 基线|升级前备份+回归|✅|backups/pre-upgrade-*.tar.gz、server-v2.py.bak；旧功能保留（设置/拖拽/上传/版本/导出）|
|1 模块边界|分层 app.db/domain/render + server HTTP 层|✅|业务不再全挤 server.py（221→分层）；⚠️ 未做架构检查脚本|
|2 数据库|迁移管理器+checksum+幂等、四版本分离、乐观锁|✅|schema_migrations v1-3；pages schema/document_version、settings version、posts version；冲突 409 实测|
|3 组件引擎|稳定ID、定义/实例分离、属性Schema校验、插槽、错误隔离|🟡|COMPONENT_DEFS+validate_page（嵌套约束/重复ID/类型范围）；单组件异常不崩页；⚠️ 插槽仅 children 一种，属性迁移未做|
|4 编辑器|Command撤销重做、图层树、嵌套约束、自动保存草稿、多设备预览|🟡|Ctrl+Z/Y 快照栈、图层树、草稿 /draft、375/768/1280 预览；⚠️ 快照式撤销非命令对象，拖拽仍 HTML5 原生|
|5 配置与内容|配置分层继承、内容生命周期+定时发布|✅|system<website<page 深合并 /api/config/resolved；posts draft/published/archived+publish_at 过滤；⚠️ 无审核流/定时任务器（靠查询时过滤）|
|6 依赖图与事件|多类型边、循环检测、outbox、删除引用检查|✅|token/config/component/content/media 边；DFS 环检；outbox_events+dispatch；删 token/媒体有引用 409|
|7 缓存增量|渲染指纹、ETag、缓存表|🟡|输入版本指纹 render_cache，X-Cache HIT/MISS，304；⚠️ 全页级，未做到区块级增量|
|8 组件独立构建|manifest+哈希+原子替换|🟡|components/button,hero；bundle.json os.replace 原子；⚠️ 标准库受限构建（打包校验，非 JS/CSS 编译优化），构建产物未接入前台渲染管线|
|9 静态发布|Release Manifest、原子发布、sitemap/robots/404|✅|releases/<时间戳>/+current 链接、dist 原子替换、manifest 锁输入版本与文件哈希|
|10 安全|CSRF、登录限流、RBAC、审计、备份|🟡|双提交 CSRF（写操作 403 实测）、5分钟10次限流、admin/editor/viewer 角色权限（现七级，见更新注）、audit_logs、backup zip；⚠️ 无 HTTPS（需反代）、当时备份恢复无一键接口（现已有 backup/restore 脚本，见更新注）、SVG 仅拒 script|
|11 测试|unittest 分层、自检、性能基线|🟡|当时 13 测试（domain 单测+HTTP 集成，现 25 项见更新注）；/api/selfcheck；基线见上；⚠️ 当时无故障注入/持续回归 CI（CI 现已启用，见更新注）|

## 四类变更分离
A 配置（设置/令牌/配置层）→ 即时生效不编译；B 页面渲染（页面 JSON/文章）→ 只影响相关页；
C 组件构建（manifest/模板）→ bundle 哈希，不自动发布；D 静态导出 → 锁定版本生成 release。
全部记入 change_records + outbox 事件，/api/changes 可查，测试断言 A/B/C/D 齐全。

## 精细化管理
- 属性级：prop_diff 属性路径差异（如 theme.primary、blocks[0].props.title），保存返回 changedPaths，审计记差异。
- 令牌级：三层 primitive→semantic→component（button.bg→color.brand.primary→color.blue.600），
  页面 props 可写 `token:color.brand.primary`，改令牌走影响分析，成环拒绝回滚。
- 权限级：RBAC 三角色 + 权限点（config.update/page.update/token.update/media.upload/release.publish/content.*），
  viewer 写操作 403 实测；⚠️ 未到属性级权限/资源范围授权。

## 已知风险
默认密码 admin123 上线必改；单机 SQLite 不适合高并发；http.server 非生产级服务器；
组件构建产物未接渲染；备份恢复当时手动（现已有脚本+CI 演练，见更新注）；无多站点/多语言/搜索。
