// Gold News Pulse: reads data/*.json (rebuilt every few hours by build_site.py) and draws the page.
const $ = (s) => document.querySelector(s);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const num = (v) => (v == null || v === '' || !Number.isFinite(+v) ? null : +v);
const sgn = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const pct = (v, d = 2) => (num(v) == null ? '—' : sgn(+v) + Math.abs(+v).toFixed(d) + '%');
const abs = (v) => (num(v) == null ? '—' : '±' + Math.abs(+v).toFixed(2) + '%');
const p0 = (v) => (num(v) == null ? '—' : Math.round(+v) + '%');
const usd = (v) => (num(v) == null ? '—' : '$' + d3.format(',.0f')(+v));
const day = d3.utcFormat('%d %b %Y'), parse = (s) => new Date(String(s).slice(0, 10) + 'T00:00:00Z');
const NICE = {trend: 'Trend', momentum: 'Momentum', dollar: 'US dollar', yields: 'US interest rates', data: 'Recent US data'};
const WHY = {trend: 'Price against its 50- and 200-day averages', momentum: "Gold's change over the last 20 trading days",
  dollar: 'A stronger dollar usually pushes gold down', yields: 'Higher US rates usually push gold down', data: 'Last 30 days of US data against normal'};
const D = {};

// ---- newest daily and weekly plan, marked live or expired by date (UAE) ----
const uaeToday = new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Dubai'}).format(new Date());
async function planCards() {
  const box = $('#plancards'); let P = [];
  try { P = (await (await fetch('plans/plans.json?v=' + Math.floor(Date.now() / 600000))).json()).plans ?? []; } catch { /* shown below */ }
  const isLive = (p) => uaeToday >= p.valid[0] && uaeToday <= p.valid[1];
  let pick = ['daily', 'weekly'].map((t) => P.filter((p) => p.type === t).sort((a, b) => (a.date < b.date ? 1 : -1))[0]).filter(Boolean);
  if (pick.some(isLive)) pick = pick.filter(isLive);
  box.classList.toggle('single', pick.length === 1);
  if (!pick.length) { box.append(el('p', 'muted', 'Plans could not be loaded. Reload the page to try again.')); return; }
  for (const p of pick) {
    const [from, to] = p.valid, live = isLive(p), a = el('a', 'card'), d = (k) => day(parse(k)), body = el('div', 'in');
    a.href = p.page ?? 'calendar.html#' + p.date;
    const src = (p.images?.find((i) => /active|plan a/i.test(i.cap)) ?? p.images?.[0])?.src ?? `img/weekly/${from}-plan-a.jpg`, img = el('img'); img.src = src; img.alt = ''; img.loading = 'lazy'; img.onerror = () => img.remove();
    body.append(el('span', 'state' + (live ? ' on' : ''), (live ? 'Live' : uaeToday < from ? 'Upcoming' : 'Expired') + ', ' + (from === to ? d(from) : d(from) + ' to ' + d(to))), el('h3', null, p.title), el('p', null, p.summary));
    a.append(img, body); box.append(a);
  }
}
planCards();
function heroArea() {
  const v = (D.gold_prices ?? []).map((r) => +r.close).filter(Number.isFinite), box = $('#heroarea'); if (v.length < 10) return;
  goldContours($('#contours'), v);
  const W = 640, H = 190, x = d3.scaleLinear([0, v.length - 1], [0, W - 5]), y = d3.scaleLinear(d3.extent(v), [H - 8, 10]), svg = d3.create('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img').attr('aria-label', `Gold over the last 12 months, from ${usd(v[0])} to ${usd(v.at(-1))}`);
  const g = svg.append('defs').append('linearGradient').attr('id', 'ga').attr('x2', 0).attr('y2', 1); g.append('stop').attr('stop-color', '#e8b93f').attr('stop-opacity', .38); g.append('stop').attr('offset', 1).attr('stop-color', '#e8b93f').attr('stop-opacity', 0);
  svg.append('path').attr('fill', 'url(#ga)').attr('d', d3.area().x((d, i) => x(i)).y0(H).y1((d) => y(d))(v));
  svg.append('path').attr('fill', 'none').attr('stroke', '#e8b93f').attr('stroke-width', 2.4).attr('stroke-linejoin', 'round').attr('d', d3.line().x((d, i) => x(i)).y((d) => y(d))(v));
  svg.append('circle').attr('cx', x(v.length - 1)).attr('cy', y(v.at(-1))).attr('r', 4.5).attr('fill', '#fff');
  box.replaceChildren(svg.node());
  const m = D.market?.[0]; if (m) $('#livepill').textContent = `Gold ${usd(m.price)}, ${m.label.toLowerCase()} pressure`;
}

