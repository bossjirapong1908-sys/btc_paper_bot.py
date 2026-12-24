"""วิธีเทรดใหม่ของบอท 6 ตัว ดัดแปลงจากเทรดเดอร์รุ่นเก่า + เครื่องจำลองการเทรด
ทุกสัญญาณใช้เฉพาะแท่งที่ปิดแล้ว และเข้าที่ราคาปิดแท่งนั้น"""
import numpy as np, pandas as pd
FEE=0.001        # ค่าธรรมเนียมไปกลับ (เท่ากับบอทเดิม)
FUND=0.0001/8    # ค่าถือสัญญาต่อชั่วโมง คิดเป็นต้นทุนเสมอทั้งสองฝั่ง

def bars(m15,h):
    x=m15.tz_convert('UTC'); r=x.resample(f'{h}h')
    d=pd.DataFrame(dict(o=r.o.first(),h=r.h.max(),l=r.l.min(),c=r.c.last(),v=r.v.sum(),n=r.c.count()))
    if d.n.iloc[-1]<4*h: d=d.iloc[:-1]
    return d[d.n>0]
def atr(d,n=20):
    pc=d.c.shift(); tr=pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1)
    return tr.ewm(alpha=1/n,adjust=False).mean()
def rsi(c,n):
    x=c.diff(); w=lambda s:s.ewm(alpha=1/n,adjust=False).mean()
    return 100*w(x.clip(lower=0))/w(x.abs()).replace(0,np.nan)
def pack(d,up,dn,dist,xl=None,xs=None,tp=0,trail=0,hold=0):
    f=pd.Series(False,index=d.index); s=np.where(up,1,np.where(dn,-1,0))
    return dict(sig=s,dist=np.asarray(dist,float),xl=np.asarray(f if xl is None else xl),xs=np.asarray(f if xs is None else xs),tp=tp,trail=trail,hold=hold,atr=atr(d).values)

def s1(d,n,x,k,f):      # Dennis/Donchian: ทะลุกรอบ + ตามเทรนด์ยาว ออกเมื่อหลุดกรอบสั้น
    e=d.c.ewm(span=f,adjust=False).mean(); hi=d.h.shift().rolling(n).max(); lo=d.l.shift().rolling(n).min()
    return pack(d,(d.c>hi)&(d.c>e),(d.c<lo)&(d.c<e),k*atr(d),d.c<d.l.shift().rolling(x).min(),d.c>d.h.shift().rolling(x).max())
def s2(d,th,f,k,m):     # Connors RSI(2): ซื้อตอนย่อในเทรนด์ ออกเมื่อเด้งผ่านเส้นสั้น
    r=rsi(d.c,2); e=d.c.rolling(f).mean(); q=d.c.rolling(m).mean()
    return pack(d,(r<th)&(d.c>e),(r>100-th)&(d.c<e),k*atr(d),d.c>q,d.c<q)
def s3(d,n,age,tp,f):   # Raschke/Wyckoff: ราคาหลอกทะลุจุดต่ำ/สูงเก่าแล้วปิดกลับเข้ากรอบ
    lo=d.l.shift(age).rolling(n).min(); hi=d.h.shift(age).rolling(n).max(); a=atr(d)
    rl=d.l.shift().rolling(age-1).min(); rh=d.h.shift().rolling(age-1).max(); e=d.c.ewm(span=200,adjust=False).mean()
    up=(d.l<lo)&(rl>=lo)&(d.c>lo); dn=(d.h>hi)&(rh<=hi)&(d.c<hi)
    if f: up&=d.c>e; dn&=d.c<e
    return pack(d,up,dn,np.where(up,d.c-d.l,d.h-d.c)+.5*a,tp=tp,hold=60)
def s4(d,n,q,tr,f):     # Bollinger: บีบตัวแคบผิดปกติแล้วระเบิด ใช้ stop เลื่อนตาม
    m=d.c.rolling(n).mean(); sd=d.c.rolling(n).std(ddof=0); w=sd/m; sq=(w<=w.rolling(250).quantile(q)).rolling(5).max().shift()>0
    e=d.c.ewm(span=200,adjust=False).mean(); up=sq&(d.c>m+2*sd); dn=sq&(d.c<m-2*sd)
    if f: up&=d.c>e; dn&=d.c<e
    return pack(d,up,dn,2*atr(d),trail=tr)
