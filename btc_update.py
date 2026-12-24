"""รันทั้งสองรุ่น แล้วสร้างตารางอันดับรวม btc_update.html พร้อมรายงานละเอียดของแต่ละรุ่น"""
import os,pandas as pd,btc_paper_bot_v2 as a,btc_paper_bot_v3 as b
HERE=os.path.dirname(os.path.abspath(__file__))

def verdict(r,over):
    if r['dead']: return 'x','✕ ถูกตัด'
    if not r['n_trades']: return 'z','– ยังไม่มีไม้'
    if r['g']>=.005: return 'ok','✓ อยู่ต่อ' if over else '✓ กำไร'
    return 'x' if over else 'w','✕ ถูกตัด' if over else '! เสี่ยงถูกตัด'

def rows():
    d=a.prep(a.load()); R=[]; A=[a.run(d,n) for n in range(1,7)]
    a.report(d,A,os.path.join(HERE,'btc_report.html'))
    for r in A:
        R.append(dict(gen=2,n=r['n'],name=a.NAMES[r['n']],eq=r['equity'],g=r['equity']-a.CAPITAL,n_trades=r['trades'],pos=r['pos'],dead=''))
    D={h:b.load(h) for h in (1,4)}; B=[b.run(n,D[b.GRID[n][0]]) for n in b.GRID]
    b.report(B,(D[1].index[-1]+pd.Timedelta('1h')).tz_convert('Asia/Bangkok'),D[1].c.iloc[-1])
    for r in B:
        R.append(dict(gen=3,n=r['n'],name=b.NAMES[r['n']],eq=r['equity'],g=r['equity']-b.CAPITAL,n_trades=len(r['log'])+bool(r['pos']),pos=r['pos'],dead=r['dead']))
    return R,d

def page(R,d):
    end=d.index[-1]+pd.Timedelta('15min'); left=b.DEADLINE-end; over=left<=pd.Timedelta(0)
    R=sorted(R,key=lambda r:(bool(r['dead']),-round(r['g'],2) if r['n_trades'] else 0,not r['n_trades'],-r['gen'],r['n']))
    mx=max([abs(r['g']) for r in R]+[1]); body=''
    for i,r in enumerate(R,1):
        k,t=verdict(r,over); p=r['pos']; w=abs(r['g'])/mx*50
        now='ถือ '+('▲ Long' if p['side']==1 else '▼ Short')+f' {p["e"]:,.0f} · {p["lev"]}x' if p else r['dead'] or ('รอสัญญาณ' if not r['n_trades'] else 'ปิดไม้แล้ว รอรอบใหม่' if r['gen']==3 or r['n_trades']<2 else 'ใช้ครบ 2 ไม้')
        bar=f'<i class="{"p" if r["g"]>0 else "m"}" style="width:{w:.1f}%;{"left" if r["g"]>0 else "right"}:50%"></i>' if w>.2 else ''
        body+=f'<tr class="{"dead" if r["dead"] else ""}"><td class="r">{i}</td><td><b>รุ่น {r["gen"]} บอท {r["n"]}</b><small>{r["name"]}</small></td><td class="num"><b>${r["eq"]:,.2f}</b></td><td><div class="bar">{bar}</div></td><td class="num {a.cls(r["g"])}"><b>{a.money(r["g"])}</b></td><td><small>{now}</small></td><td><b class="chip {k}">{t}</b></td></tr>'
    def tile(g):
        q=[r for r in R if r['gen']==g and not r['dead']]; v=sum(r['g'] for r in q); return f'<div><span>กำไรรวมรุ่น {g} ({len(q)} ตัว)</span><b class="{a.cls(v)}">{a.money(v)}</b></div>'
    h=int(left.total_seconds()//3600); t='หมดเวลาแล้ว' if over else f'{h//24} วัน {h%24} ชม.'
    css="""*{box-sizing:border-box;margin:0}body{font-family:'Noto Sans','Noto Sans Thai',Loma,Tahoma,sans-serif;background:#f4f4f4;color:#191919;padding:32px;width:1080px;font-size:17px}h1{font-size:32px}.sub{color:#555;margin:4px 0 20px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);background:#fff;border-radius:14px;padding:18px 0;margin-bottom:18px}.tiles div{padding:0 22px}.tiles span{display:block;color:#555;font-size:16px}.tiles b{font-size:27px;white-space:nowrap}
table{width:100%;background:#fff;border-radius:14px;border-collapse:collapse}td,th{padding:11px 10px;text-align:left;border-bottom:1px solid #e7e7e7}th{color:#555;font-size:15px;font-weight:400}tr:last-child td{border:0}td:first-child,th:first-child{padding-left:22px}td:last-child{padding-right:18px}
small{display:block;color:#555;font-size:15px}.num{text-align:right;white-space:nowrap}th.num{text-align:right}.r{color:#555}.bar{position:relative;width:170px;height:16px;background:linear-gradient(#aaa,#aaa) center/1px 100% no-repeat}.bar i{position:absolute;top:0;height:16px}.p{background:#257de0;border-radius:0 4px 4px 0}.m{background:#dc3c3d;border-radius:4px 0 0 4px}
.up{color:#006c10}.down{color:#b42323}.chip{font-size:15px;padding:4px 12px;border-radius:99px;white-space:nowrap}.ok{background:#dff3e2;color:#00560d}.w{background:#fdeecb;color:#6b4500}.x{background:#f9dcdc;color:#8d1d1e}.z{background:#ebebeb;color:#444}.dead td{background:#f4f4f4}.end{color:#555;margin-top:16px;font-size:15px;line-height:1.65}"""
    return f'''<!doctype html><html lang="th"><meta charset="utf-8"><title>ศึกบอท BTC 2 รุ่น</title><style>{css}</style><body><h1>ศึกบอท BTC: รุ่น 2 กับ รุ่น 3</h1><div class="sub">เทรดจำลอง · ทุนบอทละ $20 · ข้อมูลถึง {end:%d/%m/%Y %H:%M} น. · ตัดสิน {b.DEADLINE:%d/%m %H:%M} น.</div>
<div class="tiles"><div><span>เวลาที่เหลือ</span><b>{t}</b></div>{tile(2)}{tile(3)}<div><span>ราคา BTC</span><b>{d.c.iloc[-1]:,.0f}</b></div></div>
<table><tr><th>อันดับ</th><th>บอท</th><th class="num">ทุน</th><th>ขาดทุน | กำไร</th><th class="num"></th><th>ตอนนี้</th><th>สถานะ</th></tr>{body}</table><div class="end">กำไรรวมไม้ที่ยังไม่ปิดและหักค่าธรรมเนียมแล้ว · รุ่น 2 เสี่ยง $5 ต่อไม้ รุ่น 3 เสี่ยง 2% ต่อไม้ (ราว $0.40) ขนาดกำไรจึงเทียบกันตรงๆ ไม่ได้<br>ครบ 5 วัน: กำไรอยู่ต่อ ไม่กำไรถูกตัด ส่วนตัวที่ไม่มีไม้เลยยังตัดสินไม่ได้</div></body></html>'''

if __name__=='__main__':
    R,d=rows(); open(os.path.join(HERE,'btc_update.html'),'w',encoding='utf-8').write(page(R,d))
    for r in R: print(f"รุ่น{r['gen']} บอท{r['n']} ${r['eq']:.2f} ({r['g']:+.2f}) ไม้ {r['n_trades']}",r['dead'] or r['pos'] or '')
