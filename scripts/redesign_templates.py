#!/usr/bin/env python3
"""Differentiated redesign pass for the 51 templates.

Style archetypes are inspired by the *categories* of well-known sites listed
on crozz.me/globalhub (minimal product site, dev terminal, magazine,
encyclopedia, game platform, AI search, commerce, dashboard...). Only the
generic style direction is referenced; every layout, palette, copy and line
of code here is original. Pure open source (MIT), free.

Run after build_templates.py. Idempotent: strips its previous injection.
"""
import json, os, re, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")

FONTS = {
 "serif": "'Songti SC','STSong','SimSun',serif",
 "kai": "'Kaiti SC','STKaiti','KaiTi',serif",
 "sans": "-apple-system,'PingFang SC','Microsoft YaHei',sans-serif",
 "hei": "'PingFang SC','Microsoft YaHei','Heiti SC',sans-serif",
 "mono": "'SF Mono','Cascadia Code',Consolas,'Courier New',monospace",
 "round": "'Yuanti SC','YouYuan','PingFang SC',sans-serif",
}

# slug: (archetype, style-name, bg, ink, accent, accent2, font, radius_px, motif-glyph)
SPECS = {
 "corp-consulting":   ("editorial","编辑部衬线·咨询报告","#f6f1e7","#20242b","#9a3412","#e7dcc4","serif",4,"衡"),
 "corp-manufacturing":("industrial","工业蓝图·网格图纸","#0e2a3f","#e8f2f8","#38bdf8","#16405e","mono",2,"澄"),
 "blog-personal":     ("paper","手账纸面·楷体慢读","#fbf6ea","#3a3128","#a16207","#f0e2c4","kai",14,"慢"),
 "blog-magazine":     ("cover","杂志封面·大标题","#ffffff","#111111","#c8102e","#f5e6e6","hei",0,"棱"),
 "shop-fashion":      ("boutique","精品店·留白陈列","#faf7f2","#211a15","#7c2d12","#eadfd2","serif",0,"集"),
 "shop-grocery":      ("market","市集鲜活·价签贴纸","#f2f9e8","#1c2b12","#4d7c0f","#d9edba","round",18,"青"),
 "portfolio-designer":("brutal","野兽派·硬阴影","#f4f1ea","#101014","#3f3fd8","#d8ff3e","hei",0,"方"),
 "portfolio-photographer":("cinema","影院黑金·宽银幕","#0a0a0c","#ece7dd","#c9a227","#23211a","serif",2,"光"),
 "landing-saas":      ("aurora","极光玻璃·SaaS","#eef2ff","#131c3a","#4f46e5","#c7d2fe","sans",20,"云"),
 "landing-app":       ("playful","活力贴纸·App","#fff4e5","#331c04","#ea580c","#ffdfae","round",26,"步"),
 "admin-analytics":   ("console","数据控制台·深色面板","#0d1420","#e2e8f0","#22d3ee","#16233a","mono",10,"数"),
 "admin-crm":         ("console-light","浅色工作台·CRM","#f4f6f1","#1d2618","#3f7d2c","#dfe9d2","sans",12,"客"),
 "docs-dev":          ("terminal","开发者终端·代码风","#0d1117","#e6edf3","#3fb950","#161b22","mono",6,"</>"),
 "docs-help":         ("search","搜索优先·帮助中心","#f8fafc","#1e293b","#0369a1","#dbeafe","sans",16,"?"),
 "restaurant-bistro": ("organic","江南有机·拱形","#fdf6ec","#33241a","#b45309","#f3ddba","kai",28,"江"),
 "restaurant-cafe":   ("retro","复古咖啡馆·双线框","#f3ead9","#2e2118","#7c4a21","#e2cfae","serif",6,"山"),
 "edu-courses":       ("playful","课堂活泼·课程卡","#eef7f0","#17301f","#16a34a","#bbf7d0","round",22,"青"),
 "edu-school":        ("academy","学院庄重·校徽蓝","#f2f5fb","#16233f","#1e40af","#cfdcf5","serif",4,"明"),
 "medical-clinic":    ("clinical","临床洁净·薄荷","#effaf8","#0f2e2a","#0d9488","#c7ece5","sans",18,"白"),
 "medical-dental":    ("clinical-blue","齿科清透·天蓝","#f0f7ff","#12283f","#0284c7","#cde7fa","round",24,"皓"),
 "estate-agency":     ("luxury","地产奢华·金线","#171512","#f0e9da","#c8a24a","#2a261e","serif",2,"安"),
 "estate-rental":     ("soft","公寓柔和·紫调圆角","#f4f1fb","#241d3a","#7c3aed","#ddd0f7","round",26,"栖"),
 "event-conference":  ("neon","峰会霓虹·深空","#0b0e24","#eef0ff","#8b7cff","#1d2148","hei",14,"未"),
 "event-wedding":     ("romantic","婚礼浪漫·花体衬线","#fdf3f4","#3a2226","#be5a6b","#f6d9de","kai",30,"拾"),
 "saas-ai":           ("ai-chat","AI对话·深色气泡","#0b1020","#e8ecff","#38bdf8","#1b2447","sans",22,"智"),
 "saas-finance":      ("fintech","金融科技·清爽绿","#f2f8f4","#16301f","#15803d","#cdeeda","sans",14,"账"),
 "travel-hotel":      ("organic","山居民宿·大地色","#f4f1e9","#2c2a1e","#5b7553","#dde3cf","serif",30,"山"),
 "travel-agency":     ("postcard","明信片·旅行票根","#eef6fb","#16303f","#0369a1","#fde68a","round",12,"远"),
 "fitness-gym":       ("athletic","运动力量·斜切","#101312","#eef2ee","#a3e635","#1e2420","hei",4,"力"),
 "beauty-salon":      ("beauty","美妆柔粉·花瓣","#fdf4f6","#3d2430","#db2777","#f7d7e4","serif",34,"花"),
 "pet-service":       ("playful","宠物乐园·爪印圆点","#fff8ec","#3a2c16","#d97706","#f7e3bb","round",28,"毛"),
 "nonprofit-charity": ("warm","公益温暖·微光","#f7f5ee","#2f2a1c","#b7791f","#ecdfc0","serif",16,"微"),
 "pet-clinic":        ("clinical","宠物医院·安心绿","#eef7f2","#1d3026","#2e7d5b","#cfe8da","round",20,"安"),
 "nonprofit-volunteer":("sticker","志愿贴纸·行动派","#fdf6e9","#33291a","#c07a12","#f3e2bc","hei",10,"城"),
 "legal-lawfirm":     ("classic","律所经典·石柱灰","#f4f4f2","#1f2430","#334155","#d8dde6","serif",2,"正"),
 "finance-advisor":   ("fintech-dark","财富稳健·深绿金","#0f2420","#e6f2ec","#d4af37","#1a3831","serif",8,"稳"),
 "utility-coming-soon":("aurora","星尘预告·紫色极光","#171233","#efeaff","#a78bfa","#2a2060","sans",24,"星"),
 "utility-404":       ("playful","迷路趣味·大数字","#fff7ed","#33200e","#ea580c","#fed7aa","hei",20,"404"),
 "auth-login":        ("minimal","极简登录·苹果式留白","#f5f5f7","#1d1d1f","#0066cc","#e8e8ed","sans",18,"云"),
 "auth-modal":        ("glass-pink","浮层玻璃·粉色","#fdf2f7","#3d2430","#db2777","#fbcfe8","round",28,"浮"),
 "saas-status":       ("console-light","状态监控·绿点","#f2f8f7","#12332f","#0f766e","#c7e8e2","mono",12,"●"),
 "landing-waitlist":  ("ai-chat","回声等待·深靛","#0a0e24","#e8ecff","#818cf8","#1c2350","sans",26,"回"),
 "creator-newsletter":("newsletter","独立周刊·报纸栏","#fbf8f2","#2b2620","#b45309","#ead9c2","serif",4,"独"),
 "blog-tech":         ("terminal","技术博客·深色代码","#0d1117","#e6edf3","#58a6ff","#161b22","mono",6,"码"),
 "portfolio-developer":("bento-dev","开发者Bento·网格","#f3f5f9","#17202e","#2563eb","#dbe2f5","mono",16,"林"),
 "crypto-web3":       ("web3","Web3链上·青色辉光","#070d1a","#e6ebff","#22d3ee","#12203c","mono",14,"链"),
 "marketing-agency":  ("brutal-warm","增长机构·橙色野兽派","#fdf3e7","#2b1a08","#c2410c","#ffd9a8","hei",6,"增"),
 "gov-portal":        ("gov","政务门户·红蓝庄重","#f4f6fb","#14263f","#b91c1c","#dbe4f5","hei",4,"临"),
 "community-forum":   ("forum","社区论坛·信息流","#f6f9f0","#1e2b16","#65a30d","#dcebc4","sans",14,"邻"),
 "news-portal":       ("newspaper","新闻门户·报头红","#ffffff","#141414","#b91c1c","#f3e2e2","serif",0,"江"),
 "saas-pricing":      ("pricing","定价页·对比突出","#eef4ff","#0f1e3d","#2563eb","#c7dbff","sans",20,"¥"),
 "game-indie":        ("game","独立游戏·像素原野","#14240f","#eaf5e0","#84cc16","#243d18","mono",4,"原"),
 "music-band":        ("music","乐队夜航·紫色舞台","#120e1f","#f0eaff","#a78bfa","#2a2145","hei",18,"夜"),
 "auto-dealer":       ("auto","汽车经销·速度红","#eef2f5","#14202b","#dc2626","#d7e2ea","hei",6,"驰"),
 "home-interior":     ("home","家居原木·暖调陈列","#f7f3ec","#2e2a22","#92600f","#ead9bd","serif",10,"木"),
 "kids-edu":          ("kids","少儿成长·糖果圆点","#fff7e8","#3a2c16","#f59e0b","#fde9bd","round",30,"芽"),
 "shop-digital":      ("digital","数码商城·科技蓝","#f0f4f8","#16202e","#0284c7","#cde9fa","sans",14,"极"),
 "food-delivery":     ("food","外卖快送·橙色速度","#fff1e0","#2e1a03","#c2410c","#ffd9a8","round",22,"饭"),
 "travel-camp":       ("camp","星野露营·夜空绿","#0e2018","#e6f2e9","#34d399","#1a3527","serif",24,"星"),
 "saas-analytics":    ("analytics","数据洞察·靛蓝图表","#e8ecff","#101736","#4338ca","#bcc7fb","sans",16,"洞"),
 "agriculture": ("field", "田野合作社·麦穗绿", "#f3f7e8", "#22331a", "#558b2f", "#dcecc8", "kai", 16, "沃"),
 "auto-dealer-ev": ("ev", "新能源体验·电光蓝", "#0e1622", "#e8f0f8", "#00b4d8", "#1a2c42", "sans", 18, "星"),
 "catering-delivery": ("spicy", "山城热辣·红椒橙", "#fff5ec", "#33190a", "#d84315", "#ffd9bd", "hei", 20, "椒"),
 "childcare": ("nursery", "托育暖阳·圆润橙", "#fff9ef", "#3d2c14", "#ef6c00", "#ffe3ba", "round", 32, "苗"),
 "construction": ("blueprint-warm", "工地蓝图·安全橙", "#f2f3f5", "#1e242c", "#e65100", "#d9dee6", "hei", 6, "筑"),
 "coworking": ("office", "联合办公·玻璃蓝", "#eef4fb", "#16283c", "#1565c0", "#c9def5", "sans", 16, "港"),
 "elder-care": ("serene", "康养宁静·松鹤绿", "#f6f3ec", "#2f2b20", "#6d8f5a", "#e2ddc8", "serif", 24, "鹤"),
 "exhibition": ("museum", "博物馆·展厅黑金", "#171512", "#efe9dc", "#c9a227", "#2c2820", "serif", 4, "屿"),
 "fashion-magazine": ("fashion", "时尚志·封面玫红", "#ffffff", "#141414", "#880e4f", "#f5e1ec", "serif", 0, "M"),
 "game-studio": ("studio", "游戏工作室·纸鸢橙", "#101820", "#e6f0f8", "#ff7043", "#1d2c3c", "mono", 10, "鸢"),
 "home-soft": ("soft-home", "软装自然·栖木棕", "#f8f4ee", "#33291e", "#8d6e63", "#e9dccb", "serif", 20, "栖"),
 "jobs-board": ("jobs", "招聘平台·职通青", "#eef6f1", "#17301f", "#00897b", "#cdeadd", "sans", 14, "职"),
 "knowledge-pay": ("column", "知识专栏·书卷棕", "#f7f4ee", "#2c2620", "#5d4037", "#e6dccb", "serif", 8, "涯"),
 "local-life": ("neighbor", "邻里服务·暖橙卡", "#fff8ec", "#3a2c16", "#ef6c00", "#f7e3bb", "round", 24, "邻"),
 "logistics": ("freight", "货运专线·翼通黄", "#0f1d2e", "#e6eef6", "#ffb300", "#1c324c", "hei", 8, "翼"),
 "marketplace-used": ("used", "二手市集·闲置绿", "#f4f9ee", "#20301a", "#7cb342", "#dcedc0", "round", 18, "闲"),
 "music-artist": ("artist", "独立音乐人·晚晴紫", "#191423", "#f0eaf8", "#ba68c8", "#2b2140", "kai", 26, "晴"),
 "photo-gallery": ("gallery", "摄影图库·暗房金", "#111214", "#eceae4", "#d4a017", "#24262a", "serif", 2, "拾"),
 "podcast": ("podcast", "播客声浪·深紫波", "#141126", "#ece8ff", "#7e57c2", "#251d47", "sans", 22, "声"),
 "sports-club": ("sports", "体育俱乐部·锐驰绿", "#0d1f16", "#e6f4ec", "#00c853", "#183626", "hei", 12, "锐"),
 "video-channel": ("video", "视频频道·幕间红", "#101014", "#f0f0f4", "#e53935", "#22222a", "hei", 16, "幕"),
}

