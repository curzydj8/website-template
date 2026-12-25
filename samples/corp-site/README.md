# 企业官网样板（corp-site）

企业官网全栈样板：服务/案例展示、咨询线索表单入库（校验 + 蜜罐防机器人 + IP 限速）、
管理员登录查看与处理线索。纯开源免费，Python 零第三方依赖，前端单页无外部资源引用，
电脑/平板/手机三端响应式。共享框架见 `../common.py`，总览见 `../README.md`。

## 启动

在仓库根目录执行（Python 3.9+，无需安装任何依赖）：

```bash
python3 samples/corp-site/server.py
# 打开 http://127.0.0.1:8901
```

首次启动自动建表并写入演示种子数据（服务 6 条、案例 4 条，均标注「演示」），
数据库生成在 `samples/corp-site/data.db`（运行时生成，不要提交）。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | `8901` | 监听端口 |
| `HOST` | `127.0.0.1` | 监听地址 |
| `SAMPLE_DB` | `samples/corp-site/data.db` | sqlite 数据库路径 |
| `ADMIN_PASSWORD` | `admin123` | 管理员密码（见下方警告） |
| `LEAD_RATE_LIMIT` | `10` | 每 IP 10 分钟线索提交上限 |
| `COOKIE_SECURE` | 未设 | 设 `1` 时 cookie 带 `Secure`（HTTPS 部署时） |

> **警告：默认管理员密码是 `admin123`，只供本地演示。上线前必须用环境变量改掉：**
>
> ```bash
> ADMIN_PASSWORD='换成强密码' python3 samples/corp-site/server.py
> ```

## 账号

无注册用户。管理员在页面底部「管理员」区用 `ADMIN_PASSWORD` 登录，
查看线索列表、按状态筛选、把线索状态改成已联系/已关闭。

## API

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/` | 公开 | 前端单页 |
| GET | `/api/services` | 公开 | 服务列表 |
| GET | `/api/cases` | 公开 | 案例列表 |
| POST | `/api/leads` | 公开 | 提交咨询线索 `{name, company?, phone, email?, message, website?}`；`website` 是蜜罐字段，正常用户不填，填了假装成功不入库；超限速返回 429 |
| POST | `/api/admin/login` | 公开 | 管理员登录 `{password}`，成功下发 session cookie |
| POST | `/api/admin/logout` | 管理员 | 退出登录 |
| GET | `/api/admin/me` | 公开 | 返回 `{admin: true/false}` |
| GET | `/api/admin/leads?status=` | 管理员 | 线索列表，可按 `new/contacted/closed` 筛选 |
| PATCH | `/api/admin/leads/{id}` | 管理员 | 处理线索 `{status, note?}` |

错误统一返回 JSON `{error: "说明"}` 与对应状态码（400 校验、401 未登录、429 限速等）。

## 数据表

| 表 | 字段 | 说明 |
|---|---|---|
| `services` | id, title, summary, detail, icon, sort | 服务项目，种子演示数据 |
| `cases` | id, title, industry, summary, result, sort | 客户案例，种子演示数据 |
| `leads` | id, name, company, phone, email, message, status, note, created_at, handled_at | 咨询线索，status 为 new/contacted/closed |
| `sessions` | token, user_id, role, created_at | 登录会话（管理员 user_id=0） |

## 部署说明

- 改管理员密码（见上），前面放 nginx/Caddy 反向代理做 HTTPS，样板只监听 `127.0.0.1`，
  并设 `COOKIE_SECURE=1`。
- 用 systemd/supervisor 保活；备份就是复制 `data.db`。
- 上线前把演示服务/案例换成真实内容：改 `server.py` 的 `SEED_SERVICES`/`SEED_CASES`
  后删旧 `data.db` 重启，或直接改数据库表。
- 蜜罐 + 限速能挡住大部分自动灌水；垃圾线索严重时可再加验证码。
