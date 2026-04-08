import csv
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

OUT_FILE = Path("sec_professional_signal.csv")

HEADERS = {
    "User-Agent": "Sergey Zinin sssdt14@gmail.com",
}

KEYWORDS = [
    "chapter 11",
    "chapter 7",
    "bankruptcy",
    "bankruptcy protection",
    "restructuring",
    "liquidation",
    "going concern"
]

def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").lower()

def looks_relevant(text: str) -> bool:
    return any(k in text for k in KEYWORDS)

def detect_event(text: str) -> str:
    if "chapter 11" in text:
        return "Chapter 11"
    if "chapter 7" in text:
        return "Chapter 7"
    if "going concern" in text:
        return "Going Concern"
    if "liquidation" in text:
        return "Liquidation"
    if "restructuring" in text:
        return "Restructuring"
    return "Bankruptcy"

def quarter_for_date(dt: datetime) -> int:
    return (dt.month - 1) // 3 + 1

def today_idx_url():
    d = datetime.now(ZoneInfo("America/New_York")).date()
    q = quarter_for_date(datetime(d.year, d.month, d.day))
    return f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/master.{d.strftime('%Y%m%d')}.idx"

def fetch_idx():
    url = today_idx_url()
    r = requests.get(url, headers=HEADERS, timeout=10)
    if r.status_code != 200:
        return ""
    return r.text

def parse_idx(text: str):
    rows = []
    lines = text.splitlines()
    data = False

    for line in lines:
        if not data:
            if line.startswith("-----"):
                data = True
            continue

        parts = line.split("|")
        if len(parts) != 5:
            continue

        cik, company, form, date, filename = parts

        form = form.strip()

        # 🔥 ВАЖНО: теперь и 8-K и 6-K
        if form not in ("8-K", "6-K"):
            continue

        rows.append({
            "Company": company.strip(),
            "Date": date.strip(),
            "Form": form,
            "Filename": filename.strip()
        })

    return rows[:30]  # немного больше объёма

def fetch_text(url: str):
    try:
        r = requests.get(url, headers=HEADERS, timeout=8)
        if r.status_code != 200:
            return ""
        return normalize(r.text[:25000])
    except:
        return ""

def build_rows():
    out = []

    idx = fetch_idx()
    filings = parse_idx(idx)

    for f in filings:
        url = "https://www.sec.gov/Archives/" + f["Filename"]
        txt = fetch_text(url)

        if not txt:
            continue

        if not looks_relevant(txt):
            continue

        event = detect_event(txt)

        out.append({
            "Date": f["Date"],
            "Company": f["Company"],
            "Form": f["Form"],
            "Event": event,
            "Link": url
        })

    return out

def write_csv(rows):
    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Date", "Company", "Form", "Event", "Link"])
        for r in rows:
            w.writerow([
                r["Date"],
                r["Company"],
                r["Form"],
                r["Event"],
                r["Link"]
            ])

def main():
    rows = build_rows()
    write_csv(rows)
    print(f"CSV UPDATED ✅ rows={len(rows)}")

if __name__ == "__main__":
    main()
