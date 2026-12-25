# Changelog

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
