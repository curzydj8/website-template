"""Stage 3/5/6: component registry+property schema, config inheritance, tokens, dependency graph."""
import json, re

# ---- Stage 3: component definition vs instance, property schema, slots ----
COMPONENT_DEFS = {
 'hero':  {'kind':'block','slots':['children'],'props':{'title':('string','标题'),'subtitle':('string',''),'color':('color','#111827'),'align':('enum:center,left,right','center'),'fontSize':('number:12-96',40),'spacing':('number:0-200',24)}},
 'text':  {'kind':'both','slots':['children'],'props':{'title':('string',''),'body':('string',''),'color':('color','#111827'),'fontSize':('number:10-72',16),'spacing':('number:0-200',24)}},
 'posts': {'kind':'block','slots':['children'],'props':{'title':('string','最新文章'),'limit':('number:1-50',3),'color':('color','#111827'),'fontSize':('number:10-72',16),'spacing':('number:0-200',24)}},
 'container': {'kind':'block','slots':['children'],'props':{'title':('string',''),'spacing':('number:0-200',24),'color':('color','#111827')}},
 'button':{'kind':'component','slots':[],'props':{'text':('string','按钮'),'href':('string','#'),'color':('color','#2563eb'),'fontSize':('number:10-48',16),'spacing':('number:0-100',10)}},
 'image': {'kind':'component','slots':[],'props':{'src':('string',''),'alt':('string',''),'width':('number:16-2000',640),'spacing':('number:0-100',12)}},
}
# nested constraint: blocks contain components; components are leaves
def validate_page(pg):
    errors = []
    if not isinstance(pg, dict) or not isinstance(pg.get('blocks'), list): return ['page.blocks must be list']
    seen = set()
    for b in pg['blocks']:
        _validate_node(b, 'block', seen, errors, f"blocks[{b.get('id','?')}]")
    return errors
def _validate_node(node, expect_kind, seen, errors, path):
    nid, typ = node.get('id'), node.get('type')
    if not nid: errors.append(f'{path}: missing stable id'); return
    if nid in seen: errors.append(f'{path}: duplicate id {nid}')
    seen.add(nid)
    d = COMPONENT_DEFS.get(typ)
    if not d: errors.append(f'{path}: unknown type {typ}'); return
    if d['kind'] not in (expect_kind,'both'):
        errors.append(f'{path}: {typ} is {d["kind"]}, cannot be placed as {expect_kind}'); return
    for k, v in (node.get('props') or {}).items():
        spec = d['props'].get(k)
        if not spec: continue  # forward-compatible extra props allowed
        rule = spec[0]
        if rule.startswith('number'):
            lo, hi = map(float, rule.split(':')[1].split('-'))
            if not isinstance(v, (int, float)) or not (lo <= v <= hi):
                errors.append(f'{path}.props.{k}: must be number {lo}-{hi}')
        elif rule == 'color':
            if not (isinstance(v, str) and (re.fullmatch(r'#[0-9a-fA-F]{3,8}', v) or v.startswith('token:'))):
                errors.append(f'{path}.props.{k}: must be #hex or token:name')
        elif rule.startswith('enum:'):
            if v not in rule[5:].split(','): errors.append(f'{path}.props.{k}: must be one of {rule[5:]}')
        elif rule == 'string' and not isinstance(v, str):
            errors.append(f'{path}.props.{k}: must be string')
    for ch in node.get('children') or []:
        _validate_node(ch, 'component', seen, errors, f'{path}.children[{ch.get("id","?")}]')

def prop_diff(old, new, path=''):
    """Property-path level diff for audit/permission checks."""
    out = []
    if isinstance(old, dict) and isinstance(new, dict):
        for k in sorted(set(old) | set(new)):
            out += prop_diff(old.get(k), new.get(k), f'{path}.{k}' if path else k)
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(max(len(old), len(new))):
            out += prop_diff(old[i] if i < len(old) else None, new[i] if i < len(new) else None, f'{path}[{i}]')
    elif old != new:
        out.append({'path': path, 'from': old, 'to': new})
    return out

# ---- tokens: primitive -> semantic -> component, {ref} and token:name ----
def resolve_tokens(c, theme='default'):
    raw = {r['name']: r['value'] for r in c.execute('select * from design_tokens where theme=?', (theme,))}
    def resolve(name, stack):
        if name in stack: raise ValueError('token cycle: ' + '->'.join(stack + [name]))
        v = raw.get(name)
        if v is None: return None
        m = re.fullmatch(r'\{([^}]+)\}', str(v))
        return resolve(m.group(1), stack + [name]) if m else v
    out, errors = {}, {}
    for n in raw:
        try: out[n] = resolve(n, [])
        except ValueError as e: errors[n] = str(e)
    return out, errors
def token_value(c, v):
    if isinstance(v, str) and v.startswith('token:'):
        resolved, _ = resolve_tokens(c)
        return resolved.get(v[6:], '#111827')
    return v

