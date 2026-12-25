# 内容社区样板（community）

内容社区全栈样板：注册/登录/发帖/评论/点赞/帖子列表与详情/管理员隐藏帖子，
权限校验（只能删自己的帖，管理员可删任意帖）。纯开源免费，Python 零第三方依赖，
前端单页无外部资源引用，电脑/平板/手机三端响应式。共享框架见 `../common.py`，
总览见 `../README.md`。

## 启动

在仓库根目录执行（Python 3.9+，无需安装任何依赖）：

```bash
python3 samples/community/server.py
# 打开 http://127.0.0.1:8902
```

首次启动自动建表并写入演示种子数据（帖子 3 篇、评论与点赞若干，均标注「演示」），
数据库生成在 `samples/community/data.db`（运行时生成，不要提交）。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | `8902` | 监听端口 |
| `HOST` | `127.0.0.1` | 监听地址 |
| `SAMPLE_DB` | `samples/community/data.db` | sqlite 数据库路径 |
| `ADMIN_PASSWORD` | `admin123` | admin 账号密码（见下方警告） |
| `COOKIE_SECURE` | 未设 | 设 `1` 时 cookie 带 `Secure`（HTTPS 部署时） |

> **警告：管理员账号 `admin` 的默认密码是 `admin123`，只供本地演示。上线前必须改：**
>
> ```bash
> ADMIN_PASSWORD='换成强密码' python3 samples/community/server.py
> ```
>
> 注意：`ADMIN_PASSWORD` 只在首次建库创建 admin 账号时生效；已建库后改密码
> 请删 `data.db` 重建（会清数据）或直接改 `users` 表的 `password_hash`。

## 账号

| 账号 | 密码 | 角色 |
|---|---|---|
| `admin` | `ADMIN_PASSWORD`（默认 `admin123`） | 管理员：隐藏/恢复帖子、删任意帖 |
| `demo` | `demo1234` | 演示用户，上线前建议删除或改密码 |
| 自行注册 | — | 普通用户：发帖、评论、点赞、删自己的帖 |

## API

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/` | 公开 | 前端单页 |
| POST | `/api/register` | 公开 | 注册 `{username, password}`，成功自动登录；用户名 3-20 位，密码至少 6 位 |
| POST | `/api/login` | 公开 | 登录（有限速） |
| POST | `/api/logout` | 登录 | 退出登录 |
| GET | `/api/me` | 公开 | 当前用户 `{user}`，未登录为 null |
| GET | `/api/posts?q=&page=` | 公开 | 帖子列表（每页 20），`q` 搜标题/正文；隐藏帖仅管理员可见并带 `hidden` 标记 |
| POST | `/api/posts` | 登录 | 发帖 `{title, body}` |
| GET | `/api/posts/{id}` | 公开 | 帖子详情含评论；隐藏帖对普通用户返回 404 |
| DELETE | `/api/posts/{id}` | 作者/管理员 | 删帖；删别人的帖返回 403 |
| POST | `/api/posts/{id}/comments` | 登录 | 评论 `{body}` |
| POST | `/api/posts/{id}/like` | 登录 | 点赞切换，返回 `{liked, like_count}` |
| POST | `/api/admin/posts/{id}/hide` | 管理员 | 隐藏/恢复帖子 `{hidden: true/false}` |

错误统一返回 JSON `{error: "说明"}` 与对应状态码（400 校验、401 未登录、403 越权、404 不存在等）。

## 数据表

| 表 | 字段 | 说明 |
|---|---|---|
| `users` | id, username, password_hash, role, created_at | 用户，密码 pbkdf2 哈希，role 为 user/admin |
| `posts` | id, user_id, title, body, hidden, created_at | 帖子，hidden=1 时普通用户不可见 |
| `comments` | id, post_id, user_id, body, created_at | 评论，删帖级联删除 |
| `likes` | post_id, user_id（联合主键） | 点赞，一人一帖一次 |
| `sessions` | token, user_id, role, created_at | 登录会话 |

## 部署说明

- 改管理员密码（见上），删除或改掉演示账号 `demo`，前面放 nginx/Caddy 反向代理做 HTTPS，
  样板只监听 `127.0.0.1`，并设 `COOKIE_SECURE=1`。
- 用 systemd/supervisor 保活；备份就是复制 `data.db`。
- 上线前把演示帖子换成真实内容：改 `server.py` 的 `SEED_POSTS` 后删旧 `data.db`
  重启，或直接改数据库表。
- 内容审核目前靠管理员事后隐藏；量大时可加敏感词过滤与举报队列。
