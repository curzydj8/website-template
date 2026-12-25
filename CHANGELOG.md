# Changelog

## 2026-12-25 Batch3：全栈 3 样板 + OpenAPI + SMTP 可选

- 3 套可运行全栈样板 `samples/`（共享 `common.py` 小框架，零第三方依赖）：企业官网 corp-site（服务/案例/线索表单入库/管理员处理线索，:8901）、内容社区 community（注册/发帖/评论/点赞/越权删除 403/管理员隐藏，:8902）、作品资源库 resource-library（目录搜索筛选/收藏/评分/下载计数/投稿审核上架，:8903）。`tests/test_samples.py` 子进程真启动实测核心流程。
- OpenAPI 3.1：`app/openapi.py` 规格 51 个路径，`GET /api/openapi.json` + `GET /api/docs` 接口列表页（无外部依赖），`docs/openapi.json` 导出并由 CI `scripts/dump_openapi.py --check` 校验同步。
- SMTP 可选模块 `app/mailer.py`（环境变量配置，未配不影响任何功能）：找回密码全链路（`POST /api/password/forgot` 防枚举+限速、一次性令牌只存哈希 30 分钟、`POST /api/password/reset` 重置后旧会话全失效、`/reset-password` 页面，迁移 v6）、注册欢迎信、`GET /api/mail/status`（editor+，不含密钥）、发送结果记 `mail_log`。本地无 SMTP 时 `SITE_DEV_MAIL=1` 终端可见（生产勿开）。
- 测试 25 → 36 项（主线 30 + 样板 6）全绿；ROADMAP/SPEC_15/API.md/README 同步。

## 2026-12-25 Batch2：质量实测 + 审计修复

- 质量实测真跑（scripts/quality_audit.mjs，报告 templates/QUALITY.md）：82 模板 × 7 视口断点 574/574 通过（修 5 个侧栏模板横向溢出）；axe 全量 82/82 零 violations（修 label 不一致 410 节点、对比度 369 节点）；Lighthouse 12 大类代表 accessibility/seo/best-practices 全 100（performance 本机抖动，报告保留实测）。质量分三维（规则/实测/业务），业务分未测如实标注。
- 审计修复：普通 admin 不能降级/重置 super_admin；审计类接口改 audit.read（editor+）、posts?all 限 content.update、cache 限 editor+、DELETE 改 content.delete；收藏取消扣回积分防刷；seed 不再每次启动强制升 super；改密验旧密码+强度+吊销其他 session（改密页加当前密码字段）。测试 19 → 25 项全绿。
- 文档对齐代码：测试数口径、API.md 补全接口、ROADMAP/SPEC_15 过期项、STACK 七级；download/beta 明示免费直链、矩阵非服务端门控。

## 2026-12-25 Batch1：强制改密 + 备份恢复 + Docker/CI

- 默认 admin 首次强制改密（迁移 v5 `must_change_password`）：未设 `ADMIN_PASSWORD` 用默认密码建号、或已有库 admin 仍为默认密码时置位；未改密不能进 `/admin`、`/editor`（302 到 `/change-password`），写操作与后台数据接口 403 `must_change_password`，只放行改密/登出/`/api/me`/`/api/csrf`；新密码 ≥8 位含字母数字且不能是默认密码。管理员建号可带 `mustChangePassword: true` 给临时密码账号同样强制。
- SQLite 备份恢复：`scripts/backup_db.py`（在线备份 + sha256 + `--keep` 轮转）、`scripts/restore_db.py`（校验 sha256/完整性/必需表、覆盖前自动 `pre-restore` 备份、原子替换）；迁移前自动备份 `pre-migration-v<旧>-to-v<新>-*.db`，备份失败中止迁移。已用真实库完成备份→恢复演练与 v4→v5 升级演练。
- Docker：`Dockerfile`（python:3.12-slim、非 root、`/api/health` HEALTHCHECK）+ `docker-compose.yml`（只绑本机、只读根、cap_drop ALL、数据卷）+ `.dockerignore`；server 新增 `HOST` 环境变量（容器内 0.0.0.0，本地默认 127.0.0.1 不变）。
- CI 已启用：`.github/workflows/test-and-pages.yml` 在仓库中并跑绿（`docs/github-actions-test-and-pages.yml` 为同内容副本），含 unittest、备份恢复演练、Docker build/健康检查/强制改密断言、validate/accept 模板验收。测试 16 → 19 项全绿（2026-12-25 Batch1 后口径，Batch2 后还会变）。
- 交付标注与下载完整性：每模板 `delivery` 字段如实标注 backendStatus/authMode/formMode/requiresServer/browserTested；`templates/downloads/SHA256SUMS.txt` 82 个 ZIP 的 SHA-256 清单，catalog 每条含 `downloadSha256`/`downloadBytes`，accept 脚本逐包核对哈希。

## 2026-12-25 注册分级合并到各个模板 v2.2

