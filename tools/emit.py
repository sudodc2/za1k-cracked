import json, re, pickle

OPS=json.load(open('ops_split.json'))
protos=pickle.load(open('protos.pkl','rb'))

def unesc(s):
    def rep(mm):
        return chr(int(mm.group(1),16))
    return re.sub(r'\\x([0-9a-fA-F]{2})', rep, s)

def lua_num(expr, names):
    # translate small lua arithmetic expr to python and eval
    e=expr.strip()
    e=re.sub(r'::\s*\w+','',e)
    e=re.sub(r'0[Xx][0-9A-Fa-f_]+',lambda m:str(int(m.group(0).replace('_',''),16)),e)
    e=re.sub(r'0[Bb][01_]+',lambda m:str(int(m.group(0).replace('_',''),2)),e)
    for _ in range(3): e=re.sub(r'(\d)_(\d)',r'\1\2',e)
    def bx(a,b): return (a^b)&0xFFFFFFFF
    def ba(a,b): return a&b
    for nm,val in names.items():
        e=re.sub(rf'\b{re.escape(nm)}\b',str(val),e)
    try:
        return eval(e,{'bx':bx,'ba':ba,'math':None})
    except Exception:
        return None

def apply_tr(tr, a, b, c, names):
    # names: {'w96':a,'txj':b,'__8':c} mutated
    ns=dict(names)
    va,vb,vc=list(names.keys())
    for line in tr:
        line=line.strip()
        m=re.match(r'^(\w+),\s*(\w+)\s*=\s*(\w+),\s*(\w+)$',line)
        if m and all(x in ns for x in m.groups()):
            l1,l2,r1,r2=m.groups()
            ns[l1],ns[l2]=ns[r1],ns[r2]
            continue
        m=re.match(r'^(\w+)\s*=\s*(.+)$',line)
        if m:
            var,rhs=m.groups()
            v=lua_num(rhs,{k:ns[k] for k in ns})
            if v is not None: ns[var]=v
    return ns[va],ns[vb],ns[vc]

LNAME={'L1':dict(A='w96',B='txj',C='__8'),'L2':dict(A='y4o',B='npm',C='_0x')}

