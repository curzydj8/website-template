"""OpenAPI 3.1 规格(Batch3): 主服务 /api 接口的机器可读文档。
GET /api/openapi.json 返回本规格; GET /api/docs 渲染无外部依赖的接口列表页;
scripts/dump_openapi.py 把它导出为 docs/openapi.json 并在 CI 校验同步。
写接口统一: 登录 session cookie + X-CSRF-Token 头(先 GET /api/csrf)。
"""

def _op(summary, tag, auth=None, body=None, params=None, responses=None):
    o = {'summary': summary, 'tags': [tag],
         'responses': responses or {'200': {'description': '成功'}}}
    if auth:
        o['security'] = [{'sessionCookie': []}]
        o['description'] = f'需登录' + (f'且具备权限 {auth}' if auth != 'login' else '')
    if params:
        o['parameters'] = params
    if body:
        o['requestBody'] = {'required': True, 'content': {
            'application/json': {'schema': {'type': 'object', 'properties': body}}}}
    return o

def _p(name, where='query', required=False, desc=''):
    return {'name': name, 'in': where, 'required': required,
            'schema': {'type': 'string'}, 'description': desc}

_S = {'type': 'string'}
PATHS = {
 '/api/health': {'get': _op('健康检查(含迁移版本)', '系统')},
 '/api/selfcheck': {'get': _op('自检: 数据库/页面schema/令牌/依赖环', '系统')},
 '/api/openapi.json': {'get': _op('本 OpenAPI 规格', '系统')},
 '/api/settings': {
   'get': _op('站点配置', '配置'),
   'put': _op('更新站点配置(乐观锁 _version)', '配置', 'config.update', {'_version': {'type': 'integer'}})},
 '/api/config/resolved': {'get': _op('分层配置解析结果', '配置', params=[_p('page')])},
 '/api/config/{scope}': {'put': _op('写配置层(system/website/page:slug)', '配置', 'config.update',
                                   {}, [_p('scope', 'path', True)])},
 '/api/tokens': {'get': _op('设计令牌三层解析', '配置')},
 '/api/tokens/{name}': {
   'put': _op('改令牌(成环回滚)', '配置', 'token.update', {'value': _S}, [_p('name', 'path', True)]),
   'delete': _op('删令牌(被引用 409)', '配置', 'content.delete', params=[_p('name', 'path', True)])},
 '/api/components': {'get': _op('组件定义与构建状态', '配置')},
 '/api/components/{name}/build': {'post': _op('构建组件', '配置', 'page.update', {}, [_p('name', 'path', True)])},
 '/api/register': {'post': _op('注册(蜜罐+限速, 强密码)', '账号',
                               body={'name': _S, 'email': _S, 'password': _S, 'website': _S})},
 '/api/login': {'post': _op('登录(限速, 返回 mustChangePassword)', '账号',
                            body={'name': _S, 'password': _S})},
 '/api/logout': {'post': _op('登出', '账号', 'login', {})},
 '/api/csrf': {'get': _op('领取 CSRF 令牌(cookie+返回值)', '账号', 'login')},
 '/api/me': {'get': _op('当前用户/等级/权限(未登录为 guest)', '账号')},
 '/api/roles': {'get': _op('七级注册分级与权限矩阵', '账号')},
 '/api/email/verify': {'post': _op('邮箱验证: 凭一次性令牌激活(24小时)', '账号',
                               body={'token': _S})},
 '/api/email/resend': {'post': _op('重发邮箱验证链接(防枚举, 恒返回 ok; SMTP 可选)', '账号',
                               body={'email': _S})},
 '/api/password': {'post': _op('改密(验旧密码, 吊销其他会话)', '账号', 'login',
                               {'oldPassword': _S, 'password': _S})},
 '/api/password/forgot': {'post': _op('找回密码: 发一次性重置链接(防枚举, 恒返回 ok; SMTP 可选)',
                                      '账号', body={'name': _S, 'email': _S})},
 '/api/password/reset': {'post': _op('凭重置令牌设新密码(30分钟/一次性)', '账号',
                                     body={'token': _S, 'password': _S})},
 '/api/mail/status': {'get': _op('SMTP 配置状态(不含密钥)', '系统', 'audit.read')},
 '/api/me/export': {'get': _op('导出我的数据(不含密码哈希)', '账号', 'login')},
 '/api/me/delete': {'post': _op('自助删除账号(验密码; 最后一个超管不可删)', '账号', 'login',
                                {'password': _S})},
 '/api/users': {
   'get': _op('用户列表', '用户管理', 'user.manage'),
   'post': _op('建/改用户与角色(admin 授予限超管)', '用户管理', 'user.manage',
               {'name': _S, 'password': _S, 'role': _S, 'mustChangePassword': {'type': 'boolean'}})},
 '/api/users/{name}/status': {'post': _op('停用/启用用户(停用踢会话)', '用户管理', 'user.manage',
                                          {'status': {'type': 'string', 'enum': ['active', 'suspended', 'banned']}},
                                          [_p('name', 'path', True)])},
 '/api/pages/{slug}': {
   'get': _op('页面 schema', '内容', params=[_p('slug', 'path', True)]),
   'put': _op('保存页面(校验+乐观锁)', '内容', 'page.update', {}, [_p('slug', 'path', True)])},
 '/api/pages/{slug}/draft': {
   'get': _op('读草稿', '内容', 'audit.read', params=[_p('slug', 'path', True)]),
   'put': _op('存草稿', '内容', 'page.update', {}, [_p('slug', 'path', True)])},
 '/api/posts': {
   'get': _op('已发布文章(?all=1 全量限 editor+)', '内容', params=[_p('all')]),
   'post': _op('新建文章', '内容', 'content.update',
               {'title': _S, 'body': _S, 'cover': _S, 'status': _S})},
 '/api/posts/{id}': {
   'get': _op('文章详情', '内容', params=[_p('id', 'path', True)]),
   'put': _op('改文章(乐观锁 version)', '内容', 'content.update', {}, [_p('id', 'path', True)]),
   'delete': _op('删文章(admin+)', '内容', 'content.delete', params=[_p('id', 'path', True)])},
 '/api/posts/{id}/transition': {'post': _op('文章状态流转 draft/published/archived', '内容',
                                            'content.update', {'status': _S}, [_p('id', 'path', True)])},
 '/api/comments': {
   'get': _op('评论列表(visible)', '互动', params=[_p('slug', 'query', True)]),
   'post': _op('发评论(蜜罐+限速)', '互动', 'comment.create', {'slug': _S, 'body': _S})},
 '/api/comments/{id}/moderate': {'post': _op('评论审核 visible/hidden', '互动', 'comment.moderate',
                                             {'status': _S}, [_p('id', 'path', True)])},
 '/api/favorites': {'post': _op('收藏/取消(积分+2/扣回防刷)', '互动', 'template.favorite', {'slug': _S})},
 '/api/ratings': {'post': _op('评分 1-5(首次+5分)', '互动', 'template.rating',
                              {'slug': _S, 'score': {'type': 'integer', 'minimum': 1, 'maximum': 5}})},
 '/api/submissions': {
   'get': _op('投稿列表(审核者看全部, 其余看自己)', '互动', 'submission.create'),
   'post': _op('投稿', '互动', 'submission.create', {'title': _S, 'slug': _S})},
 '/api/submissions/{id}/review': {'post': _op('审核投稿(通过+50分并升 contributor)', '互动',
                                              'submission.review', {'approve': {'type': 'boolean'}},
                                              [_p('id', 'path', True)])},
 '/api/upload': {'post': _op('上传图片(multipart, 5MB, 魔数校验)', '内容', 'media.upload')},
 '/api/uploads/{name}': {'delete': _op('删上传文件(被引用 409)', '内容', 'content.delete',
                                       params=[_p('name', 'path', True)])},
 '/api/impact': {'get': _op('依赖影响分析', '系统', params=[_p('node')])},
 '/api/deps': {'get': _op('依赖图与环检测', '系统')},
 '/api/deps/check': {'post': _op('检查给定边是否成环', '系统', body={'edges': {'type': 'array'}})},
 '/api/events': {'get': _op('Outbox 事件', '运维', 'audit.read')},
 '/api/events/dispatch': {'post': _op('派发 Outbox 事件', '运维', 'content.update', {})},
 '/api/audit': {'get': _op('审计日志', '运维', 'audit.read')},
 '/api/changes': {'get': _op('变更记录', '运维', 'audit.read')},
 '/api/versions': {'get': _op('发布版本列表', '运维', 'audit.read')},
 '/api/versions/{id}/rollback': {'post': _op('回滚到版本快照', '运维', 'release.publish', {},
                                             [_p('id', 'path', True)])},
 '/api/versions/{id}': {'delete': _op('删版本(admin+)', '运维', 'content.delete',
                                      params=[_p('id', 'path', True)])},
 '/api/publish': {'post': _op('发布快照', '运维', 'release.publish', {'note': _S})},
 '/api/export': {'post': _op('静态导出 release', '运维', 'release.publish', {'baseUrl': _S})},
 '/api/backup': {'post': _op('整站备份 zip(DB+uploads)', '运维', 'release.publish', {})},
 '/api/cache': {'get': _op('渲染缓存清单', '运维', 'audit.read')},
}

SPEC = {
 'openapi': '3.1.0',
 'info': {'title': 'website-template API', 'version': '2.3.0',
          'description': '零第三方依赖 Python 后端。写接口需 session cookie + X-CSRF-Token(先 GET /api/csrf);'
                         '七级注册分级权限由服务端逐接口校验; SMTP 为可选模块(见 /api/mail/status)。'},
 'servers': [{'url': '/', 'description': '本站'}],
 'tags': [{'name': t} for t in ('系统', '账号', '用户管理', '配置', '内容', '互动', '运维')],
 'components': {'securitySchemes': {'sessionCookie': {
     'type': 'apiKey', 'in': 'cookie', 'name': 'session',
     'description': '登录/注册后下发; 写接口另需 X-CSRF-Token 头与 csrf cookie 一致'}}},
 'paths': PATHS,
}
