import csv
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

OUT_FILE = Path("sec_bankruptcy_feed.csv")

HEADERS = {
    "User-Agent": "Sergey Zinin sssdt14@gmail.com",
}

FORM_TYPES = ["8-K", "10-Q", "10-K", "6-K"]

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
    if "restructuring support agreement" in t:
        return "RSA / Restructuring"
    if "liquidation" in t:
        return "Liquidation"
    if "bankruptcy protection" in t:
        return "Bankruptcy Protection"
    return "Bankruptcy"

def build_rows():
    rows = []
    seen = set()

    for form in FORM_TYPES:
        entries = fetch_entries(form)

        for entry in entries:
            title, summary, link, date = extract_entry(entry)
            blob = f"{title} {summary}"

            page_text = ""
            if not looks_relevant(blob) and link:
                try:
                    page_text = fetch_page_text(link)
                    time.sleep(0.25)
                except Exception:
                    page_text = ""

            full_text = f"{blob} {page_text}"

            if not looks_relevant(full_text):
                continue

            key = (title, link)
            if key in seen:
                continue
            seen.add(key)

            rows.append({
                "Date": date,
                "Form": form,
                "Event": detect_event(full_text),
                "Title": title,
                "Link": link,
            })

        time.sleep(0.4)

    rows.sort(key=lambda x: (x["Date"], x["Title"]))
    return rows

def write_csv(rows):
    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Date", "Form", "Event", "Title", "Link"])
        for r in rows:
            writer.writerow([r["Date"], r["Form"], r["Event"], r["Title"], r["Link"]])

def main():
    rows = build_rows()
    write_csv(rows)
    print(f"CSV UPDATED ✅ rows={len(rows)} file={OUT_FILE.resolve()}")

if __name__ == "__main__":
    main()