// ---- tooltip ----
const tip = $('#tip');
function showTip(e, lines) {
  tip.textContent = lines.filter(Boolean).join('\n'); tip.hidden = false;
  const x = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8), y = Math.min(e.clientY + 14, innerHeight - tip.offsetHeight - 8);
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
const hideTip = () => (tip.hidden = true);
const tipOn = (sel, f) => sel.on('pointerenter pointermove', (e, d) => showTip(e, f(d, e))).on('pointerleave', hideTip);

function ago(iso) {
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  return m < 60 ? `${Math.max(1, m)} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`;
}
function mark(id, score) { const m = $(id); if (m && num(score) != null) m.style.left = 50 + Math.max(-100, Math.min(100, score)) / 2 + '%'; }

// ---- hero ----
function hero() {
  const m = D.market?.[0]; if (!m) return;
  $('#price').textContent = usd(m.price);
  const ch = $('#changes'); ch.replaceChildren();
  for (const [lab, v] of [['20 days', m.change_20d], ['This year', m.change_ytd], ['12 months', m.change_1y]]) {
    const s = el('span', null, lab + ' '); const b = el('b', +v >= 0 ? 'up' : 'down', pct(v, 1)); s.append(b); ch.append(s);
  }
  const s = num(m.score);
  $('#score').replaceChildren(sgn(s) + Math.abs(Math.round(s)), el('small', s >= 20 ? 'up' : s <= -20 ? 'down' : 'muted', m.label));
  $('#score2').textContent = sgn(s) + Math.abs(Math.round(s));
  mark('#score-mark', s);
  const lead = {BEARISH: 'Most signals are pushing gold down right now. That is not a promise it keeps falling: one surprising US release can turn it.',
    BULLISH: 'Most signals are pushing gold up right now. That is not a promise it keeps rising: one surprising US release can turn it.',
    NEUTRAL: 'The signals disagree, so there is no strong push either way. The next big US release often decides.'}[m.label];
  $('#verdict').textContent = lead ?? '';
  const when = 'prices to ' + day(parse(m.as_of));
  $('#updated').textContent = when; $('#updated2').textContent = 'Gold ' + when + (D.newsUpdated ? ' · news ' + ago(D.newsUpdated) : '');
}

// ---- news ----
let filter = 'all', shown = 15;
function news() {
  const p = D.pulse;
  if (p) {
    $('#pulse').replaceChildren(sgn(p.score) + Math.abs(p.score), el('small', p.score >= 20 ? 'up' : p.score <= -20 ? 'down' : 'muted', p.label));
    mark('#pulse-mark', p.score);
    $('#pulse-note').textContent = `${p.headlines} relevant headlines in 24 h: ${p.bullish} bullish, ${p.bearish} bearish for gold.`;
  }
  const rows = (D.news ?? []).filter((r) => r.relevant)
    .filter((r) => filter === 'all' || (filter === 'high' ? r.impact === 'high' : r.direction === filter));
  const feed = $('#feed'); feed.replaceChildren();
  if (!rows.length) feed.append(el('li', 'muted', 'No headlines match yet. The agent checks again every few hours.'));
  for (const r of rows.slice(0, shown)) {
    const li = el('li', 'item card');
    li.append(el('span', 'dir ' + r.direction, r.direction));
    const a = el('a', null, r.title); a.href = '#news-' + r.id;
    a.onclick = (e) => { e.preventDefault(); openNews(r.id); };
    const h = el('div'); h.append(a); li.append(h);
    li.append(el('p', 'why', r.by === 'keywords' ? (r.detail || r.why) : r.why));
    const meta = el('div', 'meta');
    const more = el('button', 'open', 'Details →'); more.onclick = (e) => { e.stopPropagation(); openNews(r.id); };
    meta.append(el('span', null, r.source), el('span', null, ago(r.published)), el('span', 'tag ' + r.impact, r.impact + ' impact'), el('span', 'tag', r.category), more);
    li.onclick = (e) => { if (!e.target.closest('a,button')) openNews(r.id); };
    li.append(meta); feed.append(li);
  }
  $('#more').hidden = rows.length <= shown;
}
// ---- news details (click a headline) ----
const uae = new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Dubai', weekday: 'short', day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'});
const NEXT = {Fed: /fed|fomc|interest rate|funds rate/i, Inflation: /cpi|pce|ppi|inflation|price/i,
  Jobs: /payroll|employment|jobless|unemployment|nfp|jolts|earnings/i, Economy: /gdp|retail|pmi|ism|sentiment|sales/i};
