# Handoff: REX and NGPL pipeline balance dashboards

Written 12/13/2026 (about 1:50 PM Central). This file is meant to stand alone: everything needed to understand, rebuild and keep running both projects is below. The companion zip (`handoff_rex_ngpl.zip`) holds the code, raw pulls, built CSVs and map files referenced here, laid out exactly as in the "File inventory" section.

---

## 1. What this is and who it is for

The user is a natural gas scheduler. They wanted a Genscape-style view of two interstate pipelines, built from the pipelines' own public Electronic Bulletin Boards (EBBs):

1. **Rockies Express Pipeline (REX)**, operated by Tallgrass. This was the first and main project. The goal: scrape every REX EBB posting (point capacity, segment capacity, notices) after every nomination cycle of every gas day, and show a pipeline balance plus a map of where the constraints are.
2. **Natural Gas Pipeline Company of America (NGPL)**, operated by Kinder Morgan. Built the same way afterward, as a one-time snapshot with a richer dashboard and a custom zoomable map.

The user's points of interest on REX (asked for by name):
- **White River Hub**: loc 42234 (receipt and delivery), segment 100, Meeker.
- **Moultrie**: NGPL/REX Moultrie interconnect, loc 44413, segment 320. On NGPL the same interconnect is loc 44413, a receipt into NGPL, segment 28, zone 09.
- **Lebanon Hub**: pool 44962 plus meters 44418, 44419, 44420, 44472, 44497, segment 370.
- **Clarington Hub Pool**: 45222, plus Monroe County receipts and TETCO 44425, segment 390.
- **TGP Guernsey**: 44423, segment 390.

The recurring REX finding: **Zone 3 westbound (segments 340 to 390, Clarington back to Bainbridge) has run 95 to 100% full every cycle since early December**, and segments W740/W750 likewise.

---

## 2. Status at a glance (as of 12/13/2026)

| | REX | NGPL |
|---|---|---|
| EBB | https://pipeline.tallgrassenergylp.com/ (pipeline id 501) | https://pipeline2.kindermorgan.com (code NGPL, TSP 6931794) |
| Data covered | Points: gas day 11/28 to 12/12 ID1, every cycle. Segments: 12/1 to 12/12 ID1. | Gas days 11/30 to 12/5 all cycles, 12/6 Timely to ID2, 12/7 Timely. |
| Refresh | 3 scheduled runs a day (see 3.7). Last two runs (12/12 10:05 PM, 12/13 1:15 PM CT) were **skipped** because the Mac was not reachable. Missing: 12/12 ID2, ID3; 12/13 all cycles; 12/14 Timely onward. | None. One-time snapshot pulled 12/6. |
| Dashboard | claude.ai "Data" artifact: https://claude.ai/artifact/1wJH8Nvh3oYJk37GS9xaUU | claude.ai "Data" artifact: https://claude.ai/artifact/X8RFwWzks9NSTBv3jY1tWZ |
| Builds reproduce? | Yes. `build.py` re-run on 12/13 gives byte-identical CSVs. | Yes. `build.py` re-run on 12/13 gives byte-identical CSVs. |

---

## 3. The one hard constraint: only a real browser can read these EBBs

This shapes everything else. Read it before trying to automate anything.

