// NGPL EBB collector, run inside a real browser tab on pipeline2.kindermorgan.com
// (the Claude desktop app's browser pane on Jodie's Mac). Cloud scripts can't reach the EBB.
//
// Usage: open https://pipeline2.kindermorgan.com/Capacity/OpAvailPoint.aspx?code=NGPL
// (or OpAvailSegment.aspx / OpAvailStorage.aspx), paste this file into the console or REPL,
// then:   await NGPL.pull('2026-12-06', 3, 'R')   // gas day, cycle index, R/D (point page only)
// It returns the export as an array of rows (row 0 = meta line, row 1 = header).
//
// Cycle index in the EBB dropdown: 0 Best Available, 1 Timely, 2 Evening, 3 ID1, 4 ID2, 5 ID3.
// How it works: set the Infragistics date picker and cycle dropdown through their client API,
// click the real Retrieve button (an async postback) and wait for __VIEWSTATE to change, then
// POST the form again with the Excel-download target and parse the returned .xlsx in the page.
// Fetch-replaying Retrieve by itself does NOT change the date, and returns the previous data.
(() => {
  const P = 'WebSplitter1_tmpl1_ContentPlaceHolder1_';
  const $ = (id) => document.getElementById(id);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function retrieve(iso, cyc, dir) {
    const dp = $find(P + 'dtePickerBegin');
    const dd = $find(P + 'ddlCycleDD');
    dp.set_value(new Date(iso + 'T00:00:00'));
    dd.selectItemByIndex(cyc, true, true);
    if (dir) { const rb = $(P + (dir === 'R' ? 'rbReceipt' : 'rbDelivery')); if (rb) rb.checked = true; }
    const before = document.getElementsByName('__VIEWSTATE')[0].value;
    const btn = document.querySelector('input[id$="btnRetrieve"]');
    btn.click();
    for (let i = 0; i < 120; i++) {
      await sleep(500);
      const v = document.getElementsByName('__VIEWSTATE')[0];
      if (v && v.value !== before) return true;
    }
    throw new Error('Retrieve timed out');
  }

  async function download() {
    const form = document.forms[0];
    const fd = new FormData(form);
    const dl = document.querySelector('input[id$="btnDownload"]');
    fd.set('__EVENTTARGET', dl.name.replace(/\$btnDownload$/, '$btnDownload'));
    fd.set('ctl00$hdnIsDownload', 'true');
    const res = await fetch(form.action, { method: 'POST', body: new URLSearchParams(fd), credentials: 'include' });
    return new Uint8Array(await res.arrayBuffer());
  }

  // Minimal .xlsx reader: zip central directory + deflate-raw + sharedStrings + sheet1.
  async function unzip(buf) {
    const dv = new DataView(buf.buffer);
    let e = buf.length - 22; while (dv.getUint32(e, true) !== 0x06054b50) e--;
    const n = dv.getUint16(e + 10, true); let p = dv.getUint32(e + 16, true);
    const files = {};
    for (let i = 0; i < n; i++) {
      const method = dv.getUint16(p + 10, true), csize = dv.getUint32(p + 20, true);
      const nl = dv.getUint16(p + 28, true), xl = dv.getUint16(p + 30, true), cl = dv.getUint16(p + 32, true);
      const off = dv.getUint32(p + 42, true);
      const name = new TextDecoder().decode(buf.subarray(p + 46, p + 46 + nl));
      const lnl = dv.getUint16(off + 26, true), lxl = dv.getUint16(off + 28, true);
      const data = buf.subarray(off + 30 + lnl + lxl, off + 30 + lnl + lxl + csize);
      files[name] = method === 0 ? data : new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer());
      p += 46 + nl + xl + cl;
    }
    return files;
  }

  async function parseXlsx(buf) {
    const f = await unzip(buf); const td = new TextDecoder(); const dp = new DOMParser();
    const ss = f['xl/sharedStrings.xml'] ? [...dp.parseFromString(td.decode(f['xl/sharedStrings.xml']), 'text/xml').getElementsByTagName('si')].map((si) => si.textContent) : [];
    const sheetName = Object.keys(f).find((k) => /^xl\/worksheets\/sheet\d*\.xml$/.test(k));
    const doc = dp.parseFromString(td.decode(f[sheetName]), 'text/xml');
    const col = (ref) => ref.replace(/\d+/g, '').split('').reduce((a, c) => a * 26 + c.charCodeAt(0) - 64, 0) - 1;
    return [...doc.getElementsByTagName('row')].map((row) => {
      const out = [];
      for (const c of row.getElementsByTagName('c')) {
        const v = c.getElementsByTagName('v')[0]; const is = c.getElementsByTagName('is')[0];
        const t = c.getAttribute('t');
        out[col(c.getAttribute('r'))] = t === 's' ? ss[+v.textContent] : is ? is.textContent : v ? v.textContent : '';
      }
      return out;
    });
  }

  window.NGPL = {
    retrieve, download, parseXlsx,
    async pull(iso, cyc, dir) { await retrieve(iso, cyc, dir); return parseXlsx(await download()); }
  };
})();

// Point export columns (row 1): Loc, Loc Name, Loc Zn, Loc (Segment), Design Capacity,
// Operating Capacity, Total Scheduled Quantity, OAC, IT, Flow Ind, All Qty Avail, Qty Reason.
// Segment export: Loc (Segment), Name, Loc Zn, Design, Operating Capacity, Scheduled, OAC, IT, Flow Ind (TD1/TD2).
// Storage export: location 47422 (system), injection and withdrawal capacity and scheduled.
//
// Getting rows out of the browser: the console caps each printout at about 50K characters,
// and a file download from the page is not used. The pull on 12/6 printed compact strings
// (point index : base-36 scheduled qty, deltas vs the previous cycle) and checked a hash on
// each side. data/raw/ holds those strings; collector/build.py turns them into the CSVs.
