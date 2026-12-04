import json, re, pickle

OPS=json.load(open('ops_classed.json'))
protos=pickle.load(open('protos.pkl','rb'))

def unesc(s):
    return re.sub(r'\\x([0-9a-fA-F]{2})', lambda mm: chr(int(mm.group(1),16)), s)

def qstr(s):
    s=unesc(s)
    out=[]
    for ch in s:
        if ch=='"': out.append('\\"')
        elif ch=='\\': out.append('\\\\')
        elif ch=='\n': out.append('\\n')
        elif ord(ch)<32 or ord(ch)>126: out.append('\\x%02x'%ord(ch))
        else: out.append(ch)
    return '"'+''.join(out)+'"'

def lua_num(expr, names):
    e=expr.strip()
    e=re.sub(r'::\s*\w+','',e)
    e=re.sub(r'0[Xx][0-9A-Fa-f_]+',lambda m:str(int(m.group(0).replace('_',''),16)),e)
    e=re.sub(r'0[Bb][01_]+',lambda m:str(int(m.group(0).replace('_',''),2)),e)
    for _ in range(3): e=re.sub(r'(\d)_(\d)',r'\1\2',e)
    for nm,val in sorted(names.items(),key=lambda x:-len(x[0])):
        e=re.sub(rf'(?<![\w]){re.escape(nm)}(?![\w])',str(val),e)
    try:
        return eval(e,{'bx':lambda a,b:(a^b)&0xFFFFFFFF,'ba':lambda a,b:a&b,'math':None})
    except Exception:
        return 0

def apply_tr(tr, a, b, c, varnames):
    A,B,C=varnames
    ns={A:a,B:b,C:c}
    for line in tr:
        line=line.strip()
        m=re.match(r'^(\w+),\s*(\w+)\s*=\s*(\w+),\s*(\w+)$',line)
        if m and all(x in ns for x in m.groups()):
            l1,l2,r1,r2=m.groups()
            ns[l1],ns[l2]=ns[r1],ns[r2];continue
        m=re.match(r'^(\w+)\s*=\s*(.+)$',line)
        if m:
            var,rhs=m.groups()
            ns[var]=lua_num(rhs,{k:ns[k] for k in (A,B,C) if k in ns})
    return ns[A],ns[B],ns[C]

VN={'L1':('w96','txj','__8'),'L2':('y4o','npm','_0x')}

def const_repr(c):
    idx,typ,val=c
    if typ=='str': return qstr(val)
    if typ=='number':
        try:
            f=float(val)
            return str(int(f)) if f==int(f) else str(f)
        except: return val
    if typ=='boolean': return val
    if typ=='nil' or val=='nil': return 'nil'
    if typ=='table': return '<encstr>'
    return str(val)

def render(L, cls, A, B, C, K, enx, enx2, idx):
    R=lambda n:f'R[{n}]'
    Kv=lambda n: K[n-1] if 0<n<=len(K) else f'K[{n}]'
    g={
      'MOVE':f'{R(A)} = {R(B)}',
      'MOVE2':f'{R(A)} = {R(B)} ; {R(A+1)} = {R(C)}',
      'LOADK':f'{R(A)} = {Kv(B)}',
      'LOADK2':f'{R(A)} = {Kv(B)} ; {R(A+1)} = {Kv(C)}',
      'GETGLOBAL':f'{R(A)} = _ENV[{Kv(B)}]',
      'SETGLOBAL':f'_ENV[{Kv(B)}] = {R(A)}',
      'GETFIELD':f'{R(A)} = {R(B)}[{Kv(C)}]',
      'GETTABLE':f'{R(A)} = {R(B)}[{R(C)}]',
      'SETFIELD':f'{R(A)}[{Kv(B)}] = {R(C)}',
      'SETTABLE':f'{R(A)}[{R(B)}] = {R(C)}',
      'SELF':f'{R(A+1)} = {R(B)} ; {R(A)} = {R(B)}[{Kv(C)}]',
      'NEWTABLE':f'{R(A)} = {{}}',
      'UNM':f'{R(A)} = -{R(B)}',
      'NOT':f'{R(A)} = not {R(B)}',
      'LEN':f'{R(A)} = #{R(B)}',
      'CONCAT':f'{R(A)} = concat({R(B)}..{R(C)})',
      'GETUPVAL':f'{R(A)} = U[{B}]',
      'SETUPVAL':f'U[{B}] = {R(A)}',
      'CLOSEUPV':f'close_upvalues({A})',
      'CLOSURE':f'{R(A)} = closure(proto_{B}, upvals)',
      'CALL':f'{R(A)}.. = {R(A)}(args na={B}, nret={C})',
      'CALLFIX':f'{R(A)}.. = {R(A)}({R(A+1)}, {R(A+2)}) nret={C}',
      'RETURN':f'return {R(A)}..(nr={B})',
      'SETLIST':f'{R(A)}[{C}..] = table.pack region n={B}',
      'VARARG':f'{R(A)}.. = ...(cnt={B})',
      'REGCLEAR':f'clear {R(A)}..{R(B)}',
      'FORLOOP':f'forloop {R(A)} step {R(A+2)} -> L{B}',
      'FORPREP':f'forprep {R(A)} -> L{B}',
      'LOADBOOL':f'{R(A)} = ' + str(B!=0).lower() + (f' ; goto L{enx2}' if C!=0 else ''),
      'TRAP':'-- TRAP (decoy/kill branch)',
      'OPMUTATE':f'-- OPMUTATE rewrites instr at idx {A}',
      'NOP':'-- nop',
    }
    t=cls[0]
    if t=='ARITH_RR': return f'{R(A)} = {R(B)} {cls[1]} {R(C)}'
    if t=='ARITH_RK': return f'{R(A)} = {R(B)} {cls[1]} {Kv(C)}'
    if t=='ARITH_KR': return f'{R(A)} = {Kv(B)} {cls[1]} {R(C)}'
    if t=='IDIVRR': return f'{R(A)} = {R(B)} // {R(C)}'
    if t=='IDIVRK': return f'{R(A)} = {R(B)} // {Kv(C)}'
    if t=='CMP_RR': return f'if ({R(B)} {cls[1]} {R(C)}) ~= ({str(A!=0)}) then goto L{enx2} end'
    if t=='CMP_RK': return f'if ({R(B)} {cls[1]} {Kv(C)}) ~= ({str(A!=0)}) then goto L{enx2} end'
    if t=='CONCAT_RK': return f'{R(A)} = {R(B)} .. {Kv(C)}'
    if t=='CONCAT_KR': return f'{R(A)} = {Kv(B)} .. {R(C)}'
    if t=='TESTN': return f'if not {R(A)} then goto L{B} end'
    if t=='TESTT': return f'if {R(A)} then goto L{B} end'
    if t=='TESTC': return f'if (not {R(B)}) ~= ({str(C==0)}) then goto L{enx2} end'
    if t=='TESTSET': return f'if (not {R(B)}) ~= ({str(C==0)}) then goto L{enx2} else {R(A)} = {R(B)} end'
    if t=='JMP': return (f'goto L{B}' if B!=enx else 'goto L'+str(B))
    if t=='SKIP': return f'goto L{enx2}'
    return g.get(t, f'-- unknown {cls}')

