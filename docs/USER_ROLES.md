# 用户注册分级与权限体系

纯开源免费（MIT），荣誉 + 贡献驱动，不收费、无付费会员。

> 咨询来源（2026-12-25，多家 API 原文存档于工作区 `proactivity/2026-12-25-user-roles/`）：
> Astra（gpt-6.3-astra 网关）、AMD（DeepSeek-V4-Flash）、Gemini（gemini-2.5-flash）。
> 三家共识：七级分级、积分自动升级 + 人工授予高权限、注册防滥用（限速/蜜罐/强密码）、
> 审计日志、后台用户管理（列表/改角色/停用/审核队列）。本文为综合落地版，与代码一致。

## 七级分级

| 级别 | 角色 | 定位 | 获得方式 |
|---|---|---|---|
| L0 | guest 游客 | 浏览/预览模板、读公开内容 | 未登录默认 |
| L1 | user 注册用户 | 收藏、评分、评论、改资料（下载免费直链，游客亦可，见下） | 自助注册（`/api/register` 或 `/roles` 页） |
| L2 | member 活跃会员 | 内测标注（template.beta，规格标注非门控，见下）、投稿 | 积分 ≥ 100 自动升级 |
| L3 | contributor 贡献者 | 投稿、编辑自己的投稿、贡献者徽章 | 投稿审核通过自动升级 |
| L4 | editor 编辑 | 内容/页面/配置/令牌/媒体/发布、投稿审核、评论管理、审计查看 | 管理员人工授予 |
| L5 | admin 管理员 | 编辑全部 + 用户管理、内容删除 | 仅超级管理员授予 |
| L6 | super_admin 超级管理员 | 全部权限（`*`），含授予管理员/超管 | 仅超级管理员授予；旧版默认 `admin` 账号自动升为此级 |

`viewer` 为旧版兼容角色（仅 content.read），新部署不要再用。

> **下载权限明示（纯开源免费定位）**：82 个模板 ZIP 为免费直链下载，游客无需
> 登录即可下载。矩阵中的 `template.download`（user+）与 `template.beta`
> （member+）只是分级规格标注，**不是服务端门控**，不拦截直链；服务端实际
> 门控的是收藏/评分/投稿/评论等站内互动接口。分级靠荣誉与贡献，不靠下载锁。

## 权限矩阵（与 `app/db.py` PERMISSIONS 一致，`GET /api/roles` 可查）

| 权限 | guest | user | member | contributor | editor | admin | super_admin |
|---|---|---|---|---|---|---|---|
| template.browse / template.preview / content.read | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| template.download / favorite / rating、comment.create、profile.update | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| template.beta、submission.create | — | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| submission.edit_own、badge.contributor | — | — | — | ✓ | ✓ | ✓ | ✓ |
| content.update、page.update、config.update、token.update、media.upload、release.publish、submission.review、comment.moderate、audit.read | — | — | — | — | ✓ | ✓ | ✓ |
| user.manage、content.delete | — | — | — | — | — | ✓ | ✓ |
| `*`（含授予 admin/super_admin、操作系统级配置） | — | — | — | — | — | — | ✓ |

## 升级 / 降级 / 停用

- 积分：收藏 +2、首次评分 +5、投稿审核通过 +50（`POINTS`，`app/db.py`）。
- user → member：积分 ≥ 100 时在加分动作中自动升级并写审计。
- → contributor：投稿被 editor 及以上审核通过时自动升级（低于该级才升，不降级）。
- editor / admin / super_admin：人工授予；admin 与 super_admin 只能由 super_admin 授予。
- 防误操作：不能改自己的角色、不能停用自己、不能降级最后一个 super_admin、
  非 super_admin 不能操作 super_admin 账号。
- 停用：`active / suspended / banned`；非 active 立即删除全部 session 且禁止登录。
- 降级：管理员在后台改角色即时生效（权限每次请求查 `role_permissions`）。

## 注册与安全

- 注册校验：用户名 3–32 位字母/数字/下划线/连字符；邮箱可选但填了须合法且唯一；
  密码 ≥ 8 位且含字母和数字；蜜罐字段 `website` 非空直接拒绝；同 IP 注册 5 次/小时限速。
