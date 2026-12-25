#!/usr/bin/env python3
"""SQLite 在线备份: sqlite3 backup API(WAL 安全) + sha256 校验文件 + 可选轮转。

用法:
  python3 scripts/backup_db.py [--db data/site.db] [--out-dir backups] [--keep 14]
默认库路径取环境变量 SITE_DB, 否则 data/site.db; 默认目录取 SITE_BACKUP_DIR, 否则 backups/。
轮转只清理本脚本生成的 site-*.db, 不动 pre-migration-*/pre-restore-* 备份。
"""
import argparse, glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.db import DB, BACKUP_DIR, backup_db_file

def main():
    ap = argparse.ArgumentParser(description='SQLite 在线备份')
    ap.add_argument('--db', default=DB, help='源数据库路径')
    ap.add_argument('--out-dir', default=BACKUP_DIR, help='备份输出目录')
    ap.add_argument('--keep', type=int, default=0, help='保留最近 N 份 site-*.db, 0=不轮转')
    a = ap.parse_args()
    dest = os.path.join(a.out_dir, f"site-{time.strftime('%Y%m%d%H%M%S')}.db")
    path, digest = backup_db_file(a.db, dest)
    print(f'backup: {path}')
    print(f'sha256: {digest}')
    print(f'size: {os.path.getsize(path)} bytes')
    if a.keep > 0:
        old = sorted(glob.glob(os.path.join(a.out_dir, 'site-*.db')))[:-a.keep]
        for f in old:
            os.remove(f)
            if os.path.exists(f + '.sha256'): os.remove(f + '.sha256')
            print(f'rotated out: {f}')
    return 0

if __name__ == '__main__':
    sys.exit(main())
