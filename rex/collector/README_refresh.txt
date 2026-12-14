Scheduled refresh notes (12/11/2026):
- In-page pull: on a Point.aspx?pipeline=501&type=OA tab, run a fetch loop that GETs the form, copies all non-submit/radio inputs+selects,
  sets tbGasFlow/ddlCycle/location (rbReceipt|rbDelivery) or direction (rbEastbound|rbWestbound) + btnRetrieve=Retrieve, POSTs,
  keeps rows r.length>=9 && /^\d/.test(r[1]); points [1] loc,[8] cap,[9] sched; segments [1] seg,[6] cap,[7] sched. 1.5 s between requests.
  Results in window.__rex = {done, log, res:{'M/D/YYYY~cyc':{PR,PD,SE,SW}}, notices}.
- PTS order = meta.json points (loc|R/D); segment order = meta.json segIds.E / .W.
- Compact lines P/C/S/K -> pull/pMMDDx.txt, hash h=(h*31+c)>>>0, merge into p.json/meta.json, python3 build.py.