# ---- Stage 5: config inheritance system < website < page ----
def deep_merge(base, over):
    # 迭代版+限深64 (Day4): 防深嵌套 RecursionError 持久化崩首页
    if not (isinstance(base, dict) and isinstance(over, dict)): return over
    root = dict(base); stack = [(root, base, over, 0)]
    while stack:
        out, b, o, depth = stack.pop()
        if depth > 64: raise ValueError('config too deep')
        for k, v in o.items():
            bv = b.get(k) if isinstance(b, dict) else None
            if isinstance(bv, dict) and isinstance(v, dict):
                child = dict(bv); out[k] = child; stack.append((child, bv, v, depth + 1))
            else: out[k] = v
    return root
def resolved_config(c, page=None):
    cfg = {}
    for scope in ['system', 'website'] + ([f'page:{page}'] if page else []):
        r = c.execute("select value from config_layers where scope=? and key='site'", (scope,)).fetchone()
        if r: cfg = deep_merge(cfg, json.loads(r['value']))
    # website layer mirrors settings table (source of truth for admin form)
    from .db import get_site
    site = get_site(c); site.pop('_version', None)
    cfg = deep_merge(cfg, site)
    if page:
        r = c.execute("select value from config_layers where scope=? and key='site'", (f'page:{page}',)).fetchone()
        if r: cfg = deep_merge(cfg, json.loads(r['value']))
    return cfg

# ---- Stage 6: dependency graph, multi-type edges, cycle detection, BFS impact ----
def build_graph(c):
    """nodes: config:theme.primary / token:x / page:home / block:b1 / component:c1 / posts / media:/uploads/x
       edges: dependent -> depends_on (typed)"""
    edges = []  # (src, dst, type)
    def add(s, d, t): edges.append((s, d, t))
    for r in c.execute('select name,value from design_tokens'):
        m = re.fullmatch(r'\{([^}]+)\}', str(r['value']))
        if m: add(f"token:{r['name']}", f"token:{m.group(1)}", 'token_ref')
    for r in c.execute('select slug,schema from pages'):
        pg = json.loads(r['schema']); page = f"page:{r['slug']}"
        for key in ['theme.primary','theme.bg','theme.text','font.family','font.size','layout.spacing','logoText','nav','footer']:
            add(page, f'config:{key}', 'config_ref')
        for b in pg.get('blocks', []):
            bn = f"block:{b['id']}"; add(page, bn, 'contains'); add(bn, f"def:{b['type']}", 'component_ref')
            if b['type'] == 'posts': add(bn, 'posts', 'content_ref')
            for node in [b] + list(b.get('children') or []):
                nn = bn if node is b else f"component:{node['id']}"
                if node is not b: add(bn, nn, 'contains'); add(nn, f"def:{node['type']}", 'component_ref')
                for pk, pv in (node.get('props') or {}).items():
                    if isinstance(pv, str) and pv.startswith('token:'):
                        add(nn, pv, 'token_ref')  # pv already token:name
                    if isinstance(pv, str) and pv.startswith('/uploads/'):
                        add(nn, f'media:{pv}', 'media_ref')
    return edges
def find_cycle(edges):
    # 迭代DFS (Day4): 长链不递归
    adj = {}
    for s, d, _ in edges: adj.setdefault(s, []).append(d)
    WHITE, GRAY, BLACK = 0, 1, 2; color = {}
    for start in list(adj):
        if color.get(start, WHITE) != WHITE: continue
        stack = [(start, iter(adj.get(start, [])))]; path = [start]; color[start] = GRAY
        while stack:
            node, it = stack[-1]; advanced = False
            for m in it:
                if color.get(m, WHITE) == GRAY:
                    return path[path.index(m):] + [m]
                if color.get(m, WHITE) == WHITE:
                    color[m] = GRAY; path.append(m)
                    stack.append((m, iter(adj.get(m, [])))); advanced = True; break
            if not advanced:
                stack.pop(); path.pop(); color[node] = BLACK
    return None
def impact(c, node):
    """Reverse BFS: who depends (transitively) on node. Accepts bare names like theme.primary."""
    edges = build_graph(c)
    candidates = [node, f'config:{node}', f'token:{node}']
    target = next((x for x in candidates if any(d == x for _, d, _ in edges)), node)
    rev = {}
    for s, d, t in edges: rev.setdefault(d, []).append((s, t))
    seen, queue, affected = {target}, [target], []
    while queue:
        cur = queue.pop(0)
        for s, t in rev.get(cur, []):
            if s not in seen:
                seen.add(s); queue.append(s); affected.append({'node': s, 'via': t, 'dependsOn': cur})
    pages = sorted({a['node'][5:] for a in affected if a['node'].startswith('page:')})
    blocks = [{'page': pages[0] if pages else None, 'block': a['node'][6:]} for a in affected if a['node'].startswith('block:')]
    return {'node': node, 'resolvedNode': target, 'affected': affected, 'affectedPages': pages,
            'affectedBlocks': blocks, 'cycle': find_cycle(edges),
            'graph': [{'src': s, 'dst': d, 'type': t} for s, d, t in edges]}
def references_to(c, node):
    return [{'src': s, 'type': t} for s, d, t in build_graph(c) if d == node]
