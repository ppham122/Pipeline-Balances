"""Refresh independent feeds in scratch space. Publish only rebuilt, checked data."""
import csv
import datetime as dt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

import cash
import fetch

ROOT = Path(__file__).resolve().parent
OUTPUTS = ['Henry Hub.html', 'meters.csv', 'balance.csv']
CYCLES = ['Timely', 'Evening', 'Intraday 1', 'Intraday 2', 'Intraday 3']


def table(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def build():
    subprocess.run([sys.executable, 'build.py'], check=True, stdout=subprocess.DEVNULL)
    return {r['gas_day']: r for r in table('balance.csv')}


def download(url):
    return subprocess.check_output(['curl', '-fsSL', '--retry', '2', '--max-time', '30',
                                    '--max-filesize', '3000000', url])


def refresh(today):
    issues = []
    changed = []
    before = build()
    baseline = table('meters.csv')
    expected = {(r['loc'], r['direction'], r['name']) for r in baseline
                if r['gas_day'] == max(before)}
    try:
        cash.refresh()
        newest = max(cash.load())
        if newest > today:
            raise ValueError('Future cash delivery date')
        if (today - newest).days > 4:
            issues.append('No recent EIA delivery report')
    except Exception as exc:
        shutil.copyfile(ROOT / cash.BOOK, cash.BOOK)
        issues.append(f'Daily cash: {exc}')

    history = Path('raw/spot.html')
    try:
        body = download(fetch.spot)
        if b'Henry Hub Natural Gas Spot Price' not in body:
            raise ValueError('Unexpected EIA page')
        history.write_bytes(body)
        new = build()
        for d, row in before.items():
            if row['spot_usd_mmbtu'] and not new[d]['spot_usd_mmbtu']:
                raise ValueError('Lost historical quotes')
        if all(row['spot_usd_mmbtu'] == new[d]['spot_usd_mmbtu'] for d,row in before.items()):
            shutil.copyfile(ROOT / history, history)
    except Exception as exc:
        shutil.copyfile(ROOT / history, history)
        issues.append(f'EIA history: {exc}')

    for offset in range(7):
        d = str(today - dt.timedelta(days=offset))
        old = before.get(d, {}).get('cycle')
        if old == 'Intraday 3' and offset:
            continue
        path = Path('raw', d+'.html')
        try:
            body = download(fetch.url(dt.date.fromisoformat(d)))
            if not all(x in body for x in (b'Sabine Pipe Line', b'Eff Gas Day', b'44949')):
                raise ValueError('Unexpected Sabine posting')
            path.write_bytes(body)
            current = build()[d]
            if CYCLES.index(current['cycle']) < (CYCLES.index(old) if old else 0):
                raise ValueError('Older cycle')
            rows = [r for r in table('meters.csv') if r['gas_day'] == d]
            if {(r['loc'],r['direction'],r['name']) for r in rows} != expected:
                raise ValueError('Meter roster changed, review posting')
            if min(int(current[k]) for k in ('hh_in','hh_out')) <= 0:
                raise ValueError('Empty schedules')
            if old and rows == [r for r in baseline if r['gas_day']==d]:
                shutil.copyfile(ROOT / path, path)
            else:
                changed.append(path)
        except Exception as exc:
            if old:
                shutil.copyfile(ROOT / path, path)
            else:
                path.unlink(missing_ok=True)
            issues.append(f'Sabine {d}: {exc}')
        time.sleep(1)

    result = build()
    if not before.keys() <= result.keys():
        raise ValueError('Missing archived schedules')
    last = max(result)
    quote = max(cash.load())
    if str(today) not in result:
        issues.append('No schedule available for today')
    summary = f"Latest Sabine gas day {last} ({result[last]['cycle']}). Latest EIA delivery {quote} at USD {cash.load()[quote]['usd_mmbtu']}/MMBtu."
    print(summary)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as report:
            print(summary, file=report)
    for path in [*OUTPUTS, cash.BOOK, history, *changed]:
        shutil.copyfile(path, ROOT / path)
    for msg in issues:
        print('Feed error:', msg)
    return bool(issues)


def main():
    today = dt.datetime.now(ZoneInfo('America/Chicago')).date()
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(ROOT/'raw', Path(tmp,'raw'))
        for f in ['build.py','cash.py','fetch.py','template.html','cash.csv']:
            shutil.copyfile(ROOT/f, Path(tmp,f))
        os.chdir(tmp)
        try:
            return refresh(today)
        finally:
            os.chdir(ROOT)


if __name__ == '__main__':
    sys.exit(int(main()))
