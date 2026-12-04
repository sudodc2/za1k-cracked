import json, re, pickle

OPS=json.load(open('ops_classed.json'))
protos=pickle.load(open('protos.pkl','rb'))

def unesc(s):
    return re.sub(r'\\x([0-9a-fA-F]{2})', lambda mm: chr(int(mm.group(1),16)), s)
def qstr(s):
    s=unesc(s)
    if s.endswith('\n'): s=s[:-1]   # LCG terminator artifact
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
            f=float(val); return str(int(f)) if f==int(f) else str(f)
        except: return val
    if typ=='boolean': return val
    if typ=='nil' or val=='nil': return 'nil'
    return str(val)

def render(L, cls, A, B, C, K, enx, enx2, idx):
    R=lambda n:f'R{n}'
    Kv=lambda n: K[n-1] if 0<n<=len(K) else f'K[{n}]'
    t=cls[0]
    if t=='ARITH_RR': return f'{R(A)} = {R(B)} {cls[1]} {R(C)}'
    if t=='ARITH_RK': return f'{R(A)} = {R(B)} {cls[1]} {Kv(C)}'
    if t=='ARITH_KR': return f'{R(A)} = {Kv(B)} {cls[1]} {R(C)}'
    if t=='IDIVRR': return f'{R(A)} = {R(B)} // {R(C)}'
    if t=='IDIVRK': return f'{R(A)} = {R(B)} // {Kv(C)}'
    if t=='CMP_RR': return f'if not ({R(B)} {cls[1]} {R(C)}) == {str(A!=0).lower()} then goto L{enx2} end'
    if t=='CMP_RK': return f'if not ({R(B)} {cls[1]} {Kv(C)}) == {str(A!=0).lower()} then goto L{enx2} end'
    if t=='CONCAT_RK': return f'{R(A)} = {R(B)} .. {Kv(C)}'
    if t=='CONCAT_KR': return f'{R(A)} = {Kv(B)} .. {R(C)}'
    if t=='TESTN': return f'if not {R(A)} then goto L{B} end'
    if t=='TESTT': return f'if {R(A)} then goto L{B} end'
    if t=='TESTC': return f'if (not {R(B)}) == {str(C==0).lower()} then goto L{enx2} end'
    if t=='TESTSET': return f'if (not {R(B)}) ~= {str(C==0).lower()} then goto L{enx2} else {R(A)} = {R(B)} end'
    if t=='JMP': return f'goto L{B}'
    if t=='SKIP': return f'goto L{enx2}'
    g={
      'MOVE':f'{R(A)} = {R(B)}','MOVE2':f'{R(A)} = {R(B)} ; {R(A+1)} = {R(C)}',
      'LOADK':f'{R(A)} = {Kv(B)}','LOADK2':f'{R(A)} = {Kv(B)} ; {R(A+1)} = {Kv(C)}',
      'GETGLOBAL':f'{R(A)} = _ENV[{Kv(B)}]','SETGLOBAL':f'_ENV[{Kv(B)}] = {R(A)}',
      'GETFIELD':f'{R(A)} = {R(B)}[{Kv(C)}]','GETTABLE':f'{R(A)} = {R(B)}[{R(C)}]',
      'SETFIELD':f'{R(A)}[{Kv(B)}] = {R(C)}','SETTABLE':f'{R(A)}[{R(B)}] = {R(C)}',
      'SELF':f'{R(A+1)} = {R(B)} ; {R(A)} = {R(B)}[{Kv(C)}]',
      'NEWTABLE':f'{R(A)} = {{}}','UNM':f'{R(A)} = -{R(B)}','NOT':f'{R(A)} = not {R(B)}',
      'LEN':f'{R(A)} = #{R(B)}','CONCAT':f'{R(A)} = {R(B)} .. ... .. {R(C)}',
      'GETUPVAL':f'{R(A)} = U{B}','SETUPVAL':f'U{B} = {R(A)}',
      'CLOSEUPV':f'-- close upvalues >= {A}',
      'CLOSURE':f'{R(A)} = closure(child_proto[{B}], upvals)',
      'RETURN':(f'return' if B==0 else (f'return {R(A)}' if B==2 else f'return {R(A)}..{R(A+B-2)}')),
      'SETLIST':f'setlist {R(A)}[{C*50}..] = {R(A+1)}.. n={B}',
      'VARARG':f'{R(A)}.. = ...(n={B})',
      'REGCLEAR':f'for i={A},{B} do R[i]=nil end',
      'FORLOOP':f'-- forloop: {R(A)} += {R(A+2)}; if in-range then {R(A+3)}={R(A)}, goto L{B}',
      'FORPREP':f'-- forprep {R(A)}: goto L{B}',
      'LOADBOOL':f'{R(A)} = {str(B!=0).lower()}' + (f' ; goto L{enx2}' if C!=0 else ''),
      'TRAP':'-- TRAP decoy branch',
      'OPMUTATE':'',
      'NOP':'-- nop',
      'CALL':f'-- call: {R(A)}(...) na={(B-1) if B>0 else "vararg"} nret={(C-1) if C>0 else "multi"} -> {R(A)}..',
      'CALLFIX':f'{R(A+3)}.. = {R(A)}({R(A+1)}, {R(A+2)})',
    }
    return g.get(t, f'-- {t} {A},{B},{C}')

