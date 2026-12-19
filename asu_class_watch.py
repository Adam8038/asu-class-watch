#!/usr/bin/env python3
"""ASU class seat watcher. Alerts the moment a watched section has an open seat.

Usage:
  python3 asu_class_watch.py --test    # check once and print seat counts
  python3 asu_class_watch.py           # check once and alert if open (GitHub Actions runs this every 5 min)
"""
import json, os, sys, urllib.request, urllib.parse
from datetime import datetime

# ---- CONFIG ----
TERM = "2271"                     # Spring 2027
SUBJECT, CATALOG = "COM", "225"
WATCH = {                         # class number -> label
    "10025": "Sievers TTh 12:00-1:15 STAUFA301",
    "10032": "Shen TTh 10:30-11:45 STAUFA301",
    "11420": "Atikor TTh 12:00-1:15 DH204",
}
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "asu-com225-41de2d73b6cf")
# ----------------

API = "https://eadvs-cscc-catalog-api.apps.asu.edu/catalog-microservices/api/v1/search/classes"
STATE = "state.json"
ENROLL_URL = (f"https://catalog.apps.asu.edu/catalog/classes/classlist?term={TERM}"
              f"&subject={SUBJECT}&catalogNbr={CATALOG}")


def fetch():
    q = urllib.parse.urlencode({
        "refine": "Y", "campusOrOnlineSelection": "A", "honors": "F", "promod": "F",
        "searchType": "all", "term": TERM, "subject": SUBJECT, "catalogNbr": CATALOG,
        "pageSize": "200",
    })
    req = urllib.request.Request(f"{API}?{q}", headers={
        "Authorization": "Bearer null", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def seats(cls):
    """Return (open, cap) for one class record, tolerant of field-name changes."""
    c = cls.get("CLAS", cls)
    si = cls.get("seatInfo") or {}
    cap = si.get("ENRL_CAP", c.get("ENRLCAP"))
    tot = si.get("ENRL_TOT", c.get("ENRLTOT"))
    if cap is None or tot is None:
        return None, None
    return int(cap) - int(tot), int(cap)


def notify(title, msg):
    req = urllib.request.Request(f"https://ntfy.sh/{NTFY_TOPIC}", data=msg.encode(),
        headers={"Title": title, "Priority": "urgent", "Tags": "rotating_light",
                 "Click": ENROLL_URL})
    urllib.request.urlopen(req, timeout=20)


def main():
    test = "--test" in sys.argv
    data = fetch()
    classes = data.get("classes", data if isinstance(data, list) else [])
    state = {}
    if os.path.exists(STATE):
        state = json.load(open(STATE))
    found = set()
    for cls in classes:
        num = str(cls.get("CLAS", cls).get("CLASSNBR", ""))
        if num not in WATCH:
            continue
        found.add(num)
        open_, cap = seats(cls)
        print(f"{datetime.now():%H:%M:%S} {num} {WATCH[num]}: {open_} of {cap} open")
        was_open = state.get(num, 0) > 0
        if open_ and open_ > 0 and not was_open and not test:
            notify(f"COM 225 #{num} OPEN", f"{open_} seat(s) - {WATCH[num]}")
        state[num] = open_ or 0
    for num in set(WATCH) - found:
        print(f"WARNING: {num} not in results (check term/number)")
    if not test:
        json.dump(state, open(STATE, "w"))


if __name__ == "__main__":
    main()