function nextEvent(cat) {
  const now = new Date().toISOString();
  const up = (D.this_week ?? []).filter((e) => e.date >= now).sort((a, b) => (a.date < b.date ? -1 : 1));
  const re = NEXT[cat] ?? NEXT.Fed;
  return up.find((e) => re.test(e.title)) ?? up.find((e) => e.impact === 'High');
}
function openNews(id) {
  const r = (D.news ?? []).find((x) => x.id === id); if (!r) return;
  const b = $('#nd-body'); b.replaceChildren();
  const top = el('div', 'row');
  top.append(el('span', 'dir ' + r.direction, r.direction + ' for gold'), el('span', 'tag ' + r.impact, r.impact + ' impact'), el('span', 'tag', r.category));
  if (r.official) top.append(el('span', 'tag', 'official source'));
  b.append(top);
  const h = el('h3', null, r.title); h.id = 'nd-title'; b.append(h);
  b.append(el('p', 'row', `${r.source} · ${uae.format(new Date(r.published))} UAE · ${ago(r.published)}`));
  b.append(el('h4', null, 'What it means for gold'));
  if (r.by !== 'keywords') b.append(el('p', null, r.why));
  if (r.detail) b.append(el('p', null, r.detail));
  if (r.summary) { b.append(el('h4', null, `What ${r.source} says`)); b.append(el('blockquote', null, r.summary)); }
  const g = D.gold, at = num(r.gold_at);
  if (at != null && g && num(g.price) != null) {
    b.append(el('h4', null, 'Gold since this news'));
    const box = el('div', 'goldnow'), ch = (g.price / at - 1) * 100;
    const cell = (lab, v, cls) => { const d = el('div'); d.append(el('span', 'small muted', lab), el('b', cls, v)); return d; };
    box.append(cell('When published', usd(at)), cell('Latest', usd(g.price)), cell('Change', pct(ch), ch >= 0 ? 'up' : 'down'));
    b.append(box);
    b.append(el('p', 'small muted', `COMEX gold futures, hourly. Latest price at ${uae.format(new Date(g.at))} UAE. Moves also reflect other news.`));
  }
  const ev = nextEvent(r.category);
  if (r.watch || ev) {
    b.append(el('h4', null, 'What to watch next'));
    if (r.watch) b.append(el('p', null, r.watch));
    if (ev) b.append(el('p', null, `${ev.title}: ${ev.when_pkt} UAE${ev.forecast ? ` (forecast ${ev.forecast}, previous ${ev.previous || '—'})` : ''}.`));
  }
  b.append(el('h4', null, 'How we scored it'));
  b.append(el('p', 'small muted', r.by === 'keywords'
    ? `Tagged automatically from keywords in the headline${r.matched?.length ? ': "' + r.matched.join('", "') + '"' : ''}. Not financial advice.`
    : 'Read and scored by our AI news analyst from the headline and the publisher\'s summary. Not financial advice.'));
  const acts = el('div', 'acts');
  const src = el('a', 'primary', `Read the full story at ${r.source} ↗`); src.href = r.url; src.target = '_blank'; src.rel = 'noopener nofollow';
  const copy = el('button', null, 'Copy link');
  copy.onclick = () => { navigator.clipboard?.writeText(location.origin + location.pathname + '#news-' + r.id); copy.textContent = 'Link copied'; };
  const close = el('button', null, 'Close'); close.onclick = () => $('#nd').close();
  acts.append(src, copy, close); b.append(acts);
  history.replaceState(null, '', '#news-' + r.id);
  const dlg = $('#nd'); if (!dlg.open) dlg.showModal(); dlg.scrollTop = 0;
}
$('#nd-close').onclick = () => $('#nd').close();
$('#nd').addEventListener('close', () => { if (location.hash.startsWith('#news-')) history.replaceState(null, '', location.pathname + location.search); });
$('#nd').addEventListener('click', (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });
addEventListener('hashchange', () => { if (location.hash.startsWith('#news-')) openNews(location.hash.slice(6)); });

