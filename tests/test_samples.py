"""Batch3 三套全栈样板集成测试：企业官网 / 内容社区 / 作品资源库。

每套样板用 subprocess 在随机空闲端口 + 临时 SAMPLE_DB 启动，
urllib 实测核心流程，tearDownClass 终止进程并清理临时目录。

运行：python3 -m unittest discover -s tests -p test_samples.py -v
（tests 无 __init__.py 时用 discover；有 __init__ 时也可用
python3 -m unittest tests.test_samples -v）
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMIN_PASSWORD = 'test-admin-pass'


def free_port():
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class SampleServer:
    """启动一套样板子进程，等它就绪；stop() 终止并清理。"""

    def __init__(self, sample_dir, extra_env=None):
        self.tmpdir = tempfile.mkdtemp(prefix='sample-test-')
        self.port = free_port()
        self.base = 'http://127.0.0.1:%d' % self.port
        env = dict(os.environ)
        env.update({
            'PORT': str(self.port),
            'HOST': '127.0.0.1',
            'SAMPLE_DB': os.path.join(self.tmpdir, 'test.db'),
            'ADMIN_PASSWORD': ADMIN_PASSWORD,
            'PYTHONUNBUFFERED': '1',
        })
        if extra_env:
            env.update(extra_env)
        self.log_path = os.path.join(self.tmpdir, 'server.log')
        self.log_file = open(self.log_path, 'wb')
        script = os.path.join(REPO_ROOT, 'samples', sample_dir, 'server.py')
        self.proc = subprocess.Popen(
            [sys.executable, script], cwd=REPO_ROOT, env=env,
            stdout=self.log_file, stderr=subprocess.STDOUT)
        self._wait_ready()

    def _wait_ready(self):
        deadline = time.time() + 15
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError('样板进程提前退出，日志：\n' + self._log())
            try:
                status, _, _ = self.request('GET', '/')
                if status == 200:
                    return
            except OSError:
                pass
            time.sleep(0.1)
        raise RuntimeError('样板启动超时，日志：\n' + self._log())

    def _log(self):
        try:
            with open(self.log_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except OSError:
            return '(无日志)'

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        self.log_file.close()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def request(self, method, path, body=None, cookie=''):
        """返回 (status, 解析后的 JSON 或文本, headers)。"""
        data = json.dumps(body).encode('utf-8') if body is not None else None
        req = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={'Content-Type': 'application/json', 'Cookie': cookie})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw, status, headers = resp.read(), resp.status, resp.headers
        except urllib.error.HTTPError as exc:
            raw, status, headers = exc.read(), exc.code, exc.headers
        text = raw.decode('utf-8', 'ignore')
        try:
            return status, json.loads(text), headers
        except ValueError:
            return status, text, headers


def cookie_from(headers):
    set_cookie = headers.get('Set-Cookie', '')
    return set_cookie.split(';')[0] if set_cookie else ''


def unique_name(prefix):
    return prefix + uuid.uuid4().hex[:8]


class SampleTestCase:
    # mixin：不直接继承 TestCase，避免基类本身被当成测试收集
    sample_dir = None
    extra_env = None

    @classmethod
    def setUpClass(cls):
        cls.server = SampleServer(cls.sample_dir, cls.extra_env)

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def req(self, method, path, body=None, cookie=''):
        return self.server.request(method, path, body, cookie)

    def test_page_is_self_contained_and_responsive(self):
        status, page, headers = self.req('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn('text/html', headers.get('Content-Type', ''))
        self.assertIn('<meta name="viewport"', page)          # 三端响应式
        self.assertNotIn('http://', page)                     # 无外部资源引用
        self.assertNotIn('https://', page)
        self.assertIn('演示', page)                            # 种子数据标注演示
        # 安全响应头
        self.assertEqual(headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(headers.get('X-Frame-Options'), 'DENY')


class TestCorpSite(SampleTestCase, unittest.TestCase):
    sample_dir = 'corp-site'
    extra_env = {'LEAD_RATE_LIMIT': '5'}   # 收紧限速以便实测 429

    def test_lead_flow_and_admin(self):
        # 服务 / 案例列表（种子数据）
        status, data, _ = self.req('GET', '/api/services')
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(data['services']), 4)
        self.assertIn('演示', json.dumps(data, ensure_ascii=False))
        status, data, _ = self.req('GET', '/api/cases')
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(data['cases']), 4)

        # 线索提交：正常入库
        lead_name = unique_name('张三')
        status, data, _ = self.req('POST', '/api/leads', {
            'name': lead_name, 'company': '测试公司', 'phone': '13800000000',
            'email': 'a@example.com', 'message': '想做一个企业官网，请联系我'})
        self.assertEqual(status, 201, data)
        lead_id = data['id']

        # 校验：电话格式错误被拒
        status, data, _ = self.req('POST', '/api/leads', {
            'name': '李四', 'phone': 'abc', 'message': '咨询内容足够长'})
        self.assertEqual(status, 400)

        # 蜜罐：填了隐藏字段假装成功但不入库
        honeypot_name = unique_name('蜜罐机器人')
        status, _, _ = self.req('POST', '/api/leads', {
            'name': honeypot_name, 'phone': '13800000001',
            'message': '机器人垃圾内容', 'website': 'http://spam.example'})
        self.assertEqual(status, 201)

        # 未登录不能看线索；错密码不能登录
        status, _, _ = self.req('GET', '/api/admin/leads')
        self.assertEqual(status, 401)
        status, _, _ = self.req('POST', '/api/admin/login', {'password': 'wrong'})
        self.assertEqual(status, 401)

        # 管理员登录（ADMIN_PASSWORD 环境变量生效）
        status, _, headers = self.req('POST', '/api/admin/login',
                                      {'password': ADMIN_PASSWORD})
        self.assertEqual(status, 200)
        admin_cookie = cookie_from(headers)
        self.assertIn('sample_session=', admin_cookie)
        self.assertIn('HttpOnly', headers.get('Set-Cookie', ''))

        status, data, _ = self.req('GET', '/api/admin/leads', cookie=admin_cookie)
        self.assertEqual(status, 200)
        names = [lead['name'] for lead in data['leads']]
        self.assertIn(lead_name, names)
        self.assertNotIn(honeypot_name, names)   # 蜜罐提交未入库

        # 处理线索：改状态 + 按状态筛选
        status, data, _ = self.req('PATCH', '/api/admin/leads/%d' % lead_id,
                                   {'status': 'contacted', 'note': '已电话沟通'},
                                   cookie=admin_cookie)
        self.assertEqual(status, 200, data)
        self.assertEqual(data['lead']['status'], 'contacted')
        status, data, _ = self.req('GET', '/api/admin/leads?status=contacted',
                                   cookie=admin_cookie)
        self.assertIn(lead_id, [lead['id'] for lead in data['leads']])
        status, _, _ = self.req('PATCH', '/api/admin/leads/%d' % lead_id,
                                {'status': 'bogus'}, cookie=admin_cookie)
        self.assertEqual(status, 400)

        # 限速：前面已提交 3 次（正常+校验失败+蜜罐），上限 5 次/10 分钟，
        # 再提交 2 次成功，第 6 次应被 429 拒绝
        for i in range(2):
            status, _, _ = self.req('POST', '/api/leads', {
                'name': '限速测试%d' % i, 'phone': '13800000002',
                'message': '限速测试咨询内容'})
            self.assertEqual(status, 201)
        status, data, _ = self.req('POST', '/api/leads', {
            'name': '限速测试超限', 'phone': '13800000003',
            'message': '这一条应该被限速拒绝'})
        self.assertEqual(status, 429, data)


class TestCommunity(SampleTestCase, unittest.TestCase):
    sample_dir = 'community'

    def register(self, username):
        status, data, headers = self.req('POST', '/api/register',
                                         {'username': username, 'password': 'secret123'})
        self.assertEqual(status, 201, data)
        return cookie_from(headers)

    def test_post_comment_like_and_permissions(self):
        # 种子帖子列表
        status, data, _ = self.req('GET', '/api/posts')
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(data['posts']), 3)

        # 未登录不能发帖
        status, _, _ = self.req('POST', '/api/posts', {'title': 'x', 'body': 'y'})
        self.assertEqual(status, 401)

        alice_name, bob_name = unique_name('alice'), unique_name('bob')
        alice = self.register(alice_name)
        bob = self.register(bob_name)
        # 重复注册冲突；错密码登录失败
        status, _, _ = self.req('POST', '/api/register',
                                {'username': alice_name, 'password': 'secret123'})
        self.assertEqual(status, 409)
        status, _, _ = self.req('POST', '/api/login',
                                {'username': alice_name, 'password': 'wrong-pass'})
        self.assertEqual(status, 401)

        # alice 发帖，bob 评论 + 点赞（点赞可切换）
        title = unique_name('测试帖')
        status, data, _ = self.req('POST', '/api/posts',
                                   {'title': title, 'body': '这是测试帖正文'}, cookie=alice)
        self.assertEqual(status, 201, data)
        post_id = data['post']['id']

        status, data, _ = self.req('POST', '/api/posts/%d/comments' % post_id,
                                   {'body': 'bob 的评论'}, cookie=bob)
        self.assertEqual(status, 201, data)

        status, data, _ = self.req('POST', '/api/posts/%d/like' % post_id, {}, cookie=bob)
        self.assertEqual((status, data['liked'], data['like_count']), (200, True, 1))
        status, data, _ = self.req('POST', '/api/posts/%d/like' % post_id, {}, cookie=bob)
        self.assertEqual((data['liked'], data['like_count']), (False, 0))
        status, data, _ = self.req('POST', '/api/posts/%d/like' % post_id, {}, cookie=bob)
        self.assertEqual((data['liked'], data['like_count']), (True, 1))

        # 详情含评论；搜索能找到
        status, data, _ = self.req('GET', '/api/posts/%d' % post_id)
        self.assertEqual(status, 200)
        self.assertEqual([c['body'] for c in data['post']['comments']], ['bob 的评论'])
        status, data, _ = self.req('GET', '/api/posts?q=' + urllib.parse.quote(title))
        self.assertIn(post_id, [p['id'] for p in data['posts']])

        # 越权删除被拒：bob 不能删 alice 的帖
        status, data, _ = self.req('DELETE', '/api/posts/%d' % post_id, cookie=bob)
        self.assertEqual(status, 403, data)
        status, _, _ = self.req('GET', '/api/posts/%d' % post_id)
        self.assertEqual(status, 200)   # 帖子还在

        # 作者可删自己的帖
        status, data, _ = self.req('POST', '/api/posts',
                                   {'title': '待删帖', 'body': '马上删掉'}, cookie=alice)
        temp_id = data['post']['id']
        status, _, _ = self.req('DELETE', '/api/posts/%d' % temp_id, cookie=alice)
        self.assertEqual(status, 200)
        status, _, _ = self.req('GET', '/api/posts/%d' % temp_id)
        self.assertEqual(status, 404)

        # 管理员隐藏帖子：普通用户看不到、不能评论；管理员可见并可恢复
        status, _, headers = self.req('POST', '/api/login',
                                      {'username': 'admin', 'password': ADMIN_PASSWORD})
        self.assertEqual(status, 200)
        admin = cookie_from(headers)
        status, data, _ = self.req('POST', '/api/admin/posts/%d/hide' % post_id,
                                   {'hidden': True}, cookie=admin)
        self.assertEqual(status, 200, data)
        status, data, _ = self.req('GET', '/api/posts?q=' + urllib.parse.quote(title))
        self.assertNotIn(post_id, [p['id'] for p in data['posts']])
        status, _, _ = self.req('GET', '/api/posts/%d' % post_id, cookie=bob)
        self.assertEqual(status, 404)
        status, _, _ = self.req('POST', '/api/posts/%d/comments' % post_id,
                                {'body': '隐藏帖评论'}, cookie=bob)
        self.assertEqual(status, 404)
        status, data, _ = self.req('GET', '/api/posts?q=' + urllib.parse.quote(title), cookie=admin)
        hidden = [p for p in data['posts'] if p['id'] == post_id]
        self.assertTrue(hidden and hidden[0]['hidden'])
        # 普通用户不能调用隐藏接口
        status, _, _ = self.req('POST', '/api/admin/posts/%d/hide' % post_id,
                                {'hidden': False}, cookie=bob)
        self.assertEqual(status, 403)
        status, _, _ = self.req('POST', '/api/admin/posts/%d/hide' % post_id,
                                {'hidden': False}, cookie=admin)
        self.assertEqual(status, 200)
        status, data, _ = self.req('GET', '/api/posts?q=' + urllib.parse.quote(title))
        self.assertIn(post_id, [p['id'] for p in data['posts']])

        # 登录态与登出
        status, data, _ = self.req('GET', '/api/me', cookie=alice)
        self.assertEqual(data['user']['username'], alice_name)
        self.req('POST', '/api/logout', {}, cookie=alice)
        status, data, _ = self.req('GET', '/api/me', cookie=alice)
        self.assertIsNone(data['user'])


class TestResourceLibrary(SampleTestCase, unittest.TestCase):
    sample_dir = 'resource-library'

    def test_search_favorite_rating_submit_review(self):
        # 资源目录与分类筛选、搜索
        status, data, _ = self.req('GET', '/api/resources')
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(data['resources']), 6)
        self.assertIn('电子书', data['categories'])
        status, data, _ = self.req('GET', '/api/resources?category='
                                   + urllib.parse.quote('电子书'))
        self.assertTrue(data['resources'])
        self.assertTrue(all(r['category'] == '电子书' for r in data['resources']))
        status, data, _ = self.req('GET', '/api/resources?q=Python')
        self.assertTrue(any('Python' in r['title'] for r in data['resources']))
        status, data, _ = self.req('GET', '/api/resources?q='
                                   + urllib.parse.quote(unique_name('不存在的词')))
        self.assertEqual(data['resources'], [])
        # 按下载量排序
        status, data, _ = self.req('GET', '/api/resources?sort=downloads')
        downloads = [r['downloads'] for r in data['resources']]
        self.assertEqual(downloads, sorted(downloads, reverse=True))
        target = data['resources'][0]

        # 未登录不能收藏/评分/投稿
        status, _, _ = self.req('POST', '/api/resources/%d/favorite' % target['id'], {})
        self.assertEqual(status, 401)
        status, _, _ = self.req('POST', '/api/resources',
                                {'title': 'x', 'category': '工具', 'description': 'y'})
        self.assertEqual(status, 401)

        # 注册后收藏（可切换）+ 我的收藏
        status, data, headers = self.req(
            'POST', '/api/register',
            {'username': unique_name('reader'), 'password': 'secret123'})
        self.assertEqual(status, 201, data)
        user = cookie_from(headers)
        status, data, _ = self.req('POST', '/api/resources/%d/favorite' % target['id'],
                                   {}, cookie=user)
        self.assertEqual((status, data['favorited']), (200, True))
        status, data, _ = self.req('GET', '/api/my/favorites', cookie=user)
        self.assertIn(target['id'], [r['id'] for r in data['resources']])
        status, data, _ = self.req('POST', '/api/resources/%d/favorite' % target['id'],
                                   {}, cookie=user)
        self.assertFalse(data['favorited'])
        self.req('POST', '/api/resources/%d/favorite' % target['id'], {}, cookie=user)

        # 评分：打分、改分不增加人数、非法分数被拒
        status, data, _ = self.req('POST', '/api/resources/%d/rating' % target['id'],
                                   {'score': 5}, cookie=user)
        self.assertEqual(status, 200, data)
        self.assertEqual(data['my_rating'], 5)
        rating_count = data['rating_count']
        status, data, _ = self.req('POST', '/api/resources/%d/rating' % target['id'],
                                   {'score': 1}, cookie=user)
        self.assertEqual(data['rating_count'], rating_count)
        self.assertEqual(data['my_rating'], 1)
        status, _, _ = self.req('POST', '/api/resources/%d/rating' % target['id'],
                                {'score': 9}, cookie=user)
        self.assertEqual(status, 400)

        # 下载计数：下载一次，计数 +1，内容含标题
        status, data, _ = self.req('GET', '/api/resources/%d' % target['id'])
        before = data['resource']['downloads']
        status, text, headers = self.req('GET', '/api/resources/%d/download' % target['id'])
        self.assertEqual(status, 200)
        self.assertIn(target['title'], text)
        self.assertIn('attachment', headers.get('Content-Disposition', ''))
        status, data, _ = self.req('GET', '/api/resources/%d' % target['id'])
        self.assertEqual(data['resource']['downloads'], before + 1)

        # 投稿待审核：公开列表看不到，投稿者能看到 pending
        submit_title = unique_name('我的作品')
        status, data, _ = self.req('POST', '/api/resources', {
            'title': submit_title, 'author': '测试作者', 'category': '工具',
            'description': '这是投稿的演示资源', 'tags': '测试 工具'}, cookie=user)
        self.assertEqual(status, 201, data)
        self.assertEqual(data['resource']['status'], 'pending')
        submitted_id = data['resource']['id']
        status, data, _ = self.req('GET', '/api/resources?q=' + urllib.parse.quote(submit_title))
        self.assertEqual(data['resources'], [])
        status, data, _ = self.req('GET', '/api/my/resources', cookie=user)
        mine = [r for r in data['resources'] if r['id'] == submitted_id]
        self.assertTrue(mine and mine[0]['status'] == 'pending')

        # 普通用户不能审核；管理员审核通过后上架
        status, _, _ = self.req('GET', '/api/admin/pending', cookie=user)
        self.assertEqual(status, 403)
        status, _, headers = self.req('POST', '/api/login',
                                      {'username': 'admin', 'password': ADMIN_PASSWORD})
        self.assertEqual(status, 200)
        admin = cookie_from(headers)
        status, data, _ = self.req('GET', '/api/admin/pending', cookie=admin)
        self.assertIn(submitted_id, [r['id'] for r in data['resources']])
        status, _, _ = self.req('POST', '/api/admin/resources/%d/review' % submitted_id,
                                {'action': 'bogus'}, cookie=admin)
        self.assertEqual(status, 400)
        status, data, _ = self.req('POST', '/api/admin/resources/%d/review' % submitted_id,
                                   {'action': 'approve'}, cookie=admin)
        self.assertEqual(status, 200, data)
        self.assertEqual(data['resource']['status'], 'approved')
        status, data, _ = self.req('GET', '/api/resources?q=' + urllib.parse.quote(submit_title))
        self.assertIn(submitted_id, [r['id'] for r in data['resources']])
        # 已审核的不能重复审核
        status, _, _ = self.req('POST', '/api/admin/resources/%d/review' % submitted_id,
                                {'action': 'reject'}, cookie=admin)
        self.assertEqual(status, 409)

        # 投稿被拒绝：不上架，投稿者看到 rejected
        reject_title = unique_name('被拒作品')
        status, data, _ = self.req('POST', '/api/resources', {
            'title': reject_title, 'category': '素材',
            'description': '这条会被管理员拒绝'}, cookie=user)
        rejected_id = data['resource']['id']
        status, data, _ = self.req('POST', '/api/admin/resources/%d/review' % rejected_id,
                                   {'action': 'reject'}, cookie=admin)
        self.assertEqual(data['resource']['status'], 'rejected')
        status, data, _ = self.req('GET', '/api/resources?q=' + urllib.parse.quote(reject_title))
        self.assertEqual(data['resources'], [])
        status, data, _ = self.req('GET', '/api/my/resources', cookie=user)
        mine = [r for r in data['resources'] if r['id'] == rejected_id]
        self.assertTrue(mine and mine[0]['status'] == 'rejected')


if __name__ == '__main__':
    unittest.main()
