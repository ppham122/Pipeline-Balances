#!/usr/bin/env python3
"""
REX (Rockies Express, Tallgrass pipeline 501) EBB collector.

Pulls the public informational postings from https://pipeline.tallgrassenergylp.com
for one or more gas days and every NAESB cycle, and writes tidy CSVs:

  out/point_capacity.csv    every point, receipt and delivery, per gas day and cycle
                            (design cap, operating cap, total scheduled qty, OAC, IT flag)
  out/segment_capacity.csv  every segment, eastbound and westbound, per gas day and cycle
  out/notices.csv           critical, non-critical and planned-outage notice lists
                            (with the link to each notice's PDF)
  out/zone_balance.csv      receipts vs deliveries by zone, per gas day and cycle

The EBB is an ASP.NET WebForms site: each page is a form that must be fetched
first (for __VIEWSTATE etc.) and then posted back with the Retrieve button.

Usage:
  pip install requests beautifulsoup4
  python rex_collector.py                       # yesterday, today, tomorrow (Central)
  python rex_collector.py --days 2026-12-03 2026-12-04
  python rex_collector.py --start 2026-11-28 --end 2026-12-05 --delay 2

Be polite: the default delay is 1.5 s between requests (about 40 requests per
gas day). Check robots.txt and Tallgrass's site terms before scheduling it.
"""
import argparse, csv, datetime as dt, os, re, sys, time, urllib.robotparser
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

BASE = "https://pipeline.tallgrassenergylp.com"
PIPE = "501"  # Rockies Express
CYCLES = {"1": "Timely", "2": "Evening", "3": "ID1", "4": "ID2", "6": "ID3"}
UA = "rex-ebb-collector/1.0 (scheduling research; contact via your desk)"

def zone_of(seg: str) -> str:
    n = int(re.sub(r"\D", "", seg) or 0)
    if n <= 120: return "Z1 Meeker"
    if n <= 150: return "Z1 Wamsutter"
    if n <= 199: return "Cheyenne Hub"
    if n <= 299: return "Zone 2"
    if n <= 399: return "Zone 3"
    if n < 500: return "Seneca Lateral"
    return "Overthrust Lease"

def num(s):
    s = (s or "").replace(",", "").strip()
    try: return int(float(s))
    except ValueError: return None

class EBB:
    def __init__(self, delay=1.5):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.delay = delay
        self.rp = urllib.robotparser.RobotFileParser(BASE + "/robots.txt")
        try: self.rp.read()
        except Exception: self.rp = None

    def _allowed(self, url):
        return True if self.rp is None else self.rp.can_fetch(UA, url)

    def _get(self, path):
        url = BASE + path
        if not self._allowed(url): raise SystemExit(f"robots.txt disallows {url}")
        time.sleep(self.delay)
        r = self.s.get(url, timeout=60); r.raise_for_status(); return r

    def _post(self, path, data):
        time.sleep(self.delay)
        r = self.s.post(BASE + path, data=data, timeout=90); r.raise_for_status(); return r

    @staticmethod
    def _form_fields(soup):
        f = {}
        for i in soup.select("input[type=hidden]"):
            if i.get("name"): f[i["name"]] = i.get("value", "")
        for i in soup.select("input[type=text]"):
            if "mainContent" in (i.get("name") or ""): f[i["name"]] = i.get("value", "")
        for s in soup.select("select"):
            n = s.get("name") or ""
            if "mainContent" in n:
                o = s.select_one("option[selected]") or s.select_one("option")
                f[n] = o.get("value", "") if o else ""
        return f

    def retrieve(self, path, overrides):
        """GET the form, apply overrides, press Retrieve, return (header_text, rows)."""
        soup = BeautifulSoup(self._get(path).text, "html.parser")
        data = self._form_fields(soup)
        data.update(overrides)
        data["ctl00$mainContent$btnRetrieve"] = "Retrieve"
        soup2 = BeautifulSoup(self._post(path, data).text, "html.parser")
        grid = soup2.find("table", id="mainContent_GridView1")
        text = soup2.get_text(" ", strip=True)
        post = " ".join(re.findall(r"Post (?:Date|Time):\s*\S+", text))
        if grid is None: return post, []
        rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in grid.find_all("tr")]
        return post, rows

    # ---- postings ---------------------------------------------------------
    def point_capacity(self, gas_day: dt.date, cycle: str, receipt: bool):
        post, rows = self.retrieve(f"/Pages/Point.aspx?pipeline={PIPE}&type=OA", {
            "ctl00$mainContent$tbGasFlow": f"{gas_day.month}/{gas_day.day}/{gas_day.year}",
            "ctl00$mainContent$tbgasflowend": "",
            "ctl00$mainContent$ddlCycle": cycle,
            "ctl00$mainContent$location": "rbReceipt" if receipt else "rbDelivery",
            "ctl00$mainContent$tbsegment": "", "ctl00$mainContent$tbpoint": "", "ctl00$mainContent$tbDRN": "",
        })
        out = []
        for r in rows[1:]:
            if len(r) < 11: continue
            _, loc, name, bidi, seg, allq, design, unsub, opcap, sched, oac, it, *rest = r + ["", ""]
            out.append(dict(gas_day=gas_day.isoformat(), cycle=CYCLES[cycle], posted=post,
                            dir="Receipt" if receipt else "Delivery", loc=loc, name=name, bidi=bidi,
                            seg=seg, zone=zone_of(seg), design_cap=num(design), unsub_cap=num(unsub),
                            op_cap=num(opcap), sched=num(sched), oac=num(oac), it=it,
                            reason=rest[0] if rest else "", comment=rest[1] if len(rest) > 1 else ""))
        return out

    def segment_capacity(self, gas_day: dt.date, cycle: str, eastbound: bool):
        post, rows = self.retrieve(f"/Pages/Segment.aspx?pipeline={PIPE}&type=OA", {
            "ctl00$mainContent$tbGasFlow": f"{gas_day.month}/{gas_day.day}/{gas_day.year}",
            "ctl00$mainContent$tbgasflowend": "",
            "ctl00$mainContent$ddlCycle": cycle,
            "ctl00$mainContent$direction": "rbEastbound" if eastbound else "rbWestbound",
            "ctl00$mainContent$tbsegment": "",
        })
        out = []
        for r in rows[1:]:
            if len(r) < 9: continue
            _, seg, desc, allq, design, unsub, opcap, sched, oac, *rest = r
            out.append(dict(gas_day=gas_day.isoformat(), cycle=CYCLES[cycle], posted=post,
                            direction="Eastbound" if eastbound else "Westbound", seg=seg,
                            description=desc, zone=zone_of(seg), design_cap=num(design),
                            op_cap=num(opcap), sched=num(sched), oac=num(oac)))
        return out

    def notices(self, kind: str):
        """kind: CRIT, NONCRIT, PLANNED. Default listing (recent notices)."""
        soup = BeautifulSoup(self._get(f"/Pages/Notices.aspx?pipeline={PIPE}&type={kind}").text, "html.parser")
        grid = soup.find("table", id="mainContent_GridView1")
        out = []
        if grid is None: return out
        for tr in grid.find_all("tr")[1:]:
            c = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(c) < 7: continue
            out.append(dict(list=kind, type=c[0], subtype=c[1], posted=c[2], effective=c[3],
                            end=c[4], notice_id=c[5], subject=c[6]))
        return out