ARCH_CSS = {
 "editorial": ".hero{border-top:6px double var(--ac);border-bottom:1px solid var(--ink)} .hero h1{font-weight:600} .card{border:0;border-top:2px solid var(--ink);background:transparent} h2{letter-spacing:.08em} .btn{border-radius:2px}",
 "industrial": "body{background-image:linear-gradient(rgba(56,189,248,.12) 1px,transparent 1px),linear-gradient(90deg,rgba(56,189,248,.12) 1px,transparent 1px);background-size:36px 36px} .card{border:1px dashed var(--ac);background:rgba(255,255,255,.04)} .btn{border-radius:2px;text-transform:uppercase;letter-spacing:.12em}",
 "paper": "body{background-image:repeating-linear-gradient(transparent,transparent 31px,rgba(161,98,7,.14) 32px)} .hero h1{font-size:clamp(30px,4.6vw,48px)} .card{background:rgba(255,255,255,.65);box-shadow:0 2px 0 rgba(0,0,0,.06)} .tag{transform:rotate(-2deg)}",
 "cover": ".hero{text-align:left;border-bottom:8px solid var(--ink);padding-top:44px} .hero h1{font-size:clamp(42px,7vw,84px);text-transform:none;line-height:1.02} .card{border:0;border-left:5px solid var(--ac);background:transparent} .btn{border-radius:0}",
 "boutique": ".hero{text-align:center;padding:110px 0 80px} .hero h1{font-weight:400;letter-spacing:.14em} .card{background:transparent;border:0;text-align:center} .card .price{letter-spacing:.1em} .btn{border-radius:0;letter-spacing:.2em;padding:14px 38px}",
 "market": ".card{transform:rotate(-.6deg);border:2px solid var(--ac);background:#fffdf4} .card:nth-child(even){transform:rotate(.7deg)} .card .price{background:var(--ac);color:var(--onac,#fff);display:inline-block;padding:2px 12px;border-radius:999px} .hero h1{color:var(--ac)}",
 "brutal": ".card{border:3px solid var(--ink);box-shadow:7px 7px 0 var(--ink);background:#fff} .btn{border:3px solid var(--ink);box-shadow:5px 5px 0 var(--ink);border-radius:0;color:var(--ink);background:var(--ac2)} .hero h1{text-transform:uppercase;font-weight:900} nav{border-bottom:3px solid var(--ink)}",
 "cinema": ".hero{padding:120px 0} .hero h1{letter-spacing:.22em;font-weight:500} .card{background:#141416;border:1px solid #33302a} .visual{border-radius:2px} .btn{letter-spacing:.3em;border-radius:0}",
 "aurora": "body{background:radial-gradient(900px 500px at 15% -5%,#c7d2fe,transparent),radial-gradient(800px 480px at 90% 0,#bae6fd,transparent),var(--bg)} .card{background:rgba(255,255,255,.62);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.8);box-shadow:0 18px 40px rgba(79,70,229,.14)} .hero{text-align:center} .hero p{margin-inline:auto} .center .stats,.stats{justify-content:center}",
 "playful": ".card{border:3px solid var(--ink);box-shadow:0 6px 0 rgba(0,0,0,.85)} .card:nth-child(odd){transform:rotate(-1.2deg)} .card:nth-child(even){transform:rotate(1.1deg)} .hero h1{font-weight:900} .tag{transform:rotate(-3deg);border:2px solid var(--ink)}",
 "console": "body{background-image:radial-gradient(rgba(34,211,238,.16) 1px,transparent 1px);background-size:22px 22px} .card{background:#111c2e;border:1px solid #22385c;box-shadow:inset 0 1px 0 rgba(255,255,255,.06)} .card .price{font-family:inherit} h2{font-size:22px;letter-spacing:.14em;text-transform:uppercase}",
 "console-light": ".card{background:#fff;box-shadow:0 1px 3px rgba(20,40,20,.12);border:1px solid #e2e8dc} .side aside{background:#e9f0e0} h2{font-size:24px} .btn{border-radius:10px}",
 "terminal": ".hero{border:1px solid #2a333f;background:#0a0e14;padding:44px;border-radius:8px;margin-top:26px} .hero h1:before{content:'$ ';color:var(--ac)} .card{background:#0a0e14;border:1px solid #2a333f} .tag{background:#12261a;color:#3fb950} .btn{border-radius:6px}",
 "search": ".hero{text-align:center;padding:96px 0 64px} .hero p{margin-inline:auto} form{margin-inline:auto} input{border-radius:999px;padding:16px 24px;box-shadow:0 8px 28px rgba(3,105,161,.14);background:#fff} .card{background:#fff;border:0;box-shadow:0 2px 12px rgba(15,40,70,.08)}",
 "organic": ".visual{border-radius:999px 999px 24px 24px} .card{border-radius:28px 28px 28px 6px;background:rgba(255,255,255,.55)} .hero h1{font-weight:600} .btn{border-radius:999px 999px 999px 8px}",
 "retro": ".hero{border:3px double var(--ac);outline:1px solid var(--ac);outline-offset:6px;padding:56px 34px;margin-top:30px;text-align:center} .hero p{margin-inline:auto} .card{background:#fbf4e2;border:1.5px solid var(--ac)} .stats{justify-content:center}",
 "academy": "nav{border-bottom:4px solid var(--ac)} .hero{text-align:center} .hero p{margin-inline:auto} .card{border-top:5px solid var(--ac);background:#fff} .logo{letter-spacing:.18em}",
 "clinical": ".card{background:#fff;border:0;box-shadow:0 10px 30px rgba(13,148,136,.12)} .hero .visual{background:linear-gradient(150deg,#5eead4,#0d9488)} .tag{background:#ccfbf1} .btn{box-shadow:0 10px 24px rgba(13,148,136,.3)}",
 "clinical-blue": ".hero{text-align:center} .hero p{margin-inline:auto} .card{background:#fff;border:0;box-shadow:0 12px 32px rgba(2,132,199,.13)} .stats{justify-content:center}",
 "luxury": ".hero{padding:110px 0;text-align:center} .hero h1{letter-spacing:.16em;font-weight:500} .hero p{margin-inline:auto} .card{background:#1f1c16;border:1px solid #4a3f28} .btn{background:transparent;border:1px solid var(--ac);color:var(--ac);letter-spacing:.24em;border-radius:0} .stats{justify-content:center}",
 "soft": ".card{background:#fff;border:0;box-shadow:0 14px 34px rgba(124,58,237,.13)} .visual{border-radius:44px} .hero h1{font-weight:800}",
 "neon": "body{background:radial-gradient(900px 520px at 50% -10%,#312e81,transparent),var(--bg)} .hero{text-align:center} .hero p{margin-inline:auto} .card{background:rgba(255,255,255,.05);border:1px solid rgba(139,124,255,.45);box-shadow:0 0 24px rgba(139,124,255,.18)} .btn{box-shadow:0 0 26px rgba(139,124,255,.55)} .stats{justify-content:center}",
 "romantic": ".hero{text-align:center;padding:100px 0 70px} .hero p{margin-inline:auto} .hero h1{font-size:clamp(36px,5.6vw,62px)} .card{background:rgba(255,255,255,.7);border:1px solid #f3ccd4} .stats{justify-content:center}",
 "ai-chat": "body{background:radial-gradient(820px 460px at 80% -8%,#1e3a5f,transparent),var(--bg)} .card{background:rgba(255,255,255,.05);border:1px solid rgba(56,189,248,.32)} .hero h1{background:linear-gradient(92deg,#e8ecff,#38bdf8);-webkit-background-clip:text;background-clip:text;color:transparent} form{background:rgba(255,255,255,.05);padding:22px;border-radius:24px;border:1px solid rgba(56,189,248,.3)}",
 "fintech": ".card{background:#fff;border:0;box-shadow:0 8px 26px rgba(21,128,61,.11)} .card .price{font-variant-numeric:tabular-nums} .hero{text-align:center} .hero p{margin-inline:auto} .stats{justify-content:center}",
 "fintech-dark": ".card{background:#15302a;border:1px solid #2c5247} .hero{text-align:center;padding:100px 0 70px} .hero p{margin-inline:auto} .hero h1{letter-spacing:.1em} .stats{justify-content:center}",
 "postcard": ".card{background:#fffdf6;border:2px dashed var(--ac)} .hero .visual{background:repeating-linear-gradient(45deg,#0369a1 0 18px,#f59e0b 18px 36px,#fff 36px 54px)} .tag{transform:rotate(-2deg)}",
 "athletic": ".hero h1{font-style:italic;text-transform:uppercase;font-weight:900;transform:skewX(-6deg)} .card{background:#171b18;border:1px solid #2c332c;clip-path:polygon(0 0,100% 0,100% calc(100% - 14px),calc(100% - 14px) 100%,0 100%)} .btn{clip-path:polygon(8px 0,100% 0,calc(100% - 8px) 100%,0 100%);border-radius:0;color:#101312;font-weight:900}",
 "beauty": ".hero{text-align:center} .hero p{margin-inline:auto} .card{background:rgba(255,255,255,.72);border:0;box-shadow:0 16px 36px rgba(219,39,119,.13);border-radius:36px 36px 36px 10px} .stats{justify-content:center}",
 "warm": ".card{background:#fffdf6;border:1px solid #e8dcc0} .hero .visual{background:radial-gradient(circle at 30% 20%,#fde68a,#b7791f)} .btn{border-radius:999px}",
 "sticker": ".card{border:2.5px solid var(--ink);box-shadow:5px 5px 0 var(--ac);background:#fff} .tag{border:2px solid var(--ink);transform:rotate(-2deg)} .hero h1{font-weight:900}",
 "classic": "nav{border-bottom:1px solid var(--ink)} .hero{border-left:6px solid var(--ac);padding-left:34px} .card{background:#fff;border:0;border-top:3px solid var(--ac)} .btn{border-radius:2px;letter-spacing:.14em}",
 "minimal": ".hero{text-align:center;padding:130px 0 90px} .hero h1{font-weight:600;letter-spacing:-.02em;font-size:clamp(40px,6vw,68px)} .hero p{margin-inline:auto;font-size:21px} .card{background:#fff;border:0} form{margin-inline:auto;background:#fff;padding:28px;border-radius:22px} .stats{justify-content:center}",
 "glass-pink": "body{background:radial-gradient(760px 440px at 12% 0,#fbcfe8,transparent),radial-gradient(700px 420px at 92% 8%,#ddd6fe,transparent),var(--bg)} .card{background:rgba(255,255,255,.58);backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,.85)} form{background:rgba(255,255,255,.66);backdrop-filter:blur(12px);padding:24px;border-radius:28px;margin-inline:auto} .hero{text-align:center} .hero p{margin-inline:auto} .stats{justify-content:center}",
 "bento-dev": ".card{background:#fff;border:1.5px solid #d7e0ee;box-shadow:0 4px 0 #d7e0ee} .hero h1{letter-spacing:-.01em} .tag{background:#dbeafe}",
 "web3": "body{background:radial-gradient(840px 480px at 85% -6%,#0e3a4d,transparent),var(--bg)} .card{background:rgba(34,211,238,.06);border:1px solid rgba(34,211,238,.4);box-shadow:0 0 22px rgba(34,211,238,.14)} .btn{box-shadow:0 0 24px rgba(34,211,238,.5);color:#04222e;font-weight:900}",
 "brutal-warm": ".card{border:3px solid var(--ink);box-shadow:7px 7px 0 var(--ac);background:#fff} .hero h1{font-weight:900;font-size:clamp(38px,6vw,66px)} .btn{border:3px solid var(--ink);box-shadow:5px 5px 0 var(--ink);border-radius:4px}",
 "gov": "nav{background:#1d4ed8;color:#fff;padding:16px 22px;border-radius:0 0 10px 10px} nav .links a,nav .toolbtn{color:#fff} .hero{border-bottom:4px solid var(--ac)} .card{background:#fff;border:1px solid #cfdcf5;border-top:4px solid #1d4ed8} .btn{border-radius:6px}",
 "forum": ".card{background:#fff;border:1px solid #dfe8cf;border-left:6px solid var(--ac)} .grid{grid-template-columns:1fr 1fr} @media(max-width:640px){.grid{grid-template-columns:1fr}} h2{font-size:24px}",
 "game": "body{background-image:linear-gradient(rgba(132,204,22,.14) 2px,transparent 2px),linear-gradient(90deg,rgba(132,204,22,.14) 2px,transparent 2px);background-size:28px 28px} .card{background:#1c3312;border:3px solid #3f6212;box-shadow:0 6px 0 #0c1a06} .btn{box-shadow:0 5px 0 rgba(0,0,0,.5);border-radius:4px;color:#14240f;font-weight:900} .hero h1{text-shadow:3px 3px 0 rgba(132,204,22,.4)}",
 "music": "body{background:radial-gradient(900px 520px at 50% -12%,#4c1d95,transparent),var(--bg)} .hero{text-align:center;padding:110px 0 80px} .hero h1{font-size:clamp(42px,7vw,80px);letter-spacing:.06em} .hero p{margin-inline:auto} .card{background:rgba(255,255,255,.05);border:1px solid rgba(167,139,250,.45)} .stats{justify-content:center}",
 "auto": ".hero h1{font-style:italic;font-weight:900} .card{background:#fff;border:0;border-bottom:5px solid var(--ac);box-shadow:0 10px 26px rgba(20,40,60,.1)} .btn{clip-path:polygon(10px 0,100% 0,calc(100% - 10px) 100%,0 100%);border-radius:0;padding-inline:34px}",
 "home": ".card{background:#fffdf8;border:1px solid #e6d9c2} .visual{border-radius:120px 120px 16px 16px} .hero h1{font-weight:600;letter-spacing:.06em}",
 "kids": "body{background-image:radial-gradient(rgba(245,158,11,.25) 5px,transparent 6px);background-size:44px 44px} .card{background:#fff;border:3px solid var(--ac);box-shadow:0 7px 0 rgba(245,158,11,.45)} .card:nth-child(odd){transform:rotate(-1.4deg)} .hero h1{font-weight:900}",
 "digital": ".card{background:#fff;border:1px solid #d7e6f2;box-shadow:0 8px 24px rgba(2,132,199,.1)} .card .price{font-variant-numeric:tabular-nums} .tag{background:#e0f2fe}",
 "food": ".hero{text-align:center} .hero p{margin-inline:auto} .card{background:#fff;border:2px solid #fed7aa} .card .price{background:#ffedd5;display:inline-block;padding:2px 14px;border-radius:999px} .stats{justify-content:center}",
 "camp": "body{background-image:radial-gradient(rgba(255,255,255,.75) 1.2px,transparent 1.6px);background-size:64px 64px} .hero{padding:110px 0 80px;text-align:center} .hero p{margin-inline:auto} .card{background:rgba(255,255,255,.05);border:1px solid rgba(52,211,153,.4)} .stats{justify-content:center}",
 "analytics": "body{background:linear-gradient(180deg,#e0e7ff,transparent 420px),var(--bg)} .hero{text-align:center} .hero p{margin-inline:auto} .card{background:#fff;border:0;box-shadow:0 14px 34px rgba(79,70,229,.14)} .stats{justify-content:center}",
 "newsletter": ".hero{max-width:720px;margin-inline:auto;text-align:center;border:2px solid var(--ink);padding:64px 40px;margin-top:34px;background:#fffdf6} .hero p{margin-inline:auto} form{margin-inline:auto} .card{background:transparent;border:0;border-bottom:1.5px solid var(--ink)} .stats{justify-content:center}",
 "newspaper": ".hero{text-align:center;border-top:10px double var(--ink);border-bottom:3px solid var(--ink);padding:36px 0} .hero h1{font-size:clamp(34px,5.4vw,58px)} .hero p{margin-inline:auto} .grid{grid-template-columns:repeat(2,1fr)} @media(max-width:640px){.grid{grid-template-columns:1fr}} .card{border:0;border-top:2px solid var(--ink);background:transparent} .stats{justify-content:center}",
 "pricing": ".hero{text-align:center} .hero p{margin-inline:auto} .card{background:#fff;border:2px solid #dbeafe;text-align:center} .card:nth-child(2){border-color:var(--ac);transform:scale(1.045);box-shadow:0 22px 44px rgba(37,99,235,.2)} .card .price{font-size:30px} .stats{justify-content:center}",
 "field": 'body{background-image:repeating-linear-gradient(0deg,transparent,transparent 46px,rgba(85,139,47,.12) 47px)} .card{background:#fffef6;border:1.5px solid #c5d9a8} .btn{border-radius:999px}',
 "ev": 'body{background:radial-gradient(860px 480px at 85% -8%,#0c4a5e,transparent),var(--bg)} .card{background:rgba(0,180,216,.07);border:1px solid rgba(0,180,216,.4)} .hero h1{font-style:italic;font-weight:900}',
 "spicy": '.card{background:#fff;border:2px solid #ffc4a3;box-shadow:0 8px 0 rgba(216,67,21,.18)} .card .price{background:#d84315;color:#2a0d02;display:inline-block;padding:2px 14px;border-radius:999px} .hero h1{color:var(--ac);font-weight:900}',
 "nursery": 'body{background-image:radial-gradient(rgba(239,108,0,.18) 6px,transparent 7px);background-size:52px 52px} .card{background:#fff;border:3px solid #ffd9a8;box-shadow:0 7px 0 rgba(239,108,0,.3)} .hero h1{font-weight:900}',
 "blueprint-warm": 'body{background-image:linear-gradient(rgba(30,36,44,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(30,36,44,.08) 1px,transparent 1px);background-size:32px 32px} .card{background:#fff;border:2px solid var(--ink);box-shadow:6px 6px 0 var(--ac)} .btn{border-radius:4px;font-weight:900}',
 "office": '.card{background:#fff;border:1px solid #c9def5;box-shadow:0 12px 30px rgba(21,101,192,.12)} .hero{text-align:center} .hero p{margin-inline:auto} .stats{justify-content:center}',
 "serene": '.card{background:#fffdf6;border:1px solid #ddd6c2} .hero h1{font-weight:600;letter-spacing:.1em} .btn{border-radius:999px} .visual{border-radius:160px 160px 20px 20px}',
 "museum": '.hero{text-align:center;padding:100px 0 70px;border-bottom:1px solid #4a4230} .hero h1{letter-spacing:.3em;font-weight:500} .hero p{margin-inline:auto} .card{background:#1e1b16;border:1px solid #3d372a} .stats{justify-content:center}',
 "fashion": '.hero{border-bottom:10px solid var(--ink);padding-top:40px} .hero h1{font-size:clamp(44px,8vw,92px);line-height:1;font-weight:900} .card{border:0;border-left:4px solid var(--ac);background:transparent} .btn{border-radius:0;letter-spacing:.2em}',
 "studio": 'body{background-image:radial-gradient(rgba(255,112,67,.18) 1.5px,transparent 2px);background-size:30px 30px} .card{background:#16222f;border:1px solid rgba(255,112,67,.45)} .hero h1{text-shadow:3px 3px 0 rgba(255,112,67,.35)}',
 "soft-home": '.card{background:#fffcf7;border:1px solid #e9dccb} .visual{border-radius:140px 140px 18px 18px} .hero h1{font-weight:600;letter-spacing:.08em}',
 "jobs": '.card{background:#fff;border:1px solid #cdeadd;border-left:6px solid var(--ac)} .card .price{font-variant-numeric:tabular-nums} h2{font-size:24px}',
 "column": '.hero{max-width:760px;margin-inline:auto;text-align:center;border:2px solid var(--ink);padding:60px 40px;margin-top:32px;background:#fffdf6} .hero p{margin-inline:auto} .card{background:transparent;border:0;border-bottom:1.5px solid var(--ink)} .stats{justify-content:center}',
 "neighbor": '.card{background:#fff;border:2px solid #f7e3bb;box-shadow:0 8px 22px rgba(239,108,0,.12)} .card .price{background:#fff3e0;display:inline-block;padding:2px 14px;border-radius:999px}',
 "freight": 'body{background-image:repeating-linear-gradient(-45deg,transparent,transparent 34px,rgba(255,179,0,.07) 35px)} .card{background:#16283e;border:1px solid rgba(255,179,0,.4)} .hero h1{font-weight:900;font-style:italic} .btn{color:#1a1200;font-weight:900}',
 "used": '.card{background:#fff;border:2px dashed var(--ac)} .card:nth-child(even){transform:rotate(.8deg)} .card:nth-child(odd){transform:rotate(-.8deg)} .card .price{background:var(--ac);color:var(--onac,#fff);display:inline-block;padding:2px 12px;border-radius:999px}',
 "artist": 'body{background:radial-gradient(820px 460px at 20% -8%,#4a2a5e,transparent),var(--bg)} .hero{text-align:center;padding:100px 0 70px} .hero p{margin-inline:auto} .card{background:rgba(255,255,255,.05);border:1px solid rgba(186,104,200,.45)} .stats{justify-content:center}',
 "gallery": '.hero{padding:110px 0;text-align:center} .hero h1{letter-spacing:.26em;font-weight:500} .hero p{margin-inline:auto} .card{background:#17181b;border:1px solid #33302a} .stats{justify-content:center}',
 "podcast": 'body{background:radial-gradient(840px 480px at 50% -10%,#352a6e,transparent),var(--bg)} .card{background:rgba(255,255,255,.05);border:1px solid rgba(126,87,194,.5)} .hero{text-align:center} .hero p{margin-inline:auto} .stats{justify-content:center}',
 "sports": '.hero h1{font-style:italic;font-weight:900;text-transform:uppercase;transform:skewX(-5deg)} .card{background:#122a1e;border:1px solid rgba(0,200,83,.4);clip-path:polygon(0 0,100% 0,100% calc(100% - 12px),calc(100% - 12px) 100%,0 100%)} .btn{color:#06280f;font-weight:900}',
 "video": 'body{background:radial-gradient(860px 480px at 80% -8%,#4d1010,transparent),var(--bg)} .card{background:#17171d;border:1px solid rgba(229,57,53,.4)} .hero h1{font-weight:900} .btn{box-shadow:0 0 24px rgba(229,57,53,.45)}',
}


