# P4/P5 与此前不做清单落地（全部可选，零依赖默认不变）
- CLI/SDK/智能审计：tools/wt.py、sdk/python、scripts/smart_audit.py（docs/PHASE1.md）
- 数据看板埋点：app/analytics.py + /analytics + /api/analytics/*（隐私哈希）
- 82套各写后端：scripts/gen_backends.py → backends/<slug>/（docs/PHASE2.md）
- PostgreSQL/Redis/微服务/重ORM：app/pg.py、app/cache.py、microservices/、app/orm.py（可选，2026-12-26 服务器真联调见 PHASE2）
- 强制OAuth：app/oauth.py + /auth/<provider> + FORCE_OAUTH=1（docs/OAUTH.md，未真实凭证实测）
- Node工具链：node/ 零依赖 CLI+build+test
- Pages重构：scripts/build_pages.py 生成 dist（首页/看板/模板库/文档/404/sitemap）
