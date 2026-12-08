import struct,re,json
import sys
META=sys.argv[1]; OUT=sys.argv[2] if len(sys.argv)>2 else '.'
d=open(META,'rb').read()
H=struct.unpack_from('<'+'I'*120,d,8); sec=[(H[i],H[i+1],H[i+2]) for i in range(0,117,3)]
SO=sec[2][0]
def s(i): e=d.index(b'\0',SO+i); return d[SO+i:e].decode('utf8','replace')
T=sec[19][0]; F=sec[11][0]; M=sec[5][0]; P=sec[4][0]
AD=sec[24][0]; AR=sec[25][0]
# field default values: (fieldIndex u32, typeIndex u32?, dataIndex u32)  10 bytes -> fieldIndex u32, typeIndex u16, dataIndex u32
fdv={}
for k in range(sec[7][2]):
    fi,ti,di=struct.unpack_from('<IHI',d,sec[7][0]+k*10); fdv[fi]=(ti,di)
FD=sec[8][0]
out=[]
imgs=[]
for k in range(169):
    r=struct.unpack_from('<9I',d,sec[20][0]+k*36)
    imgs.append((s(r[0]), r[2]&0xffff, r[2]>>16, r[7], r[8]))
def strs(blob):
    res=[];i=0
    while i<len(blob):
        n=blob[i]
        if 1<=n<0x80 and i+1+n<=len(blob):
            t=blob[i+1:i+1+n]
            if all(32<=c<127 for c in t) and n>=1: res.append(t.decode()); i+=1+n; continue
        i+=1
    return res
for name,ts,tc,cas,cac in imgs:
    if name not in ('Assembly-CSharp.dll','Assembly-CSharp-firstpass.dll') and 'Loop' not in name: continue
    ranges=[struct.unpack_from('<II',d,AR+(cas+j)*8) for j in range(cac)]
    ranges.append((0, struct.unpack_from('<II',d,AR+(cas+cac)*8)[1] if cas+cac<sec[25][2] else sec[24][1]))
    attr={}
    for j in range(cac):
        tok,st=ranges[j]; en=ranges[j+1][1]
        attr[tok]=strs(d[AD+st:AD+en])
    for t in range(ts,ts+tc):
        r=d[T+t*76:T+t*76+76]; u=struct.unpack('<2I34H',r)
        nm=s(u[0]); ns=s(u[1]); fs=u[8]|u[9]<<16; ms=u[10]|u[11]<<16; fc=u[26]; mc=u[24]; tok=u[34]|u[35]<<16
        flds=[]
        for f in range(fs,fs+fc):
            fn,fti,ftok=struct.unpack_from('<IHI',d,F+f*10)
            a=attr.get(ftok,[])
            dv=None
            if f in fdv:
                di=fdv[f][1]; dv=d[FD+di:FD+di+8].hex()
            flds.append((s(fn),fti,a,dv))
        meths=[]
        for m in range(ms,ms+mc):
            try: meths.append(s(struct.unpack_from('<I',d,M+m*30)[0]))
            except: pass
        out.append(dict(asm=name,ns=ns,name=nm,fields=flds,methods=meths,attrs=attr.get(tok,[])))
json.dump(out,open(OUT+'/types.json','w'))
with open(OUT+'/dump.txt','w') as fo:
    for t in out:
        fo.write(f"\n// {t['asm']} {t['attrs'][:4]}\nclass {t['ns']}.{t['name']}\n")
        for f in t['fields']: fo.write(f"   {f[0]}  t{f[1]} {f[2] if f[2] else ''} {('='+f[3]) if f[3] else ''}\n")
        fo.write('   M: '+', '.join(t['methods'][:80])+'\n')
print(len(out))
