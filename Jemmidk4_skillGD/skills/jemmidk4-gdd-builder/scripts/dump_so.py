import UnityPy, os, pickle
import sys
DATA=sys.argv[1]; OUT=sys.argv[2] if len(sys.argv)>2 else '.'
env=UnityPy.load(DATA)
os.makedirs(OUT+'/raw',exist_ok=True)
idx=[]
want=lambda c: not c.startswith(('UnityEngine','TMPro','SRF','SRDebugger','Spine','Coffee','Lean','DG.Tweening.DOTweenAnimation'))
for o in env.objects:
    if o.type.name!='MonoBehaviour': continue
    try:
        d=o.read(check_read=False)
        if d.m_GameObject.path_id!=0: continue
        s=d.m_Script.read(); cls=(s.m_Namespace+'.' if s.m_Namespace else '')+s.m_ClassName
    except Exception: continue
    raw=o.get_raw_data()
    fn=OUT+'/raw/'+f'{cls.split(".")[-1]}__{d.m_Name}__{o.assets_file.name[:12]}_{o.path_id}.bin'.replace('/','_')
    open(fn,'wb').write(raw); idx.append((cls,d.m_Name,o.assets_file.name,o.path_id,fn))
pickle.dump(idx,open(OUT+'/raw_idx.pkl','wb'))
print(len(idx))
