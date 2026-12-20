'use strict';
const tg = window.Telegram && window.Telegram.WebApp;
try { if (tg) { tg.ready(); tg.expand(); } } catch (e) {}

/* ================= yordamchilar ================= */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = n => Math.round(Number(n) || 0).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
const thumb = (u, w) => (u && u.includes('/photo/')) ? u + (u.includes('?') ? '&' : '?') + 'w=' + w : u;
const store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
};
const cloud = {
  set(k, v) { try { tg && tg.CloudStorage && tg.CloudStorage.setItem(k, v); } catch (e) {} },
  get(keys, cb) { try { if (tg && tg.CloudStorage && tg.isVersionAtLeast('6.9')) return tg.CloudStorage.getItems(keys, (e, r) => cb(e ? {} : r || {})); } catch (e) {} cb({}); },
};
const prefs = { lang: 'uz', theme: 'light' };
function t(k, v) {
  let s = T[prefs.lang] && T[prefs.lang][k];
  if (s === undefined) s = T.uz[k];
  if (s === undefined) return k;
  if (v) for (const x in v) s = s.split('{' + x + '}').join(v[x]);
  return s;
}
const L = (uz, ru) => (prefs.lang === 'ru' && ru) ? ru : uz;
const pname = p => L(p.name, p.name_ru);
const pdesc = p => L(p.description, p.description_ru);
const cname = c => L(c.name_uz, c.name_ru);
const sname = s => L(s.name, s.name_ru);
const sdesc = s => L(s.desc, s.desc_ru);
const money = n => num(n) + '\u00a0' + t('cur');
const ic = (n, c = '') => `<svg class="ic ${c}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const fmtDate = iso => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? (+m[3]) + ' ' + T.months[prefs.lang][+m[2] - 1] : ''; };
const fmtDT = s => { const m = /^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})/.exec(s || ''); return m ? fmtDate(m[1]) + ', ' + m[2] : s || ''; };
const dayDiff = (a, b) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 864e5);
const hap = (k = 'light') => { try { tg && tg.HapticFeedback && (k === 'ok' ? tg.HapticFeedback.notificationOccurred('success') : tg.HapticFeedback.impactOccurred(k)); } catch (e) {} };

let toastT;
function toast(m, bad) {
  const el = $('#toast'); el.innerHTML = (bad ? '' : ic('sparkle', 's18')) + '<span></span>'; el.lastChild.textContent = m;
  el.className = 'toast show' + (bad ? ' bad' : '');
  clearTimeout(toastT); toastT = setTimeout(() => el.className = 'toast', 2600);
}
async function api(path, { method = 'GET', json, body, headers = {} } = {}) {
  const h = { 'X-Init-Data': (tg && tg.initData) || '', 'X-Lang': prefs.lang, ...headers };
  if (json !== undefined) h['Content-Type'] = 'application/json';
  let r;
  try { r = await fetch(path, { method, headers: h, body: json !== undefined ? JSON.stringify(json) : body }); }
  catch (e) { throw new Error(t('net_err')); }
  let j = null; try { j = await r.json(); } catch (e) {}
  if (!r.ok) {
    const d = j && j.detail;
    const err = new Error(typeof d === 'string' ? d : Array.isArray(d) ? t('check_data') : t('generic_err'));
    err.status = r.status; throw err;
  }
  return j;
}
const ask = m => new Promise(res => {
  if (tg && tg.showConfirm && tg.isVersionAtLeast && tg.isVersionAtLeast('6.2')) tg.showConfirm(m, res);
  else res(window.confirm(m));
});
function openTg(u) { if (tg && tg.openTelegramLink && /^https:\/\/t\.me\//.test(u)) tg.openTelegramLink(u); else window.open(u, '_blank'); }
function openLink(u) { if (tg && tg.openLink) tg.openLink(u); else window.open(u, '_blank'); }

/* ranglar */
const COLORS = {qora:['#1c1c1e','Чёрный'],oq:['#ffffff','Белый'],qizil:['#e5484d','Красный'],"ko'k":['#2f6df6','Синий'],yashil:['#22a559','Зелёный'],sariq:['#f5c518','Жёлтый'],pushti:['#ff7eb6','Розовый'],binafsha:['#8b5cf6','Фиолетовый'],kulrang:['#9a9a9f','Серый'],jigarrang:['#8b5a2b','Коричневый'],"to'q sariq":['#fb923c','Оранжевый'],apelsin:['#fb923c','Оранжевый'],zangori:['#38bdf8','Голубой'],shaffof:['#dbeafe','Прозрачный'],oltin:['#d4a72c','Золотой'],kumush:['#c0c0c8','Серебряный']};
const RU2UZ = {'чёрный':'qora','черный':'qora','белый':'oq','красный':'qizil','синий':"ko'k",'зелёный':'yashil','зеленый':'yashil','жёлтый':'sariq','желтый':'sariq','розовый':'pushti','фиолетовый':'binafsha','серый':'kulrang','коричневый':'jigarrang','оранжевый':'apelsin','голубой':'zangori','прозрачный':'shaffof','золотой':'oltin','серебряный':'kumush'};
function colorKey(c) { const k = String(c).trim().toLowerCase().replace(/[’‘ʻʼ`´]/g, "'"); return COLORS[k] ? k : (RU2UZ[k] || null); }
const swatch = c => { const k = colorKey(c); return k ? `<span class="sw" style="background:${COLORS[k][0]}"></span>` : ''; };
const cdisp = c => { const k = colorKey(c); return (prefs.lang === 'ru' && k) ? COLORS[k][1] : c; };

/* ================= holat ================= */
const state = { cfg: { store_name: "3D Do'kon", contact: {} }, me: { is_admin: false }, products: [], cats: [], promos: [], sets: [], today: '', pdays: 3,
  q: '', cat: 'all', promoF: null, loading: true, tab: 'home', ts: 0, my: null };
const cart = { items: [] };
const favs = new Set();
try { (JSON.parse(store.get('cart3') || '[]') || []).forEach(i => i && i.id && cart.items.push({ kind: i.kind === 's' ? 's' : 'p', id: +i.id, qty: Math.max(1, +i.qty || 1), color: String(i.color || '') })); } catch (e) {}
try { (JSON.parse(store.get('favs') || '[]') || []).forEach(i => favs.add(+i)); } catch (e) {}
const saveCart = () => store.set('cart3', JSON.stringify(cart.items));
const saveFavs = () => store.set('favs', JSON.stringify([...favs]));
const cartCount = () => cart.items.reduce((a, i) => a + i.qty, 0);

