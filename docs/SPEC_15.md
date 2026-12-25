# 完整网站开发规范 15 方面对照

Zhang 2026-12-25 给出的 15 方面规范，逐项对照 website-template：规范要点、完成状态、证据、缺口。
状态：✅ 已完成｜🟡 部分完成｜⬜ 未做。纯开源免费（MIT）。

| # | 方面 | 规范要点 | 状态 | 证据 | 缺口 |
|---|---|---|---|---|---|
| 1 | 前端 | 语义化、三端响应式、组件化、状态反馈、无障碍 | ✅ | 82 模板三断点（>1024/641–1024/≤640）+预览切换；跳过链接/焦点态/aria；拖拽编辑器组件化 | 无前端框架工程化（零依赖取舍）；中英只覆盖界面文案 |
| 2 | 后端 | 分层、REST、错误语义、幂等/并发控制 | ✅ | server.py + app/db·domain·render；401/403/404/409/429；乐观锁 version；草稿/发布/回滚 | 无 OpenAPI 机器可读规格（有 docs/API.md 人读版） |
| 3 | 数据库 | 版本化迁移、索引、备份恢复、最小权限 | ✅ | 迁移 v1–v4 校验和幂等；索引；/api/backup；WAL+外键 | PostgreSQL 未接；恢复演练未自动化 |
| 4 | API | 资源命名、鉴权、限速、文档、版本 | 🟡 | REST 全套（docs/API.md）；登录+CSRF+分级权限；注册/登录限速 | 无 /api/v1 版本前缀；无限流配额头；无 OpenAPI |
| 5 | 安全 | 密码哈希、session、CSRF、越权、防滥用、安全头、审计 | ✅ | PBKDF2 20 万次；HttpOnly SameSite session；CSRF 双提交；七级 RBAC 越权 403；蜜罐+限速；CSP/nosniff/X-Frame/Referrer/Permissions-Policy 响应头；audit_logs | HTTPS/HSTS 在部署层；cookie Secure 需 HTTPS 时加；邮箱验证/找回需 SMTP |
| 6 | SEO | title/description/OG/JSON-LD/sitemap/robots/语义结构 | ✅ | 每模板 SEO 全套+FAQPage/BreadcrumbList；/sitemap.xml、/robots.txt；类目 Hub 页 | 模板独立 SEO 落地页未全量生成（Hub 已有） |
| 7 | 性能 | 体积预算、无外部请求、缓存、懒加载 | 🟡 | 单文件 ≤120KB 硬指标；无外部引用；渲染缓存+ETag 304；缩略图 lazy | Lighthouse 实测未跑；图片无 WebP 自动转换 |
| 8 | 管理后台 | 内容/用户/审核/审计/设置/回滚 | ✅ | /admin 设置即时生效、文章、令牌、用户分级管理、投稿审核、审计/变更、版本回滚、备份、自检；editor+ 门控 | 无数据看板图表；埋点本地无汇总 |
| 9 | 测试 | 单元/集成/验收流水线/回归 | ✅ | unittest 14 项（领域+HTTP+分级）；validate/accept 逐模板硬指标 fails=0 | Actions CI 待网页启用；无浏览器 E2E 进 CI |
| 10 | 部署 | 一键启动、静态发布、健康检查、回滚 | 🟡 | `python3 server.py` 零依赖；GitHub Pages 静态预览逐页 200；/api/health·selfcheck；快照回滚 | 无 Docker/systemd 一键部署示例；无告警 |
| 11 | 代码质量 | 规范、注释、密钥扫描、许可、变更日志 | ✅ | MIT LICENSE；CONTRIBUTING；CHANGELOG；推送前密钥扫描；模块分层注释 | 无 lint/format 自动门禁（CI 未启用） |
| 12 | 隐私合规 | 最小化、Cookie 说明、用户权利、无追踪 | ✅ | /privacy 隐私页；仅 session+csrf 必要 Cookie；埋点 localStorage 不上传；模板无外部引用 | 账号自助删除 API 未做（管理员删除）；无数据导出 API |
| 13 | 多语言 | i18n 切换、文案分离、RTL 预留 | 🟡 | 模板中英切换（界面文案）；langBtn+data-i18n 验收项 | 模板正文中文为主；无 RTL；后台未 i18n |
| 14 | 可扩展 | 组件/令牌/配置分层、插件点、分类可扩 | ✅ | 组件定义+构建、设计令牌三层、配置三层继承、依赖图影响分析、多级分类树、迁移机制 | 无正式插件 API；fullstack 模板后端为规格 |
| 15 | 文档 | README/PRD/API/规范/路线图/变更 | ✅ | README、docs/PRD.md、docs/API.md、docs/USER_ROLES.md、docs/ROADMAP_16_STAGES.md、本文件、templates/STACK·TAXONOMY、CHANGELOG | 无英文版文档全套 |

## 本轮补齐（2026-12-25）

- 安全：全站安全响应头（CSP/nosniff/X-Frame-Options/Referrer-Policy/Permissions-Policy）+ 测试。
- 隐私：`/privacy` 隐私说明页。
- 文档：本规范对照 + docs/API.md + docs/PRD.md（补 P0/P5 缺口）。