- 82 个模板每个合并七级注册分级（guest→user→member→contributor→editor→admin→super_admin）：等级卡片、权限矩阵、注册/登录入口、当前等级标识与等级预览切换，按模板类型适配权限文案（电商下单/博客投稿/后台报表等）。
- catalog/template.json 新增 authRoles 元数据与 auth-roles-7level 特性，ZIP 全部重建；validate/acceptance 新增分级检查。纯开源免费，无付费会员。
- 注入脚本 scripts/merge_roles.py 幂等可重跑。

## 2026-12-25 15 方面规范对照补齐

- 全站安全响应头（CSP/nosniff/X-Frame/Referrer/Permissions-Policy）、/privacy 隐私页。
- docs/SPEC_15.md 逐项对照、docs/API.md、docs/PRD.md。

## 2026-12-25 用户注册分级 + 16 阶段路线图

- 七级注册分级（guest/user/member/contributor/editor/admin/super_admin）：注册 API、积分升级、投稿审核、停用踢 session、后台用户管理、/roles 演示页；规格 docs/USER_ROLES.md（三家 API 咨询综合：Astra/AMD/Gemini）。
- 新增模板 auth-roles（注册分级权限），模板库 81 → 82。
- docs/ROADMAP_16_STAGES.md：P0–P15 逐阶段交付物/状态/证据/缺口。
- 纯开源免费（MIT），无收费项。

## 2026-12-25 内容完整度升级 v2.1（全部 81 个模板）

- 每模板补齐：关于我们、核心服务（逐项不同文案）、精选推荐（详情+咨询入口）、服务流程四步、客户评价、保障承诺、FAQ 6 条（按分类）、完整联系表单（意向选择+隐私同意+格式校验+aria-live）、多列页脚。
- 按 8 级内容基准分层：9 级以上加案例与数据，10 级以上加安全与集成。
- SEO：keywords/Twitter Card/robots/作者 + JSON-LD（WebSite+FAQPage+BreadcrumbList）；无障碍：导航锚点、表单 aria 标注、焦点态。
- validate 新增内容完整度检查，81 模板 fails=0；acceptance fails=0。

## 2026-12-25 集成下一批 21 个模板（60 → 81）

- 新增农业、新能源汽车、餐饮外卖、托育早教、建筑装修、联合办公、养老康养、博物馆展览、时尚杂志、游戏工作室、家居软装、招聘求职、知识付费、本地生活、物流货运、二手市集、独立音乐人、摄影图库、播客、体育俱乐部、视频频道。
- 每模板独立差异化设计（72 种版式原型、81 套唯一配色）、template.json 元数据、多级分类（一级 12 → 二级 34 → 三级模板）、ZIP 下载、三端缩略图（SVG + PNG 实拍）。
- validate + acceptance 验收 fails=0；纯开源免费（MIT）。

## 2026-12-25 差异化重设计 + 第 1/2/3 批完善

- 差异化重设计 v2.0：参考 crozz.me/globalhub 各类官网的风格方向（只借风格、不复制），60 个模板 51 种版式原型、60 套唯一配色，同类模板原型互不相同；每模板独特字体/圆角/标志字/动效。
- 第 1 批：每模板 ZIP 下载（免费）、三端 SVG 缩略图 + 真机 PNG 截图缩略图、隐私本地埋点（localStorage，不上传）。
- 第 2 批：验收流水线 scripts/accept_templates.py（唯一性/对比度/体积/无外部引用硬指标，报告 templates/ACCEPTANCE.md）、12 个类目 Hub 页、crozz.me 百科导流链接。
- 第 3 批：扩产 51 → 60 个模板（游戏/音乐/汽车/家居/少儿/数码/外卖/露营/数据分析 SaaS）、反馈表单 + 星级评分（本地 + GitHub Issue）。
- 纯开源不收费（MIT），变现计划作废。


## [1.1.0] - 2026-12-25
### Added
- 模板库升级：36 → 51 个模板，新增工具页（即将上线/404/登录/登录弹窗/状态页）、
  等待名单、创作者周刊、技术博客、开发者作品集、Web3、营销机构、政务门户、
  社区论坛、新闻门户、SaaS 定价页。
- 多级分类（一级 12 大类 → 二级 21 类 → 三级模板）与精细化管理：
  catalog schema v2（taxonomy/同义词/标签/版本/质量分级）、每模板 template.json。
- 索引页：同义词搜索、多维筛选、质量分排序、收藏、对比、深色模式。
- 每模板细节落地：深色模式、中英切换、SEO JSON-LD/OG、无障碍、打印样式、
  Cookie 同意、表单校验与蜜罐。
- `scripts/validate_templates.py` 逐模板验收（完整/清晰/专业）。
- 三端同步：桌面/平板/手机断点适配，`templates/preview.html` 三端尺寸切换预览。
- 五层组织与细分：前端/后端/数据库/管理后台/部署运维，元数据与 STACK.md 按细分标注。
- 细分再下钻：完整多级分类树 TAXONOMY.md + catalog taxonomyTree/detail 最细粒度标注。
- 内容层级：正常 8 级基准，复杂更多（后台 11/电商·SaaS 10），简单更少（工具 6/落地·作品集 7）。
### Fixed
- 3 处生成文案乱码。