- 密码 PBKDF2-HMAC-SHA256（20 万次）+ 独立盐；session 为随机 token、HttpOnly、SameSite=Lax、7 天。
- 登录限速：同 IP 5 分钟 10 次失败后 429；停用账号登录返回 403。
- 写操作全部需登录 + CSRF 双提交 token；越权返回 403 并带所需权限名。
- 审计：注册/登录/停用/改角色/加分/升级/投稿/审核全部写 `audit_logs`。
- 隐私最小化：只存用户名、邮箱（可选）、积分、状态、时间；不存明文密码、不做行为追踪上传。
- 默认 admin 首次强制改密：未设 `ADMIN_PASSWORD` 用默认密码建号、或已有库 admin 仍为默认密码时，首次登录必须改密（未改密写操作与后台接口 403 `must_change_password`，只放行改密/登出/`/api/me`/`/api/csrf`）；管理员建号可带 `mustChangePassword: true`。
- 生产注意：默认 `admin/admin123` 上线前务必改密（强制改密已兜底）；HTTPS 下应给 cookie 加 `Secure`（反代层或改代码）；
  邮箱验证/找回密码需接 SMTP，未内置（见路线图 P7 缺口）。

## 数据模型（迁移 v4 分级表 + v5 强制改密）

- `users` 扩展：`email, status(active/suspended/banned), points, created_at, last_login_at`（v4），`must_change_password`（v5）（原有 name/salt/hash/role）。
- `role_permissions(role, permission)`：启动时以代码 `PERMISSIONS` 为权威同步。
- `favorites(user, slug)`、`ratings(user, slug, score)`、`comments`、`submissions(user,title,slug,status,reviewed_by)`、
  `auth_attempts(ip, action, ts)`、`sessions`、`audit_logs`（既有）。

## API

| 接口 | 权限 | 说明 |
|---|---|---|
| `GET /api/roles` | 公开 | 等级/标签/权限矩阵/积分与升级规则 |
| `GET /api/me` | 公开 | 当前身份、等级、积分、权限列表（未登录为 guest） |
| `POST /api/register` | 公开（限速+蜜罐） | 注册为 user 并自动登录 |
| `POST /api/login` / `POST /api/logout` | 公开/登录 | 登录（查状态）/退出 |
| `POST /api/favorites`、`POST /api/ratings` | user+ | 收藏切换/评分，加分 |
| `POST /api/submissions`、`GET /api/submissions` | member+ / 审核者看全部 | 投稿/我的投稿 |
| `POST /api/submissions/<id>/review` | editor+ | 审核，通过给作者 +50 分并升 contributor |
| `GET /api/comments?slug=` / `POST /api/comments` | 公开读 / user+ | 评论列表（visible）/ 发评论（限速+蜜罐） |
| `POST /api/comments/<id>/moderate` | editor+ | 评论隐藏/恢复 |
| `GET /api/me/export` / `POST /api/me/delete` | 登录 / 登录+密码确认 | 自助导出本人数据 / 自助删除账号（最后一个 super_admin 保护） |
| `POST /api/password` | 登录 | 改密（强制改密期间放行；≥8 位含字母数字且非默认密码） |
| `GET /api/users`、`POST /api/users` | admin+（授 admin/super 需 super） | 用户列表/创建更新角色 |
| `POST /api/users/<name>/status` | admin+ | 停用/恢复，踢 session |

## 前台与后台

- 前台演示：`/roles`（七级卡片、权限矩阵、升级路径、注册表单、收藏/评分/投稿演示）。
- 模板库新模板 `templates/auth-roles`（注册分级权限模板，单文件三端）。
- 后台 `/admin`：用户列表（等级/状态/积分）、创建/更新用户（七级下拉）、设置状态、投稿审核队列；
  `/admin` 与 `/editor` 需 editor 及以上，低等级登录后访问返回 403 并引导到 `/roles`。

## 与登录门控内容站衔接（如 crozz.me 白帽中心）

- 现状（2026-12-22 已验）：未登录跳登录、普通注册用户与 admin 均可见白帽入口、admin 另有管理入口，
  三态入口完整。分级优化建议：把「登录可见」细化为等级可见——普通内容 user+、
  高级/专家内容 member/contributor+、管理入口 admin+；入口按等级显隐且服务端 `auth_request`
  校验等级而非只校验登录，避免直链越级。此项需改生产 login-site，未在本轮直接改生产（见汇报缺口）。