/* ================= narx (server pricing.py bilan bir xil qoidalar) ================= */
const disc = (base, pct) => pct <= 0 ? base : Math.floor((Math.floor(base * (100 - pct) / 100) + 50) / 100) * 100;
function pctFor(p, qty) {
  let best = p.sale_pct || 0, title = L(p.sale_title_uz, p.sale_title_ru);
  for (const tr of p.tiers || []) if (qty >= tr.min && tr.pct > best) { best = tr.pct; title = L(tr.title_uz, tr.title_ru); }
  return { pct: best, title };
}
function priceCart(items) {
  const prod = new Map(state.products.map(p => [p.id, p])), sets = new Map(state.sets.map(s => [s.id, s]));
  const merged = new Map();
  for (const it of items) {
    const color = it.kind === 's' ? '' : (it.color || ''), key = it.kind + ':' + it.id + ':' + color, m = merged.get(key);
    if (m) m.qty += it.qty; else merged.set(key, { kind: it.kind, id: it.id, qty: it.qty, color });
  }
  const pq = new Map();
  for (const m of merged.values()) if (m.kind === 'p') pq.set(m.id, (pq.get(m.id) || 0) + m.qty);
  const remaining = new Map(state.products.map(p => [p.id, p.stock])); let lead = 0;
  const take = (pid, need) => {
    const got = Math.min(need, remaining.get(pid) || 0); remaining.set(pid, (remaining.get(pid) || 0) - got);
    if (got < need) { const p = prod.get(pid); lead = Math.max(lead, p ? p.lead_days : state.pdays); }
    return got;
  };
  const lines = [], gifts = [], done = new Set(), missing = []; let total = 0, discount = 0;
  for (const m of merged.values()) {
    if (m.kind === 'p') {
      const p = prod.get(m.id); if (!p || !p.active) { missing.push(m); continue; }
      const { pct, title } = pctFor(p, pq.get(m.id)), unit = disc(p.price, pct), ready = take(m.id, m.qty);
      lines.push({ k: 'p', id: m.id, p, qty: m.qty, color: m.color, base: p.price, unit, pct, total: unit * m.qty, ready, promo: title });
      total += unit * m.qty; discount += (p.price - unit) * m.qty;
      if (!done.has(m.id)) {
        done.add(m.id);
        for (const b of p.bonuses || []) if (pq.get(m.id) >= b.min) {
          const bp = prod.get(b.pid); if (!bp || !bp.active) continue;
          gifts.push({ k: 'b', id: bp.id, p: bp, qty: b.qty, color: '', unit: 0, total: 0, ready: take(bp.id, b.qty), promo: L(b.title_uz, b.title_ru) });
        }
      }
    } else {
      const s = sets.get(m.id); if (!s || s.broken) { missing.push(m); continue; }
      let ok = true; for (const it of s.items) if (take(it.id, it.qty * m.qty) < it.qty * m.qty) ok = false;
      lines.push({ k: 's', id: m.id, s, qty: m.qty, color: '', base: s.full, unit: s.price, pct: s.pct, total: s.price * m.qty, ready: ok ? m.qty : 0 });
      total += s.price * m.qty; discount += Math.max(0, s.full - s.price) * m.qty;
    }
  }
  const all = [...lines, ...gifts], preorder = all.some(l => l.ready < l.qty);
  return { lines: all, total, discount, preorder, lead: preorder ? (lead || state.pdays) : 0, missing };
}
function sanitizeCart() {
  const before = JSON.stringify(cart.items);
  cart.items = cart.items.filter(i => i.kind === 's' ? state.sets.some(s => s.id === i.id && !s.broken) : state.products.some(p => p.id === i.id && p.active));
  for (const i of cart.items) if (i.kind === 'p') { const p = state.products.find(x => x.id === i.id); if (p.colors.length && !p.colors.includes(i.color)) i.color = p.colors[0]; if (!p.colors.length) i.color = ''; }
  if (before !== JSON.stringify(cart.items)) saveCart();
}
function addToCart(kind, id, qty, color, btn) {
  const ex = cart.items.find(i => i.kind === kind && i.id === id && i.color === (color || ''));
  const cap = kind === 's' ? 20 : 50;
  if (ex) ex.qty = Math.min(cap, ex.qty + qty); else cart.items.push({ kind, id, qty, color: color || '' });
  saveCart(); hap('light'); toast(t('added_cart')); renderNav(true);
  if (btn) { btn.classList.remove('done'); void btn.offsetWidth; btn.classList.add('done'); }
  if (state.tab === 'cart') renderCart();
}

/* ================= til va mavzu ================= */
function detectLang() {
  const saved = store.get('lang'); if (saved === 'uz' || saved === 'ru') return saved;
  const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param, m = sp && /_(ru|uz)$/.exec(sp);
  if (m) return m[1];
  const lc = (tg && tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code) || navigator.language || '';
  return /^ru/i.test(lc) ? 'ru' : 'uz';
}
function systemDark() { return tg && tg.colorScheme ? tg.colorScheme === 'dark' : !!(window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches); }
function applyTheme(anim) {
  document.documentElement.dataset.theme = prefs.theme;
  $('#themeBtn').innerHTML = ic(prefs.theme === 'dark' ? 'sun' : 'moon');
  $('#themeBtn').setAttribute('aria-label', t(prefs.theme === 'dark' ? 'theme_to_light' : 'theme_to_dark'));
  const col = prefs.theme === 'dark' ? '#e8285a' : '#ff5c99';
  try { const m = $('meta[name=theme-color]'); if (m) m.content = col; if (tg) { tg.setHeaderColor(col); tg.setBackgroundColor(getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()); } } catch (e) {}
  if (anim) { const b = $('#themeBtn'); b.classList.remove('spin'); void b.offsetWidth; b.classList.add('spin'); }
}
function toggleTheme() { prefs.theme = prefs.theme === 'dark' ? 'light' : 'dark'; store.set('theme', prefs.theme); cloud.set('theme', prefs.theme); applyTheme(true); hap('light'); }
function setLang(v) {
  prefs.lang = v; store.set('lang', v); cloud.set('lang', v); document.documentElement.lang = v;
  applyStatic(); renderAll(); hap('light');
  if (window.adminRerender) window.adminRerender();
  if (cur) renderDetail();
}
$('#langBtn').onclick = () => setLang(prefs.lang === 'ru' ? 'uz' : 'ru');
$('#themeBtn').onclick = toggleTheme;
try { if (tg) tg.onEvent('themeChanged', () => { if (!store.get('theme')) { prefs.theme = systemDark() ? 'dark' : 'light'; applyTheme(); } }); } catch (e) {}

function applyStatic() {
  $('#langBtn').dataset.lang = prefs.lang;
  $('#langBtn').setAttribute('aria-label', t('language'));
  $('#brandSub').textContent = t('brand_sub');
  $('#adminBadge').textContent = t('admin');
  $('#q').placeholder = t('search');
  $('#contactTop').setAttribute('aria-label', t('contact'));
  $('#fab').innerHTML = ic('plus', 's22') + t('fab');
  applyTheme();
}