def s5(d,n,b,k,mom):    # โมเมนตัมตามเวลา + VWAP เคลื่อนที่: ถือฝั่งที่แรงซื้อขายหนุน
    p=(d.h+d.l+d.c)/3; vw=(p*d.v).rolling(n).sum()/d.v.rolling(n).sum(); a=atr(d); r=d.c/d.c.shift(n*mom)-1
    L=(d.c>vw+b*a)&(r>0); X=(d.c<vw-b*a)&(r<0)
    return pack(d,L&~L.shift(fill_value=False),X&~X.shift(fill_value=False),k*a,d.c<vw,d.c>vw)
def s6(d,k,f,nr,st):    # Williams/Crabel: ทะลุราคาเปิดวัน ± k×ช่วงเมื่อวาน (วันใหม่ 07:00 ไทย) ปิดก่อนจบวัน
    day=d.index.floor('D'); g=d.groupby(day); D=pd.DataFrame(dict(o=g.o.first(),r=g.h.max()-g.l.min(),c=g.c.last()))
    pr=D.r.shift(); ma=D.c.rolling(f).mean().shift(); pc=D.c.shift(); ok=(pr<=D.r.shift().rolling(nr).median()) if nr else pr>0
    M=lambda s: pd.Series(s.reindex(day).values,index=d.index)
    o,r_,tr,okk=M(D.o),M(pr),M((pc>ma).astype(int)-(pc<ma).astype(int)),M(ok.astype(float))>0
    up=(d.c>o+k*r_)&(tr>0)&okk; dn=(d.c<o-k*r_)&(tr<0)&okk
    first=lambda s: s&~s.groupby(day).cummax().shift(fill_value=False).where(pd.Series(day,index=d.index)==pd.Series(day,index=d.index).shift(),False).astype(bool)
    last=pd.Series(d.index.hour==23,index=d.index)
    return pack(d,first(up)&~last,first(dn)&~last,st*r_,last,last)

GRID={1:(4,s1,[(n,x,k,f) for n in (20,55,120) for x in (10,20,55) if x<n for k in (2,3) for f in (200,600)]),
      2:(4,s2,[(t,f,k,m) for t in (5,10) for f in (200,600) for k in (3,5) for m in (5,10)]),
      3:(4,s3,[(n,a,t,f) for n in (20,55) for a in (4,8) for t in (2,4) for f in (0,1)]),
      4:(4,s4,[(n,q,t,f) for n in (20,40) for q in (.1,.25) for t in (3,5) for f in (0,1)]),
      5:(4,s5,[(n,b,k,m) for n in (42,126) for b in (0,1) for k in (2,4) for m in (1,3)]),
      6:(1,s6,[(k,f,nr,st) for k in (.4,.6,.8) for f in (20,50) for nr in (0,7) for st in (.5,1.)])}
NAMES={1:'เต่าตามเทรนด์',2:'ซื้อย่อในเทรนด์',3:'จับหลอกทะลุ',4:'บีบแล้วระเบิด',5:'โมเมนตัม VWAP',6:'ทะลุเปิดวัน'}

def simulate(d,p,hrs,fee=FEE,side_ok=(1,-1)):
    """คืนรายการไม้ (เวลาเข้า, เวลาออก, ฝั่ง, ราคาเข้า, ราคาออก, R, ระยะ stop %) และไม้ที่ยังเปิด; R = ผลหลังต้นทุนหารความเสี่ยง"""
    o,h,l,c=(d[k].values for k in 'ohlc'); sig,dist,xl,xs,A=p['sig'],p['dist'],p['xl'],p['xs'],p['atr']; tp,tr,hold=p['tp'],p['trail'],p['hold']
    T=[]; s=0
    for i in range(1,len(c)):
        if s:
            out=None
            if s*(o[i]-sl)<=0: out=o[i]
            elif s*((l[i] if s==1 else h[i])-sl)<=0: out=sl
            elif tp and s*((h[i] if s==1 else l[i])-tgt)>=0: out=tgt
            elif (xl[i] if s==1 else xs[i]) or (hold and i-i0>=hold): out=c[i]
            if out is not None:
                T.append((i0,i,s,e,out,(s*(out-e)/e-fee-FUND*hrs*(i-i0))/r,r)); s=0
            elif tr:
                best=max(best,h[i]) if s==1 else min(best,l[i]); n=best-s*tr*A[i]; sl=max(sl,n) if s==1 else min(sl,n)
        if not s and sig[i] in side_ok and dist[i]>0:
            s=int(sig[i]); e=c[i]; i0=i; r=dist[i]/e; sl=e-s*dist[i]; tgt=e+s*tp*dist[i]; best=e
    return T,(dict(side=s,e=e,sl=sl,i0=i0,r=r,tgt=tgt if tp else None) if s else None)
