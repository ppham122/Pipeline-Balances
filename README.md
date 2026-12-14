# Henry Hub balance

Open Henry Hub.html directly in a browser. It embeds its own data. Select Latest for the newest schedule or use the opening date for the most recent published delivery quote in the file. Click a connection and switch to net to see the offset between directions. The price calculator uses a hypothetical comparison price.

## Rebuild or update

From this directory, run `python3 build.py` to rebuild the dashboard, balance.csv and meters.csv from local files. Python 3.9+ is sufficient on macOS. To update first, run `python3 fetch.py` to request the past seven days and EIA history, or `python3 fetch.py 2026-12-13 31` for an explicit end date and day count. Then rebuild. Check console output for missed dates. There is no background job.

The fetcher keeps one posting per day, skips archived Intraday 3 dates, and can replace earlier cycles. Archive raw files separately if you want to retain revisions. NGPL is a fixed extract of 3592-D from ngpl/data/ngpl_point_sched.csv in the supplied zip. The dashboard compares only matching cycles. The parser checks effective dates and expects 21 HH rows. Review meter changes if this check fails.

## Interpretation

Sabine R is into Sabine. D is out. Sum each direction separately for locations with standalone HH in the name. The difference is scheduled net receipts at those connections. Add the net of all other posted locations to get the system residual. Schedules cannot trace an individual molecule or determine the reason for that residual. The chart uses MDth, thousands of Dth. All volume CSV fields use Dth for the indicated gas day. The three price views separate delivery quotes, inferred packages and observation dates.

## Cash pricing

- **Delivery quotes only** uses the Louisiana natural gas row of [EIA Today in Energy](https://www.eia.gov/todayinenergy/prices.php). Its regional key identifies Henry Hub and the source is SNL Energy. The date is the delivery day printed on the report. This rolling page changes on business days. The December 9 and 10 entries came from indexed copies of the dated pages, and December 11 from the live report. These are distinct from the Platts Gas Daily midpoint.
- **Delivery + labeled proxies** also maps earlier [EIA history](https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm) observations as if they were next-day trade prices. The dates are assumptions, not certified delivery periods. Friday covers Saturday through Monday. The [Thanksgiving schedule](https://www.spglobal.com/energy/en/pricing-benchmarks/our-methodology/subscriber-notes/112026-north-american-natural-gas-trading-schedule-during-thanksgiving-holiday) maps November 25 to November 26–30. This proxy calendar is bounded to November 13–December 14, 2026. A missing quote never extends the previous package.
- **EIA observation date** retains the original historical series on its published dates. In balance.csv, spot_usd_mmbtu retains this meaning. delivery_cash_usd_mmbtu and proxy_usd_mmbtu are mutually exclusive. Use price_status and the package dates for audit.

Run `python3 cash.py` on each publication day to append the dated EIA quote to cash.csv, then `python3 build.py`. The existing fetch.py also invokes this capture. It cannot recover missed editions from the rolling page. There is no scheduler. For a specific contractual index, use the named publisher and explicit flow dates. Local entries are session-only and never written to the repository. Do not use futures settlements as cash.

Raw Sabine links are in meters.csv. Daily spot series https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm

# Rockies Express (REX) and NGPL models

| Folder | What it is |
|---|---|
| `rex/` | Rockies Express (Tallgrass EBB): browser collector, build scripts, parsed CSVs, 90-day history, dashboard page |
| `ngpl/` | NGPL (Kinder Morgan EBB): browser collector, build script, CSVs, raw pulls, segment map geometry, dashboard page |
| `study/` | Midwest points and constraints review page and its geo data |
| `HANDOFF.md` | Full technical handoff for both pipes: data sources, scraping method, file formats, how to refresh |

Start with `HANDOFF.md`, then each folder's `README.md`.

`main` is the live copy. Each update goes on its own branch and is merged only after review.
