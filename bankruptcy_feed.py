import csv
import re
from datetime import datetime, timezone
from pathlib import Path

import feedparser

OUT_FILE = Path("bankruptcy_feed.csv")

RSS_FEEDS = [
    "https://news.google.com/rss/search?q=(%22chapter+11%22+OR+%22chapter+7%22+OR+%22bankruptcy+protection%22+OR+%22filed+for+bankruptcy%22+OR+%22chapter+11+petition%22+OR+%22chapter+7+petition%22)+when:7d&hl=en-US&gl=US&ceid=US:en",
]

KEYWORDS = [
    "chapter 11",
    "chapter 7",
    "bankruptcy protection",
    "filed for bankruptcy",
    "chapter 11 petition",
    "chapter 7 petition",
    "voluntary petition",
    "commenced chapter 11 cases",
]

PUBLIC_HINTS = [
    "nasdaq",
    "nyse",
    "amex",
    "(nasdaq:",
    "(nyse:",
    "(amex:",
    "ticker",
    "shares",
    "stock",
    "public company",
]

NOISE_HINTS = [
    "judge",
    "bakery",
    "restaurant",
    "owner",
    "personal bankruptcy",
    "individual bankruptcy",
    "family bankruptcy",
    "couple filed",
    "consumer bankruptcy",
]

BAD_TICKERS = {
    "USA", "US", "CEO", "CFO", "SEC", "NYSE", "NASDAQ", "AMEX",
    "THE", "AND", "FOR", "INC", "CORP", "LLC", "PLC", "ADR",
}

TICKER_PATTERNS = [
    re.compile(r"\((NASDAQ|NYSE|AMEX):\s*([A-Z]{1,6})\)"),
    re.compile(r"\b(NASDAQ|NYSE|AMEX):\s*([A-Z]{1,6})\b"),
    re.compile(r"\(([A-Z]{1,6})\)"),
]

def normalize_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()

def parse_published(entry) -> str:
    if getattr(entry, "published_parsed", None):
        dt = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d")
    if getattr(entry, "updated_parsed", None):
        dt = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d")
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def detect_event_type(text: str) -> str:
    t = text.lower()
    if "chapter 11" in t:
        return "Chapter 11"
    if "chapter 7" in t:
        return "Chapter 7"
    if "bankruptcy protection" in t:
        return "Bankruptcy Protection"
    if "filed for bankruptcy" in t:
        return "Filed for Bankruptcy"
    if "voluntary petition" in t:
        return "Voluntary Petition"
    return "Bankruptcy Filing"

def extract_ticker_exchange(text: str):
    for pat in TICKER_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        if len(m.groups()) == 2:
            exchange, ticker = m.group(1), m.group(2).upper()
            if ticker not in BAD_TICKERS:
                return ticker, exchange
        elif len(m.groups()) == 1:
            ticker = m.group(1).upper()
            if ticker not in BAD_TICKERS:
                return ticker, ""
    return "", ""

def is_bankruptcy_text(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in KEYWORDS)

def looks_public(text: str, ticker: str, exchange: str) -> bool:
    t = text.lower()
    if ticker and exchange in {"NASDAQ", "NYSE", "AMEX"}:
        return True
    return any(h in t for h in PUBLIC_HINTS)

def is_noise(text: str) -> bool:
    t = text.lower()
    return any(h in t for h in NOISE_HINTS)

def iter_entries():
    for url in RSS_FEEDS:
        feed = feedparser.parse(url)
        for entry in feed.entries:
            yield entry

def build_rows():
    rows = []
    seen = set()

    for entry in iter_entries():
        title = normalize_text(getattr(entry, "title", ""))
        summary = normalize_text(getattr(entry, "summary", ""))
        link = normalize_text(getattr(entry, "link", ""))
        text = f"{title} {summary}"

        if not is_bankruptcy_text(text):
            continue
        if is_noise(text):
            continue

        ticker, exchange = extract_ticker_exchange(text)

        event_type = detect_event_type(text)
        published = parse_published(entry)

        key = (published, title, link)
        if key in seen:
            continue
        seen.add(key)

        rows.append({
            "Date": published,
            "Ticker": ticker,
            "Company": "",
            "Exchange": exchange,
            "Event Type": event_type,
            "Headline": title,
            "Link": link,
        })

    rows.sort(key=lambda x: (x["Date"], x["Ticker"], x["Event Type"], x["Headline"]))
    return rows

def write_csv(rows):
    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([
            "Date", "Ticker", "Company", "Exchange", "Event Type", "Headline", "Link"
        ])
        for row in rows:
            writer.writerow([
                row["Date"],
                row["Ticker"],
                row["Company"],
                row["Exchange"],
                row["Event Type"],
                row["Headline"],
                row["Link"],
            ])

def main():
    rows = build_rows()
    write_csv(rows)
    print(f"CSV UPDATED ✅ rows={len(rows)} file={OUT_FILE.resolve()}")

if __name__ == "__main__":
    main()
