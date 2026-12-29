// Gold News Pulse trading desk. Everything the visitor enters stays in this browser (localStorage); there is no server.
const $ = (s) => document.querySelector(s);
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'class') e.className = v;
    else if (k === 'value') e.value = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat().filter((x) => x != null && x !== false));
  return e;
}
const KEY = 'gnp-desk-v1';
const CONTRACT = {XAUUSD: 100, GOLD: 100, GC: 100, MGC: 10};
const MISTAKES = ['No plan', 'Entered too early', 'Chased price', 'Moved the stop', 'Too much size', 'Traded the news', 'Closed too soon', 'Revenge trade'];
const QUESTIONS = ['Have I checked the US news calendar for today?', 'What is the higher-timeframe direction? (write)', 'Which levels matter today? (write)',
  'Do I know my maximum loss for today?', 'Am I calm and rested enough to trade?'];
const fresh = () => ({trades: [], playbooks: [], days: {}, questions: [...QUESTIONS], limits: {balance: 10000, risk: 1, dayLoss: 0, dayTrades: 0}});

// ---- storage ----
const isObj = (x) => x && typeof x === 'object' && !Array.isArray(x);
const fin = (v) => (v === '' || v == null || !Number.isFinite(+v) ? null : +v);
const str = (v, n = 4000) => (v == null ? '' : String(v).slice(0, n));
const DT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/;
function cleanTrade(t) {
  if (!isObj(t) || !DT.test(t.close) || fin(t.pnl) == null) return null;
  return {id: str(t.id, 80) || uid(), open: DT.test(t.open) ? t.open.slice(0, 16) : t.close.slice(0, 16), close: t.close.slice(0, 16),
    symbol: str(t.symbol, 20).toUpperCase() || 'XAUUSD', side: t.side === 'sell' ? 'sell' : 'buy', lots: fin(t.lots), entry: fin(t.entry), exit: fin(t.exit),
    stop: fin(t.stop), pnl: +t.pnl, setup: str(t.setup, 80), mistakes: Array.isArray(t.mistakes) ? t.mistakes.map((m) => str(m, 60)) : [],
    plan: ['yes', 'no'].includes(t.plan) ? t.plan : '', notes: str(t.notes)};
}
function clean(d) {
  const f = fresh(); if (!isObj(d)) return f;
  f.trades = (Array.isArray(d.trades) ? d.trades : []).map(cleanTrade).filter(Boolean);
  f.playbooks = (Array.isArray(d.playbooks) ? d.playbooks : []).filter((p) => isObj(p) && p.name).map((p) => ({id: str(p.id, 80) || uid(), name: str(p.name, 80), rules: (Array.isArray(p.rules) ? p.rules : []).map((r) => str(r, 300))}));
  if (isObj(d.days)) for (const [k, v] of Object.entries(d.days)) if (/^\d{4}-\d{2}-\d{2}$/.test(k) && isObj(v))
    f.days[k] = {note: str(v.note), routine: isObj(v.routine) ? {trade: v.routine.trade !== false, plan: str(v.routine.plan), answers: (Array.isArray(v.routine.answers) ? v.routine.answers : []).filter(isObj).map((a) => ({q: str(a.q, 300), a: str(a.a, 1000)}))} : null};
  if (Array.isArray(d.questions) && d.questions.length) f.questions = d.questions.map((q) => str(q, 300)).filter(Boolean);
  if (isObj(d.limits)) for (const k in f.limits) if (fin(d.limits[k]) != null && +d.limits[k] >= 0) f.limits[k] = +d.limits[k];
  return f;
}
function uid() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }
let mine = fresh(), sample = false, S, first = true;
try { const raw = localStorage.getItem(KEY); first = raw == null; mine = clean(JSON.parse(raw)); } catch { /* first visit, or storage blocked */ }
S = mine;
function save() {
  if (sample) return;
  try { localStorage.setItem(KEY, JSON.stringify(mine)); $('#save-note').hidden = true; }
  catch { const n = $('#save-note'); n.textContent = 'Your browser would not save this change. Export a backup before you close the page.'; n.hidden = false; }
}
addEventListener('storage', (e) => { if (e.key === KEY && !sample) { try { mine = S = clean(JSON.parse(e.newValue)); render(); } catch { /* ignore */ } } });

// ---- helpers ----
const p2 = (n) => String(n).padStart(2, '0');
const iso = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
const today = () => iso(new Date());
const dayOf = (t) => t.close.slice(0, 10);
const at = (k) => new Date(k + 'T12:00:00');
const fmtDay = (k, o = {weekday: 'short', day: 'numeric', month: 'short'}) => at(k).toLocaleDateString('en-GB', o);
const n2 = (v, d = 2) => Number(v).toLocaleString('en-US', {maximumFractionDigits: d});
const usd = (v, d = 0) => (v < 0 ? '−' : v > 0 ? '+' : '') + '$' + Math.abs(v).toLocaleString('en-US', {minimumFractionDigits: d, maximumFractionDigits: d});
const cls = (v) => (v > 0 ? 'up' : v < 0 ? 'down' : '');
const sum = (a) => a.reduce((x, y) => x + y, 0);
function rOf(t) {
  if (t.stop == null || t.entry == null || t.exit == null) return null;
  const s = t.side === 'buy' ? 1 : -1, risk = s * (t.entry - t.stop);
  return risk > 0 ? s * (t.exit - t.entry) / risk : null;
}
const byClose = (a, b) => (a.close < b.close ? -1 : a.close > b.close ? 1 : 0);
function stats(ts) {
  const w = ts.filter((t) => t.pnl > 0), l = ts.filter((t) => t.pnl < 0), gw = sum(w.map((t) => t.pnl)), gl = -sum(l.map((t) => t.pnl));
  let eq = 0, peak = 0, dd = 0; for (const t of [...ts].sort(byClose)) { eq += t.pnl; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq); }
  const rs = ts.map(rOf).filter((r) => r != null);
  return {n: ts.length, net: eq, wr: w.length + l.length ? w.length / (w.length + l.length) : null, pf: gl ? gw / gl : null, aw: w.length ? gw / w.length : null, al: l.length ? gl / l.length : null,
    dd, r: rs.length ? sum(rs) / rs.length : null, rt: sum(rs), rn: rs.length};
}
const perc = (v) => (v == null ? '–' : Math.round(v * 100) + '%');
const rTxt = (v) => (v == null ? '–' : (v < 0 ? '−' : v > 0 ? '+' : '') + Math.abs(v).toFixed(2) + 'R');
const stat = (label, val, c) => h('div', null, h('span', null, label), h('b', {class: c}, val));
const field = (label, input, full) => h('label', {class: 'f' + (full ? ' full' : '')}, label, input);
const select = (opts, val, props) => { const s = h('select', props, opts.map((o) => { const [v, t] = Array.isArray(o) ? o : [o, o]; return h('option', {value: v}, t); })); s.value = val ?? ''; return s; };
const btn = (text, onclick, c = '') => h('button', {type: 'button', class: 'btn ' + c, onclick}, text);
function download(name, blob) { const a = h('a', {href: URL.createObjectURL(blob), download: name}); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }

// ---- dialog ----
const dlg = $('#dlg');
function openDlg(title, ...kids) { $('#dlg-body').replaceChildren(h('h3', {id: 'dlg-h'}, title), ...kids.flat().filter(Boolean)); if (!dlg.open) dlg.showModal(); dlg.scrollTop = 0; }
$('#dlg-x').onclick = () => dlg.close();

