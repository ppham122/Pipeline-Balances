# Henry Hub balance

Open Henry Hub.html directly in a browser. It embeds its own data. Select Latest for the newest schedule or use the opening date for the most recent matched EIA quote. Click a connection and switch to net to see the offset between directions. The price calculator uses a hypothetical comparison price.

## Rebuild or update

From this directory, run `python3 build.py` to rebuild the dashboard, balance.csv and meters.csv from local files. Python 3.9+ is sufficient on macOS. To update first, run `python3 fetch.py` to request the past seven days and EIA history, or `python3 fetch.py 2026-12-13 31` for an explicit end date and day count. Then rebuild. Check console output for missed dates. There is no background job.

The fetcher keeps one posting per day, skips archived Intraday 3 dates, and can replace earlier cycles. Archive raw files separately if you want to retain revisions. NGPL is a fixed extract of 3592-D from ngpl/data/ngpl_point_sched.csv in the supplied zip. The dashboard compares only matching cycles. The parser checks effective dates and expects 21 HH rows. Review meter changes if this check fails.

## Interpretation

Sabine R is into Sabine. D is out. Sum each direction separately for locations with standalone HH in the name. The difference is scheduled net receipts at those connections. Add the net of all other posted locations to get the system residual. Schedules cannot trace an individual molecule or determine the reason for that residual. The chart uses MDth, thousands of Dth. All volume CSV fields use Dth for the indicated gas day. Blank prices mean no observation. The EIA series is aligned by calendar date with no delivery strip adjustment.

Raw Sabine links are in meters.csv. Daily spot series https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm
