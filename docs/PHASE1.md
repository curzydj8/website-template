# 阶段1：CLI / SDK / 智能审计 / 数据看板埋点（可选层）

全部为可选增量：零第三方依赖，`server.py` 未改动、默认行为不变。
不接路由时，CLI/SDK/审计可独立使用；看板页自动显示标注清楚的演示数据。

## 文件清单

| 文件 | 作用 |
|---|---|
| `tools/wt.py` | CLI：search/list/info/install/validate/audit/stats，`--json` 机读输出 |
| `sdk/python/website_template_sdk.py` | SDK：`Catalog` 目录查询/校验/审计/安装，纯标准库 |
| `scripts/smart_audit.py` | 确定性智能审计：82 模板五维度评分，输出 JSON+MD 报告 |
| `app/analytics.py` | 埋点事件 SQLite 存储 + 聚合查询（隐私见下） |
| `public/analytics.html` | 数据看板页，调 `/api/analytics/summary`，纯 SVG 图表 |
| `tests/test_phase1.py` | 自测 18 项（临时目录，不写仓库/真库） |

## CLI

```bash
python3 tools/wt.py search 博客            # 同义词扩展（catalog synonyms）
python3 tools/wt.py list --category 行业服务站 --backend spec-only
python3 tools/wt.py info blog-personal
python3 tools/wt.py install blog-personal ./my-site   # 非空目录拒绝，--force 覆盖
python3 tools/wt.py validate               # 有 error 退出码 1（CI 可用）
python3 tools/wt.py audit --min-score 90   # 任一模板低于阈值退出码 1
python3 tools/wt.py --json stats
```

## SDK

```python
import sys; sys.path.insert(0, "sdk/python")
from website_template_sdk import Catalog
cat = Catalog()                       # 自动定位 templates/catalog.json
cat.search("电商")                     # [{template, score, matched}]
cat.list(category="博客资讯"); cat.get("blog-personal"); cat.stats()
cat.validate()                        # {ok, errors, warnings, checked}
cat.audit()                           # {summary, results:[{slug,score,grade,dimensions,findings}]}
cat.install("blog-personal", "/tmp/my-site")
```

## 智能审计口径（确定性）

五维度各 20 分：文件（index/meta/zip/缩略图/HTML 基础项）、元数据
（必填字段/三级分类/tags/features/版本许可/设计色板 WCAG 对比度）、
外链（仅计加载型资源，http 扣分；普通锚点只记 info）、安全
（eval/document.write/javascript: URL/动态 innerHTML/内联 on* 处理器/
target=_blank 无 noopener/疑似硬编码密钥）、交付标注
（backendStatus/authMode/formMode/requiresServer/browserTested/
downloadSha256 与 zip 实算比对）。
纯文件与字符串检查：无网络、无时钟、无随机；报告 JSON 不含时间戳，
同输入字节级同输出，可做 CI 回归门（`--min-score`）。

```bash
python3 scripts/smart_audit.py --out-dir reports   # smart-audit.json/.md
```

## 埋点与隐私

`app/analytics.py`：表 `analytics_events`（event/slug/path/referrer_host/
ua_family/visitor_hash/props_json/created_at/day + 索引），函数
`init_analytics / record_event / summary / timeseries / top_templates / purge_old`，
可传已有 sqlite 连接（复用 server 的 `db()`）或路径（默认 `SITE_DB` 或 `data/site.db`）。

- 原始 IP 不落库：`visitor_hash = sha256(salt + ip + day)`，每日轮换、跨日不可关联；
  生产环境请设环境变量 `ANALYTICS_SALT` 为真实密钥，防单日内 IPv4 空间爆破。
- 原始 UA 不落库，只存粗粒度家族（chrome/firefox/safari/edge/bot/other）。
- props 只留小体积标量，键名含 ip/email/password/token/name 等直接丢弃。
- 事件名白名单式校验 `^[a-z][a-z0-9_.\-]{0,63}$`；常用事件见 `KNOWN_EVENTS`。
- `purge_old(retention_days=180)` 做保留期清理。

## server.py 需接的路由建议（未实施，待批准）

在 `server.py` 顶部加 `from app import analytics`，然后：

1. `GET /analytics`（`_get` 内）：建议 `self.require(c, 'audit.read')` 后
   `sendf(public/analytics.html)`，与 `/admin` 同级权限。
2. `GET /api/analytics/summary?days=30`（`_get` 内）：同样要求 `audit.read`，
   `days` 钳制 1..365，返回 `self.sendj(analytics.summary(days, db=c))`。
3. `POST /api/analytics/event`（`do_POST` 内）：公开埋点入口，**不走 CSRF**
   （sendBeacon 带不了自定义头），但必须限流（复用 auth_attempts 思路按 IP
   哈希计数，如 120/分钟）且只接受小 body（如 ≤4KB）：
   `analytics.record_event(d.get('event'), slug=d.get('slug'), path=d.get('path'),
   referrer=self.headers.get('Referer'), ip=self.client_address[0],
   user_agent=self.headers.get('User-Agent'), props=d.get('props'), db=c)`，
   成功回 `{'ok': True}`，事件名非法回 400。
4. 可选：在模板下载/预览现有路由里服务端直记 `template_download` /
   `template_view`（比前端埋点可靠）；前端页面可引入看板页同款
   `wtTrack(event, props)` 小函数发 `page_view/search`。
5. 可选：把 summary 补进 `app/openapi.py` 的 SPEC，并给 `purge_old`
   挂每日任务（保留 180 天）。

注意：接路由后 `analytics_events` 表在首次调用时自动建（幂等），
无需改迁移；若要纳入迁移体系，可把建表语句搬进 `app/db.py` 下一个 migration。