# --- Batch2 quality: derived contrast vars (see templates/QUALITY.md) ---
def _rgb(h): return [int(h[i:i+2], 16) for i in (1, 3, 5)]
def _hx(c): return '#' + ''.join(f'{max(0,min(255,round(x))):02x}' for x in c)
def _lum(c):
    c = [x/255 for x in c]
    c = [x/12.92 if x <= 0.03928 else ((x+0.055)/1.055)**2.4 for x in c]
    return .2126*c[0] + .7152*c[1] + .0722*c[2]
def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb)+.05)/(min(la, lb)+.05)
def _on_accent(ac_hex):
    """Text on accent: white if AA, else dark tint of the accent (>=4.8:1)."""
    ac = _rgb(ac_hex)
    if _ratio([255,255,255], ac) >= 4.6: return '#ffffff'
    for keep in (0.16, 0.12, 0.08, 0.04, 0.0):
        fg = [x*keep for x in ac]
        if _ratio(fg, ac) >= 4.8: return _hx(fg)
    return '#000000'
def _price_color(ac_hex, bg_hex):
    """Price text: accent hue, lightness shifted until >=3.4:1 vs bg/card."""
    import colorsys
    ac, bg = _rgb(ac_hex), _rgb(bg_hex)
    light = _lum(bg) > 0.18
    extremes = [bg, [255,255,255]] if light else [bg, [16,19,24]]
    if all(_ratio(ac, e) >= 3.4 for e in extremes): return ac_hex
    step = -0.02 if light else 0.02
    c = ac[:]
    for _ in range(60):
        h, l, s = colorsys.rgb_to_hls(*[x/255 for x in c])
        c = [x*255 for x in colorsys.hls_to_rgb(h, max(0.0, min(1.0, l+step)), s)]
        if all(_ratio(c, e) >= 3.4 for e in extremes): break
    return _hx(c)