// ---- trade form ----
function tradeForm(t, day) {
  if (sample && !t) leaveSample(); // new trades always go to the visitor's own desk
  const now = new Date(), stamp = (day ?? today()) + 'T' + p2(now.getHours()) + ':' + p2(now.getMinutes());
  const v = t ?? {open: stamp, close: stamp, symbol: 'XAUUSD', side: 'buy', mistakes: [], plan: ''};
  const num = (x) => h('input', {type: 'number', step: 'any', inputmode: 'decimal', value: x ?? ''});
  const F = {open: h('input', {type: 'datetime-local', value: v.open, required: true}), close: h('input', {type: 'datetime-local', value: v.close, required: true}),
    symbol: h('input', {value: v.symbol, maxlength: 20, required: true, list: 'syms'}), side: select([['buy', 'Buy'], ['sell', 'Sell']], v.side),
    lots: num(v.lots), entry: num(v.entry), exit: num(v.exit), stop: num(v.stop), pnl: num(v.pnl),
    setup: select([['', 'No setup'], ...new Set([...S.playbooks.map((p) => p.name), ...(v.setup ? [v.setup] : [])])], v.setup),
    plan: select([['', 'Not marked'], ['yes', 'Yes'], ['no', 'No']], v.plan), notes: h('textarea', {value: v.notes ?? '', maxlength: 4000})};
  const marks = [...new Set([...MISTAKES, ...v.mistakes])].map((m) => { const c = h('input', {type: 'checkbox', value: m}); c.checked = v.mistakes.includes(m); return c; });
  const err = h('p', {class: 'err full', role: 'alert'});
  let touched = t != null;
  F.pnl.addEventListener('input', () => { touched = F.pnl.value !== ''; });
  const auto = () => {
    const c = CONTRACT[F.symbol.value.trim().toUpperCase()], [e, x, l] = [fin(F.entry.value), fin(F.exit.value), fin(F.lots.value)];
    if (!touched && c && e != null && x != null && l != null) F.pnl.value = ((F.side.value === 'buy' ? x - e : e - x) * l * c).toFixed(2);
  };
  for (const k of ['symbol', 'side', 'lots', 'entry', 'exit']) F[k].addEventListener('input', auto);
  const form = h('form', {class: 'form', novalidate: true, onsubmit: (ev) => {
    ev.preventDefault();
    const o = {id: v.id ?? uid(), mistakes: marks.filter((c) => c.checked).map((c) => c.value)};
    for (const k in F) o[k] = ['lots', 'entry', 'exit', 'stop', 'pnl'].includes(k) ? fin(F[k].value) : F[k].value.trim();
    let bad = '';
    if (!o.open || !o.close) bad = 'Enter when the trade opened and closed.';
    else if (o.close < o.open) bad = 'The close time is before the open time.';
    else if (!o.symbol) bad = 'Enter a symbol, for example XAUUSD.';
    else if (o.pnl == null) bad = 'Enter the result in dollars. It fills in by itself for gold once entry, exit and lots are set.';
    else if (o.lots != null && o.lots <= 0) bad = 'Lots must be more than zero.';
    else if (o.stop != null && o.entry != null && (o.side === 'buy' ? o.stop >= o.entry : o.stop <= o.entry)) bad = `The planned stop of a ${o.side} has to be ${o.side === 'buy' ? 'below' : 'above'} the entry.`;
    if (bad) { err.textContent = bad; return; }
    const i = S.trades.findIndex((x) => x.id === o.id), c = cleanTrade(o);
    if (i >= 0) S.trades[i] = c; else S.trades.push(c);
    save(); dlg.close(); render();
  }}, h('datalist', {id: 'syms'}, Object.keys(CONTRACT).map((s) => h('option', {value: s}))),
    field('Opened', F.open), field('Closed', F.close), field('Symbol', F.symbol), field('Direction', F.side), field('Entry price', F.entry), field('Exit price', F.exit),
    field('Lots or contracts', F.lots), field('Planned stop (for R)', F.stop), field('Result in $ after costs', F.pnl), field('Setup', F.setup), field('Followed my plan?', F.plan),
    h('fieldset', {class: 'full', style: 'border:0;padding:0;margin:0'}, h('legend', {class: 'f'}, 'Mistakes'), h('div', {style: 'display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr))'}, marks.map((c) => h('label', {class: 'chk'}, c, c.value)))),
    field('Notes', F.notes, true), err,
    h('div', {class: 'acts full'}, h('button', {class: 'btn primary'}, 'Save trade'), btn('Cancel', () => dlg.close()),
      t && btn('Delete trade', () => { if (confirm('Delete this trade? This cannot be undone.')) { S.trades = S.trades.filter((x) => x.id !== t.id); save(); dlg.close(); render(); } }, 'danger')));
  openDlg(t ? 'Edit trade' : 'Add a trade', form);
}

// ---- import: MetaTrader 5 / 4 HTML report or CSV ----
function toNum(s, comma) {
  s = String(s ?? '').replace(/[\s\u00a0']/g, '').replace(/[$€£]/g, '').replace('−', '-');
  if (comma && s.includes(',')) s = s.replace(/\./g, '').replace(',', '.'); else s = s.replace(/,/g, '');
  return s === '' || !Number.isFinite(+s) ? null : +s;
}
function toTime(s) {
  s = String(s ?? '').trim(); let m = s.match(/^(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})[T ]+(\d{1,2}):(\d{2})/);
  return m && +m[2] <= 12 && +m[3] <= 31 && +m[4] < 24 ? `${m[1]}-${p2(m[2])}-${p2(m[3])}T${p2(m[4])}:${m[5]}` : null;
}
function build(id, open, side, lots, symbol, entry, close, exit, pnl) {
  return cleanTrade({id: `imp-${id}-${open}`, open, close, side, lots, symbol: str(symbol, 20), entry, exit, pnl: Math.round(pnl * 100) / 100});
}
function parseHtml(text) {
  const out = [], doc = new DOMParser().parseFromString(text, 'text/html');
  for (const tr of doc.querySelectorAll('tr')) {
    const c = [...tr.cells].filter((x) => !x.classList.contains('hidden')).map((x) => x.textContent.trim());
    if (c.length === 13 && /^(buy|sell)$/i.test(c[3]) && toTime(c[0]) && toTime(c[8])) // MT5 "Positions"
      out.push(build(c[1], toTime(c[0]), c[3].toLowerCase(), toNum(c[4]), c[2], toNum(c[5]), toTime(c[8]), toNum(c[9]), (toNum(c[12]) ?? 0) + (toNum(c[10]) ?? 0) + (toNum(c[11]) ?? 0)));
    else if (c.length === 14 && /^(buy|sell)$/i.test(c[2]) && toTime(c[1]) && toTime(c[8])) // MT4 "Closed transactions"
      out.push(build(c[0], toTime(c[1]), c[2].toLowerCase(), toNum(c[3]), c[4], toNum(c[5]), toTime(c[8]), toNum(c[9]), sum([10, 11, 12, 13].map((i) => toNum(c[i]) ?? 0))));
  }
  return out.filter(Boolean);
}
function splitCsv(text, sep) {
  const rows = [[]]; let cur = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += ch; }
    else if (ch === '"') q = true;
    else if (ch === sep) { rows.at(-1).push(cur); cur = ''; }
    else if (ch === '\n') { rows.at(-1).push(cur); cur = ''; rows.push([]); }
    else if (ch !== '\r') cur += ch;
  }
  rows.at(-1).push(cur); return rows.filter((r) => r.some((x) => x.trim()));
}
const COLS = {id: ['id', 'ticket', 'position', 'position id', 'order'], open: ['open', 'opened', 'open time', 'entry time'], close: ['close', 'closed', 'close time', 'exit time'], side: ['side', 'type', 'direction'],
  lots: ['lots', 'volume', 'size', 'quantity', 'qty'], symbol: ['symbol', 'item', 'instrument'], entry: ['entry', 'entry price', 'open price'], exit: ['exit', 'exit price', 'close price'],
  pnl: ['pnl', 'p&l', 'profit', 'net profit', 'result'], commission: ['commission', 'commissions'], swap: ['swap']};
function parseCsv(text) {
  const head = text.split('\n')[0], sep = [';', '\t', ','].reduce((a, b) => (head.split(b).length > head.split(a).length ? b : a), ',');
  const rows = splitCsv(text, sep), names = rows[0].map((x) => x.trim().toLowerCase().replace(/_/g, ' ')), ix = {}, comma = sep === ';';
  for (const k in COLS) ix[k] = names.findIndex((n) => COLS[k].includes(n));
  const miss = ['close', 'side', 'pnl'].filter((k) => ix[k] < 0);
  if (miss.length) throw new Error(`This CSV has no column for: ${miss.map((k) => ({close: 'close time', side: 'type (buy or sell)', pnl: 'profit'}[k])).join(', ')}.`);
  const seen = {};
  return rows.slice(1).map((r) => {
    const g = (k) => (ix[k] < 0 ? '' : (r[ix[k]] ?? '').trim()), n = (k) => toNum(g(k), comma), close = toTime(g('close')), side = g('side').toLowerCase();
    if (!close || !/^(buy|sell|long|short)$/.test(side) || n('pnl') == null) return null;
    const open = toTime(g('open')) ?? close, base = g('id') || [close, g('symbol'), side, g('entry'), g('pnl')].join('|'); seen[base] = (seen[base] ?? 0) + 1;
    return build(g('id') ? base : base + '#' + seen[base], open, /^(buy|long)$/.test(side) ? 'buy' : 'sell', n('lots'), g('symbol'), n('entry'), close, n('exit'), n('pnl') + (n('commission') ?? 0) + (n('swap') ?? 0));
  }).filter(Boolean);
}
async function readText(file) {
  const b = new Uint8Array(await file.arrayBuffer());
  const enc = b[0] === 0xff && b[1] === 0xfe ? 'utf-16le' : b[0] === 0xfe && b[1] === 0xff ? 'utf-16be' : b[1] === 0 && b[3] === 0 ? 'utf-16le' : 'utf-8';
  return new TextDecoder(enc).decode(b);
}
function importDlg() {
  if (sample) leaveSample();
  const msg = h('p', {role: 'status'}), inp = h('input', {type: 'file', accept: '.html,.htm,.csv,.txt'});
  inp.onchange = async () => {
    const f = inp.files[0]; if (!f) return;
    try {
      if (f.size > 20e6) throw new Error('That file is over 20 MB. Export a shorter period.');
      const text = await readText(f);
      if (text.startsWith('PK')) throw new Error('That is an Excel file. In MetaTrader choose "HTML report" instead.');
      const got = /<html|<table/i.test(text) ? parseHtml(text) : parseCsv(text);
      if (!got.length) throw new Error('No closed trades were found in that file.');
      const have = new Set(S.trades.map((t) => t.id)), add = got.filter((t) => !have.has(t.id) && have.add(t.id));
      S.trades.push(...add); save(); render();
      msg.className = ''; msg.textContent = `Added ${add.length} trade${add.length === 1 ? '' : 's'}.` + (got.length - add.length ? ` Skipped ${got.length - add.length} already in your journal.` : '');
    } catch (e) { msg.className = 'err'; msg.textContent = e.message; }
    inp.value = '';
  };
  openDlg('Import trades', h('p', null, 'The file is read on your device and is not uploaded anywhere.'),
    h('ul', null, h('li', null, h('b', null, 'MetaTrader 5: '), 'History tab, right-click, Report, HTML.'), h('li', null, h('b', null, 'MetaTrader 4: '), 'Account History tab, right-click, Save as Report.'),
      h('li', null, h('b', null, 'CSV: '), 'needs close time (2026-12-28 14:30), type and profit. Optional: open time, symbol, lots, entry price, exit price, commission, swap, ticket.')),
    h('label', {class: 'f'}, 'Report or CSV file', inp), msg,
    h('p', {class: 'muted small'}, 'Times stay in your broker’s server time. Commission and swap are included in the result. Planned stops are not imported, because the report only shows the last stop; add them to a trade to measure it in R.'));
}
function backupDlg() {
  const inp = h('input', {type: 'file', accept: '.json'}), msg = h('p', {role: 'status'});
  inp.onchange = async () => {
    try {
      const d = JSON.parse(await inp.files[0].text()); if (!isObj(d) || !Array.isArray(d.trades)) throw 0;
      const c = clean(d);
      if (mine.trades.length && !confirm(`Replace the ${mine.trades.length} trades on this desk with the ${c.trades.length} in the backup?`)) return;
      sample = false; mine = S = c; save(); render(); msg.className = ''; msg.textContent = `Restored ${c.trades.length} trades.`;
    } catch { msg.className = 'err'; msg.textContent = 'That is not a trading desk backup file.'; }
    inp.value = '';
  };
  openDlg('Backup', h('p', null, 'Your desk lives in this browser. Clearing site data deletes it, and other devices cannot see it. A backup file lets you keep it or move it.'),
    h('div', {class: 'acts'}, btn('Download backup', () => download(`trading-desk-${today()}.json`, new Blob([JSON.stringify(mine, null, 1)], {type: 'application/json'})), 'primary')),
    h('label', {class: 'f', style: 'margin-top:16px'}, 'Restore from a backup', inp), msg,
    btn('Delete everything on this desk', () => { if (confirm('Delete every trade, note and playbook from this browser? This cannot be undone.')) { sample = false; mine = S = fresh(); save(); dlg.close(); render(); } }, 'link danger'));
}