document.querySelectorAll('.filters button').forEach((b) => (b.onclick = () => {
  document.querySelectorAll('.filters button').forEach((x) => x.classList.toggle('on', x === b));
  filter = b.dataset.f; shown = 15; news();
}));
$('#more').onclick = () => { shown += 15; news(); };

// ---- this week ----
function week() {
  const box = $('#weekcards'); box.replaceChildren();
  const rows = (D.this_week ?? []).slice().sort((a, b) => String(a.date).localeCompare(String(b.date)));
  if (!rows.length) { box.append(el('p', 'muted', 'No high or medium impact US releases listed this week.')); return; }
  for (const r of rows) {
    const c = el('div', 'wk card' + (r.status === 'released' ? ' done' : ''));
    const top = el('div'); top.append(el('span', 'badge ' + String(r.impact).toLowerCase(), r.impact), el('span', 'muted small', r.when_pkt + (r.status === 'released' ? ' · already out' : '')));
    c.append(top, el('h4', null, r.title));
    if (r.forecast || r.previous) c.append(el('p', 'muted', `Forecast ${r.forecast || '—'} · previous ${r.previous || '—'}`));
    if (r.note) c.append(el('p', null, r.note));
    if (num(r.avg_move) != null) {
      const s = el('div', 'scen');
      s.append(el('p', null, `Gold usually moves ${abs(r.avg_move)} on this news.`));
      if (num(r.strong_avg) != null) s.append(el('p', null, `If stronger than normal: gold ${pct(r.strong_avg)} on average, fell ${p0(r.strong_p_down)} of the time.`));
      if (num(r.weak_avg) != null) s.append(el('p', null, `If weaker than normal: gold ${pct(r.weak_avg)} on average, rose ${p0(r.weak_p_up)} of the time.`));
      c.append(s);
    }
    box.append(c);
  }
}

// ---- charts ----
function svgIn(box, h) {
  const w = Math.max(300, box.clientWidth - 24);
  box.replaceChildren();
  return {svg: d3.select(box).append('svg').attr('viewBox', `0 0 ${w} ${h}`).attr('role', 'img'), w, h};
}