/* ================= qatlamlar ================= */
const layers = [];
function syncBack() { try { if (tg && tg.BackButton) layers.length ? tg.BackButton.show() : tg.BackButton.hide(); } catch (e) {} }
function pushLayer(el, onClose) { el.classList.add('open'); layers.push({ el, onClose }); syncBack(); }
function popLayer() { const l = layers.pop(); if (!l) return; l.el.classList.remove('open'); if (l.onClose) l.onClose(); syncBack(); }
function closeAll() { while (layers.length) popLayer(); }
try { if (tg && tg.BackButton) tg.BackButton.onClick(popLayer); } catch (e) {}
const sheetWrap = $('#sheetWrap');
function openSheet(html) { const s = $('#sheet'); s.onclick = null; s.innerHTML = html; s.scrollTop = 0; if (!layers.some(l => l.el === sheetWrap)) pushLayer(sheetWrap); }
$('#sheetBd').onclick = () => { if (layers.length && layers[layers.length - 1].el === sheetWrap) popLayer(); };
function confetti() {
  const box = $('#confetti'), cols = ['#ff3b82', '#ff78ab', '#e11d48', '#ffd1e3', '#ff9ec4', '#fff'];
  for (let i = 0; i < 34; i++) {
    const e = document.createElement('i'), s = 10 + Math.random() * 16;
    e.style.cssText = `left:${Math.random() * 100}%;width:${s}px;height:${s}px;color:${cols[i % cols.length]};--dx:${(Math.random() - .5) * 120}px;--rot:${Math.random() * 720 - 360}deg;animation-duration:${2.4 + Math.random() * 2}s;animation-delay:${Math.random() * .6}s`;
    e.innerHTML = `<svg viewBox="0 0 24 24"><use href="#i-${i % 3 === 0 ? 'flower' : i % 3 === 1 ? 'heart' : 'sparkle'}"/></svg>`;
    box.appendChild(e);
  }
  setTimeout(() => box.innerHTML = '', 5200);
}

/* ================= aloqa ================= */
function contactCard(title) {
  const c = state.cfg.contact || {}, rows = [];
  if (c.phone) rows.push(`<a class="crow" href="tel:${esc(c.tel)}"><span class="ci p">${ic('phone', 's20')}</span><span><small>${t('contact_phone')}</small><b>${esc(c.phone)}</b></span></a>`);
  if (c.tg_url) rows.push(`<a class="crow" href="${esc(c.tg_url)}" data-tg="${esc(c.tg_url)}"><span class="ci t">${ic('send', 's20')}</span><span><small>Telegram</small><b>${esc(c.tg_label || c.tg_url)}</b></span></a>`);
  return rows.length ? `<div class="contact"><h4>${title || t('contact')}</h4>${rows.join('')}</div>` : '';
}
$('#contactTop').onclick = () => openSheet(`<div class="grab"></div><h2>${t('contact')}</h2>${contactCard(t('contact_us'))}`);