- **REX (Tallgrass)** sits behind an Imperva/Incapsula bot challenge. A plain HTTP client (Python `requests`, curl, a cloud scheduler) gets a JavaScript challenge page, not data. This was tested on 12/5 with the host explicitly allowed through the network proxy. **Do not try to bypass the challenge.** A real browser session that has loaded the site passes it, and `fetch()` calls made from inside that tab work normally.
- **NGPL (Kinder Morgan)** is not reachable from cloud scripts at all, and its capacity grids are JavaScript (Infragistics) controls, so even a real browser has to drive the page's own controls.
- The working setup was: the Claude desktop app's built-in browser pane on the user's Mac, driven by Claude through a JavaScript REPL inside an EBB tab. If the Mac is asleep or the Claude app is closed, nothing can be pulled. That is why runs get skipped.
- **Getting data out of the browser**: file downloads from the page (Blob + `<a download>`) were blocked in that setup, and a console printout is capped at roughly 45 to 50K characters. So both collectors print **compact text strings** (one line per record), plus a checksum computed in the page, and the strings are re-assembled and checked outside the browser before building CSVs. If your environment can save a file from the browser, skip the compact strings and save the JSON directly (the REX browser script in `rex/collector/rex_collector_browser.js` already does that).
- Checksum used for REX lines: `h = 0; for each char c: h = (h*31 + c.charCodeAt(0)) >>> 0` (unsigned 32-bit), compared against the same hash computed in Python on the received line.
- Be polite: 0.8 to 1.5 s between requests. All pages used are public informational postings, no login.

---

## 4. REX (Rockies Express, Tallgrass)

### 4.1 EBB pages (all under https://pipeline.tallgrassenergylp.com, pipeline=501)

| What | Path | Form inputs |
|---|---|---|
| Point operationally available capacity | `/Pages/Point.aspx?pipeline=501&type=OA` | gas day, cycle, Receipt or Delivery |
| Segment operationally available capacity | `/Pages/Segment.aspx?pipeline=501&type=OA` | gas day, cycle, Eastbound or Westbound |
| Notices | `/Pages/Notices.aspx?pipeline=501&type=CRIT` (also `NONCRIT`, `PLANNED`) | none |
| Notice text | PDFs under `/EBB Docs/Notices/` (link in each notice row) | |
| Locations | `/Pages/LocData.aspx?pipeline=501` | |
| Unsubscribed capacity | `type=UNSUB` on the point page | |
| Downloads | `/Pages/Downloads.aspx?pipeline=501` | |
| Official system map | `/Content/REX/REX_FERC_Web_Map.pdf` | |

The site is ASP.NET WebForms. To retrieve a grid: GET the page, copy every hidden input (`__VIEWSTATE`, `__EVENTVALIDATION`, etc.) and the `mainContent` text inputs and selects, override the fields below, add `ctl00$mainContent$btnRetrieve=Retrieve`, and POST back to the same URL. The result grid is the table `#mainContent_GridView1`.

Form fields:
- `ctl00$mainContent$tbGasFlow` = gas day as `M/D/YYYY` (no leading zeros)
- `ctl00$mainContent$ddlCycle` = cycle code: **1 Timely, 2 Evening, 3 ID1, 4 ID2, 6 ID3** (there is no 5)
- Points: `ctl00$mainContent$location` = `rbReceipt` or `rbDelivery`
- Segments: `ctl00$mainContent$direction` = `rbEastbound` or `rbWestbound`
- Blank these if present: `tbgasflowend`, `tbsegment`, `tbpoint`, `tbDRN`

Grid columns (0-based cell index; skip the header row; keep rows with at least 9 cells whose cell [1] starts with a digit):
- Point grid: [1] loc, [2] name, [3] bidirectional flag, [4] segment, [5] all-qty-available, [6] design cap, [7] unsubscribed cap, **[8] operating cap, [9] total scheduled qty**, [10] OAC, [11] IT flag, [12] reason, [13] comment.
- Segment grid: [1] segment, [2] description, [3] all-qty-available, [4] design cap, [5] unsubscribed, **[6] operating cap, [7] scheduled qty**, [8] OAC.
- Notice grid: [0] type, [1] subtype, [2] posted, [3] effective, [4] end, [5] notice id, [6] subject.

When REX posts each cycle (Central Clock Time, observed): Timely about 5:00 PM the day before the gas day, Evening about 9:00 PM the day before, ID1 about 1:05 PM, ID2 about 5:38 PM, ID3 about 9:55 PM on the gas day. Some cycles post points before segments (e.g. 12/7 ID1 segments were up before points); one cycle (12/5 ID3) never returned segment data at all.

