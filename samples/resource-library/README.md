# 作品资源库样板（resource-library）

作品资源库全栈样板：资源目录/搜索筛选/收藏/评分/下载计数/投稿待审核/管理员审核上架。
纯开源免费，Python 零第三方依赖，前端单页无外部资源引用，电脑/平板/手机三端响应式。
共享框架见 `../common.py`，总览见 `../README.md`。

下载接口当前下发演示文本文件并计次；正式使用把 `download_resource` 换成真实文件下发即可。

## 启动

在仓库根目录执行（Python 3.9+，无需安装任何依赖）：

```bash
python3 samples/resource-library/server.py
# 打开 http://127.0.0.1:8903
```

首次启动自动建表并写入演示种子数据（已上架资源 8 条，覆盖电子书/模板/工具/课程/素材/源码，
均标注「演示」），数据库生成在 `samples/resource-library/data.db`（运行时生成，不要提交）。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | `8903` | 监听端口 |
| `HOST` | `127.0.0.1` | 监听地址 |
| `SAMPLE_DB` | `samples/resource-library/data.db` | sqlite 数据库路径 |
| `ADMIN_PASSWORD` | `admin123` | admin 账号密码（见下方警告） |
| `COOKIE_SECURE` | 未设 | 设 `1` 时 cookie 带 `Secure`（HTTPS 部署时） |

> **警告：管理员账号 `admin` 的默认密码是 `admin123`，只供本地演示。上线前必须改：**
>
> ```bash
> ADMIN_PASSWORD='换成强密码' python3 samples/resource-library/server.py
> ```
>
> 注意：`ADMIN_PASSWORD` 只在首次建库创建 admin 账号时生效；已建库后改密码
> 请删 `data.db` 重建（会清数据）或直接改 `users` 表的 `password_hash`。

## 账号

| 账号 | 密码 | 角色 |
|---|---|---|
| `admin` | `ADMIN_PASSWORD`（默认 `admin123`） | 管理员：审核投稿上架/拒绝 |
| `demo` | `demo1234` | 演示用户，上线前建议删除或改密码 |
| 自行注册 | — | 普通用户：收藏、评分、投稿 |

## API

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/` | 公开 | 前端单页 |
| POST | `/api/register` | 公开 | 注册 `{username, password}`，成功自动登录 |
| POST | `/api/login` | 公开 | 登录（有限速） |
| POST | `/api/logout` | 登录 | 退出登录 |
| GET | `/api/me` | 公开 | 当前用户 `{user}`，未登录为 null |
| GET | `/api/resources?q=&category=&sort=` | 公开 | 已上架资源目录；`q` 搜标题/简介/标签/作者，`category` 按分类筛选，`sort` 为 newest/downloads/rating；附带平均分、评分人数、收藏数、下载数与当前用户的收藏/评分标记 |
| GET | `/api/resources/{id}` | 公开 | 资源详情；待审核/已拒绝仅投稿者与管理员可见 |
| GET | `/api/resources/{id}/download` | 公开 | 下载（演示文本），下载计数 +1 |
| POST | `/api/resources/{id}/favorite` | 登录 | 收藏切换，返回 `{favorited, favorite_count}` |
| POST | `/api/resources/{id}/rating` | 登录 | 评分 `{score: 1-5}`，重复评分覆盖不增加人数 |
| POST | `/api/resources` | 登录 | 投稿 `{title, author?, category, description, tags?}`，状态 pending 待审核 |
| GET | `/api/my/resources` | 登录 | 我的投稿（含审核状态） |
| GET | `/api/my/favorites` | 登录 | 我的收藏 |
| GET | `/api/admin/pending` | 管理员 | 待审核投稿列表 |
| POST | `/api/admin/resources/{id}/review` | 管理员 | 审核 `{action: approve/reject}`；已审核过返回 409 |

分类固定为：电子书 / 模板 / 工具 / 课程 / 素材 / 源码（改 `server.py` 的 `CATEGORIES`）。
错误统一返回 JSON `{error: "说明"}` 与对应状态码（400 校验、401 未登录、403 越权、404 不存在、409 重复审核）。

## 数据表

| 表 | 字段 | 说明 |
|---|---|---|
| `users` | id, username, password_hash, role, created_at | 用户，密码 pbkdf2 哈希，role 为 user/admin |
| `resources` | id, title, author, category, description, tags, status, downloads, submitted_by, created_at, reviewed_at | 资源，status 为 pending/approved/rejected |
| `favorites` | user_id, resource_id（联合主键） | 收藏 |
| `ratings` | user_id, resource_id（联合主键）, score | 评分 1-5，一人一资源一分 |
| `sessions` | token, user_id, role, created_at | 登录会话 |

## 部署说明

- 改管理员密码（见上），删除或改掉演示账号 `demo`，前面放 nginx/Caddy 反向代理做 HTTPS，
  样板只监听 `127.0.0.1`，并设 `COOKIE_SECURE=1`。
- 用 systemd/supervisor 保活；备份就是复制 `data.db`（真实资源文件另行备份）。
- 上线前把演示资源换成真实条目：改 `server.py` 的 `SEED_RESOURCES` 后删旧 `data.db`
  重启，或走投稿 + 审核流程上架。
- 真实文件下发：给 `resources` 加文件路径字段，`download_resource` 改为读文件返回，
  并注意路径穿越校验与大文件流式传输；下载计数接口是 GET 带副作用，介意可改 POST 换一次性链接。
