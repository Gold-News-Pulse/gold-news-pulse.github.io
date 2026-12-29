// Paste a sign-up form link here (for example a Google Form) and every "Register free" button appears.
const REGISTER_URL = '';
const SUBSCRIBE_URL = 'https://www.youtube.com/@GoldNewsPulse?sub_confirmation=1';
if (REGISTER_URL) document.querySelectorAll('[data-register]').forEach((a) => { a.href = REGISTER_URL; a.hidden = false; });
// Shared by every page: phone menu and the gold-price contour artwork.
(() => {
  // dated notes appear once their last day has passed (UAE)
  const now = new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Dubai'}).format(new Date());
  document.querySelectorAll('[data-valid-to]').forEach((e) => { e.hidden = e.dataset.validTo >= now; });
  const b = document.querySelector('.menu-btn');
  if (b) {
    const set = (on) => { document.body.classList.toggle('menu-open', on); b.setAttribute('aria-expanded', String(on)); };
    b.addEventListener('click', () => set(!document.body.classList.contains('menu-open')));
    addEventListener('keydown', (e) => { if (e.key === 'Escape') set(false); });
    document.querySelectorAll('header nav a, .side a, .side [role=tab]').forEach((a) => a.addEventListener('click', () => set(false)));
  }
})();
// The last year of real gold closes, repeated as fading contour lines.
function goldContours(box, closes) {
  if (!box || !closes || closes.length < 10) return;
  const W = 1400, H = 620, ns = 'http://www.w3.org/2000/svg', lo = Math.min(...closes), hi = Math.max(...closes), svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('preserveAspectRatio', 'xMidYMid slice'); svg.setAttribute('aria-hidden', 'true');
  for (let k = 0; k < 16; k++) {
    const amp = 210 - k * 9, d = closes.map((c, i) => `${i ? 'L' : 'M'}${(W * i / (closes.length - 1)).toFixed(1)} ${(40 + k * 27 + amp * (hi - c) / (hi - lo)).toFixed(1)}`).join('');
    const p = document.createElementNS(ns, 'path'); p.setAttribute('d', d); p.setAttribute('opacity', (k ? .34 * (1 - k / 16) : .8).toFixed(3)); svg.append(p);
  }
  box.replaceChildren(svg);
}
