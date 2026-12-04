import re, json

def ba(a,b): return a & b
def bx(a,b): return (a ^ b) & 0xFFFFFFFF
def bl(a,b): return (a << b) & 0xFFFFFFFF
def br(a,b): return (a & 0xFFFFFFFF) >> b
def bt(a,b): return (a & b) != 0

def tr_expr(expr, var):
    e = expr.strip()
    e = re.sub(r'::\s*\w+', '', e)
    e = re.sub(r'0[Xx][0-9A-Fa-f_]+', lambda m: str(int(m.group(0).replace('_',''),16)), e)
    e = re.sub(r'0[Bb][01_]+', lambda m: str(int(m.group(0).replace('_',''),2)), e)
    for _ in range(4):
        e = re.sub(r'(\d)_(\d)', r'\1\2', e)
    e = e.replace('~=', '!=')
    e = re.sub(r'\bnot\b', 'not', e)
    e = re.sub(r'\band\b', 'and', e)
    e = re.sub(r'\bor\b', 'or', e)
    e = e.replace(var, 'OP')
    return e

def ev(expr, op):
    try:
        return bool(eval(expr, {'ba':ba,'bx':bx,'bl':bl,'br':br,'bt':bt,'OP':op,'math':math_ns()}))
    except Exception:
        return None
class math_ns:
    floor = staticmethod(lambda x: int(x//1))
    huge = float('inf')

def lines_to_tree(region):
    """region: list of (indent, text). Build nested tree.
    Node: ('if', cond, children_then, children_else) or ('line', text)."""
    pos = [0]
    n = len(region)
    def parse_block(stop_tokens):
        children = []
        while pos[0] < n:
            ind, txt = region[pos[0]]
            if txt in stop_tokens or re.match(r'elseif\b', txt):
                return children, txt
            m = re.match(r'(if|elseif)\s+(.*?)\s+then$', txt)
            # block openers inside bodies must not desync 'end' matching
            if not m and (re.match(r'^(while|for)\b.*\bdo\s*$', txt) or txt == 'do' or txt.endswith(' do') or 'function(' in txt or txt == 'repeat'):
                # consume to matching end/until (nesting aware)
                depth = 1
                children.append(('line', txt))
                pos[0] += 1
                while pos[0] < n and depth > 0:
                    t2 = region[pos[0]][1]
                    children.append(('line', t2))
                    if re.match(r'^(while|for)\b.*\bdo\s*$', t2) or t2 == 'do' or t2.endswith(' do') or 'function(' in t2:
                        depth += 1
                    if txt == 'repeat' or (children and children[-(depth+1 if False else 1)][1] == 'repeat'):
                        pass
                    if t2.startswith('until'):
                        depth -= 1
                    elif t2 == 'end' and txt != 'repeat':
                        depth -= 1
                    pos[0] += 1
                continue
            if m:
                pos[0] += 1
                then_children, term = parse_block(('else','end'))
                else_children = []
                while term and term.startswith('elseif'):
                    mm = re.match(r'elseif\s+(.*?)\s+then$', term)
                    pos[0] += 1
                    tc2, term = parse_block(('else','end'))
                    else_children = [('if', mm.group(1), tc2, else_children)]
                if term == 'else':
                    pos[0] += 1
                    ec, term = parse_block(('end',))
                    if else_children:
                        else_children[0] = ('if', else_children[0][1], else_children[0][2], ec)
                    else:
                        else_children = ec
                if term == 'end':
                    pos[0] += 1
                children.append(('if', m.group(2), then_children, else_children))
            else:
                children.append(('line', txt))
                pos[0] += 1
        return children, None
    tree, _ = parse_block(())
    return tree

def collect_leaves(node, conds, var, out):
    """node = children list; conds = list of (expr, bool). For leaves (non-if body), record."""
    for ch in node:
        if ch[0] == 'if':
            _, cond, then_c, else_c = ch
            if var in cond:
                collect_leaves(then_c, conds + [(tr_expr(cond,var), True)], var, out)
                if else_c:
                    collect_leaves(else_c, conds + [(tr_expr(cond,var), False)], var, out)
            else:
                # non-var if: treat both branches without constraint
                collect_leaves(then_c, conds, var, out)
                if else_c:
                    collect_leaves(else_c, conds, var, out)
        else:
            pass

def extract(lines, start, end, var):
    region = []
    for i in range(start-1, end):
        raw = lines[i].rstrip('\n')
        if not raw.strip(): continue
        ind = len(raw) - len(raw.lstrip())
        region.append((ind, raw.strip()))
    tree = lines_to_tree(region)
    leaves = []
    def walk(children, conds):
        for ch in children:
            if ch[0] == 'if':
                _, cond, then_c, else_c = ch
                if var in cond:
                    tc = tr_expr(cond, var)
                    walk(then_c, conds + [(tc, True)])
                    if else_c:
                        walk(else_c, conds + [(tc, False)])
                else:
                    walk(then_c, conds)
                    if else_c:
                        walk(else_c, conds)
    walk(tree, [])
    # now find leaf bodies: re-walk collecting bodies of branches
    found = []
    def walk2(children, conds):
        for ch in children:
            if ch[0] == 'if':
                _, cond, then_c, else_c = ch
                if var in cond:
                    tc = tr_expr(cond, var)
                    process(then_c, conds + [(tc, True)])
                    if else_c:
                        process(else_c, conds + [(tc, False)])
                else:
                    process(then_c, conds)
                    if else_c:
                        process(else_c, conds)
    def process(children, conds):
        has_var_if = any(ch[0]=='if' and var in ch[1] for ch in children)
        if has_var_if:
            walk2(children, conds)
        else:
            # leaf body: all non-if statements + recurse into non-var ifs for completeness
            body = []
            def ser(chl, d=0):
                for ch in chl:
                    if ch[0] == 'line':
                        body.append('  '*d + ch[1])
                    else:
                        body.append('  '*d + 'if ' + ch[1] + ' then')
                        ser(ch[2], d+1)
                        if ch[3]:
                            body.append('  '*d + 'else')
                            ser(ch[3], d+1)
                        body.append('  '*d + 'end')
            ser(children)
            found.append((conds, body))
    walk2(tree, [])
    # solve: for each leaf, find nearest enclosing equality cond on var; brute force it alone
    ops = {}
    multi = []
    for conds, body in found:
        if not body:
            continue
        txt = ' '.join(body)
        if re.match(r'^(return [a-zA-Z_0-9]+\(\.\.\.\)\s*)+$', txt):
            continue
        eqconds = [(e,w) for e,w in conds if w and '==' in e]
        if not eqconds:
            continue
        e, w = eqconds[-1]
        sols = [op for op in range(256) if ev(e, op) is True]
        if len(sols) != 1:
            multi.append((e, sols[:5], body[0][:40]))
            continue
        op = sols[0]
        if op in ops:
            # duplicate: keep the longer body; if same length keep first
            if len(body) > len(ops[op]):
                ops[op] = body
        else:
            ops[op] = body
    return ops

lines = open('zalk_slim.lua').readlines()
out = {}
for name, var, start, end in [('L1','rg1',1468,2816), ('L2','p7h',10406,14690)]:
    ops = extract(lines, start, end, var)
    out[name] = {str(k): v for k,v in sorted(ops.items())}
    print(name, 'opcodes:', len(ops), sorted(ops.keys()))
json.dump(out, open('opmap_raw.json','w'), indent=1)
