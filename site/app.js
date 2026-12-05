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
    const a = el('a', null, r.title); a.href = r.url; a.target = '_blank'; a.rel = 'noopener nofollow';
    const h = el('div'); h.append(a); li.append(h);
    li.append(el('p', 'why', r.why));
    const meta = el('div', 'meta');
    meta.append(el('span', null, r.source), el('span', null, ago(r.published)), el('span', 'tag ' + r.impact, r.impact + ' impact'), el('span', 'tag', r.category));
    li.append(meta); feed.append(li);
  }
  $('#more').hidden = rows.length <= shown;
}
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

function drawAll() { hero(); news(); week(); yearChart(); rankChart(); signalChart(); }

(async () => {
  const v = Math.floor(Date.now() / 600000); // re-download at most every 10 minutes
  const get = async (n) => { try { const r = await fetch(`data/${n}.json?v=${v}`); return r.ok ? r.json() : null; } catch { return null; } };
  const names = ['market', 'sentiment_parts', 'gold_prices', 'releases', 'event_stats', 'this_week'];
  const [news_, ...rest] = await Promise.all([get('news'), ...names.map(get)]);
  names.forEach((n, i) => (D[n] = rest[i]?.rows ?? []));
  D.news = news_?.rows ?? []; D.pulse = news_?.pulse; D.newsUpdated = news_?.updated;
  if (news_ && !news_.ai) $('#news-note').textContent += ' (This update used keyword tagging only.)';
  drawAll();
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { yearChart(); rankChart(); signalChart(); }, 150); });
})();