/* ================= do'kon (bosh sahifa) ================= */
const catOf = p => state.cats.some(c => c.id === p.category) ? p.category : 'none';
const isNew = pr => !pr.live;
function stockChip(p) {
  return p.stock > 0 ? `<span class="stk">${ic('check')}${t('in_stock', { n: p.stock })}</span>` : `<span class="stk pre">${ic('clock')}${t('on_order')}</span>`;
}
function card(p, i) {
  const n = p.photos.length, pct = p.sale_pct, fav = favs.has(p.id), adm = state.me.is_admin;
  return `<article class="card ${p.active ? '' : 'off'}" data-id="${p.id}" style="animation-delay:${Math.min(i, 8) * 45}ms">
    <div class="ph">
      ${n ? `<img src="${esc(thumb(p.photos[0], 400))}" alt="${esc(pname(p))}" loading="lazy">` : `<div class="noimg">${ic('flower', 's64')}</div>`}
      ${pct ? `<span class="off-badge">${ic('sparkle')}-${pct}%</span>` : ''}
      ${!adm ? `<button class="fav ${fav ? 'on' : ''}" data-fav="${p.id}" aria-label="${t('favorite')}">${ic('heart', 's20')}</button>` : ''}
      ${!p.active ? `<span class="hid">${t('hidden')}</span>` : ''}
      ${stockChip(p)}
      ${adm ? `<button class="pen" data-edit="${p.id}" aria-label="${t('edit')}">${ic('edit', 's16')}</button>` : ''}
    </div>
    <div class="inf"><h3>${esc(pname(p))}</h3>${pdesc(p) ? `<p>${esc(pdesc(p))}</p>` : ''}</div>
    <div class="pbar"><span class="pp"><span class="amt">${num(p.sale_price)}<small>${t('cur')}</small></span>${pct ? `<del>${num(p.price)}</del>` : ''}</span>
      ${adm ? '' : `<button class="add" data-add="${p.id}" aria-label="${t('add_cart')}">${ic('bag', 's18')}</button>`}</div>
  </article>`;
}
function daysLeftTxt(end) {
  if (!end) return '';
  const d = dayDiff(state.today, end);
  return d <= 0 ? t('ends_today') : d === 1 ? t('ends_tomorrow') : d <= 5 ? t('days_left', { n: d }) : t('until_date', { d: fmtDate(end) });
}
function promoCard(pr, i) {
  const bonus = pr.type === 'bonus';
  const big = bonus ? ic('gift', 's44') : '-' + pr.percent + '%';
  let title = L(pr.title_uz, pr.title_ru);
  const bn = L(pr.bonus_name, pr.bonus_name_ru);
  if (!title) title = pr.type === 'percent' ? t('promo_t_pct', { p: pr.percent }) : pr.type === 'bulk' ? t('promo_t_bulk', { p: pr.percent }) : t('promo_t_bonus');
  const sub = pr.type === 'bulk' ? t('promo_s_bulk', { n: pr.min_qty, p: pr.percent }) : bonus ? t('promo_s_bonus', { n: pr.min_qty, q: pr.bonus_qty, name: bn })
    : (pr.products.length ? t('promo_s_some', { n: pr.products.length }) : t('promo_s_all'));
  const until = daysLeftTxt(pr.end);
  return `<button class="pc v${i % 4}" data-promo="${pr.id}"><span class="big">${big}</span><span class="spark">${ic('sparkle', 's22')}</span><span class="spark b">${ic('sparkle')}</span>
    <span><h4>${esc(title)}</h4><p>${esc(sub)}</p></span>${until ? `<span class="until">${ic('clock', 's16')}${until}</span>` : ''}</button>`;
}
function setCard(s) {
  const imgs = (s.photos.length ? s.photos : s.items.map(i => i.photo).filter(Boolean)).slice(0, 2);
  const collage = imgs.length ? `<div class="collage ${imgs.length === 1 ? 'n1' : ''}">${imgs.map(u => `<img src="${esc(thumb(u, 400))}" alt="" loading="lazy">`).join('')}</div>` : `<div class="noimg">${ic('gift', 's64')}</div>`;
  return `<button class="sc" data-set="${s.id}"><div class="ph">${collage}${s.save > 0 ? `<span class="save">${ic('sparkle', 's16')}${t('you_save', { p: money(s.save) })}</span>` : ''}${!s.active ? `<span class="hid">${t('hidden')}</span>` : ''}</div>
    <div class="inf2"><b>${esc(sname(s))}</b><small>${t('set_items', { n: s.items.reduce((a, i) => a + i.qty, 0) })} · ${s.ready ? t('in_stock_short') : t('on_order')}</small></div>
    <div class="pbar"><span class="pp"><span class="amt">${num(s.price)}<small>${t('cur')}</small></span>${s.save > 0 ? `<del>${num(s.full)}</del>` : ''}</span></div></button>`;
}
function promoProducts(pr) { return pr.products.length ? state.products.filter(p => pr.products.includes(p.id)) : state.products; }
function renderHome() {
  const admin = state.me.is_admin, grid = $('#grid');
  // aksiyalar
  const live = state.promos.filter(p => p.live && p.active);
  $('#promoSec').innerHTML = live.length && !state.loading ? `<div class="sec-h"><h3>${ic('tag')}${t('promos')}</h3></div><div class="hscroll">${live.map(promoCard).join('')}</div>` : '';
  // setlar
  const sets = state.sets.filter(s => admin || (s.active && !s.broken));
  $('#setSec').innerHTML = sets.length && !state.loading ? `<div class="sec-h"><h3>${ic('gift')}${t('sets')}</h3></div><div class="hscroll"><div class="sets">${sets.map(setCard).join('')}</div></div>` : '';
  // kategoriyalar
  const el = $('#cats');
  if (state.loading) { el.hidden = true; }
  else {
    const counts = {}; state.products.forEach(p => { const k = catOf(p); counts[k] = (counts[k] || 0) + 1; });
    const list = state.cats.filter(c => admin || counts[c.id]), hasNone = !!counts.none;
    if (state.cat === 'none' && !hasNone) state.cat = 'all';
    if (typeof state.cat === 'number' && !list.some(c => c.id === state.cat)) state.cat = 'all';
    const chip = (id, label) => `<button class="cat ${state.cat === id ? 'on' : ''}" data-cat="${id}">${label}</button>`;
    el.hidden = !(list.length || admin);
    el.innerHTML = chip('all', t('cat_all')) + list.map(c => chip(c.id, (c.emoji ? esc(c.emoji) + ' ' : '') + esc(cname(c)))).join('')
      + (hasNone && list.length ? chip('none', t('cat_other')) : '') + (admin ? `<button class="cat adm" data-catmgr>${ic('edit', 's16')} ${t('cat_manage')}</button>` : '');
  }
  // filtr
  const pf = state.promoF && state.promos.find(p => p.id === state.promoF);
  if (state.promoF && !pf) state.promoF = null;
  $('#filterChip').innerHTML = pf ? `<span class="fchip">${ic('tag', 's16')}${esc(L(pf.title_uz, pf.title_ru) || t('promos'))}<button data-clearf aria-label="${t('close')}">${ic('x')}</button></span>` : '';
  if (state.loading) {
    grid.innerHTML = Array(4).fill('<div class="card sk"><div class="ph"></div><div class="inf"></div><div class="pbar"></div></div>').join('');
    $('#empty').hidden = true; return;
  }
  const q = state.q.trim().toLowerCase(), allow = pf ? new Set(promoProducts(pf).map(p => p.id)) : null;
  const list = state.products.filter(p => (state.cat === 'all' || catOf(p) === state.cat) && (!allow || allow.has(p.id)) &&
    (!q || [p.name, p.name_ru, p.description, p.description_ru].some(x => (x || '').toLowerCase().includes(q))));
  grid.innerHTML = list.map(card).join('');
  $('#empty').hidden = list.length > 0;
  $('#emptyTitle').textContent = t('empty_title');
  $('#emptySub').textContent = (q || state.cat !== 'all' || pf) ? t('empty_search') : (admin ? t('empty_admin') : t('empty_soon'));
  $('#contactSlot').innerHTML = contactCard();
}
function renderFavs() {
  const el = $('#viewFavs'), list = state.products.filter(p => favs.has(p.id) && p.active);
  el.innerHTML = `<div class="oh"><h2>${t('tab_favs')}</h2></div>` + (list.length ? `<div class="grid">${list.map(card).join('')}</div>`
    : `<div class="empty"><div class="ico">${ic('heart', 's44')}</div><b>${t('favs_empty')}</b>${t('favs_empty_sub')}<button class="cta" data-goto="home">${t('start_shopping')}</button></div>`);
}
function toggleFav(id, btn) {
  if (favs.has(id)) favs.delete(id); else { favs.add(id); hap('light'); }
  saveFavs();
  $$(`[data-fav="${id}"],.fav2[data-id="${id}"]`).forEach(b => { b.classList.toggle('on', favs.has(id)); b.classList.remove('pop'); void b.offsetWidth; b.classList.add('pop'); });
  if (state.tab === 'favs') renderFavs();
  renderNav();
}
$('#viewHome').addEventListener('click', homeClick);
$('#viewFavs').addEventListener('click', homeClick);
function homeClick(e) {
  const g = e.target.closest('[data-goto]'); if (g) return setTab(g.dataset.goto);
  const f = e.target.closest('[data-fav]'); if (f) { e.stopPropagation(); return toggleFav(+f.dataset.fav); }
  const a = e.target.closest('[data-add]');
  if (a) {
    e.stopPropagation(); const p = state.products.find(x => x.id === +a.dataset.add); if (!p) return;
    return p.colors.length ? openDetail(p.id) : addToCart('p', p.id, 1, '', a);
  }
  const ed = e.target.closest('[data-edit]'); if (ed) { e.stopPropagation(); const p = state.products.find(x => x.id === +ed.dataset.edit); if (p) window.openEditor(p); return; }
  const cm = e.target.closest('[data-catmgr]'); if (cm) return window.openCatsManager();
  const cb = e.target.closest('[data-cat]'); if (cb) { const v = cb.dataset.cat; state.cat = (v === 'all' || v === 'none') ? v : +v; return renderHome(); }
  const pr = e.target.closest('[data-promo]'); if (pr) { state.promoF = +pr.dataset.promo; state.cat = 'all'; renderHome(); return $('#filterChip').scrollIntoView({ behavior: 'smooth', block: 'center' }); }
  if (e.target.closest('[data-clearf]')) { state.promoF = null; return renderHome(); }
  const st = e.target.closest('[data-set]'); if (st) return openSetDetail(+st.dataset.set);
  const c = e.target.closest('.card[data-id]'); if (c) openDetail(+c.dataset.id);
}
$('#q').addEventListener('input', e => { state.q = e.target.value; renderHome(); });

