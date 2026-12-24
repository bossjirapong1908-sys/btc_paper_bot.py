"""บอทรุ่น 3: วิธีที่ผ่านการคัดจาก research/ เทรดจำลองต่อเนื่อง ทุนบอทละ $20 ตั้งตัวคูณเอง
กติกากำจัด: ตกรอบคัดเลือก หรือทุนถอยจากจุดสูงสุดเกิน 30% หรือครบ 20 ไม้แล้วยังไม่กำไร หรือครบ 5 วันแล้วเทรดไม่มีกำไร"""
import json,math,os,sys,requests,pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,'research'))
from strategies import GRID,NAMES,FEE,FUND,simulate
CAPITAL,RISK,MAX_LEV,KILL_DD,KILL_N=20.0,.02,10,.30,20
START=pd.Timestamp('2026-12-24 08:00',tz='Asia/Bangkok')
DEADLINE=START+pd.Timedelta('5D')   # ครบ 5 วัน ตัวที่เทรดแล้วไม่กำไรถูกตัด
RES=json.load(open(os.path.join(HERE,'research','results.json'),encoding='utf-8'))
HOW={1:'ทะลุจุดสูง/ต่ำ 20 แท่งตามเทรนด์ (Dennis, Donchian)',2:'ซื้อย่อด้วย RSI 2 (Connors)',3:'จับราคาหลอกทะลุแล้วกลับ (Raschke)',
     4:'รอตลาดบีบแล้วเกาะแรงระเบิด (Bollinger)',5:'โมเมนตัมคู่ VWAP 7 วัน (Moskowitz)',6:'ทะลุราคาเปิด 07:00 (Williams, Crabel)'}

def load(h,pages=2):
    """ดึงแท่ง h ชั่วโมงย้อนหลัง เฉพาะแท่งที่ปิดแล้ว"""
    now=pd.Timestamp.now(tz='UTC').timestamp()*1000; end=int(now); R=[]
    for _ in range(pages):
        r=requests.get('https://data-api.binance.vision/api/v3/klines',params=dict(symbol='BTCUSDT',interval=f'{h}h',limit=1000,endTime=end),timeout=20)
        r.raise_for_status(); k=r.json(); R=k+R; end=k[0][0]-1
    d=pd.DataFrame([x[:7] for x in R],columns=['t','o','h','l','c','v','ct']).astype(float); d=d[d.ct<now]
    d.index=pd.to_datetime(d.t,unit='ms',utc=True); return d

def run(n,d,px=None):
    """px = ราคาล่าสุด ใช้ตีมูลค่าไม้ที่ยังเปิด (ไม่ใส่ = ราคาปิดแท่งล่าสุดของบอท)"""
    r=_run(n,d,px); step=pd.Timedelta(hours=GRID[n][0])
    if not r['dead'] and d.index[-1]+step+pd.Timedelta('4h')>DEADLINE and pd.Timestamp.now(tz='UTC')>=DEADLINE:
        q=_run(n,d[d.index+step<=DEADLINE])
        if (q['log'] or q['pos']) and q['equity']<=CAPITAL: return dict(q,dead='ครบ 5 วันไม่มีกำไร')
    return r

def _run(n,d,px=None):
    hrs,f,_=GRID[n]; b=RES['bots'][str(n)]; eq=peak=CAPITAL; log=[]; dead='ไม่ผ่านรอบคัดเลือก' if b['verdict']=='ตกรอบ' else ''
    r=dict(n=n,verdict=b['verdict'],log=log,pos=None,open=0.0)
    if not dead:
        p=f(d,*b['params']); step=pd.Timedelta(hours=hrs)
        p['sig']=p['sig'].copy(); p['sig'][d.index+step<START]=0         # เริ่มนับเฉพาะสัญญาณหลังวันเริ่ม
        T,op=simulate(d,p,hrs)
        for i0,i,s,e,out,R,rk in T:
            size=min(eq*RISK/rk,eq*MAX_LEV); pnl=size*rk*R; eq+=pnl; peak=max(peak,eq); log.append((d.index[i]+step,s,e,out,pnl))
            if eq<peak*(1-KILL_DD): dead='ทุนถอยเกิน 30%'
            elif len(log)>=KILL_N and eq<=CAPITAL: dead=f'ครบ {len(log)} ไม้ยังไม่กำไร'
            if dead: break
        if op and not dead:
            size=min(eq*RISK/op['r'],eq*MAX_LEV); s,e=op['side'],op['e']; px=d.c.iloc[-1] if px is None else px
            r['open']=size*(s*(px-e)/e-FEE-FUND*hrs*(len(d)-1-op['i0']))
            r['pos']=dict(op,size=size,lev=max(1,math.ceil(size/eq-1e-9)),at=(d.index[op['i0']]+step).tz_convert('Asia/Bangkok'))
    return dict(r,equity=eq+r['open'],dead=dead)