# proto tree
for i,p in enumerate(protos): p['id']=i
stack=[]
for p in protos:
    d=int(p['meta']['d'])
    while stack and int(stack[-1]['meta']['d'])>=d: stack.pop()
    p['parent']=stack[-1]['id'] if stack else None
    stack.append(p); p['children']=[]
for p in protos:
    if p['parent'] is not None: protos[p['parent']]['children'].append(p['id'])

def emit_proto(p, L):
    meta=p['meta']
    K=[const_repr(c) for c in sorted(p['consts'],key=lambda x:x[0])]
    ibi={ins['idx']:ins for ins in p['instr']}
    out=[f"-- proto p{p['id']} (parent {p['parent']}, depth {meta['d']}) np={meta['np']} vararg={meta['iv']} entry L{meta['ep']}"]
    ep=int(meta['ep'])
    # visit order: BFS over enx edges from entry
    order=[]; seen=set()
    frontier=[ep]
    while frontier:
        nxt=[]
        for pc in frontier:
            # follow enx chain linearly
            cur=pc
            while cur in ibi and cur not in seen:
                seen.add(cur); order.append(cur)
                # stop linear follow at RETURN; continue at branch targets via frontier
                ins=ibi[cur]
                ent=OPS[L].get(str(ins['dop']))
                cls=ent['cls'][0] if ent else '?'
                if cls=='RETURN':
                    break
                cur=ins['enx']
        # collect branch targets from visited instrs
        frontier=[]
        for i in order:
            if i in nxt: continue
        # simpler: add enx targets of branch instrs
        for i in list(seen):
            ins=ibi[i]
            ent=OPS[L].get(str(ins['dop']))
            if not ent: continue
            a,b,c=apply_tr(ent['tr'],ins['da'],ins['db'],ins['dc'],VN[L])
            enx=ins['enx']; enx2=ibi.get(enx,{}).get('enx',enx)
            for tgt in (enx,enx2,b):
                if tgt in ibi and tgt not in seen and tgt!=i:
                    frontier.append(tgt)
        frontier=[t for t in dict.fromkeys(frontier) if t not in seen]
    # any unvisited -> dead code, append at end
    dead=[i for i in sorted(ibi) if i not in seen]
    order += dead
    pos={idx:i for i,idx in enumerate(order)}
    for oi,idx in enumerate(order):
        ins=ibi[idx]
        ent=OPS[L].get(str(ins['dop']))
        if not ent:
            out.append(f'L{idx}: -- undecoded'); continue
        cls=ent['cls']
        a,b,c=apply_tr(ent['tr'],ins['da'],ins['db'],ins['dc'],VN[L])
        enx=ins['enx']; enx2=ibi.get(enx,{}).get('enx',enx)
        line=render(L,cls,a,b,c,K,enx,enx2,idx)
        if line=='': line='-- integrity-check (self-verifying instr)'
        out.append(f'L{idx}: {line}')
    return out

out1=[];out2=[]
for p in protos:
    L=p['layer']
    if L=='L1': out1+=emit_proto(p,'L1')+['']
    elif L=='L2': out2+=emit_proto(p,'L2')+['']
open('src_L1.lua','w').write('\n'.join(out1))
open('src_L2.lua','w').write('\n'.join(out2))
print('written',len(out1),len(out2))
