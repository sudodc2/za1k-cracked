import re, json, sys
M32 = 0xFFFFFFFF

def eih(a,b):
    x = ((a ^ b ^ 55) << 6) & M32
    return ((x >> 6) ^ 0x37)  # for byte inputs: a^b (0x37==55 cancels); large: masked
def xph(a,b):
    x = ((a ^ b ^ 160) << 1) & M32
    return ((x >> 1) ^ 0xA0)

def gen_perm(seeds, mixer):
    sb = list(range(256))
    st = (seeds[0] + seeds[1]*65536) % (2**32)
    for i in range(256,1,-1):
        st = (st*1664525 + 1013904223) % (2**32)
        j = (st % i) + 1
        sb[i-1], sb[j-1] = sb[j-1], sb[i-1]
    perm = [0]*256
    for i in range(1, 257):
        perm[sb[i-1]] = i - 1
    return perm

kg4 = [eih(v,(88+i*29)%65536) for i,v in enumerate([34192,146,115,32,230],1)]
zcs = [xph(v,(103+i*29)%65536) for i,v in enumerate([23195,161,0,71,195],1)]
fvx = gen_perm(kg4, eih)
e57 = gen_perm(zcs, xph)

def kb_L1(ft, ps1, ps2, idx):
    if ft==0: return (ps1*31337 + ps2*131 + idx*8191) % (1<<24)
    if ft==1: return (ps1*16645 + ps2*251 + idx*4099 + 1013904) % (1<<24)
    if ft==2: return (ps1*45679 + ps2*173 + idx*0x3001 + 524287) % (1<<24)
    if ft==3: return (eih(ps1*257, ps2*131)*0xC1 + idx*6151) % (1<<24)
    if ft==4: return (ps1*19937 + ((idx*idx)%4096)*257 + ps2*0x61 + idx*3571) % (1<<24)
    if ft==5:
        xh = (ps1*2654435 + ps2*8191 + idx*4099) & 0x1FFFFFFF
        xh = (xh ^ ((xh<<13)&M32)) & 0x1FFFFFFF
        xh = xh ^ (xh>>13)
        xh = (xh ^ ((xh<<14)&M32)) & 0x1FFFFFFF
        return xh % (1<<24)
    if ft==6:
        v1 = (ps1*4099 + idx*131) ^ (ps2*65537)
        v2 = ((v1 & 0xffffff) << ((idx%11)+1)) & M32
        return (v2 ^ (idx*15367 + ps1*97)) % (1<<24)
    if ft==7:
        ci = (idx*idx*idx) % 65536
        return (ci*193 + ps1*0xC005 + ps2*0x3001 + idx*0x1EEF) % (1<<24)
    if ft==8:
        x1 = (ps1*15367) ^ (idx*31337)
        x2 = (ps2*16645) ^ (idx*4099)
        return ((x1+x2) - 2*(x1&x2) + idx*257) % (1<<24)
    r1 = (ps1*65599 + idx*0x4105) % (1<<24)
    r2 = (ps2*31337 + idx*15367) % (1<<24)
    return (r1 ^ (r2>>8)) % (1<<24)

def kb_L2(ft, ps1, ps2, idx):
    if ft==0: return (ps1*31337 + ps2*131 + idx*8191) % (1<<24)
    if ft==1: return (ps1*16645 + ps2*251 + idx*4099 + 0xF7890) % (1<<24)
    if ft==2: return (ps1*45679 + ps2*173 + idx*12289 + 524287) % (1<<24)
    if ft==3: return (xph(ps1*257, ps2*131)*193 + idx*6151) % (1<<24)
    if ft==4: return (ps1*19937 + ((idx*idx)%4096)*0x101 + ps2*97 + idx*3571) % (1<<24)
    if ft==5:
        xh = (ps1*2654435 + ps2*8191 + idx*4099) & 0x1FFFFFFF
        xh = (xh ^ ((xh<<13)&M32)) & 0x1FFFFFFF
        xh = xh ^ (xh>>13)
        xh = (xh ^ ((xh<<14)&M32)) & 0x1FFFFFFF
        return xh % (1<<24)
    if ft==6:
        v1 = (ps1*4099 + idx*131) ^ (ps2*65537)
        v2 = ((v1 & 0xffffff) << ((idx%11)+1)) & M32
        return (v2 ^ (idx*15367 + ps1*0x61)) % (1<<24)
    if ft==7:
        ci = (idx*idx*idx) % 65536
        return (ci*0b11000001 + ps1*49157 + ps2*12289 + idx*7919) % (1<<24)
    if ft==8:
        x1 = (ps1*15367) ^ (idx*31337)
        x2 = (ps2*16645) ^ (idx*4099)
        return ((x1+x2) - 2*(x1&x2) + idx*0x101) % (1<<24)
    r1 = (ps1*65599 + idx*16645) % (1<<24)
    r2 = (ps2*31337 + idx*0x3C07) % (1<<24)
    return (r1 ^ (r2>>8)) % (1<<24)

