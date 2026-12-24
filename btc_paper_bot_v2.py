import math, os, requests, pandas as pd, numpy as np
CAPITAL,RISK,MAX_LEV=20.0,5.0,50  # ทุนต่อบอท, เสี่ยงต่อไม้ ($), เพดานตัวคูณ
BKK='Asia/Bangkok'
T=lambda s: pd.Timestamp(s,tz=BKK)
START,END=T('2026-12-23 21:30'),T('2026-12-28 00:00')  # จบสิ้นวันอาทิตย์ที่ 27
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

def morning(d,now):
    day=now.normalize()
    return d[(d.index>=day+pd.Timedelta('7h'))&(d.index<day+pd.Timedelta('8h'))]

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
    if n==6 and now>=T('2026-12-24 08:00') and 8<=now.hour<12:  # ทุกเช้า ใช้กรอบ 07:00-08:00 ของวันนั้น
        r=morning(d,now)
        hi,lo=r.h.max(),r.l.min()
        side=1 if b.c>hi else -1 if b.c<lo else 0
        if side:
            sl=lo if side==1 else hi; tp=b.c+side*1.5*abs(b.c-sl); return side,b.c,sl,tp,tp,False

def leverage(e,sl,equity):
    # ขนาดไม้มาจากระยะ SL (โดน SL = เสีย RISK รวมค่าธรรมเนียม) แล้วเลือกตัวคูณต่ำสุดที่ทุนพอวางมาร์จิ้น
    size=min(RISK/(abs(e-sl)/e+0.001),equity*MAX_LEV)
    return size,max(1,min(MAX_LEV,math.ceil(size/equity-1e-9)))

def run(d,n):
    s,pos,trades,net={},None,0,0.0
    log=[]
    def pnl(px,frac): return pos['size']*frac*(pos['side']*(px-pos['e'])/pos['e']-0.001)
    for i in range(2,len(d)):
        b=d.iloc[i]; now=d.index[i]
        if now<START or now>=END: continue
        new=False
        if pos is None and trades<2:
            g=signal(n,d,i,s)
            if g:
                side,e,sl,t1,t2,intrabar=g
                size,lev=leverage(e,sl,CAPITAL+net)
                pos=dict(side=side,e=e,sl=sl,t1=t1,t2=t2,left=1.0,size=size,lev=lev,i=i,
                         at=now if intrabar else now+pd.Timedelta('15min'))
                trades+=1; new=True
                print(f'บอท{n} {now:%d %H:%M} เข้า {"Long" if side==1 else "Short"} {e:,.0f} คูณ {lev}x (ไม้ ${size:,.0f})')
                log.append(f'{pos["at"]:%d/%m %H:%M} เข้า {"Long" if side==1 else "Short"} {e:,.0f} คูณ {lev}x')
                if not intrabar: continue
        if pos is None: continue
        k=pos['side']; bad,good=(b.l,b.h) if k==1 else (b.h,b.l)
        out=None
        if k*(bad-pos['sl'])<=0: out=pos['sl']
        elif not new:
            if pos['left']==1 and k*(good-pos['t1'])>=0:
                net+=pnl(pos['t1'],.5); pos['left']=.5; pos['sl']=pos['e']
                print(f'บอท{n} {now:%d %H:%M} ถึง TP1'); log.append(f'{now:%d/%m %H:%M} ถึง TP1 ปิดครึ่งไม้')
            if k*(good-pos['t2'])>=0: out=pos['t2']
        if out is None and now+pd.Timedelta('15min')>=END: out=b.c
        if out is not None:
            net+=pnl(out,pos['left']); print(f'บอท{n} {now:%d %H:%M} ออก {out:,.0f}'); log.append(f'{now:%d/%m %H:%M} ออก {out:,.0f}'); pos=None
    openp=pnl(d.c.iloc[-1],pos['left']) if pos else 0.0
    return dict(n=n,trades=trades,net=net,open=openp,equity=CAPITAL+net+openp,pos=pos,log=log)

