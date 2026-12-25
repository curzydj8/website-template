# 模板质量实测报告（Batch2）

- 生成时间：2026-12-25T10:49:42.302Z ~ 2026-12-25T10:52:30.912Z
- 环境：node v24.22.1；Chromium HeadlessChrome/161.0.8219.4；axe-core 4.14.1；lighthouse 13.9.1
- 范围：82 模板 × 7 视口宽度（390/640/641/820/1024/1025/1280） = 574 组合；axe 全量（桌面 1280）；Lighthouse 12 大类各 1 代表
- 复跑：`node scripts/quality_audit.mjs`（axe/lighthouse 需装到 /tmp/qa-tools 或 $QA_TOOLS，见脚本头注释）
- 原始数据：templates/quality.json

## 1. 断点实测（574 组合）

判据（每组合 file:// 加载）：无横向溢出（scrollWidth ≤ clientWidth+1）、导航可见（可见 nav/aside 内链接或菜单按钮）、无控制台错误/未捕获异常。三项全过才算通过。

- 通过 574/574，失败 0
- 失败构成：横向溢出 0，导航不可见 0，控制台错误 0，加载失败 0（一组合可多因）

失败清单：无。

## 2. axe 无障碍（全量，桌面 1280）

- 零 violations 模板：82/82
- violations 规则实例按 impact：critical 0，serious 0，moderate 0，minor 0
- 受影响节点按 impact：critical 0，serious 0，moderate 0，minor 0

| 规则 | impact | 涉及模板数 | 节点总数 | 说明 |
|---|---|---|---|---|

## 3. Lighthouse（12 大类代表）

设置：Lighthouse default (mobile emulation, simulated throttling), categories performance/accessibility/seo/best-practices, local static HTTP server

| 大类 | 代表模板 | performance | accessibility | seo | best-practices |
|---|---|---|---|---|---|
| 营销官网 | corp-consulting | 100 | 100 | 100 | 100 |
| 博客资讯 | blog-personal | 100 | 100 | 100 | 100 |
| 电商独立站 | shop-fashion | 100 | 100 | 100 | 100 |
| 个人作品集 | portfolio-designer | 56 | 100 | 100 | 100 |
| 营销落地页 | landing-saas | 100 | 100 | 100 | 100 |
| 后台控制台 | admin-analytics | 100 | 100 | 100 | 100 |
| 文档帮助 | docs-dev | 100 | 100 | 100 | 100 |
| 行业服务站 | restaurant-bistro | 100 | 100 | 100 | 100 |
| SaaS 官网 | saas-ai | 100 | 100 | 100 | 100 |
| 工具状态页 | utility-coming-soon | 100 | 100 | 100 | 100 |
| 政务门户 | gov-portal | 100 | 100 | 100 | 100 |
| 社区门户 | community-forum | 100 | 100 | 100 | 100 |

## 4. 质量三维分（每模板）

- 规则分：catalog.json 现有 metrics.qualityScore（静态规则分，原样引用，本轮未重算、未改 catalog）。
- 实测分：本轮实测 = 0.5×断点分（7 组合通过率×100）+ 0.5×axe 分（100 − Σ violations 规则权重 critical15/serious8/moderate3/minor1，下限 0）。Lighthouse 只测 12 代表，不计入每模板实测分。
- 业务分：无业务/转化数据，未测（不冒充）。

