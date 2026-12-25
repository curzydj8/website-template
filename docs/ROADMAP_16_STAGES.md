# 网站全栈开发路线图 16 阶段（P0–P15）对照与交付物

Zhang 2026-12-25 给出的 16 阶段路线图，逐阶段对照 website-template 现状：
交付物、完成状态、证据（文件/接口/测试）、缺口。纯开源免费（MIT）。

状态口径：✅ 已完成（有证据）｜🟡 部分完成（缺口写明）｜⬜ 未做。

| 阶段 | 交付物 | 状态 | 证据 | 缺口/下一步 |
|---|---|---|---|---|
| P0 需求规划 | PRD/定位/用户与范围 | ✅ | docs/PRD.md 独立 PRD（定位/用户/范围/非目标/成功标准）、README、templates/README、docs/USER_ROLES 分级需求 | — |
| P1 架构设计 | 系统架构/分层/技术选型 | ✅ | server.py HTTP 层 + app/db·domain·render 分层；templates/STACK 五层（前端/后端/数据库/后台/部署） | 无架构图（文字版在 STACK.md） |
| P2 UI/UX | 设计令牌/版式/三端响应式 | ✅ | 三层设计令牌（primitive→semantic→component，/api/tokens）；82 模板差异化设计；桌面/平板/手机三断点+预览切换 | 无 Figma 源稿（代码即设计） |
| P3 数据库 | 表结构/迁移/索引/备份 | ✅ | app/db.py 迁移 v1–v5（版本化+校验和+幂等，v5 强制改密）、索引、WAL；scripts/backup_db.py 在线备份+sha256、scripts/restore_db.py 校验恢复、迁移前自动备份（失败中止迁移）；CI 含备份恢复演练 | PostgreSQL 未接（SQLite 单机定位）；无定时/异地备份 |
| P4 工程基础 | 仓库/规范/脚本/许可 | ✅ | GitHub 仓库、MIT LICENSE、CONTRIBUTING、CHANGELOG、scripts/ 生成与验收脚本；CI 已启用（.github/workflows/test-and-pages.yml 并跑绿） | 无 lint/format/密钥扫描门禁 |
| P5 后端框架 | HTTP 服务/REST API/错误处理 | ✅ | Python 零依赖 ThreadingHTTPServer；REST API 全套（docs/API.md 按 server.py 路由收录，含 comments/me/export/me/delete）；401/403/404/409/429 语义 | 无 /api/v1 版本前缀；OpenAPI 3.1 已补(Batch3: /api/openapi.json+/api/docs+docs/openapi.json, CI 校验同步) |
| P6 认证权限 | 注册/登录/分级 RBAC/审计 | ✅ | docs/USER_ROLES 七级体系；/api/register·login·roles·me；积分升级/投稿审核/停用；默认 admin 首次强制改密（迁移 v5，未改密 403 must_change_password）；CSRF+限速+蜜罐；audit_logs；/roles 演示页；templates/auth-roles | 找回密码已实现(Batch3: 一次性令牌+SMTP 可选模块, 未配 SMTP 时开发模式终端可见); 邮箱验证已实现(Batch4: 注册发一次性令牌24h+重发防枚举+SMTP可选); cookie Secure 需 HTTPS 部署时加 |
| P7 核心业务 | 内容/页面/模板库业务 | ✅ | 文章 CRUD+状态流转、页面 schema+草稿+乐观锁、82 模板 catalog/搜索筛选/收藏评分投稿、评论 API（GET/POST /api/comments、editor+ 审核隐藏，有测试）、账号自助导出/删除（/api/me/export、/api/me/delete）、版本快照回滚、依赖图影响分析；每模板 delivery 交付标注如实标明后端/表单为规格或本地演示 | 评论前台 UI 未接（API 已接）；fullstack 模板后端为规格说明非逐模板可运行代码（delivery.backendStatus=spec-only 明示）; Batch3 另给 3 套可运行全栈样板 samples/(企业官网/内容社区/作品资源库) |
| P8 文件与第三方 | 上传/导出/外部集成 | 🟡 | 图片上传（类型+文件头+5MB+SVG 脚本拦截）、ZIP 免费直链下载 + SHA256SUMS 校验清单（catalog 含 downloadSha256，accept 逐包核对）、静态导出、备份包 | 无对象存储/CDN、无第三方登录（OAuth）、无支付（纯免费不需要） |
| P9 前端框架 | 前端工程/组件化 | 🟡 | 零依赖原生 JS + 组件定义/构建（components/、/api/components/<name>/build）、拖拽编辑器 | 无 React/Vue 工程化（零依赖定位的取舍）；无打包器 |
| P10 前端页面 | 首页/列表/详情/模板库/分级页 | ✅ | 前台渲染+缓存 ETag、/list、/post/<id>、templates 索引（搜索/筛选/收藏/对比/深色）、/roles、/login | 中英切换只覆盖界面文案，模板正文中文为主 |
| P11 管理后台 | 设置/内容/用户/审核/审计 | ✅ | /admin 全站设置即时生效、文章管理、令牌、用户分级管理（列表/角色/状态）、投稿审核队列、审计/变更记录、版本回滚、备份、自检 | 无数据看板图表（本地埋点无后端汇总） |
| P12 集成联调 | 前后端联调/静态发布 | ✅ | 集成测试（tests/ HTTP 全链路）、export_static 导出 dist、GitHub Pages 预览、百科导流 Hub | Pages 仅静态，后台/API 需本地或服务器运行（已在 README 明示） |
| P13 安全性能 | 安全加固/性能/无障碍/SEO | 🟡 | PBKDF2、CSRF、限速、蜜罐、越权 403、默认 admin 强制改密、审计；渲染缓存+ETag；SEO JSON-LD/OG/sitemap/robots；无障碍跳过链接/焦点/aria；验收硬指标（对比度/体积/无外部引用） | Lighthouse/axe 实测未跑；无 HTTPS/HSTS（部署层）；CSP 等安全响应头已全站下发（server.py send_response） |
| P14 测试验收 | 单元/集成/模板验收 | ✅ | `python3 -m unittest discover -s tests -v` 25 项（2026-12-25 Batch2 后口径）；scripts/validate_templates.py + accept_templates.py 逐模板验收 fails=0；CI 已启用并跑绿（unittest+备份恢复演练+Docker 健康检查/强制改密断言+validate/accept） | 无浏览器 E2E/Lighthouse 进 CI（ZIP 独立打开实测为脚本验收，见 templates/ZIP_ACCEPTANCE.md） |
| P15 部署维护 | 发布/监控/日志/回滚 | 🟡 | GitHub Pages 发布+逐页 200 验证、Dockerfile+docker-compose.yml（非 root、只读根、数据卷、健康检查，CI 已验 build+启动）、/api/health·selfcheck、审计/变更日志、版本快照回滚、备份恢复脚本+迁移前自动备份 | 无 systemd 示例、无告警监控；日志无轮转 |

