# Henry Hub balance

Open Henry Hub.html directly in a browser. It embeds its own data. Select Latest for the newest schedule or use the opening date for the most recent published delivery quote in the file. Click a connection and switch to net to see the offset between directions. The price calculator uses a hypothetical comparison price.

## Automatic updates

[Henry Hub daily refresh](https://github.com/ppham122/Pipeline-Balances/actions/workflows/henry-hub.yml) runs daily at 10:37 a.m. and 10:37 p.m. America/Chicago on main. Use **Run workflow** on main for a manual retry. The same refresh runs locally with `python3 daily.py`.

The job checks the last seven Central gas days for missing or unfinished Sabine postings, captures the dated EIA/SNL report and checks the EIA observation history. The dashboard opens on the latest matched delivery quote. Select **Latest** for the newest gas day. Weekends and holidays can lack an EIA quote.

The bot only commits changed data and rebuilt outputs to main. A failed source keeps its prior data while other validated updates can publish. Check red runs for errors, including changes to the meter roster. No personal access token is required. The job does not update the REX and NGPL archives.

## Rebuild or update

From this directory, run `python3 build.py` to rebuild the dashboard, balance.csv and meters.csv from local files. Python 3.9+ is sufficient on macOS. To update first, run `python3 fetch.py` to request the past seven days and EIA history, or `python3 fetch.py 2026-12-13 31` for an explicit end date and day count. Then rebuild. Check console output for missed dates. GitHub Actions handles the scheduled refresh described below.

The fetcher keeps one posting per day, skips archived Intraday 3 dates, and can replace earlier cycles. Archive raw files separately if you want to retain revisions. The pipeline workflow refreshes meter 3592-D from ngpl/data/ngpl_point_sched.csv. The dashboard compares only matching cycles. The parser checks effective dates and expects 21 HH rows. Review meter changes if this check fails.

## Interpretation

Sabine R is into Sabine. D is out. Sum each direction separately for locations with standalone HH in the name. The difference is scheduled net receipts at those connections. Add the net of all other posted locations to get the system residual. Schedules cannot trace an individual molecule or determine the reason for that residual. The chart uses MDth, thousands of Dth. All volume CSV fields use Dth for the indicated gas day. The three price views separate delivery quotes, inferred packages and observation dates.

## Cash pricing

- **Delivery quotes only** uses the Louisiana natural gas row of [EIA Today in Energy](https://www.eia.gov/todayinenergy/prices.php). Its regional key identifies Henry Hub and the source is SNL Energy. The date is the delivery day printed on the report. This rolling page changes on business days. The December 9 and 10 entries came from indexed copies of the dated pages, and December 11 from the live report. These are distinct from the Platts Gas Daily midpoint.
- **Delivery + labeled proxies** also maps earlier [EIA history](https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm) observations as if they were next-day trade prices. The dates are assumptions, not certified delivery periods. Friday covers Saturday through Monday. The [Thanksgiving schedule](https://www.spglobal.com/energy/en/pricing-benchmarks/our-methodology/subscriber-notes/112026-north-american-natural-gas-trading-schedule-during-thanksgiving-holiday) maps November 25 to November 26–30. This proxy calendar is bounded to November 13–December 14, 2026. A missing quote never extends the previous package.
- **EIA observation date** retains the original historical series on its published dates. In balance.csv, spot_usd_mmbtu retains this meaning. delivery_cash_usd_mmbtu and proxy_usd_mmbtu are mutually exclusive. Use price_status and the package dates for audit.

Run `python3 cash.py` on each publication day to append the dated EIA quote to cash.csv, then `python3 build.py`. The existing fetch.py also invokes this capture. It cannot recover missed editions from the rolling page. The daily workflow runs this capture automatically. For a specific contractual index, use the named publisher and explicit flow dates. Local entries are session-only and never written to the repository. Do not use futures settlements as cash.

Raw Sabine links are in meters.csv. Daily spot series https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm

# Rockies Express (REX) and NGPL models

| Folder | What it is |
|---|---|
| `rex/` | Rockies Express (Tallgrass EBB): browser collector, build scripts, parsed CSVs, 90-day history, dashboard page |
| `ngpl/` | NGPL (Kinder Morgan EBB): browser collector, build script, CSVs, raw pulls, segment map geometry, dashboard page |
| `contracts/` | REX and NGPL deal tracker: who picks up capacity, from where to where, volume, dates and price (checked daily), plus whose contracts drop off and who replaced them |
| `study/` | Midwest points and constraints review page and its geo data |
| `HANDOFF.md` | Full technical handoff for both pipes: data sources, scraping method, file formats, how to refresh |

Start with `HANDOFF.md`, then each folder's `README.md`.

`main` is the live copy. Each update goes on its own branch and is merged only after review.

## REX, NGPL and Muse

[Cycle refresh](https://github.com/ppham122/Pipeline-Balances/actions/workflows/pipelines.yml) checks the public browser reports at 13:24, 17:24, 18:24, 21:24 and 22:24 Chicago time with six additional retry windows. It attempts up to eight missing cycles per pipeline per run in the trailing two weeks, including tomorrow's posted schedules. A red run can publish valid cycles while others remain outstanding. Run workflow on main retries gaps. Existing posted cycles are skipped, so later revisions require a separate recheck. Notices are outside this job.

For consistent Muse reads, resolve main once and use that SHA for all files. Keep using rex/data/rex_zone_balance.csv and ngpl/data/ngpl_zone_balance.csv for zones. The additional files are

- [daily_cycles.csv](daily_cycles.csv) with one row per pipeline, gas day and cycle. Receipts minus deliveries includes NGPL net storage and excludes REX pools. Compare the same cycle yesterday using the dod columns. Prior cycle follows Timely, Evening, ID1, ID2, ID3, then next-day Timely. Missing comparisons are blank.
- [interconnects.csv](interconnects.csv) with upstream less downstream scheduled Dth at equal gas day and cycle. Unpaired rows lack a comparable posting. Henry Hub compares NGPL 3592-D with Sabine 44949 receipts less deliveries. Sabine keeps only its latest cycle per day. Never sum cycles to obtain a daily quantity. Use ID3 for completed days and label earlier cycles provisional.
- [postings.json](postings.json) with capture and source times where available. Numeric suffixes 1 through 5 follow the cycle sequence above. REX uses 6 internally for ID3.

### Moultrie investigation

Direct rechecks of [Tallgrass](https://pipeline.tallgrassenergylp.com/Pages/Point.aspx?pipeline=501&type=OA) delivery 44413 and [NGPL](https://pipeline2.kindermorgan.com/Capacity/OpAvailPoint.aspx?code=NGPL) receipt 44413 confirmed 854,938 Dth on both sides November 30 ID2. At ID3 NGPL posted 692,300 at 21:46 Central and REX posted 631,009 at 21:55:32. The reductions differed by 61,291 Dth. Both showed 1,750,000 operating capacity. December 13 Evening showed a 44,270 Dth gap that closed at ID1. The gap can occur before intraday scheduling and can persist through ID3. These are differences between published schedules. Posting order alone cannot establish whether confirmations, revisions or accounting caused them. Request both operators' confirmation histories for those cycles to determine why. Retain both values.

Run python3 audit_balances.py to verify raw rebuilds and regenerate the comparison files offline.