# ---- parse dump ----
protos = []   # print order
cur = None
for line in open('proto_full.txt', encoding='utf8', errors='replace'):
    line = line.rstrip('\n')
    if not line.startswith('@@'): continue
    p = line.split('|')
    t = p[0]
    if t.startswith('@@PROTO_P'):
        layer = 'L1' if t=='@@PROTO_P1' else 'L2' if t in ('@@PROTO_P5',) else 'DEAD'
        # P1 = layer1 deserializer (lvx); P5 = oj9 (layer2 main). others dead replicas
        cur = {'layer':layer, 'tag':t, 'instr':[], 'consts':[], 'upvals':[], 'meta':{}}
        for kv in p[1:]:
            if '=' in kv:
                k,v = kv.split('=',1)
                cur['meta'][k]=v
        protos.append(cur)
    elif re.match(r'@@IN_P\d', t):
        parts = p[2].split(',')
        cur['instr'].append({'idx':int(p[1]),'op':int(parts[0]),'a':int(parts[1]),'b':int(parts[2]),'c':int(parts[3]),'enx':int(parts[4])})
    elif re.match(r'@@K_P\d', t):
        idx = int(p[1]); typ = p[2]; val = p[3] if len(p)>3 else ''
        if typ=='str':
            val = val.replace('\\x','\\x')
        cur['consts'].append((idx,typ,val))

from collections import Counter
print('tags:', Counter(p['tag'] for p in protos))
print('l1 protos:', sum(1 for p in protos if p['layer']=='L1'), 'l2:', sum(1 for p in protos if p['layer']=='L2'))
# save parsed
import pickle
pickle.dump(protos, open('protos.pkl','wb'))

# ---- decode all instructions ----
def decode_proto(p):
    l2 = p['layer']=='L2'
    s1 = int(p['meta']['s1']); s2 = int(p['meta']['s2'])
    ft = (s1 + s2*17) % 10
    perm = e57 if l2 else fvx
    kbf = kb_L2 if l2 else kb_L1
    mix = xph if l2 else eih
    bad = 0
    for ins in p['instr']:
        idx = ins['idx']
        kb = kbf(ft, s1, s2, idx)
        m1 = (kb//65536)%256; m2 = (kb//256)%256
        m3 = (kb + s1*13 + idx*7 + ft*41) % 256
        eo = perm[mix(ins['op'], m1) & 0xFF]
        ins['dop'] = eo
        ins['da'] = ins['a'] - m2
        ins['db'] = ins['b'] - mix(m1, m3)
        ins['dc'] = ins['c'] - (m1+m2+m3)%256
    return

OPMAP = json.load(open('opmap.json'))
valid = {'L1': set(int(k) for k in OPMAP['L1']), 'L2': set(int(k) for k in OPMAP['L2'])}
for p in protos:
    if p['layer'] not in ('L1','L2'): continue
    decode_proto(p)
    bad = sum(1 for ins in p['instr'] if ins['dop'] not in valid[p['layer']])
    if bad:
        print(p['tag'], 'd=%s s1=%s s2=%s'%(p['meta'].get('d'),p['meta']['s1'],p['meta']['s2']), 'BAD ops:', bad, '/', len(p['instr']))
print('done decode')
pickle.dump(protos, open('protos.pkl','wb'))
