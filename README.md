# 完整网站模板
前后端完整：前台（首页/列表/详情）+ 管理后台（logo/导航/页脚/主题色/字体/图片尺寸/间距全维度）+ 拖拽页面编辑器 + SQLite + REST API。零依赖，Python 3 标准库。

## 启动
```bash
cd website-template
python3 server.py        # http://127.0.0.1:8899
```
- 前台 `/`，列表 `/list`，详情 `/post/<id>`
- 后台 `/admin`：改设置保存即时生效（CSS 变量注入，无需编译）
- 编辑器 `/editor`：区块拖拽排序、增删、属性面板，保存写回页面 JSON schema
- API：`/api/settings` `/api/pages/home` `/api/posts` `/api/impact?node=theme.primary` `/api/publish` `/api/versions`

## 数据流：即时 vs 编译
即时生效：logo/导航/页脚/主题/字体/间距/页面结构/文章——存 SQLite，前台每次请求读取渲染。
需编译部署：新增区块类型、改渲染器代码、改表结构（迁移脚本）、换框架。

## 生产级功能（v2）
- 登录鉴权：默认账号 `admin` / 密码 `admin123`（首次启动可用环境变量 `ADMIN_PASSWORD` 指定）。**上线前务必改密**（后台登录后 POST /api/password，或删 data/site.db 用 ADMIN_PASSWORD 重建）。密码 PBKDF2 哈希存储，session cookie HttpOnly 7 天。后台/编辑器/API 写操作未登录返回 401/跳转登录。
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
写操作需登录+CSRF（前端 csrf.js 自动带）；RBAC admin/editor/viewer。
测试：python3 -m unittest discover -s tests -v（13 项）

## 用户注册分级（七级，纯免费）

游客 → 注册用户 → 活跃会员（积分≥100 自动）→ 贡献者（投稿审核通过）→ 编辑 → 管理员 → 超级管理员。
演示页 `/roles`，规格 [docs/USER_ROLES.md](docs/USER_ROLES.md)；16 阶段路线图对照 [docs/ROADMAP_16_STAGES.md](docs/ROADMAP_16_STAGES.md)；15 方面规范 [docs/SPEC_15.md](docs/SPEC_15.md)；API [docs/API.md](docs/API.md)；PRD [docs/PRD.md](docs/PRD.md)；隐私页 `/privacy`。

## 在 GitHub 上测试

- 在线预览（已发布）：https://curzydj8.github.io/website-template/
  这是静态导出前台（首页/列表/详情），由 `gh-pages` 分支经 GitHub Pages 发布。
  GitHub Pages 不能运行 Python 后端，所以后台 `/admin`、编辑器 `/editor`、
  SQLite 和 REST API 不在 Pages 上运行。
- 自动测试（需启用一次）：仓库里备好了工作流模板
  `docs/github-actions-test-and-pages.yml`。在 GitHub 网页打开仓库，
  Add file -> Create new file，文件名填 `.github/workflows/test-and-pages.yml`，
  把模板内容粘贴提交。之后每次 push 到 `main` 或提交 Pull Request，
  Actions 会运行 `python3 -m unittest discover -s tests -v` 并重新发布 Pages 预览；
  在仓库 **Actions** 页看结果，绿色对勾表示 13 项测试通过，也可手动 Run workflow。
  （当前 API 凭证只有 repo 权限、没有 workflow 权限，所以这一步需在网页手动完成，
  或给凭证加 workflow 权限后由脚本推送。）
- 更新静态预览（未启用 Actions 时）：本地运行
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
