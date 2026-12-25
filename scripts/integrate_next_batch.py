#!/usr/bin/env python3
"""Integrate workspace/website-template-next-batch (21 templates) into the library.

Adds entries to build_templates.T and redesign_templates.SPECS/ARCH_CSS.
Two slugs collided with existing templates (auto-dealer, home-interior);
those are integrated as distinct variants auto-dealer-ev / home-soft.
Idempotent: skips if already integrated.
"""
import os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# slug, category, name, brand, tagline, desc, palette, layout, features, items, stats
NEW_T = [
 ("agriculture","农业","现代农业","沃禾合作社","从田间到餐桌，全程透明","合作社直供粮油果蔬，种植过程与检测报告可查。",("#f3f7e8","#22331a","#558b2f","#dcecc8"),0,["产地直供","溯源查询","团购配送"],[("有机大米","5kg 真空装","¥68"),("高山苹果","10 斤装","¥89"),("土鸡蛋","30 枚","¥45"),("菜籽油","5L 冷榨","¥128")],["合作社 36 家","检测报告公开","次日达"]),
 ("auto-dealer-ev","汽车","新能源汽车","星驰汽车","您的信赖之选","新能源车型体验中心，试驾、置换与充电服务一站式。",("#0e1622","#e8f0f8","#00b4d8","#1a2c42"),2,["预约试驾","置换评估","充电网络"],[("星驰 S7","纯电 SUV 610km","¥19.9 万起"),("星驰 E5","纯电轿车","¥13.9 万起"),("星驰 P9","插混旗舰","¥26.9 万起"),("星驰 M3","城市小车","¥7.9 万起")],["快充 30 分钟","终身质保","上门试驾"]),
 ("catering-delivery","餐厅","餐饮外卖品牌","椒点山城","山城味道，热辣到家","川菜连锁品牌站，门店点餐与外卖配送。",("#fff5ec","#33190a","#d84315","#ffd9bd"),5,["在线点餐","门店导航","会员积分"],[("招牌毛血旺","双人份","¥68"),("口水鸡","凉菜","¥38"),("担担面","主食","¥18"),("冰粉","甜品","¥12")],["门店 28 家","30 分钟达","月售 10 万+"]),
 ("childcare","教育","托育早教","小树苗托育","用爱陪伴每一步成长","0-6 岁托育与早教，家长可视化成长记录。",("#fff9ef","#3d2c14","#ef6c00","#ffe3ba"),5,["托育托管","早教课程","成长记录"],[("乳儿班","6-18 个月","¥3,800/月"),("托小班","18-36 个月","¥3,200/月"),("早教课","亲子陪伴","¥198/节"),("临时托管","按天","¥260/天")],["师生比 1:4","家长可视","持证教师"]),
 ("construction","建筑装修","建筑装修","筑工装饰","专业建筑装修与施工服务","家装、工装与旧房改造，报价透明、工期可查。",("#f2f3f5","#1e242c","#e65100","#d9dee6"),0,["免费量房","透明报价","工期直播"],[("全屋整装","90㎡","¥12.8 万起"),("旧房改造","局改","¥3.8 万起"),("办公室装修","工装","¥680/㎡起"),("厨卫翻新","单项","¥1.9 万起")],["报价无增项","工地直播","五年质保"]),
 ("coworking","办公空间","联合办公","云港联合办公","工位套餐，参观预约","灵活工位、独立办公室与会议室按需租用。",("#eef4fb","#16283c","#1565c0","#c9def5"),5,["灵活工位","会议室预订","企业注册"],[("共享工位","月租","¥899/月"),("独立办公室","4-20 人","¥4,800/月起"),("会议室","按小时","¥120/时"),("虚拟地址","注册用","¥2,400/年")],["24 小时出入","高速网络","咖啡畅饮"]),
 ("elder-care","养老康养","养老康养","松鹤康养中心","用心守护每一段晚年时光","医养结合养老社区，康复护理与文化活动。",("#f6f3ec","#2f2b20","#6d8f5a","#e2ddc8"),0,["医养结合","康复护理","家属探视"],[("自理型公寓","一居室","¥4,800/月"),("护理型床位","24 小时护理","¥6,800/月"),("日间照料","工作日","¥2,600/月"),("康复训练","疗程","¥3,600/期")],["医护 24 小时","营养膳食","活动丰富"]),
 ("exhibition","文化展览","博物馆展览","屿光博物馆","展览与门票预约","常设展、特展与研学活动在线预约。",("#171512","#efe9dc","#c9a227","#2c2820"),4,["展览日历","门票预约","研学活动"],[("常设展：海岛文明","长期","免费预约"),("特展：光影百年","至 3 月","¥60"),("夜场开放","周五","¥80"),("研学课程","亲子","¥128/人")],["馆藏 2 万件","免费讲解","无障碍参观"]),
 ("fashion-magazine","博客","时尚杂志","MUZE 独立时尚志","独立视角，看时尚","时尚评论、人物专访与趋势观察。",("#ffffff","#141414","#880e4f","#f5e1ec"),4,["趋势观察","人物专访","街拍图集"],[("本季色彩报告","趋势","头条"),("设计师专访","人物","深度"),("街头风格图集","街拍","42 张"),("可持续时尚","观察","专题")],["每月一刊","独立编辑","读者 18 万"]),
 ("game-studio","游戏","游戏工作室","纸鸢工作室","独立游戏开发组","小团队做有温度的游戏，开发日志公开。",("#101820","#e6f0f8","#ff7043","#1d2c3c"),2,["游戏作品","开发日志","社区反馈"],[("纸鸢物语","冒险解谜","¥48"),("夜市大亨","经营模拟","¥36"),("星尘邮差","叙事冒险","开发中"),("像素农场","种田联机","¥58")],["团队 9 人","日志周更","玩家社区"]),
 ("home-soft","家居","家居软装","栖木家居","自然主义软装生活品牌","软装搭配、家具单品与空间改造咨询。",("#f8f4ee","#33291e","#8d6e63","#e9dccb"),4,["软装搭配","家具单品","改造咨询"],[("亚麻沙发","三人位","¥4,299"),("实木餐桌","1.6m","¥2,899"),("棉麻窗帘","定制","¥299/米"),("软装咨询","一对一","¥499/时")],["天然材质","搭配师服务","全国配送"]),
 ("jobs-board","招聘","招聘求职","职通车","招聘求职平台","职位发布、简历投递与面试安排一体化。",("#eef6f1","#17301f","#00897b","#cdeadd"),3,["职位搜索","简历投递","企业招聘"],[("前端工程师","远程","15-25K"),("产品经理","上海","20-35K"),("运营专员","北京","10-15K"),("数据分析师","深圳","18-30K")],["在招职位 8 万","企业认证","面试提醒"]),
 ("knowledge-pay","教育","知识付费","知涯专栏","课程、试读与订阅","专栏订阅与系统课程，先试读再订阅。",("#f7f4ee","#2c2620","#5d4037","#e6dccb"),4,["专栏订阅","免费试读","系统课程"],[("商业思维专栏","52 期","¥199/年"),("写作训练营","8 周","¥899"),("数据分析课","12 周","¥1,299"),("免费试读","3 期","¥0")],["作者直答","完课证书","随时退订"]),
 ("local-life","社区","本地生活","邻里帮","本地生活服务站","家政、维修、跑腿等社区服务预约。",("#fff8ec","#3a2c16","#ef6c00","#f7e3bb"),5,["家政保洁","维修安装","跑腿代办"],[("日常保洁","2 小时","¥98"),("空调清洗","挂机","¥129"),("水电维修","上门","¥80 起"),("跑腿取送","同城","¥15 起")],["服务者实名","价格透明","售后保障"]),
 ("logistics","物流","物流货运","翼通物流","全国零担整车货运专家","零担、整车与仓配一体化，运单全程可查。",("#0f1d2e","#e6eef6","#ffb300","#1c324c"),0,["零担专线","整车运输","运单追踪"],[("华东零担","次日达","¥0.6/kg起"),("整车专线","全国","面议"),("仓配一体","入仓分拣","咨询"),("大件运输","设备搬运","面议")],["网点 320 个","全程可查","准时率 98%"]),
 ("marketplace-used","电商","二手市集","闲置集市","二手交易平台","同城闲置买卖，验货与担保交易。",("#f4f9ee","#20301a","#7cb342","#dcedc0"),5,["闲置发布","担保交易","同城自提"],[("九成新手机","256GB","¥2,899"),("实木书桌","自提","¥450"),("婴儿推车","轻便款","¥380"),("公路自行车","M 码","¥1,680")],["担保交易","验货服务","同城自提"]),
 ("music-artist","音乐","独立音乐人","苏晚晴","独立音乐人","新歌、演出与歌迷信件。",("#191423","#f0eaf8","#ba68c8","#2b2140"),4,["最新单曲","演出日程","歌迷社区"],[("单曲《晚晴》","已上线","试听"),("小型巡演","6 城","¥180"),("黑胶唱片","限量","¥268"),("歌迷信件","月更","订阅")],["独立发行","巡演 6 城","歌迷 12 万"]),
 ("photo-gallery","作品集","摄影图库","拾光集","独立摄影图库","风光与人文摄影作品，可授权使用。",("#111214","#eceae4","#d4a017","#24262a"),2,["作品图库","授权使用","拍摄预约"],[("山野系列","风光","36 张"),("老城系列","人文","48 张"),("海岸系列","风光","24 张"),("商业授权","按图","咨询")],["原图授权","系列完整","可约拍"]),
 ("podcast","博客","播客电台","声浪电台","用声音陪伴每一天","访谈、故事与知识类播客，每周更新。",("#141126","#ece8ff","#7e57c2","#251d47"),2,["节目订阅","往期回听","听友互动"],[("创业者访谈","周更","45 分钟"),("城市故事","双周","30 分钟"),("读书会","周更","40 分钟"),("深夜电台","每日","20 分钟")],["订阅 26 万","每周更新","全平台可听"]),
 ("sports-club","体育","体育俱乐部","锐驰体育俱乐部","赛事、会员与报名","青少年培训、成人联赛与场馆预订。",("#0d1f16","#e6f4ec","#00c853","#183626"),2,["培训课程","联赛报名","场馆预订"],[("足球青训","6-14 岁","¥2,800/期"),("篮球成人班","晚间","¥1,800/期"),("羽毛球场","按小时","¥60/时"),("企业联赛","组队","报名中")],["持证教练","场馆 12 片","赛事月月有"]),
 ("video-channel","视频","视频频道","幕间视频","发现好视频","短视频与纪录片频道，创作者入驻。",("#101014","#f0f0f4","#e53935","#22222a"),2,["视频推荐","创作者入驻","专题合集"],[("城市纪录片","12 集","免费看"),("手作工坊","系列","更新中"),("旅行日记","系列","更新中"),("创作者计划","入驻","开放中")],["日更视频","创作者 3000+","高清播放"]),
]

