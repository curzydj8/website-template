#!/usr/bin/env python3
"""Generate the original template library under templates/.

All templates are original work for this repository (MIT, see LICENSE).
External template sites were only consulted for category/feature coverage;
no code, copy, or assets were taken from them.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "templates")

# slug, category, name, brand, tagline, description, palette(bg,ink,accent,accent2),
# layout(0 split,1 center,2 dark,3 sidebar,4 magazine,5 bento), features, items, stats
T = [
 ("corp-consulting","企业站","咨询企业","衡策咨询","把复杂问题，拆成可执行的下一步","为成长型企业提供战略、运营与数字化咨询，陪跑到结果落地。",("#f7f5f0","#1c2430","#b3541e","#e8dcc8"),0,["战略诊断","运营陪跑","数字化落地"],[("增长诊断","2 周出报告","¥18,000 起"),("组织效能","季度陪跑","¥60,000 起"),("流程再造","全程驻场","面议"),("数据看板","4 周交付","¥35,000 起")],["120+ 客户","92% 续约","14 年经验"]),
 ("corp-manufacturing","企业站","制造企业","澄屿制造","精密制造，交付确定性","专注精密零部件与整机装配，服务新能源、医疗与工业自动化客户。",("#eef2f5","#14202b","#0f6f8f","#cfe3ea"),5,["精密加工","整机装配","质量追溯"],[("五轴加工中心","±0.005mm","产能充足"),("洁净装配线","万级洁净","可参观"),("检测实验室","三坐标+光谱","报告齐全"),("海外仓配","欧美双仓","7 天达")],["3 座工厂","ISO 9001","98.6% 准时率"]),
 ("blog-personal","博客","个人博客","慢读手记","慢慢读，认真写","记录技术、阅读与日常观察的个人博客，每周更新两篇。",("#fbf8f2","#2b2620","#8a5a2b","#ead9c2"),4,["专栏文章","阅读清单","周刊订阅"],[("把工具用顺手","效率","8 分钟"),("城市散步路线","生活","6 分钟"),("读完一本旧书","阅读","10 分钟"),("给新手的清单","技术","5 分钟")],["326 篇文章","1.2 万订阅","每周二更新"]),
 ("blog-magazine","博客","杂志资讯","棱镜周刊","一周大事，一次看清","科技、商业与文化的深度报道与数据图解。",("#ffffff","#111111","#c8102e","#f2e3e3"),4,["深度报道","数据图解","专题策划"],[("芯片供应链新局","科技","头条"),("县城咖啡馆热","商业","观察"),("非遗进校园","文化","专题"),("新能源车下乡","产业","调查")],["每日更新","48 位作者","12 个专栏"]),
 ("shop-fashion","电商","时尚电商","集盒选物","日常之物，认真挑选","小批量设计师服饰与生活用品，每周上新。",("#faf6f1","#241d18","#a03d2d","#ecd9cf"),5,["每周上新","会员价","七天退换"],[("亚麻衬衫","米白/雾蓝","¥299"),("手工皮具包","植鞣牛皮","¥899"),("陶瓷餐具套装","四人份","¥459"),("羊毛围巾","高原羊毛","¥259")],["4.9 分好评","48 小时发货","30 万会员"]),
 ("shop-grocery","电商","生鲜电商","青禾市集","今早摘的，今晚到家","同城生鲜直达，产地直采，坏果包赔。",("#f4f8ee","#1e2b16","#4d7c0f","#dcebc4"),0,["同城半日达","产地直采","坏果包赔"],[("高山番茄","500g","¥12.9"),("散养鸡蛋","30 枚","¥39.9"),("时令青菜包","5 斤装","¥29.9"),("冷鲜鸡腿","1kg","¥34.9")],["120+ 产地","半日达","坏果包赔"]),
 ("portfolio-designer","作品集","设计师作品集","方圆工作室","品牌与界面，一次做对","独立设计工作室，专注品牌识别与数字产品界面。",("#101014","#f4f1ea","#d8ff3e","#2a2a33"),2,["品牌识别","界面设计","设计系统"],[("茶饮品牌全案","品牌","2026"),("金融 App 改版","界面","2026"),("展览视觉系统","视觉","2025"),("文创包装系列","包装","2025")],["80+ 项目","12 项奖项","6 年经验"]),
 ("portfolio-photographer","作品集","摄影作品集","光影集","用光，留住瞬间","人像、婚礼与商业摄影，档期开放预约。",("#0d0d0f","#ece7dd","#c9a227","#26241f"),2,["人像写真","婚礼跟拍","商业拍摄"],[("城市人像","系列","24 张"),("山野婚礼","系列","36 张"),("产品静物","商业","18 张"),("老街纪实","纪实","42 张")],["300+ 拍摄","档期开放","全国可飞"]),
 ("landing-saas","落地页","SaaS 落地页","云启 Cloudrise","团队协作，快人一步","任务、文档与会议纪要在一个工作台，免费开始。",("#eef4ff","#0f1e3d","#2563eb","#c7dbff"),1,["任务看板","文档协作","AI 纪要"],[("免费版","5 人团队","¥0"),("专业版","不限成员","¥49/人/月"),("企业版","专属支持","面议"),("私有部署","数据不出域","面议")],["10 万团队","99.9% 可用","14 天试用"]),
 ("landing-app","落地页","App 落地页","步履","每天走一万步，奖励自己","步数挑战与好友排行，把运动变成游戏。",("#fff7ed","#2b1a08","#ea580c","#fed7aa"),1,["步数挑战","好友排行","徽章收集"],[("新手挑战","7 天","免费"),("城市马拉松","线上赛","¥19"),("团队赛","公司组队","¥99"),("年度徽章","收藏","限量")],["500 万下载","4.8 分","每日挑战"]),
 ("admin-analytics","后台","数据后台","数衡控制台","业务数据，一屏看清","销售、用户与库存的实时指标与异常提醒。",("#f3f5f9","#17202e","#4f46e5","#dbe2f5"),3,["实时指标","异常提醒","报表导出"],[("今日销售额","¥128,400","+12%"),("活跃用户","8,421","+5%"),("待处理订单","37","需关注"),("库存预警","6 项","补货中")],["实时刷新","多角色权限","导出 Excel"]),
 ("admin-crm","后台","CRM 后台","客达 CRM","客户跟进，不再漏单","线索、商机与回访提醒的一体化客户管理。",("#f6f7f4","#1d2618","#3f7d2c","#d9e8cf"),3,["线索管理","商机阶段","回访提醒"],[("新线索","今日 24","待分配"),("跟进中商机","86 个","¥320 万"),("本周回访","41 次","已完成 29"),("成交客户","本月 18","转化 21%")],["漏单提醒","销售漏斗","移动端同步"]),
 ("docs-dev","文档","开发文档","DevDocs 示例","五分钟接入，稳定上线","API 参考、快速开始与最佳实践文档站。",("#ffffff","#1a2332","#0e7490","#d5ecf2"),3,["快速开始","API 参考","更新日志"],[("快速开始","5 分钟","入门"),("鉴权说明","API Key","必读"),("错误码表","完整列表","参考"),("SDK 下载","多语言","v2.4")],["99.9% 可用","多语言 SDK","社区支持"]),
 ("docs-help","文档","帮助中心","帮助中心","问题答案，先搜这里","账户、订单与售后的自助服务中心。",("#f8fafc","#1e293b","#0369a1","#dbeafe"),1,["自助查询","工单提交","服务状态"],[("如何退款","订单","热门"),("修改收货地址","账户","热门"),("发票开具","财务","指南"),("保修政策","售后","指南")],["平均响应 2 小时","自助解决率 78%","7×12 支持"]),
 ("restaurant-bistro","餐厅","社区餐厅","江南小馆","家常味道，认真做菜","社区小馆，每日鲜市，当季菜单。",("#fdf6ec","#33241a","#b45309","#f3ddba"),0,["在线订座","当季菜单","包间预订"],[("清蒸鲈鱼","招牌","¥88"),("红烧肉","慢炖 3 小时","¥68"),("时蔬小炒","当日鲜市","¥32"),("桂花酒酿","手工","¥18")],["订座免排队","包间 6 间","营业至 22:00"]),
 ("restaurant-cafe","餐厅","咖啡馆","山外咖啡","一杯好咖啡，半日慢时光","自家烘焙豆，手冲与意式，宠物友好。",("#f7f1e8","#2e2118","#7c4a21","#e6d3b8"),5,["自家烘焙","手冲吧台","豆子订阅"],[("埃塞手冲","花香柑橘","¥38"),("燕麦拿铁","招牌","¥32"),("巴斯克蛋糕","每日现烤","¥28"),("烘焙豆 200g","订阅装","¥68")],["宠物友好","免费 WiFi","豆子订阅"]),
 ("edu-courses","教育","在线课程","青禾课堂","把难的，讲简单","编程、设计与职场技能的系统课程。",("#eef7f0","#17301f","#1d8a4e","#cdeed6"),5,["系统课程","作业点评","结业证书"],[("Python 入门","12 周","¥899"),("UI 设计实战","8 周","¥1,299"),("数据分析","10 周","¥1,099"),("英语口语","16 周","¥1,499")],["20 万学员","完课率 76%","助教答疑"]),
 ("edu-school","教育","学校官网","明德学校","明德至善，知行合一","十二年一贯制学校，招生进行中。",("#f2f5fb","#16233f","#1e40af","#cfdcf5"),0,["招生信息","校园生活","师资介绍"],[("小学部招生","2027 秋","报名中"),("初中部开放日","每月首周六","预约"),("国际课程","双语教学","咨询"),("夏令营","7 月","报名中")],["师生比 1:8","占地 120 亩","升学率 98%"]),
 ("medical-clinic","医疗","诊所","白塔诊所","小病不出社区","全科、儿科与慢病管理，预约就诊。",("#eff8f7","#12332f","#0f766e","#c7e8e2"),0,["在线预约","慢病管理","体检套餐"],[("全科门诊","每日","预约"),("儿科门诊","周一至六","预约"),("慢病随访","季度","签约"),("基础体检","年度","¥499")],["医保定点","预约免排队","家庭医生"]),
 ("medical-dental","医疗","牙科","皓齿口腔","让笑容更自信","种植、正畸与美学修复，数字化诊疗。",("#f0f7ff","#12283f","#0284c7","#cde7fa"),1,["种植牙","隐形正畸","美学修复"],[("数字化种植","即拔即种","咨询"),("隐形矫正","分期免息","咨询"),("冷光美白","单次见效","¥1,980"),("儿童涂氟","防龋","¥199")],["数字化导板","分期免息","终身维护"]),
 ("estate-agency","房产","房产中介","安屿地产","找房，先看清再决定","真房源、实拍图与成交价透明查询。",("#f6f4ef","#26221a","#96660f","#e9dcbc"),5,["真房源核验","成交价查询","带看预约"],[("江景三房","128㎡","¥486 万"),("学区两房","86㎡","¥352 万"),("地铁口一房","52㎡","¥198 万"),("别墅联排","210㎡","¥980 万")],["房源核验","成交透明","带看免费"]),
 ("estate-rental","房产","长租公寓","栖迟公寓","拎包入住，长住优惠","青年长租公寓，月付押一，管家服务。",("#f3f0fa","#241d3a","#6d28d9","#ddd0f7"),0,["月付押一","管家服务","公共空间"],[("阳光单间","25㎡","¥1,800/月"),("一居室","38㎡","¥2,600/月"),("两居合租","55㎡","¥3,400/月"),("Loft","45㎡","¥3,200/月")],["近地铁","健身房免费","宠物友好"]),
 ("event-conference","活动","会议活动","未来峰会 2027","与行业同行，面对面","两天议程、40 位讲者与展区交流。",("#0f1226","#eef0ff","#7c6cff","#23264d"),2,["议程日程","讲者阵容","早鸟票"],[("早鸟票","限量 200","¥699"),("标准票","两日通票","¥999"),("团队票","5 人团","¥3,999"),("VIP 票","含晚宴","¥1,999")],["40 位讲者","2000 参会者","展区 60 家"]),
 ("event-wedding","活动","婚庆活动","拾光婚礼","把日子，过成纪念","婚礼策划、摄影与场地一站式服务。",("#fdf3f4","#3a2226","#be5a6b","#f6d9de"),4,["婚礼策划","摄影摄像","场地推荐"],[("草坪婚礼","50-100 人","¥38,800 起"),("宴会厅婚礼","200 人","¥58,800 起"),("目的地婚礼","海岛/山野","面议"),("小型仪式","30 人内","¥18,800 起")],["一站式服务","档期开放","案例 400+"]),
 ("saas-ai","SaaS","AI 产品","智答 AI","客服答得快，客户更满意","接入知识库的智能客服，准确率可查。",("#0b1020","#e8ecff","#38bdf8","#1b2447"),2,["知识库接入","准确率报表","人工转接"],[("入门版","1000 次/月","¥299/月"),("成长版","10000 次/月","¥999/月"),("企业版","不限量","面议"),("私有化","本地部署","面议")],["准确率 94%","5 分钟接入","7×24 在线"]),
 ("saas-finance","SaaS","财务 SaaS","账清云","小微企业的账，一目了然","记账、开票与报表自动生成。",("#f2f8f4","#16301f","#15803d","#cdeeda"),1,["自动记账","电子开票","税务提醒"],[("基础版","单账套","¥39/月"),("专业版","多账套","¥99/月"),("代账版","客户管理","¥299/月"),("集团版","合并报表","面议")],["发票识别","报税提醒","银行流水同步"]),
 ("travel-hotel","旅行酒店","民宿酒店","山外民宿","住进山里，睡个好觉","山间民宿，温泉、徒步与在地早餐。",("#f4f1e9","#2c2a1e","#5b7553","#dde3cf"),0,["在线订房","温泉泡池","徒步向导"],[("山景大床房","含早","¥688/晚"),("庭院套房","含温泉","¥1,088/晚"),("亲子房","上下铺","¥888/晚"),("包栋","6 房","¥4,800/晚")],["温泉泡池","宠物友好","免费接站"]),
 ("travel-agency","旅行酒店","旅行社","远行假期","路线有人替你踩过","小团定制与自由行打包服务。",("#eef6fb","#16303f","#0369a1","#c9e4f5"),5,["小团定制","自由行打包","签证代办"],[("云南小团","6 天 5 晚","¥4,999"),("日本自由行","机酒打包","¥6,899"),("海岛度假","5 天 4 晚","¥5,499"),("亲子研学","暑期团","¥3,999")],["纯玩无购物","小团 12 人","退改灵活"]),
 ("fitness-gym","健身美容","健身房","力场健身","练一次，算一次","月卡灵活，私教与团课齐全。",("#111312","#eef2ee","#84cc16","#22271f"),2,["月卡灵活","私教课程","团课预约"],[("月卡","不限次","¥299"),("季卡","含团课","¥699"),("私教 10 节","一对一","¥2,400"),("体验课","首次","¥9.9")],["器械齐全","淋浴更衣","营业至 23:00"]),
 ("beauty-salon","健身美容","美容沙龙","花间集","把状态，养回来","皮肤管理、美甲与造型预约。",("#fdf4f6","#3d2430","#c2417a","#f7d7e4"),4,["皮肤管理","美甲造型","会员储值"],[("深层清洁","60 分钟","¥298"),("补水护理","75 分钟","¥398"),("日式美甲","含护理","¥198"),("造型设计","洗剪吹","¥168")],["预约制","产品可查","会员价"]),
 ("pet-service","宠物","宠物服务","毛球生活馆","毛孩子的第二个家","洗护、寄养与宠物用品一站式。",("#fff8ec","#3a2c16","#d97706","#f7e3bb"),5,["洗护美容","寄养托管","用品商城"],[("基础洗护","小型犬","¥88 起"),("造型修剪","含洗护","¥168 起"),("寄养","每晚","¥80 起"),("猫咪专区","独立空间","预约")],["实时监控","持证美容师","用品齐全"]),
 ("nonprofit-charity","非营利","公益慈善","微光基金会","每一份善意，都有回音","助学与乡村图书项目，财务公开。",("#f7f5ee","#2f2a1c","#b7791f","#ecdfc0"),0,["项目进展","财务公开","志愿者招募"],[("乡村图书角","已建 86 个","捐赠"),("助学金","资助 420 人","捐赠"),("教师培训","年度计划","参与"),("月捐计划","每月 30 元","加入")],["财务季报","项目可查","志愿者 900+"]),
 ("pet-clinic","宠物","宠物医院","安宠动物医院","毛孩子的健康管家","疫苗、绝育与内科诊疗，24 小时急诊。",("#eef7f2","#1d3026","#2e7d5b","#cfe8da"),0,["疫苗免疫","绝育手术","24 小时急诊"],[("猫三联疫苗","含体检","¥260"),("犬八联疫苗","含驱虫","¥320"),("绝育套餐","含术后护理","¥980 起"),("年度体检","生化+影像","¥599")],["24 小时急诊","独立猫诊室","医保合作"]),
 ("nonprofit-volunteer","非营利","志愿者组织","城市守护者","周末两小时，改变一点点","社区服务、环保行动与支教志愿者招募。",("#fdf6e9","#33291a","#c07a12","#f3e2bc"),5,["志愿活动","培训认证","时长记录"],[("河道清理","周六上午","招募中"),("社区陪伴","每周","招募中"),("支教助教","暑期","报名中"),("大型活动支援","按场次","招募中")],["志愿者 3000+","活动 500+ 场","时长可认证"]),
 ("legal-lawfirm","法律金融","律所","正衡律师事务所","专业的事，交给专业的人","公司、劳动与婚姻家事法律服务。",("#f4f4f2","#1f2430","#334155","#d8dde6"),0,["在线咨询","案件评估","企业顾问"],[("企业常年顾问","年度","¥30,000 起"),("劳动争议","代理","面议"),("婚姻家事","咨询","¥500/时"),("合同审查","48 小时","¥1,500 起")],["执业 15 年","胜诉案例可查","保密承诺"]),
 ("finance-advisor","法律金融","理财顾问","稳进财富","先保本，再增值","家庭资产配置与保险规划咨询。",("#eef3f1","#17302a","#0f766e","#cbe6dd"),1,["资产配置","保险规划","退休规划"],[("家庭体检","一次","¥999"),("年度陪跑","季度复盘","¥6,800/年"),("保险梳理","保单整理","¥1,499"),("退休测算","报告","¥1,299")],["独立顾问","不卖产品","持牌机构合作"]),
 ("utility-coming-soon","工具页","即将上线","星尘工坊","新产品，正在路上","留下邮箱，上线第一时间通知你。",("#f5f2ff","#241d3f","#7c3aed","#ddd0fb"),1,["上线通知","进度展示","种子用户"],[("种子用户招募","首批名额","200 个"),("内测申请","问卷","开放中"),("产品路线图","公开","季度更新"),("媒体资料包","下载","PDF")],["内测进行中","预计下季度上线","种子用户招募"]),
 ("utility-404","工具页","404 错误页","迷路站","这一页，走丢了","链接可能已失效，回到首页或搜索你想找的内容。",("#fff7ed","#33200e","#ea580c","#fed7aa"),1,["返回首页","站内搜索","热门推荐"],[("热门文章","本周","推荐"),("产品中心","全部","推荐"),("帮助中心","自助","推荐"),("联系客服","人工","工作时间")],["404","链接已失效","返回首页"]),
 ("auth-login","工具页","登录注册","云启账户","欢迎回来","登录后继续你的工作，支持邮箱与手机号。",("#eef4ff","#0f1e3d","#2563eb","#c7dbff"),0,["邮箱登录","手机号验证码","第三方登录"],[("邮箱登录","密码","标准"),("短信登录","验证码","快捷"),("扫码登录","App","安全"),("找回密码","自助","24 小时")],["安全加密","多端同步","登录保护"]),
 ("auth-modal","工具页","登录弹窗","浮层账户","一分钟完成注册","不离开当前页面，弹窗内完成登录注册。",("#fdf4f6","#3d2430","#db2777","#f7d7e4"),1,["弹窗登录","注册切换","验证码"],[("登录","已有账户","标准"),("注册","新用户","免费"),("验证码","短信","60 秒"),("协议确认","隐私","必读")],["不跳页","快速注册","安全校验"]),
 ("saas-status","工具页","服务状态页","云启状态","服务运行状态，一目了然","实时可用率、故障公告与维护计划。",("#eff8f7","#12332f","#0f766e","#c7e8e2"),3,["可用率","故障公告","维护计划"],[("API 服务","正常","99.99%"),("控制台","正常","99.95%"),("文件存储","正常","99.99%"),("消息推送","维护中","预计 30 分钟")],["实时监控","历史可用率","订阅通知"]),
 ("landing-waitlist","落地页","等待名单","回声 Echo","把会议，变成可搜索的记忆","加入等待名单，首批开放时优先邀请。",("#0b1020","#e8ecff","#818cf8","#1b2447"),1,["等待名单","邀请码","产品预告"],[("首批邀请","200 名","优先"),("团队版预告","路线图","下季度"),("开发者 API","文档","开放中"),("媒体合作","联系","邮箱")],["等待名单开放","首批优先","无垃圾邮件"]),
 ("creator-newsletter","博客","创作者周刊","独立周刊","每周一封，讲清一个问题","商业、技术与个人成长的独立写作。",("#fbf8f2","#2b2620","#b45309","#ead9c2"),4,["邮件订阅","往期归档","付费专栏"],[("免费周刊","每周一","订阅"),("深度专栏","付费","月更"),("往期精选","归档","免费读"),("读者来信","互动","精选回复")],["3 万订阅","每周一更","可随时退订"]),
 ("blog-tech","博客","技术博客","码农手记","代码之外，还有生活","工程实践、工具与开源项目记录。",("#0d1117","#e6edf3","#3fb950","#1c2128"),4,["技术文章","开源项目","工具推荐"],[("性能优化实录","工程","12 分钟"),("我的开发环境","工具","8 分钟"),("开源项目复盘","项目","10 分钟"),("读源码笔记","学习","15 分钟")],["每周更新","开源项目","RSS 订阅"]),
 ("portfolio-developer","作品集","开发者作品集","林澈 · 全栈开发","把想法，做成产品","全栈工程师，专注 Web 应用与自动化工具。",("#f3f5f9","#17202e","#2563eb","#dbe2f5"),5,["项目案例","技术栈","简历下载"],[("协作平台","全栈","2026"),("数据看板","前端","2026"),("自动化工具","开源","2025"),("移动应用","跨平台","2025")],["6 年经验","20+ 项目","可远程"]),
 ("crypto-web3","法律金融","Web3 产品","链衡 Chain","资产上链，规则透明","数字资产托管与合规审计工具。",("#0a0f1e","#e6ebff","#22d3ee","#16213f"),2,["资产托管","合规审计","多签管理"],[("托管账户","机构级","咨询"),("审计报告","季度","公开"),("多签钱包","团队","标准"),("API 接入","开发者","文档")],["多签安全","审计公开","机构合作"]),
 ("marketing-agency","企业站","营销机构","增长工坊","让好产品，被更多人看见","品牌、内容与投放的一体化增长服务。",("#fdf6ec","#33241a","#c2410c","#f3ddba"),5,["品牌策略","内容营销","效果投放"],[("品牌全案","8 周","¥120,000 起"),("内容月度包","持续","¥30,000/月"),("投放代运营","按效果","面议"),("增长诊断","2 周","¥25,000")],["ROI 可查","案例公开","月度复盘"]),
 ("gov-portal","政务","政务门户","临江市政务服务","办事，一次办好","政务公开、在线办事与便民服务入口。",("#eef3fb","#14263f","#1d4ed8","#cfdcf5"),0,["在线办事","政务公开","便民查询"],[("社保查询","个人","在线"),("营业执照","企业","在线办"),("公积金","个人","查询"),("投诉建议","互动","回复中")],["一网通办","办事指南","监督电话"]),
 ("community-forum","社区","社区论坛","邻里圈","同城邻里，互帮互助","二手闲置、拼单团购与社区活动。",("#f4f8ee","#1e2b16","#65a30d","#dcebc4"),5,["闲置交易","拼单团购","社区活动"],[("闲置市集","同城","自提"),("拼单团购","生鲜","周团"),("亲子活动","周末","报名"),("失物招领","公告","置顶")],["实名社区","同城自提","活动每周"]),
 ("news-portal","博客","新闻门户","江城新闻","本地大事，第一时间","本地新闻、民生服务与专题报道。",("#ffffff","#141414","#b91c1c","#f3e2e2"),4,["本地新闻","民生服务","专题报道"],[("地铁新线开通","交通","头条"),("老旧小区改造","民生","专题"),("夜市经济观察","商业","观察"),("天气预报","服务","每日")],["每日更新","本地视角","民生优先"]),
 ("saas-pricing","SaaS","定价页","云启定价","按需付费，透明无坑","月付年付灵活切换，随时升降级。",("#eef4ff","#0f1e3d","#2563eb","#c7dbff"),1,["月付年付","功能对比","企业定制"],[("免费版","5 人","¥0"),("专业版","不限成员","¥49/人/月"),("企业版","专属支持","面议"),("私有部署","数据不出域","面议")],["14 天试用","随时取消","发票齐全"]),
 ("game-indie","游戏","独立游戏","像素原野","种田、探险、交朋友","独立农场冒险游戏，抢先体验开放中。",("#1a2b1a","#eaf5e0","#84cc16","#2c4423"),2,["抢先体验","联机合作","MOD 支持"],[("标准版","Steam","¥68"),("豪华版","含原声集","¥98"),("四人包","联机","¥199"),("季票","DLC","¥48")],["好评率 96%","联机 4 人","持续更新"]),
 ("music-band","音乐","乐队官网","夜航乐队","新专辑《夜航》已上线","巡演、周边与歌迷社区。",("#14101f","#f0eaff","#a78bfa","#2a2145"),2,["巡演日程","周边商城","歌迷社区"],[("上海站","Livehouse","¥280"),("北京站","体育馆","¥380"),("新专辑黑胶","限量","¥299"),("巡演 T 恤","周边","¥169")],["巡演 12 城","新专辑上线","歌迷 20 万"]),
 ("auto-dealer","汽车","汽车经销","驰远汽车","试驾一次，再决定","新能源车型现车，置换补贴。",("#eef2f5","#14202b","#dc2626","#d7e2ea"),0,["预约试驾","置换补贴","金融方案"],[("纯电 SUV","520km 续航","¥18.9 万起"),("混动轿车","油耗 3.8L","¥13.9 万起"),("纯电小车","城市通勤","¥7.9 万起"),("皮卡","载货版","¥11.9 万起")],["现车充足","置换补贴","三年免息"]),
 ("home-interior","家居","家居设计","木白家居","把家，装成喜欢的样子","全屋定制与软装搭配服务。",("#f7f3ec","#2e2a22","#92600f","#ead9bd"),5,["全屋定制","软装搭配","免费量房"],[("原木客厅","整套","¥28,800 起"),("极简卧室","整套","¥16,800 起"),("儿童房","成长型","¥12,800 起"),("阳台改造","单项","¥6,800 起")],["免费量房","环保板材","十年质保"]),
 ("kids-edu","教育","少儿教育","小芽成长","玩中学，学中乐","3-12 岁素质课程与托管。",("#fff7e8","#3a2c16","#f59e0b","#fde9bd"),5,["素质课程","课后托管","亲子活动"],[("乐高搭建","4-8 岁","¥2,980/期"),("少儿编程","6-12 岁","¥3,980/期"),("美术启蒙","3-6 岁","¥2,480/期"),("托管班","工作日","¥1,500/月")],["小班教学","家长可视","免费体验"]),
 ("shop-digital","电商","数码商城","极客数码","新品首发，现货直达","手机、电脑与智能硬件。",("#f0f4f8","#16202e","#0ea5e9","#cde9fa"),5,["新品首发","以旧换新","分期免息"],[("旗舰手机","512GB","¥5,999"),("轻薄本","14 寸","¥6,499"),("无线耳机","降噪","¥899"),("智能手表","健康监测","¥1,999")],["现货直达","以旧换新","分期免息"]),
 ("food-delivery","餐厅","外卖订餐","快饭团","30 分钟，热饭到手","附近商家在线点餐配送。",("#fff4e5","#331c04","#f97316","#ffdfae"),1,["在线点餐","准时宝","会员红包"],[("招牌卤肉饭","月售 3000","¥22"),("麻辣香锅","双人份","¥48"),("轻食沙拉","低卡","¥28"),("现熬粥品","早餐","¥12")],["30 分钟达","准时宝","新人红包"]),
 ("travel-camp","旅行酒店","露营营地","星野营地","睡在星空下","拎包露营、篝火与观星。",("#12241c","#e6f2e9","#34d399","#1e3a2e"),2,["拎包入住","篝火晚会","观星向导"],[("星空帐篷","双人","¥488/晚"),("家庭营位","自带装备","¥198/晚"),("篝火套餐","含食材","¥268"),("观星课程","周末","¥128/人")],["观星营地","宠物友好","热水淋浴"]),
 ("saas-analytics","SaaS","数据分析 SaaS","洞察云","产品数据，实时洞察","事件分析、漏斗与留存报表。",("#eef2ff","#131c3a","#6366f1","#c7d2fe"),1,["事件分析","漏斗转化","留存报表"],[("免费版","10 万事件/月","¥0"),("成长版","500 万事件","¥999/月"),("企业版","不限量","面议"),("私有化","本地部署","面议")],["实时分析","SDK 齐全","14 天试用"]),

 ('agriculture', '农业', '现代农业', '沃禾合作社', '从田间到餐桌，全程透明', '合作社直供粮油果蔬，种植过程与检测报告可查。', ('#f3f7e8', '#22331a', '#558b2f', '#dcecc8'), 0, ['产地直供', '溯源查询', '团购配送'], [('有机大米', '5kg 真空装', '¥68'), ('高山苹果', '10 斤装', '¥89'), ('土鸡蛋', '30 枚', '¥45'), ('菜籽油', '5L 冷榨', '¥128')], ['合作社 36 家', '检测报告公开', '次日达']),
 ('auto-dealer-ev', '汽车', '新能源汽车', '星驰汽车', '您的信赖之选', '新能源车型体验中心，试驾、置换与充电服务一站式。', ('#0e1622', '#e8f0f8', '#00b4d8', '#1a2c42'), 2, ['预约试驾', '置换评估', '充电网络'], [('星驰 S7', '纯电 SUV 610km', '¥19.9 万起'), ('星驰 E5', '纯电轿车', '¥13.9 万起'), ('星驰 P9', '插混旗舰', '¥26.9 万起'), ('星驰 M3', '城市小车', '¥7.9 万起')], ['快充 30 分钟', '终身质保', '上门试驾']),
 ('catering-delivery', '餐厅', '餐饮外卖品牌', '椒点山城', '山城味道，热辣到家', '川菜连锁品牌站，门店点餐与外卖配送。', ('#fff5ec', '#33190a', '#d84315', '#ffd9bd'), 5, ['在线点餐', '门店导航', '会员积分'], [('招牌毛血旺', '双人份', '¥68'), ('口水鸡', '凉菜', '¥38'), ('担担面', '主食', '¥18'), ('冰粉', '甜品', '¥12')], ['门店 28 家', '30 分钟达', '月售 10 万+']),
 ('childcare', '教育', '托育早教', '小树苗托育', '用爱陪伴每一步成长', '0-6 岁托育与早教，家长可视化成长记录。', ('#fff9ef', '#3d2c14', '#ef6c00', '#ffe3ba'), 5, ['托育托管', '早教课程', '成长记录'], [('乳儿班', '6-18 个月', '¥3,800/月'), ('托小班', '18-36 个月', '¥3,200/月'), ('早教课', '亲子陪伴', '¥198/节'), ('临时托管', '按天', '¥260/天')], ['师生比 1:4', '家长可视', '持证教师']),
 ('construction', '建筑装修', '建筑装修', '筑工装饰', '专业建筑装修与施工服务', '家装、工装与旧房改造，报价透明、工期可查。', ('#f2f3f5', '#1e242c', '#e65100', '#d9dee6'), 0, ['免费量房', '透明报价', '工期直播'], [('全屋整装', '90㎡', '¥12.8 万起'), ('旧房改造', '局改', '¥3.8 万起'), ('办公室装修', '工装', '¥680/㎡起'), ('厨卫翻新', '单项', '¥1.9 万起')], ['报价无增项', '工地直播', '五年质保']),
 ('coworking', '办公空间', '联合办公', '云港联合办公', '工位套餐，参观预约', '灵活工位、独立办公室与会议室按需租用。', ('#eef4fb', '#16283c', '#1565c0', '#c9def5'), 5, ['灵活工位', '会议室预订', '企业注册'], [('共享工位', '月租', '¥899/月'), ('独立办公室', '4-20 人', '¥4,800/月起'), ('会议室', '按小时', '¥120/时'), ('虚拟地址', '注册用', '¥2,400/年')], ['24 小时出入', '高速网络', '咖啡畅饮']),
 ('elder-care', '养老康养', '养老康养', '松鹤康养中心', '用心守护每一段晚年时光', '医养结合养老社区，康复护理与文化活动。', ('#f6f3ec', '#2f2b20', '#6d8f5a', '#e2ddc8'), 0, ['医养结合', '康复护理', '家属探视'], [('自理型公寓', '一居室', '¥4,800/月'), ('护理型床位', '24 小时护理', '¥6,800/月'), ('日间照料', '工作日', '¥2,600/月'), ('康复训练', '疗程', '¥3,600/期')], ['医护 24 小时', '营养膳食', '活动丰富']),
 ('exhibition', '文化展览', '博物馆展览', '屿光博物馆', '展览与门票预约', '常设展、特展与研学活动在线预约。', ('#171512', '#efe9dc', '#c9a227', '#2c2820'), 4, ['展览日历', '门票预约', '研学活动'], [('常设展：海岛文明', '长期', '免费预约'), ('特展：光影百年', '至 3 月', '¥60'), ('夜场开放', '周五', '¥80'), ('研学课程', '亲子', '¥128/人')], ['馆藏 2 万件', '免费讲解', '无障碍参观']),
 ('fashion-magazine', '博客', '时尚杂志', 'MUZE 独立时尚志', '独立视角，看时尚', '时尚评论、人物专访与趋势观察。', ('#ffffff', '#141414', '#880e4f', '#f5e1ec'), 4, ['趋势观察', '人物专访', '街拍图集'], [('本季色彩报告', '趋势', '头条'), ('设计师专访', '人物', '深度'), ('街头风格图集', '街拍', '42 张'), ('可持续时尚', '观察', '专题')], ['每月一刊', '独立编辑', '读者 18 万']),
 ('game-studio', '游戏', '游戏工作室', '纸鸢工作室', '独立游戏开发组', '小团队做有温度的游戏，开发日志公开。', ('#101820', '#e6f0f8', '#ff7043', '#1d2c3c'), 2, ['游戏作品', '开发日志', '社区反馈'], [('纸鸢物语', '冒险解谜', '¥48'), ('夜市大亨', '经营模拟', '¥36'), ('星尘邮差', '叙事冒险', '开发中'), ('像素农场', '种田联机', '¥58')], ['团队 9 人', '日志周更', '玩家社区']),
 ('home-soft', '家居', '家居软装', '栖木家居', '自然主义软装生活品牌', '软装搭配、家具单品与空间改造咨询。', ('#f8f4ee', '#33291e', '#8d6e63', '#e9dccb'), 4, ['软装搭配', '家具单品', '改造咨询'], [('亚麻沙发', '三人位', '¥4,299'), ('实木餐桌', '1.6m', '¥2,899'), ('棉麻窗帘', '定制', '¥299/米'), ('软装咨询', '一对一', '¥499/时')], ['天然材质', '搭配师服务', '全国配送']),
 ('jobs-board', '招聘', '招聘求职', '职通车', '招聘求职平台', '职位发布、简历投递与面试安排一体化。', ('#eef6f1', '#17301f', '#00897b', '#cdeadd'), 3, ['职位搜索', '简历投递', '企业招聘'], [('前端工程师', '远程', '15-25K'), ('产品经理', '上海', '20-35K'), ('运营专员', '北京', '10-15K'), ('数据分析师', '深圳', '18-30K')], ['在招职位 8 万', '企业认证', '面试提醒']),
 ('knowledge-pay', '教育', '知识付费', '知涯专栏', '课程、试读与订阅', '专栏订阅与系统课程，先试读再订阅。', ('#f7f4ee', '#2c2620', '#5d4037', '#e6dccb'), 4, ['专栏订阅', '免费试读', '系统课程'], [('商业思维专栏', '52 期', '¥199/年'), ('写作训练营', '8 周', '¥899'), ('数据分析课', '12 周', '¥1,299'), ('免费试读', '3 期', '¥0')], ['作者直答', '完课证书', '随时退订']),
 ('local-life', '社区', '本地生活', '邻里帮', '本地生活服务站', '家政、维修、跑腿等社区服务预约。', ('#fff8ec', '#3a2c16', '#ef6c00', '#f7e3bb'), 5, ['家政保洁', '维修安装', '跑腿代办'], [('日常保洁', '2 小时', '¥98'), ('空调清洗', '挂机', '¥129'), ('水电维修', '上门', '¥80 起'), ('跑腿取送', '同城', '¥15 起')], ['服务者实名', '价格透明', '售后保障']),
 ('logistics', '物流', '物流货运', '翼通物流', '全国零担整车货运专家', '零担、整车与仓配一体化，运单全程可查。', ('#0f1d2e', '#e6eef6', '#ffb300', '#1c324c'), 0, ['零担专线', '整车运输', '运单追踪'], [('华东零担', '次日达', '¥0.6/kg起'), ('整车专线', '全国', '面议'), ('仓配一体', '入仓分拣', '咨询'), ('大件运输', '设备搬运', '面议')], ['网点 320 个', '全程可查', '准时率 98%']),
 ('marketplace-used', '电商', '二手市集', '闲置集市', '二手交易平台', '同城闲置买卖，验货与担保交易。', ('#f4f9ee', '#20301a', '#7cb342', '#dcedc0'), 5, ['闲置发布', '担保交易', '同城自提'], [('九成新手机', '256GB', '¥2,899'), ('实木书桌', '自提', '¥450'), ('婴儿推车', '轻便款', '¥380'), ('公路自行车', 'M 码', '¥1,680')], ['担保交易', '验货服务', '同城自提']),
 ('music-artist', '音乐', '独立音乐人', '苏晚晴', '独立音乐人', '新歌、演出与歌迷信件。', ('#191423', '#f0eaf8', '#ba68c8', '#2b2140'), 4, ['最新单曲', '演出日程', '歌迷社区'], [('单曲《晚晴》', '已上线', '试听'), ('小型巡演', '6 城', '¥180'), ('黑胶唱片', '限量', '¥268'), ('歌迷信件', '月更', '订阅')], ['独立发行', '巡演 6 城', '歌迷 12 万']),
 ('photo-gallery', '作品集', '摄影图库', '拾光集', '独立摄影图库', '风光与人文摄影作品，可授权使用。', ('#111214', '#eceae4', '#d4a017', '#24262a'), 2, ['作品图库', '授权使用', '拍摄预约'], [('山野系列', '风光', '36 张'), ('老城系列', '人文', '48 张'), ('海岸系列', '风光', '24 张'), ('商业授权', '按图', '咨询')], ['原图授权', '系列完整', '可约拍']),
 ('podcast', '博客', '播客电台', '声浪电台', '用声音陪伴每一天', '访谈、故事与知识类播客，每周更新。', ('#141126', '#ece8ff', '#7e57c2', '#251d47'), 2, ['节目订阅', '往期回听', '听友互动'], [('创业者访谈', '周更', '45 分钟'), ('城市故事', '双周', '30 分钟'), ('读书会', '周更', '40 分钟'), ('深夜电台', '每日', '20 分钟')], ['订阅 26 万', '每周更新', '全平台可听']),
 ('sports-club', '体育', '体育俱乐部', '锐驰体育俱乐部', '赛事、会员与报名', '青少年培训、成人联赛与场馆预订。', ('#0d1f16', '#e6f4ec', '#00c853', '#183626'), 2, ['培训课程', '联赛报名', '场馆预订'], [('足球青训', '6-14 岁', '¥2,800/期'), ('篮球成人班', '晚间', '¥1,800/期'), ('羽毛球场', '按小时', '¥60/时'), ('企业联赛', '组队', '报名中')], ['持证教练', '场馆 12 片', '赛事月月有']),
 ('video-channel', '视频', '视频频道', '幕间视频', '发现好视频', '短视频与纪录片频道，创作者入驻。', ('#101014', '#f0f0f4', '#e53935', '#22222a'), 2, ['视频推荐', '创作者入驻', '专题合集'], [('城市纪录片', '12 集', '免费看'), ('手作工坊', '系列', '更新中'), ('旅行日记', '系列', '更新中'), ('创作者计划', '入驻', '开放中')], ['日更视频', '创作者 3000+', '高清播放']),
]

# ---- taxonomy: primary (一级) / secondary (二级=category) / tertiary (三级=name) ----
PRIMARY = {
 "企业站":"营销官网","博客":"博客资讯","电商":"电商独立站","作品集":"个人作品集",
 "落地页":"营销落地页","后台":"后台控制台","文档":"文档帮助","SaaS":"SaaS 官网",
 "工具页":"工具状态页","政务":"政务门户","社区":"社区门户",
}
def primary_of(cat): return PRIMARY.get(cat, "行业服务站")
STYLES = {0:"分栏 Split",1:"居中 Center",2:"深色 Dark",3:"侧边栏 Sidebar",4:"杂志 Editorial",5:"Bento Grid"}
SYNONYMS = {"价格":["定价","收费","套餐","pricing"],"登录":["注册","账户","auth","login"],
 "博客":["文章","资讯","blog"],"电商":["商城","购物","shop","store"],"后台":["控制台","dashboard","admin"],
 "作品集":["简历","portfolio"],"餐厅":["餐饮","咖啡","美食"],"医疗":["诊所","牙科","健康"],
 "教育":["课程","学校","培训"],"房产":["租房","买房","公寓"],"活动":["会议","婚礼","峰会"],
 "宠物":["猫","狗","动物"],"法律":["律所","律师"],"金融":["理财","财务","web3"],
 "工具":["404","状态","即将上线"],"政务":["政府","办事"],"社区":["论坛","邻里"],"新闻":["门户","资讯"],
 "招聘":["求职","职位","jobs"],"物流":["货运","快递","仓配"],"农业":["农场","合作社","生鲜"],"播客":["电台","音频","podcast"],
 "视频":["频道","短视频"],"体育":["俱乐部","赛事","健身"],"养老":["康养","护理"],"装修":["建筑","施工","家居"]}

CSS = """
*{box-sizing:border-box;margin:0}body{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:var(--bg);color:var(--ink);line-height:1.65}
a{color:inherit;text-decoration:none}.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
:focus-visible{outline:3px solid var(--ac);outline-offset:2px;border-radius:6px}
.skip{position:absolute;left:-9999px}.skip:focus{left:12px;top:12px;background:var(--ac);color:var(--onac,#fff);padding:8px 16px;z-index:99;border-radius:8px}
nav{display:flex;justify-content:space-between;align-items:center;padding:18px 0;gap:16px;flex-wrap:wrap}
.logo{font-weight:800;font-size:20px}.logo i{color:var(--ac);font-style:normal}
.links{display:flex;gap:18px;font-size:15px;opacity:.9;flex-wrap:wrap;align-items:center}
.toolbtn{border:1.5px solid var(--ac);background:transparent;color:var(--ink);padding:6px 14px;border-radius:999px;cursor:pointer;font-size:13px;font-weight:700}
.btn{display:inline-block;background:var(--ac);color:var(--onac,#fff);padding:12px 26px;border-radius:999px;font-weight:700;border:0;cursor:pointer;font-size:15px}
.btn.ghost{background:transparent;color:var(--ink);border:1.5px solid var(--ac)}
.hero{padding:72px 0 56px}.hero h1{font-size:clamp(32px,5.4vw,56px);line-height:1.18;letter-spacing:-.5px}
.hero p{margin:18px 0 28px;font-size:18px;opacity:.85;max-width:640px}
.tag{display:inline-block;background:var(--ac2);padding:5px 14px;border-radius:999px;font-size:13px;font-weight:700;margin-bottom:18px}
.split{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:44px;align-items:center}
.visual{border-radius:24px;background:linear-gradient(140deg,var(--ac),var(--ac2));min-height:340px;display:flex;align-items:flex-end;padding:28px;color:#fff}
.visual b{font-size:26px;line-height:1.35;text-shadow:0 2px 14px rgba(0,0,0,.3)}
.center{text-align:center}.center p{margin-left:auto;margin-right:auto}
.bento{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:36px}
.bento div{background:var(--ac2);border-radius:18px;padding:26px;font-weight:700;font-size:18px}
.bento div:first-child{grid-column:span 2;background:var(--ac);color:var(--onac,#fff)}
section{padding:52px 0}h2{font-size:30px;margin-bottom:8px}.sub{opacity:.78;margin-bottom:28px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr));gap:18px}
.card{background:rgba(127,127,127,.08);border:1px solid rgba(127,127,127,.25);border-radius:18px;padding:24px}
.card h3{margin-bottom:8px}.card .meta{opacity:.75;font-size:14px}.card .price{color:var(--price,var(--ac));font-weight:800;font-size:19px;margin-top:12px}
.stats{display:flex;gap:14px;flex-wrap:wrap;margin-top:34px}.stats span{background:var(--ac2);border-radius:999px;padding:8px 18px;font-weight:700;font-size:14px}
.center .stats{justify-content:center}
.filters{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:22px}
.filters button{border:1.5px solid var(--ac);background:transparent;color:var(--ink);padding:7px 18px;border-radius:999px;cursor:pointer;font-size:14px}
.filters button.on{background:var(--ac);color:var(--onac,#fff)}
.faq details{border-bottom:1px solid rgba(127,127,127,.3);padding:16px 2px}.faq summary{cursor:pointer;font-weight:700}
form{display:grid;gap:12px;max-width:520px}input,textarea,select{padding:13px 16px;border-radius:12px;border:1.5px solid rgba(127,127,127,.45);background:transparent;color:var(--ink);font-size:15px;width:100%}
.hp{position:absolute;left:-9999px;opacity:0}
footer{padding:40px 0;border-top:1px solid rgba(127,127,127,.25);opacity:.8;font-size:14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px}
.side{display:grid;grid-template-columns:230px minmax(0,1fr);gap:0;min-height:100vh}
.side aside{background:var(--ac2);padding:28px 22px}.side aside a{display:block;padding:10px 12px;border-radius:10px;margin-top:6px}
.side aside a.on{background:var(--ac);color:var(--onac,#fff);font-weight:700}.side main{padding:34px;min-width:0}.side aside{min-width:0}
.mag .lead{font-size:22px;max-width:760px}.mag .card:first-child{grid-column:span 2}
.cookie{position:fixed;left:16px;right:16px;bottom:16px;max-width:560px;margin:0 auto;background:var(--ink);color:var(--bg);border-radius:16px;padding:16px 20px;display:none;gap:14px;align-items:center;justify-content:space-between;z-index:50;font-size:14px}
.cookie.show{display:flex}.cookie button{background:var(--ac);color:var(--onac,#fff);border:0;padding:8px 18px;border-radius:999px;cursor:pointer;font-weight:700}
html.dark{--bg:#101318;--ink:#eef1f6;--ac2:#232a36}
/* 三端同步:桌面 >1024 / 平板 641-1024 / 手机 <=640 */
@media(max-width:1024px){.split{grid-template-columns:minmax(0,1fr)}.bento{grid-template-columns:repeat(2,minmax(0,1fr))}.grid{grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr))}.hero{padding:52px 0 42px}.side{grid-template-columns:190px minmax(0,1fr)}.side main{padding:28px 24px}}
@media(max-width:640px){.split,.side{grid-template-columns:minmax(0,1fr)}.side aside{padding:18px 20px}.side aside a{display:inline-block;margin:4px 4px 0 0}.side main{padding:24px 20px}.bento{grid-template-columns:minmax(0,1fr)}.bento div:first-child{grid-column:span 1}.grid{grid-template-columns:1fr}.hero{padding:40px 0 32px}nav{flex-direction:column;align-items:flex-start}.links{gap:12px}form{max-width:100%}.btn{display:block;text-align:center;margin:8px 0}.stats span{font-size:13px}section{padding:36px 0}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));gap:18px;counter-reset:step}
.step{background:rgba(127,127,127,.08);border:1px solid rgba(127,127,127,.25);border-radius:18px;padding:24px}
.step b{display:grid;place-items:center;width:38px;height:38px;border-radius:50%;background:var(--ac);color:var(--onac,#fff);margin-bottom:12px}
.quote{font-size:17px}.quote footer{border:0;padding:14px 0 0;opacity:.85}
.foot{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr) minmax(0,1fr);gap:28px;padding:48px 0 28px;border-top:1px solid rgba(127,127,127,.25);font-size:14px}
.foot h3{font-size:15px;margin-bottom:12px}.foot a{display:block;padding:4px 0;opacity:.92}.foot p{opacity:.9;max-width:340px}
.footbar{display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;padding:18px 0 36px;border-top:1px solid rgba(127,127,127,.2);font-size:13px;opacity:.75}
.consent{display:flex;gap:10px;align-items:flex-start;font-size:14px}.consent input{width:auto;margin-top:5px}
.formmsg{min-height:22px;font-size:14px}
@media(max-width:1024px){.foot{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
@media(max-width:640px){.foot{grid-template-columns:minmax(0,1fr)}.steps{grid-template-columns:minmax(0,1fr)}}
@media print{nav,footer,.filters,.cookie,.toolbtn,.foot,.footbar{display:none!important}body{background:#fff;color:#000;font-size:12pt}}
"""

JS = """
(function(){
var root=document.documentElement;
try{var th=localStorage.getItem('tpl-theme');if(th==='dark'||(!th&&matchMedia('(prefers-color-scheme: dark)').matches))root.classList.add('dark')}catch(e){}
var tb=document.getElementById('themeBtn');if(tb)tb.onclick=function(){root.classList.toggle('dark');try{localStorage.setItem('tpl-theme',root.classList.contains('dark')?'dark':'light')}catch(e){}};
var I18N={'zh':{'nav.items':'推荐','nav.contact':'联系','nav.lib':'模板库','cta.start':'立即开始','cta.contact':'联系我们','sec.why':'为什么选择','sec.items':'精选推荐','sec.faq':'常见问题','sec.contact':'联系我们','sec.about':'关于我们','sec.process':'服务流程','sec.reviews':'客户评价','sec.faq2':'常见问题','nav.about':'关于','nav.process':'流程','nav.reviews':'评价','nav.faq':'问答','form.submit':'提交','cookie':'本站使用 Cookie 改善体验。','cookie.ok':'接受'},
'en':{'nav.items':'Featured','nav.contact':'Contact','nav.lib':'Template Library','cta.start':'Get Started','cta.contact':'Contact Us','sec.why':'Why choose ','sec.items':'Featured','sec.faq':'FAQ','sec.contact':'Contact Us','sec.about':'About Us','sec.process':'How It Works','sec.reviews':'Reviews','nav.about':'About','nav.process':'Process','nav.reviews':'Reviews','nav.faq':'FAQ','form.submit':'Submit','cookie':'We use cookies to improve your experience.','cookie.ok':'Accept'}};
var lang='zh';var lb=document.getElementById('langBtn');
if(lb)lb.onclick=function(){lang=(lang==='zh'?'en':'zh');root.lang=(lang==='zh'?'zh-CN':'en');
document.querySelectorAll('[data-i18n]').forEach(function(el){var k=el.dataset.i18n;if(I18N[lang][k])el.textContent=I18N[lang][k]+(el.dataset.suffix||'')});
lb.textContent=(lang==='zh'?'EN':'中文');lb.setAttribute('aria-label',lang==='zh'?'EN：切换语言 Switch language':'中文：切换语言 Switch language')};
document.querySelectorAll('.filters button').forEach(function(b){b.onclick=function(){
document.querySelectorAll('.filters button').forEach(function(x){x.classList.remove('on')});b.classList.add('on');
var f=b.dataset.f;document.querySelectorAll('[data-cat]').forEach(function(c){c.style.display=(f==='all'||c.dataset.cat===f)?'':'none'})}});
var fm=document.querySelector('form');
if(fm)fm.onsubmit=function(e){e.preventDefault();
if(fm.querySelector('.hp').value)return;
var ok=true;fm.querySelectorAll('[required]').forEach(function(i){if(!i.value.trim()){ok=false;i.style.borderColor='#c0392b';i.setAttribute('aria-invalid','true')}else{i.style.borderColor='';i.removeAttribute('aria-invalid')}});
var ct=fm.querySelector('[name=contact]');
if(ct&&ct.value.trim()&&!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(ct.value.trim())&&!/^[+0-9][0-9\\-\\s]{6,}$/.test(ct.value.trim())){ok=false;ct.style.borderColor='#c0392b';ct.setAttribute('aria-invalid','true')}
var cs=fm.querySelector('[name=consent]');if(cs&&!cs.checked)ok=false;
var msg=fm.querySelector('.formmsg');
if(!ok){if(msg)msg.textContent='请补全必填项，并确认联系方式格式与隐私同意。';return;}
fm.innerHTML='<p role="status"><b>已收到，我们会尽快联系你。</b></p>'};
var ck=document.getElementById('cookie');
try{if(ck&&!localStorage.getItem('tpl-cookie'))ck.classList.add('show')}catch(e){}
var cb=document.getElementById('cookieOk');
if(cb)cb.onclick=function(){ck.classList.remove('show');try{localStorage.setItem('tpl-cookie','1')}catch(e){}};
})();
"""

def esc(s): return html.escape(str(s))

def quality(t):
    layout=t[7]; score=90+(2 if layout in (3,5) else 1 if layout in (0,4) else 0)+(1 if len(t[9])>=4 else 0)
    return min(score,97)

FULLSTACK = {"admin-analytics","admin-crm","shop-fashion","shop-grocery","saas-ai","saas-finance",
 "saas-pricing","auth-login","auth-modal","docs-dev","docs-help","landing-saas","estate-agency",
 "medical-clinic","community-forum","gov-portal","saas-status","creator-newsletter",
 "jobs-board","marketplace-used","knowledge-pay","logistics","coworking","local-life"}
DB_TABLES = {"电商":"products/orders/users","后台":"users/records/audit_log","SaaS":"tenants/users/subscriptions",
 "工具页":"users/sessions","文档":"articles/categories","社区":"users/posts/comments","政务":"services/applications"}
def layers_of(t):
    slug,cat=t[0],t[1]; full = slug in FULLSTACK
    tables = DB_TABLES.get(cat,"contents/inquiries/users")
    if full:
        return {"type":"fullstack",
          "frontend":{"status":"included","detail":"本模板单文件页面（三端响应式）",
            "pages":"首页/列表/详情/联系（单页分区）","components":"导航/Hero/卡片/FAQ/表单/页脚",
            "styles":"CSS 变量主题、深色模式、打印样式","interaction":"筛选/深色/中英切换/Cookie/表单校验"},
          "backend":{"status":"included-spec","detail":"REST API 规格见 templates/STACK.md",
            "api":"/api/items /api/inquiries /api/auth","auth":"PBKDF2+HttpOnly session+CSRF+RBAC",
            "business":"内容/订单/咨询处理与状态流转","jobs":"定时备份、通知发送、数据导出"},
          "database":{"status":"included-spec","detail":f"SQLite/PostgreSQL：{tables}",
            "schema":tables,"indexes":"主键+状态/创建时间索引","migration":"版本化迁移脚本","backup":"定时 .backup/逻辑导出"},
          "admin":{"status":"included-spec","detail":"管理后台规格见 STACK.md",
            "users":"账号/角色/权限","content":"内容与页面编辑、版本回滚","data":"统计看板/导出","settings":"站点/主题/导航设置"},
          "deploy":{"status":"included-spec","detail":"Docker + 反代部署说明（见 STACK.md）",
            "build":"静态导出或镜像构建","release":"GitHub Pages/服务器发布","monitor":"/api/health 健康检查",
            "logs":"访问/错误/审计日志","rollback":"版本快照一键回滚"}}
    return {"type":"frontend",
      "frontend":{"status":"included","detail":"本模板单文件页面（三端响应式）",
        "pages":"首页/列表/详情/联系（单页分区）","components":"导航/Hero/卡片/FAQ/表单/页脚",
        "styles":"CSS 变量主题、深色模式、打印样式","interaction":"筛选/深色/中英切换/Cookie/表单校验"},
      "backend":{"status":"optional","detail":"可选：表单接口或 Headless CMS",
        "api":"可选 /api/inquiries","auth":"可选：后台登录鉴权","business":"可选：咨询/订阅处理","jobs":"可选：通知/导出任务"},
      "database":{"status":"optional","detail":f"可选：{tables}（SQLite 起步）",
        "schema":tables,"indexes":"按需建索引","migration":"可选迁移脚本","backup":"可选定时备份"},
      "admin":{"status":"optional","detail":"可选：复用仓库后台 /admin",
        "users":"可选账号角色","content":"可选内容编辑","data":"可选统计导出","settings":"可选站点设置"},
      "deploy":{"status":"included-spec","detail":"任意静态托管直接部署",
        "build":"无需构建/静态导出","release":"GitHub Pages/Nginx","monitor":"可选可用性巡检",
        "logs":"托管平台访问日志","rollback":"Git 历史回退"}}

# ---- 内容层级:正常 8 级,复杂更多,简单更少 ----
LEVEL_BASE = ["L1 分类定位","L2 页面结构","L3 区块组件","L4 组件变体","L5 样式主题",
              "L6 交互状态","L7 数据与接口","L8 管理与运维"]
LEVEL_EXTRA = ["L9 业务流程（交易/审批/权限）","L10 异常处理与审计","L11 多租户与扩展"]
LEVEL_COUNT = {"工具页":6,"落地页":7,"作品集":7,"博客":8,"文档":8,"企业站":8,
  "餐厅":8,"教育":8,"医疗":8,"房产":8,"活动":8,"旅行酒店":8,"健身美容":8,
  "宠物":8,"非营利":8,"法律金融":9,"社区":9,"政务":9,"SaaS":10,"电商":10,"后台":11,
  "招聘":9,"物流":9,"文化展览":8,"视频":8,"体育":8}
def content_levels(t):
    n = LEVEL_COUNT.get(t[1], 8)
    structure = (LEVEL_BASE + LEVEL_EXTRA)[:n]
    return {"level": n, "baseline": 8, "structure": structure,
            "completeness": f"{n}/{n}"}
# ---- 最细粒度标注:组件变体等 ----
def detail_of(t):
    slug,cat,layout = t[0],t[1],t[7]
    nav = {3:"侧边栏导航（折叠/高亮）"}.get(layout,"顶部导航（Logo/链接/工具按钮）")
    return {
      "frontend":{
        "pages":["首页分区","列表/推荐区","FAQ区","联系区"],
        "components":{"nav":nav,"hero":STYLES[layout]+" Hero","cards":"服务卡/商品卡（筛选）",
          "forms":"联系表单（校验/蜜罐/成功态）","faq":"手风琴折叠","footer":"多列页脚",
          "modal":"Cookie 提示浮层","buttons":"主按钮/幽灵按钮/工具按钮"},
        "styles":{"theme":"CSS 变量配色","dark":"深色模式","responsive":"桌面/平板/手机三断点",
          "print":"打印样式","a11y":"焦点态/跳过链接/aria-label"},
        "interaction":["分类筛选","深色切换","中英切换","表单校验","Cookie 同意"]},
      "backend":{"api":["GET 列表","POST 表单","POST 登录"],"auth":["密码哈希","session","CSRF","RBAC"],
        "business":["状态流转","校验规则"],"jobs":["备份","通知","导出"]},
      "database":{"schema":DB_TABLES.get(cat,"contents/inquiries/users").split("/"),
        "indexes":["主键","状态+时间"],"migration":["版本化脚本"],"backup":["定时备份","恢复演练"]},
      "admin":{"users":["账号","角色"],"content":["编辑","版本回滚"],"data":["看板","导出"],"settings":["站点","主题","导航"]},
      "deploy":{"build":["静态导出"],"release":["Pages/服务器"],"monitor":["健康检查"],"logs":["访问","错误","审计"],"rollback":["快照回滚"]},
    }

def meta_of(t):
    slug,cat,name,brand,tagline,desc,pal,layout,feats,items,stats=t
    q=quality(t)
    return {
      "id":f"tpl-{slug}","slug":slug,"name":name,"brand":brand,"tagline":tagline,
      "description":desc,"version":"1.1.0","author":"Zhang Dawei / curzydj8","license":"MIT",
      "original":True,
      "category":{"primary":primary_of(cat),"secondary":cat,"tertiary":name},
      "style":STYLES[layout],"layout":layout,"accent":pal[2],
      "tags":[cat,name,primary_of(cat)]+feats,
      "features":feats+["responsive","dark-mode","i18n-zh-en","seo-jsonld","wcag-focus","print","cookie-consent","form-honeypot"],
      "compatibility":{"framework":"HTML/CSS/JS","styling":"inline CSS","browsers":"Chrome/Safari/Firefox/Edge latest 2"},
      "metrics":{"qualityScore":q,"qualityGrade":"A" if q>=93 else "B","complexity":"Medium" if layout in (3,5) else "Low"},
      "preview":f"{slug}/index.html","metaFile":f"{slug}/template.json",
      "devices":{"desktop":">1024px","tablet":"641-1024px","mobile":"<=640px","previewSwitcher":"../preview.html?slug="+slug},
      "layers":layers_of(t),"contentLevels":content_levels(t),"detail":detail_of(t),
      "updatedAt":"2026-12-25",
    }

# ---- 内容完整度升级:按分类生成具体文案(关于/流程/评价/FAQ/保障) ----
def _kind(cat):
    if cat in ("电商",): return "shop"
    if cat in ("SaaS","后台","工具页","文档"): return "saas"
    if cat in ("博客","作品集","视频","音乐","游戏"): return "content"
    if cat in ("政务","社区","非营利"): return "public"
    return "service"

PROCESS = {
 "shop": [("挑选商品","按分类筛选或搜索，找到合适的商品，查看规格与评价。"),("确认订单","填写收货信息，确认价格、优惠与配送时效。"),("支付发货","支持主流支付方式，订单状态实时可查。"),("售后保障","签收后有问题先联系客服，按承诺处理退换。")],
 "saas": [("注册试用","邮箱注册即可开始，免费版无需绑卡。"),("接入配置","按文档完成接入，遇到问题有支持协助。"),("团队协作","邀请成员、分配权限，数据实时同步。"),("持续升级","功能持续迭代，重要变更提前通知。")],
 "content": [("浏览内容","按专栏或分类浏览，找到感兴趣的内容。"),("订阅关注","订阅后第一时间收到更新通知。"),("互动反馈","留言或邮件反馈，你的意见会被认真阅读。"),("分享传播","把喜欢的内容分享给朋友，一起讨论。")],
 "public": [("了解事项","先看办事指南，确认条件与所需材料。"),("在线办理","按步骤填写提交，进度可随时查询。"),("审核反馈","受理后按时限反馈，补正会明确告知。"),("评价监督","办结后可评价，意见进入改进清单。")],
 "service": [("咨询沟通","留下联系方式或直接来电，先聊清需求。"),("方案报价","给出明确方案、价格与时间，不藏费用。"),("确认预约","确认后锁定档期，提前提醒不爽约。"),("交付售后","按承诺交付，后续问题有专人跟进。")],
}
REVIEWS = {
 "shop": [("下单到收货很快，包装仔细，东西和页面描述一致。","陈女士 · 复购客户"),("价格透明，没有隐藏费用，客服回复也及时。","刘先生 · 首次购买"),("退换处理干脆，这点比很多店都强。","王女士 · 会员")],
 "saas": [("接入半天就跑通了，文档写得很清楚。","李工 · 技术负责人"),("团队用了三个月，稳定性没出过问题。","张经理 · 运营负责人"),("支持响应快，提的需求下个版本就有了。","赵女士 · 产品经理")],
 "content": [("每期都看，观点有料不注水。","读者 · 订阅两年"),("写得很清楚，复杂问题讲得明白。","读者 · 同行"),("已经推荐给整个团队了。","读者 · 部门主管")],
 "public": [("材料清单写得很清楚，一次就办完了。","市民 · 办事群众"),("进度能查，不用反复跑窗口。","市民 · 企业经办人"),("反馈很及时，问题解决了。","市民 · 咨询群众")],
 "service": [("沟通顺畅，报价和最后结算一致，没有加价。","周女士 · 客户"),("做事细致，进度随时能问到。","吴先生 · 客户"),("已经推荐给朋友了，靠谱。","郑女士 · 老客户")],
}
def faq_items(t):
    slug,cat,name,brand,tagline,desc,pal,layout,feats,items,stats=t
    k=_kind(cat)
    base=[(f"{brand}主要提供什么？",desc),
          ("如何开始？","填写下方表单或直接联系我们，工作时间内回复，先确认需求再给方案。"),
          ("价格如何确定？","页面标注为参考价或起价，最终以确认的方案为准，确认前不收费、无隐藏费用。")]
    extra={
     "shop":[("发货与配送要多久？","现货订单尽快发出，配送时效以订单页预估为准，偏远地区略有延迟。"),
             ("可以退换货吗？","符合退换条件的商品可按售后政策处理，联系客服即可办理。"),
             ("支付方式有哪些？","支持主流在线支付，支付过程加密，订单信息仅用于履约。")],
     "saas":[("有免费试用吗？","有免费版或试用期，先验证效果再决定是否付费升级。"),
             ("数据安全如何保障？","传输加密、权限分级、定期备份，重要操作留审计记录。"),
             ("可以私有部署吗？","企业版支持私有部署与专属支持，具体方案联系销售确认。")],
     "content":[("更新频率如何？","按页面标注的节奏更新，订阅后会收到通知。"),
             ("可以转载或引用吗？","注明出处即可引用片段，整篇转载请先联系授权。"),
             ("如何反馈或投稿？","通过下方表单或邮件联系，认真阅读每一条反馈。")],
     "public":[("办理需要哪些材料？","办事指南中列明材料清单，提交前请逐项核对。"),
             ("办理时限是多久？","受理后按公开时限办结，进度可在线查询。"),
             ("不满意如何反映？","可通过监督渠道反映，意见会登记并反馈处理结果。")],
     "service":[("可以定制吗？","可以，说明你的需求，我们给出方案与报价，确认后再开始。"),
             ("售后如何保障？","所有服务均有明确的交付标准与售后承诺，问题有专人跟进。"),
             ("服务范围覆盖哪里？","以页面标注为准，范围外需求可先咨询确认。")],
    }[k]
    return base+extra

def content_sections(t, m):
    slug,cat,name,brand,tagline,desc,pal,layout,feats,items,stats=t
    k=_kind(cat); level=m["contentLevels"]["level"]
    feat_desc=[lambda f: f"围绕「{f}」提供完整服务：{desc}具体范围与标准在确认方案时逐项说明。",
               lambda f: f"「{f}」是{brand}的核心能力之一，流程透明、进度可查，交付有明确验收标准。",
               lambda f: f"选择{brand}的{f}，省去反复沟通：一次确认，全程跟进，结果可验证。"]
    feat_cards="".join(f'<div class="card"><h3>{esc(f)}</h3><p class="meta">{esc(feat_desc[i%3](f))}</p></div>' for i,f in enumerate(feats))
    steps="".join(f'<div class="step"><b aria-hidden="true">{i+1}</b><h3>{esc(a)}</h3><p class="meta">{esc(b)}</p></div>' for i,(a,b) in enumerate(PROCESS[k]))
    reviews="".join(f'<figure class="card"><blockquote class="quote">“{esc(a)}”</blockquote><footer>—— {esc(b)}</footer></figure>' for a,b in REVIEWS[k])
    faqs="".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q,a in faq_items(t))
    stats_line=" · ".join(stats)
    about=f"""<section id="about" aria-label="关于我们"><h2 data-i18n="sec.about">关于我们</h2><p class="sub">{esc(brand)} · {esc(name)}</p>
<p style="max-width:760px">{esc(desc)}{esc(tagline)}。我们把{esc('、'.join(feats))}做成标准化流程：需求先确认、价格先说清、进度可查询、交付有验收。{esc(stats_line)}——这些数字来自真实运营，持续更新。</p></section>"""
    process=f'<section id="process" aria-label="服务流程"><h2 data-i18n="sec.process">服务流程</h2><p class="sub">四步走完，每一步都清楚</p><div class="steps">{steps}</div></section>'
    review_sec=f'<section id="reviews" aria-label="客户评价"><h2 data-i18n="sec.reviews">客户评价</h2><p class="sub">真实反馈，持续改进</p><div class="grid">{reviews}</div></section>'
    guarantee=f"""<section aria-label="保障承诺"><h2>保障承诺</h2><p class="sub">说到做到，写进页面</p><div class="grid">
<div class="card"><h3>价格透明</h3><p class="meta">确认前报价、确认后不加价，页面价格与结算一致。</p></div>
<div class="card"><h3>交付标准</h3><p class="meta">每项服务有明确交付物与验收方式，不达标免费返工或按约处理。</p></div>
<div class="card"><h3>隐私保护</h3><p class="meta">联系方式仅用于回复咨询，不出售、不滥发，可随时要求删除。</p></div>
<div class="card"><h3>售后跟进</h3><p class="meta">交付不是结束，后续问题有专人跟进到解决。</p></div></div></section>"""
    extra=""
    if level>=9:
        extra+=f"""<section aria-label="案例与数据"><h2>案例与数据</h2><p class="sub">用结果说话</p><div class="grid">
<div class="card"><h3>{esc(stats[0])}</h3><p class="meta">{esc(brand)}的规模与口碑，来自持续运营积累。</p></div>
<div class="card"><h3>{esc(stats[1] if len(stats)>1 else stats[0])}</h3><p class="meta">关键指标公开可查，不夸大、不注水。</p></div>
<div class="card"><h3>{esc(stats[2] if len(stats)>2 else stats[0])}</h3><p class="meta">服务能力与响应承诺，写进流程、落到每单。</p></div></div></section>"""
    if level>=10:
        extra+=f"""<section aria-label="安全与集成"><h2>安全与集成</h2><p class="sub">复杂系统也要稳</p><div class="grid">
<div class="card"><h3>权限与审计</h3><p class="meta">角色分级、最小权限，重要操作留审计日志可追溯。</p></div>
<div class="card"><h3>数据备份</h3><p class="meta">定时备份与恢复演练，异常时有明确回滚路径。</p></div>
<div class="card"><h3>开放集成</h3><p class="meta">提供 API 与导出能力，可与现有系统对接，不锁数据。</p></div>
<div class="card"><h3>异常处理</h3><p class="meta">失败有提示、有重试、有人工兜底，不假装成功。</p></div></div></section>"""
    faq_sec=f'<section class="faq" id="faq" aria-label="常见问题"><h2 data-i18n="sec.faq">常见问题</h2><p class="sub">下单或预约前先看这里</p>{faqs}</section>'
    return feat_cards, about, process, review_sec, guarantee, extra, faq_sec

def footer_html(t, m):
    slug,cat,name,brand,tagline,desc,pal,layout,feats,items,stats=t
    feat_links="".join(f'<a href="#items">{esc(f)}</a>' for f in feats)
    return f"""<footer class="foot" aria-label="页脚">
<div><div class="logo">{esc(brand)}<i>.</i></div><p>{esc(desc)}</p><p>{esc(tagline)}</p></div>
<div><h3>快速导航</h3><a href="#about">关于我们</a><a href="#items">精选推荐</a><a href="#process">服务流程</a><a href="#reviews">客户评价</a><a href="#faq">常见问题</a></div>
<div><h3>核心服务</h3>{feat_links}<a href="#contact">联系我们</a></div>
<div><h3>联系与说明</h3><p>工作时间：周一至周六 9:00–18:00</p><p>回复时效：工作时间内尽快回复</p><p>本页为原创开源模板示例，品牌与数据为演示内容。</p></div>
</footer><div class="footbar"><span>© 2026 {esc(brand)} · {esc(name)}模板</span><span>原创模板 v{m["version"]} · MIT 许可 · 质量 {m["metrics"]["qualityGrade"]} {m["metrics"]["qualityScore"]} · 内容层级 {m["contentLevels"]["level"]} 级</span></div>"""


def render(t):
    slug, cat, name, brand, tagline, desc, pal, layout, feats, items, stats = t
    bg, ink, ac, ac2 = pal
    m = meta_of(t)
    feat_cards, about_sec, process_sec, review_sec, guarantee_sec, extra_sec, faq_sec = content_sections(t, m)
    cats = ["精选", "热门", "新品", "推荐"]
    item_cards = "".join(
        f'<div class="card" data-cat="{cats[i%4]}"><h3>{esc(a)}</h3><p class="meta">{esc(b)} · {cats[i%4]}</p><p class="meta">{esc(brand)}精选，规格与交付以确认方案为准。</p><p class="price">{esc(c)}</p><p style="margin-top:10px"><a href="#contact" aria-label="咨询详情 →：{esc(a)}">咨询详情 →</a></p></div>'
        for i, (a, b, c) in enumerate(items))
    filter_btns = '<button class="on" data-f="all">全部</button>' + "".join(f'<button data-f="{c}">{c}</button>' for c in cats)
    stats_html = "".join(f"<span>{esc(s)}</span>" for s in stats)
    tools = '<button class="toolbtn" id="themeBtn" aria-label="切换深色模式">深色</button> <button class="toolbtn" id="langBtn" aria-label="EN：切换语言 Switch language">EN</button>'
    hero_inner = (f'<span class="tag">{esc(m["category"]["primary"])} › {esc(cat)} › {esc(name)}</span>'
      f'<h1>{esc(tagline)}</h1><p>{esc(desc)}</p>'
      f'<a class="btn" href="#items" data-i18n="cta.start">立即开始</a> '
      f'<a class="btn ghost" href="#contact" data-i18n="cta.contact">联系我们</a>'
      f'<div class="stats">{stats_html}</div>')
    if layout == 0:
        hero = f'<div class="hero split"><div>{hero_inner}</div><div class="visual" role="img" aria-label="{esc(brand)}"><b>{esc(brand)}<br>{esc(tagline)}</b></div></div>'
    elif layout == 1:
        hero = f'<div class="hero center">{hero_inner}</div>'
    elif layout == 5:
        hero = f'<div class="hero">{hero_inner}<div class="bento">' + "".join(f"<div>{esc(f)}</div>" for f in feats + [tagline]) + "</div></div>"
    elif layout == 4:
        hero = f'<div class="hero mag"><span class="tag">{esc(cat)}</span><h1>{esc(tagline)}</h1><p class="lead">{esc(desc)}</p><div class="stats">{stats_html}</div></div>'
    else:
        hero = f'<div class="hero">{hero_inner}</div>'
    body_sections = f"""
<section aria-label="核心服务"><h2><span data-i18n="sec.why" data-suffix="{esc(brand)}">为什么选择{esc(brand)}</span></h2><p class="sub">核心服务与能力</p><div class="grid">{feat_cards}</div></section>
{about_sec}<section id="items" aria-label="精选推荐"><h2 data-i18n="sec.items">精选推荐</h2><p class="sub">可按分类筛选</p><div class="filters" role="group" aria-label="筛选">{filter_btns}</div><div class="grid">{item_cards}</div></section>
{process_sec}{review_sec}{guarantee_sec}{extra_sec}{faq_sec}
<section id="contact" aria-label="联系我们"><h2 data-i18n="sec.contact">联系我们</h2><p class="sub">留下联系方式，我们尽快回复</p>
<form novalidate aria-describedby="formHint"><p class="sub" id="formHint">带 * 为必填；提交仅用于回复咨询。</p>
<label>称呼 *<input required name="name" autocomplete="name" placeholder="你的称呼"></label>
<label>联系方式 *<input required name="contact" autocomplete="email" inputmode="email" placeholder="手机号或邮箱"></label>
<label>咨询意向<select name="intent"><option>了解详情</option><option>预约/下单</option><option>定制需求</option><option>售后问题</option><option>合作洽谈</option></select></label>
<label>内容<textarea rows="3" name="msg" placeholder="想咨询的内容"></textarea></label>
<label class="consent"><input type="checkbox" name="consent" required><span>我同意将联系方式用于回复本次咨询（隐私说明见页脚）。</span></label>
<p class="formmsg" role="status" aria-live="polite"></p>
<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<button class="btn" data-i18n="form.submit">提交</button></form></section>"""
    ly=m["layers"]
    layer_rows="".join(f'<div class="card"><h3>{k}</h3><p class="meta">{esc(v["status"])}</p><p class="meta">{esc(v["detail"])}</p></div>'
        for k,v in [("前端 Frontend",ly["frontend"]),("后端 Backend",ly["backend"]),("数据库 Database",ly["database"]),("管理后台 Admin",ly["admin"]),("部署运维 Deploy",ly["deploy"])])
    body_sections += f'<section aria-label="五层构成"><h2>五层构成（{esc(ly["type"])}）</h2><p class="sub">前端 / 后端 / 数据库 / 管理后台 / 部署运维 · 三端同步：桌面 &gt;1024 · 平板 641-1024 · 手机 ≤640 · 内容层级 {m["contentLevels"]["level"]} 级（基准 8 级）：{esc(" / ".join(m["contentLevels"]["structure"]))}</p><div class="grid">{layer_rows}</div></section>'
    cookie = ('<div class="cookie" id="cookie" role="dialog" aria-label="Cookie 提示">'
              '<span data-i18n="cookie">本站使用 Cookie 改善体验。</span>'
              '<button id="cookieOk" data-i18n="cookie.ok">接受</button></div>')
    if layout == 3:
        side_links = "".join(f'<a class="{"on" if i==0 else ""}" href="#items">{esc(x)}</a>' for i, x in enumerate(["总览"] + feats + ["设置"]))
        body = (f'<a class="skip" href="#main">跳到正文</a><div class="side"><aside><div class="logo">{esc(brand)}<i>.</i></div>{side_links}'
                f'<p style="margin:18px 0">{tools}</p><p><a href="../index.html">← <span data-i18n="nav.lib">模板库</span></a></p></aside>'
                f'<main id="main">{hero}{body_sections}{footer_html(t, m)}</main></div>{cookie}')
    else:
        body = f"""<a class="skip" href="#main">跳到正文</a><div class="wrap"><nav aria-label="主导航"><div class="logo">{esc(brand)}<i>.</i></div>
<div class="links"><a href="#about" data-i18n="nav.about">关于</a><a href="#items" data-i18n="nav.items">推荐</a><a href="#process" data-i18n="nav.process">流程</a><a href="#reviews" data-i18n="nav.reviews">评价</a><a href="#faq" data-i18n="nav.faq">问答</a><a href="#contact" data-i18n="nav.contact">联系</a><a href="../index.html" data-i18n="nav.lib">模板库</a>{tools}</div></nav>
<main id="main">{hero}{body_sections}{footer_html(t, m)}</main></div>{cookie}"""
    faq_ld = {"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,
        "acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq_items(t)]}
    crumb_ld = {"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":m["category"]["primary"]},
        {"@type":"ListItem","position":2,"name":cat},
        {"@type":"ListItem","position":3,"name":name}]}
    jsonld = json.dumps({"@context":"https://schema.org","@graph":[
        {"@type":"WebSite","name":brand,"description":desc,"inLanguage":"zh-CN"},
        faq_ld, crumb_ld]}, ensure_ascii=False)
    keywords = ",".join([brand, name, cat] + feats)
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(brand)} · {esc(name)}模板</title><meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(brand)} · {esc(name)}模板"><meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website"><meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{esc(brand)} · {esc(name)}模板">
<meta name="twitter:description" content="{esc(desc)}"><meta name="keywords" content="{esc(keywords)}">
<meta name="robots" content="index,follow"><meta name="author" content="{esc(brand)}">
<meta name="theme-color" content="{ac}">
<script type="application/ld+json">{jsonld}</script>
<style>:root{{--bg:{bg};--ink:{ink};--ac:{ac};--ac2:{ac2}}}{CSS}</style></head>
<body>{body}<script>{JS}</script></body></html>"""

def main():
    os.makedirs(OUT, exist_ok=True)
    catalog = [meta_of(t) for t in T]
    for t, m in zip(T, catalog):
        d = os.path.join(OUT, t[0]); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as fh: fh.write(render(t))
        with open(os.path.join(d, "template.json"), "w", encoding="utf-8") as fh:
            json.dump(m, fh, ensure_ascii=False, indent=1)
    primaries = sorted({c["category"]["primary"] for c in catalog})
    secondaries = sorted({c["category"]["secondary"] for c in catalog})
    styles = sorted({c["style"] for c in catalog})
    taxonomy = {p: sorted({c["category"]["secondary"] for c in catalog if c["category"]["primary"]==p}) for p in primaries}

    tree = {
      "category":{"primary":primaries,"secondary":secondaries,"tertiary":"具体模板",
        "style":styles,"device":["桌面 >1024","平板 641-1024","手机 ≤640"]},
      "layers":{
        "frontend":{"pages":["首页","列表","详情","联系","状态页"],
          "components":{"nav":["顶部导航","侧边栏导航"],"hero":["分栏","居中","深色","杂志","Bento"],
            "cards":["服务卡","商品卡","数据卡"],"forms":["联系表单","登录表单","搜索框"],
            "modal":["Cookie 浮层","登录弹窗"],"faq":["手风琴"],"footer":["多列页脚"]},
          "styles":["主题变量","深色模式","响应式断点","打印","无障碍"],
          "interaction":["筛选","搜索","收藏","对比","中英切换","表单校验"]},
        "backend":{"api":["列表","详情","提交","登录"],"auth":["密码哈希","session","CSRF","RBAC"],
          "business":["状态流转","校验","计费"],"jobs":["备份","通知","导出","巡检"]},
        "database":{"schema":["users","contents","orders","inquiries","audit_log"],
          "indexes":["主键","状态+时间","唯一约束"],"migration":["版本化","回滚"],
          "backup":["定时备份","异地留存","恢复演练"]},
        "admin":{"users":["账号","角色","权限"],"content":["编辑","拖拽","版本回滚"],
          "data":["看板","导出","审计"],"settings":["站点","主题","导航","页脚"]},
        "deploy":{"build":["静态导出","镜像构建"],"release":["Pages","服务器","容器"],
          "monitor":["健康检查","可用性巡检"],"logs":["访问","错误","审计"],"rollback":["快照","Git 回退"]}},
      "contentLevels":{"baseline":8,"rule":"正常 8 级，复杂类型更多，简单类型更少",
        "bySecondary":LEVEL_COUNT,"structure":LEVEL_BASE+LEVEL_EXTRA},
    }
    with open(os.path.join(OUT, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"schemaVersion":"2.1","count":len(catalog),"license":"MIT",
                   "taxonomy":taxonomy,"taxonomyTree":tree,"synonyms":SYNONYMS,"templates":catalog}, fh, ensure_ascii=False, indent=1)
    def tree_md(node, depth=0):
        lines=[]
        if isinstance(node, dict):
            for k,v in node.items():
                lines.append("  "*depth+f"- {k}")
                lines += tree_md(v, depth+1)
        elif isinstance(node, list):
            for v in node: lines.append("  "*depth+f"- {v}")
        else:
            lines.append("  "*depth+f"- {node}")
        return lines
    tax_md = "# 完整多级分类树\n\n分类（一/二/三级、版式、三端）× 五层细分（前端页面/组件/样式/交互、后端 API/鉴权/业务/任务、数据库表结构/索引/迁移/备份、管理后台用户/内容/数据/设置、部署运维构建/发布/监控/日志/回滚），下钻到组件变体粒度。\n\n内容层级：正常 8 级为基准，复杂类型更多（电商/SaaS 10 级、后台 11 级），简单类型更少（工具页 6 级、落地页/作品集 7 级）。每模板在 catalog 的 contentLevels 与 detail 字段按最细粒度标注。\n\n" + "\n".join(tree_md(tree)) + "\n"
    with open(os.path.join(OUT,"TAXONOMY.md"),"w",encoding="utf-8") as fh: fh.write(tax_md)
    cards = "".join(
        f'<div class="card" data-primary="{esc(c["category"]["primary"])}" data-secondary="{esc(c["category"]["secondary"])}" '
        f'data-style="{esc(c["style"])}" data-quality="{c["metrics"]["qualityScore"]}" data-slug="{esc(c["slug"])}" '
        f'data-text="{esc(c["name"]+c["brand"]+c["tagline"]+c["category"]["primary"]+c["category"]["secondary"]+c["style"]+" ".join(c["tags"]))}">'
        f'<div class="swatch" style="background:{c["accent"]}"></div>'
        f'<p class="meta">{esc(c["category"]["primary"])} › {esc(c["category"]["secondary"])} › {esc(c["category"]["tertiary"])}</p>'
        f'<h3>{esc(c["name"])} · {esc(c["brand"])}</h3><p class="meta">{esc(c["tagline"])}</p>'
        f'<p class="meta">{esc(c["style"])} · v{c["version"]} · 质量 {c["metrics"]["qualityGrade"]} {c["metrics"]["qualityScore"]}</p>'
        f'<p class="meta">三端同步 · {esc(c["layers"]["type"])}</p>'
        f'<p class="price"><a href="preview.html?slug={esc(c["slug"])}">三端预览 →</a> <a href="{c["preview"]}">直接打开</a> '
        f'<button class="toolbtn fav" data-slug="{esc(c["slug"])}" aria-label="收藏">收藏</button> '
        f'<label class="meta"><input type="checkbox" class="cmp" value="{esc(c["slug"])}"> 对比</label></p></div>'
        for c in catalog)
    def btns(vals, attr):
        return f'<button class="on" data-{attr}="all">全部</button>' + "".join(f'<button data-{attr}="{esc(v)}">{esc(v)}</button>' for v in vals)
    index = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>开源模板库 · {len(catalog)} 个原创模板</title>
<meta name="description" content="多级分类的原创开源网站模板库，MIT 许可，可搜索筛选收藏对比。">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"WebSite","name":"开源模板库","description":"{len(catalog)} 个原创模板"}}</script>
<style>:root{{--bg:#f7f5f0;--ink:#1c2430;--ac:#b3541e;--ac2:#e8dcc8}}{CSS}
.swatch{{height:10px;border-radius:99px;margin-bottom:16px}}#q{{max-width:420px;margin-bottom:16px}}
.lbl{{font-weight:800;margin:14px 0 8px}}#compare{{position:sticky;bottom:0;background:var(--ink);color:var(--bg);padding:14px 18px;border-radius:14px;display:none;margin-top:20px}}</style></head>
<body><a class="skip" href="#grid">跳到模板列表</a><div class="wrap">
<nav aria-label="主导航"><div class="logo">开源模板库<i>.</i></div><div class="links"><a href="../index.html">站点首页</a><a href="catalog.json">catalog.json</a>
<button class="toolbtn" id="themeBtn" aria-label="切换深色模式">深色</button></div></nav>
<div class="hero"><span class="tag">{len(catalog)} 个原创模板 · {len(primaries)} 个一级分类 · {len(secondaries)} 个二级分类 · MIT 许可</span>
<h1>挑一个模板，改成你的网站</h1><p>全部原创实现，可自由使用、修改与商用，保留许可声明即可。每个模板都是独立单文件 HTML，带 template.json 元数据，打开即可预览，复制文件夹就能用。</p></div>
<input id="q" type="search" aria-label="搜索模板" placeholder="搜索模板、分类或关键词（支持同义词）…">
<p class="lbl">一级分类</p><div class="filters" id="fPrimary">{btns(primaries,'primary')}</div>
<p class="lbl">二级分类</p><div class="filters" id="fSecondary">{btns(secondaries,'secondary')}</div>
<p class="lbl">版式风格</p><div class="filters" id="fStyle">{btns(styles,'style')}</div>
<p class="lbl">排序 <select id="sort" aria-label="排序" style="width:auto;padding:8px 12px">
<option value="quality">质量分</option><option value="name">名称</option><option value="fav">收藏优先</option></select>
<span id="count" class="meta"></span></p>
<div class="grid" id="grid">{cards}</div>
<p id="empty" class="sub" style="display:none">没有匹配的模板，换个关键词试试。</p>
<div id="compare" role="region" aria-label="模板对比"></div>
<footer><span>原创模板库 · MIT</span><span>共 {len(catalog)} 个模板 · catalog schema v2</span></footer></div>
<script>
var SYN={json.dumps(SYNONYMS,ensure_ascii=False)};
var cur={{primary:'all',secondary:'all',style:'all'}};
var favs=[];try{{favs=JSON.parse(localStorage.getItem('tpl-favs')||'[]')}}catch(e){{}}
function markFavs(){{document.querySelectorAll('.fav').forEach(function(b){{b.textContent=favs.indexOf(b.dataset.slug)>-1?'已收藏':'收藏'}})}}
document.querySelectorAll('.fav').forEach(function(b){{b.onclick=function(){{var i=favs.indexOf(b.dataset.slug);
if(i>-1)favs.splice(i,1);else favs.push(b.dataset.slug);
try{{localStorage.setItem('tpl-favs',JSON.stringify(favs))}}catch(e){{}}markFavs();apply()}}}});
function apply(){{var q=document.getElementById('q').value.trim().toLowerCase();var terms=q?[q]:[];
Object.keys(SYN).forEach(function(k){{if(q&&(k.indexOf(q)>-1||SYN[k].join(' ').indexOf(q)>-1))terms=terms.concat([k],SYN[k])}});
var cards=[].slice.call(document.querySelectorAll('#grid .card'));var n=0;
cards.forEach(function(c){{var ok=(cur.primary==='all'||c.dataset.primary===cur.primary)
&&(cur.secondary==='all'||c.dataset.secondary===cur.secondary)
&&(cur.style==='all'||c.dataset.style===cur.style)
&&(!q||terms.some(function(t){{return c.dataset.text.toLowerCase().indexOf(t.toLowerCase())>-1}}));
c.style.display=ok?'':'none';if(ok)n++}});
var mode=document.getElementById('sort').value;
cards.sort(function(a,b){{if(mode==='name')return a.dataset.slug.localeCompare(b.dataset.slug);
if(mode==='fav')return (favs.indexOf(b.dataset.slug)>-1)-(favs.indexOf(a.dataset.slug)>-1);
return b.dataset.quality-a.dataset.quality}});
var g=document.getElementById('grid');cards.forEach(function(c){{g.appendChild(c)}});
document.getElementById('empty').style.display=n?'none':'';
document.getElementById('count').textContent=' 显示 '+n+' / '+cards.length+' 个'}}
[['fPrimary','primary'],['fSecondary','secondary'],['fStyle','style']].forEach(function(pair){{
document.querySelectorAll('#'+pair[0]+' button').forEach(function(b){{b.onclick=function(){{
document.querySelectorAll('#'+pair[0]+' button').forEach(function(x){{x.classList.remove('on')}});
b.classList.add('on');cur[pair[1]]=b.dataset[pair[1]];apply()}}}})}});
document.getElementById('q').oninput=apply;document.getElementById('sort').onchange=apply;
document.querySelectorAll('.cmp').forEach(function(cb){{cb.onchange=function(){{
var sel=[].slice.call(document.querySelectorAll('.cmp:checked')).map(function(x){{return x.value}});
var box=document.getElementById('compare');
if(sel.length<2){{box.style.display='none';return}}
box.style.display='block';box.textContent='对比中：'+sel.join(' vs ')+'（详见 catalog.json 元数据）'}}}});
var root=document.documentElement;
try{{if(localStorage.getItem('tpl-theme')==='dark')root.classList.add('dark')}}catch(e){{}}
document.getElementById('themeBtn').onclick=function(){{root.classList.toggle('dark');
try{{localStorage.setItem('tpl-theme',root.classList.contains('dark')?'dark':'light')}}catch(e){{}}}};
markFavs();apply();
</script></body></html>"""
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh: fh.write(index)

    preview = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>三端预览 · 开源模板库</title>
<style>body{font-family:-apple-system,'PingFang SC',sans-serif;margin:0;background:#eceae4;color:#1c2430}
.bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:14px 18px;background:#fff;border-bottom:1px solid #ddd}
.bar b{margin-right:8px}.bar button{border:1.5px solid #b3541e;background:#fff;padding:8px 18px;border-radius:999px;cursor:pointer;font-weight:700}
.bar button.on{background:#b3541e;color:#fff}.stage{display:flex;justify-content:center;padding:22px 10px}
iframe{border:1px solid #ccc;border-radius:14px;background:#fff;height:82vh;transition:width .25s;max-width:100%}
a{color:#b3541e;font-weight:700}</style></head><body>
<div class="bar"><b id="title">三端预览</b>
<button data-w="1280" class="on">桌面 1280</button><button data-w="820">平板 820</button><button data-w="390">手机 390</button>
<a href="index.html">← 返回模板库</a><a id="direct" href="#">直接打开模板</a></div>
<div class="stage"><iframe id="frame" title="模板三端预览" width="1280"></iframe></div>
<script>
var slug=new URLSearchParams(location.search).get('slug')||'';
fetch('catalog.json').then(function(r){return r.json()}).then(function(cat){
var t=cat.templates.filter(function(x){return x.slug===slug})[0];
if(!t){document.getElementById('title').textContent='未找到模板：'+slug;return}
document.getElementById('title').textContent=t.name+' · '+t.brand+'（'+t.category.primary+' › '+t.category.secondary+'）';
var f=document.getElementById('frame');f.src=t.preview;
document.getElementById('direct').href=t.preview;
});
document.querySelectorAll('.bar button').forEach(function(b){b.onclick=function(){
document.querySelectorAll('.bar button').forEach(function(x){x.classList.remove('on')});
b.classList.add('on');document.getElementById('frame').width=b.dataset.w}});
</script></body></html>"""
    with open(os.path.join(OUT,"preview.html"),"w",encoding="utf-8") as fh: fh.write(preview)
    stack = """# 五层构成说明（前端 / 后端 / 数据库 / 管理后台 / 部署运维）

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
"""
    with open(os.path.join(OUT,"STACK.md"),"w",encoding="utf-8") as fh: fh.write(stack)
    print(f"generated {len(catalog)} templates, {len(primaries)} primary, {len(secondaries)} secondary categories")

if __name__ == "__main__":
    main()
