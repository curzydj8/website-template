# 82 套模板专属后端

由 `python3 scripts/gen_backends.py` 从 `templates/catalog.json` 生成。
每套零依赖（Python 标准库 + SQLite），进目录设 `ADMIN_TOKEN` 即可启动，
接口见各目录 README。`data.db` 为运行时文件，不入库。

| 模板 | 品牌 | 分类 | 业务资源 |
|---|---|---|---|
| [corp-consulting](corp-consulting/README.md) | 衡策咨询 | 营销官网 / 企业站 / 咨询企业 | `/api/projects` |
| [corp-manufacturing](corp-manufacturing/README.md) | 澄屿制造 | 营销官网 / 企业站 / 制造企业 | `/api/projects` |
| [blog-personal](blog-personal/README.md) | 慢读手记 | 博客资讯 / 博客 / 个人博客 | `/api/articles` |
| [blog-magazine](blog-magazine/README.md) | 棱镜周刊 | 博客资讯 / 博客 / 杂志资讯 | `/api/articles` |
| [shop-fashion](shop-fashion/README.md) | 集盒选物 | 电商独立站 / 电商 / 时尚电商 | `/api/products` |
| [shop-grocery](shop-grocery/README.md) | 青禾市集 | 电商独立站 / 电商 / 生鲜电商 | `/api/products` |
| [portfolio-designer](portfolio-designer/README.md) | 方圆工作室 | 个人作品集 / 作品集 / 设计师作品集 | `/api/works` |
| [portfolio-photographer](portfolio-photographer/README.md) | 光影集 | 个人作品集 / 作品集 / 摄影作品集 | `/api/works` |
| [landing-saas](landing-saas/README.md) | 云启 Cloudrise | 营销落地页 / 落地页 / SaaS 落地页 | `/api/plans` |
| [landing-app](landing-app/README.md) | 步履 | 营销落地页 / 落地页 / App 落地页 | `/api/plans` |
| [admin-analytics](admin-analytics/README.md) | 数衡控制台 | 后台控制台 / 后台 / 数据后台 | `/api/records` |
| [admin-crm](admin-crm/README.md) | 客达 CRM | 后台控制台 / 后台 / CRM 后台 | `/api/records` |
| [docs-dev](docs-dev/README.md) | DevDocs 示例 | 文档帮助 / 文档 / 开发文档 | `/api/documents` |
| [docs-help](docs-help/README.md) | 帮助中心 | 文档帮助 / 文档 / 帮助中心 | `/api/documents` |
| [restaurant-bistro](restaurant-bistro/README.md) | 江南小馆 | 行业服务站 / 餐厅 / 社区餐厅 | `/api/menu_items` |
| [restaurant-cafe](restaurant-cafe/README.md) | 山外咖啡 | 行业服务站 / 餐厅 / 咖啡馆 | `/api/menu_items` |
| [edu-courses](edu-courses/README.md) | 青禾课堂 | 行业服务站 / 教育 / 在线课程 | `/api/courses` |
| [edu-school](edu-school/README.md) | 明德学校 | 行业服务站 / 教育 / 学校官网 | `/api/courses` |
| [medical-clinic](medical-clinic/README.md) | 白塔诊所 | 行业服务站 / 医疗 / 诊所 | `/api/appointments` |
| [medical-dental](medical-dental/README.md) | 皓齿口腔 | 行业服务站 / 医疗 / 牙科 | `/api/appointments` |
| [estate-agency](estate-agency/README.md) | 安屿地产 | 行业服务站 / 房产 / 房产中介 | `/api/listings` |
| [estate-rental](estate-rental/README.md) | 栖迟公寓 | 行业服务站 / 房产 / 长租公寓 | `/api/listings` |
| [event-conference](event-conference/README.md) | 未来峰会 2027 | 行业服务站 / 活动 / 会议活动 | `/api/events` |
| [event-wedding](event-wedding/README.md) | 拾光婚礼 | 行业服务站 / 活动 / 婚庆活动 | `/api/events` |
| [saas-ai](saas-ai/README.md) | 智答 AI | SaaS 官网 / SaaS / AI 产品 | `/api/plans` |
| [saas-finance](saas-finance/README.md) | 账清云 | SaaS 官网 / SaaS / 财务 SaaS | `/api/plans` |
| [travel-hotel](travel-hotel/README.md) | 山外民宿 | 行业服务站 / 旅行酒店 / 民宿酒店 | `/api/rooms` |
| [travel-agency](travel-agency/README.md) | 远行假期 | 行业服务站 / 旅行酒店 / 旅行社 | `/api/tours` |
| [fitness-gym](fitness-gym/README.md) | 力场健身 | 行业服务站 / 健身美容 / 健身房 | `/api/classes` |
| [beauty-salon](beauty-salon/README.md) | 花间集 | 行业服务站 / 健身美容 / 美容沙龙 | `/api/services` |
| [pet-service](pet-service/README.md) | 毛球生活馆 | 行业服务站 / 宠物 / 宠物服务 | `/api/services` |
| [nonprofit-charity](nonprofit-charity/README.md) | 微光基金会 | 行业服务站 / 非营利 / 公益慈善 | `/api/projects` |
| [pet-clinic](pet-clinic/README.md) | 安宠动物医院 | 行业服务站 / 宠物 / 宠物医院 | `/api/appointments` |
| [nonprofit-volunteer](nonprofit-volunteer/README.md) | 城市守护者 | 行业服务站 / 非营利 / 志愿者组织 | `/api/projects` |
| [legal-lawfirm](legal-lawfirm/README.md) | 正衡律师事务所 | 行业服务站 / 法律金融 / 律所 | `/api/services` |
| [finance-advisor](finance-advisor/README.md) | 稳进财富 | 行业服务站 / 法律金融 / 理财顾问 | `/api/services` |
| [utility-coming-soon](utility-coming-soon/README.md) | 星尘工坊 | 工具状态页 / 工具页 / 即将上线 | `/api/notices` |
| [utility-404](utility-404/README.md) | 迷路站 | 工具状态页 / 工具页 / 404 错误页 | `/api/notices` |
| [auth-login](auth-login/README.md) | 云启账户 | 工具状态页 / 工具页 / 登录注册 | `/api/notices` |
| [auth-modal](auth-modal/README.md) | 浮层账户 | 工具状态页 / 工具页 / 登录弹窗 | `/api/notices` |
| [saas-status](saas-status/README.md) | 云启状态 | 工具状态页 / 工具页 / 服务状态页 | `/api/plans` |
| [landing-waitlist](landing-waitlist/README.md) | 回声 Echo | 营销落地页 / 落地页 / 等待名单 | `/api/plans` |
| [creator-newsletter](creator-newsletter/README.md) | 独立周刊 | 博客资讯 / 博客 / 创作者周刊 | `/api/articles` |
| [blog-tech](blog-tech/README.md) | 码农手记 | 博客资讯 / 博客 / 技术博客 | `/api/articles` |
| [portfolio-developer](portfolio-developer/README.md) | 林澈 · 全栈开发 | 个人作品集 / 作品集 / 开发者作品集 | `/api/works` |
| [crypto-web3](crypto-web3/README.md) | 链衡 Chain | 行业服务站 / 法律金融 / Web3 产品 | `/api/plans` |
| [marketing-agency](marketing-agency/README.md) | 增长工坊 | 营销官网 / 企业站 / 营销机构 | `/api/projects` |
| [gov-portal](gov-portal/README.md) | 临江市政务服务 | 政务门户 / 政务 / 政务门户 | `/api/services` |
| [community-forum](community-forum/README.md) | 邻里圈 | 社区门户 / 社区 / 社区论坛 | `/api/posts` |
| [news-portal](news-portal/README.md) | 江城新闻 | 博客资讯 / 博客 / 新闻门户 | `/api/articles` |
| [saas-pricing](saas-pricing/README.md) | 云启定价 | SaaS 官网 / SaaS / 定价页 | `/api/plans` |
| [game-indie](game-indie/README.md) | 像素原野 | 行业服务站 / 游戏 / 独立游戏 | `/api/works` |
| [music-band](music-band/README.md) | 夜航乐队 | 行业服务站 / 音乐 / 乐队官网 | `/api/works` |
| [auto-dealer](auto-dealer/README.md) | 驰远汽车 | 行业服务站 / 汽车 / 汽车经销 | `/api/vehicles` |
| [home-interior](home-interior/README.md) | 木白家居 | 行业服务站 / 家居 / 家居设计 | `/api/works` |
| [kids-edu](kids-edu/README.md) | 小芽成长 | 行业服务站 / 教育 / 少儿教育 | `/api/courses` |
| [shop-digital](shop-digital/README.md) | 极客数码 | 电商独立站 / 电商 / 数码商城 | `/api/products` |
| [food-delivery](food-delivery/README.md) | 快饭团 | 行业服务站 / 餐厅 / 外卖订餐 | `/api/menu_items` |
| [travel-camp](travel-camp/README.md) | 星野营地 | 行业服务站 / 旅行酒店 / 露营营地 | `/api/rooms` |
| [saas-analytics](saas-analytics/README.md) | 洞察云 | SaaS 官网 / SaaS / 数据分析 SaaS | `/api/plans` |
| [agriculture](agriculture/README.md) | 沃禾合作社 | 行业服务站 / 农业 / 现代农业 | `/api/projects` |
| [auto-dealer-ev](auto-dealer-ev/README.md) | 星驰汽车 | 行业服务站 / 汽车 / 新能源汽车 | `/api/vehicles` |
| [catering-delivery](catering-delivery/README.md) | 椒点山城 | 行业服务站 / 餐厅 / 餐饮外卖品牌 | `/api/menu_items` |
| [childcare](childcare/README.md) | 小树苗托育 | 行业服务站 / 教育 / 托育早教 | `/api/courses` |
| [construction](construction/README.md) | 筑工装饰 | 行业服务站 / 建筑装修 / 建筑装修 | `/api/projects` |
| [coworking](coworking/README.md) | 云港联合办公 | 行业服务站 / 办公空间 / 联合办公 | `/api/projects` |
| [elder-care](elder-care/README.md) | 松鹤康养中心 | 行业服务站 / 养老康养 / 养老康养 | `/api/appointments` |
| [exhibition](exhibition/README.md) | 屿光博物馆 | 行业服务站 / 文化展览 / 博物馆展览 | `/api/events` |
| [fashion-magazine](fashion-magazine/README.md) | MUZE 独立时尚志 | 博客资讯 / 博客 / 时尚杂志 | `/api/articles` |
| [game-studio](game-studio/README.md) | 纸鸢工作室 | 行业服务站 / 游戏 / 游戏工作室 | `/api/works` |
| [home-soft](home-soft/README.md) | 栖木家居 | 行业服务站 / 家居 / 家居软装 | `/api/works` |
| [jobs-board](jobs-board/README.md) | 职通车 | 行业服务站 / 招聘 / 招聘求职 | `/api/jobs` |
| [knowledge-pay](knowledge-pay/README.md) | 知涯专栏 | 行业服务站 / 教育 / 知识付费 | `/api/courses` |
| [local-life](local-life/README.md) | 邻里帮 | 社区门户 / 社区 / 本地生活 | `/api/posts` |
| [logistics](logistics/README.md) | 翼通物流 | 行业服务站 / 物流 / 物流货运 | `/api/shipments` |
| [marketplace-used](marketplace-used/README.md) | 闲置集市 | 电商独立站 / 电商 / 二手市集 | `/api/products` |
| [music-artist](music-artist/README.md) | 苏晚晴 | 行业服务站 / 音乐 / 独立音乐人 | `/api/works` |
| [photo-gallery](photo-gallery/README.md) | 拾光集 | 个人作品集 / 作品集 / 摄影图库 | `/api/works` |
| [podcast](podcast/README.md) | 声浪电台 | 博客资讯 / 博客 / 播客电台 | `/api/articles` |
| [sports-club](sports-club/README.md) | 锐驰体育俱乐部 | 行业服务站 / 体育 / 体育俱乐部 | `/api/classes` |
| [video-channel](video-channel/README.md) | 幕间视频 | 行业服务站 / 视频 / 视频频道 | `/api/articles` |
| [auth-roles](auth-roles/README.md) | 阶梯账户 | 工具状态页 / 工具页 / 注册分级权限 | `/api/notices` |