### 4.2 How a pull works (the method actually used every run)

1. Open a tab on `https://pipeline.tallgrassenergylp.com/Pages/Point.aspx?pipeline=501&type=OA` in a real browser and let it load (this passes the bot check).
2. In that tab, run a fetch loop (same logic as `rex/collector/rex_collector_browser.js`): for each gas day (yesterday, today, tomorrow, Central time) and each cycle not yet pulled, do the GET/POST above for Receipt, Delivery, Eastbound and Westbound, 1.5 s apart. Results go into `window.__rex = {done, log, res: {'M/D/YYYY~cyc': {PR, PD, SE, SW}}, notices}`. A cycle that has not posted yet returns an empty grid: skip it and get it next run.
3. Also pull the CRIT, NONCRIT and PLANNED notice lists and compare notice ids with `rex/data/rex_notices.csv`. For any new notice, read its PDF and write a one-line impact (segments, capacity, dates).
4. Convert each grid into **compact lines** and print them with their hashes:
   - `P M/D/YYYY~cyc idx:sched,idx:sched,...` scheduled Dth per point, only nonzero. `idx` is the row of that point (loc + R/D) in `meta.json["points"]`.
   - `C M/D/YYYY idx:opcap,...` point operating capacity for the gas day.
   - `S M/D/YYYY~cyc~E v1,v2,...` (and `~W`) segment scheduled Dth, in the order of `meta.json["segIds"]["E"]` (45 segments) or `["W"]` (39 segments).
   - `K M/D/YYYY~E c1,c2,...` (and `~W`) segment operating capacity, same order.
5. Save the lines to `rex/data/pMMDD[x].txt` (examples in the zip: `p1206c.txt` to `p1212b.txt`), verify hashes.
6. Merge into the master files and rebuild:
   ```
   cd rex/data
   python3 -I ../collector/merge_pull.py p1213.txt        # updates p.json and meta.json
   mkdir -p out && python3 -I ../collector/build.py && cp out/*.csv .
   ```
   `merge_pull.py` was written for this handoff from the format above and tested: merging all existing pull files into the 12/12 masters reproduces them exactly. `build.py` reads `p.json` and `meta.json` from the current folder and writes into `out/`.
7. Update the dashboard datasets (section 4.6) and append a line to `rex/refresh_log.txt`.
8. Tell the user only if there is a new **critical** notice or a segment at or above 95% of operating capacity.

**New points:** if a grid contains a loc + direction not in `meta.json["points"]`, append it there first as `[loc, name, "R"|"D", bidi "Y"|"N", seg, design_cap]`, then use its new index. Indices must never be reordered, since every `P` and `C` line refers to them.

`rex/collector/rex_collector.py` is the same pulls written in Python (requests + BeautifulSoup, robots.txt check, rate limit). Its parsing was tested only against sample markup. It will be blocked by the bot challenge if run from a script; it is kept as a reference for the form logic and for a future where an approved data feed or a browser-automation runner exists.

### 4.3 Master raw files

- `rex/data/p.json`: `{"M/D/YYYY~cyc": "idx:sched,idx:sched,..."}` for every gas day and cycle pulled (73 cycles as of 12/12 ID1).
- `rex/data/meta.json`:
  - `pulledUtc`: time of last pull.
  - `points`: list of `[loc, name, R/D, bidi, seg, design_cap]` (81 points). Index = position.
  - `lastCap`: `{"M/D/YYYY": "idx:opcap,..."}` point operating capacity by gas day.
  - `segIds`: `{"E": [[seg, description], ...], "W": [...]}`.
  - `S`: `{"M/D/YYYY~cyc~E|W": "v1,v2,..."}` segment scheduled flow.
  - `SC`: `{"M/D/YYYY~E|W": "c1,c2,..."}` segment operating capacity by gas day.

