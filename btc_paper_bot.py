import requests, pandas as pd, numpy as np
BKK='Asia/Bangkok'
T=lambda s: pd.Timestamp(s,tz=BKK)
START,END=T('2026-12-23 21:30'),T('2026-12-24 14:00')
def load():
    r=requests.get('https://data-api.binance.vision/api/v3/klines',params=dict(
        symbol='BTCUSDT',interval='15m',limit=1000,endTime=int(END.timestamp()*1000)-1),timeout=20)
    r.raise_for_status()
    d=pd.DataFrame(r.json()).iloc[:,:7].astype(float)
    d.columns=['t','o','h','l','c','v','ct']
    d=d[d.ct<pd.Timestamp.now(tz='UTC').timestamp()*1000]
    d.index=pd.to_datetime(d.t,unit='ms',utc=True).dt.tz_convert(BKK)
    return d

def prep(d):
    w=lambda s: s.ewm(alpha=1/14,adjust=False).mean()
    x=d.c.diff(); d['rsi']=100-100/(1+w(x.clip(lower=0))/w(-x.clip(upper=0)))
    tr=pd.concat([d.h-d.l,(d.h-d.c.shift()).abs(),(d.l-d.c.shift()).abs()],axis=1).max(axis=1)
    up,dn=d.h.diff(),-d.l.diff()
    p=w(up.where((up>dn)&(up>0),0.0))/w(tr); m=w(dn.where((dn>up)&(dn>0),0.0))/w(tr)
    d['adx']=w(100*(p-m).abs()/(p+m))
    mid=d.c.rolling(20).mean(); sd=d.c.rolling(20).std(ddof=0)
    d['sq']=2*sd<1.5*tr.rolling(20).mean()
    d['bh']=d.h.shift().rolling(12).max(); d['bl']=d.l.shift().rolling(12).min()
    d['va']=d.v.shift().rolling(20).mean()
    day=d[(d.index>=T('2026-12-23 00:00'))&(d.index<START)]
    a=d[d.index>=day.h.idxmax()]
    d['vwap']=((a.h+a.l+a.c)/3*a.v).cumsum()/a.v.cumsum()
    return d

def signal(n,d,i,s):
    b,q=d.iloc[i],d.iloc[i-1]; now=d.index[i]
    if n==1:
        if s.get('L') and b.l<=47950: s.pop('L'); return 1,min(b.o,47950),47450,48600,49400,True
        if s.get('S') and b.h>=46150: s.pop('S'); return -1,max(b.o,46150),46650,45500,44600,True
        if b.c>47900: s['L']=1
        if b.c<46200: s['S']=1
    if n==2 and q.adx<=25:
        if b.l<=46250 and b.rsi<35 and b.c>45850: return 1,b.c,45850,46800,47300,False
        if b.h>=47600 and b.rsi>65 and b.c<48000: return -1,b.c,48000,47000,46600,False
    if n==3:
        if b.l<=44500: s['l']=i
        if b.h>47900: s['h']=i
        if i-s.get('l',-9)<4 and b.c>44650: s.pop('l'); return 1,b.c,44150,45300,46200,False
        if i-s.get('h',-9)<4 and b.c<47600: s.pop('h'); return -1,b.c,48250,46600,46250,False
    if n==4 and q.sq and b.v>1.5*b.va:
        side=1 if b.c>b.bh else -1 if b.c<b.bl else 0
        if side:
            sl=(b.bh+b.bl)/2; R=abs(b.c-sl); return side,b.c,sl,b.c+side*R,b.c+side*2*R,False
    if n==5:
        p=d.iloc[i-2]
        for side in (1,-1):
            cross=side*(p.c-p.vwap)<=0 and side*(q.c-q.vwap)>0
            hold=side*((b.l if side==1 else b.h)-b.vwap)>=0
            if cross and hold and side*(b.c-b.vwap)>0:
                e=b.c; return side,e,e*(1-side*.008),e*(1+side*.012),e*(1+side*.02),False
    if n==6 and T('2026-12-24 08:00')<=now<T('2026-12-24 12:00'):
        r=d[(d.index>=T('2026-12-24 07:00'))&(d.index<T('2026-12-24 08:00'))]
        hi,lo=r.h.max(),r.l.min()
        side=1 if b.c>hi else -1 if b.c<lo else 0
        if side:
            sl=lo if side==1 else hi; tp=b.c+side*1.5*abs(b.c-sl); return side,b.c,sl,tp,tp,False

def run(d,n):
    s,pos,trades,net={},None,0,0.0
    def pnl(px,frac): return pos['size']*frac*(pos['side']*(px-pos['e'])/pos['e']-0.001)
    for i in range(2,len(d)):
        b=d.iloc[i]; now=d.index[i]
        if now<START or now>=END: continue
        new=False
        if pos is None and trades<2:
            g=signal(n,d,i,s)
            if g:
                side,e,sl,t1,t2,intrabar=g
                pos=dict(side=side,e=e,sl=sl,t1=t1,t2=t2,left=1.0,size=5/(abs(e-sl)/e+0.001))
                trades+=1; new=True
                print(f'บอท{n} {now:%d %H:%M} เข้า {"Long" if side==1 else "Short"} {e:,.0f}')
                if not intrabar: continue
        if pos is None: continue
        k=pos['side']; bad,good=(b.l,b.h) if k==1 else (b.h,b.l)
        out=None
        if k*(bad-pos['sl'])<=0: out=pos['sl']
        elif not new:
            if pos['left']==1 and k*(good-pos['t1'])>=0:
                net+=pnl(pos['t1'],.5); pos['left']=.5; pos['sl']=pos['e']
                print(f'บอท{n} {now:%d %H:%M} ถึง TP1')
            if k*(good-pos['t2'])>=0: out=pos['t2']
        if out is None and now+pd.Timedelta('15min')>=END: out=b.c
        if out is not None:
            net+=pnl(out,pos['left']); print(f'บอท{n} {now:%d %H:%M} ออก {out:,.0f}'); pos=None
    state='ถือไม้อยู่' if pos else ''
    return dict(บอท=n,ไม้=trades,กำไรปิดแล้ว=round(net,2),สถานะ=state)

def main(d):
    d=prep(d)
    print('ข้อมูลล่าสุด',f'{d.index[-1]:%d %H:%M}','ราคา',f'{d.c.iloc[-1]:,.0f}')
    print(pd.DataFrame([run(d,n) for n in range(1,7)]).to_string(index=False))

main(load())
