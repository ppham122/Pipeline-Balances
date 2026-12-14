"""Keep delivery-day Henry Hub observations distinct from calendar proxies."""
import csv
import datetime as dt
from decimal import Decimal
from pathlib import Path
import re
import subprocess

DAILY = 'https://www.eia.gov/todayinenergy/prices.php'
BOOK = Path('cash.csv')
DAY = dt.timedelta(days=1)


def load(path=BOOK):
    quotes = {}
    with path.open(newline='') as stream:
        for row in csv.DictReader(stream):
            d = dt.date.fromisoformat(row['delivery_day'])
            if d in quotes or not Decimal(row['usd_mmbtu']).is_finite():
                raise ValueError(f'Invalid or duplicate delivery day {d}')
            quotes[d] = row
    return quotes


def parse_daily(page):
    text = ' '.join(re.sub('<[^>]+>', ' ', page).split())
    if not re.search(r'Louisiana Henry Hub\b', text) or 'SNL Energy' not in text:
        raise ValueError('Check regional hub definitions')
    stamp = re.search(r'<span class="date">([^<]+)</span>', page)
    if not stamp:
        raise ValueError('Missing report date')
    date = dt.datetime.strptime(stamp[1], '%B %d, %Y').date()
    table = text.partition('Select Spot Prices for Delivery Today')[2]
    if not re.search('Region Natural Gas.*?Electricity', table[:350]):
        raise ValueError('Check daily table layout')
    # Require the first price cell. Never skip an NA to read a percent or power price.
    section = page.split('Select Spot Prices for Delivery Today', 1)[1].split('</table>', 1)[0]
    values = re.findall(r'<td[^>]*>\s*Louisiana\s*</td>\s*<td[^>]*>\s*(-?\d+\.\d+)\s*</td>', section)
    if len(values) != 1:
        raise ValueError('No unique Henry Hub delivery price')
    return date, values[0]


def refresh():
    page = subprocess.check_output(['curl', '-fsSL', '--max-time', '25', DAILY])
    d, value = parse_daily(page.decode('latin1'))
    quotes = load()
    if d in quotes:
        if Decimal(quotes[d]['usd_mmbtu']) != Decimal(value):
            raise ValueError(f'Check EIA revision for {d} before overwriting')
    else:
        quotes[d] = dict(delivery_day=str(d), usd_mmbtu=value, source=DAILY,
                         record=f'{d} EIA daily edition - Louisiana gas')
        tmp = BOOK.with_suffix('.tmp')
        with tmp.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(quotes[d]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(quotes[k] for k in sorted(quotes))
        tmp.replace(BOOK)
    print('EIA / SNL delivery', d, value)


def match(day, history, quotes):
    if day in quotes:
        return dict(price=float(quotes[day]['usd_mmbtu']), kind='delivery',
                    start=str(day), end=str(day), obs=None)
    # Only apply this convention to the reviewed calendar, never across an
    # unknown holiday or the end of a missing quote's delivery window.
    if dt.date(2026, 11, 13) <= day <= dt.date(2026, 12, 14):
        if dt.date(2026, 11, 26) <= day <= dt.date(2026, 11, 30):
            obs = dt.date(2026, 11, 25)
            end = dt.date(2026, 11, 30)
        else:
            obs = day - DAY * {0:3, 6:2}.get(day.weekday(), 1)
            end = obs + DAY * (3 if obs.weekday() == 4 else 1)
        if str(obs) in history:
            return dict(price=history[str(obs)], kind='proxy', obs=str(obs),
                        start=str(obs+DAY), end=str(end))
    return dict(price=None, kind='missing', start=None, end=None, obs=None)


if __name__ == '__main__':
    refresh()