# opcode classification table per layer: build by regex on sem
def classify(L, op, sem):
    s=' ; '.join(sem)
    REG='a8b' if L=='L1' else 'zbe'
    K='q4i(m8s' if L=='L1' else 'ijk(zys'
    ENV='wpc' if L=='L1' else 'fw3'
    def R(x): return f'{REG}[{x}]'
    KX=re.escape(K)
    if not sem:
        return ('NOP',)
    A,B,C='A','B','C'
    # traps
    if re.search(r'if \w+ == [\wX]+ then', s) and 'return' in s and '(...)' in s:
        return ('TRAP',)
    if re.match(rf'{REG}\[\w+\] = \{{\}}', sem[0]) or '= {}' in sem[0]:
        return ('NEWTABLE',)
    if re.search(r'local _ui = _idx', s):
        return ('OPMUTATE',)
    if re.match(rf'{REG}\[\w+\] = {REG}\[\w+\]$', sem[0]):
        return ('MOVE',)
    if len(sem)==2 and re.match(rf'{REG}\[\w+\] = {REG}\[\w+\]$',sem[0]) and '+ 1' in sem[1]:
        return ('MOVE2',)
    if re.match(rf'{REG}\[\w+\] = {KX}\[\w+\]\)$', sem[0]):
        return ('LOADK',)
    if len(sem)==2 and '+ 1' in sem[1] and K in sem[0]:
        return ('LOADK2',)
    if re.match(rf'{REG}\[\w+\] = {ENV}\[{KX}\[\w+\]\)\]$', sem[0]):
        return ('GETGLOBAL',)
    if re.match(rf'{ENV}\[{KX}\[\w+\]\)\] = {REG}\[\w+\]$', sem[0]):
        return ('SETGLOBAL',)
    if re.match(rf'{REG}\[\w+\] = {REG}\[\w+\]\[{KX}\[\w+\]\)\]$', sem[0]):
        return ('GETFIELD',)
    if re.match(rf'{REG}\[\w+\] = {REG}\[\w+\]\[{REG}\[\w+\]\]$', sem[0]):
        return ('GETTABLE',)
    if re.match(rf'{REG}\[\w+\]\[{KX}\[\w+\]\)\] = {REG}\[\w+\]$', sem[0]):
        return ('SETFIELD',)
    if re.match(rf'{REG}\[\w+\]\[{REG}\[\w+\]\] = {REG}\[\w+\]$', sem[0]):
        return ('SETTABLE',)
    if 'zbe[y4o + 1] = zbe[npm]' in s or 'a8b[w96 + 1] = a8b[txj]' in s and K in s:
        return ('SELF',)
    if re.match(rf'{REG}\[\w+ \+ 1\] = {REG}\[\w+\]$', sem[0]) and len(sem)>1 and K in sem[1]:
        return ('SELF',)
    # arith
    for opnum,txt in [('+','ADD'),('-','SUB'),('*','MUL'),('/','DIV'),('%','MOD'),('^','POW')]:
        if txt=='DIV' and 'math.floor' in sem[0]:
            if re.search(rf'= math\.floor\({REG}\[\w+\] / {REG}\[\w+\]\)',sem[0]): return ('IDIVRR',)
            if re.search(rf'= math\.floor\({REG}\[\w+\] / {KX}',sem[0]): return ('IDIVRK',)
        if opnum=='+': continue
    m=re.match(rf'{REG}\[\w+\] = {REG}\[\w+\] (.) {REG}\[\w+\]$', sem[0])
    if m: return ('ARITH_RR', m.group(1))
    m=re.match(rf'{REG}\[\w+\] = {REG}\[\w+\] (.) {KX}\[\w+\]\)$', sem[0])
    if m: return ('ARITH_RK', m.group(1))
    m=re.match(rf'{REG}\[\w+\] = {KX}\[\w+\]\) (.) {REG}\[\w+\]$', sem[0])
    if m: return ('ARITH_KR', m.group(1))
    if 'math.floor' in sem[0] and K in sem[0]: return ('IDIVRK',)
    if 'math.floor' in sem[0]: return ('IDIVRR',)
    if re.match(rf'{REG}\[\w+\] = -{REG}\[\w+\]$',sem[0]): return ('UNM',)
    if re.match(rf'{REG}\[\w+\] = not {REG}\[\w+\]$',sem[0]): return ('NOT',)
    if re.match(rf'{REG}\[\w+\] = #{REG}\[\w+\]$',sem[0]): return ('LEN',)
    if re.match(r'local s = ',sem[0]): return ('CONCAT',)
    if re.match(rf'{REG}\[\w+\] = {REG}\[\w+\] \.\. {KX}',sem[0]): return ('CONCAT_RK',)
    if re.match(rf'{REG}\[\w+\] = {KX}\[\w+\]\) \.\. {REG}\[\w+\]$',sem[0]): return ('CONCAT_KR',)
    # comparisons
    m=re.match(rf'if \({REG}\[\w+\] (==|~=|<=|>=|<|>) {REG}\[\w+\]\) ~= \(\w+ ~= 0\)$',sem[0].replace(' then',''))
    if m: return ('CMP_RR', m.group(1))
    m=re.match(rf'if \({REG}\[\w+\] (==|~=|<=|>=|<|>) {KX}\[\w+\]\)\) ~= \(\w+ ~= 0\)$',sem[0].replace(' then',''))
    if m: return ('CMP_RK', m.group(1))
    if re.match(rf'if not {REG}\[\w+\]$',sem[0].replace(' then','')): return ('TESTN',)
    if re.match(rf'if {REG}\[\w+\]$',sem[0].replace(' then','')): return ('TESTT',)
    if 'not' in sem[0] and REG in sem[0] and 'else' not in s and len(sem)<=3:
        if re.search(rf'{REG}\[\w+\] = {REG}\[\w+\]$',sem[-1]): return ('TESTSET',)
        return ('TESTC',)
    if re.match(rf'{REG}\[\w+\] = \(\w+ ~= 0\)$',sem[0]): return ('LOADBOOL',)
    if re.match(r'^(r5i|pao) = \w+$',sem[0].replace(' then','')) and 'eww' not in sem[0] and 'bjo' not in sem[0]:
        return ('JMP',)
    if re.match(r'^(r5i|pao) = (eww|bjo)\[',sem[0].replace(' then','')):
        return ('SKIP',)
    if re.match(r'if \w+ > 0$',sem[0].replace(' then','')) or re.match(r'(pao = npm|r5i = txj)$',(sem[-1] if sem else '').replace(' then','')): return ('JMP',)
    if re.match(r'local na = ',sem[0]): return ('CALL',)
    if re.match(r'local res = \w+\(',sem[0]): return ('CALLFIX',)
    if re.match(r'local nr = ',sem[0]): return ('RETURN',)
    if re.match(r'local cp = ',sem[0]): return ('CLOSURE',)
    if re.match(r'local u = \w+\[\w+\]$',sem[0]):
        if '=' in sem[1] and sem[1].startswith('u.t'): return ('SETUPVAL',)
        return ('GETUPVAL',)
    if re.match(r'\w+\(\w+\)$',sem[0]): return ('CLOSEUPV',)
    if re.match(r'local sp = tonumber',sem[0]): return ('FORLOOP',)
    if re.match(rf'{REG}\[\w+\] = tonumber',sem[0]): return ('FORPREP',)
    if re.match(r'local n = ',sem[0]): return ('SETLIST',)
    if re.match(r'local cnt = ',sem[0]): return ('VARARG',)
    if re.match(r'for _i = \w+, \w+ do$',sem[0].replace(' then','')): return ('REGCLEAR',)
    if 'vxa(' in sem[0] or 'yiv(' in sem[0]: return ('CLOSEUPV',)
    return ('UNKNOWN', s[:90])

for L in ('L1','L2'):
    counts={}
    for op in OPS[L]:
        c=classify(L,int(op),OPS[L][op]['sem'])
        counts[c[0]]=counts.get(c[0],0)+1
        OPS[L][op]['cls']=c
    unk=[(op,OPS[L][op]['cls']) for op in OPS[L] if OPS[L][op]['cls'][0]=='UNKNOWN']
    print(L,counts)
    for op,c in unk[:10]: print('  UNK op',op,c[1] if len(c)>1 else '')
json.dump(OPS,open('ops_classed.json','w'),indent=1)