/* ================= tovar sahifasi ================= */
let cur = null;
function stockLine(p, qty) {
  const need = qty - p.stock;
  if (p.stock >= qty) return `<div class="stockline ok">${ic('check')}<div>${t('stock_ready', { n: p.stock })}</div></div>`;
  if (p.stock > 0) return `<div class="stockline pre">${ic('clock')}<div>${t('stock_part', { n: p.stock })}<small>${t('stock_rest', { n: need, d: p.lead_days })}</small></div></div>`;
  return `<div class="stockline pre">${ic('clock')}<div>${t('on_order_long')}<small>${t('lead_about', { d: p.lead_days })}</small></div></div>`;
}
function renderDetail() {
  if (!cur) return;
  const el = $('#detail');
  if (cur.kind === 's') return renderSetDetail(el);
  const p = state.products.find(x => x.id === cur.id) || cur.p; cur.p = p;
  const cat = state.cats.find(c => c.id === p.category);
  const slides = p.photos.length ? p.photos.map(u => `<div class="slide"><img src="${esc(thumb(u, 800))}" alt=""></div>`).join('')
    : `<div class="slide" style="display:grid;place-items:center;color:var(--accent);background:var(--grad-soft)">${ic('flower', 's64')}</div>`;
  const adm = state.me.is_admin;
  el.innerHTML = `<div class="page">
    <div class="dhead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button>
      <div class="grp">${adm ? `<button class="round" data-act="edit" aria-label="${t('edit')}">${ic('edit')}</button>` : `<button class="round fav2 ${favs.has(p.id) ? 'on' : ''}" data-id="${p.id}" data-act="fav" aria-label="${t('favorite')}">${ic('heart', 's22')}</button>`}</div></div>
    <div class="gal" id="gal">${slides}</div>
    ${p.photos.length > 1 ? `<div class="dots" id="dots">${p.photos.map((_, i) => `<i class="${i ? '' : 'on'}"></i>`).join('')}</div>` : ''}
    <div class="dbody">
      <div class="pricebox" id="dPrice"></div>
      ${cat ? `<span class="tag">${cat.emoji ? esc(cat.emoji) + ' ' : ''}${esc(cname(cat))}</span>` : ''}
      <h1>${esc(pname(p))}${p.active ? '' : ` <span class="badge-admin" style="background:var(--warn);color:#fff">${t('hidden')}</span>`}</h1>
      ${pdesc(p) ? `<p class="ddesc">${esc(pdesc(p))}</p>` : ''}
      <div id="dNotes"></div>
      ${p.colors.length ? `<div class="lbl">${t('color')}</div><div class="chips" id="chips">${p.colors.map(c => `<button class="chip ${c === cur.color ? 'on' : ''}" data-c="${esc(c)}">${swatch(c)}${esc(cdisp(c))}</button>`).join('')}</div>` : ''}
      <div class="lbl">${t('qty')}</div>
      <div class="qty"><button data-act="minus" aria-label="−">${ic('minus')}</button><span id="qtyv">${cur.qty}</span><button data-act="plus" aria-label="+">${ic('plus')}</button></div>
      ${contactCard(t('contact_q'))}
    </div>
    <div class="buybar"><div class="tot"><small>${t('total')}</small><b id="tot"></b><s id="totOld"></s></div>
      ${adm ? '' : `<button class="cta ghost icon" data-act="cart" aria-label="${t('add_cart')}">${ic('bag', 's22')}</button>`}
      <button class="cta" data-act="buy">${t('order_btn')}</button></div>
  </div>`;
  updDetail(); showColorPhoto(true);
  const gal = $('#gal'), dots = $$('#dots i');
  if (dots.length) gal.addEventListener('scroll', () => { const i = Math.round(gal.scrollLeft / gal.clientWidth); dots.forEach((d, k) => d.classList.toggle('on', k === i)); }, { passive: true });
}
function showColorPhoto(instant) {
  const gal = $('#gal'); if (!gal || !cur || cur.kind !== 'p' || !cur.p.photos.length) return;
  const i = (cur.p.color_photos || {})[cur.color]; if (i === undefined) return;
  gal.scrollTo({ left: i * gal.clientWidth, behavior: instant ? 'auto' : 'smooth' });
}
function updDetail() {
  if (cur.kind === 's') return updSetDetail();
  const p = cur.p, pr = priceCart([{ kind: 'p', id: p.id, qty: cur.qty, color: cur.color }]), ln = pr.lines[0];
  if (!ln) return;
  $('#dPrice').innerHTML = `<div class="dprice"><span class="amt">${num(ln.unit)}</span><span class="cur">${t('cur')}</span></div>` +
    (ln.pct ? `<div class="oldp"><del>${num(ln.base)}</del><span class="pct">-${ln.pct}%</span></div>` : '');
  const notes = [];
  if (p.sale_pct && p.sale_end) notes.push(`<div class="note1">${ic('sparkle')}<div>${esc(L(p.sale_title_uz, p.sale_title_ru) || t('promos'))} — <b>${daysLeftTxt(p.sale_end)}</b></div></div>`);
  for (const tr of p.tiers || []) notes.push(`<div class="note1">${ic('tag')}<div>${t('tier_note', { n: tr.min, p: tr.pct })}${cur.qty >= tr.min ? ' ✓' : ''}</div></div>`);
  for (const b of p.bonuses || []) notes.push(`<div class="note1 gift">${ic('gift')}<div>${t('bonus_note', { n: b.min, q: b.qty, name: '<b>' + esc(L(b.name, b.name_ru)) + '</b>' })}${cur.qty >= b.min ? ' ✓' : ''}</div></div>`);
  $('#dNotes').innerHTML = (notes.length ? `<div class="notes">${notes.join('')}</div>` : '') + stockLine(p, cur.qty);
  $('#qtyv').textContent = cur.qty; $('#tot').textContent = money(pr.total);
  $('#totOld').textContent = pr.discount ? money(pr.total + pr.discount) : '';
}
function openDetail(id) {
  const p = state.products.find(x => x.id === id); if (!p) return;
  cur = { kind: 'p', id, p, qty: 1, color: p.colors[0] || '' };
  renderDetail(); $('#detail').scrollTop = 0; if (!layers.some(l => l.el.id === 'detail')) pushLayer($('#detail'), () => { cur = null; });
}
function openSetDetail(id) {
  const s = state.sets.find(x => x.id === id); if (!s) return;
  cur = { kind: 's', id, s, qty: 1, color: '' };
  renderDetail(); $('#detail').scrollTop = 0; if (!layers.some(l => l.el.id === 'detail')) pushLayer($('#detail'), () => { cur = null; });
}
function renderSetDetail(el) {
  const s = state.sets.find(x => x.id === cur.id) || cur.s; cur.s = s;
  const imgs = s.photos.length ? s.photos : s.items.map(i => i.photo).filter(Boolean);
  const slides = imgs.length ? imgs.map(u => `<div class="slide"><img src="${esc(thumb(u, 800))}" alt=""></div>`).join('') : `<div class="slide" style="display:grid;place-items:center;color:var(--accent);background:var(--grad-soft)">${ic('gift', 's64')}</div>`;
  el.innerHTML = `<div class="page">
    <div class="dhead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><div class="grp">${state.me.is_admin ? `<button class="round" data-act="editset" aria-label="${t('edit')}">${ic('edit')}</button>` : ''}</div></div>
    <div class="gal" id="gal">${slides}</div>
    ${imgs.length > 1 ? `<div class="dots" id="dots">${imgs.map((_, i) => `<i class="${i ? '' : 'on'}"></i>`).join('')}</div>` : ''}
    <div class="dbody">
      <div class="pricebox" id="dPrice"></div>
      <span class="tag">${ic('gift', 's16')}${t('set_tag')}</span>
      <h1>${esc(sname(s))}</h1>
      ${sdesc(s) ? `<p class="ddesc">${esc(sdesc(s))}</p>` : ''}
      <div class="lbl">${t('set_includes')}</div>
      <div class="sumbox">${s.items.map(i => `<div class="sl"><div class="t">${i.photo ? `<img src="${esc(thumb(i.photo, 400))}" alt="">` : ic('flower', 's20')}</div><div class="n"><b>${esc(L(i.name, i.name_ru))}</b><small>${t('pcs', { n: i.qty })}</small></div><div class="p">${money(i.price * i.qty)}</div></div>`).join('')}</div>
      <div id="dNotes"></div>
      <div class="lbl">${t('qty')}</div>
      <div class="qty"><button data-act="minus" aria-label="−">${ic('minus')}</button><span id="qtyv">${cur.qty}</span><button data-act="plus" aria-label="+">${ic('plus')}</button></div>
      ${contactCard(t('contact_q'))}
    </div>
    <div class="buybar"><div class="tot"><small>${t('total')}</small><b id="tot"></b><s id="totOld"></s></div>
      ${state.me.is_admin ? '' : `<button class="cta ghost icon" data-act="cart" aria-label="${t('add_cart')}">${ic('bag', 's22')}</button>`}
      <button class="cta" data-act="buy">${t('order_btn')}</button></div></div>`;
  updSetDetail();
  const gal = $('#gal'), dots = $$('#dots i');
  if (dots.length) gal.addEventListener('scroll', () => { const i = Math.round(gal.scrollLeft / gal.clientWidth); dots.forEach((d, k) => d.classList.toggle('on', k === i)); }, { passive: true });
}
function updSetDetail() {
  const s = cur.s, pr = priceCart([{ kind: 's', id: s.id, qty: cur.qty }]), ln = pr.lines[0]; if (!ln) return;
  $('#dPrice').innerHTML = `<div class="dprice"><span class="amt">${num(s.price)}</span><span class="cur">${t('cur')}</span></div>` +
    (s.save > 0 ? `<div class="oldp"><del>${num(s.full)}</del><span class="pct">-${s.pct}%</span></div>` : '');
  const ready = ln.ready >= ln.qty;
  $('#dNotes').innerHTML = (s.save > 0 ? `<div class="notes"><div class="note1 gift">${ic('gift')}<div>${t('set_save_note', { p: '<b>' + money(s.save * cur.qty) + '</b>' })}</div></div></div>` : '') +
    (ready ? `<div class="stockline ok">${ic('check')}<div>${t('set_ready')}</div></div>` : `<div class="stockline pre">${ic('clock')}<div>${t('on_order_long')}<small>${t('lead_about', { d: pr.lead || s.lead_days || state.pdays })}</small></div></div>`);
  $('#qtyv').textContent = cur.qty; $('#tot').textContent = money(pr.total); $('#totOld').textContent = s.save > 0 ? money(s.full * cur.qty) : '';
}
$('#detail').addEventListener('click', e => {
  const chip = e.target.closest('.chip');
  if (chip) { cur.color = chip.dataset.c; $$('#chips .chip').forEach(x => x.classList.toggle('on', x === chip)); showColorPhoto(); return updDetail(); }
  const a = e.target.closest('[data-act]'); if (!a || !cur) return;
  const act = a.dataset.act, cap = cur.kind === 's' ? 20 : 50;
  if (act === 'close') popLayer();
  else if (act === 'edit') window.openEditor(cur.p);
  else if (act === 'editset') window.openSetEditor(cur.s);
  else if (act === 'fav') toggleFav(cur.id);
  else if (act === 'minus') { if (cur.qty > 1) { cur.qty--; updDetail(); } }
  else if (act === 'plus') { if (cur.qty < cap) { cur.qty++; updDetail(); } }
  else if (act === 'cart') { addToCart(cur.kind, cur.id, cur.qty, cur.color, a); }
  else if (act === 'buy') openCheckout([{ kind: cur.kind, id: cur.id, qty: cur.qty, color: cur.color }], 'now');
});

