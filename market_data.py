import os, json, csv, datetime, re, time
from zoneinfo import ZoneInfo
import pandas as pd
import yfinance as yf
import feedparser
from urllib.parse import quote

ROOT=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(ROOT,"market-data.json")
NOW=datetime.datetime.now(ZoneInfo("Asia/Kolkata"))
# RSS headlines from Google News search. Public feed availability and indexing can change.
QUERIES=[
 ("Indian stock market company results","India stocks company quarterly results NSE"),
 ("Indian corporate announcements","NSE BSE India listed companies order win acquisition"),
 ("Global market and commodities","oil prices US Fed dollar rupee China geopolitical markets India"),
 ("Indian market negative news","India stocks regulatory action debt downgrade investigation")
]
FEEDS=["https://www.moneycontrol.com/rss/ MCX", "https://www.livemint.com/rss/markets"]
def google_news(q):
    url="https://news.google.com/rss/search?q="+quote(q)+"&hl=en-IN&gl=IN&ceid=IN:en"
    return feedparser.parse(url).entries
def load_universe():
    with open(os.path.join(ROOT,"universe.csv"),newline="",encoding="utf-8") as f:return list(csv.DictReader(f))
def collect_news(universe):
    entries=[]
    for category,q in QUERIES:
        try:
            for e in google_news(q)[:35]:
                title=e.get("title",""); link=e.get("link","")
                pub=e.get("published","")
                entries.append({"category":category,"headline":title,"url":link,"published":pub})
        except Exception as ex: print("RSS error",ex)
    # Company-specific query for the starter universe.
    for s in universe:
        try:
            sym=s["symbol"].replace(".NS","")
            for e in google_news('"'+sym+'" stock India company')[:8]:
                entries.append({"category":"Company news","headline":e.get("title",""),"url":e.get("link",""),"published":e.get("published",""),"symbol":sym})
        except Exception: pass
    # Deduplicate by normalized headline.
    seen=set(); out=[]
    for x in entries:
        k=re.sub(r'\W+','',x["headline"].lower())
        if k and k not in seen:seen.add(k);out.append(x)
    return out
POS=["profit rises","profit jumps","revenue rises","order win","bags order","contract","approval","expansion","acquisition","record","upgrade","dividend","buyback","capacity","growth","beats estimates","strong results"]
NEG=["profit falls","loss widens","revenue falls","fraud","probe","investigation","penalty","ban","downgrade","default","debt","resign","resignation","fire","layoff","misses estimates","weak results","recall","regulatory action","fine"]
def classify(headline):
    t=headline.lower(); p=sum(w in t for w in POS); n=sum(w in t for w in NEG)
    if p>n:return "positive",min(95,45+p*9)
    if n>p:return "negative",min(95,45+n*10)
    return "neutral",0
def get_prices(universe):
    symbols=[x["symbol"] for x in universe]
    # 15 calendar days usually captures two completed sessions, including holidays/weekends.
    data=yf.download(symbols,period="15d",interval="1d",auto_adjust=True,progress=False,threads=True)
    prices={}
    if data is None or data.empty:return prices
    close=data["Close"]
    volume=data["Volume"] if "Volume" in data else None
    for item in universe:
        sym=item["symbol"]
        try:
            series=close[sym].dropna() if isinstance(close,pd.DataFrame) else close.dropna()
            if len(series)<3:continue
            p0,p1,p2=map(float,series.iloc[-3:])
            d1=(p1/p0-1)*100; d2=(p2/p1-1)*100; two=(p2/p0-1)*100
            vr=None
            if volume is not None:
                vs=volume[sym].dropna() if isinstance(volume,pd.DataFrame) else volume.dropna()
                if len(vs)>=6 and float(vs.iloc[-6:-1].mean())>0:vr=float(vs.iloc[-1]/vs.iloc[-6:-1].mean())
            prices[sym]={"symbol":sym.replace(".NS",""),"company":item["company"],"day1_pct":round(d1,2),"day2_pct":round(d2,2),"two_day_pct":round(two,2),"volume_ratio":round(vr,2) if vr else None,"note":"Price-only signal; check news and liquidity"}
        except Exception as ex: print("price error",sym,ex)
    return prices
