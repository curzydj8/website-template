# 完整网站模板
前后端完整：前台（首页/列表/详情）+ 管理后台（logo/导航/页脚/主题色/字体/图片尺寸/间距全维度）+ 拖拽页面编辑器 + SQLite + REST API。零依赖，Python 3 标准库。

## 启动
```bash
cd website-template
python3 server.py        # http://127.0.0.1:8899
# API 文档: /api/docs (OpenAPI 3.1: /api/openapi.json)
# 3 套可运行全栈样板(企业官网/内容社区/作品资源库): 见 samples/README.md
# SMTP 可选: 配 SMTP_HOST 等环境变量后找回密码真发邮件, 见 docs/API.md
```
- 前台 `/`，列表 `/list`，详情 `/post/<id>`
- 后台 `/admin`：改设置保存即时生效（CSS 变量注入，无需编译）
- 编辑器 `/editor`：区块拖拽排序、增删、属性面板，保存写回页面 JSON schema
- API：`/api/settings` `/api/pages/home` `/api/posts` `/api/impact?node=theme.primary` `/api/publish` `/api/versions`

## 数据流：即时 vs 编译
即时生效：logo/导航/页脚/主题/字体/间距/页面结构/文章——存 SQLite，前台每次请求读取渲染。
需编译部署：新增区块类型、改渲染器代码、改表结构（迁移脚本）、换框架。

## 生产级功能（v2）
- 登录鉴权：默认账号 `admin` / 密码 `admin123`（首次启动可用环境变量 `ADMIN_PASSWORD` 指定自设密码，设了不强制改密）。**未设 ADMIN_PASSWORD 时首次登录强制改密**：未改密不能进 `/admin`、`/editor`（自动跳 `/change-password`），所有写操作与后台数据接口返回 403 `must_change_password`，只放行改密/登出；新密码需 ≥8 位含字母数字且不能是默认密码。已有库升级时若 admin 仍是默认密码，同样自动置强制改密。密码 PBKDF2 哈希存储，session cookie HttpOnly 7 天。后台/编辑器/API 写操作未登录返回 401/跳转登录。
- 备份恢复：`python3 scripts/backup_db.py --keep 14`（SQLite 在线备份 + sha256 校验文件，轮转保留 14 份）；`python3 scripts/restore_db.py backups/site-<时间>.db --yes`（校验 sha256/完整性/必需表，覆盖前自动备份现库为 `pre-restore-*.db`，恢复后重启服务）。**数据库迁移前自动备份**到 `backups/pre-migration-v<旧>-to-v<新>-<时间>.db`，备份失败中止迁移（`SITE_SKIP_MIGRATION_BACKUP=1` 可跳过，慎用）。备份目录可用 `SITE_BACKUP_DIR` 指定。
- Docker：`docker compose up -d --build` → http://127.0.0.1:8899（非 root、只读根文件系统、数据卷持久化 data/uploads/backups、`/api/health` 健康检查；默认只绑本机，对外请走反代）。也可 `docker build -t website-template . && docker run -p 127.0.0.1:8899:8899 website-template`。
- 图片上传：后台 logo/封面上传到 `uploads/`，限图片类型（扩展名+文件头校验）与 5MB。
- 组件级拖拽：编辑器区块内组件拖拽排序/增删，属性面板改文字/颜色/字号/间距/图片尺寸。
- 版本历史：发布快照列表、一键回滚（设置+页面+文章）。
- 静态化导出：后台一键导出 `dist/`（index/list/post-*.html，内联 CSS，可独立打开/部署静态托管）。
- 依赖图：`/api/impact?node=theme.primary` 细到区块级（affectedBlocks）。

## v3 升级（12 阶段，见 docs/UPGRADE_REPORT.md）
分层 app/db.py（迁移管理器 v1-3、四版本、乐观锁）app/domain.py（组件定义/属性Schema/
三层设计令牌/配置继承/依赖图环检）app/render.py（错误隔离/指纹缓存/组件构建/静态发布）。
新 API：/api/health /api/selfcheck /api/tokens /api/config/resolved /api/deps /api/changes
/api/audit /api/events /api/users /api/backup /api/components/<name>/build /api/pages/home/draft
写操作需登录+CSRF（前端 csrf.js 自动带）；RBAC 七级注册分级（guest/user/member/contributor/editor/admin/super_admin，viewer 为旧版兼容）。
测试：python3 -m unittest discover -s tests -v（25 项，2026-12-25 Batch2 后口径，以 tests/test_template.py 实际方法数为准）

## 用户注册分级（七级，纯免费）