# slug: (archetype, style-name, bg, ink, accent, accent2, font, radius, glyph)
NEW_SPECS = {
 "agriculture":("field","田野合作社·麦穗绿","#f3f7e8","#22331a","#558b2f","#dcecc8","kai",16,"沃"),
 "auto-dealer-ev":("ev","新能源体验·电光蓝","#0e1622","#e8f0f8","#00b4d8","#1a2c42","sans",18,"星"),
 "catering-delivery":("spicy","山城热辣·红椒橙","#fff5ec","#33190a","#d84315","#ffd9bd","hei",20,"椒"),
 "childcare":("nursery","托育暖阳·圆润橙","#fff9ef","#3d2c14","#ef6c00","#ffe3ba","round",32,"苗"),
 "construction":("blueprint-warm","工地蓝图·安全橙","#f2f3f5","#1e242c","#e65100","#d9dee6","hei",6,"筑"),
 "coworking":("office","联合办公·玻璃蓝","#eef4fb","#16283c","#1565c0","#c9def5","sans",16,"港"),
 "elder-care":("serene","康养宁静·松鹤绿","#f6f3ec","#2f2b20","#6d8f5a","#e2ddc8","serif",24,"鹤"),
 "exhibition":("museum","博物馆·展厅黑金","#171512","#efe9dc","#c9a227","#2c2820","serif",4,"屿"),
 "fashion-magazine":("fashion","时尚志·封面玫红","#ffffff","#141414","#880e4f","#f5e1ec","serif",0,"M"),
 "game-studio":("studio","游戏工作室·纸鸢橙","#101820","#e6f0f8","#ff7043","#1d2c3c","mono",10,"鸢"),
 "home-soft":("soft-home","软装自然·栖木棕","#f8f4ee","#33291e","#8d6e63","#e9dccb","serif",20,"栖"),
 "jobs-board":("jobs","招聘平台·职通青","#eef6f1","#17301f","#00897b","#cdeadd","sans",14,"职"),
 "knowledge-pay":("column","知识专栏·书卷棕","#f7f4ee","#2c2620","#5d4037","#e6dccb","serif",8,"涯"),
 "local-life":("neighbor","邻里服务·暖橙卡","#fff8ec","#3a2c16","#ef6c00","#f7e3bb","round",24,"邻"),
 "logistics":("freight","货运专线·翼通黄","#0f1d2e","#e6eef6","#ffb300","#1c324c","hei",8,"翼"),
 "marketplace-used":("used","二手市集·闲置绿","#f4f9ee","#20301a","#7cb342","#dcedc0","round",18,"闲"),
 "music-artist":("artist","独立音乐人·晚晴紫","#191423","#f0eaf8","#ba68c8","#2b2140","kai",26,"晴"),
 "photo-gallery":("gallery","摄影图库·暗房金","#111214","#eceae4","#d4a017","#24262a","serif",2,"拾"),
 "podcast":("podcast","播客声浪·深紫波","#141126","#ece8ff","#7e57c2","#251d47","sans",22,"声"),
 "sports-club":("sports","体育俱乐部·锐驰绿","#0d1f16","#e6f4ec","#00c853","#183626","hei",12,"锐"),
 "video-channel":("video","视频频道·幕间红","#101014","#f0f0f4","#e53935","#22222a","hei",16,"幕"),
}

