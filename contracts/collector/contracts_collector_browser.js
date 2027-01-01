// REX and NGPL contract collector. Runs inside a normal, signed-out browser tab on the EBB itself:
//   REX:  https://pipeline.tallgrassenergylp.com/Pages/TransFT.aspx?pipeline=501
//   NGPL: https://pipeline2.kindermorgan.com/IndexOfCust/IOC.aspx?code=NGPL            (ngplIndex)
//         https://pipeline2.kindermorgan.com/TransReports/Transactional.aspx?type=Firm&code=NGPL   (ngplTrans)
// Paste this file in the console, then for example:
//   await CC.rexIndex()                          -> {index, points}  = raw/rex_ioc_*.txt, raw/rex_ioc_points_*.txt
//   await CC.rexTrans('10/4/2026', '1/1/2027')   -> raw/rex_firm_trans_*.txt
//   await CC.ngplIndex()                         -> raw/ngpl_ioc_*.txt
//   await CC.ngplTrans(new Date(2026, 9, 4))     -> raw/ngpl_firm_trans_*.txt
// Each returns text. CC.hash(text) is the checksum used to confirm that a copy outside the browser is exact.
// Both sites keep about 90 days of transactions. REX silently ignores a window that starts earlier, so
// rexTrans stops if it gets a deal from outside the window. If a site shows a robot check, a person has to clear it.
window.CC = (() => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms)), pad = (n) => String(n).padStart(2, '0');
  const dom = (s) => new DOMParser().parseFromString(s, 'text/html');
  const text = async (url, body) => {
    const r = await fetch(url, body ? {method: 'POST', body} : {}); if (!r.ok) throw Error(url.split('?')[0] + ' ' + r.status); return r.text();
  };
  const form = (doc, set) => { const p = new URLSearchParams(new FormData(doc.forms[0])); for (const k in set) p.set(k, set[k]); return p; };
  const hash = (s) => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };
  const mdy = (s) => { const [m, d, y] = s.split('/'); return pad(m) + pad(d) + y.slice(-2); };
  const long = (s) => { const [m, d, y] = s.split('/'); return pad(m) + '/' + pad(d) + '/' + y; };
  const words = (s) => mdy(new Date(s).toLocaleDateString('en-US'));
  const cells = (t) => [...(t ? t.rows : [])].map((r) => [...r.cells].map((c) => c.textContent.replace(/\s+/g, ' ').trim()));
  // FERC index file: D = contract, P = point (M2 receipt, MQ delivery), A = affiliate
  const ferc = (s) => {
    if (!/^H\t/.test(s)) throw Error('not an index file'); const out = [];
    for (const l of s.split('\n')) {
      const f = l.split('\t').map((x) => x.trim().replace(/ +/g, ' '));
      if (f[0] === 'D') out.push({ship: f[1], aff: f[3], sched: f[4], k: f[5].split('-')[0], b: f[6], e: f[7], days: f[8], neg: f[9], qty: +f[10] || 0, sto: +f[11] || 0, R: [], D: []});
      if (f[0] === 'P' && (f[1] === 'M2' || f[1] === 'MQ')) out.at(-1)[f[1] === 'M2' ? 'R' : 'D'].push([f[4], +f[6] || 0]);
    }
    return out;
  };

  const REX = '/Pages/TransFT.aspx?pipeline=501', M = 'ctl00$mainContent$';
  async function rexIndex() {
    const u = '/Pages/IndexCustomer.aspx?pipeline=501';
    const K = ferc(await text(u, form(dom(await text(u)), {[M + 'btnDownload']: 'Download'}))), index = [], points = []; let last;
    for (const k of K) {
      const h = '=' + k.ship + (k.aff && k.aff !== 'N' ? '~' + k.aff : ''); if (h !== last) index.push(last = h);
      index.push([k.k, k.sched === 'FTS' ? 'F' : 'H', mdy(k.b), mdy(k.e), k.days, k.neg, k.qty].join(' '));
      points.push([k.k, ...k.R.map((p) => 'R' + p.join(':')), ...k.D.map((p) => 'D' + p.join(':'))].join(' '));
    }
    return {index: index.join('\n'), points: points.join('\n')};
  }
  async function rexTrans(from, to, pause = 800) {
    const list = dom(await text(REX, form(dom(await text(REX)), {[M + 'tbFrom']: from, [M + 'tbTo']: to, [M + 'btnRetrieve']: 'Retrieve'})));
    const links = [...list.querySelectorAll('#mainContent_GridView1 a[id*=lbViewDetail]')], out = [];
    for (const a of links) {
      const doc = dom(await text(REX, form(list, {__EVENTTARGET: a.getAttribute('href').split("'")[1]})));
      const v = Object.fromEntries(cells(doc.querySelector('#mainContent_viewDetail')).map(([k, x]) => [k.replace(':', ''), x]));
      if (!v['Svc Req K']) throw Error('no detail for row ' + out.length);
      if (new Date(v['Post Date']) < new Date(from)) throw Error('REX ignored the date window: start it within the last 90 days');
      const [hd, ...rows] = cells(doc.querySelector('#mainContent_gridDetail')), c = (r, n) => r[hd.indexOf(n)];
      const res = rows.filter((r) => c(r, 'Rate ID') === 'RES').map((r) => [c(r, 'Rec Loc'), c(r, 'Del Loc'), c(r, 'Max Trf Rate'), c(r, 'Rate Chgd'), c(r, 'K Qty')].join(','));
      out.push([v['Svc Req K'] + '/' + long(v['Post Date']), v['K Holder Name'], long(v['K Beg Date']), long(v['K End Date']), v['K Qty - K'], v['Ngtd Rate Ind'], v['K Stat Desc'], res.join(';')].join('|'));
      await wait(pause);
    }
    return out.join('\n');
  }

  const P = 'WebSplitter1_tmpl1_ContentPlaceHolder1_', TY = {FTS: 'F', FTSG: 'G', DSS: 'D', NSS: 'N', FFTS: 'X'};
  async function ngplIndex() {        // on IOC.aspx, after clicking Retrieve
    const ddl = [...document.querySelectorAll('select')].find((s) => /DownloadDDL/i.test(s.id)), btn = document.querySelector('[id*=btnDownload]');
    const opt = [...ddl.options].find((o) => /FERC/i.test(o.text + o.value));
    const s = await text(location.href, form(document, {[ddl.name]: opt.value, __EVENTTARGET: btn.name || btn.id.replace(/_/g, '$'), ctl00$hdnIsDownload: 'true'}));
    const out = []; let last;
    for (const k of ferc(s)) {
      if (k.ship !== last) out.push('=' + (last = k.ship));
      const q = (L) => L.map(([l, n]) => l + (L.length > 1 || n !== k.qty ? ':' + n : '')).join('+');
      out.push([k.k + TY[k.sched], mdy(k.b), mdy(k.e), k.sched === 'NSS' ? k.sto || k.qty : k.qty, k.neg, ...(k.R.length + k.D.length ? [q(k.R) + '>' + q(k.D)] : [])].join(' '));
    }
    return out.join('\n');
  }
  const day = (d) => d ? d.toLocaleDateString('en-US') + ' ' + d.toLocaleTimeString('en-US').replace(/\u202f/g, ' ') : '';
  async function ngplTrans(begin, pause = 800) {       // on Transactional.aspx?type=Firm
    const grid = () => $find(P + 'DGTransactional'), out = [];
    if (begin) { $find(P + 'dtPickerBegin').set_value(begin); document.getElementById(P + 'HeaderBTN1_btnRetrieve').click(); await wait(9000); }
    const start = day($find(P + 'dtPickerBegin').get_value()), end = day($find(P + 'dtPickerEnd').get_value());
    const rows = grid().get_rows();                    // 75 rows a page: for the next one click ">" and call ngplTrans() with no date
    for (let i = 0; i < rows.get_length(); i++) { out.push(await ngplDeal(rows.get_row(i), start, end)); await wait(pause); }
    return out.join('\n');
  }
  async function ngplDeal(row, start, end) {
    const v = (k) => { const x = row.get_cellByColumnKey(k).get_value(); return typeof x === 'string' ? x.trim() : x; };
    const Params = [v('ctrct_nbr'), v('ctrct_srvc_type'), v('dunn_brdst_nbr'), v('co_comn_name'), v('ctrct_tran_type_cd'), day(v('dis_date-d')), v('ctrct_tran_log_id'), v('acctg_co_id'),
      v('ctrct_type'), v('repl_ctrct_ind'), v('other_pty_ctrct_id'), day(v('last_mod_date')), 0, 0, 0, v('mdcn_affil_co_ind'), day(v('tran_eff_date')), v('other_pty_ctrct_id')].join(';');
    const id = v('ctrct_nbr') + TY[v('ctrct_srvc_type')], s = await text('/TransReports/TransactionalDetail.aspx?' + new URLSearchParams({acct_code: '1', code: 'NGPL', type: 'FIRM', Params, start, end}));
    if (/Request Rejected/.test(s)) return id + '|?|?|?|N|||';      // the site's own firewall refuses a few names; leave it as unread
    const rec = cells([...dom(s).querySelectorAll('table')].filter((t) => !t.querySelector('table')).pop()).map((r) => r[1] || ''), all = rec.join('\n');
    const get = (re, d = '') => (all.match(re) || [0, d])[1].trim(), per = []; let p;
    for (const l of rec) {
      let m;
      if (m = l.match(/Entitlement Begin Date : (\S+) Contract Entitlement End Date : (\S+)/)) per.push(p = {d: mdy(m[1]) + '-' + mdy(m[2]), q: 0, R: [], D: []});
      else if (p && (m = l.match(/^K Qty - K : ([\d,]+)/))) p.q = +m[1].replace(/,/g, '');
      else if (p && (m = l.match(/Loc Purp Desc : (Receipt|Delivery) Location Loc : (\w+)/))) p[m[1][0]].push(m[2]);
    }
    const flags = (/Affil Desc : (?!None)/.test(all) ? 'A' : '') + (/extension|extend|rollover|evergreen/i.test(all) ? 'E' : '');
    return [id + get(/K Stat Desc: (\w)/), words(get(/Post Date : (\w+ \d+ \d+)/)), words(get(/K Beg Date : (\w+ \d+ \d+)/)), words(get(/K End Date : (\w+ \d+ \d+)/)), get(/Ngtd Rate Ind : (\w)/, 'N'),
      get(/K Holder Name: (.*)/).replace(/&/g, '+'), per.map((x) => x.d + ':' + x.q + ':' + x.R.join('+') + '>' + x.D.join('+')).join(';'), flags].join('|');
  }
  return {hash, rexIndex, rexTrans, ngplIndex, ngplTrans, ngplDeal};
})();