def spark(b):
    c=b['curve']; W,H=440,96; ys=[y for _,y in c]; lo,hi=min(ys+[1]),max(ys+[1]); X=lambda x:4+x/RES['days']*(W-74); Y=lambda y:H-10-(y-lo)/((hi-lo) or 1)*(H-22)
    pts=' '.join(f'{X(x):.1f},{Y(y):.1f}' for x,y in c+[[RES['days'],c[-1][1]]])
    return f'<svg viewBox="0 0 {W} {H}"><line x1="4" x2="{W-70}" y1="{Y(1):.1f}" y2="{Y(1):.1f}" class="z"/><polyline points="{pts}"/><circle cx="{W-70}" cy="{Y(c[-1][1]):.1f}" r="4.5"/><text x="{W-60}" y="{Y(c[-1][1])+5:.1f}">{(c[-1][1]-1)*100:+.0f}%</text></svg>'
def money(v): return ('+' if v>=.005 else '−' if v<=-.005 else '')+f'${abs(v):,.2f}'
def pct(v): return f'<b class="{"up" if v>0 else "down"}">{v:+,.0f}%</b>'
def report(rs,now,px):
    cards=''
    for r in rs:
        b=RES['bots'][str(r['n'])]; p=r['pos']; g=r['equity']-CAPITAL
        chip=('x','✕ ถูกกำจัด') if r['dead'] else ('ok','✓ ผ่าน') if b['verdict']=='ผ่าน' else ('w','! ทัณฑ์บน')
        if r['dead']: live=f'เหตุผล: {r["dead"]}'
        elif p: live=f'<b>{"▲ Long" if p["side"]==1 else "▼ Short"} {p["e"]:,.0f}</b> · คูณ {p["lev"]}x · SL {p["sl"]:,.0f} · เข้า {p["at"]:%d/%m %H:%M}'
        else: live='กำลังรอสัญญาณ'
        s=b['stats']
        cards+=f'''<section class="{"dead" if r["dead"] else ""}"><header><h2>บอท {r["n"]} {NAMES[r["n"]]}</h2><b class="chip {chip[0]}">{chip[1]}</b></header><p>{HOW[r["n"]]}</p>
<div class="ex"><div><span>ฝึก 2018–22</span>{pct(s[0]["ret"])}</div><div><span>ตรวจ 2023–24</span>{pct(s[1]["ret"])}</div><div><span>สอบ 2025–26</span>{pct(s[2]["ret"])}</div><div><span>ถอยลึกสุดช่วงสอบ</span><b>{s[2]["dd"]:.0f}%</b></div></div>
<small>ทุนระหว่างช่วงสอบ ({s[2]["n"]:.0f} ไม้)</small>{spark(b)}<footer><strong>${r["equity"]:,.2f}</strong> <span>{money(g)} · ปิดแล้ว {len(r["log"])} ไม้</span><div>{live}</div></footer></section>'''
    alive=[r for r in rs if not r['dead']]; tot=sum(r['equity'] for r in alive)
    css="""*{box-sizing:border-box;margin:0}body{font-family:'Noto Sans','Noto Sans Thai',Loma,Tahoma,sans-serif;background:#f4f4f4;color:#191919;padding:32px;width:1080px;font-size:16.5px}h1{font-size:31px}.sub{color:#555;margin:4px 0 20px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);background:#fff;border-radius:14px;padding:18px 0;margin-bottom:18px}.tiles div{padding:0 22px}.tiles span{display:block;color:#555}.tiles b{font-size:27px;white-space:nowrap}
main{display:grid;grid-template-columns:1fr 1fr;gap:18px}section{background:#fff;border-radius:14px;padding:20px 22px}section p{color:#555;margin:2px 0 12px}header{display:flex;justify-content:space-between;align-items:center}h2{font-size:21px}
.chip{font-size:15px;padding:4px 12px;border-radius:99px;white-space:nowrap}.ok{background:#dff3e2;color:#00560d}.w{background:#fdeecb;color:#6b4500}.x{background:#f9dcdc;color:#8d1d1e}.dead{background:#ebebeb}
.ex{display:grid;grid-template-columns:repeat(4,auto);justify-content:space-between;margin-bottom:10px}.ex span{display:block;font-size:13.5px;color:#555}.ex b{font-size:19px}.up{color:#006c10}.down{color:#b42323}small{font-size:13.5px;color:#555}
svg{width:100%;display:block}polyline{fill:none;stroke:#257de0;stroke-width:2;stroke-linejoin:round}circle{fill:#257de0;stroke:#fff;stroke-width:2}.z{stroke:#aaa}text{font-size:14px;font-weight:700;fill:#191919}
footer{border-top:1px solid #ddd;padding-top:10px;margin-top:6px}footer strong{font-size:25px}footer span,footer div{color:#555}.end{color:#555;margin-top:18px;line-height:1.65;font-size:15px}"""
    t=[('ยังรอด',f'{len(alive)} จาก {len(rs)} ตัว'),('ทุนรวมตัวที่รอด',f'${tot:,.2f}'),('กำไรตั้งแต่เริ่มรุ่น 3',money(tot-CAPITAL*len(alive))),('ราคา BTC',f'{px:,.0f}')]
    html=f'''<!doctype html><html lang="th"><meta charset="utf-8"><title>บอท BTC รุ่น 3</title><style>{css}</style><body><h1>บอท BTC รุ่น 3: ผลคัดเลือกและสถานะ</h1><div class="sub">เทรดจำลอง · ทุนบอทละ ${CAPITAL:.0f} · เริ่ม {START:%d/%m/%Y %H:%M} น. · ตัดสิน {DEADLINE:%d/%m %H:%M} น. · ข้อมูลถึง {now:%d/%m/%Y %H:%M} น.</div>
<div class="tiles">{"".join(f"<div><span>{a}</span><b>{b}</b></div>" for a,b in t)}</div><main>{cards}</main><div class="end">ผลย้อนหลังคิดที่ความเสี่ยง 2% ต่อไม้ หักค่าธรรมเนียม 0.1% ต่อรอบและค่าถือสัญญา · ช่วงสอบ ถือ BTC เฉยๆ ได้ {RES["hold"]:+.0f}%<br>ทัณฑ์บน = กำไรช่วงสอบ แต่ผลเปราะเมื่อต้นทุนเพิ่มเท่าตัวหรือเปลี่ยนค่าเล็กน้อย · ผลในอดีตไม่รับประกันอนาคต</div></body></html>'''
    open(os.path.join(HERE,'btc_report_v3.html'),'w',encoding='utf-8').write(html)

if __name__=='__main__':
    D={h:load(h) for h in (1,4)}; rs=[run(n,D[GRID[n][0]],D[1].c.iloc[-1]) for n in GRID]; now=(D[1].index[-1]+pd.Timedelta('1h')).tz_convert('Asia/Bangkok')
    for r in rs: print(f"บอท{r['n']} {NAMES[r['n']]} [{r['verdict']}] ทุน ${r['equity']:.2f} ปิด {len(r['log'])} ไม้",('ถูกกำจัด: '+r['dead']) if r['dead'] else r['pos'] or 'รอสัญญาณ')
    report(rs,now,D[1].c.iloc[-1])
