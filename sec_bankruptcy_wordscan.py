import csv
import gzip
import io
import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

import requests

OUT_FILE = Path("sec_bankruptcy_wordscan.csv")

HEADERS = {
    "User-Agent": "Sergey Zinin sssdt14@gmail.com",
    "Accept-Encoding": "gzip, deflate",
}

FORM_TYPES = {"8-K"}

KEYWORDS = [
    "chapter 11",
    "chapter 7",
    "bankruptcy",
    "bankruptcy protection",
    "voluntary petition",
    "restructuring support agreement",
    "liquidation",
    "going concern",
]

NEGATIVE_HINTS = [
    "consumer bankruptcy",
    "personal bankruptcy",
]

def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()

def detect_event(text: str) -> str:
    t = text.lower()
    if "chapter 11" in t:
        return "Chapter 11"
    if "chapter 7" in t:
        return "Chapter 7"
    if "restructuring support agreement" in t:
        return "RSA / Restructuring"
    if "going concern" in t:
        return "Going Concern"
    if "liquidation" in t:
        return "Liquidation"
    if "bankruptcy protection" in t:
        return "Bankruptcy Protection"
    return "Bankruptcy"

def looks_relevant(text: str) -> bool:
    t = text.lower()
    if any(x in t for x in NEGATIVE_HINTS):
        return False
    return any(k in t for k in KEYWORDS)

def quarter_for_date(dt: datetime) -> int:
    return (dt.month - 1) // 3 + 1

def master_idx_urls(days_back: int = 7):
    # SEC daily index rolls on US Eastern time, not UTC
    today = datetime.now(ZoneInfo("America/New_York")).date()
    seen = set()
    for i in range(days_back + 1):
        d = today - timedelta(days=i)
        q = quarter_for_date(datetime(d.year, d.month, d.day))
        url = f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/master.{d.strftime('%Y%m%d')}.idx"
        if url not in seen:
            seen.add(url)
            yield d.isoformat(), url

def fetch_idx(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    if r.status_code in (403, 404):
        return ""
    r.raise_for_status()
    return r.text

def parse_idx(text: str):
    rows = []
    if not text:
        return rows

    lines = text.splitlines()
    data_started = False
    for line in lines:
        if not data_started:
            if line.startswith("-----"):
                data_started = True
            continue
        parts = line.split("|")
        if len(parts) != 5:
            continue
        cik, company, form_type, filed_date, filename = parts
        form_type = form_type.strip()
        if form_type not in FORM_TYPES:
            continue
        rows.append({
            "CIK": cik.strip(),
            "Company": company.strip(),
            "Form Type": form_type,
            "Date": filed_date.strip(),
            "Filename": filename.strip(),
        })
    return rows

def filing_txt_url(filename: str) -> str:
    return "https://www.sec.gov/Archives/" + filename

def fetch_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    if r.status_code == 404:
        return ""
    r.raise_for_status()
    content = r.content

    # if gzipped unexpectedly
    if url.endswith(".gz"):
        content = gzip.decompress(content)

    try:
        text = content.decode("utf-8", errors="ignore")
    except Exception:
        text = content.decode("latin-1", errors="ignore")
    return normalize(text)

def build_rows():
    out = []
    seen = set()

    for source_date, idx_url in master_idx_urls(days_back=3):
        idx_text = fetch_idx(idx_url)
        filings = parse_idx(idx_text)

        for f in filings:
            txt = fetch_text(filing_txt_url(f["Filename"]))
            if not txt:
                continue

            if not looks_relevant(txt):
                continue

            key = (f["CIK"], f["Date"], f["Form Type"], f["Filename"])
            if key in seen:
                continue
            seen.add(key)

            out.append({
                "Date": f["Date"],
                "CIK": f["CIK"],
                "Company": f["Company"],
                "Form Type": f["Form Type"],
                "Event Type": detect_event(txt),
                "Filename": f["Filename"],
                "Link": filing_txt_url(f["Filename"]),
            })
            time.sleep(0.05)

        time.sleep(0.15)

    out.sort(key=lambda x: (x["Date"], x["Company"], x["Form Type"]))
    return out

def write_csv(rows):
    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Date", "CIK", "Company", "Form Type", "Event Type", "Filename", "Link"])
        for r in rows:
            w.writerow([
                r["Date"], r["CIK"], r["Company"], r["Form Type"],
                r["Event Type"], r["Filename"], r["Link"]
            ])

def main():
    rows = build_rows()
    write_csv(rows)
    print(f"CSV UPDATED ✅ rows={len(rows)} file={OUT_FILE.resolve()}")

if __name__ == "__main__":
    main()
