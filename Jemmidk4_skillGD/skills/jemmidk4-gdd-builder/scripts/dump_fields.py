import sys,struct
def hx(d,p=28,out=print):
    while p<len(d)-3:
        L=struct.unpack_from('<i',d,p)[0]
        if 1<=L<200000 and p+4+L<=len(d):
            t=d[p+4:p+4+L]
            if sum(32<=c<127 or c in (9,10,13) for c in t)>=0.95*L and (L>=2 or 65<=t[0]<=122):
                out(f'{p:6d} STR {t.decode("utf8","replace")!r}'); p+=4+(L+3)//4*4; continue
        i=struct.unpack_from('<i',d,p)[0]; f=struct.unpack_from('<f',d,p)[0]
        out(f'{p:6d} i={i}' + (f' f={f:.5g}' if 1e-4<abs(f)<1e7 and abs(i)>65535 else '')); p+=4
for f in sys.argv[1:]:
    print('=====',f); hx(open(f,'rb').read())
