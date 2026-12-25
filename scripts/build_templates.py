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
]

CSS = """
*{box-sizing:border-box;margin:0}body{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:var(--bg);color:var(--ink);line-height:1.65}
a{color:inherit;text-decoration:none}.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
nav{display:flex;justify-content:space-between;align-items:center;padding:18px 0;gap:16px;flex-wrap:wrap}
.logo{font-weight:800;font-size:20px}.logo i{color:var(--ac);font-style:normal}
.links{display:flex;gap:22px;font-size:15px;opacity:.85;flex-wrap:wrap}
.btn{display:inline-block;background:var(--ac);color:#fff;padding:12px 26px;border-radius:999px;font-weight:700;border:0;cursor:pointer;font-size:15px}
.btn.ghost{background:transparent;color:var(--ink);border:1.5px solid var(--ac)}
.hero{padding:72px 0 56px}.hero h1{font-size:clamp(32px,5.4vw,56px);line-height:1.18;letter-spacing:-.5px}
.hero p{margin:18px 0 28px;font-size:18px;opacity:.82;max-width:640px}
.tag{display:inline-block;background:var(--ac2);padding:5px 14px;border-radius:999px;font-size:13px;font-weight:700;margin-bottom:18px}
.split{display:grid;grid-template-columns:1.1fr .9fr;gap:44px;align-items:center}
.visual{border-radius:24px;background:linear-gradient(140deg,var(--ac),var(--ac2));min-height:340px;display:flex;align-items:flex-end;padding:28px;color:#fff}
.visual b{font-size:26px;line-height:1.35;text-shadow:0 2px 14px rgba(0,0,0,.25)}
.center{text-align:center}.center p{margin-left:auto;margin-right:auto}
.bento{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:36px}
.bento div{background:var(--ac2);border-radius:18px;padding:26px;font-weight:700;font-size:18px}
.bento div:first-child{grid-column:span 2;background:var(--ac);color:#fff}
section{padding:52px 0}h2{font-size:30px;margin-bottom:8px}.sub{opacity:.75;margin-bottom:28px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:18px}
.card{background:rgba(127,127,127,.08);border:1px solid rgba(127,127,127,.22);border-radius:18px;padding:24px}
.card h3{margin-bottom:8px}.card .meta{opacity:.7;font-size:14px}.card .price{color:var(--ac);font-weight:800;font-size:19px;margin-top:12px}
.stats{display:flex;gap:14px;flex-wrap:wrap;margin-top:34px}.stats span{background:var(--ac2);border-radius:999px;padding:8px 18px;font-weight:700;font-size:14px}
.filters{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:22px}
.filters button{border:1.5px solid var(--ac);background:transparent;color:var(--ink);padding:7px 18px;border-radius:999px;cursor:pointer;font-size:14px}
.filters button.on{background:var(--ac);color:#fff}
.faq details{border-bottom:1px solid rgba(127,127,127,.3);padding:16px 2px}.faq summary{cursor:pointer;font-weight:700}
form{display:grid;gap:12px;max-width:520px}input,textarea,select{padding:13px 16px;border-radius:12px;border:1.5px solid rgba(127,127,127,.4);background:transparent;color:var(--ink);font-size:15px;width:100%}
footer{padding:40px 0;border-top:1px solid rgba(127,127,127,.25);opacity:.75;font-size:14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px}
.side{display:grid;grid-template-columns:230px 1fr;gap:0;min-height:100vh}
.side aside{background:var(--ac2);padding:28px 22px}.side aside a{display:block;padding:10px 12px;border-radius:10px;margin-top:6px}
.side aside a.on{background:var(--ac);color:#fff;font-weight:700}.side main{padding:34px}
.mag .lead{font-size:22px;max-width:760px}.mag .card:first-child{grid-column:span 2}
@media(max-width:760px){.split,.side{grid-template-columns:1fr}.bento{grid-template-columns:1fr}.bento div:first-child{grid-column:span 1}.hero{padding:44px 0 36px}}
"""

