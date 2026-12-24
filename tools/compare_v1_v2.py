import sys,re,io,contextlib,numpy as np,pandas as pd
src=open('btc_paper_bot.py',encoding='utf-8').read().replace('\nmain(load())','')
A={};exec(src,A);B={'__name__':'x'};exec(open('btc_paper_bot_v2.py',encoding='utf-8').read(),B)
B['START'],B['END']=A['START'],A['END']  # เทียบบนช่วงเวลาเดิม
END=A['END'];idx=pd.date_range(end=END-pd.Timedelta('15min'),periods=1000,freq='15min');same=cap=bad=0;levs=[]
for seed in range(80):
    g=np.random.default_rng(seed);c=47000*np.exp(np.cumsum(g.normal(0,.0025,1000)));c*=47000/c[930];o=np.r_[c[0],c[:-1]];w=np.abs(g.normal(0,.001,(2,1000)))
    d=A['prep'](pd.DataFrame(dict(o=o,h=np.maximum(o,c)*(1+w[0]),l=np.minimum(o,c)*(1-w[1]),c=c,v=g.lognormal(3,.6,1000)),index=idx))
    for n in range(1,7):
        f1,f2=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(f1): a=A['run'](d,n)
        with contextlib.redirect_stdout(f2): b=B['run'](d,n)
        L=[int(x) for x in re.findall(r'คูณ (\d+)x',f2.getvalue())];levs+=L
        assert f1.getvalue()==re.sub(r' คูณ.*','',f2.getvalue())
        if 50 in L: cap+=1
        elif abs(list(a.values())[2]-b['net'])<.006: same+=1
        else: bad+=1
print('same',same,'capped',cap,'bad',bad,'lev min/median/max',min(levs),np.median(levs),max(levs))
