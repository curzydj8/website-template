# API 文档

零依赖 Python 服务（`python3 server.py`，默认 http://127.0.0.1:8899）。
写操作需登录 session cookie + CSRF（先 `GET /api/csrf` 取 token，请求头带 `X-CSRF-Token`）。
权限为七级分级，见 [USER_ROLES.md](USER_ROLES.md)；越权返回 403 并带 `need` 权限名。

## 公开

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 + 迁移版本 |
| GET | `/api/selfcheck` | 数据库/页面/令牌/环检自检 |
| GET | `/api/settings`、`/api/config/resolved`、`/api/tokens`、`/api/components` | 站点设置/解析配置/设计令牌/组件定义 |
| GET | `/api/me` | 当前身份/等级/积分/权限（未登录 guest） |
| GET | `/api/roles` | 七级矩阵/积分/升级规则 |
| GET | `/api/pages/<slug>`、`/api/posts`、`/api/posts/<id>` | 页面 schema/已发布文章 |
| GET | `/api/impact?node=`、`/api/deps` | 依赖影响分析/依赖图 |
| POST | `/api/register` | 注册为 user（限速+蜜罐+强密码），自动登录 |
| POST | `/api/login` | 登录（限速、停用 403）；响应含 `mustChangePassword`，为 true 时须先改密 |
| GET | `/change-password` | 强制改密页（登录后；未改密访问 `/admin`、`/editor` 自动跳这里） |
| GET | `/`、`/list`、`/post/<id>`、`/login`、`/roles`、`/privacy`、`/sitemap.xml`、`/robots.txt` | 前台页面 |

## 登录后（按权限）

| 方法 | 路径 | 权限 |
|---|---|---|
| POST | `/api/logout`、`/api/password` | 登录；改密需 ≥8 位含字母数字且非默认密码。**强制改密期间**（默认 admin 未改密/临时密码账号）除这两项与 `/api/me`、`/api/csrf` 外全部接口 403 `must_change_password` |
| POST | `/api/favorites`、`/api/ratings` | user+（加分） |
| POST/GET | `/api/submissions` | member+（审核者看全部） |
| POST | `/api/submissions/<id>/review` | editor+ |
| GET/PUT | `/api/pages/<slug>/draft`、`/api/pages/<slug>` | content.read / page.update |
| PUT | `/api/settings`、`/api/config/<scope>`、`/api/tokens/<name>` | config.update / token.update（乐观锁 409、令牌环检 400） |
| POST/PUT/DELETE | `/api/posts`、`/api/posts/<id>`、`/api/posts/<id>/transition` | content.update |
| POST | `/api/upload` | media.upload（图片校验 5MB） |
| POST | `/api/publish`、`/api/versions/<id>/rollback`、`/api/export`、`/api/backup` | release.publish |
| GET | `/api/events`、`/api/audit`、`/api/changes`、`/api/versions` | content.read |
| GET/POST | `/api/users`、POST `/api/users/<name>/status` | user.manage（授 admin/super 需 super_admin） |
| GET | `/admin`、`/editor` | editor 及以上（低等级 403） |

错误语义：400 参数/校验、401 未登录、403 越权/CSRF/停用、404 不存在、409 版本冲突/重复、413 文件过大、429 限速。
