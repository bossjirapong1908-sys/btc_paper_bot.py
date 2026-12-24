import sys,requests,pandas as pd,numpy as np
from concurrent.futures import ThreadPoolExecutor
t0=int(pd.Timestamp('2018-01-01',tz='UTC').timestamp()*1000);now=int(pd.Timestamp.now(tz='UTC').timestamp()*1000);st=900000*1000
def g(a):
    for k in range(4):
        try:
            r=requests.get('https://data-api.binance.vision/api/v3/klines',params=dict(symbol='BTCUSDT',interval='15m',limit=1000,startTime=a,endTime=a+st-1),timeout=20);r.raise_for_status();return [x[:7] for x in r.json()]
        except Exception as e: err=e
    raise err
with ThreadPoolExecutor(5) as ex: R=[x for p in ex.map(g,range(t0,now,st)) for x in p]
d=pd.DataFrame(R,columns=['t','o','h','l','c','v','ct']).astype(float);d=d[d.ct<now];d.index=pd.to_datetime(d.t,unit='ms',utc=True).dt.tz_convert('Asia/Bangkok');d=d[~d.index.duplicated()]
d.to_pickle(sys.argv[1]);print(len(d),d.index[0],d.index[-1],'missing',int((d.t.iloc[-1]-d.t.iloc[0])/900000+1-len(d)));print(d.c.resample('YE').last())