/* ================= savat ================= */
function lineName(l) { return l.k === 's' ? sname(l.s) : pname(l.p); }
function colorPhoto(p, color) { const i = (p.color_photos || {})[color]; return i === undefined ? 0 : i; }
function lineThumb(l) {
  const u = l.k === 's' ? (l.s.photos[0] || (l.s.items.find(i => i.photo) || {}).photo) : (l.p.photos[colorPhoto(l.p, l.color)] || l.p.photos[0]);
  return u ? `<img src="${esc(thumb(u, 400))}" alt="">` : ic(l.k === 's' ? 'gift' : 'flower', 's22');
}
function renderCart() {
  const el = $('#viewCart'), pr = priceCart(cart.items);
  if (!pr.lines.length) { el.innerHTML = `<div class="oh"><h2>${t('tab_cart')}</h2></div><div class="empty"><div class="ico">${ic('bag', 's44')}</div><b>${t('cart_empty')}</b>${t('cart_empty_sub')}<button class="cta" data-goto="home">${t('start_shopping')}</button></div>`; return; }
  const rows = pr.lines.map(l => {
    if (l.k === 'b') return `<div class="cl gift"><div class="t">${lineThumb(l)}</div><div class="b"><div><small>${ic('gift', 's16')} ${t('gift')}</small><b>${esc(pname(l.p))}</b></div><div class="bot"><small>${t('pcs', { n: l.qty })}</small><span class="pr">${t('free')}</span></div></div></div>`;
    const idx = cart.items.findIndex(i => i.kind === l.k && i.id === l.id && (i.color || '') === (l.color || ''));
    return `<div class="cl" data-i="${idx}"><div class="t" data-open="${l.k}:${l.id}">${lineThumb(l)}</div><div class="b"><div><b>${esc(lineName(l))}</b><small>${l.color ? esc(cdisp(l.color)) + ' · ' : ''}${l.pct ? '-' + l.pct + '% · ' : ''}${l.ready >= l.qty ? t('in_stock_short') : t('on_order')}</small></div>
      <div class="bot"><div class="qty sm"><button data-q="-1" aria-label="−">${ic('minus')}</button><span>${l.qty}</span><button data-q="1" aria-label="+">${ic('plus')}</button></div>
      <span class="pr">${l.pct && l.k === 'p' ? `<del>${num(l.base * l.qty)}</del>` : ''}${money(l.total)}</span></div></div>
      <button class="rm" data-rm aria-label="${t('remove')}">${ic('x', 's18')}</button></div>`;
  }).join('');
  el.innerHTML = `<div class="oh"><h2>${t('tab_cart')}</h2><button class="round plain" data-clear aria-label="${t('clear_cart')}">${ic('trash', 's18')}</button></div>${rows}
    <div class="carttot">${pr.discount ? `<div class="totrow save"><span>${t('you_saved')}</span><span>-${money(pr.discount)}</span></div>` : ''}
      <div class="totrow big"><span>${t('total')}</span><span>${money(pr.total)}</span></div>
      ${pr.preorder ? `<div class="pill-note">${ic('clock')}<div>${t('preorder_note', { d: pr.lead })}</div></div>` : ''}
      <button class="cta" data-checkout>${t('checkout')}</button></div>`;
}
$('#viewCart').addEventListener('click', async e => {
  const g = e.target.closest('[data-goto]'); if (g) return setTab(g.dataset.goto);
  const o = e.target.closest('[data-open]'); if (o) { const [k, id] = o.dataset.open.split(':'); return k === 's' ? openSetDetail(+id) : openDetail(+id); }
  if (e.target.closest('[data-checkout]')) return openCheckout(cart.items, 'cart');
  if (e.target.closest('[data-clear]')) { if (await ask(t('clear_confirm'))) { cart.items = []; saveCart(); renderCart(); renderNav(); } return; }
  const row = e.target.closest('.cl[data-i]'); if (!row) return;
  const it = cart.items[+row.dataset.i]; if (!it) return;
  const q = e.target.closest('[data-q]');
  if (q) { it.qty = Math.max(1, Math.min(it.kind === 's' ? 20 : 50, it.qty + +q.dataset.q)); hap('light'); }
  else if (e.target.closest('[data-rm]')) cart.items.splice(+row.dataset.i, 1);
  else return;
  saveCart(); renderCart(); renderNav();
});