## 本轮（2026-12-25）补齐项

- P6：三级 RBAC（admin/editor/viewer）→ 七级注册分级（guest/user/member/contributor/editor/admin/super_admin），
  注册 API、积分升级、投稿审核、停用踢 session、后台用户管理、/roles 演示、auth-roles 模板、docs/USER_ROLES。
- P0/P1：本路线图文档逐阶段标注状态与证据。
- P7：收藏/评分/投稿业务 API 落地（此前只有本地埋点演示）。
- P11：后台补用户列表/状态设置/投稿审核队列。
- P14：新增分级权限测试（注册/越权/升级/停用/授予保护）。
- Batch1（2026-12-25）：默认 admin 强制改密（迁移 v5）、备份恢复脚本+迁移前自动备份、
  Docker/compose、CI 已启用并跑绿、每模板 delivery 交付标注、ZIP SHA256 校验清单；
  测试 16 → 19 项。评论 API 与账号自助导出/删除在此前已落地，本轮文档同步补记。
- 下载权限明示：ZIP 免费直链下载，矩阵 template.download/template.beta 为规格标注、
  非服务端门控（纯开源免费定位，见 docs/API.md 与 docs/USER_ROLES.md）。

## 明确不做（定位取舍）

- 收费/付费会员：纯开源免费，分级只靠荣誉与贡献。
- 重框架迁移：零依赖是本模板卖点，P9 以原生组件化交付。
