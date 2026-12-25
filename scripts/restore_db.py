#!/usr/bin/env python3
"""SQLite 恢复: 校验(sha256 + integrity_check + 必需表) -> 恢复前自动备份现库 -> 原子替换 -> 复检。

用法:
  python3 scripts/restore_db.py backups/site-20261225120000.db [--db data/site.db] [--yes]
恢复会覆盖目标库; 覆盖前自动生成 backups/pre-restore-<时间>.db, 恢复错了还能退回。
无 .sha256 校验文件时默认拒绝, 确认来源可信才加 --allow-no-checksum。
恢复后请重启服务(server.py 启动时 seed/migrate 会补齐后续迁移)。
"""
import argparse, hashlib, os, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.db import DB, BACKUP_DIR, backup_db_file

REQUIRED_TABLES = {'users', 'settings', 'schema_migrations'}

def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''): h.update(chunk)
    return h.hexdigest()

def check_backup(path, allow_no_checksum):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        sys.exit(f'错误: 备份文件不存在或为空: {path}')
    sidecar = path + '.sha256'
    if os.path.exists(sidecar):
        expect = open(sidecar).read().split()[0]
        actual = sha256_of(path)
        if actual != expect:
            sys.exit(f'错误: sha256 不匹配, 备份可能已损坏/被篡改\n  期望 {expect}\n  实际 {actual}')
        print('sha256 校验通过')
    elif not allow_no_checksum:
        sys.exit(f'错误: 缺少校验文件 {sidecar}; 确认来源可信后加 --allow-no-checksum')
    else:
        print('警告: 无 sha256 校验文件, 按 --allow-no-checksum 继续')
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        ok = c.execute('PRAGMA integrity_check').fetchone()[0]
        if ok != 'ok': sys.exit(f'错误: integrity_check 失败: {ok}')
        tables = {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
        missing = REQUIRED_TABLES - tables
        if missing: sys.exit(f'错误: 备份缺少必需表 {sorted(missing)}, 不是本站数据库')
        versions = [r[0] for r in c.execute('select version from schema_migrations order by version')]
        counts = {t: c.execute(f'select count(*) from {t}').fetchone()[0]
                  for t in ('users', 'pages', 'posts') if t in tables}
    finally: c.close()
    print(f'integrity_check ok; migrations={versions}; 行数={counts}')
    return versions

def main():
    ap = argparse.ArgumentParser(description='SQLite 恢复')
    ap.add_argument('backup', help='备份文件路径')
    ap.add_argument('--db', default=DB, help='目标数据库路径(将被覆盖)')
    ap.add_argument('--yes', action='store_true', help='跳过交互确认')
    ap.add_argument('--allow-no-checksum', action='store_true', help='无 .sha256 时仍恢复')
    a = ap.parse_args()
    check_backup(a.backup, a.allow_no_checksum)
    if not a.yes:
        ans = input(f'将覆盖 {a.db}, 继续? [y/N] ').strip().lower()
        if ans != 'y': sys.exit('已取消')
    if os.path.exists(a.db) and os.path.getsize(a.db) > 0:
        pre = os.path.join(BACKUP_DIR, f"pre-restore-{time.strftime('%Y%m%d%H%M%S')}.db")
        backup_db_file(a.db, pre)
        print(f'现库已备份: {pre}')
    os.makedirs(os.path.dirname(os.path.abspath(a.db)), exist_ok=True)
    tmp = a.db + '.restore-tmp'
    src = sqlite3.connect(f'file:{a.backup}?mode=ro', uri=True)
    try:
        dst = sqlite3.connect(tmp)
        try: src.backup(dst)
        finally: dst.close()
    finally: src.close()
    for suffix in ('-wal', '-shm'):
        if os.path.exists(a.db + suffix): os.remove(a.db + suffix)
    os.replace(tmp, a.db)
    c = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True)
    try:
        ok = c.execute('PRAGMA integrity_check').fetchone()[0]
        versions = [r[0] for r in c.execute('select version from schema_migrations order by version')]
    finally: c.close()
    if ok != 'ok': sys.exit(f'错误: 恢复后 integrity_check 失败: {ok}(可用 pre-restore 备份退回)')
    print(f'恢复完成: {a.db}; integrity ok; migrations={versions}; 请重启服务')
    return 0

if __name__ == '__main__':
    sys.exit(main())