NAMES={1:'เบรกแล้วรอย่อ',2:'เล่นในกรอบ',3:'กวาดแล้วกลับตัว',4:'บีบตัวแล้วระเบิด',5:'ตัดเส้น VWAP',6:'เบรกกรอบเช้า'}
def waiting(n,d):
    """ข้อความสิ่งที่รอ + เส้นราคาที่ใช้วาด"""
    if n==1: return 'รอแท่งปิดเหนือ 47,900 หรือใต้ 46,200',[('เหนือ',47900),('ใต้',46200)]
    if n==2: return 'รอแตะ 46,250 หรือ 47,600 พร้อม RSI สุดโต่ง',[('ขอบบน',47600),('ขอบล่าง',46250)]
    if n==3: return 'รอราคากวาด 47,900 หรือ 44,500 แล้วกลับ',[('กวาดบน',47900),('กวาดล่าง',44500)]
    if n==4:
        h,l=d.h.iloc[-12:].max(),d.l.iloc[-12:].min()
        return 'รอตลาดบีบตัว แล้วทะลุกรอบพร้อมวอลุ่ม',[('กรอบบน',h),('กรอบล่าง',l)]
    if n==5: return 'รอราคาตัดเส้น VWAP แล้วยืนได้',[('VWAP',d.vwap.iloc[-1])]
    end=d.index[-1]+pd.Timedelta('15min')
    if 8<=end.hour<12:
        r=morning(d,end); return 'รอแท่งปิดนอกกรอบเช้านี้ (ถึง 12:00)',[('กรอบบน',r.h.max()),('กรอบล่าง',r.l.min())]
    return 'หาจังหวะทุกวัน 08:00–12:00 จากกรอบ 07:00–08:00',[]

def chart(d,r):
    x=d[d.index>=START-pd.Timedelta('4h')]; W,H,R=440,190,118
    p=r['pos']
    lv=[('TP2',p['t2'],'g'),('TP1',p['t1'],'g'),('เข้า',p['e'],'e'),('SL',p['sl'],'b')] if p else [(a,b,'w') for a,b in waiting(r['n'],d)[1]]
    ys=list(x.c)+[v for _,v,_ in lv]; lo,hi=min(ys),max(ys); pad=(hi-lo)*.08 or 1; lo-=pad; hi+=pad
    X=lambda i:4+i*(W-R-8)/max(1,len(x)-1); Y=lambda v:H-20-(v-lo)/(hi-lo)*(H-28)
    o=f'<svg viewBox="0 0 {W} {H}">'; last=x.c.iloc[-1]
    tags=[(Y(v),f'{a} {v:,.0f}',c) for a,v,c in lv]
    for y,_,c in tags: o+=f'<line class="lv {c}" x1="4" x2="{W-R}" y1="{y:.1f}" y2="{y:.1f}"/>'
    tags.append((Y(last),f'ตอนนี้ {last:,.0f}','now')); tags.sort()
    t=[y for y,_,_ in tags]                       # กันป้ายชื่อทับกัน
    for i in range(1,len(t)): t[i]=max(t[i],t[i-1]+17)
    over=max(0,t[-1]-(H-22)); t[-1]-=over
    for i in range(len(t)-2,-1,-1): t[i]=min(t[i],t[i+1]-17)
    o+='<polyline class="px" points="'+' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(x.c))+'"/>'
    o+=f'<circle class="dot" cx="{X(len(x)-1):.1f}" cy="{Y(last):.1f}" r="4.5"/>'
    for (y,s_,c),ty in zip(tags,t): o+=f'<text class="{c}" x="{W-R+8}" y="{ty+4.5:.1f}">{s_}</text>'
    end=x.index[-1]+pd.Timedelta('15min')
    return o+f'<text class="ax" x="4" y="{H-3}">{x.index[0]+pd.Timedelta("15min"):%d/%m %H:%M}</text><text class="ax" text-anchor="end" x="{W-R-4}" y="{H-3}">{end:%d/%m %H:%M}</text></svg>'