// ---- sample data ----
function sampleData() {
  const d = fresh(); let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  d.playbooks = STARTERS.map((p) => ({...p, id: uid()})); d.limits.dayLoss = 300; d.limits.dayTrades = 4;
  let price = 3700;
  for (let i = 60; i >= 0; i--) {
    const dt = new Date(); dt.setDate(dt.getDate() - i); if ([0, 6].includes(dt.getDay()) || rnd() < .25) continue;
    price += (rnd() - .52) * 30; const n = 1 + Math.floor(rnd() * 3);
    for (let j = 0; j < n; j++) {
      const side = rnd() < .5 ? 'buy' : 'sell', s = side === 'buy' ? 1 : -1, k = Math.floor(rnd() * 3), risk = 6 + rnd() * 8, win = rnd() < [.64, .56, .4][k], move = win ? risk * (1 + rnd() * 1.4) : -risk * (.7 + rnd() * .3);
      const entry = Math.round((price + (rnd() - .5) * 14) * 10) / 10, exit = Math.round((entry + s * move) * 10) / 10, hr = 9 + j * 4 + Math.floor(rnd() * 3), off = !win && rnd() < .45;
      d.trades.push(cleanTrade({id: uid(), open: `${iso(dt)}T${p2(hr)}:10`, close: `${iso(dt)}T${p2(hr + 1)}:35`, symbol: 'XAUUSD', side, lots: .1, entry, exit, stop: Math.round((entry - s * risk) * 10) / 10, pnl: Math.round(s * (exit - entry) * 100) / 10,
        setup: d.playbooks[k].name, plan: off ? 'no' : 'yes', mistakes: off ? [MISTAKES[Math.floor(rnd() * MISTAKES.length)]] : [], notes: ''}));
    }
  }
  return d;
}
const STARTERS = [
  {name: 'Value area hold', rules: ['Price is back above the value area high', 'A 15-minute candle closed above it', 'Stop goes below the point of control', 'No high-impact US news in the next hour']},
  {name: 'Liquidity sweep reversal', rules: ['A clear high or low was taken', 'Price closed back inside the range', 'Stop goes beyond the sweep', 'Target is the middle of the range or further']},
  {name: 'Break and retest', rules: ['A candle closed beyond the level', 'Price came back and held it', 'The higher timeframe agrees', 'Reward is at least 1.5 times the risk']}];
function enterSample() { sample = true; S = sampleData(); render(); }
function leaveSample() { sample = false; S = mine; save(); render(); }
$('#sample-off').onclick = leaveSample;

// ---- live site data ----
const L = {};
const uae = (d, o) => new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Dubai', hour: '2-digit', minute: '2-digit', ...o}).format(new Date(d));
const when = (d) => uae(d, {weekday: 'short', day: 'numeric', month: 'short'}) + ' UAE';
const upcoming = () => (L.week ?? []).filter((e) => new Date(e.date) > Date.now()).sort((a, b) => (a.date < b.date ? -1 : 1));
function until(d) { const m = Math.max(0, Math.round((new Date(d) - Date.now()) / 60000)); return m < 60 ? `in ${m} min` : m < 2880 ? `in ${Math.floor(m / 60)} h ${m % 60} min` : `in ${Math.round(m / 1440)} days`; }

// ---- overview ----
function limitsState() {
  const ts = S.trades.filter((t) => dayOf(t) === today()), net = sum(ts.map((t) => t.pnl)), {dayLoss, dayTrades} = S.limits, hit = [];
  if (dayLoss && net <= -dayLoss) hit.push(`You reached your daily loss limit of $${n2(dayLoss)}.`);
  if (dayTrades && ts.length >= dayTrades) hit.push(`You reached your limit of ${dayTrades} trades today.`);
  return {ts, net, hit};
}
function streak() {
  let n = 0; const d = new Date(); if (!S.days[iso(d)]?.routine) d.setDate(d.getDate() - 1);
  for (let i = 0; i < 2000; i++, d.setDate(d.getDate() - 1)) { if (S.days[iso(d)]?.routine) n++; else if (![0, 6].includes(d.getDay())) break; }
  return n;
}
const emptyDesk = () => h('div', {class: 'card empty box'}, h('h2', null, 'Start your journal'), h('p', {class: 'muted'}, 'Add a trade by hand, import your MetaTrader history, or look around with sample trades first.'),
  h('div', {class: 'acts'}, btn('Add trade', () => tradeForm(), 'primary'), btn('Import history', importDlg), btn('Show sample data', enterSample)));