def build():
    universe=load_universe(); news=collect_news(universe); prices=get_prices(universe)
    # Only confidently mapped headlines are assigned to a company; unknown headlines remain in global brief.
    pos=[]; neg=[]; globals_=[]
    for item in news:
        sentiment,score=classify(item["headline"])
        if item.get("symbol") and sentiment in ("positive","negative"):
            sym=item["symbol"]
            match=next((x for x in universe if x["symbol"].replace(".NS","")==sym),None)
            if match:
                rec={"symbol":sym,"company":match["company"],"score":score,"impact":"Potential "+sentiment,"headline":item["headline"],"url":item["url"]}
                (pos if sentiment=="positive" else neg).append(rec)
        if item["category"]!="Company news" and len(globals_)<12:
            globals_.append({"topic":item["headline"],"summary":"Headline requires verification and context review.","indian_impact":"Assess sector exposure; impact is not automatically bullish or bearish."})
    pos=sorted(pos,key=lambda x:x["score"],reverse=True)[:10]
    neg=sorted(neg,key=lambda x:x["score"],reverse=True)[:10]
    # Pre-market candidates only: positive company-specific headline plus available
    # recent price confirmation. This is a research shortlist, not a trade signal.
    intraday=[]
    for rec in pos:
        px=prices.get(rec["symbol"])
        if px:
            intraday.append({"symbol":rec["symbol"],"company":rec["company"],"score":rec["score"],
                "catalyst":rec["headline"],"url":rec["url"],
                "entry_trigger":"Only after live 15-minute high breakout, VWAP hold and volume confirmation",
                "risk_rule":"Define stop below opening-range low; skip if risk/reward is poor",
                "price_day1_pct":px["day1_pct"],"price_day2_pct":px["day2_pct"]})
    intraday=sorted(intraday,key=lambda x:(x["score"],x.get("price_day2_pct",0)),reverse=True)[:5]
    momentum={str(t):[] for t in (5,10,15)}
    vals=list(prices.values())
    for t in (5,10,15):
        qualifying=[x for x in vals if x["day1_pct"]>=t and x["day2_pct"]>=t]
        momentum[str(t)]=sorted(qualifying,key=lambda x:x["two_day_pct"],reverse=True)[:5]
    top2=sorted([x for x in vals if x["two_day_pct"]>0],key=lambda x:x["two_day_pct"],reverse=True)[:10]
    # Conditional intraday watchlist: requires a positive company-specific headline
    # and positive latest completed daily return. Live opening-range/VWAP confirmation
    # is intentionally deferred to the trader because this job runs before market open.
    intraday=[]
    price_by_symbol={k.replace(".NS",""):v for k,v in prices.items()}
    for candidate in pos:
        px=price_by_symbol.get(candidate["symbol"])
        if not px or px["day2_pct"] <= 0: continue
        intraday.append({**candidate,"catalyst":candidate["headline"],"entry_trigger":"Only after 15-min high breakout + VWAP hold + volume confirmation","risk_rule":"Below opening-range low; skip if risk is not acceptable","target_plan":"Manage at minimum 1.5R; trail only if momentum persists","confidence":"News + prior-session filter only; live confirmation pending"})
    intraday=sorted(intraday,key=lambda x:(x["score"],price_by_symbol.get(x["symbol"],{}).get("day2_pct",0)),reverse=True)[:5]
    npos=len(pos); nneg=len(neg)
    mood="Positive" if npos>nneg else "Negative" if nneg>npos else "Mixed / insufficient data"
    payload={"updated_at":NOW.strftime("%Y-%m-%d %H:%M:%S IST"),"positive":pos,"negative":neg,"intraday_watchlist":intraday,"momentum":momentum,"top_two_day_gainers":top2,"global_impact":globals_,"events":[],"market_mood":mood,"methodology":"Starter build: Google News RSS headlines plus Yahoo Finance daily adjusted closes. Headline keyword classification is heuristic, not AI analysis. Intraday watchlist candidates require a mapped positive headline and positive latest completed daily return; they are NOT live trade signals. Confirm opening-range breakout, VWAP and volume during the session. Momentum requires >= threshold on each of the two latest completed trading sessions. Price coverage is limited to universe.csv. Verify figures with NSE/BSE. No prediction or investment recommendation."}
    with open(OUT,"w",encoding="utf-8") as f:json.dump(payload,f,ensure_ascii=False,indent=2)
    print("Wrote",OUT,"news",len(news),"prices",len(prices))
if __name__=="__main__":build()