function yearChart() {
  const box = $('#yearchart'), g = (D.gold_prices ?? []).map((r) => ({d: parse(r.date), v: +r.close})).filter((r) => r.v);
  if (!g.length) return;
  const {svg, w, h} = svgIn(box, Math.min(420, Math.max(260, box.clientWidth * 0.45))), m = {t: 10, r: 10, b: 26, l: 52};
  const x = d3.scaleUtc(d3.extent(g, (r) => r.d), [m.l, w - m.r]), y = d3.scaleLinear(d3.extent(g, (r) => r.v), [h - m.b, m.t]).nice(5);
  svg.append('g').selectAll('line').data(y.ticks(5)).join('line').attr('class', 'grid').attr('x1', m.l).attr('x2', w - m.r).attr('y1', y).attr('y2', y);
  svg.append('g').selectAll('text').data(y.ticks(5)).join('text').attr('x', m.l - 6).attr('y', y).attr('dy', '.32em').attr('text-anchor', 'end').text(usd);
  svg.append('g').selectAll('text').data(x.ticks(w > 700 ? 8 : 4)).join('text').attr('x', x).attr('y', h - 6).attr('text-anchor', 'middle').text(d3.utcFormat('%b %Y'));
  svg.append('path').attr('class', 'line').attr('d', d3.line((r) => x(r.d), (r) => y(r.v))(g));
  const close = new Map(g.map((r) => [+r.d, r.v]));
  const byDay = d3.rollups((D.releases ?? []).filter((r) => r.last_12m && num(r.gold_1d) != null), (v) => v, (r) => r.release_date)
    .map(([d, v]) => ({d: parse(d), list: v, g: +v[0].gold_1d})).filter((r) => close.has(+r.d));
  const rs = d3.scaleSqrt([0, d3.max(byDay, (r) => Math.abs(r.g)) || 1], [3, 10]);
  tipOn(svg.append('g').selectAll('circle').data(byDay).join('circle').attr('cx', (r) => x(r.d)).attr('cy', (r) => y(close.get(+r.d))).attr('r', (r) => rs(Math.abs(r.g)))
    .attr('fill', (r) => (r.g >= 0 ? 'var(--up)' : 'var(--down)')).attr('fill-opacity', 0.75).attr('stroke', 'var(--panel)'),
  (r) => [day(r.d), ...r.list.map((x) => x.name + (num(x.surprise_z) != null ? ` (${x.surprise_z >= 0 ? 'stronger' : 'weaker'} than normal)` : '')), 'Gold moved ' + pct(r.g)]);
}

function rankChart() {
  const box = $('#rankchart'), rows = (D.event_stats ?? []).slice().sort((a, b) => a.rank - b.rank);
  if (!rows.length) return;
  const {svg, w, h} = svgIn(box, rows.length * 34 + 10), m = {l: Math.min(200, w * 0.36), r: 64};
  const y = d3.scaleBand(rows.map((r) => r.event), [5, h - 5]).padding(0.25), x = d3.scaleLinear([0, d3.max(rows, (r) => +r.avg_abs_move)], [0, w - m.l - m.r]);
  const g = svg.append('g').selectAll('g').data(rows).join('g').attr('transform', (r) => `translate(0,${y(r.event)})`);
  g.append('text').attr('x', m.l - 8).attr('y', y.bandwidth() / 2).attr('dy', '.32em').attr('text-anchor', 'end').attr('class', (r, i) => (i < 3 ? 'strong' : null)).text((r) => r.name);
  g.append('rect').attr('class', 'gbar').attr('x', m.l).attr('height', y.bandwidth()).attr('rx', 3).attr('width', (r) => x(+r.avg_abs_move)).attr('opacity', (r, i) => (i < 3 ? 1 : 0.55));
  g.append('text').attr('x', (r) => m.l + x(+r.avg_abs_move) + 6).attr('y', y.bandwidth() / 2).attr('dy', '.32em').text((r) => abs(r.avg_abs_move));
  tipOn(g.append('rect').attr('width', w).attr('height', y.bandwidth()).attr('fill', 'transparent'),
    (r) => [r.name, 'Average move ' + abs(r.avg_abs_move), 'Largest move ' + abs(r.max_move), 'Last 12 months ' + abs(r.last_year_avg_abs), r.n + ' releases in 5 years']);
  const tb = $('#stats tbody'); tb.replaceChildren();
  for (const r of rows) {
    const tr = el('tr');
    for (const v of [r.name, abs(r.avg_abs_move), abs(r.last_year_avg_abs), pct(r.beat_avg), p0(r.beat_p_down), pct(r.miss_avg), p0(r.miss_p_up), r.reliability]) tr.append(el('td', null, v));
    tb.append(tr);
  }
}

