// Daily check, NGPL half. Run once on each page, after it has loaded:
//   https://pipeline2.kindermorgan.com/TransReports/Transactional.aspx?type=Firm&code=NGPL
//   https://pipeline2.kindermorgan.com/TransReports/Transactional.aspx?type=CapRel&code=NGPL
// Edit FROM (month is 0-based). The page opens on about the last month, which covers a daily check.
const FROM = new Date(2026, 11, 28), KIND = /type=CapRel/i.test(location.search) ? 'CAPREL' : 'FIRM';
const P = 'WebSplitter1_tmpl1_ContentPlaceHolder1_', TY = {FTS: 'F', FTSG: 'G', DSS: 'D', NSS: 'N', FFTS: 'X'}, slow = (ms) => new Promise((r) => setTimeout(r, ms)), grid = () => $find(P + 'DGTransactional');
const day = (d) => d ? d.toLocaleDateString('en-US') + ' ' + d.toLocaleTimeString('en-US').replace(/\u202f/g, ' ') : '';
const md = (s) => { const d = new Date(s); return String(d.getMonth() + 1).padStart(2, '0') + String(d.getDate()).padStart(2, '0') + String(d.getFullYear()).slice(-2); };
const show = () => { const g = grid().get_rows(), c = grid().get_columns(), o = []; for (let i = 0; i < g.get_length(); i++) { const r = {}; for (let j = 0; j < c.get_length(); j++) { const v = g.get_row(i).get_cell(j).get_value(); r[c.get_column(j).get_key()] = typeof v === 'string' ? v.trim() : v; } o.push(r); } return o; };
if (day($find(P + 'dtPickerBegin').get_value()) && $find(P + 'dtPickerBegin').get_value() > FROM) throw Error('The page window starts after FROM: set an earlier begin date and Retrieve');
let R = show(); const pages = Math.ceil(+(document.body.textContent.match(/Row Count: *(\d+)/) || [0, 0])[1] / 75);
for (let p = 1; p < pages; p++) { grid().get_behaviors().get_paging().set_pageIndex(p); await slow(8000); R.push(...show()); }
R = R.filter((r) => r['dis_date-d'] >= FROM);
const T = [], G = {}, rates = new Set();
for (const r of R) {
  const Params = [r.ctrct_nbr, r.ctrct_srvc_type, r.dunn_brdst_nbr, r.co_comn_name, r.ctrct_tran_type_cd, day(r['dis_date-d']), r.ctrct_tran_log_id, r.acctg_co_id, r.ctrct_type, r.repl_ctrct_ind, r.other_pty_ctrct_id, day(r.last_mod_date), r.amen_nbr || 0, r.disc_id || 0, r.cap_rls_ofr_nbr || 0, r.mdcn_affil_co_ind, day(r.tran_eff_date), r.other_pty_ctrct_id].join(';');
  const s = await (await fetch('/TransReports/TransactionalDetail.aspx?' + new URLSearchParams({acct_code: '1', code: 'NGPL', type: KIND, Params, start: day($find(P + 'dtPickerBegin').get_value()), end: day($find(P + 'dtPickerEnd').get_value())}))).text(); await slow(500);
  const id = r.ctrct_nbr + TY[r.ctrct_srvc_type], t = /Request Rejected/.test(s) ? null : [...new DOMParser().parseFromString(s, 'text/html').querySelectorAll('table')].filter((t) => !t.querySelector('table')).pop();
  if (!t) { T.push((KIND === 'FIRM' ? 'NF|' : 'XX|') + id + '|?|?|?|N|||'); continue; }
  const d = [...t.rows].map((r) => [...r.cells].map((c) => c.textContent.replace(/\s+/g, ' ').trim()).join('|')), all = d.join('\n'), g = (re) => ((all.match(re) || [])[1] || '').trim();
  const res = (tag) => d.filter((l) => l.startsWith(tag) && /\((RES) ,/.test(l)).map((l) => [/OFFPEAK/.test(l) ? 'o' : 'p', +l.match(/\$ ([\d.]+)/)[1]]), w = [g(/Post Date : (\w+ \d+ \d+)/), g(/K Beg Date : (\w+ \d+ \d+)/), g(/K End Date : (\w+ \d+ \d+)/)].map(md);
  const per = []; let p; for (const l of d) { let m; if (m = l.match(/Entitlement Begin Date : (\S+) Contract Entitlement End Date : (\S+)/)) per.push(p = {d: md(m[1]) + '-' + md(m[2]), q: 0, R: [], D: []}); else if (p && (m = l.match(/K Qty - K : ([\d,]+)/))) p.q = +m[1].replace(/,/g, ''); else if (p && (m = l.match(/Loc Purp Desc : (Receipt|Delivery) Location Loc : (\w+)/))) p[m[1][0]].push(m[2]); }
  if (KIND === 'FIRM') {
    const flags = (/Affil Desc : (?!None)/.test(all) ? 'A' : '') + (/shall have the right to extend/i.test(all) ? 'E' : ''), mx = res('MR|Max Trf Rate'), at = (x) => (mx.find((y) => y[0] === x) || [])[1];
    T.push(['NF', id + r.ctrct_tran_type_cd[0], ...w, g(/Ngtd Rate Ind : (\w)/) || 'N', g(/K Holder Name: (.*)/), per.map((x) => x.d + ':' + x.q + ':' + x.R.join('+') + '>' + x.D.join('+')).join(';'), flags].join('|'));
    const com = [...all.matchAll(/Max Trf Rate : \$ ([\d.]+) \(COM , (OFF)?PEAK/g)], terms = g(/((?:Discounted|Negotiated)\s+Monthly\s+Base\s+Reservation\s+Rate\(s\).{0,170}?)(?:\(b\)|$)/im), $ = [...terms.matchAll(/\$\s*([\d.]+)/g)].map((x) => +x[1]);
    // one price: use it. Two: winter first. Anything else is flagged for a person to read.
    const deal = !terms ? '' : ' ' + terms[0] + ' ' + ($.length === 1 ? $[0] : $.length === 2 && /off-peak/i.test(terms.split('$')[0]) ? $[1] + '/' + $[0] : 'READ:' + terms.replace(/[|;]/g, ' '));
    rates.add('NP|' + r.ctrct_nbr + (mx.length ? ` M ${at('p') ?? at('o')} ${at('o') ?? at('p')}` : ` V ${+(com.find((x) => !x[2]) || com[0])[1]} ${+(com.find((x) => x[2]) || com[0])[1]}`) + deal);
  } else {
    const f = (x) => x.map((y) => y.join('')).join('/'), q = +g(/K Qty - K : ([\d,]+)/).replace(/,/g, ''), path = [...new Set(per.flatMap((x) => x.R))].join('+') + '>' + [...new Set(per.flatMap((x) => x.D))].join('+'), role = g(/Repl Sr Role Ind : (\w+)/), rel = g(/Releaser Name : (.*)/);
    if (role === 'RCP') { const k = [...w, rel, f(res('RR|Rate Chgd')), f(res('MR|Max Trf Rate')), path, r.ctrct_srvc_type].join('|'); (G[k] = G[k] || []).push(q); }
    else T.push(['NR', r.ctrct_nbr, r.ctrct_srvc_type, r.ctrct_tran_type_cd[0], ...w, g(/K Holder Name: (.*)/), rel, q, role, /Capacity recallable/i.test(all) ? 'Y' : 'N', f(res('RR|Rate Chgd')), f(res('MR|Max Trf Rate')), path].join('|'));
  }
}
for (const k in G) T.push(['NR|RCP', G[k].length, G[k].reduce((a, x) => a + x, 0), k].join('|'));
const L = [...T, ...rates].map((s) => s.replace(/=/g, '~').replace(/&/g, '+')); let h = 0; for (const c of L.join('\n')) h = (h * 31 + c.charCodeAt(0)) >>> 0;
['rows ' + L.length, 'hash ' + h, ...L];
