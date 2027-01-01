// Daily check, REX half. Paste in a browser tab on https://pipeline.tallgrassenergylp.com/Pages/TransFT.aspx?pipeline=501
// Edit FROM and TO. Result: lines for contracts/raw/daily/<date>.txt and a checksum (& is sent as +, so "AMERICAN POWER + GAS").
const FROM = '12/28/2026', TO = '1/1/2027';
const slow = (ms) => new Promise((r) => setTimeout(r, ms)), D = (s) => new DOMParser().parseFromString(s, 'text/html');
const cz = (t) => [...(t ? t.rows : [])].map((r) => [...r.cells].map((c) => c.textContent.replace(/\s+/g, ' ').trim()));
const long = (s) => { const [m, d, y] = s.split('/'); return m.padStart(2, '0') + '/' + d.padStart(2, '0') + '/' + y; }, md = (s) => long(s).replace(/\//g, '').replace(/20(\d\d)$/, '$1');
const post = async (path, doc, set) => { const q = new URLSearchParams(new FormData(doc.forms[0])); for (const k in set) q.set(k, set[k]); const r = await fetch(path, {method: 'POST', body: q}); if (!r.ok) throw Error(path + r.status); return D(await r.text()); };
const read = async (page) => {
  const path = '/Pages/' + page + '.aspx?pipeline=501', M = 'ctl00$mainContent$', out = [];
  const list = await post(path, D(await (await fetch(path)).text()), {[M + 'tbFrom']: FROM, [M + 'tbTo']: TO, [M + 'btnRetrieve']: 'Retrieve'});
  if (!/records? returned|no records/i.test(list.body.textContent)) throw Error(page + ': no result count, maybe a robot check');
  for (const a of list.querySelectorAll('#mainContent_GridView1 a[id*=lbViewDetail]')) {
    const d = await post(path, list, {__EVENTTARGET: a.getAttribute('href').split("'")[1]});
    const v = Object.fromEntries(cz(d.querySelector('#mainContent_viewDetail')).map(([k, x]) => [k.replace(':', ''), x]));
    if (!v['Svc Req K'] || new Date(v['Post Date']) < new Date(FROM)) throw Error(page + ': detail missing or window ignored');
    out.push({v, g: cz(d.querySelector('#mainContent_gridDetail')).slice(1)}); await slow(700);
  }
  return out;
};
const T = [];
for (const {v, g} of await read('TransFT'))
  T.push(['RF', v['Svc Req K'] + '/' + long(v['Post Date']), v['K Holder Name'], long(v['K Beg Date']), long(v['K End Date']), v['K Qty - K'], v['Ngtd Rate Ind'], v['K Stat Desc'], g.filter((r) => r[8] === 'RES').map((r) => [r[0], r[3], r[9], r[10], r[11]].join(',')).join(';')].join('|'));
const G = {};
for (const {v, g} of await read('TransCR')) {
  const res = g.filter((r) => r[8] === 'RES' || r[8] === 'RSL').map((r) => ({a: r[8][2] + r[0] + '>' + r[3], q: r[11], t: +r[10] + ':' + +r[9]})), w = [md(v['Post Date']), md(v['K Beg Date']), md(v['K End Date'])], st = v['K Stat Desc'][0];
  if (v['Repl SR Role Ind'] === 'RCP') { const k = [...w, v['Releaser Name'], res.map((z) => z.a + ':' + z.t).join(';'), st].join('|'); (G[k] = G[k] || []).push(+v['K Qty - K']); }
  else T.push(['RR', v['Svc Req K'], st, ...w, v['K Holder Name'], v['Releaser Name'], +v['K Qty - K'], v['Repl SR Role Ind'], v['Recall/Reput'], v['Perm Rel'], res.map((z) => z.a + ':' + z.q + ':' + z.t).join(';')].join('|'));
}
for (const k in G) T.push(['RR|RCP', G[k].length, G[k].reduce((a, x) => a + x, 0), k].join('|'));
const L = T.map((s) => s.replace(/=/g, '~').replace(/&/g, '+')); let h = 0; for (const c of L.join('\n')) h = (h * 31 + c.charCodeAt(0)) >>> 0;
['rows ' + L.length, 'hash ' + h, ...L];
