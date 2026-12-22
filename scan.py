import os, csv, io, logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
import pandas as pd
import yfinance as yf

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
LIST_URL = "https://bistsirketleri.com/wp-content/themes/bistsirketleri/assets/downloads/borsa-hisseleri-listesi.csv"
MIN_TURNOVER = 5_000_000
MAX_SIGNALS = 8

def notify(text):
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text}, timeout=30)
    r.raise_for_status()
    if not r.json().get("ok"): raise RuntimeError(r.text)

def symbols():
    r = requests.get(LIST_URL, timeout=30); r.raise_for_status()
    raw = r.content.decode("utf-8-sig", errors="replace")
    try: dialect = csv.Sniffer().sniff(raw[:4000], delimiters=",;\t")
    except csv.Error: dialect = csv.excel
    rows = csv.DictReader(io.StringIO(raw), dialect=dialect)
    out = []
    for row in rows:
        code = ""
        for k, v in row.items():
            if any(x in str(k).lower() for x in ("symbol", "ticker", "pay kod", "pay_kod", "kod")):
                code = str(v or "").strip().upper(); break
        if not code:
            vals = list(row.values())
            if len(vals) > 1: code = str(vals[1] or "").strip().upper()
        code = code.replace(".IS", "")
        if code and code.replace(".", "").replace("-", "").isalnum(): out.append(code)
    return list(dict.fromkeys(out))

def analyse(code):
    try:
        d = yf.Ticker(code + ".IS").history(period="8mo", interval="1d", auto_adjust=True)
        if d is None or len(d) < 60: return None
        d = d.dropna(subset=["Close", "High", "Low", "Volume"])
        if len(d) < 60: return None
        c, h, l, v = d.Close.astype(float), d.High.astype(float), d.Low.astype(float), d.Volume.astype(float)
        e20, e50 = c.ewm(span=20, adjust=False).mean(), c.ewm(span=50, adjust=False).mean()
        delta = c.diff()
        gain, loss = delta.clip(lower=0).rolling(14).mean(), (-delta.clip(upper=0)).rolling(14).mean()
        rsi = 100 - 100 / (1 + gain / loss.replace(0, float("nan")))
        avg_turnover = (c * v).rolling(20).mean()
        avg_vol = v.rolling(20).mean()
        prev_high = h.shift(1).rolling(20).max()
        tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(14).mean()
        vals = [c.iloc[-1], e20.iloc[-1], e50.iloc[-1], rsi.iloc[-1],
                avg_turnover.iloc[-1], avg_vol.iloc[-1], prev_high.iloc[-1], atr.iloc[-1]]
        if any(pd.isna(x) for x in vals): return None
        price, a20, a50, r, turnover, avol, ph, a = map(float, vals)
        if turnover < MIN_TURNOVER or a <= 0: return None
        vr = float(v.iloc[-1] / avol) if avol else 0
        score, why = 0, []
        if price > a20 > a50: score += 2; why.append("yukselen EMA trendi")
        if 50 <= r <= 68: score += 1; why.append(f"RSI {r:.0f}")
        if price > ph: score += 2; why.append("20 gunluk tepe kirilimi")
        if vr >= 1.3: score += 1; why.append(f"hacim {vr:.1f}x")
        if price > float(c.iloc[-6]): score += 1; why.append("pozitif 5 gunluk momentum")
        if score < 5: return None
        return (code, price, max(0.01, price-1.5*a), price+3*a, score, ", ".join(why), turnover)
    except Exception as e:
        logging.warning("%s: %s", code, e); return None

def main():
    universe = symbols()
    if not universe: raise RuntimeError("Hisse listesi alinamadi.")
    found = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = [pool.submit(analyse, s) for s in universe]
        for job in as_completed(jobs):
            x = job.result()
            if x: found.append(x)
    found.sort(key=lambda x: (x[4], x[6]), reverse=True)
    today = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y")
    if not found:
        text = f"BIST gunluk taramasi - {today}\nFiltreleri gecen AL adayi yok. Islem yapmamak da bir karardir."
    else:
        lines = [f"BIST gunluk taramasi - {today}",
                 f"AL adayi: {len(found)} | En guclu {min(len(found), MAX_SIGNALS)} aday:"]
        for s,p,stop,target,score,why,_ in found[:MAX_SIGNALS]:
            lines.append(f"\n{s} | Puan {score}/7\nReferans kapanis: {p:.2f} TL"
                         f"\nIzleme stopu: {stop:.2f} TL | Ornek hedef: {target:.2f} TL"
                         f"\nNeden: {why}")
        text = "\n".join(lines)
    text += ("\n\nVeri Yahoo Finance/yfinance kaynagindan gelir; resmi BIST veri terminali degildir. "
             "Gecikme, eksik veri veya erisim kesintisi olabilir. Bu mesaj emir veya kazanc garantisi degildir; "
             "Midas'ta fiyat ve likiditeyi kontrol etmeden islem yapma.")
    notify(text)

if __name__ == "__main__": main()
