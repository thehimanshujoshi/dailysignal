"""Nifty Gann Square of 9. Run: streamlit run gann_nifty_app.py"""
import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

import indicators

IST = "Asia/Kolkata"
st.set_page_config(page_title="Nifty Gann Terminal", layout="wide")
st.markdown("""<style>
.stApp,[data-testid="stHeader"]{background:#0b1220;color:#e2e8f0}
[data-testid="stSidebar"]{background:#111a2e}
h1,h2,h3,p,label,[data-testid="stMetricValue"]{color:#e2e8f0!important}
input{color:#e2e8f0!important;background:#172238!important}
</style>""", unsafe_allow_html=True)


def embed(html, height):
    """st.iframe replaces components.html, which is deprecated since 1.56."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height)


def gann(price, angles):
    """Return (level, signed angle). 360 degrees adds 2 to the square root."""
    root = price ** 0.5
    return [(round((root + s * a / 180) ** 2, 2), s * a)
            for a in angles for s in (-1, 1)]


@st.cache_data(ttl=55, show_spinner=False)
def fetch(period, interval):
    df = yf.Ticker("^NSEI").history(period=period, interval=interval)
    if not df.empty:
        df.index = df.index.tz_convert(IST)
    return df


def signal(c, levels):
    if c.Close > c.Open:
        hit = [x for x in levels if c.Low <= x < c.Close]
        if hit:
            return "CE", max(hit)
    if c.Close < c.Open:
        hit = [x for x in levels if c.Close < x <= c.High]
        if hit:
            return "PE", min(hit)
    return None, None


CHART = """<body style="margin:0;background:#0b1220;color:#cbd5e1;font:13px system-ui">
<div><button id="in">Zoom +</button> <button id="out">Zoom -</button> <button id="fit">Fit</button></div>
<div id="hud" style="padding:6px 0;min-height:34px">Hover a candle for OHLC</div><div id="c"></div>
<style>button{background:#172238;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:6px 12px}</style>
<script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"></script>
<script>
const D=__DATA__, el=document.getElementById('c'), hud=document.getElementById('hud');
const chart=LightweightCharts.createChart(el,{width:el.clientWidth,height:430,
 layout:{background:{color:'#0b1220'},textColor:'#94a3b8'},
 grid:{vertLines:{color:'#1e293b'},horzLines:{color:'#1e293b'}},
 timeScale:{timeVisible:true,secondsVisible:false},
 handleScroll:true,handleScale:true});
const s=chart.addCandlestickSeries({upColor:'#22c55e',downColor:'#ef4444',borderVisible:false,wickUpColor:'#22c55e',wickDownColor:'#ef4444'});
s.setData(D.bars); s.setMarkers(D.marks);
D.levels.forEach(p=>s.createPriceLine({price:p,color:'#f59e0b',lineWidth:1,lineStyle:2,axisLabelVisible:true}));
const ts=chart.timeScale();
try{const r=JSON.parse(sessionStorage.getItem('range')); r?ts.setVisibleLogicalRange(r):ts.fitContent()}catch(e){ts.fitContent()}
ts.subscribeVisibleLogicalRangeChange(r=>{try{sessionStorage.setItem('range',JSON.stringify(r))}catch(e){}});
function zoom(f){const r=ts.getVisibleLogicalRange(); if(!r)return;
 const m=(r.from+r.to)/2,h=(r.to-r.from)*f/2; ts.setVisibleLogicalRange({from:m-h,to:m+h})}
document.getElementById('in').onclick=()=>zoom(.7);
document.getElementById('out').onclick=()=>zoom(1.4);
document.getElementById('fit').onclick=()=>ts.fitContent();
chart.subscribeCrosshairMove(p=>{const b=p.seriesData.get(s);
 if(b)hud.textContent=`O ${b.open.toFixed(2)}  H ${b.high.toFixed(2)}  L ${b.low.toFixed(2)}  C ${b.close.toFixed(2)}`});
new ResizeObserver(()=>chart.applyOptions({width:el.clientWidth})).observe(el);
function line(c,l){c.addLineSeries({color:l.color,lineWidth:2,title:l.name,priceLineVisible:false}).setData(l.data)}
D.overlays.forEach(l=>line(chart,l));
chart.applyOptions({rightPriceScale:{minimumWidth:80}});
const all=[chart];
D.panes.forEach(p=>{const t=document.createElement('div');t.textContent=p.name;document.body.appendChild(t);
 const d=document.createElement('div');document.body.appendChild(d);
 const c=LightweightCharts.createChart(d,{width:el.clientWidth,height:130,
  layout:{background:{color:'#0b1220'},textColor:'#94a3b8'},grid:{vertLines:{color:'#1e293b'},horzLines:{color:'#1e293b'}},
  rightPriceScale:{minimumWidth:80},timeScale:{visible:false}});
 p.lines.forEach(l=>line(c,l));all.push(c);
 new ResizeObserver(()=>c.applyOptions({width:el.clientWidth})).observe(el)});
let busy=false;
all.forEach(a=>a.timeScale().subscribeVisibleLogicalRangeChange(r=>{if(busy||!r)return;busy=true;
 all.forEach(b=>{if(a!==b)b.timeScale().setVisibleLogicalRange(r)});busy=false}));
</script></body>"""

WHEEL = """<body style="margin:0;background:#0b1220;color:#e2e8f0;font:13px system-ui;text-align:center">
<div id="hud">Tap a point. Scroll to zoom, drag to pan, double-click to reset.</div>
<svg id="w" viewBox="-210 -210 420 420" style="width:100%;height:420px;touch-action:none"></svg>
<script>
const D=__DATA__, svg=document.getElementById('w'), hud=document.getElementById('hud');
function add(tag,a){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
 for(const k in a)e.setAttribute(k,a[k]); svg.appendChild(e); return e}
[45,90,135,180].forEach(r=>add('circle',{r:r,fill:'none',stroke:'#1e293b'}));
for(let a=0;a<360;a+=45){const t=a*Math.PI/180,x=Math.sin(t),y=-Math.cos(t);
 add('line',{x2:185*x,y2:185*y,stroke:'#334155'});
 add('text',{x:199*x,y:199*y+4,fill:'#64748b','font-size':11,'text-anchor':'middle'}).textContent=a+'°'}
D.points.forEach(([p,a])=>{const t=a*Math.PI/180,r=100+a*.22,x=r*Math.sin(t),y=-r*Math.cos(t);
 const c=add('circle',{cx:x,cy:y,r:6,fill:a>0?'#ef4444':'#22c55e'});
 c.onpointerenter=c.onclick=()=>hud.textContent=`${p.toFixed(2)} at ${a>0?'+':''}${a}° (${a>0?'above':'below'} base)`;
 add('text',{x:x,y:y-9,fill:'#cbd5e1','font-size':9,'text-anchor':'middle'}).textContent=Math.round(p)});
add('circle',{r:4,fill:'#f59e0b'});
add('text',{y:16,fill:'#f59e0b','font-size':11,'text-anchor':'middle'}).textContent=D.base.toFixed(2);
let v=[-210,-210,420,420], last=null;
const draw=()=>svg.setAttribute('viewBox',v.join(' '));
svg.addEventListener('wheel',e=>{e.preventDefault();const f=e.deltaY<0?.85:1.18;
 v=[v[0]+v[2]*(1-f)/2,v[1]+v[3]*(1-f)/2,v[2]*f,v[3]*f];draw()},{passive:false});
svg.onpointerdown=e=>last=[e.clientX,e.clientY];
window.onpointerup=()=>last=null;
svg.onpointermove=e=>{if(!last)return;const k=v[2]/Math.min(svg.clientWidth,svg.clientHeight);
 v[0]-=(e.clientX-last[0])*k;v[1]-=(e.clientY-last[1])*k;last=[e.clientX,e.clientY];draw()};
svg.ondblclick=()=>{v=[-210,-210,420,420];draw()};
</script></body>"""

st.title("Nifty Gann terminal")
now = pd.Timestamp.now(tz=IST)
try:
    daily = fetch("10d", "1d")
    prev = daily[daily.index.date < now.date()].iloc[-1]
    d = [float(prev.High), float(prev.Low), float(prev.Close)]
    st.caption(f"Previous session {prev.name:%d %b %Y} from Yahoo Finance. Check against NSE.")
except Exception:
    d = [0.0, 0.0, 0.0]
    st.warning("Could not fetch data. Enter the previous day's values.")

with st.sidebar:
    st.header("Previous day")
    hlc = {n: st.number_input(n, value=v, step=0.05)
           for n, v in zip(("High", "Low", "Close"), d)}
    base = hlc[st.radio("Calculate from", ["Close", "High", "Low"])]
    angles = st.multiselect("Angles", [45, 90, 135, 180, 270, 360], [45, 90, 135, 180])

chosen = indicators.sidebar()

if base <= 0 or not angles:
    st.info("Enter prices and pick at least one angle.")
    st.stop()

points = gann(base, angles)
levels = sorted({p for p, _ in points} | {round(x, 2) for x in hlc.values() if x > 0})


@st.fragment(run_every="60s")
def live():
    try:
        bars = fetch("5d", "5m")
    except Exception:
        bars = pd.DataFrame()
    t = pd.Timestamp.now(tz=IST)
    if not bars.empty:
        bars = bars[bars.index + pd.Timedelta(minutes=5) <= t]
    if bars.empty:
        st.info("No live candles available. The levels below still work.")
        return
    data, marks, side = [], [], None
    for when, c in bars.iterrows():
        sec = int(when.timestamp()) + 19800  # chart shows IST
        data.append(dict(time=sec, open=float(c.Open), high=float(c.High),
                         low=float(c.Low), close=float(c.Close)))
        side = None
        if when.date() == t.date():
            side, level = signal(c, levels)
            if side:
                marks.append(dict(time=sec, text=side, shape="arrowUp" if side == "CE" else "arrowDown",
                                  position="belowBar" if side == "CE" else "aboveBar",
                                  color="#22c55e" if side == "CE" else "#ef4444"))
    last = bars.iloc[-1]
    spot = float(last.Close)
    st.metric(f"Nifty, candle of {bars.index[-1]:%d %b %H:%M}", f"{spot:,.2f}")
    if side:
        ahead = [x for x in levels if (x > spot if side == "CE" else x < spot)]
        msg = (f"{side} setup at {level:,.2f}. ATM {round(spot / 50) * 50} {side}. "
               f"Index SL {last.Low if side == 'CE' else last.High:,.2f}.")
        if ahead:
            msg += f" Index TP {min(ahead) if side == 'CE' else max(ahead):,.2f}."
        (st.success if side == "CE" else st.error)(msg)
    else:
        st.warning("No setup on the latest candle.")
    overlays, panes = indicators.compute(bars, chosen, [x["time"] for x in data])
    embed(CHART.replace("__DATA__", json.dumps(
        dict(bars=data, marks=marks, levels=levels,
             overlays=overlays, panes=panes))), 520 + 150 * len(panes))


live()
st.subheader("Square of 9 wheel")
embed(WHEEL.replace("__DATA__", json.dumps(dict(points=points, base=base))), 460)

st.subheader("Option premium SL and TP (manual)")
cols = st.columns(4)
ph, pl, pc, entry = [col.number_input(n, min_value=0.0, step=0.05) for col, n in zip(
    cols, ("Premium prev high", "Premium prev low", "Premium prev close", "Your entry"))]
if pc > 0 and entry > 0:
    prem = [p for p, _ in gann(pc, angles)] + [ph, pl, pc]
    below = [p for p in prem if 0 < p < entry]
    above = [p for p in prem if p > entry]
    a, b = st.columns(2)
    a.metric("Premium SL", f"{max(below):,.2f}" if below else "No level")
    b.metric("Premium TP", f"{min(above):,.2f}" if above else "No level")
st.caption("For study and paper trading. Not financial advice. Free data may be delayed.")