def write_csv(path, rows):
    if not rows: return
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        if new: w.writeheader()
        w.writerows(rows)

def zone_balance(points):
    bal = {}
    for p in points:
        if "POOL" in p["name"].upper() or not p["sched"]: continue
        k = (p["gas_day"], p["cycle"], p["zone"])
        b = bal.setdefault(k, [0, 0]); b[0 if p["dir"] == "Receipt" else 1] += p["sched"]
    return [dict(gas_day=k[0], cycle=k[1], zone=k[2], receipts=v[0], deliveries=v[1], net=v[0] - v[1])
            for k, v in sorted(bal.items())]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", nargs="*")
    ap.add_argument("--start"); ap.add_argument("--end")
    ap.add_argument("--delay", type=float, default=1.5)
    ap.add_argument("--out", default="out")
    ap.add_argument("--no-segments", action="store_true")
    a = ap.parse_args()
    today = dt.datetime.now(ZoneInfo("America/Chicago")).date()
    if a.days: days = [dt.date.fromisoformat(d) for d in a.days]
    elif a.start:
        s, e = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end or a.start)
        days = [s + dt.timedelta(n) for n in range((e - s).days + 1)]
    else: days = [today - dt.timedelta(1), today, today + dt.timedelta(1)]
    os.makedirs(a.out, exist_ok=True)
    ebb = EBB(a.delay)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%MZ")
    all_pts = []
    for d in days:
        for c in CYCLES:
            for rec in (True, False):
                rows = ebb.point_capacity(d, c, rec)
                print(f"{d} {CYCLES[c]:7} {'R' if rec else 'D'} points: {len(rows)}", file=sys.stderr)
                for r in rows: r["pulled_utc"] = stamp
                write_csv(f"{a.out}/point_capacity.csv", rows); all_pts += rows
            if not a.no_segments:
                for east in (True, False):
                    rows = ebb.segment_capacity(d, c, east)
                    for r in rows: r["pulled_utc"] = stamp
                    write_csv(f"{a.out}/segment_capacity.csv", rows)
    for k in ("CRIT", "NONCRIT", "PLANNED"):
        rows = ebb.notices(k)
        for r in rows: r["pulled_utc"] = stamp
        write_csv(f"{a.out}/notices.csv", rows)
    write_csv(f"{a.out}/zone_balance.csv", zone_balance(all_pts))
    print("done ->", os.path.abspath(a.out), file=sys.stderr)

if __name__ == "__main__":
    main()
