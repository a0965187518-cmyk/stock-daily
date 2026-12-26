# usage: python3 forecast.py am|pm|settle YYYY-MM-DD   (Taipei date; reads and writes model.json and data.json here)
import json,math,sys
mode,day=sys.argv[1:3]
M=json.load(open('model.json'));D=json.load(open('data.json'))
# long history (about 800 trading days) and the Taiwan futures night-session moves (NTX), see tools/fetch_prices.py
try: L=json.load(open('../data/history.json'))
except (OSError,ValueError): L={}
for k in M: L.setdefault(k,{}).update(M[k])
NTX=L.get('NTX',{})
TW=['TWII',*D['top']['tw']];US=['IXIC',*D['top']['us']]
for k in M: M[k]=dict(sorted(M[k].items())[-90:])
lst=lambda k:list(M[k].items())
last=lambda k,f:([d for d in sorted(L[k]) if f(d)] or [None])[-1]
md=lambda d:f'{int(d[5:7])}/{int(d[8:])}'
wk='一二三四五六日'
def wd(d):
    import datetime as t; return wk[t.date.fromisoformat(d).weekday()]
def tick(k,p):
    if k in('TWII','IXIC'): return round(p)
    if k.isdigit():
        t=5 if p>=1000 else 1 if p>=500 else .5 if p>=100 else .1 if p>=50 else .05
        return round(round(p/t)*t,2)
    return round(p,2)
def move(x,a,b,incl):
    # driver move between the last driver close known at date a and the last known at date b
    f=(lambda c:lambda d:d<=c) if incl else (lambda c:lambda d:d<c)
    p,q=last(x,f(a)),last(x,f(b)); return math.log(L[x][q]/L[x][p]) if p and q else 0
# Backtest (tools/backtest.py, last 250 days): the night session beats last night's SOX; longer history helps the US a little
WIN={'ntx':500,'SOX':90,'TWII':750}
def predict(k,x,incl):
    ds=sorted(L[k]);X=[];Y=[]
    for a,b in zip(ds,ds[1:]):
        v=NTX.get(b) if x=='ntx' else move(x,a,b,incl)
        if v is None: continue
        X.append(v);Y.append(math.log(L[k][b]/L[k][a]))
    X,Y=X[-WIN[x]:],Y[-WIN[x]:]
    b=sum(i*j for i,j in zip(X,Y))/sum(i*i for i in X)
    e=[j-b*i for i,j in zip(X,Y)][-60:];s=math.sqrt(sum(v*v for v in e)/len(e))
    c=M[k][max(M[k])];f=b*(NTX[day] if x=='ntx' else move(x,max(M[k]),day,incl))
    cap=(lambda p:min(max(p,c*.9),c*1.1)) if k.isdigit() else (lambda p:p)
    h=lst(k)[-20:]
    return dict(code=k,name=D['names'].get(k,k),last=c,pred=tick(k,cap(c*math.exp(f))),lo=tick(k,cap(c*math.exp(f-1.6*s))),hi=tick(k,cap(c*math.exp(f+1.6*s))),dates=[d for d,_ in h],h=[v for _,v in h])
# 1. settle every open entry whose close is now known (the latest day may be corrected); earlier entries are never touched
for l in D['ledger']:
    h=M.get(l['code'],{})
    if l['day'] in h and (l['close'] is None or l['day']==max(h)): l['close']=h[l['day']]
# 1b. say why a wrong direction was wrong (numbers only; tools/cause.py adds the news part as "cause"). Never touches the forecast itself
def why_wrong(l):
    up=l['call']=='偏多';r=l['close']/l['base']-1
    if r and (r>0)==up: return None
    say=lambda v:f"{'漲' if v>0 else '跌'} {abs(v):.2%}" if v else '平盤'
    if not r: return '平盤：收盤和前一天一樣'
    g='TWII' if l['code']=='TWII' or l['code'][0].isdigit() else 'IXIC';f=l['pred']/l['base']-1 if l.get('pred') else None
    small=f'幅度太小：只預測{say(f)}，方向本來就不明顯' if f is not None and abs(f)<.003 else None
    if small: return small
    if l['code']==g: return '指標走反：'+(f'預測{say(f)}' if f is not None else f"預測{l['call']}")+f'，實際{say(r)}'
    ds=[d for d in sorted(L[g]) if d<=l['day']]
    if len(ds)<2 or ds[-1]!=l['day']: return ''   # index close not in yet: try again next run
    m=L[g][ds[-1]]/L[g][ds[-2]]-1;n=D['names'].get(g,g)
    if m and (m>0)!=up: return f'大盤走反：{n}{say(m)}，這檔{say(r)}'
    return f'個股走勢不同：{n}{say(m)}，這檔{say(r)}'