def money(v): return ('+' if v>=.005 else '−' if v<=-.005 else '')+f'${abs(v):,.2f}'
def cls(v): return 'up' if v>=.005 else 'down' if v<=-.005 else ''
def report(d,rs,path):
    cards=''
    for r in rs:
        p,g=r['pos'],r['net']+r['open']
        if p:
            L=p['side']==1; st=f'<b class="chip on">{"▲ Long" if L else "▼ Short"} · คูณ {p["lev"]}x</b>'
            rows=[('ขนาดไม้',f'${p["size"]*p["left"]:,.0f}'),('วางมาร์จิ้น',f'${p["size"]*p["left"]/p["lev"]:,.2f}'),('เข้าเมื่อ',f'{p["at"]:%d/%m %H:%M} น.')]
            note=''.join(f'<div class="kv"><span>{a}</span><b>{b}</b></div>' for a,b in rows)
        else:
            done=r['trades']>=2 or d.index[-1]+pd.Timedelta('15min')>=END
            st=f'<b class="chip">{"จบแล้ว" if done else "รอสัญญาณ"}</b>'
            msg=' · '.join(r['log'][-3:]) if done and r['log'] else 'ไม่ได้เข้าไม้' if done else waiting(r['n'],d)[0]
            note=f'<p>{msg}</p>'
        cards+=f'<section><header><h2>บอท {r["n"]} <small>{NAMES[r["n"]]}</small></h2>{st}</header><div class="eq"><strong>${r["equity"]:,.2f}</strong><span class="{cls(g)}">{money(g)} ({g/CAPITAL*100:+.1f}%)</span></div>{chart(d,r)}<div class="note">{note}</div></section>'
    tot=sum(r['equity'] for r in rs); g=tot-CAPITAL*len(rs); end=d.index[-1]+pd.Timedelta('15min')
    best=[('ทุนรวมตอนนี้',f'${tot:,.2f}',''),('กำไร/ขาดทุนรวม',money(g),cls(g)),('ถือไม้อยู่',f'{sum(bool(r["pos"]) for r in rs)} จาก {len(rs)} บอท',''),('ราคา BTC',f'{d.c.iloc[-1]:,.0f}','')]
    tiles=''.join(f'<div><span>{a}</span><b class="{c}">{b}</b></div>' for a,b,c in best)
    css="""*{box-sizing:border-box;margin:0}body{font-family:'Noto Sans','Noto Sans Thai',Loma,Tahoma,sans-serif;background:#f4f4f4;color:#191919;padding:32px;width:1080px;font-size:17px}
h1{font-size:32px}h1+p{color:#52514e;margin:4px 0 22px}.tiles{display:grid;grid-template-columns:repeat(4,1fr);background:#ffffff;border-radius:14px;padding:18px 0;margin-bottom:18px}.tiles div{padding:0 22px}.tiles span{display:block;color:#52514e;font-size:16px}.tiles b{font-size:28px;white-space:nowrap}
main{display:grid;grid-template-columns:1fr 1fr;gap:18px}section{background:#ffffff;border-radius:14px;padding:20px 22px}header{display:flex;justify-content:space-between;align-items:center}h2{font-size:22px}h2 small{font-size:16px;font-weight:400;color:#52514e;margin-left:4px}
.chip{font-size:15px;padding:4px 12px;border-radius:99px;background:#ecebe7;color:#52514e;white-space:nowrap}.chip.on{background:#257de0;color:#fff}.eq{display:flex;align-items:baseline;gap:12px;margin:8px 0 6px}.eq strong{font-size:32px}.up{color:#006c10}.down{color:#b42323}
svg{width:100%;display:block}.px{fill:none;stroke:#257de0;stroke-width:2;stroke-linejoin:round}.dot{fill:#257de0;stroke:#ffffff;stroke-width:2}.lv{stroke-width:1.25;stroke:#898781}.lv.g{stroke:#0aac23}.lv.b{stroke:#dc3c3d}text{font-size:13.5px;fill:#52514e}text.now{fill:#191919;font-weight:700}text.ax{font-size:12.5px;fill:#6b6a65}
.note{display:flex;gap:26px;min-height:50px;align-items:center;margin-top:8px;border-top:1px solid #e1e0d9;padding-top:8px;color:#52514e}.kv span{display:block;font-size:14px}.kv b{color:#191919}footer{color:#52514e;font-size:15px;margin-top:18px;line-height:1.6}"""
    html=f'<!doctype html><html lang="th"><meta charset="utf-8"><title>รายงานบอท BTC</title><style>{css}</style><body><h1>รายงานบอท BTC ทั้ง {len(rs)} ตัว</h1><p>เทรดจำลอง · ทุนบอทละ ${CAPITAL:.0f} · ข้อมูลถึง {end:%d/%m/%Y %H:%M} น. · จบรอบ {END-pd.Timedelta("1min"):%d/%m %H:%M} น.</p><div class="tiles">{tiles}</div><main>{cards}</main><footer>กำไร/ขาดทุนรวมไม้ที่ยังไม่ปิด และหักค่าธรรมเนียม 0.1% ต่อรอบแล้ว · เสี่ยงไม่เกิน ${RISK:.0f} ต่อไม้ถ้าออกได้ตรงราคา SL<br>ตัวคูณคิดจากระยะ SL: SL ใกล้คูณมาก SL ไกลคูณน้อย เพดาน {MAX_LEV}x</footer></body></html>'
    open(path,'w',encoding='utf-8').write(html)

def main(d):
    d=prep(d); rs=[run(d,n) for n in range(1,7)]
    print('ข้อมูลล่าสุด',f'{d.index[-1]:%d %H:%M}','ราคา',f'{d.c.iloc[-1]:,.0f}')
    print(pd.DataFrame([dict(บอท=r['n'],ไม้=r['trades'],คูณ=f"{r['pos']['lev']}x" if r['pos'] else '-',ปิดแล้ว=round(r['net'],2),ยังไม่ปิด=round(r['open'],2),ทุน=round(r['equity'],2)) for r in rs]).to_string(index=False))
    report(d,rs,os.path.join(os.path.dirname(os.path.abspath(__file__)),'btc_report.html'))

if __name__=='__main__': main(load())