def design_css(slug, spec):
    arch, name, bg, ink, ac, ac2, font, radius, glyph = spec
    return f"""<style id="dx-redesign">
:root{{--bg:{bg};--ink:{ink};--ac:{ac};--ac2:{ac2};--onac:{_on_accent(ac)};--price:{_price_color(ac, bg)}}}
html.dark{{--price:{_price_color(ac, "#101318")}}}
body{{font-family:{FONTS[font]}}}
.card,.visual,input,textarea,select{{border-radius:{radius}px}}
.btn{{border-radius:{max(radius,4)}px}}
.dx-banner{{display:flex;align-items:center;gap:18px;padding:18px 0 2px;overflow:hidden}}.dx-banner>div{{min-width:0}}
.dx-glyph{{flex:0 0 auto;width:64px;height:64px;display:grid;place-items:center;font-size:30px;font-weight:900;color:var(--onac,#fff);background:var(--ac);border-radius:{radius}px;box-shadow:0 12px 28px rgba(0,0,0,.18)}}
.dx-marquee{{white-space:nowrap;font-weight:800;letter-spacing:.14em;opacity:.72;font-size:13px;animation:dxslide 26s linear infinite}}
@keyframes dxslide{{from{{transform:translateX(0)}}to{{transform:translateX(-46%)}}}}
.dx-style{{font-size:12px;font-weight:700;letter-spacing:.18em;opacity:.72;text-transform:uppercase}}
.card{{transition:transform .25s ease,box-shadow .25s ease}}
.card:hover{{transform:translateY(-5px)}}
{ARCH_CSS[arch]}
@media(prefers-reduced-motion:reduce){{.dx-marquee{{animation:none}}}}
</style>"""