function signalChart() {
  const box = $('#signalchart'), rows = D.sentiment_parts ?? [];
  if (!rows.length) return;
  const {svg, w, h} = svgIn(box, rows.length * 40 + 30), m = {l: 150, r: 40, t: 26};
  const mx = d3.max(rows, (r) => +r.max), x = d3.scaleLinear([-mx, mx], [m.l, w - m.r]);
  const y = d3.scaleBand(rows.map((r) => r.key), [m.t, h - 4]).padding(0.3);
  svg.append('text').attr('x', x(0) - 8).attr('y', 14).attr('text-anchor', 'end').text('← pushes gold down');
  svg.append('text').attr('x', x(0) + 8).attr('y', 14).text('pushes gold up →');
  const g = svg.append('g').selectAll('g').data(rows).join('g').attr('transform', (r) => `translate(0,${y(r.key)})`);
  g.append('rect').attr('class', 'track').attr('x', (r) => x(-r.max)).attr('width', (r) => x(+r.max) - x(-r.max)).attr('height', y.bandwidth()).attr('rx', 3);
  g.append('rect').attr('class', (r) => (r.points >= 0 ? 'bup' : 'bdown')).attr('x', (r) => x(Math.min(0, r.points))).attr('width', (r) => Math.max(1, Math.abs(x(r.points) - x(0)))).attr('height', y.bandwidth()).attr('rx', 3);
  g.append('text').attr('x', m.l - 10).attr('y', y.bandwidth() / 2).attr('dy', '.32em').attr('text-anchor', 'end').attr('class', 'strong').text((r) => NICE[r.key] ?? r.key);
  svg.append('line').attr('class', 'axis').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t - 4).attr('y2', h);
  tipOn(g.append('rect').attr('x', 0).attr('width', w).attr('height', y.bandwidth()).attr('fill', 'transparent'),
    (r) => [NICE[r.key] ?? r.key, `${sgn(r.points)}${Math.abs(r.points).toFixed(1)} of ±${r.max} points`, WHY[r.key]]);
}


