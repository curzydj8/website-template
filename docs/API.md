# API 文档

零依赖 Python 服务（`python3 server.py`，默认 http://127.0.0.1:8899）。
写操作需登录 session cookie + CSRF（先 `GET /api/csrf` 取 token，请求头带 `X-CSRF-Token`；
注册/登录/依赖环检除外）。
权限为七级分级，见 [USER_ROLES.md](USER_ROLES.md)；越权返回 403 并带 `need` 权限名。
本文以 `server.py` 路由为准（2026-12-25 Batch2 文档同步核对）。

## 下载权限（明示）

纯开源免费：82 个模板 ZIP 在 `templates/downloads/` 为**免费直链下载**，
游客无需登录即可下载。权限矩阵中的 `template.download`（user+）与
`template.beta`（member+）只是七级分级的规格标注，**不是服务端门控**，
不拦截直链；服务端实际门控的是收藏/评分/投稿/评论等站内互动接口。

## 公开

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 + 迁移版本 |
| GET | `/api/selfcheck` | 数据库/页面/令牌/环检自检 |
| GET | `/api/settings`、`/api/config/resolved`、`/api/tokens`、`/api/components` | 站点设置/解析配置/设计令牌/组件定义 |
| GET | `/api/me` | 当前身份/等级/积分/权限/`mustChangePassword`（未登录 guest） |
| GET | `/api/roles` | 七级矩阵/积分/升级规则 |
| GET | `/api/pages/<slug>`、`/api/posts`、`/api/posts/<id>` | 页面 schema/已发布文章（`posts?all=1` 需登录，见全部状态） |
| GET | `/api/comments?slug=<slug>` | 该 slug 下 visible 评论（最新 100 条）；缺 slug 返回 400 |
| GET | `/api/impact?node=`、`/api/deps` | 依赖影响分析/依赖图 |
| GET | `/api/cache` | 渲染缓存指纹列表 |
| POST | `/api/deps/check` | 提交边列表做环检（公开，无状态） |
| POST | `/api/register` | 注册为 user（限速 5 次/小时/IP + 蜜罐 + 强密码），自动登录 |
| POST | `/api/login` | 登录（限速、停用 403）；响应含 `mustChangePassword`，为 true 时须先改密 |
| GET | `/change-password` | 强制改密页（登录后；未改密访问 `/admin`、`/editor` 自动跳这里） |
| GET | `/`、`/list`、`/post/<id>`、`/login`、`/roles`、`/privacy`、`/sitemap.xml`、`/robots.txt` | 前台页面 |

## 登录后（按权限）

| 方法 | 路径 | 权限与说明 |
|---|---|---|
| GET | `/api/csrf` | 登录后取 CSRF token（Set-Cookie 双提交） |
| POST | `/api/logout`、`/api/password` | 登录；改密需 ≥8 位含字母数字且非默认密码。**强制改密期间**（默认 admin 未改密/临时密码账号）除这两项与 `/api/me`、`/api/csrf` 外全部接口 403 `must_change_password` |
| GET | `/api/me/export` | 登录；导出本人资料/收藏/评分/评论/投稿 JSON（附件下载，不含密码哈希） |
| POST | `/api/me/delete` | 登录 + 密码确认；自助删除账号及收藏/评分/评论/投稿/session；最后一个 super_admin 不能自助删除 |
| POST | `/api/favorites` | `template.favorite`（user+）；收藏切换，加分升级 |
| POST | `/api/ratings` | `template.rating`（user+）；score 1–5，首次评分加分 |
| POST | `/api/comments` | `comment.create`（user+）；slug 必填、1–1000 字、蜜罐、20 条/小时限速 |
| POST | `/api/comments/<id>/moderate` | `comment.moderate`（editor+）；status 设 visible/hidden |
| POST/GET | `/api/submissions` | `submission.create`（member+）；审核者（`submission.review`）看全部，否则只看自己的 |
| POST | `/api/submissions/<id>/review` | `submission.review`（editor+）；通过给作者加分并升 contributor |
| GET | `/api/pages/<slug>/draft` | `content.read` |
| PUT | `/api/pages/<slug>/draft`、`/api/pages/<slug>` | `page.update`（schema 校验 400、乐观锁 409） |
| PUT | `/api/settings`、`/api/config/<scope>` | `config.update`（乐观锁 409） |
| PUT | `/api/tokens/<name>` | `token.update`（成环回滚 400） |
| POST | `/api/posts`；PUT/DELETE `/api/posts/<id>`；POST `/api/posts/<id>/transition` | `content.update`（状态 draft/published/archived） |
| POST | `/api/upload` | `media.upload`（图片扩展名+文件头校验、5MB、SVG 拒脚本） |
| POST | `/api/components/<name>/build` | `page.update`；组件独立构建，返回版本与哈希 |
| POST | `/api/publish`、`/api/export`、`/api/backup` | `release.publish`（发布快照/静态导出/备份 ZIP） |
| POST | `/api/versions/<id>/rollback`、`/api/events/dispatch` | `content.update`（快照回滚/派发 outbox 事件） |
| GET | `/api/events`、`/api/audit`、`/api/changes`、`/api/versions` | 要求 `audit.read`（editor+，Batch2 已修复并有测试） |
| GET/POST | `/api/users` | `user.manage`（admin+；授 admin/super_admin 需 super_admin；不能改自己角色；不能降级最后一个 super_admin；建号可带 `mustChangePassword: true`） |
| POST | `/api/users/<name>/status` | `user.manage`；active/suspended/banned，非 active 踢 session；不能停用自己；非 super_admin 不能操作 super_admin |
| DELETE | `/api/versions/<id>`、`/api/tokens/<name>`、`/api/uploads/<name>` | `content.update`；令牌/媒体仍被引用时 409 |
| POST | `/api/password/forgot` | 找回密码：防枚举恒返回 ok；账号邮箱匹配才发一次性重置链接（30 分钟，令牌只存哈希）；5 次/小时/IP 限速；SMTP 可选（见下） |
| POST | `/api/password/reset` | 凭令牌设新密码（强密码规则）；成功后旧会话全失效，令牌不可复用 |
| GET | `/api/openapi.json`、`/api/docs` | OpenAPI 3.1 机器规格 / 无外部依赖的接口列表页（Batch3） |
| GET | `/api/mail/status` | `audit.read`（editor+）；SMTP 是否配置与模式，不含账号密码 |
| GET | `/admin`、`/editor` | editor 及以上（低等级 403；未登录跳 `/login`；强制改密跳 `/change-password`） |

错误语义：400 参数/校验、401 未登录/密码不正确、403 越权/CSRF/停用/强制改密、404 不存在、409 版本冲突/重复/仍被引用、413 文件过大、429 限速。

## SMTP（可选，Batch3）

不配置也能跑全部功能；配置后注册欢迎信与找回密码链接真发邮件。环境变量：
`SMTP_HOST`、`SMTP_PORT`（默认 587）、`SMTP_USER`、`SMTP_PASS`、`SMTP_FROM`、
`SMTP_TLS=starttls|ssl|none`（默认 starttls）、`SITE_BASE_URL`（邮件链接站点地址）。
本地调试无 SMTP 时设 `SITE_DEV_MAIL=1`：邮件打印到终端，找回接口额外返回 `devToken`（生产勿开）。
发送结果记 `mail_log`（只记类型/收件人/模式/成败，不记正文与令牌）。
