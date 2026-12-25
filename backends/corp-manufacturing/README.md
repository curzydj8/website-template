# 澄屿制造（制造企业）专属后端

模板 `corp-manufacturing`（营销官网 / 企业站 / 制造企业）的可运行后端，由 `scripts/gen_backends.py` 生成。
零依赖：Python 3 标准库 + SQLite，不装任何包即可启动。

## 启动

```bash
cd backends/corp-manufacturing
ADMIN_TOKEN=请改成你自己的口令 python3 server.py   # http://127.0.0.1:8899
```

打开 `/` 即托管对应前端模板 `templates/corp-manufacturing/index.html`（同仓库内）；
把本目录单独拷走时前端文件不在，`/` 返回 API 说明 JSON，接口照常可用。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | 8899 | 监听端口，0=随机 |
| `HOST` | 127.0.0.1 | 监听地址，对外请走反代 |
| `DB_PATH` | 同目录 `data.db` | SQLite 文件 |
| `ADMIN_TOKEN` | 未设 | 写接口口令；未设时写接口返回 403（防裸奔） |

## 接口

| 方法 | 路径 | 说明 | 鉴权 |
|---|---|---|---|
| GET | `/api/health` | 健康检查 | 无 |
| GET | `/api/info` | 本套后端信息与接口清单 | 无 |
| GET | `/api/projects` | 项目/案例列表（`?q=&category=&limit=&offset=`） | 无 |
| GET | `/api/projects/<id>` | 项目/案例详情 | 无 |
| POST | `/api/projects` | 新增项目/案例 | `X-Admin-Token` |
| PUT | `/api/projects/<id>` | 修改项目/案例 | `X-Admin-Token` |
| DELETE | `/api/projects/<id>` | 删除项目/案例 | `X-Admin-Token` |
| POST | `/api/inquiries` | 提交询盘/联系表单（name/contact/message） | 无 |
| GET | `/api/inquiries` | 询盘列表 | `X-Admin-Token` |
| POST | `/api/auth/register` | 注册（name/password≥8 位） | 无 |
| POST | `/api/auth/login` | 登录，返回 token 并种 HttpOnly cookie | 无 |
| GET | `/api/auth/me` | 当前用户（cookie 或 Bearer token） | 登录 |
| POST | `/api/auth/logout` | 登出 | 登录 |

`/api/items` 是 `/api/projects` 的通用别名。项目/案例字段：
`title/category/price/status/summary/client`（客户，本行业专属字段）。
首次启动自动建表并写入 4 条种子数据（来自模板 features/tags）。

## 可选升级（不破坏零依赖默认）

- PostgreSQL / Redis / 重 ORM：见仓库 `app/pg.py`、`app/cache.py`、`app/orm.py`。
- 微服务拆分：见仓库 `microservices/`。
- 本文件由生成器产出，重新生成会覆盖 `server.py`，手写改动请先备份。
