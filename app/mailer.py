"""可选 SMTP 邮件模块(Batch3)。零第三方依赖, 配置全走环境变量:

  SMTP_HOST / SMTP_PORT(默认587) / SMTP_USER / SMTP_PASS / SMTP_FROM
  SMTP_TLS=starttls(默认) | ssl | none
  SITE_BASE_URL  邮件里重置链接的站点地址(默认 http://127.0.0.1:8899)
  SITE_DEV_MAIL=1  开发模式: 未配 SMTP 时把邮件打印到终端(仅本地调试, 生产勿开)

未配置 SMTP_HOST 时 send_mail 不抛错: 返回 {'sent': False, 'mode': 'unconfigured'},
调用方据此走站内提示; 开发模式下打印全文并返回 mode='console'。
密码等密钥只从环境变量读, 永不落库/写日志/回接口。
"""
import os, smtplib, ssl
from email.message import EmailMessage


def mail_configured():
    return bool(os.environ.get('SMTP_HOST'))


def mail_status():
    """给管理接口看的状态: 只报是否配置与模式, 不含账号/密码。"""
    if mail_configured():
        return {'configured': True, 'mode': 'smtp',
                'tls': os.environ.get('SMTP_TLS', 'starttls'),
                'port': int(os.environ.get('SMTP_PORT', '587'))}
    return {'configured': False,
            'mode': 'console' if os.environ.get('SITE_DEV_MAIL') == '1' else 'unconfigured'}


def send_mail(to, subject, body):
    """发送一封纯文本邮件。返回 dict(sent/mode[/error]); 失败不抛异常给业务层。"""
    if not to:
        return {'sent': False, 'mode': 'no-recipient'}
    if not mail_configured():
        if os.environ.get('SITE_DEV_MAIL') == '1':
            print(f'[dev-mail] to={to} subject={subject}\n{body}', flush=True)
            return {'sent': False, 'mode': 'console'}
        return {'sent': False, 'mode': 'unconfigured'}
    msg = EmailMessage()
    msg['From'] = os.environ.get('SMTP_FROM') or os.environ.get('SMTP_USER') or 'noreply@localhost'
    msg['To'] = to
    msg['Subject'] = subject
    msg.set_content(body)
    host = os.environ['SMTP_HOST']
    port = int(os.environ.get('SMTP_PORT', '587'))
    tls = os.environ.get('SMTP_TLS', 'starttls').lower()
    try:
        if tls == 'ssl':
            srv = smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context())
        else:
            srv = smtplib.SMTP(host, port, timeout=15)
            if tls == 'starttls':
                srv.starttls(context=ssl.create_default_context())
        with srv:
            if os.environ.get('SMTP_USER'):
                srv.login(os.environ['SMTP_USER'], os.environ.get('SMTP_PASS', ''))
            srv.send_message(msg)
        return {'sent': True, 'mode': 'smtp'}
    except Exception as e:  # 邮件失败不能拖垮注册/找回主流程
        return {'sent': False, 'mode': 'smtp', 'error': type(e).__name__}


def send_password_reset(to, name, token):
    base = os.environ.get('SITE_BASE_URL', 'http://127.0.0.1:8899').rstrip('/')
    link = f'{base}/reset-password?token={token}'
    return send_mail(to, '重置你的密码',
                     f'{name}，你好：\n\n有人请求重置你的账号密码。30 分钟内打开下面链接设置新密码（链接只能用一次）：\n{link}\n\n'
                     '如果不是你本人操作，忽略这封邮件即可，密码不会被修改。')


def send_welcome(to, name):
    return send_mail(to, '欢迎注册',
                     f'{name}，你好：\n\n注册成功。登录后可在「用户分级」页查看等级与升级路径。\n')


def send_email_verification(to, name, token):
    base = os.environ.get('SITE_BASE_URL', 'http://127.0.0.1:8899').rstrip('/')
    link = f'{base}/verify-email?token={token}'
    return send_mail(to, '验证你的邮箱',
                     f'{name}，你好：\n\n24 小时内打开下面链接完成邮箱验证（链接只能用一次）：\n{link}\n\n'
                     '如果不是你本人注册，忽略这封邮件即可。')
