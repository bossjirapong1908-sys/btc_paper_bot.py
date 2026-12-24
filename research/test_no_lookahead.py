"""ตัดข้อมูลอนาคตทิ้งแล้วสัญญาณต้องเหมือนเดิม"""
import sys,json,numpy as np,pandas as pd
from strategies import *
m=pd.read_pickle(sys.argv[1]).iloc[-120000:]; res=json.load(open('results.json'))['bots']
for n,(h,f,_) in GRID.items():
    d=bars(m,h); full=f(d,*res[str(n)]['params']); bad=0; hits=0
    ev=np.flatnonzero(full['sig'][3000:])+3000; rng=np.random.default_rng(n)
    for i in np.r_[rng.choice(ev,25),rng.integers(3000,len(d),25)]:
        p=f(d.iloc[:i+1],*res[str(n)]['params'])
        bad+=any(not np.isclose(p[k][-1],full[k][i],equal_nan=True) for k in ('sig','dist','xl','xs')); hits+=full['sig'][i]!=0
    print('บอท',n,'จุดที่ตรวจ 50 มีสัญญาณ',hits,'ไม่ตรง',bad); assert not bad
