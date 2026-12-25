#!/usr/bin/env python3
"""导出 OpenAPI 规格到 docs/openapi.json; --check 校验文件与 app/openapi.py 同步(CI 用)。"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.openapi import SPEC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'openapi.json')
text = json.dumps(SPEC, ensure_ascii=False, indent=1) + '\n'
if '--check' in sys.argv:
    cur = open(OUT).read() if os.path.exists(OUT) else ''
    if cur != text:
        print('docs/openapi.json 与 app/openapi.py 不同步, 运行 python3 scripts/dump_openapi.py')
        sys.exit(1)
    print(f"openapi in sync: {len(SPEC['paths'])} paths")
else:
    open(OUT, 'w').write(text)
    print(f"wrote docs/openapi.json: {len(SPEC['paths'])} paths")
