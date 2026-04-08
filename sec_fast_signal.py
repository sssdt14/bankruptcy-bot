import csv
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

OUT_FILE = Path("sec_fast_signal.csv")

HEADERS = {
    "User-Agent": "Sergey Zinin sssdt14@gmail.com",
}

FORM_TYPES = ["8-K"]

KEYWORDS = [
    "chapter 11",
    "chapter 7",
    "bankruptcy",
    "bankruptcy protection",
    "voluntary petition",
    "liquidation",
    "going concern",
]

def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()

def fetch_entries(form_type: str):
    url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={form_type}&count=40&output=atom"
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "xml")
    return soup.find_all("entry")

def extract_entry(entry):
    title = normalize(entry.title.text if entry.title else "")
    summary = normalize(entry.summary.text if entry.summary else "")
    link_tag = entry.find("link", {"rel": "alternate"})
    link = link_tag.get("href", "") if link_tag else ""
    updated = normalize(entry.updated.text if entry.updated else "")
    date = updated[:10] if updated else ""
    return title, summary, link, date

def fetch_page_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    return normalize(soup.get_text(" ", strip=True))

def looks_relevant(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in KEYWORDS)

def detect_event(text: str) -> str:
    t = text.lower()
    if "chapter 11" in t:
        return "Chapter 11"
    if "chapter 7" in t:
        return "Chapter 7"
    if "going concern" in t:
        return "Going Concern"
    if "liquidation" in t:
        return "Liquidation"
    return "Bankruptcy"

def parse_company_from_title(title: str) -> str:
    if " - " in title:
        title = title.split(" - ", 1)[1]
    title = re.sub(r"\(\d{6,10}\)", "", title)
    title = title.replace("(Filer)", "")
    return normalize(title)

def guess_ticker_from_text(text: str) -> str:
    patterns = [
        r"\((NASDAQ|NYSE|AMEX):\s*([A-Z]{1,6})\)",
        r"\b(NASDAQ|NYSE|AMEX):\s*([A-Z]{1,6})\b",
        r"\bticker\s+([A-Z]{1,6})\b",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return m.groups()[-1].upper()
    return ""

def build_rows():
    rows = []
    seen = set()

    for form in FORM_TYPES:
        entries = fetch_entries(form)

        for entry in entries:
            title, summary, link, date = extract_entry(entry)
            blob = f"{title} {summary}"

            page_text = ""
            if link:
                try:
                    page_text = fetch_page_text(link)
                    time.sleep(0.2)
                except Exception:
                    page_text = ""

            full_text = f"{blob} {page_text}"

            if not looks_relevant(full_text):
                continue

            company = parse_company_from_title(title)
            ticker = guess_ticker_from_text(full_text)
            event = detect_event(full_text)

            key = (date, company, event, link)
            if key in seen:
                continue
            seen.add(key)

            rows.append({
                "Date": date,
                "Ticker": ticker,
                "Company": company,
                "Form Type": form,
                "Event Type": event,
                "Headline": title,
                "Link": link,
            })

    rows.sort(key=lambda x: (x["Date"], x["Company"]))
    return rows

def write_csv(rows):
    with OUT_FILE.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Date", "Ticker", "Company", "Form Type", "Event Type", "Headline", "Link"])
        for r in rows:
            w.writerow([
                r["Date"],
                r["Ticker"],
                r["Company"],
                r["Form Type"],
                r["Event Type"],
                r["Headline"],
                r["Link"],
            ])

def main():
    rows = build_rows()
    write_csv(rows)
    print(f"CSV UPDATED ✅ rows={len(rows)} file={OUT_FILE.resolve()}")

if __name__ == "__main__":
    main()
