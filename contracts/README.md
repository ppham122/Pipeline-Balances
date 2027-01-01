# REX and NGPL deal tracker

Two views of the same pipes: **deals picked up** (every firm deal and capacity release, daily and term: who, from, to, volume, dates, price) and **capacity dropping off** (below). Checked once a day.

## Deals picked up

`data/deals.csv` has one row per posting since October 4, 2026, built by `deals.py`. `data/checks.csv` lists the days checked.

- `type`: Firm (from the pipe), Release (one shipper to another), Asset manager (release, nearly always posted at $0), Retail choice (utility program releases, grouped by posting day and path).
- `length`: Daily is 7 days or less, Month is 31 or less, Term is longer.
- `rate_month` is the reservation rate on the start date. `rate_day` divides it by the days in the month for deals inside one calendar month (that turns REX one-day deals into whole cents), otherwise by 365/12.
- `basis`: Max rate, Discounted, Negotiated, Above or Below max (releases). NGPL posts its maximum rate unless Exhibit D shows a discount or negotiated rate, so "Max rate" there is what the posting says.
- `total_usd` is an estimate: rate times volume over the term, reservation only. Blank on amended deals.
- `first_seen` is the check that found the deal.

### Daily check

1. In a normal browser open REX `TransFT.aspx?pipeline=501` and run `collector/daily_rex.js`. Open NGPL `Transactional.aspx` with `type=Firm`, then `type=CapRel`, and run `collector/daily_ngpl.js` on each. Set `FROM` to 4 days back, or to the last successful check if that is longer ago. If a robot check appears, a person clears it.
2. Save the lines in `raw/daily/YYYY-MM-DD.txt`, starting with `ok|RF,RR,NF,NR` (list only the sources that were read). Compare the hashes printed by the collector. A rate marked `READ:` needs a person to read the terms and replace it with the number.
3. Run `python3 contracts/deals.py`. It rebuilds both views and prints how many deals are new. Overlapping days do not create duplicates.
4. Upload the four CSVs to the dashboard; `publish_docs.py` writes its dataset records.

# Capacity drop-offs

Which firm contracts reach the end of their term on Rockies Express and NGPL, for which shipper, how much, on which path, and whether the same shipper renewed or someone else signed the path.

| File | What it is |
|---|---|
| `data/dropoffs.csv` | One row per contract end since October 1, 2026. Start here |
| `data/contracts.csv` | The full contract book: 505 contracts from the indexes plus every firm deal posted since |
| `data/rex_rates.csv` | Rates on each new or amended firm REX deal |
| `raw/` | The EBB data as pulled, in a compact text form |
| `collector/contracts_collector_browser.js` | Pulls the raw data from a browser tab on each EBB |
| `build.py` | Rebuilds `data/` from `raw/`. `python3 contracts/build.py [as-of date]` |
| `dashboard/index.html` | Page of the drop-off dashboard (needs its host for the `dash` helper) |

## Sources

1. **Index of Customers.** Each pipe lists every firm contract once a quarter: shipper, contract number, term, quantity, points.
2. **Firm Transactional Reporting.** New, amended and renewed firm deals, posted daily and kept about 90 days.

Index plus transactions since = today's contract book.

## Columns worth knowing

- `status`: Coming up (still running), Renewed, Renewed in part, Path sold to others, Partly replaced, No match posted, Extended, Unclear, Storage contract, Short-term deal (under 25 days), Zero quantity.
- `kept_by_shipper`, `to_other_shippers`, `unreplaced` split an expired quantity. They add up to `qty`.
- `qty` is Dth/d, except NSS storage, which is Dth stored (`unit`). Never add the two.

A new deal counts as a replacement when it is on the same pipe, shares a receipt and a delivery point, lasts at least 25 days and starts within 3 days of the expiry. The same shipper has first claim, and no quantity is used twice. The pipes do not link the deals, so this is an inference.

## Limits

- Both pipes post a renewal only about when its term starts. "Coming up" does not mean the shipper is leaving.
- NGPL postings of October 1 to 3, 2026 had already left the 90-day window.
- NGPL's site refuses to open three Ameren Missouri postings (162089, 161246, 161244), so contracts 156825, 156826 and 156827 (60,000 Dth/d, ended October 31) are Unclear. That rule is hard-coded in `build.py`.
- REX lists the quantity in effect on the index date, so three seasonal contracts show zero.
- Three REX contracts run past their primary term (950015, 553077-01, 553077-03) and are not counted as drop-offs.
- Capacity releases are not counted in the drop-off view. Path groupings on REX are ours.

## Refresh

1. In a normal browser, open the pages named at the top of the collector and run its four functions. Start the transactions at the index date, or 90 days back if that is later. If a robot check appears, a person clears it.
2. Save the text in `raw/` under the same name pattern with the new dates. `build.py` takes the newest of each.
3. Run `build.py`. It stops on a point that is not yet in `ngpl/data/ngpl_points.csv`, `raw/ngpl_points_extra.txt` or `raw/rex_points.txt`: add it there.

## Checks done on January 1, 2027

Deals picked up: 61 REX firm postings, 186 REX releases, 107 NGPL firm postings and 99 NGPL releases matched the browser by checksum. Running the daily collectors for December 28 to January 1 gave the same deals again, with no duplicates.

Contract totals equal the index files: REX 6,159,875 Dth/d on 122 contracts. NGPL FTS 9,169,815, FTSG 48,295, DSS 1,348,636 Dth/d and NSS 211,661,475 Dth on 383 contracts. Re-running the collector code in the browser (the NGPL index step pasted by hand, not as the whole file) gave the same REX index, the same 20 REX deals since December 15, the same NGPL index and the same 41 NGPL deals since November 30.