JS = """
document.querySelectorAll('.filters button').forEach(function(b){b.onclick=function(){
document.querySelectorAll('.filters button').forEach(function(x){x.classList.remove('on')});b.classList.add('on');
var f=b.dataset.f;document.querySelectorAll('[data-cat]').forEach(function(c){c.style.display=(f==='all'||c.dataset.cat===f)?'':'none'})}});
var fm=document.querySelector('form');if(fm)fm.onsubmit=function(e){e.preventDefault();fm.innerHTML='<p><b>已收到，我们会尽快联系你。</b></p>'};
"""

def esc(s): return html.escape(str(s))

def render(t):
    slug, cat, name, brand, tagline, desc, pal, layout, feats, items, stats = t
    bg, ink, ac, ac2 = pal
    feat_cards = "".join(f'<div class="card"><h3>{esc(f)}</h3><p class="meta">{esc(desc)}</p></div>' for f in feats)
    cats = ["精选", "热门", "新品", "推荐"]
    item_cards = "".join(
        f'<div class="card" data-cat="{cats[i%4]}"><h3>{esc(a)}</h3><p class="meta">{esc(b)} · {cats[i%4]}</p><p class="price">{esc(c)}</p></div>'
        for i, (a, b, c) in enumerate(items))
    filter_btns = '<button class="on" data-f="all">全部</button>' + "".join(f'<button data-f="{c}">{c}</button>' for c in cats)
    stats_html = "".join(f"<span>{esc(s)}</span>" for s in stats)
    hero_inner = f'<span class="tag">{esc(cat)} · {esc(name)}</span><h1>{esc(tagline)}</h1><p>{esc(desc)}</p><a class="btn" href="#items">立即开始</a> <a class="btn ghost" href="#contact">联系我们</a><div class="stats">{stats_html}</div>'
    if layout == 0:
        hero = f'<div class="hero split"><div>{hero_inner}</div><div class="visual"><b>{esc(brand)}<br>{esc(tagline)}</b></div></div>'
    elif layout == 1:
        hero = f'<div class="hero center">{hero_inner}</div>'
    elif layout == 5:
        hero = f'<div class="hero">{hero_inner}<div class="bento">' + "".join(f"<div>{esc(f)}</div>" for f in feats + [tagline]) + "</div></div>"
    elif layout == 4:
        hero = f'<div class="hero mag"><span class="tag">{esc(cat)}</span><h1>{esc(tagline)}</h1><p class="lead">{esc(desc)}</p><div class="stats">{stats_html}</div></div>'
    else:
        hero = f'<div class="hero">{hero_inner}</div>'
    body_sections = f"""
<section><h2>为什么选择{esc(brand)}</h2><p class="sub">核心服务与能力</p><div class="grid">{feat_cards}</div></section>
<section id="items"><h2>精选推荐</h2><p class="sub">可按分类筛选</p><div class="filters">{filter_btns}</div><div class="grid">{item_cards}</div></section>
<section class="faq"><h2>常见问题</h2><p class="sub">下单或预约前先看这里</p>
<details><summary>如何开始？</summary><p>填写下方表单或直接联系我们，工作时间内回复。</p></details>
<details><summary>可以定制吗？</summary><p>可以，说明你的需求，我们给出方案与报价。</p></details>
<details><summary>售后如何保障？</summary><p>所有服务均有明确的交付标准与售后承诺。</p></details></section>
<section id="contact"><h2>联系我们</h2><p class="sub">留下联系方式，我们尽快回复</p>
<form><input required placeholder="你的称呼"><input required placeholder="手机号或邮箱"><textarea rows="3" placeholder="想咨询的内容"></textarea><button class="btn">提交</button></form></section>"""
    if layout == 3:
        side_links = "".join(f'<a class="{"on" if i==0 else ""}" href="#items">{esc(x)}</a>' for i, x in enumerate(["总览"] + feats + ["设置"]))
        body = f'<div class="side"><aside><div class="logo">{esc(brand)}<i>.</i></div>{side_links}<p style="margin-top:26px"><a href="../index.html">← 模板库</a></p></aside><main>{hero}{body_sections}<footer><span>© 2026 {esc(brand)}</span><span>原创模板 · MIT</span></footer></main></div>'
    else:
        body = f"""<div class="wrap"><nav><div class="logo">{esc(brand)}<i>.</i></div>
<div class="links"><a href="#items">推荐</a><a href="#contact">联系</a><a href="../index.html">模板库</a></div></nav>
{hero}{body_sections}<footer><span>© 2026 {esc(brand)} · {esc(name)}模板</span><span>原创模板 · MIT 许可</span></footer></div>"""
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(brand)} · {esc(name)}模板</title><meta name="description" content="{esc(desc)}">
<style>:root{{--bg:{bg};--ink:{ink};--ac:{ac};--ac2:{ac2}}}{CSS}</style></head>
<body>{body}<script>{JS}</script></body></html>"""

def main():
    os.makedirs(OUT, exist_ok=True)
    catalog = []
    for t in T:
        slug, cat, name, brand, tagline, desc, pal = t[0], t[1], t[2], t[3], t[4], t[5], t[6]
        d = os.path.join(OUT, slug)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(render(t))
        catalog.append({"slug": slug, "category": cat, "name": name, "brand": brand,
                        "tagline": tagline, "description": desc, "accent": pal[2],
                        "preview": f"{slug}/index.html", "license": "MIT", "original": True})
    with open(os.path.join(OUT, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"count": len(catalog), "license": "MIT", "templates": catalog}, fh, ensure_ascii=False, indent=1)
    cats = sorted({c["category"] for c in catalog})
    cards = "".join(
        f'<div class="card" data-cat="{esc(c["category"])}" data-text="{esc(c["name"]+c["brand"]+c["tagline"]+c["category"])}">'
        f'<div class="swatch" style="background:{c["accent"]}"></div><p class="meta">{esc(c["category"])}</p>'
        f'<h3>{esc(c["name"])} · {esc(c["brand"])}</h3><p class="meta">{esc(c["tagline"])}</p>'
        f'<p class="price"><a href="{c["preview"]}">打开预览 →</a></p></div>' for c in catalog)
    btns = '<button class="on" data-f="all">全部</button>' + "".join(f'<button data-f="{esc(c)}">{esc(c)}</button>' for c in cats)
    index = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>开源模板库 · {len(catalog)} 个原创模板</title>
<style>:root{{--bg:#f7f5f0;--ink:#1c2430;--ac:#b3541e;--ac2:#e8dcc8}}{CSS}
.swatch{{height:10px;border-radius:99px;margin-bottom:16px}}#q{{max-width:420px;margin-bottom:20px}}</style></head>
<body><div class="wrap"><nav><div class="logo">开源模板库<i>.</i></div><div class="links"><a href="../index.html">站点首页</a><a href="catalog.json">catalog.json</a></div></nav>
<div class="hero"><span class="tag">{len(catalog)} 个原创模板 · {len(cats)} 个分类 · MIT 许可</span>
<h1>挑一个模板，改成你的网站</h1><p>全部原创实现，可自由使用、修改与商用，保留许可声明即可。每个模板都是独立单文件 HTML，打开即可预览，复制文件夹就能用。</p></div>
<input id="q" placeholder="搜索模板名称、分类或关键词…">
<div class="filters">{btns}</div><div class="grid" id="grid">{cards}</div>
<p id="empty" class="sub" style="display:none">没有匹配的模板，换个关键词试试。</p>
<footer><span>原创模板库 · MIT</span><span>共 {len(catalog)} 个模板</span></footer></div>
<script>
var cur='all';
function apply(){{var q=document.getElementById('q').value.trim();var n=0;
document.querySelectorAll('#grid .card').forEach(function(c){{var ok=(cur==='all'||c.dataset.cat===cur)&&(!q||c.dataset.text.indexOf(q)>-1);c.style.display=ok?'':'none';if(ok)n++}});
document.getElementById('empty').style.display=n?'none':''}}
document.querySelectorAll('.filters button').forEach(function(b){{b.onclick=function(){{
document.querySelectorAll('.filters button').forEach(function(x){{x.classList.remove('on')}});b.classList.add('on');cur=b.dataset.f;apply()}}}});
document.getElementById('q').oninput=apply;
</script></body></html>"""
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(index)
    print(f"generated {len(catalog)} templates, {len(cats)} categories")

if __name__ == "__main__":
    main()
