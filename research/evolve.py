"""คัดวิธีเทรด: เลือกค่าจาก 2018-2022 + 2023-2024 แล้วสอบครั้งเดียวกับ 2025-ปัจจุบัน"""
import sys,json,numpy as np,pandas as pd
from multiprocessing import Pool
from strategies import *
CUT=[pd.Timestamp(x,tz='UTC') for x in ('2018-01-01','2023-01-01','2025-01-01','2100-01-01')]
RISK=.02
def stat(R):
    R=np.array(R)
    if len(R)<2: return dict(n=len(R),avg=0,t=0,ret=0,dd=0,win=0)
    q=np.cumprod(1+RISK*R); pk=np.maximum.accumulate(np.r_[1,q])[1:]
    return dict(n=len(R),avg=R.mean(),t=R.mean()/R.std(ddof=1)*len(R)**.5,ret=(q[-1]-1)*100,dd=(1-q/pk).max()*100,win=(R>0).mean()*100)
def job(a):
    n,par,fee=a; hrs,f,_=GRID[n]; d=D[hrs]; T,_=simulate(d,f(d,*par),hrs,fee)
    return n,par,[stat([t[5] for t in T if CUT[k]<=d.index[t[0]]<CUT[k+1]]) for k in range(3)]
if __name__=='__main__':
    m=pd.read_pickle(sys.argv[1]); D={h:bars(m,h) for h in (1,4)}
    with Pool(4) as p:
        R=p.map(job,[(n,q,FEE) for n in GRID for q in GRID[n][2]],chunksize=2); best={}
        fm=lambda s:f"n={s['n']:4d} R={s['avg']:+.3f} t={s['t']:+.2f} ret={s['ret']:+7.1f}% dd={s['dd']:4.1f}% win={s['win']:.0f}%"
        for n in GRID:
            g=[r for r in R if r[0]==n]; b=max(g,key=lambda r:min(r[2][0]['t'],r[2][1]['t'])); best[n]=b
            print(f"\nบอท{n} ค่า {b[1]}  กำไร(ฝึก/ตรวจ/สอบ) ใน {len(g)} ชุด:",[sum(r[2][k]['avg']>0 for r in g) for k in range(3)])
            for k,l in enumerate(('ฝึก 18-22','ตรวจ 23-24','สอบ 25-26')): print('  ',l,fm(b[2][k]))
        S=p.map(job,[(n,b[1],2*FEE) for n,b in best.items()])
        out={}
        for (n,b),z in zip(best.items(),S):
            hrs,f,_=GRID[n]; d=D[hrs]; T,_=simulate(d,f(d,*b[1]),hrs); g=[r for r in R if r[0]==n]
            te=[t for t in T if d.index[t[0]]>=CUT[2]]; r=np.array([t[5] for t in te]); eq=np.cumprod(1+RISK*r)
            big=np.cumprod(np.maximum(0,1+.25*r)); st=b[2]
            pos=[x['avg']>0 for x in st]; c2=z[2][2]['ret']; rob=np.mean([q[2][2]['avg']>0 for q in g])
            v='ตกรอบ' if not all(pos) else 'ผ่าน' if c2>0 and rob>=.5 else 'ทัณฑ์บน'
            out[n]=dict(params=b[1],verdict=v,stats=st,test_2x_cost=c2,grid_ok=rob,risk25_min=big.min(),risk25_end=big[-1],risk25_dd=(1-big/np.maximum.accumulate(np.r_[1,big])[1:]).max()*100,
                curve=[[0,1.0]]+[[(d.index[t[1]]-CUT[2]).days,round(float(q),4)] for t,q in zip(te,eq)])
            print(n,v,'ต้นทุน2เท่า',round(c2,1),'ชุดค่าที่กำไรช่วงสอบ',round(rob,2),'| เสี่ยง25%%: ปลายทาง x%.3f ถอยลึกสุด %.0f%%'%(big[-1],out[n]['risk25_dd']))
        c=D[4].c; hold=(c.iloc[-1]/c[c.index<CUT[2]].iloc[-1]-1)*100; print('ถือ BTC เฉยๆ ช่วงสอบ %.1f%%'%hold)
        json.dump(dict(until=str(D[1].index[-1]),days=(D[1].index[-1]-CUT[2]).days,hold=hold,bots=out),open('results.json','w'),ensure_ascii=False,default=float)