for l in D['ledger']:
    if l['close'] is None or ('miss' in l and l['day']!=max(M.get(l['code'],{'':0}))): continue
    t=why_wrong(l)
    if t: l['miss']=t
    elif t is None: l.pop('miss',None);l.pop('cause',None)
for g in('tw','us'):
    for r in D['forecast'][g]['rows']:
        c=M[r['code']].get(D['forecast'][g]['date'])
        if c is not None: r['close']=c
# 2. new forecast: Taiwan in the morning from last night's SOX, US in the afternoon from today's TAIEX
rows=[]
if mode!="settle":
    g,ks,x,incl=('tw',TW,'ntx' if day in NTX else 'SOX',False) if mode=='am' else ('us',US,'TWII',True)
    if any(d>=day for k in ks for d in M[k]): sys.exit(f'{day} already closed for {g}: no forecast written')
    rows=[predict(k,x,incl) for k in ks]
    F=D['forecast'][g];F['date']=day;F['rows']=rows
    F['target']=f'{md(day)}（{wd(day)}）收盤預測'
    if x=='ntx': F['method']=f'依台指期夜盤（{md(day)} 清晨收盤）相對前一天結算價的漲跌 {math.expm1(NTX[day]):+.2%}，換算每檔股票過去約 2 年的連動程度。'
    elif x=='SOX': F['method']=f'依費半 {md(last(x,lambda d:d<day))} 收盤的漲跌，換算每檔股票過去約 3 個月的連動程度（今天抓不到台指期夜盤，改用費半）。'
    else: F['method']=f'依台股 {md(last(x,lambda d:d<=day))} 收盤的漲跌，換算每檔美股過去約 3 年的連動程度。'
    for r in rows:
        if any(l['day']==day and l['code']==r['code'] for l in D['ledger']): continue
        v=[b for _,b in lst(r['code'])[-2:]]
        D['ledger'].append(dict(day=day,code=r['code'],name=D['names'].get(r['code'],r['code'])+('' if r['code'] in('TWII','IXIC') else ' '+r['code']),call='偏多' if r['pred']>=r['last'] else '偏空',base=r['last'],pred=r['pred'],lo=r['lo'],hi=r['hi'],mom='偏多' if v[1]>=v[0] else '偏空',why=F['method'].split('，')[0],close=None))
# 3. closing prices shown on the page
def mk(k):
    (a,p),(b,c)=lst(k)[-2:];ch=(c/p-1)*100;return dict(name=D['names'].get(k,k),value=f'{c:,.2f}'.removesuffix('.00') if k not in('TWII','IXIC','SOX') else f'{c:,.2f}',up=(c>p)-(c<p),change=f'{ch:+.2f}%')
D['markets']['tw']=[mk(k) for k in TW];D['markets']['us']=[mk(k) for k in US]
D['markets']['idx']=[dict(code=k,name=D['names'].get(k,k),dates=list(M[k])[-60:],h=list(M[k].values())[-60:]) for k in('TWII','IXIC')]
D['markets']['twTime']=md(max(M['TWII']))+' 收盤';D['markets']['usTime']=md(max(M['IXIC']))+' 收盤'
for o in D['markets']['other']:
    if o['name']=='費城半導體': o.update(mk('SOX'),name='費城半導體',time=md(max(M['SOX']))+' 收盤')
for k in TW[1:]+US[1:]:
    (_,p),(d,c)=lst(k)[-2:];D['quotes'][k]=dict(price=c,prev=p,time=md(d)+' 收盤')
json.dump(M,open('model.json','w'));json.dump(D,open('data.json','w'),ensure_ascii=False,indent=1)
for r in rows: print(r['code'],r['last'],'->',r['pred'],f"{(r['pred']/r['last']-1)*100:+.1f}%",r['lo'],r['hi'])
