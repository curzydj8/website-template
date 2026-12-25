# 五层构成说明（前端 / 后端 / 数据库 / 管理后台 / 部署运维）

每个模板的 `template.json` 含 `layers` 字段标注五层构成；
`type=fullstack` 的模板五层齐全（前端页面 + 后端 API 规格 + 数据库结构 +
管理后台规格 + 部署运维说明），`type=frontend` 的纯前端模板标注其余层可选方案。

## 1. 前端 Frontend
单文件 HTML（内联 CSS/JS），三端同步响应式：桌面 >1024px、平板 641-1024px、
手机 ≤640px。预览页 `preview.html?slug=<slug>` 可切换三端尺寸查看。
- 页面：首页/列表/详情/联系（单页分区，锚点导航）
- 组件：导航、Hero、服务/商品卡片、FAQ、联系表单、页脚、Cookie 提示
- 样式：CSS 变量主题、深色模式、打印样式、焦点态、无障碍跳过链接
- 交互：分类筛选、深色切换、中英切换、表单校验与蜜罐防垃圾

## 2. 后端 Backend（fullstack 规格）
REST API（零依赖 Python 或任意框架实现）：
- `GET /api/items` 列表（分页/筛选）、`GET /api/items/<id>` 详情
- `POST /api/inquiries` 表单提交（蜜罐字段校验、限流）
- `POST /api/auth/login` 登录（PBKDF2 哈希、HttpOnly session）
- 写操作需登录 + CSRF；RBAC：admin / editor / viewer
- 鉴权：PBKDF2 密码哈希、HttpOnly session、登录限流
- 业务：内容/订单/咨询的状态流转与校验
- 任务：定时备份、通知发送、数据导出等后台任务

## 3. 数据库 Database
SQLite 起步（可迁 PostgreSQL），核心表按分类见各模板 template.json：
users、contents/items、inquiries/orders、audit_log。
- 表结构：主键、状态字段、created_at/updated_at 审计字段
- 索引：状态与创建时间组合索引，查询字段按需加索引
- 迁移：版本化迁移脚本，可重复执行、带回滚说明
- 备份：定时 .backup 或逻辑导出，异地留存并定期恢复演练

## 4. 管理后台 Admin
复用本仓库后台：`/admin` 改设置即时生效、`/editor` 拖拽编辑、
版本历史与回滚、图片上传校验。默认账号上线前务必改密。
- 用户：账号、角色（admin/editor/viewer）、权限分配
- 内容：文章/页面编辑、组件拖拽、版本历史与回滚
- 数据：统计看板、订单/咨询处理、数据导出
- 设置：站点信息、主题色、导航、页脚等全维度设置

## 5. 部署运维 Deploy
- 纯前端模板：任意静态托管（GitHub Pages / Nginx / 对象存储）。
- 全栈：`python3 server.py` 或 Docker 容器 + Nginx 反代 + HTTPS。
- 构建：静态导出或镜像构建，产物带版本号
- 发布：GitHub Pages / 服务器同步，发布后逐页验 200
- 监控：`/api/health` 健康检查与可用性巡检
- 日志：访问、错误、审计日志分开留存
- 回滚：版本快照一键回滚（设置+页面+文章）
