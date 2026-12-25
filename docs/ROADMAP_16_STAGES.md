# 网站全栈开发路线图 16 阶段（P0–P15）对照与交付物

Zhang 2026-12-25 给出的 16 阶段路线图，逐阶段对照 website-template 现状：
交付物、完成状态、证据（文件/接口/测试）、缺口。纯开源免费（MIT）。

状态口径：✅ 已完成（有证据）｜🟡 部分完成（缺口写明）｜⬜ 未做。

| 阶段 | 交付物 | 状态 | 证据 | 缺口/下一步 |
|---|---|---|---|---|
| P0 需求规划 | PRD/定位/用户与范围 | ✅ | README（完整网站模板+开源模板库定位）、templates/README、docs/USER_ROLES 分级需求 | 无独立 PRD 文件，定位散在 README；可抽 `docs/PRD.md` |
| P1 架构设计 | 系统架构/分层/技术选型 | ✅ | server.py HTTP 层 + app/db·domain·render 分层；templates/STACK 五层（前端/后端/数据库/后台/部署） | 无架构图（文字版在 STACK.md） |
| P2 UI/UX | 设计令牌/版式/三端响应式 | ✅ | 三层设计令牌（primitive→semantic→component，/api/tokens）；82 模板差异化设计；桌面/平板/手机三断点+预览切换 | 无 Figma 源稿（代码即设计） |
| P3 数据库 | 表结构/迁移/索引/备份 | ✅ | app/db.py 迁移 v1–v4（版本化+校验和+幂等）、索引、/api/backup、WAL | PostgreSQL 未接（SQLite 单机定位）；恢复演练未自动化 |
| P4 工程基础 | 仓库/规范/脚本/许可 | ✅ | GitHub 仓库、MIT LICENSE、CONTRIBUTING、CHANGELOG、scripts/ 生成与验收脚本 | Actions 工作流需网页手动启用（凭证无 workflow 权限），模板在 docs/github-actions-test-and-pages.yml |
| P5 后端框架 | HTTP 服务/REST API/错误处理 | ✅ | Python 零依赖 ThreadingHTTPServer；REST API 全套；401/403/404/409/429 语义 | 无 OpenAPI 文档；可补 `docs/API.md` |
| P6 认证权限 | 注册/登录/分级 RBAC/审计 | ✅ | docs/USER_ROLES 七级体系；/api/register·login·roles·me；积分升级/投稿审核/停用；CSRF+限速+蜜罐；audit_logs；/roles 演示页；templates/auth-roles | 邮箱验证/找回密码需 SMTP 未内置；cookie Secure 需 HTTPS 部署时加 |
| P7 核心业务 | 内容/页面/模板库业务 | ✅ | 文章 CRUD+状态流转、页面 schema+草稿+乐观锁、82 模板 catalog/搜索筛选/收藏评分投稿、版本快照回滚、依赖图影响分析 | 评论表已建、评论 API/前台未接；fullstack 模板后端为规格说明非逐模板可运行代码 |
| P8 文件与第三方 | 上传/导出/外部集成 | 🟡 | 图片上传（类型+文件头+5MB+SVG 脚本拦截）、ZIP 下载、静态导出、备份包 | 无对象存储/CDN、无第三方登录（OAuth）、无支付（纯免费不需要） |
| P9 前端框架 | 前端工程/组件化 | 🟡 | 零依赖原生 JS + 组件定义/构建（components/、/api/components/<name>/build）、拖拽编辑器 | 无 React/Vue 工程化（零依赖定位的取舍）；无打包器 |
| P10 前端页面 | 首页/列表/详情/模板库/分级页 | ✅ | 前台渲染+缓存 ETag、/list、/post/<id>、templates 索引（搜索/筛选/收藏/对比/深色）、/roles、/login | 中英切换只覆盖界面文案，模板正文中文为主 |
| P11 管理后台 | 设置/内容/用户/审核/审计 | ✅ | /admin 全站设置即时生效、文章管理、令牌、用户分级管理（列表/角色/状态）、投稿审核队列、审计/变更记录、版本回滚、备份、自检 | 无数据看板图表（本地埋点无后端汇总） |
| P12 集成联调 | 前后端联调/静态发布 | ✅ | 集成测试（tests/ HTTP 全链路）、export_static 导出 dist、GitHub Pages 预览、百科导流 Hub | Pages 仅静态，后台/API 需本地或服务器运行（已在 README 明示） |
| P13 安全性能 | 安全加固/性能/无障碍/SEO | 🟡 | PBKDF2、CSRF、限速、蜜罐、越权 403、审计；渲染缓存+ETag；SEO JSON-LD/OG/sitemap/robots；无障碍跳过链接/焦点/aria；验收硬指标（对比度/体积/无外部引用） | Lighthouse/axe 实测未跑；无 HTTPS/HSTS（部署层）；无 CSP 头 |
| P14 测试验收 | 单元/集成/模板验收 | ✅ | `python3 -m unittest discover -s tests -v`；scripts/validate_templates.py + accept_templates.py 逐模板验收 fails=0 | 无浏览器 E2E 自动化进 CI（截图缩略图为脚本实拍）；Actions 未启用 |
| P15 部署维护 | 发布/监控/日志/回滚 | 🟡 | GitHub Pages 发布+逐页 200 验证、/api/health·selfcheck、审计/变更日志、版本快照回滚、备份包 | 无服务器一键部署脚本（Docker/systemd 示例待补）；无告警监控；日志无轮转 |

## 本轮（2026-12-25）补齐项

- P6：三级 RBAC（admin/editor/viewer）→ 七级注册分级（guest/user/member/contributor/editor/admin/super_admin），
  注册 API、积分升级、投稿审核、停用踢 session、后台用户管理、/roles 演示、auth-roles 模板、docs/USER_ROLES。
- P0/P1：本路线图文档逐阶段标注状态与证据。
- P7：收藏/评分/投稿业务 API 落地（此前只有本地埋点演示）。
- P11：后台补用户列表/状态设置/投稿审核队列。
- P14：新增分级权限测试（注册/越权/升级/停用/授予保护）。

## 明确不做（定位取舍）

- 收费/付费会员：纯开源免费，分级只靠荣誉与贡献。
- 重框架迁移：零依赖是本模板卖点，P9 以原生组件化交付。
