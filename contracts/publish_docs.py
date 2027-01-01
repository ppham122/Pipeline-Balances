#!/usr/bin/env python3
"""Write the JSON documents that the dashboard store needs after an upload.
python3 contracts/publish_docs.py OUTDIR deals=/_blob/ID checks=/_blob/ID dropoffs=/_blob/ID pull=/_blob/ID [page]"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
T = {'deals': ('Deals picked up', 'Every firm deal and capacity release posted on REX and NGPL since October 4, 2026, from the two EBBs.'),
     'checks': ('Daily checks', 'The days the EBBs were checked and what was read.'),
     'dropoffs': ('Contract drop-offs', 'Every REX and NGPL firm contract end date since October 1, 2026, matched to later deals, from the two EBBs.'),
     'pull': ('Pull dates', 'When the EBBs were read and the date of the contract index used.')}
out = Path(sys.argv[1]); out.mkdir(exist_ok=True); now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
for a in sys.argv[2:]:
    if a == 'page': (out / 'page.json').write_text(json.dumps({'text': (Path(__file__).parent / 'dashboard/index.html').read_text()})); continue
    n, url = a.split('='); t, d = T[n]
    (out / f'{n}.json').write_text(json.dumps(dict(title=t, description=d, source=dict(kind='file', url=url, name=n + '.csv', format='csv'), updated=dict(at=now, by='Claude'))))