# build proto tree from print order + depth
ordered=[p for p in protos]
# assign ids in print order
for i,p in enumerate(ordered): p['id']=i
# reconstruct parentage via depth stack
stack=[]
for p in ordered:
    d=int(p['meta']['d'])
    p['parent']=None
    while stack and int(stack[-1]['meta']['d'])>=d: stack.pop()
    if stack: p['parent']=stack[-1]['id']
    stack.append(p)
    p['children']=[]
for p in ordered:
    if p['parent'] is not None:
        ordered[p['parent']]['children'].append(p['id'])
# child index within parent = order of appearance
for p in ordered:
    p['childidx']={cid:i+1 for i,cid in enumerate(p['children'])}

out_l1=[];out_l2=[]
report={'L1':{'protos':0,'instr':0,'ops':{}},'L2':{'protos':0,'instr':0,'ops':{}}}
for p in ordered:
    L=p['layer']
    if L not in('L1','L2'): continue
    out = out_l1 if L=='L1' else out_l2
    meta=p['meta']
    K=[const_repr(c) for c in sorted(p['consts'],key=lambda x:x[0])]
    out.append(f"-- proto p{p['id']} parent={p['parent']} depth={meta['d']} np={meta['np']} vararg={meta['iv']} maxstack={meta['ms']} entry={meta['ep']} ninstr={meta['ni']}")
    varnames=VN[L]
    opsl=OPS[L]
    # jump targets
    targets=set()
    for ins in p['instr']:
        targets.add(ins['enx'])
    int_by_idx={ins['idx']:ins for ins in p['instr']}
    report[L]['protos']+=1
    report[L]['instr']+=len(p['instr'])
    for ins in p['instr']:
        dop=ins['dop']
        if str(dop) not in opsl: 
            out.append(f'L{ins["idx"]}: -- undecoded op {dop}')
            continue
        ent=opsl[str(dop)]
        cls=ent['cls'] if isinstance(ent['cls'],list) else [ent['cls']]
        report[L]['ops'][cls[0]]=report[L]['ops'].get(cls[0],0)+1
        a,b,c=apply_tr(ent['tr'], ins['da'], ins['db'], ins['dc'], varnames)
        enx=ins['enx']; enx2=int_by_idx.get(enx,{}).get('enx', enx) if enx in int_by_idx else enx
        line=render(L,cls,a,b,c,K,enx,enx2,ins['idx'])
        lbl=f'L{ins["idx"]}: '
        out.append(lbl+line)
    out.append('')
open('lifted_L1.lua','w').write('\n'.join(out_l1))
open('lifted_L2.lua','w').write('\n'.join(out_l2))
print('L1:',report['L1']['protos'],'protos',report['L1']['instr'],'instr')
print('L2:',report['L2']['protos'],'protos',report['L2']['instr'],'instr')
print('L1 op usage:',sorted(report['L1']['ops'].items(),key=lambda x:-x[1])[:12])
print('L2 op usage:',sorted(report['L2']['ops'].items(),key=lambda x:-x[1])[:12])
json.dump(report,open('lift_report.json','w'),indent=1)