### 4.4 Built CSVs (`rex/data/`)

| File | Columns | Notes |
|---|---|---|
| `rex_point_sched.csv` | gas_day (ISO), cycle, point_key (`loc-R`/`loc-D`), loc, name, dir, zone, sched_dth | One row per nonzero point per cycle. |
| `rex_points.csv` | point_key, loc, name, dir, seg, zone, design_cap, op_cap_12_05_evening, is_pool | The op_cap column keeps its old name but holds the **latest** posted operating capacity. |
| `rex_zone_balance.csv` | gas_day, cycle, zone, zone_order, receipts_dth, deliveries_dth, net_dth | Pools excluded (name contains POOL). |
| `rex_segment_flows.csv` | row_key, gas_day, cycle, direction, seg, description, zone, sched_dth, op_cap_dth | op_cap is blank on days capacity was not pulled; the dashboard then uses the latest capacity. |
| `rex_notices.csv` | notice_id, category, posted, subtype, subject, impact | Hand-maintained; impact is read from the notice PDF. Last new notice: 14348 (12/11). |
| `rex_cycles.csv` | cycle, cycle_order, nom_deadline_cct, confirm_cct, flow_start_cct, bump_rights, ebb_posted_gasday_12_04_cct | Static reference. |

**Zones** are not posted by REX per point; they are grouped by segment number (a best reading of the system, not official): 100 to 120 Z1 Meeker, 130 to 150 Z1 Wamsutter, 160 to 199 Cheyenne Hub, 200s Zone 2, 300s Zone 3, 400s Seneca Lateral, 500+ (600 to 750) Overthrust lease.

### 4.5 Refresh schedule

Three scheduled tasks in the user's Claude project, all America/Chicago, each set to wake the REX thread's session, which then drives the Mac's browser pane:

| Task | Time (CT) | Picks up |
|---|---|---|
| REX refresh after ID1 | 1:15 PM daily | today's ID1 (and anything missed) |
| REX refresh after ID2 and Timely | 5:50 PM daily | today's ID2, tomorrow's Timely |
| REX refresh after ID3 and Evening | 10:05 PM daily | today's ID3, tomorrow's Evening |

Rules the runs follow: pull every cycle posted since the last pull for today and tomorrow; if the Mac or browser is unreachable, skip quietly and post a one-line note only after two misses in a row; post a short message only for a new critical notice or a segment at or above 95%.

Reliability so far (see `rex/refresh_log.txt`): about half the runs since 12/5 were skipped because the Mac was asleep or the app closed. When a gap spans more than "yesterday/today/tomorrow", the catch-up run must be told the exact gas days to pull. **Right now the gap is 12/12 ID2 through 12/13 ID1 and later.**

If you take over refreshing: the cycle times above, plus a requirement for a real logged-in-ish browser session, are what matter. Any always-on machine running a browser automation tool (Playwright/Puppeteer with a headed browser) that executes the fetch loop inside a loaded EBB tab would remove the Mac dependency, subject to Tallgrass's site terms.

### 4.6 REX dashboard

https://claude.ai/artifact/1wJH8Nvh3oYJk37GS9xaUU (a claude.ai "Data" type artifact, private to the user). It is not a standalone web page: the page markup lives in `rex/dashboard_index.html` and calls the host's `dash.data('<id>')` API to load six datasets, each a fixed CSV upload:

| Dataset id | CSV |
|---|---|
| point_sched | rex_point_sched.csv |
| points | rex_points.csv |
| zone_balance | rex_zone_balance.csv |
| segment_flows | rex_segment_flows.csv |
| notices | rex_notices.csv |
| cycles | rex_cycles.csv |

Refreshing it means uploading each new CSV and pointing the dataset's `source.url` at it, with a new `updated.at`. If you rebuild the dashboard elsewhere, `dashboard_index.html` is a full spec of the layout, calculations and colors (d3-based), and the CSVs are all it needs.

