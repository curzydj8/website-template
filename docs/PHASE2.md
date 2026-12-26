# 阶段2：82 套专属后端 / PostgreSQL·Redis·重 ORM 可选 / 微服务骨架

全部为可选增量：`server.py` 未改动、零依赖默认行为不变。不启用时单体照常跑；
启用哪层装哪层的驱动（PG: `psycopg[binary]`，Redis: `redis`）。

## 文件清单

| 文件 | 作用 |
|---|---|
| `scripts/gen_backends.py` | 读 `templates/catalog.json` 生成 82 套后端（`--check` 校验、`--only a,b` 局部生成） |
| `backends/<slug>/server.py` + `README.md` | 每套独立后端：SQLite + REST + 注册登录 + 询盘 + 托管对应前端 |
| `backends/README.md` | 82 套总索引（模板/品牌/分类/业务资源） |
| `app/orm.py` | 重 ORM：`Model`/`Field`/`Query` 链式，SQLite + PostgreSQL 双言 |
| `app/pg.py` | PostgreSQL 可选连接：无驱动明确报错（不静默回退 SQLite） |
| `app/cache.py` | Redis 可选缓存：未设 `REDIS_URL`/无驱动/连不上自动内存回退并标注原因 |
| `microservices/{gateway,auth,catalog,analytics}/server.py` | 微服务骨架（各零依赖） |
| `microservices/docker-compose.micro.yml` | 编排：4 服务 + PG/Redis 可选 profile |
| `tests/test_phase2.py` | 自测 10 项（抽测 3 套后端 + 微服务全链路，临时 DB） |

## 82 套后端

每套业务资源按行业区分（电商 `products`、餐厅 `menu_items`、教育 `courses`、
医疗 `appointments`、房产 `listings`、博客 `articles` 等 21 种），专属字段随行业
（库存/辣度/课时数/医生/面积…），种子数据来自该模板 features/tags。

```bash
python3 scripts/gen_backends.py                 # 重新生成全部（覆盖 server.py）
cd backends/shop-fashion
ADMIN_TOKEN=改我 python3 server.py              # http://127.0.0.1:8899
curl http://127.0.0.1:8899/api/products
curl -X POST http://127.0.0.1:8899/api/inquiries \
  -H 'Content-Type: application/json' \
  -d '{"name":"张三","contact":"a@b.c","message":"想了解"}'
```

写接口需 `X-Admin-Token`；未设 `ADMIN_TOKEN` 时写接口 403（防裸奔）。

## ORM / PG / Redis

```python
from app.orm import Database, Model, CharField, FloatField, IntField

class Product(Model):
    table = "products"
    name = CharField(max_length=200)
    price = FloatField(default=0)
    stock = IntField(default=0, index=True)

Product.bind(Database.sqlite("data/app.db"))   # 默认零依赖
# Product.bind(Database.postgres())            # 读 DATABASE_URL，需装 psycopg
Product.create_table()
Product.objects.create(name="茶杯", price=39.0, stock=5)
Product.objects.filter(price__gte=10).order_by("-price").limit(5).all()
Product.objects.filter(stock=0).update(stock=10)

from app.cache import get_cache
cache = get_cache()          # REDIS_URL 未设 -> 内存；status() 标注后端与回退原因
cache.set("k", {"a": 1}, ttl=60); cache.get("k")
```

## 微服务

见 `microservices/README.md`。网关 9000 聚合健康并转发
`/api/{auth,catalog,analytics}/*`；catalog 首启导入 82 模板。

## 已知缺口（如实标注）

- PG/Redis 已于 2026-12-26 在服务器真实联调通过：PostgreSQL 16.15
  （psycopg 3.3.11）health/建表/插入/JSONB 查询；Redis 7（redis-py 8.2.1）
  set/get/incr/TTL 过期/delete/get_or_set，backend 如实为 redis。
  ORM 同轮真跑 PG：建表/save/filter/order_by/update/unique 冲突/delete；
  抓出并修复 BoolField 给 PG BOOLEAN 传 1/0 的 DatatypeMismatch
  （to_db 按方言转换）。微服务 compose 同日在服务器真跑：
  gateway 聚合 auth/catalog(82)/analytics 健康全 ok，验后已 down -v。
  OAuth 同日在服务器以自建真实 HTTP provider 验授权码+PKCE+state+
  token 交换+userinfo 全链路；GitHub/Google 真实凭证未实测
  （服务器无 OAuth 应用凭证，需站长创建后填入 .env 再验）。
- ORM 为骨架级：无关系字段（FK/多对多）、无迁移生成、无连接池
  （PG 单连接+锁）、无事务上下文管理器。
- 微服务无服务发现/分布式事务/跨服务鉴权校验，网关只透传凭证头。
- 82 套后端共用同一生成模板（行业资源/字段/种子不同），无支付/订单状态机等
  行业深度业务；前端表单未自动改接各后端 API（接口已备，需前端 fetch 接入）。
