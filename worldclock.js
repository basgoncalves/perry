// Clock tab: a flat world map with the time in every country, live day and night, and pinned places.
// zones.json lists each country's time zones (from the IANA database, one entry per different clock);
// the times come from the browser's own time-zone data, so daylight saving is right by itself.
(() => {
  const $ = id => document.getElementById(id);
  const el = (t, c, txt) => { const e = document.createElement(t); if (c) e.className = c; if (txt != null) e.textContent = txt; return e; };
  const KEY = 'perry.clock.pins', HOME = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const ALIAS = {uk: 'United Kingdom', england: 'United Kingdom', scotland: 'United Kingdom', wales: 'United Kingdom', britain: 'United Kingdom', 'great britain': 'United Kingdom', us: 'United States', usa: 'United States',
    'united states of america': 'United States', america: 'United States', uae: 'United Arab Emirates', holland: 'Netherlands', 'czech republic': 'Czechia', 'ivory coast': "Côte d'Ivoire", 'cape verde': 'Cabo Verde', burma: 'Myanmar',
    'türkiye': 'Turkey', macedonia: 'North Macedonia', swaziland: 'Eswatini', 'east timor': 'Timor-Leste', korea: 'South Korea', congo: 'DR Congo', india: 'India', vatican: 'Vatican City', macau: 'Macao'};
  // big or often-asked countries get their label on the map first
  const FIRST = ['US', 'BR', 'GB', 'IN', 'CN', 'JP', 'AU', 'ZA', 'RU', 'AT', 'PT', 'EG', 'NG', 'AR', 'MX', 'AE', 'KE', 'CA', 'ID', 'TR', 'ES', 'NZ', 'SA', 'KR', 'TH', 'DE', 'FR', 'IT', 'SE', 'PK', 'IS', 'CO', 'PE', 'CL', 'MA'];

  const WIDE = ['US', 'CA', 'RU', 'AU', 'BR', 'ID'], MINOR = ['Eucla', 'Lord Howe Island', 'Resolute', 'Blanc-Sablon', 'Cambridge Bay', 'Adak', 'Fernando de Noronha', 'Kerguelen'];
  const SHORT = {'United Kingdom': 'UK', 'United States': 'USA', 'United Arab Emirates': 'UAE'};

  let C = null, W = null, loading = null, pins = ['Austria', 'Portugal', 'United Kingdom', 'United States', 'Japan', 'Australia'], sel = null;
  try { const p = JSON.parse(localStorage.getItem(KEY)); if (Array.isArray(p)) pins = p; } catch (e) {}

  /* ---------- time ---------- */
  const fmts = {};
  const fmt = z => fmts[z] || (fmts[z] = new Intl.DateTimeFormat('en-GB', {timeZone: z, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric'}));
  function at(z, now = new Date()) {                                   // the wall clock in a zone; off = minutes ahead of UTC
    let p; try { p = Object.fromEntries(fmt(z).formatToParts(now).map(x => [x.type, +x.value])); } catch (e) { return null; }
    const wall = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
    return {wall: new Date(wall), off: Math.round((wall - Math.floor(now / 1000) * 1000) / 60000), hm: String(p.hour).padStart(2, '0') + ':' + String(p.minute).padStart(2, '0'), h: p.hour};
  }
  const day = t => t.wall.toLocaleDateString('en-GB', {timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short'});
  const hrs = m => { const a = Math.abs(m), h = Math.floor(a / 60), r = a % 60; return h + (r ? ':' + String(r).padStart(2, '0') : ''); };
  const utc = t => 'UTC' + (t.off ? (t.off < 0 ? '−' : '+') + hrs(t.off) : '');
  const diff = (t, me) => { const d = t.off - me.off; return d ? hrs(d) + ' h ' + (d > 0 ? 'ahead' : 'behind') : 'same time as you'; };
  const light = t => t.h >= 7 && t.h < 19 ? '☀' : '☾';

  /* ---------- data ---------- */
  const load = () => loading || (loading = Promise.all([fetch('zones.json').then(r => r.json()), PerryGlobe.world()]).then(([z, w]) => {
    W = w; const shape = c => w.find(s => c.id ? s.id === c.id : !s.id && (s.name === c.name || s.name === 'N. Cyprus' && c.name === 'Northern Cyprus'));
    C = z.map(c => { const s = shape(c); return {...c, s, z: c.z.map(([id, lat, lon, city]) => ({id, lat, lon, city})).filter(q => at(q.id))}; }).filter(c => c.z.length);
    C.forEach(c => { if (c.z.length === 1 && c.s) { c.z[0].lon = c.s.c[0]; c.z[0].lat = c.s.c[1]; } });
  }).catch(e => { loading = null; throw e; }));
  const plain = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z ]/g, ' ').replace(/\s+/g, ' ').trim();
  function find(q) {                                                   // a country, or a city that has a time zone of its own
    q = plain(q).replace(/^the /, ''); if (!q) return null;
    const alias = Object.keys(ALIAS).find(k => plain(k) === q), name = alias ? plain(ALIAS[alias]) : q;
    const c = C.find(x => plain(x.name) === name); if (c) return {name: c.name, c, z: c.z};
    for (const x of C) { const z = x.z.find(k => plain(k.city) === q); if (z) return {name: z.city, c: x, z: [z]}; }
    const id = (Intl.supportedValuesOf ? Intl.supportedValuesOf('timeZone') : []).find(k => plain(k.split('/').pop().replace(/_/g, ' ')) === q);
    return id ? {name: id.split('/').pop().replace(/_/g, ' '), c: null, z: [{id, city: ''}]} : null;
  }

  // "what time is it in Japan" in the chat
  async function say(place) {
    try { await load(); } catch (e) { return "I couldn't load the time zones, my lord."; }
    const f = find(place); if (!f) return `I don't have a clock for "${place}", my lord. Try the country, or its biggest city.`;
    const me = at(HOME), line = z => { const t = at(z.id); return `${t.hm} on ${day(t)} (${diff(t, me)})`; };
    if (f.z.length === 1) return `It's ${line(f.z[0])} in ${f.name}, my lord.`;
    return `${f.name} has ${f.z.length} different clocks, my lord:\n` + f.z.map(z => `• ${z.city}: ${line(z)}`).join('\n');
  }
  window.PerryClock = {say};

  /* ---------- map ---------- */
  let cv, g, w = 0, h = 0, k = 1, cx = 15, cy = 25, all, dirty = false;  // k = pixels per degree, cx/cy = the longitude and latitude in the middle
  const TOP = 84, BOT = -58, fitH = () => h / (TOP - BOT), minK = () => Math.min(w / 360, fitH());
  const px = lon => (lon - cx) * k + w / 2, py = lat => (cy - lat) * k + h / 2;
  function shapes() {
    all = new Path2D();
    W.forEach(s => {
      s.path = new Path2D();
      s.p.forEach(poly => poly.forEach(r => {
        let off = 0; const pts = [];
        for (let i = 0; i < r.length; i += 2) { if (i) { const d = r[i] - r[i - 2]; if (d > 180) off -= 360; else if (d < -180) off += 360; } pts.push([r[i] + off, r[i + 1]]); }
        if (Math.abs(off) > 180) pts.push([pts[pts.length - 1][0], -90], [pts[0][0], -90]);
        pts.forEach(([x, y], i) => i ? s.path.lineTo(x, y) : s.path.moveTo(x, y)); s.path.closePath();
      }));
      all.addPath(s.path);
    });
  }
  function clamp() {
    k = Math.min(40, Math.max(minK(), k)); cx = ((cx + 180) % 360 + 360) % 360 - 180;
    const half = h / 2 / k; cy = 2 * half >= TOP - BOT ? (TOP + BOT) / 2 : Math.min(TOP - half, Math.max(BOT + half, cy));
    cv.style.touchAction = k <= fitH() * 1.01 ? 'pan-y' : 'none';      // the page still scrolls until you zoom in
  }
  function sunAt(now) {                                                // where the sun is overhead
    const d = now / 864e5 - 10957.5, R = Math.PI / 180, M = (357.529 + .98560028 * d) * R, q = 280.459 + .98564736 * d;
    const L = (q + 1.915 * Math.sin(M) + .02 * Math.sin(2 * M)) * R, e = 23.439 * R;
    const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L)) / R, dec = Math.asin(Math.sin(e) * Math.sin(L)) / R;
    const gmst = 280.46062 + 360.98564737 * d; return {lon: ((ra - gmst + 180) % 360 + 360) % 360 - 180, lat: dec};
  }
  const later = () => { if (!dirty) { dirty = true; requestAnimationFrame(() => { dirty = false; draw(); }); } };
  const worlds = () => { const a = []; for (let s = Math.floor((cx - w / 2 / k + 180) / 360); s <= Math.floor((cx + w / 2 / k + 180) / 360); s++) a.push(s * 360); return a; };
  function draw() {
    if (!w || !C) return;
    const now = new Date(), pr = cv.width / w, sun = sunAt(now), R = Math.PI / 180;
    g.setTransform(pr, 0, 0, pr, 0, 0); g.fillStyle = '#0b2438'; g.fillRect(0, 0, w, h);
    const geo = s => g.setTransform(pr * k, 0, 0, -pr * k, pr * ((s - cx) * k + w / 2), pr * (cy * k + h / 2));
    const near = worlds().flatMap(s => [s - 360, s, s + 360]).filter((s, i, a) => a.indexOf(s) === i);   // outlines may cross the date line
    for (const s of near) {
      geo(s); g.fillStyle = '#3c6f86'; g.fill(all, 'evenodd');
      if (sel && sel.s) { g.fillStyle = '#ffc24a'; g.fill(sel.s.path, 'evenodd'); }
      g.lineWidth = .8 / k; g.strokeStyle = '#0b2438'; g.stroke(all);
    }
    g.setTransform(pr, 0, 0, pr, 0, 0);
    // night: the half of the world the sun is not on
    const tan = Math.tan((Math.abs(sun.lat) < .1 ? .1 * (sun.lat < 0 ? -1 : 1) : sun.lat) * R), edge = sun.lat < 0 ? 400 : -400;
    g.beginPath(); g.moveTo(-2, py(edge));
    for (let x = -2; x <= w + 2; x += 3) g.lineTo(x, py(Math.atan(-Math.cos(((x - w / 2) / k + cx - sun.lon) * R) / tan) / R));
    g.lineTo(w + 2, py(edge)); g.closePath(); g.fillStyle = 'rgba(3,7,16,.62)'; g.fill();
    for (const s of near) { const x = px(sun.lon + s), y = py(sun.lat); g.beginPath(); g.arc(x, y, 7, 0, 7); g.fillStyle = '#ffd76a'; g.shadowColor = '#ffd76a'; g.shadowBlur = 16; g.fill(); g.shadowBlur = 0; }

    // labels: the most important first, each only where it does not cover another
    const used = [[w - 27, 26, h - 72, 80]], rank = c => c === sel ? -2 : pins.includes(c.name) ? -1 : FIRST.includes(c.cc) ? FIRST.indexOf(c.cc) : 100 - Math.min(60, Math.log2((c.s ? c.s.a : 0) + 1) * 6) + (c.s ? 0 : 60);
    const list = C.flatMap(c => c.z.map((z, i) => ({c, z, r: c === sel ? -2 + (i ? .1 : 0) : MINOR.includes(z.city) ? 160 : i ? (WIDE.includes(c.cc) ? 36 : 110) + i : rank(c)}))).sort((a, b) => a.r - b.r);
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
    for (const {c, z, r} of list) {
      if (!c.s && r > 0 && k < 5) continue;                            // small islands wait until you zoom in
      for (const s of near) {
        let x = px(z.lon + s), y = py(z.lat); if (x < 14 || x > w - 14 || y < 12 || y > h - 12) continue;
        const name = z === c.z[0] && !(c === sel && c.z.length > 1) ? SHORT[c.name] || c.name : z.city, t = at(z.id, now);
        g.font = '600 10px system-ui,sans-serif'; const a = g.measureText(name).width; g.font = '700 13px system-ui,sans-serif'; const m = Math.max(a, g.measureText(t.hm).width) / 2 + 4;
        // an important label may step aside a little to fit next to its neighbour
        const free = ([dx, dy]) => x + dx >= m && x + dx <= w - m && !used.some(u => Math.abs(u[0] - x - dx) < u[1] + m && Math.abs(u[2] - y - dy) < (u[3] || 28));
        const step = (r < 40 ? [[0, 0], [0, -8], [0, 8], [-10, -4], [10, -4], [-10, 8], [10, 8], [-16, -8], [16, 8]] : [[0, 0]]).find(free); if (!step) continue; x += step[0]; y += step[1];
        used.push([x, m, y]); g.lineWidth = 3; g.strokeStyle = 'rgba(4,10,20,.85)';
        g.strokeText(t.hm, x, y + 6); g.fillStyle = c === sel || pins.includes(c.name) ? '#ffd98a' : '#fff'; g.fillText(t.hm, x, y + 6);
        g.font = '600 10px system-ui,sans-serif'; g.strokeText(name, x, y - 6); g.fillStyle = '#cfe6f2'; g.fillText(name, x, y - 6);
      }
    }
  }
  function zoom(f, x = w / 2, y = h / 2) {                             // keep the point under the finger where it is
    const lon = (x - w / 2) / k + cx, lat = cy - (y - h / 2) / k; k = Math.min(40, Math.max(minK(), k * f));
    cx = lon - (x - w / 2) / k; cy = lat + (y - h / 2) / k; clamp(); later();
  }
  function tap(x, y) {
    const lon = (x - w / 2) / k + cx, lat = cy - (y - h / 2) / k;
    g.setTransform(1, 0, 0, 1, 0, 0);
    const lons = [-720, -360, 0, 360, 720].map(s => lon + s);
    let hit = C.find(c => c.s && lons.some(l => g.isPointInPath(c.s.path, l, lat, 'evenodd')));
    if (!hit) {                                                        // near a small country or an island's label
      let best = 26; C.forEach(c => c.z.forEach(z => lons.forEach(l => { const d = Math.hypot(l - z.lon, lat - z.lat) * k; if (d < best) { best = d; hit = c; } })));
    }
    if (hit) pick(hit);
  }
  function gestures() {
    const f = new Map(); let moved = 0, pinch = 0;
    const pos = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); if (!f.size) moved = 0; f.set(e.pointerId, pos(e)); pinch = 0; });
    cv.addEventListener('pointermove', e => {
      const a = f.get(e.pointerId); if (!a) return; const b = pos(e); f.set(e.pointerId, b);
      if (f.size === 2) { const [p, q] = [...f.values()], d = Math.hypot(p[0] - q[0], p[1] - q[1]); if (pinch) zoom(d / pinch, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2); pinch = d; moved = 99; return; }
      moved += Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1]); cx -= (b[0] - a[0]) / k; cy += (b[1] - a[1]) / k; clamp(); later();
    });
    const up = e => { if (!f.delete(e.pointerId)) return; pinch = 0; if (!f.size && moved < 8 && e.type === 'pointerup') tap(...pos(e)); };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('wheel', e => { e.preventDefault(); zoom(e.deltaY > 0 ? .87 : 1.15, ...pos(e)); }, {passive: false});
    $('wc-in').onclick = () => zoom(1.6); $('wc-out').onclick = () => zoom(1 / 1.6);
    $('wc-all').onclick = () => { k = 0; clamp(); later(); };
  }

  /* ---------- lists ---------- */
  function row(c, z, me, onclick) {
    const t = at(z.id), r = el(onclick ? 'button' : 'div', 'wc-row' + (c === sel && onclick ? ' on' : '')), mid = el('span', 'wc-mid');
    mid.append(el('b', null, onclick ? c.name : c.z.length > 1 ? z.city : c.name), el('small', null, (onclick && c.z.length > 1 ? z.city + ' · ' + c.z.length + ' time zones · ' : '') + day(t) + ' · ' + diff(t, me)));
    const right = el('span', 'wc-right'); right.append(el('b', null, t.hm), el('small', null, utc(t)));
    const i = el('i', t.h >= 7 && t.h < 19 ? 'sun' : '', light(t)); i.setAttribute('aria-hidden', 'true');
    r.append(i, mid, right); if (onclick) r.onclick = onclick; return r;
  }
  function detail() {
    const box = $('wc-pick'); box.innerHTML = ''; box.hidden = !sel; if (!sel) return;
    const head = el('div', 'wc-head'), on = pins.includes(sel.name), b = el('button', 'btn small ghost', on ? '★ Pinned' : '☆ Pin');
    b.setAttribute('aria-pressed', String(on));
    b.onclick = () => { pins = on ? pins.filter(p => p !== sel.name) : [...pins, sel.name]; try { localStorage.setItem(KEY, JSON.stringify(pins)); } catch (e) {} lists(); later(); };
    head.append(el('h3', null, sel.name), b); box.append(head); const me = at(HOME); sel.z.forEach(z => box.append(row(sel, z, me)));
  }
  function lists() {
    const me = at(HOME), p = $('wc-pins'), a = $('wc-list'), q = plain($('wc-q').value);
    p.innerHTML = ''; pins.map(n => C.find(c => c.name === n)).filter(Boolean).forEach(c => p.append(row(c, c.z[0], me, () => pick(c, true))));
    if (!p.children.length) p.append(el('p', 'hint', 'Tap a country, then ☆ Pin, to keep it here.'));
    // whole-word starts only, and nicknames (usa, uk) and country names before cities
    const alias = q ? Object.keys(ALIAS).filter(x => plain(x).startsWith(q)).map(x => ALIAS[x]) : [], top = a.scrollTop, starts = n => (' ' + plain(n)).includes(' ' + q);
    const city = c => c.z.find(z => starts(z.city)), score = c => !q ? 0 : alias.includes(c.name) || plain(c.name).startsWith(q) ? 0 : starts(c.name) ? 1 : city(c) ? 2 : 9;
    const hits = C.filter(c => score(c) < 9).sort((x, y) => score(x) - score(y));
    a.innerHTML = ''; hits.forEach(c => a.append(row(c, q && score(c) === 2 && city(c) || c.z[0], me, () => pick(c, true))));
    if (!hits.length) a.append(el('p', 'hint', 'No country by that name.')); a.scrollTop = top; detail();
  }
  function pick(c, turn) {
    sel = c; lists();
    if (turn) { cx = c.z[0].lon; cy = c.z[0].lat; k = Math.max(k, fitH() * 1.6); clamp(); cv.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center'}); }
    later();
  }

  /* ---------- start ---------- */
  let minute = -1;
  function tick() {
    if (!C || !cv.offsetParent || document.hidden) return;
    const now = new Date(), t = at(HOME, now);
    $('wc-now').textContent = t.hm + ':' + String(t.wall.getUTCSeconds()).padStart(2, '0');
    if (minute !== Math.floor(now / 6e4)) { minute = Math.floor(now / 6e4); $('wc-date').textContent = t.wall.toLocaleDateString('en-GB', {timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'}) + ' · ' + HOME.split('/').pop().replace(/_/g, ' ') + ' · ' + utc(t); lists(); later(); }
  }
  async function open() {
    try { await load(); } catch (e) { $('wc-date').textContent = 'The map could not load. Check the connection and open this page again.'; return; }
    if (all) return; shapes(); gestures();
    const mine = C.flatMap(c => c.z).find(z => z.id === HOME); if (mine) { cx = mine.lon; cy = mine.lat; }
    k = Math.max(w / 360, fitH()); clamp(); $('wc-q').oninput = lists; tick(); setInterval(tick, 1000); document.addEventListener('visibilitychange', tick);
  }
  window.addEventListener('DOMContentLoaded', () => {
    cv = $('wc-map'); if (!cv) return; g = cv.getContext('2d');
    new ResizeObserver(() => {                                         // also fires when the tab is first shown
      if (!cv.clientWidth) return; w = cv.clientWidth; h = cv.clientHeight; const pr = Math.min(devicePixelRatio || 1, 2); cv.width = w * pr; cv.height = h * pr;
      if (all) { clamp(); draw(); tick(); } else open();
    }).observe(cv);
  });
})();