NEW_ARCH_CSS = {
 "field":"body{background-image:repeating-linear-gradient(0deg,transparent,transparent 46px,rgba(85,139,47,.12) 47px)} .card{background:#fffef6;border:1.5px solid #c5d9a8} .btn{border-radius:999px}",
 "ev":"body{background:radial-gradient(860px 480px at 85% -8%,#0c4a5e,transparent),var(--bg)} .card{background:rgba(0,180,216,.07);border:1px solid rgba(0,180,216,.4)} .hero h1{font-style:italic;font-weight:900}",
 "spicy":".card{background:#fff;border:2px solid #ffc4a3;box-shadow:0 8px 0 rgba(216,67,21,.18)} .card .price{background:#d84315;color:#fff;display:inline-block;padding:2px 14px;border-radius:999px} .hero h1{color:var(--ac);font-weight:900}",
 "nursery":"body{background-image:radial-gradient(rgba(239,108,0,.18) 6px,transparent 7px);background-size:52px 52px} .card{background:#fff;border:3px solid #ffd9a8;box-shadow:0 7px 0 rgba(239,108,0,.3)} .hero h1{font-weight:900}",
 "blueprint-warm":"body{background-image:linear-gradient(rgba(30,36,44,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(30,36,44,.08) 1px,transparent 1px);background-size:32px 32px} .card{background:#fff;border:2px solid var(--ink);box-shadow:6px 6px 0 var(--ac)} .btn{border-radius:4px;font-weight:900}",
 "office":".card{background:#fff;border:1px solid #c9def5;box-shadow:0 12px 30px rgba(21,101,192,.12)} .hero{text-align:center} .hero p{margin-inline:auto} .stats{justify-content:center}",
 "serene":".card{background:#fffdf6;border:1px solid #ddd6c2} .hero h1{font-weight:600;letter-spacing:.1em} .btn{border-radius:999px} .visual{border-radius:160px 160px 20px 20px}",
 "museum":".hero{text-align:center;padding:100px 0 70px;border-bottom:1px solid #4a4230} .hero h1{letter-spacing:.3em;font-weight:500} .hero p{margin-inline:auto} .card{background:#1e1b16;border:1px solid #3d372a} .stats{justify-content:center}",
 "fashion":".hero{border-bottom:10px solid var(--ink);padding-top:40px} .hero h1{font-size:clamp(44px,8vw,92px);line-height:1;font-weight:900} .card{border:0;border-left:4px solid var(--ac);background:transparent} .btn{border-radius:0;letter-spacing:.2em}",
 "studio":"body{background-image:radial-gradient(rgba(255,112,67,.18) 1.5px,transparent 2px);background-size:30px 30px} .card{background:#16222f;border:1px solid rgba(255,112,67,.45)} .hero h1{text-shadow:3px 3px 0 rgba(255,112,67,.35)}",
 "soft-home":".card{background:#fffcf7;border:1px solid #e9dccb} .visual{border-radius:140px 140px 18px 18px} .hero h1{font-weight:600;letter-spacing:.08em}",
 "jobs":".card{background:#fff;border:1px solid #cdeadd;border-left:6px solid var(--ac)} .card .price{font-variant-numeric:tabular-nums} h2{font-size:24px}",
 "column":".hero{max-width:760px;margin-inline:auto;text-align:center;border:2px solid var(--ink);padding:60px 40px;margin-top:32px;background:#fffdf6} .hero p{margin-inline:auto} .card{background:transparent;border:0;border-bottom:1.5px solid var(--ink)} .stats{justify-content:center}",
 "neighbor":".card{background:#fff;border:2px solid #f7e3bb;box-shadow:0 8px 22px rgba(239,108,0,.12)} .card .price{background:#fff3e0;display:inline-block;padding:2px 14px;border-radius:999px}",
 "freight":"body{background-image:repeating-linear-gradient(-45deg,transparent,transparent 34px,rgba(255,179,0,.07) 35px)} .card{background:#16283e;border:1px solid rgba(255,179,0,.4)} .hero h1{font-weight:900;font-style:italic} .btn{color:#1a1200;font-weight:900}",
 "used":".card{background:#fff;border:2px dashed var(--ac)} .card:nth-child(even){transform:rotate(.8deg)} .card:nth-child(odd){transform:rotate(-.8deg)} .card .price{background:var(--ac);color:#fff;display:inline-block;padding:2px 12px;border-radius:999px}",
 "artist":"body{background:radial-gradient(820px 460px at 20% -8%,#4a2a5e,transparent),var(--bg)} .hero{text-align:center;padding:100px 0 70px} .hero p{margin-inline:auto} .card{background:rgba(255,255,255,.05);border:1px solid rgba(186,104,200,.45)} .stats{justify-content:center}",
 "gallery":".hero{padding:110px 0;text-align:center} .hero h1{letter-spacing:.26em;font-weight:500} .hero p{margin-inline:auto} .card{background:#17181b;border:1px solid #33302a} .stats{justify-content:center}",
 "podcast":"body{background:radial-gradient(840px 480px at 50% -10%,#352a6e,transparent),var(--bg)} .card{background:rgba(255,255,255,.05);border:1px solid rgba(126,87,194,.5)} .hero{text-align:center} .hero p{margin-inline:auto} .stats{justify-content:center}",
 "sports":".hero h1{font-style:italic;font-weight:900;text-transform:uppercase;transform:skewX(-5deg)} .card{background:#122a1e;border:1px solid rgba(0,200,83,.4);clip-path:polygon(0 0,100% 0,100% calc(100% - 12px),calc(100% - 12px) 100%,0 100%)} .btn{color:#06280f;font-weight:900}",
 "video":"body{background:radial-gradient(860px 480px at 80% -8%,#4d1010,transparent),var(--bg)} .card{background:#17171d;border:1px solid rgba(229,57,53,.4)} .hero h1{font-weight:900} .btn{box-shadow:0 0 24px rgba(229,57,53,.45)}",
}