// ---- COT ----
const k = (v) => (num(v) == null ? '—' : d3.format(',')(Math.round(+v)));
function cotStats() {
  const S = D.cot_summary, L = S?.latest; if (!L) return;
  $('#cot-date').textContent = day(parse(L.date));
  $('#cot-corr').textContent = `correlation ${S.corr_same_week} in the same week, but only ${S.corr_next_week} with the next week`;
  const box = $('#cotstats'); box.replaceChildren();
  const add = (h, v, p, cls) => { const c = el('div', 'card'); c.append(el('h4', null, h), el('div', 'v ' + (cls ?? ''), v), el('p', 'muted', p)); box.append(c); };
  add('Hedge funds net long', k(L.mm_net), `${k(L.mm_long)} long vs ${k(L.mm_short)} short contracts`);
  add('Change this week', (L.mm_net_change >= 0 ? '+' : '−') + k(Math.abs(L.mm_net_change)), L.mm_net_change >= 0 ? 'Funds added to their bets on gold' : 'Funds cut their bets on gold', L.mm_net_change >= 0 ? 'up' : 'down');
  add('COT index (3 years)', Math.round(L.cot_index) + ' / 100', L.zone + ': ' + L.meaning, L.cot_index >= 60 ? 'up' : L.cot_index <= 40 ? 'down' : '');
  add('Share of all contracts', L.mm_net_pct + '%', `3-year range ${k(L.mm_net_3y_min)} to ${k(L.mm_net_3y_max)} net long`);
  add('Commercials (hedgers)', k(L.comm_net), 'Usually net short: miners and banks lock in prices. Watch for big changes, not the sign.');
  const tb = $('#cotzones tbody'); tb.replaceChildren();
  for (const z of S.buckets) {
    const tr = el('tr');
    for (const v of [z.zone, k(z.weeks), pct(z.avg_4w), pct(z.avg_13w), p0(z.up_13w), pct(z.avg_26w), p0(z.up_26w)]) tr.append(el('td', null, v));
    tb.append(tr);
  }
  const tr = el('tr'); for (const v of ['All weeks', k(S.weeks), '', pct(S.base_13w.avg), p0(S.base_13w.up), '', '']) tr.append(el('td', 'muted', v)); tb.append(tr);
}
function cotChart() {
  const box = $('#cotchart'), rows = (D.cot ?? []).map((r) => ({...r, d: parse(r.date)}));
  if (!rows.length) return;
  const {svg, w, h} = svgIn(box, 380), m = {t: 8, r: 10, b: 24, l: 64}, split = 190;
  const x = d3.scaleUtc(d3.extent(rows, (r) => r.d), [m.l, w - m.r]);
  const yg = d3.scaleLinear(d3.extent(rows, (r) => r.gold), [split - 12, m.t]).nice(4);
  const ym = d3.scaleLinear([Math.min(0, d3.min(rows, (r) => r.mm_net)), d3.max(rows, (r) => r.mm_net)], [h - m.b, split + 8]).nice(4);
  const bw = Math.max(1, (w - m.l - m.r) / rows.length - 0.6);
  for (const r of rows) if (r.cot_index != null && (r.cot_index >= 80 || r.cot_index <= 20))
    svg.append('rect').attr('class', r.cot_index >= 80 ? 'zone-hi' : 'zone-lo').attr('x', x(r.d) - bw / 2).attr('width', bw + 0.6).attr('y', m.t).attr('height', h - m.b - m.t);
  svg.append('g').selectAll('text').data(yg.ticks(4)).join('text').attr('x', m.l - 6).attr('y', yg).attr('dy', '.32em').attr('text-anchor', 'end').text(usd);
  svg.append('g').selectAll('text').data(ym.ticks(4)).join('text').attr('x', m.l - 6).attr('y', ym).attr('dy', '.32em').attr('text-anchor', 'end').text(d3.format('~s'));
  svg.append('g').selectAll('line').data(yg.ticks(4)).join('line').attr('class', 'grid').attr('x1', m.l).attr('x2', w - m.r).attr('y1', yg).attr('y2', yg);
  svg.append('line').attr('class', 'axis').attr('x1', m.l).attr('x2', w - m.r).attr('y1', ym(0)).attr('y2', ym(0));
  svg.append('path').attr('class', 'line').attr('d', d3.line((r) => x(r.d), (r) => yg(r.gold))(rows));
  svg.append('g').selectAll('rect').data(rows).join('rect').attr('class', (r) => 'mmbar' + (r.mm_net < 0 ? ' neg' : ''))
    .attr('x', (r) => x(r.d) - bw / 2).attr('width', bw).attr('y', (r) => ym(Math.max(0, r.mm_net))).attr('height', (r) => Math.abs(ym(r.mm_net) - ym(0)));
  svg.append('text').attr('x', m.l + 4).attr('y', m.t + 10).attr('class', 'strong').text('Gold');
  svg.append('text').attr('x', m.l + 4).attr('y', split + 18).attr('class', 'strong').text('Hedge funds net long');
  svg.append('g').selectAll('text').data(x.ticks(w > 700 ? 6 : 3)).join('text').attr('x', x).attr('y', h - 6).attr('text-anchor', 'middle').text(d3.utcFormat('%Y'));
  const near = (e) => { const [px] = d3.pointer(e); return rows[Math.max(0, Math.min(rows.length - 1, d3.bisectCenter(rows.map((r) => +r.d), +x.invert(px))))]; };
  svg.append('rect').attr('x', m.l).attr('y', 0).attr('width', w - m.l - m.r).attr('height', h).attr('fill', 'transparent')
    .on('pointerenter pointermove', (e) => { const r = near(e); showTip(e, [day(r.d), 'Gold ' + usd(r.gold), 'Funds net long ' + k(r.mm_net), r.cot_index != null ? 'COT index ' + Math.round(r.cot_index) + ' / 100' : '']); })
    .on('pointerleave', hideTip);
}

