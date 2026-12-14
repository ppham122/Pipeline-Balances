// REX EBB collector, browser version.
// This is the method used to build the first dataset (12/5/2026).
// 1. Open https://pipeline.tallgrassenergylp.com/Pages/Point.aspx?pipeline=501&type=OA in Chrome or Edge.
// 2. Open DevTools (F12) > Console, paste this whole file, press Enter.
// 3. Edit DAYS below first if you want other gas days. It waits ~0.8 s between requests.
// 4. When it finishes it downloads rex_ebb_<timestamp>.json with point capacity,
//    segment capacity and notice lists for every cycle.
(async () => {
  const DAYS = ['12/4/2026', '12/5/2026'];          // M/D/YYYY gas days
  const CYCLES = { 1: 'Timely', 2: 'Evening', 3: 'ID1', 4: 'ID2', 6: 'ID3' };
  const DELAY = 800;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const parse = (h) => new DOMParser().parseFromString(h, 'text/html');

  async function retrieve(path, fields) {
    const doc = parse(await (await fetch(path)).text());
    const p = new URLSearchParams();
    doc.querySelectorAll('input[type=hidden]').forEach((i) => p.set(i.name, i.value));
    doc.querySelectorAll('input[type=text]').forEach((i) => { if (/mainContent/.test(i.name)) p.set(i.name, i.value); });
    doc.querySelectorAll('select').forEach((s) => { if (/mainContent/.test(s.name)) p.set(s.name, s.value); });
    for (const [k, v] of Object.entries(fields)) p.set(k, v);
    p.set('ctl00$mainContent$btnRetrieve', 'Retrieve');
    const d2 = parse(await (await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: p.toString() })).text());
    const g = d2.getElementById('mainContent_GridView1');
    const posted = (d2.body.innerText.match(/Post Date:\s*\S+|Post Time:\s*\S+/g) || []).join(' ');
    const rows = g ? Array.from(g.rows).map((r) => Array.from(r.cells).map((c) => c.textContent.trim().replace(/\s+/g, ' '))) : [];
    await sleep(DELAY);
    return { posted, header: rows[0], rows: rows.slice(1) };
  }

  const out = { pulled: new Date().toISOString(), points: {}, segments: {}, notices: {} };
  for (const d of DAYS) for (const c of Object.keys(CYCLES)) {
    for (const loc of ['rbReceipt', 'rbDelivery']) {
      out.points[`${d}|${CYCLES[c]}|${loc}`] = await retrieve('/Pages/Point.aspx?pipeline=501&type=OA',
        { 'ctl00$mainContent$tbGasFlow': d, 'ctl00$mainContent$ddlCycle': c, 'ctl00$mainContent$location': loc });
    }
    for (const dir of ['rbEastbound', 'rbWestbound']) {
      out.segments[`${d}|${CYCLES[c]}|${dir}`] = await retrieve('/Pages/Segment.aspx?pipeline=501&type=OA',
        { 'ctl00$mainContent$tbGasFlow': d, 'ctl00$mainContent$ddlCycle': c, 'ctl00$mainContent$direction': dir });
    }
    console.log('done', d, CYCLES[c]);
  }
  for (const t of ['CRIT', 'NONCRIT', 'PLANNED']) {
    const g = parse(await (await fetch('/Pages/Notices.aspx?pipeline=501&type=' + t)).text()).getElementById('mainContent_GridView1');
    out.notices[t] = g ? Array.from(g.rows).slice(1).map((r) => Array.from(r.cells).map((c) => c.textContent.trim())) : [];
    await sleep(DELAY);
  }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], { type: 'application/json' }));
  a.download = `rex_ebb_${out.pulled.replace(/[:.]/g, '')}.json`;
  document.body.appendChild(a); a.click();
  console.log('Saved', a.download);
})();
