import json
import re
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup
from icalendar import Calendar

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; WoodstownCalendarBot/1.0)"}

# Add any public .ics feeds here (school district, borough, library, etc.)
ICAL_FEEDS = [
    # ("Woodstown Library", "https://example.org/calendar.ics", "Civic / Community"),
]


def generate_cowtown_markets(days_ahead=45):
    events = []
    today = datetime.now().date()
    for i in range(days_ahead):
        d = today + timedelta(days=i)
        # Cowtown Farmers Market runs Tuesdays (1) and Saturdays (5)
        if d.weekday() in (1, 5):
            events.append({
                "title": "Cowtown Farmers Market",
                "date": d.isoformat(),
                "time": "8:00 AM – 4:00 PM",
                "location": "Cowtown Rodeo & Farmers Market, 780 Harding Hwy, Pilesgrove, NJ",
                "category": "Markets & Seasonal",
                "free": True,
                "sourceName": "Cowtown Farmers Market",
                "sourceUrl": "https://www.cowtownrodeo.com/farmers-market",
            })
    return events


def scrape_allevents_woodstown():
    url = "https://allevents.in/woodstown/all"
    events = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except Exception:
                continue
            items = data if isinstance(data, list) else [data]
            for item in items:
                if item.get("@type") != "Event":
                    continue
                start = item.get("startDate", "")
                date_str = start[:10] if len(start) >= 10 else ""
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
                    continue
                loc = item.get("location", {})
                loc_name = loc.get("name", "Woodstown, NJ") if isinstance(loc, dict) else "Woodstown, NJ"
                offers = item.get("offers", {})
                price = offers.get("price") if isinstance(offers, dict) else None
                is_free = str(price).strip() in ("0", "0.0", "0.00", "Free", "free")
                events.append({
                    "title": item.get("name", "Untitled Event").strip(),
                    "date": date_str,
                    "time": "",
                    "location": loc_name,
                    "category": "Civic / Community",
                    "free": is_free,
                    "sourceName": "AllEvents Woodstown",
                    "sourceUrl": item.get("url", url),
                })
    except Exception as e:
        print(f"AllEvents scrape warning: {e}")
    return events


def fetch_ical_feeds():
    events = []
    today = datetime.now().date()
    for name, feed_url, category in ICAL_FEEDS:
        try:
            resp = requests.get(feed_url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            cal = Calendar.from_ical(resp.content)
            for comp in cal.walk():
                if comp.name != "VEVENT":
                    continue
                dt = comp.get("dtstart").dt
                ev_date = dt.date() if hasattr(dt, "date") else dt
                if ev_date < today:
                    continue
                events.append({
                    "title": str(comp.get("summary", "Untitled Event")),
                    "date": ev_date.isoformat(),
                    "time": dt.strftime("%I:%M %p").lstrip("0") if hasattr(dt, "strftime") and hasattr(dt, "hour") else "",
                    "location": str(comp.get("location", "Woodstown, NJ")),
                    "category": category,
                    "free": True,
                    "sourceName": name,
                    "sourceUrl": str(comp.get("url", feed_url)),
                })
        except Exception as e:
            print(f"iCal feed warning ({name}): {e}")
    return events


def main():
    all_events = []
    all_events.extend(generate_cowtown_markets(days_ahead=45))
    all_events.extend(scrape_allevents_woodstown())
    all_events.extend(fetch_ical_feeds())

    # Deduplicate by (title, date)
    seen = set()
    deduped = []
    for ev in sorted(all_events, key=lambda x: (x["date"], x["title"].lower())):
        key = (ev["title"].strip().lower(), ev["date"])
        if key not in seen:
            seen.add(key)
            deduped.append(ev)

    with open("events.json", "w", encoding="utf-8") as f:
        json.dump(deduped, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(deduped)} events to events.json")


if __name__ == "__main__":
    main()
