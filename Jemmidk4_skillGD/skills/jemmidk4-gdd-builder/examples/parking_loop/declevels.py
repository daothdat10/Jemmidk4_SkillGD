import glob,struct,base64,brotli,json,collections,os
def parse(f):
    d=open(f,'rb').read()
    p=28; n=struct.unpack_from('<i',d,p)[0]; p+=4; name=d[p:p+n].decode(); p+=(n+3)//4*4
    n=struct.unpack_from('<i',d,p)[0]; p+=4; s=d[p:p+n]; p+=(n+3)//4*4
    rest=struct.unpack_from('<'+'i'*((len(d)-p)//4),d,p)
    return name,s,rest
meta={}
for f in glob.glob('raw/LevelAsset__*'):
    name,s,rest=parse(f)
    j=json.loads(brotli.decompress(base64.b64decode(s)))
    json.dump(j,open(f'levels/{name}.json','w'))
    meta[name]=dict(rest=rest,pid=int(f.split('__')[-1][:-4]))
json.dump(meta,open('levels_meta.json','w'))
# key paths
paths=collections.defaultdict(collections.Counter)
def walk(o,p):
    if isinstance(o,dict):
        for k,v in o.items(): walk(v,p+'.'+k)
    elif isinstance(o,list):
        for v in o: walk(v,p+'[]')
    else: paths[p][json.dumps(o)]+=1
for f in glob.glob('levels/*.json'): walk(json.load(open(f)),'')
for p,c in sorted(paths.items()): print(p, len(c), c.most_common(12))