| 模板 | 大类 | 规则分 | 断点分 | axe 分 | 实测分 | 业务分 |
|---|---|---|---|---|---|---|
| corp-consulting | 营销官网 | 92 | 100 | 100 | 100 | 未测 |
| corp-manufacturing | 营销官网 | 93 | 100 | 100 | 100 | 未测 |
| blog-personal | 博客资讯 | 92 | 100 | 100 | 100 | 未测 |
| blog-magazine | 博客资讯 | 92 | 100 | 100 | 100 | 未测 |
| shop-fashion | 电商独立站 | 93 | 100 | 100 | 100 | 未测 |
| shop-grocery | 电商独立站 | 92 | 100 | 100 | 100 | 未测 |
| portfolio-designer | 个人作品集 | 91 | 100 | 100 | 100 | 未测 |
| portfolio-photographer | 个人作品集 | 91 | 100 | 100 | 100 | 未测 |
| landing-saas | 营销落地页 | 91 | 100 | 100 | 100 | 未测 |
| landing-app | 营销落地页 | 91 | 100 | 100 | 100 | 未测 |
| admin-analytics | 后台控制台 | 93 | 100 | 100 | 100 | 未测 |
| admin-crm | 后台控制台 | 93 | 100 | 100 | 100 | 未测 |
| docs-dev | 文档帮助 | 93 | 100 | 100 | 100 | 未测 |
| docs-help | 文档帮助 | 91 | 100 | 100 | 100 | 未测 |
| restaurant-bistro | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| restaurant-cafe | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| edu-courses | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| edu-school | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| medical-clinic | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| medical-dental | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| estate-agency | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| estate-rental | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| event-conference | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| event-wedding | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| saas-ai | SaaS 官网 | 91 | 100 | 100 | 100 | 未测 |
| saas-finance | SaaS 官网 | 91 | 100 | 100 | 100 | 未测 |
| travel-hotel | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| travel-agency | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| fitness-gym | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| beauty-salon | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| pet-service | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| nonprofit-charity | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| pet-clinic | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| nonprofit-volunteer | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| legal-lawfirm | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| finance-advisor | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| utility-coming-soon | 工具状态页 | 91 | 100 | 100 | 100 | 未测 |
| utility-404 | 工具状态页 | 91 | 100 | 100 | 100 | 未测 |
| auth-login | 工具状态页 | 92 | 100 | 100 | 100 | 未测 |
| auth-modal | 工具状态页 | 91 | 100 | 100 | 100 | 未测 |
| saas-status | 工具状态页 | 93 | 100 | 100 | 100 | 未测 |
| landing-waitlist | 营销落地页 | 91 | 100 | 100 | 100 | 未测 |
| creator-newsletter | 博客资讯 | 92 | 100 | 100 | 100 | 未测 |
| blog-tech | 博客资讯 | 92 | 100 | 100 | 100 | 未测 |
| portfolio-developer | 个人作品集 | 93 | 100 | 100 | 100 | 未测 |
| crypto-web3 | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| marketing-agency | 营销官网 | 93 | 100 | 100 | 100 | 未测 |
| gov-portal | 政务门户 | 92 | 100 | 100 | 100 | 未测 |
| community-forum | 社区门户 | 93 | 100 | 100 | 100 | 未测 |
| news-portal | 博客资讯 | 92 | 100 | 100 | 100 | 未测 |
| saas-pricing | SaaS 官网 | 91 | 100 | 100 | 100 | 未测 |
| game-indie | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| music-band | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| auto-dealer | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| home-interior | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| kids-edu | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| shop-digital | 电商独立站 | 93 | 100 | 100 | 100 | 未测 |
| food-delivery | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| travel-camp | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| saas-analytics | SaaS 官网 | 91 | 100 | 100 | 100 | 未测 |
| agriculture | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| auto-dealer-ev | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| catering-delivery | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| childcare | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| construction | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| coworking | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| elder-care | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| exhibition | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| fashion-magazine | 博客资讯 | 92 | 100 | 100 | 100 | 未测 |
| game-studio | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| home-soft | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| jobs-board | 行业服务站 | 93 | 100 | 100 | 100 | 未测 |
| knowledge-pay | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| local-life | 社区门户 | 93 | 100 | 100 | 100 | 未测 |
| logistics | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| marketplace-used | 电商独立站 | 93 | 100 | 100 | 100 | 未测 |
| music-artist | 行业服务站 | 92 | 100 | 100 | 100 | 未测 |
| photo-gallery | 个人作品集 | 91 | 100 | 100 | 100 | 未测 |
| podcast | 博客资讯 | 91 | 100 | 100 | 100 | 未测 |
| sports-club | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| video-channel | 行业服务站 | 91 | 100 | 100 | 100 | 未测 |
| auth-roles | 工具状态页 | 92 | 100 | 100 | 100 | 未测 |

## 5. 未测项

- 业务分（全部模板）：无业务/转化数据，未测
- Lighthouse 非代表模板（其余 70 个）：本轮只测 12 大类代表，未测
- 真实设备/真实浏览器矩阵（Safari/Firefox/真机触控）：本轮仅 headless Chromium，未测