def main():
    cat = json.load(open(os.path.join(TPL, "catalog.json"), encoding="utf-8"))
    assert set(SPECS) == {t["slug"] for t in cat["templates"]}, (
        set(SPECS) ^ {t["slug"] for t in cat["templates"]})
    for m in cat["templates"]:
        slug = m["slug"]; spec = SPECS[slug]
        arch, style_name = spec[0], spec[1]
        m["design"] = {"archetype": arch, "styleName": style_name,
                       "palette": {"bg": spec[2], "ink": spec[3], "accent": spec[4], "accent2": spec[5]},
                       "font": spec[6], "radius": spec[7], "glyph": spec[8],
                       "reference": "style direction only, inspired by site categories on crozz.me/globalhub; original implementation",
                       "version": "2.1.0"}
        m["version"] = "2.1.0"
        m["accent"] = spec[4]
        path = os.path.join(TPL, slug, "index.html")
        h = open(path, encoding="utf-8").read()
        h = re.sub(r'<style id="dx-redesign">.*?</style>', "", h, flags=re.S)
        h = re.sub(r'<div class="dx-banner".*?</div></div></div>\s*', "", h, flags=re.S, count=1)
        h = h.replace("</head>", design_css(slug, spec) + "</head>", 1)
        marquee = " · ".join(m["features"][:3] + [style_name] + m["features"][:3] + [style_name])
        banner = (f'<div class="dx-banner" aria-hidden="true"><div class="dx-glyph">{html.escape(spec[8])}</div>'
                  f'<div><div class="dx-style">{html.escape(style_name)} · v2.1 原创设计</div>'
                  f'<div class="dx-marquee">{html.escape(marquee)}</div></div></div>')
        h = h.replace('<main id="main">', '<main id="main">' + banner, 1)
        open(path, "w", encoding="utf-8").write(h)
        with open(os.path.join(TPL, slug, "template.json"), "w", encoding="utf-8") as fh:
            json.dump(m, fh, ensure_ascii=False, indent=1)
    cat["designVersion"] = "2.1.0"
    with open(os.path.join(TPL, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump(cat, fh, ensure_ascii=False, indent=1)
    # index: show design style name on cards (idempotent-ish: rebuild from build_templates first)
    idx_path = os.path.join(TPL, "index.html")
    idx = open(idx_path, encoding="utf-8").read()
    if "dx-style-name" not in idx:
        for m in cat["templates"]:
            marker = f'data-slug="{m["slug"]}"'
            pos = idx.find(marker)
            if pos < 0: continue
            end = idx.find("</h3>", pos)
            if end > 0:
                ins = f'<p class="meta dx-style-name">设计：{html.escape(m["design"]["styleName"])}</p>'
                idx = idx[:end+5] + ins + idx[end+5:]
        open(idx_path, "w", encoding="utf-8").write(idx)
    archs = sorted({s[0] for s in SPECS.values()})
    print(f"redesigned={len(SPECS)} archetypes={len(archs)} {archs}")

if __name__ == "__main__":
    main()
