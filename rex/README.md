# REX pipeline balance: files

Snapshot pulled 12/4/2026 10:43 PM Central from the Tallgrass EBB (REX = pipeline id 501).

## data/
- `rex_point_sched.csv`: scheduled quantity by point, gas day 11/28 to 12/5, every cycle (Timely, Evening, ID1, ID2, ID3; 12/5 has Timely and Evening only).
- `rex_points.csv`: point list with zone, design capacity and 12/5 Evening operating capacity.
- `rex_zone_balance.csv`: receipts vs deliveries by zone per gas day and cycle (pools excluded).
- `rex_segment_flows.csv`: segment scheduled flow, eastbound and westbound, 12/1 to 12/5; operating capacity for 12/5.
- `rex_notices.csv`, `rex_cycles.csv`: notice list and NAESB cycle timeline.
- `p.json`, `meta.json`: the compact raw pull these were built from.

## collector/
- `rex_collector_browser.js`: paste into the browser console on the EBB. This is the method that produced the data above (it worked).
- `rex_collector.py`: the same pulls as a Python script (requests + BeautifulSoup), rate-limited, checks robots.txt. Parsing is tested against sample markup only; it has not been run against the live site, because the site is not reachable from Claude's sandbox.

## EBB endpoints used (all public, no login)
- Point OAC: `/Pages/Point.aspx?pipeline=501&type=OA` (form: gas day, cycle 1/2/3/4/6, receipt or delivery)
- Segment OAC: `/Pages/Segment.aspx?pipeline=501&type=OA` (form: gas day, cycle, eastbound or westbound)
- Notices: `/Pages/Notices.aspx?pipeline=501&type=CRIT|NONCRIT|PLANNED`; each notice's text is a PDF under `/EBB Docs/Notices/`
- Locations: `/Pages/LocData.aspx?pipeline=501`; Unsubscribed: `type=UNSUB`; Downloads: `/Pages/Downloads.aspx?pipeline=501`

## 90-day flow history (added 12/13/2026)
Tallgrass keeps only about 90 days of capacity postings online, so there is no 5-year history on the EBB.
- data/hist_a.txt, hist_b.txt, hist_c.txt: final cycle (ID3) per gas day 9/15-11/27/2026 (9/20 not posted), MDth/d.
  Line format: day|11 key meters|15 eastbound segs|17 westbound segs|caps E/W ('=' = same caps as previous line).
- collector/hist.py builds out/rex_history.csv from those files plus p.json/meta.json (latest cycle per day from 11/28 on). build.py runs it.
- Dashboard dataset: datasets/history; section "Where flows normally sit".
