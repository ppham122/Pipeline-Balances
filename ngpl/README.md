# NGPL pipeline balance

Natural Gas Pipeline Company of America (Kinder Morgan), built the same way as the REX balance.

- Dashboard: https://claude.ai/artifact/X8RFwWzks9NSTBv3jY1tWZ
- EBB: https://pipeline2.kindermorgan.com (code NGPL, TSP 6931794). Capacity pages:
  `/Capacity/OpAvailPoint.aspx`, `OpAvailSegment.aspx`, `OpAvailStorage.aspx` (`?code=NGPL`);
  notices `/Notices/Notices.aspx?type=C&code=NGPL`.
- Snapshot: gas days 11/30 to 12/5 (all five cycles), 12/6 Timely to ID2, and 12/7 Timely.
  Pulled 12/6/2026 about 5:10 PM CT; every point export pulled again about 7:10 PM CT (all 34 shared cycles matched exactly) plus 12/6 ID2.

## Files

| File | What it is |
|---|---|
| data/ngpl_points.csv | 251 scheduled points: loc, name, R/D, zone, segment, line, capacity, type, operator, county, state |
| data/ngpl_locations.csv | All 676 active EBB locations with type, county, state, segment and operator |
| data/ngpl_type_balance.csv | Receipts and deliveries by location type per cycle |
| data/ngpl_party_balance.csv | Receipts and deliveries at interconnect, LNG and storage points by operator per cycle |
| data/ngpl_point_sched.csv | Scheduled Dth by point, gas day and cycle, change vs the cycle before, utilization of op capacity |
| data/ngpl_zone_balance.csv | Receipts, deliveries and net by NGPL rate zone, plus system storage |
| data/ngpl_segment_flows.csv | Segment op capacity, scheduled, OAC, utilization by location and direction |
| data/ngpl_storage.csv | System storage (47422) injection and withdrawal per cycle |
| data/ngpl_notices.csv | Recent critical notices with a short impact summary |
| data/ngpl_cycles.csv | NAESB cycle deadlines and NGPL posting times |
| data/ngpl_segments.csv | Hand-made segment reference (area, example points); zones partly guessed |
| data/raw/ | Compact strings moved out of the browser, checksum-verified |
| collector/build.py | Builds the CSVs from data/raw (`cd collector && python3 -I build.py`) |
| collector/ngpl_collector_browser.js | The in-browser pull: set date and cycle, Retrieve, download the Excel export, parse it |
| dashboard_index.html | Copy of the dashboard page |

## Rate zones (EBB Loc Zn)

01 Permian, 02 Midcontinent, 03 TexOk, 04 South Texas, 05 Louisiana, 06 Market Delivery,
07 Amarillo Mainline, 08 Gulf Coast Mainline, 09 Iowa-Illinois.

## Findings from the second pass

- Point operating capacity did not change in any cycle from 11/30 to 12/7; only segment capacity moves.
- Supply (receipts + storage withdrawal) minus deliveries ranges from -608K to +158K Dth/d, median about -194K. It is a residual (line pack and quantities not posted at points), not fuel.
- Location Data Download CSV is capped at 400 rows; the Excel download has all 727.
- Drive pulls from the REPL, not an in-page loop: the hidden browser pane throttles page timers (25 s per pull vs 7 s).

## Limits

- Only a real browser gets data: cloud scripts can't reach the host, and the capacity grids are
  JavaScript. Refreshing needs the Claude desktop app's browser pane on the Mac.
- Receipts minus deliveries plus storage doesn't net to zero; the gap is fuel, LAUF and line pack.
- Segment order along each line and the line grouping are my reading of names and the map.

## System map (12/7/2026)
The dashboard's main map is our own zoomable map ("NGPL system map"): real state and county lines, segment routes fitted from NGPL's Segment/LOC map plus the counties of each segment's meters, one pin per meter. Geometry lives in map/ngpl_geo.json (uploaded as a dashboard asset); rebuild with map/fit2.py, map/pins.py and map/base.mjs. The KM map overlay is kept as a collapsed reference section.