// ---- 2027 outlook ----
function outlook() {
  const O = D.outlook; if (!O?.banks) return;
  $('#ol-price').textContent = usd(O.price);
  const box = $('#bankchart'), rows = O.banks.slice().sort((a, b) => b.value - a.value);
  const {svg, w, h} = svgIn(box, rows.length * 34 + 30), m = {l: Math.min(150, w * 0.3), r: 70, t: 22};
  const x = d3.scaleLinear([Math.min(O.price, d3.min(rows, (r) => r.value)) * 0.9, d3.max(rows, (r) => r.value) * 1.02], [m.l, w - m.r]);
  const y = d3.scaleBand(rows.map((r) => r.bank), [m.t, h - 4]).padding(0.25);
  const g = svg.append('g').selectAll('g').data(rows).join('g').attr('transform', (r) => `translate(0,${y(r.bank)})`);
  g.append('text').attr('x', m.l - 8).attr('y', y.bandwidth() / 2).attr('dy', '.32em').attr('text-anchor', 'end').attr('class', 'strong').text((r) => r.bank);
  g.append('rect').attr('class', (r) => 'bank' + (r.value < O.price ? ' below' : '')).attr('x', m.l).attr('height', y.bandwidth()).attr('rx', 3).attr('width', (r) => Math.max(2, x(r.value) - m.l));
  g.append('text').attr('x', (r) => x(r.value) + 6).attr('y', y.bandwidth() / 2).attr('dy', '.32em').text((r) => usd(r.value));
  svg.append('line').attr('class', 'now').attr('x1', x(O.price)).attr('x2', x(O.price)).attr('y1', m.t - 6).attr('y2', h);
  svg.append('text').attr('x', x(O.price)).attr('y', 12).attr('text-anchor', 'middle').text('today ' + usd(O.price));
  tipOn(g.append('rect').attr('width', w).attr('height', y.bandwidth()).attr('fill', 'transparent'),
    (r) => [r.bank + ': ' + usd(r.value) + ' (' + r.kind + ')', pct(100 * (r.value / O.price - 1), 1) + ' from today', r.note, 'Reported ' + day(parse(r.date))]);
  const sc = $('#scenarios'); sc.replaceChildren();
  for (const s of O.scenarios) {
    const c = el('div', 'card sc ' + s.name.toLowerCase());
    c.append(el('h4', null, s.name + ' case, end of 2027'), el('div', 'v', usd(s.price)), el('p', 'muted', pct(100 * (s.price / O.price - 1), 1) + ' from today'), el('p', null, s.story));
    sc.append(c);
  }
  const st = O.stat_range;
  $('#ol-stat').textContent = `Our statistical range: if gold moves like it has in any year of the last 20, a year from now it would sit between ${usd(st.p10)} and ${usd(st.p90)} 8 times out of 10 (middle ${usd(st.p50)}). Funds' positioning today: ${O.cot_tilt.toLowerCase()}.`;
  const tb = $('#banktable tbody'); tb.replaceChildren();
  for (const r of rows) { const tr = el('tr'); for (const v of [r.bank, usd(r.value), r.kind, pct(100 * (r.value / O.price - 1), 1), day(parse(r.date)), r.note]) tr.append(el('td', null, v)); tb.append(tr); }
  const src = $('#ol-src'); src.replaceChildren('Sources: ');
  O.sources.forEach((u, i) => { const a = el('a', null, new URL(u).hostname.replace('www.', '')); a.href = u; a.target = '_blank'; a.rel = 'noopener nofollow'; src.append(a, i < O.sources.length - 1 ? ', ' : '. Bank views, not ours. Not financial advice.'); });
}

function drawAll() { hero(); heroArea(); news(); week(); yearChart(); rankChart(); signalChart(); cotStats(); cotChart(); outlook(); }

(async () => {
  const v = Math.floor(Date.now() / 600000); // re-download at most every 10 minutes
  const get = async (n) => { try { const r = await fetch(`data/${n}.json?v=${v}`); return r.ok ? r.json() : null; } catch { return null; } };
  const names = ['market', 'sentiment_parts', 'gold_prices', 'releases', 'event_stats', 'this_week'];
  const [news_, ...rest] = await Promise.all([get('news'), ...names.map(get)]);
  names.forEach((n, i) => (D[n] = rest[i]?.rows ?? []));
  const [cot, cs, ol] = await Promise.all(['cot', 'cot_summary', 'outlook'].map(get));
  D.cot = cot?.rows ?? []; D.cot_summary = cs; D.outlook = ol;
  D.news = news_?.rows ?? []; D.pulse = news_?.pulse; D.newsUpdated = news_?.updated; D.gold = news_?.gold;
  if (news_ && !news_.ai) $('#news-note').textContent += ' (This update used keyword tagging only.)';
  drawAll();
  if (location.hash.startsWith('#news-')) openNews(location.hash.slice(6));
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { yearChart(); rankChart(); signalChart(); cotChart(); outlook(); }, 150); });
})();
