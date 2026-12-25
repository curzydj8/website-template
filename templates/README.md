# 开源模板库（原创）

82 个原创网站模板，多级分类管理：一级 12 大类（SaaS 官网、博客资讯、
电商独立站、个人作品集、后台控制台、营销官网、营销落地页、工具状态页、
文档帮助、行业服务站、政务门户、社区门户）→ 二级 34 类 → 三级具体模板。

- 在线预览：https://curzydj8.github.io/website-template/templates/
  索引页支持同义词搜索、一/二/三级与版式筛选、质量分排序、收藏、对比、深色模式。
  每模板三端同步（桌面 >1024 / 平板 641-1024 / 手机 ≤640），
  `preview.html?slug=<slug>` 可切换桌面 1280 / 平板 820 / 手机 390 查看。
- 五层组织：前端（页面/组件/样式/交互）、后端（API/鉴权/业务/任务）、
  数据库（表结构/索引/迁移/备份）、管理后台（用户/内容/数据/设置）、
  部署运维（构建/发布/监控/日志/回滚）；每模板 template.json 的 layers
  按细分标注，fullstack 模板五层齐全、纯前端标注可选方案，详见 `STACK.md`。
- 每个模板是独立单文件 `templates/<slug>/index.html`（内联 CSS/JS，
  无外部依赖、无外部图片），同目录 `template.json` 为元数据
  （多级分类、标签、版本、质量分级、特性、兼容性）。
- `catalog.json` 为机器可读总目录（schema v2，含 taxonomy 与同义词表）。
- 每个模板内置：深色模式、中英切换、SEO JSON-LD/OG、无障碍跳过链接与焦点态、
  打印样式、Cookie 同意、表单校验与蜜罐防垃圾、响应式断点。
- 重新生成：`python3 scripts/build_templates.py`
- 逐模板验收：`python3 scripts/validate_templates.py`
  （完整性/清晰度/专业度检查，任一失败退出码非 0）

## 原创与许可

全部模板为本仓库原创实现，文案、视觉与代码均为自有，以 MIT 许可发布
（见仓库根目录 LICENSE），可自由使用、修改与商用，保留许可声明即可。
开发前仅参考了公开模板市场的分类与功能覆盖面（行业分类、常见区块与
功能清单），未复制任何开源或收费模板的代码、文案与素材。

- 内容层级：正常 8 级为基准，复杂类型更多（电商/SaaS 10 级、后台 11 级、
  法律金融/社区/政务 9 级），简单类型更少（工具页 6 级、落地页/作品集 7 级）；
  每模板 catalog 的 contentLevels 标注层级与完整度，detail 按组件变体等最细粒度标注。
- 完整多级分类树见 `TAXONOMY.md`。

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

## 模块按需裁剪（Batch4）

每个模板分必需模块（hero/services/contact + 行业必需，如电商 items、政务 faq）与可选模块
（about/items/process/reviews/guarantee/cases/security/faq/roles/stack/cookie）。
导出时可关非必要区块，必需模块拒绝关闭，导航死链同步去掉：

```bash
python3 scripts/trim_template.py --list saas-ai
python3 scripts/trim_template.py saas-ai --without roles,reviews,cookie --out /tmp/saas.zip
python3 scripts/trim_template.py saas-ai --only-core --out /tmp/saas-core.zip
```

catalog.json / template.json 的 `modules` 字段标注每模板 required/optional。