游客 → 注册用户 → 活跃会员（积分≥100 自动）→ 贡献者（投稿审核通过）→ 编辑 → 管理员 → 超级管理员。
演示页 `/roles`，规格 [docs/USER_ROLES.md](docs/USER_ROLES.md)；16 阶段路线图对照 [docs/ROADMAP_16_STAGES.md](docs/ROADMAP_16_STAGES.md)；15 方面规范 [docs/SPEC_15.md](docs/SPEC_15.md)；API [docs/API.md](docs/API.md)；PRD [docs/PRD.md](docs/PRD.md)；隐私页 `/privacy`。

## 在 GitHub 上测试

- 在线预览（已发布）：https://curzydj8.github.io/website-template/
  这是静态导出前台（首页/列表/详情），由 `gh-pages` 分支经 GitHub Pages 发布。
  GitHub Pages 不能运行 Python 后端，所以后台 `/admin`、编辑器 `/editor`、
  SQLite 和 REST API 不在 Pages 上运行。
- 自动测试（CI 已启用）：`.github/workflows/test-and-pages.yml` 已在仓库中
  并跑绿（`docs/github-actions-test-and-pages.yml` 为同内容副本）。每次 push
  到 `main` 或提交 Pull Request，Actions 运行
  `python3 -m unittest discover -s tests -v`（25 项，2026-12-25 Batch2 后口径）、
  备份恢复演练、Docker build + 健康检查 + 默认 admin 强制改密断言、
  `scripts/validate_templates.py` 与 `scripts/accept_templates.py` 模板验收；
  在仓库 **Actions** 页看结果，也可手动 Run workflow。注意该工作流只跑
  测试与验收，不发布 Pages 预览。
- 更新静态预览：本地运行
  `BASE_URL=https://curzydj8.github.io/website-template python3 scripts/export_static.py`，
  把生成的 `dist/` 内容推到 `gh-pages` 分支根目录，Pages 会自动重新发布。
- 本地完整测试（后台/编辑器/API）：克隆仓库后运行 `python3 server.py`，
  打开 http://127.0.0.1:8899 ，后台 http://127.0.0.1:8899/admin ，
  编辑器 http://127.0.0.1:8899/editor 。默认账号 admin / admin123，上线前务必改密。

## 开源模板库（82 个原创模板）

`templates/` 下有 82 个原创网站模板，多级分类（一级 12 大类 → 二级 34 类
→ 三级模板），全部原创实现、MIT 许可。每模板带 `template.json` 元数据
（分类/标签/版本/质量分级），`catalog.json` 为 schema v2 总目录。

- 在线预览（同义词搜索、多维筛选、收藏对比）：https://curzydj8.github.io/website-template/templates/
- 每个模板为独立单文件 HTML，复制文件夹即可用；说明见 `templates/README.md`
- 重新生成：`python3 scripts/build_templates.py`；验收：`python3 scripts/validate_templates.py`
- 下载权限：纯开源免费，82 个 ZIP 为**免费直链下载**，游客无需登录即可下载。
  权限矩阵中的 `template.download`（user+）/ `template.beta`（member+）只是
  七级分级的规格标注，**不是服务端门控**，不拦截直链下载；分级只用于
  收藏/评分/投稿/评论等站内互动与荣誉升级（见 docs/USER_ROLES.md）。

<!-- delivery-labels -->
## 交付能力标注（每个模板如实标注，不夸大）

每个模板的 `template.json` / `catalog.json` 含 `delivery` 字段，索引页卡片、
ZIP 内 README 同步显示徽章：

| 字段 | 取值 | 含义 |
|---|---|---|
| `backendStatus` | `frontend-only` | 纯前端单文件，后端可选、需自行接入 |
| `backendStatus` | `spec-only` | 五层（后端/数据库/后台/部署）规格已标注，但 ZIP 内**没有可运行的服务端代码** |
| `authMode` | `local-demo` | 七级权限矩阵与注册/登录表单为前端演示，不创建真实账号/会话；正式环境需自接后端 |
| `formMode` | `local-demo` | 联系表单只做本地校验（蜜罐+隐私同意）与成功态演示，**不发送到任何服务器** |
| `requiresServer` | `false` | 解压后直接打开 `index.html`（file://）或放任意静态托管即可；接真实表单/账号时才需服务器 |
| `browserTested` | `true` | 已把 ZIP 解压后用无头 Chromium 以 file:// 打开实测（主题/语言/筛选/表单/注册交互，控制台零报错），见 `templates/ZIP_ACCEPTANCE.md` |

下载完整性：`templates/downloads/SHA256SUMS.txt` 为 82 个 ZIP 的 SHA-256
校验清单（`sha256sum -c SHA256SUMS.txt`），`catalog.json` 每条另含
`downloadSha256` / `downloadBytes`。ZIP 内含完整 MIT 许可文本（LICENSE）。
<!-- /delivery-labels -->