Sections, top to bottom:
1. Title, headline finding, gas day / cycle pickers, KPI row.
2. **REX system map**: Meeker to Clarington on approximate real positions, 12 compressor stations (Meeker and Wamsutter stations placed from public maps, since the EBB doesn't name them), every meter as a dot sized by scheduled volume, eastbound and westbound flow per segment, red halo at 90%+. The five hubs above are ringed and labeled.
3. **Current balance on the REX system map**: the official REX FERC map (PDF rendered at 90 dpi and cropped) with each segment traced by hand and colored by utilization: green under 85%, amber 85 to 95%, red 95% or more, grey no flow; band width = square root of flow; arrows for direction; hub boxes with receipts and deliveries; zone strip. The base image is an asset uploaded to the dashboard; the tracing work files were not kept, so to rebuild it, render the PDF and re-trace.
4. **White River Hub to Clarington**: hub-to-hub strip with the tightest segment in each direction between each pair.
5. Zone balance; mainline deliveries every cycle this week; throughput by meter (receipts, deliveries); constraints (segments near full); notices; NAESB cycle timeline.

Utilization uses the operating capacity of the same gas day where it was pulled, otherwise the latest available.

### 4.7 REX known issues

- 12/5 ID3 has no segment data (the EBB returned none).
- Segment flows start 12/1; points start 11/28.
- Zone grouping and compressor positions are estimates.
- Notices CSV impacts are hand-written summaries; always check the PDF.
- The latest critical notice in the data: **14344 (12/10), December maintenance update #3**: Washington Court House segment 380 east-to-west limited to 3,008 MDth/d on 12/15; Chandlersville segment 380 E-to-W 3,086 (12/10), 3,082 (12/14), 3,008 (12/15), 3,055 (12/16); Julesburg segment 240 W-to-E 931 MDth/d 12/21 to 12/23. With roughly 3,078 MDth/d scheduled westbound through 340 to 390, the 12/15 cap implies about 70 MDth/d coming off; secondary firm and IT at risk.

---

## 5. NGPL (Natural Gas Pipeline Co. of America, Kinder Morgan)

### 5.1 EBB pages (host https://pipeline2.kindermorgan.com, `?code=NGPL`)

| What | Path |
|---|---|
| Point capacity | `/Capacity/OpAvailPoint.aspx?code=NGPL` |
| Segment capacity | `/Capacity/OpAvailSegment.aspx?code=NGPL` |
| Storage capacity | `/Capacity/OpAvailStorage.aspx?code=NGPL` |
| Notices | `/Notices/Notices.aspx?type=C&code=NGPL` (C critical, N non-critical, P planned) |
| Notice detail | `/Notices/NoticeDetail.aspx?code=NGPL&notc_nbr=<N>` |
| Location data | Location Data Download. Use the **Excel** export (all ~727 rows); the CSV export is capped at 400 rows. |
| System map | NGPL Segment/LOC Map PDF (7/15/2026 edition) on the EBB. |

NGPL posting times (Central): Timely about 4:45 PM and Evening about 8:45 PM the day before; ID1 about 12:45 PM, ID2 about 5:15 PM, ID3 about 9:46 PM on the gas day.

The daily critical notice "CURRENT PIPELINE CONDITIONS" lists segment % MDQ restrictions and storage injection/withdrawal limits; it is the best single summary of constraints.

### 5.2 How a pull works

`ngpl/collector/ngpl_collector_browser.js`, run inside a loaded capacity page:

1. Set the date through the Infragistics client API: `$find('WebSplitter1_tmpl1_ContentPlaceHolder1_dtePickerBegin').set_value(new Date(...))`.
2. Set the cycle: `$find('..._ddlCycleDD').selectItemByIndex(i, true, true)`. Dropdown index: **0 Best Available, 1 Timely, 2 Evening, 3 ID1, 4 ID2, 5 ID3**.
3. Points page only: check `rbReceipt` or `rbDelivery`.
4. Click the real Retrieve button and wait for `__VIEWSTATE` to change (an async postback). Replaying Retrieve with fetch alone does **not** change the date and silently returns the previous data.
5. POST the form again with `ctl00$hdnIsDownload=true` and the `btnDownload` event target. The response is an .xlsx, which the script unzips and parses in the page (`DecompressionStream('deflate-raw')`, sharedStrings + sheet1).
6. Usage: `await NGPL.pull('2026-12-06', 3, 'R')` returns rows (row 0 is a meta line, row 1 the header).

Export columns. Points: Loc, Loc Name, Loc Zn, Loc (Segment), Design Capacity, Operating Capacity, Total Scheduled Quantity, OAC, IT, Flow Ind, All Qty Avail, Qty Reason. Segments: Loc (Segment), Name, Loc Zn, Design, Operating Capacity, Scheduled, OAC, IT, Flow Ind (TD1/TD2 = the two flow directions). Storage: single system location 47422 (injection cap 1.0 MMDth/d, withdrawal cap 2.0 MMDth/d).

Drive the loop from outside the page (one call per pull) rather than an in-page loop: in a hidden/background tab, timers are throttled (about 25 s per pull vs 7 s).

### 5.3 Raw files (`ngpl/data/raw/`) and build

Compact strings moved out of the browser with checksums. Base-36 is used for numbers to save space.

| File | Format |
|---|---|
| `points.psv` | `loc|name|zone|seg|R/D|design|op_cap|flow_ind`, row order = point index |
| `points_extra.psv` | points first seen after the original pull, same columns |
| `sched_delta.txt` | `gasday~cycle=idx:sched36,...`. Timely lists every nonzero point; later cycles list only points that changed vs the previous cycle of that gas day. NGPL cycle numbers here: 1 Timely, 2 Evening, 3 ID1, 4 ID2, 5 ID3. |
| `id2_points.txt` | 12/6 ID2, pulled separately: `locD:sched36:op36:design36` for every nonzero point |
| `segments.psv` | `seg|name|TD1/TD2|design`, row order = segment row index |
| `seg_flows.txt` | `gasday~cycle=op36:sched36,...` one pair per segment row |
| `seg_id2.txt` | 12/6 ID2 segments: `seg|name|TD|op|sched` |
| `storage.txt`, `storage_id2.txt` | `gasday~cycle=inj:wd` |
| `locations.txt`, `locations2.txt` | Location Data Download: first lines are `N:` (party names) and `C:` (county names) dictionaries joined by `~`; then `loc|dir|county36|state|type|seg|party36` |
| `opcap_line.txt` | point operating capacity where it differs from design (same in every cycle pulled) |

Build: `cd ngpl/collector && python3 -I build.py` (writes all CSVs into `ngpl/data/`).

### 5.4 Built CSVs (`ngpl/data/`)

| File | Columns |
|---|---|
| `ngpl_points.csv` (251 scheduled points) | point_key, loc, name, dir, zone_code, zone, seg, line, design_cap, op_cap_latest, flow_ind, loc_type, type_label, counterparty, county, state |
| `ngpl_locations.csv` (676 active locations) | loc, dir_flo, county, state, loc_type, type_label, seg, counterparty |
| `ngpl_point_sched.csv` | gas_day, cycle, point_key, loc, name, dir, zone, seg, sched_dth, chg_dth (vs previous cycle), util_pct (of op cap) |
| `ngpl_zone_balance.csv` | gas_day, cycle, zone, zone_order, receipts_dth, deliveries_dth, net_dth (plus a "Storage (system)" row, order 10: receipts = withdrawal, deliveries = injection) |
| `ngpl_type_balance.csv` | gas_day, cycle, point_type, receipts_dth, deliveries_dth, net_dth |
| `ngpl_party_balance.csv` | gas_day, cycle, counterparty, point_type, points, receipts_dth, deliveries_dth, net_dth (interconnects, LNG and storage only) |
| `ngpl_segment_flows.csv` | gas_day, cycle, seg, line, description, flow_dir, design_cap, op_cap, sched_dth, oac_dth, util_pct |
| `ngpl_storage.csv` | gas_day, cycle, injection_dth, withdrawal_dth, net_withdrawal_dth, inj_cap, wd_cap |
| `ngpl_notices.csv` | notice_id, category, type, posted, effective, end, subject, impact |
| `ngpl_cycles.csv` | NAESB deadlines and NGPL posting times |
| `ngpl_segments.csv` | hand-made reference: seg, line, zone_guess, area, example_points (zones partly guessed) |

Location type codes: LDC utility, INT pipeline interconnect, EGN power plant, VIR citygate/virtual (CDP), PPT pooling point, STR storage, WHD wellhead, PLT processing plant, GTH gathering, LNG export, RNG renewable gas, END end user, OTH other.

### 5.5 NGPL reference facts

- Rate zones (EBB "Loc Zn"): 01 Permian, 02 Midcontinent, 03 TexOk, 04 South Texas, 05 Louisiana, 06 Market Delivery, 07 Amarillo Mainline, 08 Gulf Coast Mainline, 09 Iowa-Illinois.
- Segments by line (our reading of names and the map): Amarillo line 3 to 14 (7 and 9 Permian; 8 north of CS 167); A/G line 1, 2, 15 to 17; Gulf Coast line 18, 20 to 22, 25 to 28; Louisiana line 23, 24; Market 29 to 40.
- Pools: Permian 25077, TexOk 10560.
- Segment 7 (Indian Basin lateral, CS 167) was closed (op cap 1) the whole window 11/30 to 12/7. Compressor station 167/168 outages in early December.
- Point operating capacity did not change in any cycle 11/30 to 12/7; only segment capacity moved.
- Supply (receipts + storage withdrawal) minus deliveries ranges -608K to +158K Dth/d, median about -194K. It is a residual (line pack, fuel, LAUF, quantities not posted at points), not a data error.

### 5.6 NGPL dashboard

https://claude.ai/artifact/X8RFwWzks9NSTBv3jY1tWZ (claude.ai "Data" artifact). Markup in `ngpl/dashboard_index.html`. Datasets: zone_balance, point_sched, points, segment_flows, storage, notices, cycles, type_balance, party_balance, plus a calculated `cycle_totals`. Sections: NGPL system map; segments south to north on each line; zone balance; every cycle in the window; constraints this cycle; balance by point type; biggest changes from the cycle before; interconnects/LNG/storage by operator; receipt points; delivery points; critical notices; nomination cycles. A collapsed "Reference" section overlays the balance on the official KM segment map (same 85/95% colors as REX; segment lines hand-traced in image pixels and drawn in the TD1 direction, which is a guess).

### 5.7 NGPL map ("NGPL system map")

Our own zoomable map (d3 `geoConicConformal` + `d3.zoom`): real state and county lines, segment routes fitted from NGPL's Segment/LOC map plus the counties of each segment's meters, one pin per meter, storage fields and compressor stations. Geometry is one file, `ngpl/map/ngpl_geo.json` (keys: states, counties, nation, seg, mkt, pins, stor, cs), uploaded to the dashboard as an asset.

Rebuild pipeline (`ngpl/map/`, needs Python numpy and Node with `d3`, `topojson-client`, `topojson-simplify`, `us-atlas`):
1. `node cent.mjs` makes `counties.json` (county centroids from us-atlas).
2. `geom.py` holds the hand-traced segment polylines in map-image pixels (`SEG`) and label boxes come from `boxes.py`.
3. `python3 fit2.py` fits a quadratic pixel-to-lon/lat transform from 9 control points plus each segment's meter counties (median error about 0.1 degree), writes `segll.json`. (`fit.py` is the earlier version.)
4. `python3 pins.py` snaps each location to the nearest point on its segment near its county centroid (falls back to county centroid), builds market spokes, storage and compressor positions, writes `geo_core.json`.
5. `node base.mjs` merges simplified states/counties with `geo_core.json` into `ngpl_geo.json`.
6. `test.mjs` renders the dashboard markup in jsdom against the CSVs as a smoke test.
Previews: `ngpl_system_map_preview.png`, `ngpl_overlay_preview_12-06_ID2.png`; base image of the KM map: `ngpl_segment_map.jpg`.

---

## 6. Open items and suggested next steps

1. **REX catch-up**: pull 12/12 ID2 and ID3, 12/13 Timely through ID3, and onward; check for new notices since 14348 (12/11). Watch 12/14 to 12/16 for the segment 380 maintenance caps in notice 14344.
2. **Remove the Mac dependency** for REX refreshes (section 4.5). This is the main reliability problem: roughly half the scheduled runs were skipped.
3. **NGPL has no refresh** at all; the data stops at 12/7 Timely. If it should refresh like REX, schedule pulls shortly after each NGPL posting time (5.1) and append to the raw files, or switch the raw format to full lists per cycle to simplify.
4. Optional cleanup: rename REX `op_cap_12_05_evening` to `op_cap_latest`; save REX overlay tracing coordinates to a file (they were not kept).
5. A related, separate study aid (Midwest points and constraints flashcards) exists in `study/` in the project; it is not part of these dashboards.

---

## 7. File inventory (all in the zip, same paths)

```
HANDOFF.md                         this file
rex/README.md                      short REX file guide
rex/refresh_log.txt                every scheduled run since 12/5 and what it got
rex/dashboard_index.html           REX dashboard markup (Data-type page, uses dash.data)
rex/collector/rex_collector_browser.js   in-browser pull, saves a JSON file
rex/collector/rex_collector.py     Python version of the same pulls (reference; blocked by bot check)
rex/collector/merge_pull.py        merges compact pull files into p.json/meta.json
rex/collector/build.py             p.json + meta.json -> out/*.csv
rex/collector/README_refresh.txt   short notes on the scheduled in-page pull
rex/data/p.json, meta.json         master raw data
rex/data/p12*.txt                  compact pull files from each run
rex/data/rex_*.csv                 built datasets
ngpl/README.md                     short NGPL file guide
ngpl/dashboard_index.html          NGPL dashboard markup
ngpl/collector/ngpl_collector_browser.js  in-browser pull (Infragistics + xlsx export)
ngpl/collector/build.py            data/raw -> data/*.csv
ngpl/data/raw/*                    compact raw pulls
ngpl/data/ngpl_*.csv               built datasets
ngpl/map/*                         map geometry, fitting scripts, previews
```

## 8. Glossary

- **Gas day**: 9:00 AM to 9:00 AM Central.
- **NAESB cycles** (nom deadline / confirm / flow start, Central): Timely 1:00 PM / 4:30 PM day before / 9:00 AM gas day; Evening 6:00 PM / 8:30 PM day before / 9:00 AM; ID1 10:00 AM / 12:30 PM / 2:00 PM; ID2 2:30 PM / 5:00 PM / 6:00 PM; ID3 7:00 PM / 9:30 PM / 10:00 PM. All but ID3 can bump IT; ID3 has no bumping.
- **Op cap / OAC**: operating capacity / operationally available capacity (op cap minus scheduled).
- **Dth / MDth**: dekatherms / thousand dekatherms.
- **R/D**: receipt into the pipeline / delivery out of it.
- **TD1/TD2** (NGPL): the two flow directions on a segment.

## Update 12/13/2026: 90-day history
Tallgrass keeps only ~90 days online. rex/data/hist_*.txt + rex/collector/hist.py build rex_history.csv (daily final-cycle flow at key meters and compressor segments since 9/15/2026). build.py now runs hist.py. See rex/README.md.
