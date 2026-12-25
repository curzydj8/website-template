# 全栈样板（samples）

三套可直接运行的全栈样板，纯开源免费，**Python 零第三方依赖**（只用标准库），
数据存 sqlite，前端单页无外部资源引用（样式/脚本全内联），电脑/平板/手机三端响应式。
三套共用一份共享小框架 `common.py`，不复制粘贴。

| 对照项 | 企业官网 corp-site | 内容社区 community | 作品资源库 resource-library |
|---|---|---|---|
| 适用场景 | 公司官网 + 获客线索 | 论坛/社区/UGC 内容站 | 资源下载站/作品库/素材站 |
| 默认端口 | 8901 | 8902 | 8903 |
| 启动命令 | `python3 samples/corp-site/server.py` | `python3 samples/community/server.py` | `python3 samples/resource-library/server.py` |
| 访客功能 | 看服务/案例、提交咨询表单 | 看帖、搜索 | 浏览/搜索/筛选资源、下载 |
| 注册用户功能 | —（无注册） | 发帖、评论、点赞、删自己的帖 | 收藏、评分、投稿 |
| 管理员功能 | 登录看线索、改跟进状态 | 隐藏/恢复帖子、删任意帖 | 审核投稿上架/拒绝 |
| 防滥用 | 表单蜜罐 + IP 限速 | 登录限速、权限校验 | 登录限速、投稿先审后发 |
| 数据表 | services / cases / leads / sessions | users / posts / comments / likes / sessions | users / resources / favorites / ratings / sessions |
| 账号 | 管理员单密码（见下） | demo/demo1234、admin | demo/demo1234、admin |

## 快速开始

在仓库根目录执行（需要 Python 3.9+，无需 pip 安装任何东西）：

```bash
python3 samples/corp-site/server.py        # 打开 http://127.0.0.1:8901
python3 samples/community/server.py        # 打开 http://127.0.0.1:8902
python3 samples/resource-library/server.py # 打开 http://127.0.0.1:8903
```

首次启动自动建表并写入中文种子数据（均标注「演示」），数据库文件生成在各样板目录的
`data.db`（运行时生成，不要提交到仓库，`samples/.gitignore` 已忽略）。

## 通用环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | 8901/8902/8903 | 监听端口 |
| `HOST` | `127.0.0.1` | 监听地址；对外提供服务时经反向代理，或设 `0.0.0.0` |
| `SAMPLE_DB` | 各样板目录 `data.db` | sqlite 数据库文件路径 |
| `ADMIN_PASSWORD` | `admin123` | 管理员密码，**上线前必须改**（见各样板 README 警告） |
| `COOKIE_SECURE` | 未设 | 设为 `1` 时 session cookie 带 `Secure`，HTTPS 部署时打开 |
| `SAMPLE_DEBUG` | 未设 | 设为 `1` 时打印请求日志 |

企业官网另有 `LEAD_RATE_LIMIT`（每 IP 10 分钟线索提交上限，默认 10）。

## 共享框架 common.py

三套样板共用，避免三份复制：

- sqlite 连接（WAL + 外键）、建表、种子辅助 `seed_if_empty`
- JSON/HTML/下载响应与统一安全响应头（CSP、nosniff、X-Frame-Options 等）
- pbkdf2 密码哈希、session cookie 登录（HttpOnly + SameSite=Lax，服务端 sessions 表）
- 极简路由分发（`/api/posts/{id}` 路径参数）、内存限速器、字段校验
- 注册/登录/登出/当前用户通用接口（社区与资源库共用）

## 测试

```bash
python3 -m unittest discover -s tests -p test_samples.py -v
```

测试用子进程在随机空闲端口 + 临时数据库启动每套样板，实测核心流程：
企业官网线索提交/蜜罐/限速/管理员处理、社区注册发帖评论点赞越权删除被拒/管理员隐藏、
资源库搜索收藏评分投稿审核。

## 部署说明（通用）

样板是单进程服务，适合小站与二次开发起点。正式部署建议：

1. 改管理员密码：`ADMIN_PASSWORD='强密码' python3 samples/corp-site/server.py`
2. 前面放一层反向代理（nginx/Caddy）做 HTTPS 与域名，样板只监听 `127.0.0.1`，
   并设 `COOKIE_SECURE=1`。
3. 用 systemd 或 supervisor 保活，`WorkingDirectory` 设为仓库根目录。
4. 备份就是复制 `data.db` 文件（建议停服或用 `sqlite3 data.db ".backup 备份.db"`）。
5. 限速器是单进程内存实现；多进程/多机部署时换共享存储。
6. 种子数据是虚构演示内容，上线前替换为真实内容（改各 `server.py` 的 `SEED_*`
   并删旧 `data.db` 重新生成，或直接改数据库）。