/* ================= buyurtma berish ================= */
function sumHtml(pr) {
  const rows = pr.lines.map(l => `<div class="sl ${l.k === 'b' ? 'gift' : ''}"><div class="t">${lineThumb(l)}</div><div class="n"><b>${l.k === 'b' ? ic('gift', 's16') + ' ' : ''}${esc(lineName(l))}</b>
    <small>${l.color ? esc(cdisp(l.color)) + ' · ' : ''}${t('pcs', { n: l.qty })}${l.ready < l.qty ? ' · ' + t('on_order') : ''}</small></div>
    <div class="p">${l.k === 'b' ? t('free') : (l.pct && l.k === 'p' ? `<del>${num(l.base * l.qty)}</del>` : '') + money(l.total)}</div></div>`).join('');
  return `<div class="sumbox">${rows}</div>` + (pr.discount ? `<div class="totrow save"><span>${t('you_saved')}</span><span>-${money(pr.discount)}</span></div>` : '') +
    `<div class="totrow big"><span>${t('total')}</span><span>${money(pr.total)}</span></div>` +
    (pr.preorder ? `<div class="pill-note">${ic('clock')}<div>${t('preorder_note', { d: pr.lead })}</div></div>` : '');
}
function openCheckout(items, source) {
  let pr = priceCart(items); if (!pr.lines.length) return toast(t('cart_empty'), true);
  let loc = null;
  openSheet(`<div class="grab"></div><h2>${t('order_title')}</h2><div id="sumArea">${sumHtml(pr)}</div>
    <div class="field"><label>${t('phone')}</label><input class="inp" id="phone" type="tel" inputmode="tel" placeholder="+998 90 123 45 67" autocomplete="tel" value="${esc(store.get('phone') || '')}"></div>
    <div class="field"><label>${t('location')}</label><button class="locbtn" id="locBtn" type="button">${ic('pin', 's20')}<span id="locTxt">${t('send_loc')}</span></button><div class="hint" id="locInfo"></div></div>
    <div class="field"><label>${t('address')} <span>${t('address_hint')}</span></label><textarea class="inp" id="addr" rows="2" placeholder="${esc(t('address_ph'))}"></textarea></div>
    <div class="field"><label>${t('comment')} <span>${t('optional')}</span></label><input class="inp" id="comment" placeholder="${esc(t('comment_ph'))}"></div>
    <div class="err" id="err"></div>
    <button class="cta" id="confirm" style="width:100%">${t('confirm')}</button>
    <div class="note">${t('pay_note')}</div>`);
  const setLoc = (lat, lon) => { loc = { lat, lon }; $('#locBtn').classList.add('ok'); $('#locTxt').textContent = t('loc_ok'); $('#locInfo').textContent = lat.toFixed(5) + ', ' + lon.toFixed(5); };
  const browserLoc = () => {
    if (!navigator.geolocation) { $('#locInfo').textContent = t('loc_na'); return; }
    navigator.geolocation.getCurrentPosition(p => setLoc(p.coords.latitude, p.coords.longitude), () => { $('#locInfo').textContent = t('loc_denied'); }, { enableHighAccuracy: true, timeout: 10000 });
  };
  $('#locBtn').onclick = () => {
    const lm = tg && tg.LocationManager; if (!lm) return browserLoc();
    lm.init(() => {
      if (!lm.isLocationAvailable) return browserLoc();
      if (lm.isAccessRequested && !lm.isAccessGranted) { lm.openSettings(); return; }
      lm.getLocation(l => l ? setLoc(l.latitude, l.longitude) : ($('#locInfo').textContent = t('loc_fail')));
    });
  };
  $('#confirm').onclick = async () => {
    const err = $('#err'); err.textContent = '';
    const phone = $('#phone').value.trim(), addr = $('#addr').value.trim();
    if (!/^\+?[\d\s()-]{9,20}$/.test(phone)) return err.textContent = t('err_phone');
    if (!loc && !addr) return err.textContent = t('err_loc');
    if (!tg || !tg.initData) return err.textContent = t('err_tg');
    pr = priceCart(items);
    const btn = $('#confirm'); btn.disabled = true; btn.textContent = t('sending');
    try {
      const j = await api('/api/order', { method: 'POST', json: {
        init_data: tg.initData, items: items.map(i => ({ kind: i.kind, id: i.id, qty: i.qty, color: i.color || '' })), phone, address: addr, lang: prefs.lang,
        comment: $('#comment').value, lat: loc ? loc.lat : null, lon: loc ? loc.lon : null, expect_total: pr.total } });
      store.set('phone', phone);
      if (source === 'cart') { cart.items = []; saveCart(); }
      state.my = null; renderNav(); if (state.tab === 'cart') renderCart();
      hap('ok'); confetti();
      $('#sheet').innerHTML = `<div class="grab"></div><div class="ok-box"><div class="tick">${ic('check', 's44')}</div>
        <h2>${t('order_done', { id: j.order_id })}</h2><p>${t('order_total_is', { p: money(j.total) })}</p>
        ${j.preorder ? `<div class="pill-note" style="text-align:left">${ic('clock')}<div>${t('preorder_note', { d: j.lead_days })}</div></div>` : ''}
        <p style="margin-top:8px">${t('order_done_sub')}</p><button class="cta" id="okClose">${t('back_shop')}</button></div>`;
      $('#okClose').onclick = () => { closeAll(); setTab('home'); };
      loadShop(true);
    } catch (e) {
      err.textContent = e.message; btn.disabled = false; btn.textContent = t('confirm');
      if (e.status === 400) { await loadShop(true); pr = priceCart(items); const sa = $('#sumArea'); if (sa) sa.innerHTML = sumHtml(pr); }
    }
  };
}