function ring(v, n) {
  const c = 2 * Math.PI * 52, svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', '0 0 120 120'); svg.setAttribute('aria-hidden', 'true');
  for (const [col, dash] of [['#3a2523', c], ['var(--up)', c * (v ?? 0)]]) { const o = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); for (const [k, x] of Object.entries({cx: 60, cy: 60, r: 52, fill: 'none', stroke: col, 'stroke-width': 10, 'stroke-dasharray': `${dash} ${c}`})) o.setAttribute(k, x); svg.append(o); }
  return h('div', {class: 'ring'}, svg, h('div', null, h('b', null, perc(v)), h('span', {class: 'muted small'}, `of ${n} trades`)));
}
function heat() {
  const k = today().slice(0, 7), n = new Date(+k.slice(0, 4), +k.slice(5), 0).getDate(), pad = (at(k + '-01').getDay() + 6) % 7, net = {};
  for (const t of S.trades) if (dayOf(t).startsWith(k)) net[dayOf(t)] = (net[dayOf(t)] ?? 0) + t.pnl;
  return h('div', {class: 'heat', role: 'img', 'aria-label': `This month: ${Object.values(net).filter((x) => x > 0).length} green days, ${Object.values(net).filter((x) => x < 0).length} red days`}, [...Array(pad)].map(() => h('i', {class: 'o'})), [...Array(n)].map((_, i) => { const d = `${k}-${p2(i + 1)}`, v = net[d]; return h('i', {class: [(v > 0 && 'w'), (v < 0 && 'l'), d === today() && 't'].filter(Boolean).join(' '), title: v == null ? null : usd(v, 2)}, i + 1); }));
}
function overview() {
  const {ts, net, hit} = limitsState(), month = stats(S.trades.filter((t) => dayOf(t).startsWith(today().slice(0, 7)))), m = L.market, nx = upcoming()[0], rt = S.days[today()]?.routine, out = [], hr = new Date().getHours(), pr = L.gold?.price ?? m?.price;
  if (hit.length) out.push(h('div', {class: 'note bad', role: 'alert'}, h('span', null, h('b', null, hit.join(' ')), ' Your own rule says stop for today.')));
  const art = h('div', {class: 'contours'}); goldContours(art, L.closes);
  const head = !S.trades.length ? 'Start with your first trade.' : ts.length ? [net < 0 ? 'Down ' : net > 0 ? 'Up ' : 'Flat ', net ? h('span', {class: cls(net)}, '$' + n2(Math.abs(net), 0)) : '', ' today.'] : 'No trades yet today.';
  const wait = L.done ? 'Not available' : 'Loading…';
  out.push(h('div', {class: 'stage'}, art, h('span', {class: 'hello'}, hr < 12 ? 'Good morning' : hr < 18 ? 'Good afternoon' : 'Good evening'), h('h2', null, head),
    h('p', null, S.trades.length ? `${month.n} trades this month, net ${usd(month.net)}.` : 'Add one by hand or bring in your MetaTrader history.'),
    h('div', {class: 'acts'}, S.trades.length ? h('button', {class: 'pill', type: 'button', onclick: () => go('routine')}, rt ? 'See today’s plan' : 'Run my routine') : h('button', {class: 'pill', type: 'button', onclick: importDlg}, 'Import history'), S.trades.length ? h('button', {class: 'pill ghost', type: 'button', onclick: importDlg}, 'Import history') : h('button', {class: 'pill ghost', type: 'button', onclick: enterSample}, 'Show sample data')),
    h('div', {class: 'trio'}, h('div', null, h('span', null, 'Gold right now'), h('b', null, pr == null ? wait : '$' + n2(pr, 1)), m ? h('span', null, 'Market pressure ', h('span', {class: cls(m.score), style: 'display:inline'}, `${m.score < 0 ? '−' : '+'}${Math.abs(Math.round(m.score))} ${m.label.toLowerCase()}`)) : null),
      h('div', null, h('span', null, 'Next US event'), h('b', null, nx ? nx.title : L.done ? 'None left this week' : wait), nx ? h('span', null, `${until(nx.date)}, ${uae(nx.date)} UAE`) : null),
      h('div', null, h('span', null, 'Today’s limits'), h('b', null, S.limits.dayTrades ? `${ts.length} of ${S.limits.dayTrades} trades` : S.limits.dayLoss ? `$${n2(Math.max(0, -net), 0)} of $${n2(S.limits.dayLoss, 0)} lost` : 'Not set'), h('span', null, S.limits.dayLoss ? `Stop at a $${n2(S.limits.dayLoss, 0)} loss` : btn('Set my limits', () => go('risk'), 'link'))))));
  if (S.trades.length) {
    const s = stats(S.trades), mx = Math.max(s.aw ?? 0, s.al ?? 0) || 1, last = [...S.trades].sort((a, b) => byClose(b, a)).slice(0, 6);
    out.push(h('div', {class: 'two wide'}, h('div', {class: 'card box curve'}, h('div', {class: 'sec'}, h('h2', null, 'Running result'), h('b', {class: cls(s.net), style: 'font-size:22px;letter-spacing:-.03em'}, usd(s.net))), curve(S.trades)),
      h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h2', null, 'Win rate')), ring(s.wr, s.n), h('div', {class: 'hb'}, h('div', {class: 'row'}, 'Average win', h('b', null, s.aw == null ? '–' : '$' + n2(s.aw, 0))), h('i', {style: `width:${100 * (s.aw ?? 0) / mx}%`})), h('div', {class: 'hb'}, h('div', {class: 'row'}, 'Average loss', h('b', null, s.al == null ? '–' : '$' + n2(s.al, 0))), h('i', {class: 'l', style: `width:${100 * (s.al ?? 0) / mx}%`})))));
    out.push(h('div', {class: 'two'}, h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h2', null, fmtDay(today(), {month: 'long', year: 'numeric'})), btn('Open calendar', () => go('calendar'), 'link')), heat()),
      h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h2', null, 'Latest trades'), btn('Open journal', () => go('journal'), 'link')), h('ul', {class: 'list'}, last.map((t) => h('li', {class: 'row'}, h('span', null, h('b', null, `${t.symbol} ${t.side}`), h('span', {class: 'muted small'}, `  ${fmtDay(dayOf(t), {day: 'numeric', month: 'short'})}${t.setup ? ', ' + t.setup : ''}`)), h('b', {class: cls(t.pnl)}, usd(t.pnl)))))))); 
  }
  const hot = (L.all ?? []).filter((r) => r.impact === 'high').slice(0, 6);
  out.push(h('div', {class: 'card', style: 'overflow:hidden'}, h('div', {class: 'sec', style: 'margin:0;padding:18px 20px;border-bottom:1px solid var(--line)'}, h('h2', null, 'High-impact gold headlines'), btn('Open news wire', () => go('wire'), 'link')), hot.length ? hot.map(wireRow) : h('p', {class: 'muted', style: 'padding:0 20px'}, L.done ? 'No high-impact headlines right now.' : 'Loading headlines…')));
  return out;
}

// ---- news wire ----
const wf = {q: '', cat: '', dir: '', hot: false}; let wn = 40;
const wireRow = (r) => h('div', {class: 'wire' + (r.impact === 'high' ? ' hot' : '')}, h('time', {datetime: r.published, title: when(r.published)}, uae(r.published)), h('span', {class: 'dirx ' + r.direction}, r.direction), h('div', null, h('a', {href: './#news-' + r.id}, r.title), h('p', null, `${r.source}, ${r.category.toLowerCase()}`)));
function wire() {
  if (!L.done) return [h('p', {class: 'muted'}, 'Loading headlines…')];
  const bar = h('div', {class: 'wirebar'}), body = h('div'), all = L.all;
  const draw = () => {
    const q = wf.q.trim().toLowerCase(), rows = all.filter((r) => (!wf.hot || r.impact === 'high') && (!wf.dir || r.direction === wf.dir) && (!wf.cat || r.category === wf.cat) && (!q || (r.title + ' ' + r.source).toLowerCase().includes(q)));
    const chip = (t, n, on, f) => h('button', {type: 'button', class: 'chipb', 'aria-pressed': String(on), onclick: () => { f(); wn = 40; draw(); }}, t, h('small', null, n)), cnt = (f) => all.filter(f).length;
    bar.replaceChildren(chip('High impact only', cnt((r) => r.impact === 'high'), wf.hot, () => { wf.hot = !wf.hot; }), ...['bullish', 'bearish'].map((d) => chip(d[0].toUpperCase() + d.slice(1), cnt((r) => r.direction === d), wf.dir === d, () => { wf.dir = wf.dir === d ? '' : d; })),
      ...[...new Set(all.map((r) => r.category))].filter((c) => c !== 'Other').map((c) => [c, cnt((r) => r.category === c)]).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([c, n]) => chip(c, n, wf.cat === c, () => { wf.cat = wf.cat === c ? '' : c; })), q0);
    const out = []; let d0 = ''; for (const r of rows.slice(0, wn)) { const d = uae(r.published, {weekday: 'long', day: 'numeric', month: 'long', hour: undefined, minute: undefined}); if (d !== d0) { out.push(h('div', {class: 'dayrow'}, d, h('small', null, 'UAE time'))); d0 = d; } out.push(wireRow(r)); }
    body.replaceChildren(...(out.length ? out : [h('p', {class: 'muted', style: 'padding:8px 20px'}, 'No headlines match. Clear a filter or search for something else.')]), ...(rows.length > wn ? [h('div', {style: 'padding:14px 20px'}, btn('Show more', () => { wn += 40; draw(); }))] : []));
  };
  const q0 = h('input', {type: 'search', 'aria-label': 'Find a headline', placeholder: 'Find a headline', value: wf.q, oninput: () => { wf.q = q0.value; const p = q0.selectionStart; draw(); q0.focus(); q0.setSelectionRange(p, p); }}); draw();
  return [h('div', {class: 'card', style: 'overflow:hidden'}, bar, body), h('p', {class: 'muted small'}, `Refreshed every few hours${L.newsAt ? ', last at ' + when(L.newsAt) : ''}. Open a headline for the reason behind its label.`)];
}

// ---- P&L calendar ----
let cm = today().slice(0, 7);
const shiftMonth = (k, n) => { const d = at(k + '-01'); d.setMonth(d.getMonth() + n); return iso(d).slice(0, 7); };
function calendar() {
  const g = {}; for (const t of S.trades) (g[dayOf(t)] ??= []).push(t);
  const net = (k) => sum((g[k] ?? []).map((t) => t.pnl)), mt = S.trades.filter((t) => dayOf(t).startsWith(cm)), st = stats(mt);
  const days = Object.keys(g).filter((k) => k.startsWith(cm)), best = days.filter((k) => net(k) > 0).sort((a, b) => net(b) - net(a))[0];
  const move = (n) => { cm = shiftMonth(cm, n); render(); };
  const out = [h('div', {class: 'sec'}, h('div', {class: 'monthnav'}, h('button', {class: 'btn', 'aria-label': 'Previous month', onclick: () => move(-1)}, '‹'), h('h2', null, fmtDay(cm + '-01', {month: 'long', year: 'numeric'})), h('button', {class: 'btn', 'aria-label': 'Next month', onclick: () => move(1)}, '›')),
    mt.length > 0 && btn('Share this month', () => shareDlg(mt, fmtDay(cm + '-01', {month: 'long', year: 'numeric'}))))];
  out.push(h('div', {class: 'card stats'}, stat('Net result', usd(st.net), cls(st.net)), stat('Green days', days.filter((k) => net(k) > 0).length), stat('Red days', days.filter((k) => net(k) < 0).length), stat('Best day', best ? usd(net(best)) : '–', best && 'up'), stat('Trades', st.n)));
  const grid = h('div', {class: 'pcal'}, ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d) => h('div', {class: 'dow'}, d)), h('div', {class: 'dow wkh'}, 'Week'));
  const d = at(cm + '-01'); d.setDate(1 - ((d.getDay() + 6) % 7));
  do {
    let wn = 0, wc = 0;
    for (let i = 0; i < 7; i++, d.setDate(d.getDate() + 1)) {
      const k = iso(d), v = net(k), n = g[k]?.length ?? 0, inM = k.startsWith(cm); if (inM) { wn += v; wc += n; }
      const day = S.days[k];
      grid.append(h('button', {type: 'button', class: ['pday', !inM && 'out', k === today() && 'today', n && v > 0 && 'win', n && v < 0 && 'loss'].filter(Boolean).join(' '), onclick: () => dayDlg(k),
        'aria-label': `${fmtDay(k, {day: 'numeric', month: 'long'})}: ${n ? `${usd(v)}, ${n} trades` : 'no trades'}`}, h('span', null, d.getDate(), k === best ? ' · best' : ''), n ? h('b', {class: cls(v)}, usd(v)) : null, n ? h('small', null, `${n} trade${n > 1 ? 's' : ''}`) : day?.routine && !day.routine.trade ? h('small', null, 'no-trade day') : null));
    }
    grid.append(h('div', {class: 'pday week'}, h('span', {class: 'muted'}, 'Total'), h('b', {class: cls(wn)}, wc ? usd(wn) : '–'), wc ? h('small', null, `${wc} trades`) : null));
  } while (iso(d).slice(0, 7) === cm);
  out.push(grid);
  const y = cm.slice(0, 4), rows = [...Array(12)].map((_, i) => [`${y}-${p2(i + 1)}`, stats(S.trades.filter((t) => dayOf(t).startsWith(`${y}-${p2(i + 1)}`)))]).filter(([, s]) => s.n);
  if (rows.length) out.push(h('div', {class: 'tablewrap card', style: 'margin-top:18px'}, h('table', null, h('thead', null, h('tr', null, [y, 'Trades', 'Win rate', 'Profit factor', 'Net'].map((x, i) => h('th', {style: i === 4 && 'text-align:right'}, x)))),
    h('tbody', null, rows.map(([k, s]) => h('tr', {class: 'go', onclick: () => { cm = k; render(); }}, h('td', null, fmtDay(k + '-01', {month: 'long'})), h('td', null, s.n), h('td', null, perc(s.wr)), h('td', null, s.pf == null ? '–' : s.pf.toFixed(2)), h('td', {class: cls(s.net), style: 'text-align:right'}, usd(s.net))))))));
  return out;
}
function dayDlg(k) {
  const ts = S.trades.filter((t) => dayOf(t) === k).sort(byClose), day = S.days[k], note = h('textarea', {value: day?.note ?? '', maxlength: 4000}), ok = h('span', {class: 'muted small', role: 'status'}); let run = 0;
  const saveNote = () => { S.days[k] = {routine: null, ...S.days[k], note: note.value.trim()}; if (!S.days[k].note && !S.days[k].routine) delete S.days[k]; save(); ok.textContent = sample ? 'Sample data is not saved.' : 'Saved.'; };
  openDlg(fmtDay(k, {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'}),
    day?.routine && [h('h4', null, 'The plan that morning'), h('p', null, h('b', null, day.routine.trade ? 'Trade.' : 'No-trade day.'), ' ' + day.routine.plan), h('ul', {class: 'list'}, day.routine.answers.filter((a) => a.a).map((a) => h('li', {class: 'small'}, h('span', {class: 'muted'}, a.q + ' '), a.a)))],
    h('h4', null, 'Trades'), ts.length ? h('div', {class: 'tablewrap'}, h('table', null, h('thead', null, h('tr', null, ['Closed', 'Trade', 'Setup', 'Result', 'Running'].map((x) => h('th', null, x)))),
      h('tbody', null, ts.map((t) => { run += t.pnl; return h('tr', null, h('td', null, t.close.slice(11)), h('td', null, btn(`${t.symbol} ${t.side}`, () => tradeForm(t), 'link')), h('td', null, t.setup || '–'), h('td', {class: cls(t.pnl)}, usd(t.pnl, 2)), h('td', {class: cls(run)}, usd(run, 2))); })))) : h('p', {class: 'muted'}, 'No trades closed on this day.'),
    h('div', {class: 'acts', style: 'margin:12px 0'}, btn('Add trade on this day', () => tradeForm(null, k)), ts.length > 0 && btn('Share this day', () => shareDlg(ts, fmtDay(k, {day: 'numeric', month: 'long', year: 'numeric'})))),
    field('Note for the day', note), h('div', {class: 'acts', style: 'margin-top:8px;align-items:center'}, btn('Save note', saveNote), ok));
}

// ---- journal ----
const jf = {q: '', setup: '', res: ''}; let jn = 50;
function journal() {
  if (!S.trades.length) return [emptyDesk()];
  const body = h('div'), draw = () => {
    const q = jf.q.trim().toLowerCase(), ts = S.trades.filter((t) => (!q || [t.symbol, t.side, t.setup, t.notes, ...t.mistakes].join(' ').toLowerCase().includes(q)) && (!jf.setup || t.setup === (jf.setup === '-' ? '' : jf.setup)) && (!jf.res || (jf.res === 'win' ? t.pnl > 0 : t.pnl < 0))).sort((a, b) => byClose(b, a));
    body.replaceChildren(h('p', {class: 'muted small'}, `${ts.length} trade${ts.length === 1 ? '' : 's'}, net ${usd(sum(ts.map((t) => t.pnl)), 2)}`),
      h('div', {class: 'tablewrap card'}, h('table', null, h('thead', null, h('tr', null, ['Closed', 'Trade', 'Lots', 'Entry', 'Exit', 'R', 'Result', 'Setup and mistakes'].map((x) => h('th', {class: x === 'Trade' && 'l'}, x)))),
        h('tbody', null, ts.slice(0, jn).map((t) => h('tr', null, h('td', null, t.close.replace('T', ' ')), h('td', {class: 'l'}, btn(`${t.symbol} ${t.side}`, () => tradeForm(t), 'link')), h('td', null, t.lots == null ? '–' : n2(t.lots)), h('td', null, t.entry == null ? '–' : n2(t.entry, 5)), h('td', null, t.exit == null ? '–' : n2(t.exit, 5)), h('td', null, rTxt(rOf(t))), h('td', {class: cls(t.pnl)}, usd(t.pnl, 2)), h('td', null, t.setup || '–', t.mistakes.length ? h('span', {class: 'down small'}, ' ' + t.mistakes.join(', ')) : null)))))),
      ts.length > jn ? h('button', {class: 'more', onclick: () => { jn += 50; draw(); }}, 'Show more') : '');
  };
  const q = h('input', {type: 'search', value: jf.q, placeholder: 'Symbol, note, mistake', oninput: () => { jf.q = q.value; draw(); }});
  const s = select([['', 'All setups'], ['-', 'No setup'], ...setups()], jf.setup, {onchange: () => { jf.setup = s.value; draw(); }}), r = select([['', 'Wins and losses'], ['win', 'Wins'], ['loss', 'Losses']], jf.res, {onchange: () => { jf.res = r.value; draw(); }});
  draw();
  return [h('div', {class: 'filters2'}, field('Search', q), field('Setup', s), field('Result', r)), body];
}
const setups = () => [...new Set([...S.playbooks.map((p) => p.name), ...S.trades.map((t) => t.setup)])].filter(Boolean).sort();

// ---- analytics ----
const af = {days: 'all', setup: '', symbol: '', by: 'setup'};
const GROUPS = {setup: ['Setup', (t) => [t.setup || 'No setup']], side: ['Direction', (t) => [t.side === 'buy' ? 'Long' : 'Short']], symbol: ['Symbol', (t) => [t.symbol]], wd: ['Weekday', (t) => [at(dayOf(t)).toLocaleDateString('en-GB', {weekday: 'long'})]],
  hour: ['Time of entry', (t) => { const x = Math.floor(+t.open.slice(11, 13) / 4) * 4; return [`${p2(x)}:00 to ${p2(x + 3)}:59`]; }], mistakes: ['Mistake', (t) => (t.mistakes.length ? t.mistakes : ['None marked'])], plan: ['Followed plan', (t) => [{yes: 'Yes', no: 'No'}[t.plan] ?? 'Not marked']]};
function groupBy(ts, by) { const g = {}; for (const t of ts) for (const k of GROUPS[by][1](t)) (g[k] ??= []).push(t); return Object.entries(g).map(([k, v]) => ({k, ...stats(v)})); }
function curve(ts) {
  const W = 1000, H = 330, L0 = 64, R = 12, T = 14, B = 26; let e = 0; const pts = [0, ...[...ts].sort(byClose).map((t) => (e += t.pnl))], lo = Math.min(...pts), hi = Math.max(...pts), sp = hi - lo || 1;
  const X = (i) => L0 + (W - L0 - R) * i / Math.max(1, pts.length - 1), Y = (v) => T + (H - T - B) * (hi - v) / sp, ns = 'http://www.w3.org/2000/svg';
  const s = (n, a, t) => { const x = document.createElementNS(ns, n); for (const k in a) x.setAttribute(k, a[k]); if (t != null) x.textContent = t; return x; };
  const svg = s('svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `Running result over ${ts.length} trades, ending at ${usd(e)}`});
  for (const v of [...new Set([hi, 0, lo])]) { if (v && Math.abs(Y(v) - Y(0)) < 16) continue; svg.append(s('line', {x1: L0, x2: W - R, y1: Y(v), y2: Y(v), stroke: v ? 'var(--grid)' : 'var(--muted)', 'stroke-dasharray': v ? '' : '3 4'}), s('text', {x: L0 - 8, y: Y(v) + 4, 'text-anchor': 'end'}, usd(v))); }
  const gid = 'c' + uid(), gr = s('linearGradient', {id: gid, x2: 0, y2: 1}); gr.append(s('stop', {'stop-color': '#e8b93f', 'stop-opacity': .32}), s('stop', {offset: 1, 'stop-color': '#e8b93f', 'stop-opacity': 0})); svg.append(gr);
  svg.append(s('path', {fill: `url(#${gid})`, d: `M${X(0)} ${H - B}` + pts.map((v, i) => `L${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join('') + `V${H - B}Z`}));
  svg.append(s('path', {d: pts.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join(''), fill: 'none', stroke: 'var(--gold)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}), s('text', {x: L0, y: H - 6}, 'First trade'), s('text', {x: W - R, y: H - 6, 'text-anchor': 'end'}, 'Latest'));
  return svg;
}
function review(ts) {
  const s = stats(ts), o = [], few = (x) => x.n >= 5;
  if (s.n < 5) return ['A written review needs at least five trades in this view.'];
  o.push(`${s.n} trades, net ${usd(s.net)}. You win ${perc(s.wr)} of them` + (s.aw && s.al ? `; an average win is $${n2(s.aw, 0)} and an average loss is $${n2(s.al, 0)}.` : '.'));
  const g = groupBy(ts, 'setup').filter((x) => few(x) && x.k !== 'No setup').sort((a, b) => b.net - a.net);
  if (g.length > 1) o.push(`Best setup: ${g[0].k} (${usd(g[0].net)} over ${g[0].n} trades). Weakest: ${g.at(-1).k} (${usd(g.at(-1).net)} over ${g.at(-1).n}).`);
  const so = [...ts].sort(byClose), after = so.filter((t, i) => i && so[i - 1].pnl < 0 && dayOf(so[i - 1]) === dayOf(t)); if (after.length >= 5) { const a = stats(after); o.push(`Right after a loss on the same day you took ${a.n} trades, winning ${perc(a.wr)} for ${usd(a.net)}.`); }
  const mi = groupBy(ts, 'mistakes').filter((x) => x.k !== 'None marked').sort((a, b) => a.net - b.net)[0]; if (mi && mi.net < 0) o.push(`Costliest mistake: ${mi.k.toLowerCase()}, ${usd(mi.net)} over ${mi.n} trade${mi.n > 1 ? 's' : ''}.`);
  const no = stats(ts.filter((t) => t.plan === 'no')); if (no.n) o.push(`Trades outside your plan: ${no.n}, for ${usd(no.net)}.`);
  const wd = groupBy(ts, 'wd').filter(few).sort((a, b) => a.net - b.net)[0]; if (wd && wd.net < 0) o.push(`Weakest weekday: ${wd.k}, ${usd(wd.net)} over ${wd.n} trades.`);
  if (s.n < 30) o.push('Fewer than 30 trades is a small sample, so treat these patterns as hints.');
  return o;
}
function analytics() {
  if (!S.trades.length) return [emptyDesk()];
  const from = new Date(); if (af.days !== 'all') from.setDate(from.getDate() - +af.days + 1);
  const ts = S.trades.filter((t) => (af.days === 'all' || dayOf(t) >= iso(from)) && (!af.setup || t.setup === af.setup) && (!af.symbol || t.symbol === af.symbol)), s = stats(ts);
  const sel = (k, o) => { const e = select(o, af[k], {'aria-label': k === 'by' ? 'Group by' : null, onchange: () => { af[k] = e.value; render(); }}); return e; };
  const out = [h('div', {class: 'sec'}, h('div', {class: 'filters2', style: 'margin:0'}, field('Period', sel('days', [['7', 'Last 7 days'], ['30', 'Last 30 days'], ['90', 'Last 90 days'], ['365', 'Last year'], ['all', 'All time']])), field('Setup', sel('setup', [['', 'All setups'], ...setups()])), field('Symbol', sel('symbol', [['', 'All symbols'], ...new Set(S.trades.map((t) => t.symbol))]))),
    ts.length > 0 && btn('Share', () => shareDlg(ts, {7: 'Last 7 days', 30: 'Last 30 days', 90: 'Last 90 days', 365: 'Last year', all: 'All time'}[af.days])))];
  if (!ts.length) return [...out, h('div', {class: 'card empty box'}, h('p', null, 'No trades match these filters.'))];
  out.push(h('div', {class: 'card stats'}, stat('Net result', usd(s.net), cls(s.net)), stat('Win rate', perc(s.wr)), stat('Profit factor', s.pf == null ? '–' : s.pf.toFixed(2)), stat('Average win / loss', `${s.aw == null ? '–' : '$' + n2(s.aw, 0)} / ${s.al == null ? '–' : '$' + n2(s.al, 0)}`), stat('Max drawdown', '$' + n2(s.dd, 0)), stat(`Average R (${s.rn} trades)`, rTxt(s.r))));
  out.push(h('div', {class: 'card box curve'}, h('h3', null, 'Running result'), curve(ts)));
  const rows = groupBy(ts, af.by).sort((a, b) => b.net - a.net);
  out.push(h('div', {class: 'two'}, h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h3', {style: 'margin:0'}, 'Where it comes from'), sel('by', Object.entries(GROUPS).map(([k, v]) => [k, v[0]]))),
    h('div', {class: 'tablewrap'}, h('table', null, h('thead', null, h('tr', null, [GROUPS[af.by][0], 'Trades', 'Win rate', 'Net'].map((x) => h('th', null, x)))), h('tbody', null, rows.map((r) => h('tr', null, h('td', null, r.k), h('td', null, r.n), h('td', null, perc(r.wr)), h('td', {class: cls(r.net)}, usd(r.net)))))))),
  h('div', {class: 'card box'}, h('h3', null, 'What the numbers say'), h('ul', {class: 'list'}, review(ts).map((x) => h('li', null, x))))));
  return out;
}

// ---- playbooks ----
function playbookForm(p) {
  const name = h('input', {value: p?.name ?? '', maxlength: 80}), rules = h('textarea', {value: (p?.rules ?? []).join('\n'), style: 'min-height:140px'}), err = h('p', {class: 'err', role: 'alert'});
  openDlg(p ? 'Edit setup' : 'New setup', h('form', {onsubmit: (e) => {
    e.preventDefault(); const n = name.value.trim(); if (!n) { err.textContent = 'Give the setup a name.'; return; }
    if (S.playbooks.some((x) => x !== p && x.name.toLowerCase() === n.toLowerCase())) { err.textContent = 'You already have a setup with that name.'; return; }
    const r = rules.value.split('\n').map((x) => x.trim()).filter(Boolean);
    if (p) { for (const t of S.trades) if (t.setup === p.name) t.setup = n; Object.assign(p, {name: n, rules: r}); } else S.playbooks.push({id: uid(), name: n, rules: r});
    save(); dlg.close(); render();
  }}, field('Name', name), h('div', {style: 'height:10px'}), field('Checklist: what must be true before you take it (one per line)', rules), err, h('div', {class: 'acts', style: 'margin-top:12px'}, h('button', {class: 'btn primary'}, 'Save setup'),
    p && btn('Delete setup', () => { if (confirm(`Delete "${p.name}"? Its trades stay in your journal.`)) { S.playbooks = S.playbooks.filter((x) => x !== p); save(); dlg.close(); render(); } }, 'danger'))));
}
function verdict(s) {
  if (s.n < 10) return `No verdict yet: ${s.n} of 10 trades.`;
  if (s.net > 0 && (s.pf ?? 9) >= 1.3) return 'Earning. It has made money over these trades.';
  if (s.net > 0) return 'Barely positive. A few losses would undo it.';
  return 'Losing. Review the checklist, or stop taking it.';
}
function playbooks() {
  const starters = STARTERS.filter((x) => !S.playbooks.some((p) => p.name === x.name));
  const out = [h('div', {class: 'sec'}, h('h2', null, 'Your setups, measured'), h('div', {class: 'acts'}, btn('New setup', () => playbookForm(), 'primary'), starters.length > 0 && btn('Add gold examples', () => { S.playbooks.push(...starters.map((x) => ({...x, id: uid()}))); save(); render(); })))];
  if (!S.playbooks.length) out.push(h('div', {class: 'card empty box'}, h('p', null, 'Write down each setup you trade and what must be true before you take it. Then pick it when you add a trade, and this page shows what it has earned.')));
  out.push(h('div', {class: 'pb'}, S.playbooks.map((p) => { const s = stats(S.trades.filter((t) => t.setup === p.name)); return h('div', {class: 'card box'}, h('div', {class: 'sec', style: 'margin:0'}, h('h3', {style: 'margin:0'}, p.name), btn('Edit', () => playbookForm(p), 'link')), h('ul', null, p.rules.map((r) => h('li', null, r))),
    h('div', null, h('b', {class: cls(s.net)}, usd(s.net)), h('span', {class: 'muted small'}, ` · ${s.n} trades · ${perc(s.wr)} won · ${rTxt(s.r)} average`)), h('p', {class: 'verdict'}, verdict(s))); })));
  return out;
}

// ---- routine ----
function routine() {
  const k = today(), old = S.days[k]?.routine, evs = (L.week ?? []).filter((e) => iso(new Date(e.date)) === k && e.impact !== 'Low');
  const items = S.questions.map((q) => { const write = /\(write\)\s*$/i.test(q), label = q.replace(/\s*\(write\)\s*$/i, ''), prev = old?.answers.find((a) => a.q === label)?.a ?? ''; const i = write ? h('input', {value: prev, maxlength: 1000}) : h('input', {type: 'checkbox'}); if (!write) i.checked = prev === 'Yes'; return {label, write, i}; });
  const plan = h('textarea', {value: old?.plan ?? '', maxlength: 4000, placeholder: 'Which setup, at which level, and what would prove you wrong?'}), msg = h('p', {role: 'status', class: 'small muted'});
  const finish = (trade) => {
    const left = items.filter((x) => (x.write ? !x.i.value.trim() : !x.i.checked));
    if (trade && left.length) { msg.className = 'err'; msg.textContent = `Still open: ${left.map((x) => x.label).join(' ')} Finish these, or call it a no-trade day.`; return; }
    S.days[k] = {note: '', ...S.days[k], routine: {trade, plan: plan.value.trim(), answers: items.map((x) => ({q: x.label, a: x.write ? x.i.value.trim() : x.i.checked ? 'Yes' : ''}))}}; save(); go('overview');
  };
  const ed = h('textarea', {value: S.questions.join('\n'), style: 'min-height:150px'});
  return [h('div', {class: 'two'}, h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h2', null, `Routine for ${fmtDay(k)}`), h('span', {class: 'muted small'}, `${streak()} day streak`)),
    items.map((x) => (x.write ? h('div', {style: 'margin:8px 0'}, field(x.label, x.i)) : h('label', {class: 'chk'}, x.i, x.label))), h('div', {style: 'height:8px'}), field('Plan for today', plan), msg,
    h('div', {class: 'acts'}, btn('Save and trade', () => finish(true), 'primary'), btn('No-trade day', () => finish(false)))),
  h('div', null, h('div', {class: 'card box'}, h('h3', null, 'US news today'), evs.length ? h('ul', {class: 'list'}, evs.map((e) => h('li', null, h('b', null, e.title), h('span', {class: 'muted'}, ` ${uae(e.date)} UAE, ${e.impact.toLowerCase()} impact`)))) : h('p', {class: 'muted'}, L.done ? 'Nothing important is scheduled.' : 'Loading…')),
    h('details', {class: 'card box'}, h('summary', null, 'Change my questions'), h('p', {class: 'muted small'}, 'One per line. End a line with (write) to answer in words instead of ticking a box.'), ed, btn('Save questions', () => { const q = ed.value.split('\n').map((x) => x.trim()).filter(Boolean); if (q.length) { S.questions = q; save(); render(); } }))))];
}

// ---- risk ----
const rk = {sym: 'XAUUSD'};
function risk() {
  const num = (v, l) => h('input', {type: 'number', step: 'any', min: 0, inputmode: 'decimal', value: v ?? '', 'aria-label': l});
  const bal = num(S.limits.balance), rp = num(S.limits.risk), en = num(rk.entry), st = num(rk.stop), sym = select([['XAUUSD', 'Spot gold / CFD (100 oz per lot)'], ['MGC', 'Micro gold futures MGC (10 oz)'], ['GC', 'Gold futures GC (100 oz)']], rk.sym), out = h('div', {'aria-live': 'polite'});
  const calc = () => {
    Object.assign(rk, {sym: sym.value, entry: en.value, stop: st.value});
    const [b, r, e, s] = [bal, rp, en, st].map((x) => fin(x.value));
    if (![b, r, e, s].every((x) => x > 0) || e === s) { out.replaceChildren(h('p', {class: 'muted'}, 'Enter your entry and stop to see the size.')); return; }
    const c = CONTRACT[sym.value], step = sym.value === 'XAUUSD' ? .01 : 1, money = b * r / 100, per = Math.abs(e - s) * c, size = Math.floor(money / per / step + 1e-9) * step, unit = step === 1 ? ' contract' + (size === 1 ? '' : 's') : ' lots';
    out.replaceChildren(h('p', {class: 'muted small', style: 'margin:0'}, 'Position size'), h('p', {class: 'big'}, (step === 1 ? size : size.toFixed(2)) + unit),
      size ? h('p', null, `If the stop is hit you lose about $${n2(size * per)}, before costs and slippage. Your limit is $${n2(money)}.`) : h('p', {class: 'err'}, `Even the smallest size would lose $${n2(per * step)}, more than your $${n2(money)} limit. Use a closer stop or skip the trade.`),
      size ? h('p', {class: 'muted small'}, `Twice your risk is a target of ${n2(e + 2 * (e - s))} (${e > s ? 'buy' : 'sell'}).`) : '');
  };
  for (const x of [bal, rp, en, st, sym]) x.addEventListener('input', calc);
  for (const [x, k] of [[bal, 'balance'], [rp, 'risk']]) x.addEventListener('change', () => { if (fin(x.value) > 0) { S.limits[k] = +x.value; save(); } });
  calc();
  const dl = num(S.limits.dayLoss || ''), dt = h('input', {type: 'number', min: 0, step: 1, value: S.limits.dayTrades || ''}), ok = h('span', {class: 'muted small', role: 'status'});
  return [h('div', {class: 'two'}, h('div', {class: 'card box'}, h('h2', null, 'Position size'), h('div', {class: 'form'}, field('Account balance ($)', bal), field('Risk per trade (%)', rp), field('Entry price', en), field('Stop price', st), field('Instrument', sym, true)), h('div', {style: 'margin-top:14px'}, out)),
    h('div', {class: 'card box'}, h('h2', null, 'Daily limits'), h('p', {class: 'muted'}, 'When you reach a limit, the desk tells you to stop. It cannot close or block trades at your broker.'), h('div', {class: 'form'}, field('Maximum loss per day ($)', dl), field('Maximum trades per day', dt)),
      h('div', {class: 'acts', style: 'margin-top:12px;align-items:center'}, btn('Save limits', () => { S.limits.dayLoss = Math.max(0, fin(dl.value) ?? 0); S.limits.dayTrades = Math.max(0, Math.floor(fin(dt.value) ?? 0)); save(); ok.textContent = sample ? 'Sample data is not saved.' : 'Saved.'; }, 'primary'), ok)))];
}

// ---- economic calendar ----
let ef = 'all', ev = '';
function economic() {
  if (!L.done) return [h('p', {class: 'muted'}, 'Loading the calendar…')];
  const rows = [...(L.week ?? [])].filter((e) => ef === 'all' || e.impact === 'High').sort((a, b) => (a.date < b.date ? -1 : 1)), names = L.stats ?? []; ev = ev || names[0]?.event || '';
  const s = names.find((x) => x.event === ev), pick = select(names.map((x) => [x.event, x.name]), ev, {'aria-label': 'Release', onchange: () => { ev = pick.value; render(); }}), all = (L.releases ?? []).filter((r) => r.event === ev).sort((a, b) => (a.release_date < b.release_date ? 1 : -1));
  const val = (v) => (v == null ? '–' : n2(v, 2) + (s?.unit.startsWith('%') ? '%' : s?.unit.startsWith('K') ? 'K' : ''));
  const f = select([['all', 'All releases'], ['high', 'High impact only']], ef, {'aria-label': 'Importance', onchange: () => { ef = f.value; render(); }});
  return [h('div', {class: 'two'}, h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h2', null, 'This week'), h('div', {class: 'filters2', style: 'margin:0'}, f)), rows.length ? h('div', {class: 'tablewrap'}, h('table', null, h('thead', null, h('tr', null, ['When (UAE)', 'Event', 'Impact', 'Forecast', 'Previous'].map((x, i) => h('th', {class: i < 3 ? 'l' : 'r'}, x)))), h('tbody', null, rows.map((e) => { const past = new Date(e.date) < Date.now(); return h('tr', {style: past && 'opacity:.55'}, h('td', null, when(e.date).replace(' UAE', '')), h('td', {class: 'l', style: 'white-space:normal'}, h('b', null, e.title), h('div', {class: 'muted small'}, past ? 'released' : until(e.date))), h('td', {class: 'l'}, h('span', {class: 'imp ' + e.impact, title: e.impact, role: 'img', 'aria-label': e.impact + ' impact'}, h('i'), h('i'), h('i'))), h('td', {class: 'r'}, e.forecast || '–'), h('td', {class: 'r'}, e.previous || '–')); })))) : h('p', {class: 'muted'}, 'No releases match.')),
    h('div', {class: 'card box'}, h('div', {class: 'sec'}, h('h2', null, 'Past readings'), h('div', {class: 'filters2', style: 'margin:0'}, pick)), s ? h('p', {class: 'muted small'}, `Gold moved ${n2(s.avg_abs_move)}% on average on these days, over ${s.n} releases.`) : null,
      h('div', {class: 'tablewrap'}, h('table', null, h('thead', null, h('tr', null, ['Date', 'Actual', 'Before', 'Gold that day'].map((x, i) => h('th', {style: i === 3 && 'text-align:right'}, x)))), h('tbody', null, all.slice(0, 10).map((r, i) => h('tr', null, h('td', null, fmtDay(r.release_date, {day: 'numeric', month: 'short', year: 'numeric'})), h('td', null, val(r.actual)), h('td', null, val(all[i + 1]?.actual)), h('td', {class: cls(r.gold_1d), style: 'text-align:right'}, r.gold_1d == null ? '–' : (r.gold_1d > 0 ? '+' : r.gold_1d < 0 ? '−' : '') + Math.abs(r.gold_1d).toFixed(2) + '%')))))))) ];
}

// ---- share card ----
function shareDlg(ts, title) {
  const s = stats(ts), cv = h('canvas', {width: 1200, height: 630, role: 'img', 'aria-label': 'Preview of the share card'}), mode = select([['pct', '% of my balance'], ['usd', 'Dollars'], ['r', 'R (risk units)']], 'pct', {onchange: () => draw()}), msg = h('p', {class: 'err', role: 'status'});
  const draw = () => {
    const c = cv.getContext('2d'), W = 1200, bal = S.limits.balance; msg.textContent = mode.value === 'r' && !s.rn ? 'None of these trades has a planned stop, so R cannot be counted.' : mode.value === 'pct' ? `Uses the $${n2(bal)} balance from your Risk tab.` : '';
    const v = mode.value === 'usd' ? usd(s.net, 2) : mode.value === 'r' ? (s.rn ? rTxt(s.rt) : '–') : `${s.net < 0 ? '−' : s.net > 0 ? '+' : ''}${bal ? Math.abs(100 * s.net / bal).toFixed(2) : '0'}%`;
    msg.className = mode.value === 'r' && !s.rn ? 'err' : 'muted small';
    c.fillStyle = '#0b0b0c'; c.fillRect(0, 0, W, 630); c.fillStyle = '#e8b93f'; c.fillRect(0, 0, W, 8); c.textBaseline = 'alphabetic';
    c.font = '600 32px "Geist Variable", system-ui, sans-serif'; c.fillText('Gold News Pulse', 70, 88); c.fillStyle = '#a8a397'; c.font = '32px "Geist Variable", system-ui, sans-serif'; c.fillText(title + (sample ? ' (sample data)' : ''), 70, 178);
    c.fillStyle = s.net < 0 ? '#f2685f' : '#3fcf8e'; c.font = '600 130px "Geist Variable", system-ui, sans-serif'; c.fillText(v, 64, 312);
    let e = 0; const p = [0, ...[...ts].sort(byClose).map((t) => (e += t.pnl))], lo = Math.min(...p), sp = Math.max(...p) - lo || 1; c.strokeStyle = '#e8b93f'; c.lineWidth = 5; c.lineJoin = 'round'; c.beginPath(); p.forEach((y, i) => c.lineTo(740 + 390 * i / Math.max(1, p.length - 1), 330 - 190 * (y - lo) / sp)); c.stroke();
    [['Trades', s.n], ['Win rate', perc(s.wr)], ['Profit factor', s.pf == null ? '–' : s.pf.toFixed(2)], ['Average R', rTxt(s.r)]].forEach(([a, b], i) => { c.fillStyle = '#a8a397'; c.font = '26px "Geist Variable", system-ui, sans-serif'; c.fillText(a, 70 + i * 275, 430); c.fillStyle = '#efece4'; c.font = '600 44px "Geist Variable", system-ui, sans-serif'; c.fillText(b, 70 + i * 275, 484); });
    c.fillStyle = '#a8a397'; c.font = '24px "Geist Variable", system-ui, sans-serif'; c.fillText('Self-reported from a personal journal. Not financial advice.', 70, 578); c.textAlign = 'right'; c.fillText('gold-news-pulse.github.io', W - 70, 578); c.textAlign = 'left';
  };
  draw(); openDlg('Share your result', field('Show the result as', mode), cv, msg, h('div', {class: 'acts', style: 'margin-top:12px'}, btn('Download image', () => cv.toBlob((b) => b && download('gold-trading-result.png', b)), 'primary')));
}

// ---- tabs ----
// ---- trade copier: announced, not built ----
const subscribe = (text, c = '') => h('a', {class: 'pill ' + c, href: SUBSCRIBE_URL, target: '_blank', rel: 'noopener'}, icon('play'), text);
function copier() {
  return [h('section', {class: 'copier'}, h('div', null, h('span', {class: 'state on'}, 'Coming soon'), h('h2', null, 'Trade copier'), h('p', null, 'Take a trade once on your main account and have it repeated on your other accounts, each with its own lot size and its own loss limit.'),
    h('p', {class: 'muted'}, 'We are still planning it and there is no launch date yet. Subscribers will hear first.'), h('div', {class: 'acts2'}, REGISTER_URL ? h('a', {class: 'pill', href: REGISTER_URL, target: '_blank', rel: 'noopener'}, 'Register free') : null, subscribe('Subscribe for launch news', REGISTER_URL ? 'ghost' : ''))), h('div', {class: 'cart'}, $('#copier-art').content.cloneNode(true)))];
}
const ICONS = {play: 'M3 6h18v12H3zM10 9.5v5l4-2.5z', copier: 'M8 8h12v12H8zM16 8V4H4v12h4', overview: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z', routine: 'M9 11l3 3 8-9M20 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9', journal: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01', calendar: 'M4 5h16v16H4zM4 10h16M8 3v4M16 3v4', analytics: 'M4 3v18h17M9 17v-5M14 17V7M19 17v-8', playbooks: 'M12 6c-2-2-5-2-9-2v15c4 0 7 0 9 2 2-2 5-2 9-2V4c-4 0-7 0-9 2zM12 6v15', risk: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z', wire: 'M13 2L4 14h7l-1 8 9-12h-7z', news: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2', home: 'M3 11l9-8 9 8v10h-6v-6H9v6H3z', plans: 'M4 20l5-7 4 4 7-11M15 6h5v5'};
const icon = (k) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', ICONS[k]); s.append(p); return s; };
const TABS = {overview: ['Overview', overview], routine: ['Daily routine', routine], journal: ['Journal', journal], calendar: ['P&L calendar', calendar], analytics: ['Analytics', analytics], playbooks: ['Playbooks', playbooks], risk: ['Risk', risk], wire: ['News wire', wire], news: ['US news calendar', economic], copier: ['Trade copier', copier, 'Soon']};
let tab = 'overview';
const fromHash = () => (Object.hasOwn(TABS, location.hash.slice(1)) ? location.hash.slice(1) : 'overview');
$('#sidelinks').append(h('button', {type: 'button', class: 'go small-only', onclick: () => { closeMenu(); importDlg(); }}, icon('journal'), 'Import trades'), h('button', {type: 'button', class: 'go small-only', onclick: () => { closeMenu(); backupDlg(); }}, icon('risk'), 'Backup'), ...[['./', 'Home', 'home'], ['calendar.html', 'Trade plans', 'plans'], ['weekly.html', 'Weekly outlook', 'calendar']].map(([u, t, i]) => h('a', {class: 'go', href: u}, icon(i), t)), h('a', {class: 'go', href: SUBSCRIBE_URL, target: '_blank', rel: 'noopener'}, icon('play'), 'Subscribe on YouTube'));
function marketOpen() { // COMEX hours in New York: Sunday 18:00 to Friday 17:00, closed 17:00-18:00 each day
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', {timeZone: 'America/New_York', weekday: 'short', hour: 'numeric', hourCycle: 'h23'}).formatToParts(new Date()).map((x) => [x.type, x.value])), H = +p.hour;
  return p.weekday === 'Sat' ? false : p.weekday === 'Sun' ? H >= 18 : p.weekday === 'Fri' ? H < 17 : H !== 17;
}
function render() {
  $('#sample-note').hidden = !sample; $('#title').textContent = TABS[tab][0];
  const o = marketOpen(); $('#mkt').replaceChildren(h('span', {class: 'dot' + (o ? '' : ' off')}), o ? 'Market open' : 'Market closed');
  $('#tabs').replaceChildren(...Object.entries(TABS).map(([k, [n, , badge]]) => h('button', {role: 'tab', type: 'button', id: 'tab-' + k, 'aria-selected': String(k === tab), 'aria-controls': 'view', tabindex: k === tab ? 0 : -1, onclick: () => go(k)}, icon(k), n, badge ? h('span', {class: 'soon'}, badge) : null)));
  $('#view').setAttribute('aria-labelledby', 'tab-' + tab); $('#view').replaceChildren(...TABS[tab][1]().flat().filter(Boolean));
}
function closeMenu() { document.body.classList.remove('menu-open'); $('.menu-btn').setAttribute('aria-expanded', 'false'); }
$('#scrim').onclick = closeMenu;
function go(k) { tab = k; history.replaceState(null, '', '#' + k); render(); closeMenu(); scrollTo({top: 0, behavior: 'instant'}); }
$('#tabs').addEventListener('keydown', (e) => { const ks = Object.keys(TABS), i = ks.indexOf(tab), n = {ArrowDown: i + 1, ArrowUp: i - 1, ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: ks.length - 1}[e.key]; if (n == null) return; e.preventDefault(); go(ks[(n + ks.length) % ks.length]); $('#tab-' + tab).focus(); });
addEventListener('hashchange', () => { tab = fromHash(); render(); });
$('#add').onclick = () => tradeForm(); $('#import').onclick = importDlg; $('#more-btn').onclick = backupDlg;
tab = fromHash(); if (first) { sample = true; S = sampleData(); } render();
(async () => {
  const v = Math.floor(Date.now() / 600000), get = async (n) => { try { const r = await fetch(`data/${n}.json?v=${v}`); return r.ok ? await r.json() : null; } catch { return null; } };
  const [m, w, n, s, r, g] = await Promise.all(['market', 'this_week', 'news', 'event_stats', 'releases', 'gold_prices'].map(get));
  Object.assign(L, {done: true, market: m?.rows?.[0], week: w?.rows ?? [], gold: n?.gold, pulse: n?.pulse, stats: s?.rows ?? [], releases: r?.rows ?? [], newsAt: n?.updated, closes: (g?.rows ?? []).map((x) => +x.close).filter(Number.isFinite), all: (n?.rows ?? []).filter((x) => x.relevant).sort((a, b) => (a.published < b.published ? 1 : -1))});
  if (['overview', 'news', 'wire'].includes(tab) || (tab === 'routine' && !$('#view').contains(document.activeElement))) render();
})();