def main():
    bp = os.path.join(ROOT, "scripts", "build_templates.py")
    src = open(bp, encoding="utf-8").read()
    if "agriculture" in src:
        print("already integrated"); return
    entries = ",\n".join(" " + repr(t) for t in NEW_T) + ",\n"
    marker = "\n]\n\n# ---- taxonomy"
    assert marker in src
    src = src.replace(marker, "\n" + entries + "]\n\n# ---- taxonomy", 1)
    # fullstack additions
    src = src.replace('"medical-clinic","community-forum","gov-portal","saas-status","creator-newsletter"}',
                      '"medical-clinic","community-forum","gov-portal","saas-status","creator-newsletter",\n "jobs-board","marketplace-used","knowledge-pay","logistics","coworking","local-life"}', 1)
    # level counts for new complex categories
    src = src.replace('"宠物":8,"非营利":8,"法律金融":9,"社区":9,"政务":9,"SaaS":10,"电商":10,"后台":11}',
                      '"宠物":8,"非营利":8,"法律金融":9,"社区":9,"政务":9,"SaaS":10,"电商":10,"后台":11,\n  "招聘":9,"物流":9,"文化展览":8,"视频":8,"体育":8}', 1)
    # synonyms
    src = src.replace('"工具":["404","状态","即将上线"],"政务":["政府","办事"],"社区":["论坛","邻里"],"新闻":["门户","资讯"]}',
                      '"工具":["404","状态","即将上线"],"政务":["政府","办事"],"社区":["论坛","邻里"],"新闻":["门户","资讯"],\n "招聘":["求职","职位","jobs"],"物流":["货运","快递","仓配"],"农业":["农场","合作社","生鲜"],"播客":["电台","音频","podcast"],\n "视频":["频道","短视频"],"体育":["俱乐部","赛事","健身"],"养老":["康养","护理"],"装修":["建筑","施工","家居"]}', 1)
    open(bp, "w", encoding="utf-8").write(src)

    rp = os.path.join(ROOT, "scripts", "redesign_templates.py")
    r = open(rp, encoding="utf-8").read()
    spec_lines = "\n".join(f' {slug!r}: {spec!r},'.replace("'", '"') for slug, spec in NEW_SPECS.items())
    r = r.replace('\n}\n\nARCH_CSS', "\n" + spec_lines + "\n}\n\nARCH_CSS", 1)
    arch_lines = "\n".join(f' {k!r}: {v!r},'.replace("'", '"', 2) for k, v in NEW_ARCH_CSS.items())
    # ARCH_CSS dict ends before def design_css
    r = r.replace('\n}\n\ndef design_css', "\n" + arch_lines + "\n}\n\ndef design_css", 1)
    open(rp, "w", encoding="utf-8").write(r)
    print(f"integrated {len(NEW_T)} templates into generators")

if __name__ == "__main__":
    main()