/* ================= mening buyurtmalarim ================= */
const FLOW = ['Yangi', 'Qabul qilindi', 'Tayyorlanmoqda', 'Yuborildi', 'Yetkazildi'];
const ST_KEY = { 'Yangi': 'st_new', 'Qabul qilindi': 'st_acc', 'Tayyorlanmoqda': 'st_prep', 'Yuborildi': 'st_ship', 'Yetkazildi': 'st_done', 'Bekor qilindi': 'st_cancel' };
const ST_CLS = { 'Yangi': 'new', 'Qabul qilindi': 'acc', 'Tayyorlanmoqda': 'prep', 'Yuborildi': 'ship', 'Yetkazildi': 'done', 'Bekor qilindi': 'cancel' };
function lineRow(l) {
  const nm = (prefs.lang === 'ru' && l.name_ru) || l.name;
  return `<div class="ln"><span>${l.k === 'b' ? ic('gift', 's16') + ' ' : ''}${esc(nm)} ×${l.qty}${l.color ? `<small>${esc(cdisp(l.color))}</small>` : ''}</span><span>${l.k === 'b' ? t('free') : money(l.total)}</span></div>`;
}
function myOrderCard(o) {
  const st = o.status, idx = FLOW.indexOf(st), cancelled = st === 'Bekor qilindi';
  const steps = cancelled ? '' : `<div class="flow">${FLOW.map((s, i) => `<i class="${i <= idx ? 'on' : ''}"></i>`).join('')}</div>`;
  return `<article class="ord"><div class="r1"><div><span class="id">№${o.id}</span> <span class="dt">· ${esc(fmtDT(o.sana))}</span></div><span class="st ${ST_CLS[st] || 'new'}">${esc(t(ST_KEY[st] || 'st_new'))}</span></div>
    ${steps}<div class="lines">${o.lines.map(lineRow).join('')}</div>
    <div class="tt"><small>${o.chegirma ? t('you_saved') + ': ' + money(o.chegirma) : ''}</small><b>${money(o.jami)}</b></div></article>`;
}
async function renderMy(force) {
  const el = $('#viewMy');
  if (force || !state.my) {
    el.innerHTML = `<div class="oh"><h2>${t('tab_my')}</h2></div><div class="grid"><div class="card sk"><div class="ph"></div></div></div>`;
    try { state.my = await api('/api/my/orders'); } catch (e) { state.my = []; toast(e.message, true); }
  }
  const act = state.my.filter(o => !['Yetkazildi', 'Bekor qilindi'].includes(o.status)), his = state.my.filter(o => ['Yetkazildi', 'Bekor qilindi'].includes(o.status));
  el.innerHTML = `<div class="oh"><h2>${t('tab_my')}</h2><button class="round plain" data-refresh aria-label="${t('refresh')}">${ic('refresh', 's18')}</button></div>` +
    (state.my.length ? (act.length ? `<div class="lbl" style="margin-top:4px">${t('active_orders')}</div>${act.map(myOrderCard).join('')}` : '') + (his.length ? `<div class="lbl">${t('history')}</div>${his.map(myOrderCard).join('')}` : '')
      : `<div class="empty"><div class="ico">${ic('list', 's44')}</div><b>${t('my_empty')}</b>${t('my_empty_sub')}<button class="cta" data-goto="home">${t('start_shopping')}</button></div>`);
}
$('#viewMy').addEventListener('click', e => { const g = e.target.closest('[data-goto]'); if (g) return setTab(g.dataset.goto); if (e.target.closest('[data-refresh]')) renderMy(true); });

/* ================= menyu ================= */
function navItems() {
  if (state.me.is_admin) return [['home', 'home', 'tab_home'], ['orders', 'list', 'tab_orders'], ['stats', 'chart', 'tab_stats'], ['manage', 'grid', 'tab_manage']];
  return [['home', 'home', 'tab_home'], ['favs', 'heart', 'tab_favs'], ['cart', 'bag', 'tab_cart'], ['my', 'list', 'tab_my']];
}
function badgeFor(id) {
  if (id === 'cart') return cartCount();
  if (id === 'favs') return [...favs].filter(i => state.products.some(p => p.id === i && p.active)).length;
  if (id === 'orders') return window.adminNewCount ? window.adminNewCount() : 0;
  if (id === 'manage') return state.products.filter(p => p.active && p.stock > 0 && p.stock <= 3).length;
  return 0;
}
function renderNav(bump) {
  $('#nav').innerHTML = navItems().map(([id, icon, key]) => { const n = badgeFor(id);
    return `<button data-tab="${id}" class="${state.tab === id ? 'on' : ''}">${ic(icon)}${t(key)}${n ? `<span class="dot ${bump && id === 'cart' ? 'bump' : ''}">${n}</span>` : ''}</button>`; }).join('');
}
function setTab(v) {
  state.tab = v;
  ['home', 'favs', 'cart', 'my', 'orders', 'stats', 'manage'].forEach(x => { const s = $('#view' + x[0].toUpperCase() + x.slice(1)); if (s) s.hidden = x !== v; });
  $('#fab').hidden = !(state.me.is_admin && v === 'home');
  window.scrollTo(0, 0); renderNav();
  if (v === 'favs') renderFavs(); else if (v === 'cart') renderCart(); else if (v === 'my') renderMy(true);
  else if (v === 'orders' && window.adminOrdersShow) window.adminOrdersShow(); else if (v === 'stats' && window.adminStatsShow) window.adminStatsShow();
  else if (v === 'manage' && window.adminManageShow) window.adminManageShow();
}
$('#nav').onclick = e => { const b = e.target.closest('[data-tab]'); if (b) setTab(b.dataset.tab); };
$('#fab').onclick = () => window.openEditor(null);

function renderAll() {
  applyStaticLite();
  renderHome();
  if (state.tab === 'favs') renderFavs(); else if (state.tab === 'cart') renderCart(); else if (state.tab === 'my' && state.my) renderMy();
  renderNav();
}
function applyStaticLite() { $('#fab').innerHTML = ic('plus', 's22') + t('fab'); $('#brandSub').textContent = t('brand_sub'); $('#adminBadge').textContent = t('admin'); $('#q').placeholder = t('search'); }
async function loadShop(silent) {
  try {
    const d = await api('/api/shop');
    Object.assign(state, { products: d.products, cats: d.cats, promos: d.promos, sets: d.sets, today: d.today, pdays: d.preorder_days }); state.ts = Date.now();
    sanitizeCart();
  } catch (e) { if (!silent) toast(e.message, true); }
  state.loading = false; renderAll();
  if (!state.deep) { state.deep = true; const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param, m = sp && /^p(\d+)(?:_(?:ru|uz))?$/.exec(sp); if (m) openDetail(+m[1]); }
  if (cur) { if (cur.kind === 'p' && !state.products.some(p => p.id === cur.id)) popLayer(); else if (cur) { renderDetail(); } }
}
window.loadShop = loadShop;

document.addEventListener('click', e => {
  const x = e.target.closest('[data-tg]'); if (x) { e.preventDefault(); return openTg(x.dataset.tg); }
  const l = e.target.closest('[data-link]'); if (l) { e.preventDefault(); openLink(l.dataset.link); }
});

/* ================= ishga tushirish ================= */
(async function init() {
  prefs.lang = detectLang();
  const th = store.get('theme'); prefs.theme = th === 'dark' || th === 'light' ? th : (systemDark() ? 'dark' : 'light');
  document.documentElement.lang = prefs.lang; applyStatic(); renderAll();
  if (!store.get('lang') || !store.get('theme')) cloud.get(['lang', 'theme'], r => {
    let ch = false;
    if (!store.get('lang') && (r.lang === 'uz' || r.lang === 'ru') && r.lang !== prefs.lang) { prefs.lang = r.lang; ch = true; }
    if (!store.get('theme') && (r.theme === 'dark' || r.theme === 'light') && r.theme !== prefs.theme) { prefs.theme = r.theme; ch = true; }
    if (ch) { document.documentElement.lang = prefs.lang; applyStatic(); renderAll(); }
  });
  try { const i = await api('/api/init'); state.cfg = i.config; state.me = i.me; } catch (e) {}
  const c = state.cfg.contact || {};
  $('#storeName').textContent = state.cfg.store_name; document.title = state.cfg.store_name;
  if (c.phone || c.tg_url) $('#contactTop').hidden = false;
  if (state.me.is_admin) {
    document.body.classList.add('admin'); $('#adminBadge').hidden = false; $('#fab').hidden = false;
    const s = document.createElement('script'); s.src = '/assets/admin.js'; s.onload = s.onerror = () => loadShop(); document.body.appendChild(s);
    renderNav();
  } else await loadShop();
  document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - state.ts > 45000) loadShop(true); });
})();
