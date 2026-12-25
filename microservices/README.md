# 微服务骨架（阶段2，可选）

把单体拆成 4 个零依赖服务（Python 标准库 + 各自 SQLite），网关统一入口。
**可选层**：不启用时根目录 `server.py` 零依赖单体照常运行，不受影响。

| 服务 | 目录 | 默认端口 | 职责 | 接口 |
|---|---|---|---|---|
| gateway | `gateway/` | 9000 | 路由转发 + 健康聚合 | `/health`、`/api/{auth,catalog,analytics}/*` |
| auth | `auth/` | 9001 | 注册/登录/session | `POST /api/auth/register\|login\|logout`、`GET /api/auth/me` |
| catalog | `catalog/` | 9002 | 模板目录条目（首启导入 82 模板） | `GET/POST /api/catalog/items` |
| analytics | `analytics/` | 9003 | 事件采集与聚合 | `POST /api/analytics/events`、`GET /api/analytics/stats` |

## 本地直接跑（无 Docker）

```bash
python3 microservices/auth/server.py &       # 9001
python3 microservices/catalog/server.py &    # 9002
python3 microservices/analytics/server.py &  # 9003
python3 microservices/gateway/server.py &    # 9000
curl http://127.0.0.1:9000/health
curl "http://127.0.0.1:9000/api/catalog/items?q=电商"
```

各服务支持 `PORT=0` 随机端口（启动行打印实际端口），`DB_PATH` 指定 SQLite 文件。

## Docker Compose

```bash
cd microservices
ADMIN_TOKEN=改成你的口令 docker compose -f docker-compose.micro.yml up -d
# 可选 PostgreSQL / Redis（默认不启动）:
POSTGRES_PASSWORD=改我 docker compose -f docker-compose.micro.yml \
  --profile pg --profile redis up -d
```

## 与可选层的关系

- PostgreSQL：`app/pg.py`（无驱动明确报错）+ `app/orm.py` 的 PG 方言；
  服务骨架默认仍用各自 SQLite，换 PG 时给服务传 `DATABASE_URL` 并在镜像装
  `psycopg[binary]`，再把该服务的存储层换成 `app.orm.Database.postgres()`。
- Redis：`app/cache.py`（`REDIS_URL` 未设/连不上自动内存回退并标注原因）。
- 这是骨架：无服务发现、无分布式事务、无跨服务鉴权透传校验（网关只透传
  Authorization/Cookie），生产化需另行补齐，见阶段2报告缺口清单。
