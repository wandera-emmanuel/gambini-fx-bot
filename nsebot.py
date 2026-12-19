# nse_agent.py
import os
import requests
import pandas as pd
import yfinance as yf

# Edit this list: Yahoo Finance codes for NSE stocks end in .NR
WATCHLIST = ["SCOM.NR", "EQTY.NR", "KCB.NR", "EABL.NR", "COOP.NR", "ABSA.NR"]

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


def rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = -delta.clip(upper=0).rolling(period).mean()
    return 100 - 100 / (1 + gain / loss)


def analyse(ticker):
    df = yf.download(ticker, period="1y", progress=False, auto_adjust=True)
    if df.empty or len(df) < 200:
        return None

    close = df["Close"].squeeze()
    volume = df["Volume"].squeeze()
    last = close.iloc[-1]
    ma50 = close.rolling(50).mean().iloc[-1]
    ma200 = close.rolling(200).mean().iloc[-1]
    rsi_now = rsi(close).iloc[-1]
    vol_ratio = volume.iloc[-1] / volume.rolling(20).mean().iloc[-1]

    signals = []
    if rsi_now < 30:
        signals.append("oversold (RSI below 30)")
    if last > ma50 > ma200:
        signals.append("uptrend (price above 50-day and 200-day averages)")
    if vol_ratio > 2:
        signals.append("unusual volume (2x normal)")

    return {
        "ticker": ticker,
        "price": round(float(last), 2),
        "ret_1m": round(float((last / close.iloc[-21] - 1) * 100), 1),
        "ret_1y": round(float((last / close.iloc[0] - 1) * 100), 1),
        "rsi": round(float(rsi_now), 1),
        "signals": signals,
    }


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": text}, timeout=15)


def main():
    results = [r for r in (analyse(t) for t in WATCHLIST) if r]
    if not results:
        send_telegram("NSE agent: no data returned. Check tickers or data source.")
        return

    # Peer ranking by 1-month return
    ranked = sorted(results, key=lambda r: r["ret_1m"], reverse=True)
    lines = ["NSE daily report", "", "Performance (1 month, best to worst):"]
    for r in ranked:
        lines.append(f"{r['ticker']}: KES {r['price']} | 1m {r['ret_1m']}% | 1y {r['ret_1y']}%")

    # Signals
    alerts = [r for r in results if r["signals"]]
    lines.append("")
    if alerts:
        lines.append("Signals to research:")
        for r in alerts:
            lines.append(f"{r['ticker']}: " + "; ".join(r["signals"]))
    else:
        lines.append("No signals today.")

    lines.append("")
    lines.append("Not financial advice. Verify with your broker and the NSE before trading.")
    send_telegram("\n".join(lines))


if __name__ == "__main__":
    main()
