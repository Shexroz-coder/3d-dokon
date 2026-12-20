'use strict';
/* Admin: buyurtmalar, hisobot, boshqaruv (kategoriya, aksiya, set, ombor), mahsulot muharriri. app.js dan keyin yuklanadi. */
const adm = { active: [], history: [], view: 'active', stats: null, period: 'daily', loaded: false, mgrView: null };
window.adminNewCount = () => adm.active.filter(o => (o.status || 'Yangi') === 'Yangi').length;
const fmtK = n => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1).replace('.0', '') + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(n);

/* ================= buyurtmalar ================= */
const BTN = { 'Qabul qilindi': 'btn_acc', 'Tayyorlanmoqda': 'btn_prep', 'Yuborildi': 'btn_ship', 'Yetkazildi': 'btn_done', 'Bekor qilindi': 'btn_cancel' };
function admLine(l) {
  const nm = (prefs.lang === 'ru' && l.name_ru) || l.name, q = +l.qty || 0, rd = l.ready === undefined ? null : +l.ready;
  const mark = l.k === 'b' ? `<span class="mk ok">${t('gift')}</span>` : rd === null ? '' : rd >= q ? `<span class="mk ok">${ic('check', 's16')}${t('ready')}</span>` : `<span class="mk pre">${ic('clock', 's16')}${t('to_make', { n: q - rd })}</span>`;
  const parts = (l.parts || []).map(p => `<small>· ${esc((prefs.lang === 'ru' && p.name_ru) || p.name)} ×${p.qty}</small>`).join('');
  return `<div class="ln"><span>${l.k === 'b' ? ic('gift', 's16') + ' ' : ''}${esc(nm)} ×${q}${l.pct && l.k === 'p' ? ` <small style="display:inline">-${l.pct}%</small>` : ''}${mark}${l.color ? `<small>${esc(cdisp(l.color))}</small>` : ''}${parts}</span><span>${l.k === 'b' ? t('free') : money(l.total)}</span></div>`;
}
function orderCard(o) {
  const st = o.status || 'Yangi', hasLoc = o.lat !== '' && o.lon !== '' && o.lat != null, closed = st === 'Yetkazildi' || st === 'Bekor qilindi';
  const uname = o.username ? `<a class="l" href="https://t.me/${esc(o.username)}" data-tg="https://t.me/${esc(o.username)}">@${esc(o.username)}</a>` : '';
  const map = hasLoc ? `https://www.google.com/maps?q=${esc(o.lat)},${esc(o.lon)}` : '';
  const btns = closed ? ['Qabul qilindi'] : Object.keys(BTN).filter(s => s !== st);
  return `<article class="ord" data-oid="${o.id}">
    <div class="r1"><div><span class="id">№${o.id}</span> <span class="dt">· ${esc(fmtDT(o.sana))}</span></div><span class="st ${ST_CLS[st] || 'new'}">${esc(t(ST_KEY[st] || 'st_new'))}</span></div>
    <div class="lines">${(o.lines || []).map(admLine).join('')}</div>
    <div class="tt"><small>${o.chegirma ? t('you_saved') + ': ' + money(o.chegirma) : ''}</small><b>${money(o.jami)}</b></div>
    <div class="who">
      <div><b>${esc(o.ism)}</b> ${uname}</div>
      <div><a class="l" href="tel:${esc(String(o.telefon))}">${esc(String(o.telefon))}</a></div>
      ${o.manzil ? `<div>${esc(o.manzil)}</div>` : ''}
      ${hasLoc ? `<div><a class="l" href="${map}" data-link="${map}">${t('map')}</a></div>` : ''}
      ${o.izoh ? `<div style="color:var(--muted)">“${esc(o.izoh)}”</div>` : ''}
      ${closed && o.yopilgan ? `<div style="color:var(--muted)">${t('closed_at')}: ${esc(fmtDT(o.yopilgan))}</div>` : ''}
    </div>
    <div class="acts">${btns.map(s => `<button class="cta sm ${s === 'Bekor qilindi' ? 'danger' : (s === 'Qabul qilindi' ? '' : 'ghost')}" data-st="${s}">${closed ? t('reopen') : t(BTN[s])}</button>`).join('')}</div>
  </article>`;
}
function renderOrders() {
  const el = $('#viewOrders'), list = adm.view === 'active' ? adm.active : adm.history;
  el.innerHTML = `<div class="oh"><h2>${t('orders')}</h2><button class="round plain" data-refresh aria-label="${t('refresh')}">${ic('refresh', 's18')}</button></div>
    <div class="seg"><button data-v="active" class="${adm.view === 'active' ? 'on' : ''}">${t('active_orders')}<span class="n">${adm.active.length}</span></button><button data-v="history" class="${adm.view === 'history' ? 'on' : ''}">${t('history')}${adm.loaded ? `<span class="n">${adm.history.length}</span>` : ''}</button></div>` +
    (list.length ? list.map(orderCard).join('') : `<div class="empty"><div class="ico">${ic(adm.view === 'active' ? 'list' : 'clock', 's44')}</div><b>${t(adm.view === 'active' ? 'no_orders' : 'no_history')}</b>${t(adm.view === 'active' ? 'no_orders_sub' : 'no_history_sub')}</div>`);
  renderNav();
}
async function loadOrders(both) {
  try {
    const [a, h] = await Promise.all([api('/api/admin/orders?view=active'), (both || adm.view === 'history' || !adm.loaded) ? api('/api/admin/orders?view=history') : Promise.resolve(adm.history)]);
    adm.active = a; adm.history = h; adm.loaded = true;
  } catch (e) { toast(e.message, true); }
  if (state.tab === 'orders') renderOrders(); else renderNav();
}
$('#viewOrders').addEventListener('click', async e => {
  if (e.target.closest('[data-refresh]')) return loadOrders(true);
  const v = e.target.closest('[data-v]'); if (v) { adm.view = v.dataset.v; return renderOrders(); }
  const b = e.target.closest('[data-st]'); if (!b) return;
  const id = +b.closest('.ord').dataset.oid, st = b.dataset.st;
  if (st === 'Bekor qilindi' && !await ask(t('cancel_confirm', { id }))) return;
  b.disabled = true;
  try { await api(`/api/admin/orders/${id}/status`, { method: 'POST', json: { status: st } }); toast(t('status_updated')); await loadOrders(true); loadShop(true); }
  catch (err) { toast(err.message, true); b.disabled = false; }
});
window.adminOrdersShow = () => { renderOrders(); loadOrders(); };

/* ================= hisobot ================= */
function trend(cur, prev) {
  if (!prev) return cur ? `<span class="tr">+100%</span>` : '';
  const p = Math.round((cur - prev) * 100 / prev); return `<span class="tr ${p < 0 ? 'dn' : ''}">${p > 0 ? '+' : ''}${p}%</span>`;
}
function barLabel(period, d) {
  if (period === 'daily') return +d.slice(8); if (period === 'weekly') return d.slice(8) + '.' + d.slice(5, 7); return T.months[prefs.lang][+d.slice(5, 7) - 1];
}
function renderStats() {
  const el = $('#viewStats'), s = adm.stats;
  if (!s) { el.innerHTML = `<div class="oh"><h2>${t('tab_stats')}</h2></div><div class="grid"><div class="card sk"><div class="ph"></div></div><div class="card sk"><div class="ph"></div></div></div>`; return; }
  const sm = s.summary, rows = s[adm.period], max = Math.max(1, ...rows.map(r => r.sum)), total = rows.reduce((a, r) => a + r.sum, 0), cnt = rows.reduce((a, r) => a + r.orders, 0);
  const kpi = (cls, label, o, tr, sub) => `<div class="kpi ${cls}"><small>${label}</small>${tr || ''}<b>${money(o.sum)}</b><em>${sub || t('n_orders', { n: o.orders })}</em></div>`;
  const topMax = Math.max(1, ...(s.top.map(x => x.units)));
  const low = s.stock.low;
  el.innerHTML = `<div class="oh"><h2>${t('tab_stats')}</h2><button class="round plain" data-refresh aria-label="${t('refresh')}">${ic('refresh', 's18')}</button></div>
    <div class="kpis">${kpi('hot', t('today'), sm.today, trend(sm.today.sum, sm.yesterday.sum))}${kpi('', t('week'), sm.week, trend(sm.week.sum, sm.prev_week.sum))}${kpi('', t('month'), sm.month, trend(sm.month.sum, sm.prev_month.sum))}${kpi('', t('all_time'), sm.all, '', t('avg_check', { p: money(s.avg_check) }))}</div>
    <div class="panel"><h4>${ic('chart')}${t('sales_chart')}</h4>
      <div class="seg" style="margin-top:10px"><button data-p="daily" class="${adm.period === 'daily' ? 'on' : ''}">${t('p_daily')}</button><button data-p="weekly" class="${adm.period === 'weekly' ? 'on' : ''}">${t('p_weekly')}</button><button data-p="monthly" class="${adm.period === 'monthly' ? 'on' : ''}">${t('p_monthly')}</button></div>
      <div class="bars">${rows.map((r, i) => `<div class="bar ${r.sum ? '' : 'zero'} ${i === rows.length - 1 ? 'cur' : ''}" title="${esc(money(r.sum))}">${r.sum ? `<em>${fmtK(r.sum)}</em>` : ''}<i style="height:${Math.max(3, Math.round(r.sum * 100 / max))}%;animation-delay:${i * 40}ms"></i><span>${barLabel(adm.period, r.d)}</span></div>`).join('')}</div>
      <div class="chartsum"><span>${t('sum_period')}: <b>${money(total)}</b></span><span>${t('n_orders', { n: cnt })}</span></div></div>
    <div class="panel"><h4>${ic('trophy')}${t('top_products')}</h4>${s.top.length ? s.top.map((x, i) => `<div class="top1"><span class="no">${i + 1}</span><div class="nm"><b>${esc(L(x.name, x.name_ru))}</b><div class="meter"><i style="width:${Math.round(x.units * 100 / topMax)}%"></i></div></div><div class="v">${t('pcs', { n: x.units })}<small>${money(x.sum)}</small></div></div>`).join('') : `<div class="hint" style="text-align:center;padding:14px">${t('no_sales')}</div>`}</div>
    <div class="panel"><h4>${ic('clock')}${t('in_progress')}</h4><div class="sgrid"><div><b>${s.pending.orders}</b><small>${t('orders')}</small></div><div><b>${fmtK(s.pending.sum)}</b><small>${t('cur')}</small></div><div><b>${s.cancelled}</b><small>${t('st_cancel')}</small></div></div>${s.bonus_units ? `<div class="hint" style="margin-top:8px">${ic('gift', 's16')} ${t('bonus_given', { n: s.bonus_units })}</div>` : ''}</div>
    <div class="panel"><h4>${ic('box')}${t('warehouse')}</h4><div class="sgrid"><div><b>${s.stock.ready_units}</b><small>${t('ready_units')}</small></div><div><b>${s.stock.out}</b><small>${t('out_of_stock')}</small></div><div><b>${fmtK(s.stock.value)}</b><small>${t('stock_value')}</small></div></div>
      ${low.length ? `<div class="lbl" style="margin:14px 0 6px">${t('low_stock')}</div><div class="lowlist">${low.map(x => `<div><span>${esc(L(x.name, x.name_ru))}</span><b>${t('pcs', { n: x.stock })}</b></div>`).join('')}</div>` : ''}
      <button class="cta ghost sm" data-inv style="width:100%;margin-top:12px">${t('open_inventory')}</button></div>`;
}
$('#viewStats').addEventListener('click', e => {
  if (e.target.closest('[data-refresh]')) return adminStatsShow(true);
  const p = e.target.closest('[data-p]'); if (p) { adm.period = p.dataset.p; return renderStats(); }
  if (e.target.closest('[data-inv]')) openInventory();
});
async function adminStatsShow(force) {
  if (!adm.stats || force) { adm.stats = force ? adm.stats : null; renderStats(); }
  else renderStats();
  try { adm.stats = await api('/api/admin/stats'); } catch (e) { toast(e.message, true); }
  if (state.tab === 'stats') renderStats();
}
window.adminStatsShow = adminStatsShow;

/* ================= boshqaruv ================= */
window.adminManageShow = () => renderManage();
function renderManage() {
  const lowN = state.products.filter(p => p.active && p.stock > 0 && p.stock <= 3).length;
  const live = state.promos.filter(p => p.live && p.active).length;
  const card = (id, icon, key, sub, cnt, warn) => `<button class="mcard" data-m="${id}"><span class="mi">${ic(icon, 's26')}</span><b>${t(key)}</b><small>${sub}</small><span class="cnt ${warn ? 'warn' : ''}">${cnt}</span></button>`;
  $('#viewManage').innerHTML = `<div class="oh"><h2>${t('tab_manage')}</h2></div><div class="mgrid">
    ${card('inv', 'box', 'm_inventory', t('m_inventory_sub'), state.products.length, lowN > 0)}
    ${card('promos', 'tag', 'm_promos', t('m_promos_sub'), `${live}/${state.promos.length}`)}
    ${card('sets', 'gift', 'm_sets', t('m_sets_sub'), state.sets.length)}
    ${card('cats', 'layers', 'm_cats', t('m_cats_sub'), state.cats.length)}
    <button class="mcard wide" data-m="import"><span class="mi">${ic('sparkle', 's26')}</span><b>${t('m_import')}</b><small>${t('m_import_sub')}</small><span class="cnt">${ic('plus', 's16')}</span></button></div>`;
}
$('#viewManage').addEventListener('click', e => {
  const m = e.target.closest('[data-m]'); if (!m) return;
  ({ inv: openInventory, promos: openPromos, sets: openSets, cats: openCatsManager, import: openImport })[m.dataset.m]();
});

/* ---------- ombor ---------- */
function openInventory() {
  const el = $('#editor2');
  const draw = () => {
    const list = [...state.products].sort((a, b) => (a.stock > 0 && a.stock <= 3 ? 0 : a.stock > 3 ? 1 : 2) - (b.stock > 0 && b.stock <= 3 ? 0 : b.stock > 3 ? 1 : 2) || a.stock - b.stock);
    el.innerHTML = `<div class="page"><div class="ehead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><h2>${t('m_inventory')}</h2></div><div class="ebody">
      <div class="hint" style="margin:0 0 12px">${t('inv_hint')}</div>
      ${list.map(p => `<div class="inv" data-id="${p.id}"><div class="t">${p.photos[0] ? `<img src="${esc(thumb(p.photos[0], 400))}" alt="">` : ic('flower', 's22')}</div>
        <div class="n"><b>${esc(pname(p))}</b><small class="${p.stock === 0 ? 'zero' : p.stock <= 3 ? 'low' : 'okk'}">${p.stock === 0 ? t('on_order') : p.stock <= 3 ? t('low_n', { n: p.stock }) : t('in_stock', { n: p.stock })}${p.active ? '' : ' · ' + t('hidden')}</small></div>
        <div class="qty sm"><button data-d="-1" aria-label="−">${ic('minus')}</button><input inputmode="numeric" value="${p.stock}" aria-label="${t('stock')}"><button data-d="1" aria-label="+">${ic('plus')}</button></div></div>`).join('')}</div></div>`;
  };
  const save = async (id, body) => {
    try { const r = await api(`/api/admin/products/${id}/stock`, { method: 'POST', json: body }); const p = state.products.find(x => x.id === id); if (p) p.stock = r.stock; }
    catch (e) { toast(e.message, true); }
    draw(); renderHome(); renderNav(); if (state.tab === 'manage') renderManage();
  };
  el.onclick = e => {
    if (e.target.closest('[data-act=close]')) return popLayer();
    const d = e.target.closest('[data-d]'); if (d) return save(+d.closest('.inv').dataset.id, { delta: +d.dataset.d });
  };
  el.onchange = e => { if (e.target.matches('.inv input')) { const v = parseInt(e.target.value.replace(/\D/g, ''), 10); save(+e.target.closest('.inv').dataset.id, { value: isNaN(v) ? 0 : v }); } };
  draw(); el.scrollTop = 0; pushLayer(el);
}

/* ---------- ommaviy import (Excel + rasmlar ZIP) ---------- */
function openImport() {
  const el = $('#editor2'); let busy = false, timer = null;
  const head = `<div class="ehead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><h2>${t('m_import')}</h2></div>`;
  const home = () => {
    el.innerHTML = `<div class="page">${head}<div class="ebody imp">
      <div class="istep"><span class="n">1</span><div><b>${t('imp_s1')}</b><small>${t('imp_s1_sub')}</small><button class="cta ghost sm" id="impTpl" type="button">${ic('list', 's18')} ${t('imp_dl')}</button></div></div>
      <div class="istep"><span class="n">2</span><div><b>${t('imp_s2')}</b><small>${t('imp_s2_sub')}</small></div></div>
      <div class="istep"><span class="n">3</span><div><b>${t('imp_s3')}</b><small>${t('imp_s3_sub')}</small></div></div>
      <button class="dropz" id="impPick" type="button">${ic('sparkle', 's36')}<b>${t('imp_pick')}</b><small>.zip / .xlsx · ${t('imp_max')}</small></button>
      <input type="file" id="impFile" accept=".zip,.xlsx,application/zip,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" hidden>
      <div id="impOut"></div></div></div>`;
  };
  const showErrors = (j) => {
    $('#impOut').innerHTML = `<div class="imp-err"><b>${ic('alert', 's18')} ${t('imp_errors')}</b>${j.errors.map(e => `<div class="er">${e.row ? `<span>${t('imp_row')} ${e.row}</span>` : ''}${esc(e.msg)}</div>`).join('')}${j.more ? `<div class="er">+${j.more}</div>` : ''}<small>${t('imp_fix')}</small></div>`;
  };
  const poll = (jid) => {
    const out = $('#impOut');
    const tick = async () => {
      let j; try { j = await api('/api/admin/import/' + jid); } catch (e) { out.innerHTML = `<div class="imp-err"><div class="er">${esc(e.message)}</div></div>`; busy = false; return; }
      if (j.status === 'run') {
        const pc = j.phase === 'images' && j.total ? Math.round(100 * j.done / j.total) : j.phase === 'save' ? 96 : 2;
        out.innerHTML = `<div class="imp-prog"><b>${j.phase === 'save' ? t('imp_saving') : t('imp_uploading', { a: j.done, b: j.total })}</b><div class="bar"><i style="width:${pc}%"></i></div><small>${t('imp_wait')}</small></div>`;
        timer = setTimeout(tick, 900); return;
      }
      busy = false;
      if (j.status === 'error') { out.innerHTML = `<div class="imp-err"><div class="er">${t('generic_err')} ${esc(j.error || '')}</div></div>`; return; }
      const r = j.result; confetti && confetti();
      out.innerHTML = `<div class="imp-ok">${ic('check', 's36')}<b>${t('imp_done')}</b>
        <div class="imp-stats"><div><b>${r.added}</b><small>${t('imp_added')}</small></div><div><b>${r.updated}</b><small>${t('imp_updated')}</small></div><div><b>${r.cats}</b><small>${t('imp_cats')}</small></div><div><b>${r.images}</b><small>${t('imp_imgs')}</small></div></div>
        ${r.warnings.length ? `<div class="imp-err"><b>${ic('alert', 's18')} ${t('imp_warn')}</b>${r.warnings.map(w => `<div class="er">${esc(w)}</div>`).join('')}</div>` : ''}
        <button class="cta" id="impClose" style="width:100%;margin-top:12px">${t('imp_close')}</button></div>`;
      await loadShop(true); if (state.tab === 'manage') renderManage();
    };
    tick();
  };
  el.onclick = e => {
    if (e.target.closest('[data-act=close]')) { if (busy && !confirm(t('imp_leave'))) return; clearTimeout(timer); return popLayer(); }
    if (e.target.closest('#impTpl')) { const u = location.origin + '/assets/shablon.xlsx'; return tg && tg.openLink ? tg.openLink(u) : window.open(u, '_blank'); }
    if (e.target.closest('#impPick') && !busy) return $('#impFile').click();
    if (e.target.closest('#impClose')) { clearTimeout(timer); popLayer(); }
  };
  el.onchange = async e => {
    if (!e.target.matches('#impFile')) return;
    const f = e.target.files[0]; e.target.value = ''; if (!f || busy) return;
    busy = true; const out = $('#impOut');
    out.innerHTML = `<div class="imp-prog"><b>${t('imp_checking')}</b><div class="bar"><i style="width:8%"></i></div><small>${esc(f.name)} · ${(f.size / 1048576).toFixed(1)} MB</small></div>`;
    let r, j = null;
    try { r = await fetch('/api/admin/import', { method: 'POST', headers: { 'X-Init-Data': (tg && tg.initData) || '', 'X-Lang': prefs.lang }, body: f }); try { j = await r.json(); } catch (_) {} }
    catch (err) { busy = false; out.innerHTML = `<div class="imp-err"><div class="er">${t('net_err')}</div></div>`; return; }
    if (r.status === 422 && j && j.errors) { busy = false; return showErrors(j); }
    if (!r.ok || !j || !j.job) { busy = false; out.innerHTML = `<div class="imp-err"><div class="er">${esc((j && typeof j.detail === 'string' && j.detail) || t('generic_err'))}</div></div>`; return; }
    out.innerHTML = '';
    poll(j.job);
  };
  home(); el.scrollTop = 0; pushLayer(el, () => clearTimeout(timer));
}

/* ---------- rasm tanlash (mahsulot va set uchun umumiy) ---------- */
function photoUI(host, photos, max, onchange) {
  host.innerHTML = `<div class="pgrid"></div><input type="file" accept="image/*" multiple hidden>`;
  const grid = $('.pgrid', host), file = $('input', host);
  const draw = () => {
    grid.innerHTML = photos.map((ph, i) => ph.loading ? `<div class="pt load"><div class="spin"></div></div>`
      : `<div class="pt"><img src="${esc(thumb(ph.url, 400))}" alt=""><button class="x" data-rm="${i}" type="button" aria-label="${t('remove')}">${ic('x')}</button>
         ${i === 0 ? `<span class="cov">${t('cover')}</span>` : `<button class="star" data-cover="${i}" type="button">${t('make_cover')}</button>`}</div>`).join('')
      + (photos.length < max ? `<button class="addp" data-add type="button">${ic('image', 's26')}<span>${t('add_photo')}</span></button>` : '');
    if (onchange) onchange();
  };
  grid.onclick = e => {
    if (e.target.closest('[data-add]')) return file.click();
    const rm = e.target.closest('[data-rm]'); if (rm) { photos.splice(+rm.dataset.rm, 1); return draw(); }
    const cv = e.target.closest('[data-cover]'); if (cv) { const [x] = photos.splice(+cv.dataset.cover, 1); photos.unshift(x); draw(); }
  };
  file.onchange = async e => {
    const files = [...e.target.files].slice(0, max - photos.length); e.target.value = '';
    for (const f of files) {
      const slot = { loading: true }; photos.push(slot); draw();
      try { const r = await api('/api/admin/upload', { method: 'POST', body: await shrink(f), headers: { 'Content-Type': 'image/jpeg' } }); Object.assign(slot, { loading: false, ref: r.ref, url: '/photo/' + r.ref }); }
      catch (err) { photos.splice(photos.indexOf(slot), 1); toast(err.message || t('upload_fail'), true); }
      draw();
    }
  };
  draw();
}
async function shrink(file) {
  try {
    const bmp = await createImageBitmap(file), s = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
    const c = document.createElement('canvas'); c.width = Math.round(bmp.width * s); c.height = Math.round(bmp.height * s);
    c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
    return (await new Promise(r => c.toBlob(r, 'image/jpeg', 0.86))) || file;
  } catch (e) { return file; }
}
const toggleHtml = (id, on, title, sub) => `<div class="sw-row"><div><b>${title}</b><small>${sub || ''}</small></div><button class="tog ${on ? 'on' : ''}" id="${id}" type="button" aria-label="${esc(title)}"></button></div>`;

/* ---------- mahsulot muharriri ---------- */
window.openEditor = function (p) {
  const ed = { id: p ? p.id : null, active: p ? p.active : true, category: p ? p.category : null, photos: p ? p.refs.map((r, i) => ({ ref: r, url: p.photos[i] })) : [], stockTouched: false, leadTouched: false };
  if (ed.category !== null && !state.cats.some(c => c.id === ed.category)) ed.category = null;
  const el = $('#editor'), hasRu = p && (p.name_ru || p.description_ru);
  el.innerHTML = `<div class="page"><div class="ehead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><h2>${p ? t('edit_product') : t('new_product')}</h2></div>
    <div class="ebody">
      <div class="lbl" style="margin-top:6px">${t('photos')} <span style="text-transform:none;font-weight:600">${t('photos_hint')}</span></div><div id="ph"></div>
      <div class="field"><label>${t('p_name')}</label><input class="inp" id="f_name" maxlength="80" placeholder="${esc(t('p_name_ph'))}" value="${esc(p ? p.name : '')}"></div>
      <div class="field"><label>${t('p_price')}</label><input class="inp" id="f_price" inputmode="numeric" placeholder="45 000" value="${p ? num(p.price) : ''}"></div>
      <div class="row2"><div class="field"><label>${t('stock')}</label><div class="stepper"><button type="button" data-s="-1" aria-label="−">${ic('minus')}</button><input class="inp" id="f_stock" inputmode="numeric" value="${p ? p.stock : 0}"><button type="button" data-s="1" aria-label="+">${ic('plus')}</button></div></div>
        <div class="field"><label>${t('lead_days')}</label><input class="inp" id="f_lead" inputmode="numeric" placeholder="${state.pdays}" value="${p && p.lead_days_raw ? p.lead_days_raw : ''}"></div></div>
      <div class="hint">${t('stock_hint')}</div>
      <div class="field"><label>${t('p_desc')}</label><textarea class="inp" id="f_desc" rows="3" maxlength="600" placeholder="${esc(t('p_desc_ph'))}">${esc(p ? p.description : '')}</textarea></div>
      <div class="field"><label>${t('p_cat')}</label><div class="chips" id="f_cats"></div></div>
      <div class="field"><label>${t('p_colors')} <span>${t('p_colors_hint')}</span></label><input class="inp" id="f_colors" placeholder="${esc(t('p_colors_ph'))}" value="${esc(p ? p.colors.join(', ') : '')}"></div>
      <div id="cph"></div>
      <details class="ru-box" ${hasRu ? 'open' : ''}><summary>${t('ru_section')}</summary>
        <div class="field"><label>${t('name_ru')}</label><input class="inp" id="f_name_ru" maxlength="80" value="${esc(p ? p.name_ru : '')}"></div>
        <div class="field"><label>${t('desc_ru')}</label><textarea class="inp" id="f_desc_ru" rows="3" maxlength="600">${esc(p ? p.description_ru : '')}</textarea></div></details>
      ${toggleHtml('f_active', ed.active, t('visible'), t('visible_sub'))}
      <div class="err" id="eerr"></div>
      ${p ? `<button class="cta danger" id="delBtn" style="width:100%;margin-top:6px">${t('delete_product')}</button>` : ''}
    </div><div class="ebar"><button class="cta" id="saveBtn">${t('save')}</button></div></div>`;
  ed.cp = Object.assign({}, p && p.refs ? Object.fromEntries(Object.entries(p.color_photos || {}).map(([c, i]) => [c, p.refs[i]]).filter(x => x[1])) : {});
  const colorList = () => $('#f_colors').value.split(',').map(s => s.trim()).filter(Boolean);
  const drawCP = () => {
    const cols = colorList(), ready = ed.photos.filter(x => x.ref);
    for (const c of Object.keys(ed.cp)) if (!cols.includes(c) || !ready.some(x => x.ref === ed.cp[c])) delete ed.cp[c];
    $('#cph').innerHTML = cols.length && ready.length ? `<div class="field cph"><label>${t('color_photo')} <span>${t('color_photo_hint')}</span></label>` + cols.map(c => `<div class="cprow"><b>${swatch(c)}${esc(cdisp(c))}</b><div class="cpthumbs">` +
      `<button type="button" class="cpt none ${ed.cp[c] ? '' : 'on'}" data-cc="${esc(c)}" data-r="">${t('no_photo')}</button>` +
      ready.map(x => `<button type="button" class="cpt ${ed.cp[c] === x.ref ? 'on' : ''}" data-cc="${esc(c)}" data-r="${esc(x.ref)}"><img src="${esc(thumb(x.url, 400))}" alt=""></button>`).join('') + `</div></div>`).join('') + `</div>` : '';
  };
  $('#cph').onclick = e => { const b = e.target.closest('[data-cc]'); if (!b) return; if (b.dataset.r) ed.cp[b.dataset.cc] = b.dataset.r; else delete ed.cp[b.dataset.cc]; drawCP(); };
  $('#f_colors').addEventListener('input', drawCP);
  photoUI($('#ph', el), ed.photos, 8, drawCP);
  const drawCats = () => { const chip = (id, label) => `<button class="chip ${ed.category === id ? 'on' : ''}" data-ec="${id === null ? '' : id}" type="button">${label}</button>`;
    $('#f_cats').innerHTML = chip(null, t('no_cat')) + state.cats.map(c => chip(c.id, (c.emoji ? esc(c.emoji) + ' ' : '') + esc(cname(c)))).join(''); };
  drawCats();
  $('#f_cats').onclick = e => { const b = e.target.closest('[data-ec]'); if (!b) return; ed.category = b.dataset.ec === '' ? null : +b.dataset.ec; drawCats(); };
  $('#f_price').oninput = e => { const d = e.target.value.replace(/\D/g, ''); e.target.value = d ? num(d) : ''; };
  $('#f_stock').oninput = () => ed.stockTouched = true;
  $('#f_lead').oninput = () => ed.leadTouched = true;
  $$('[data-s]', el).forEach(b => b.onclick = () => { const i = $('#f_stock'); i.value = Math.max(0, (parseInt(i.value, 10) || 0) + +b.dataset.s); ed.stockTouched = true; });
  $('#f_active').onclick = e => { ed.active = !ed.active; e.currentTarget.classList.toggle('on', ed.active); };
  $('[data-act=close]', el).onclick = popLayer;
  $('#saveBtn').onclick = async () => {
    const err = $('#eerr'); err.textContent = '';
    const name = $('#f_name').value.trim(), price = parseInt($('#f_price').value.replace(/\D/g, ''), 10);
    if (!name) return err.textContent = t('err_name');
    if (!price || price < 0) return err.textContent = t('err_price');
    if (ed.photos.some(x => x.loading)) return err.textContent = t('err_wait_photos');
    const stock = parseInt($('#f_stock').value.replace(/\D/g, ''), 10), lead = parseInt($('#f_lead').value.replace(/\D/g, ''), 10);
    const body = { name, price, description: $('#f_desc').value.trim(), active: ed.active, category: ed.category,
      name_ru: $('#f_name_ru').value.trim(), description_ru: $('#f_desc_ru').value.trim(),
      colors: $('#f_colors').value.split(',').map(s => s.trim()).filter(Boolean), photos: ed.photos.map(x => x.ref), color_refs: ed.cp,
      stock: (ed.stockTouched || !ed.id) ? (isNaN(stock) ? 0 : stock) : null, lead_days: (ed.leadTouched || !ed.id) ? (isNaN(lead) ? 0 : lead) : null };
    const btn = $('#saveBtn'); btn.disabled = true; btn.textContent = t('saving');
    try {
      await api(ed.id ? '/api/admin/products/' + ed.id : '/api/admin/products', { method: ed.id ? 'PUT' : 'POST', json: body });
      await loadShop(true); popLayer(); toast(ed.id ? t('saved') : t('added'));
    } catch (e) { err.textContent = e.message; btn.disabled = false; btn.textContent = t('save'); }
  };
  const del = $('#delBtn');
  if (del) del.onclick = async () => {
    if (!await ask(t('confirm_delete'))) return;
    try { await api('/api/admin/products/' + ed.id, { method: 'DELETE' }); closeAll(); await loadShop(true); toast(t('deleted')); } catch (e) { toast(e.message, true); }
  };
  el.scrollTop = 0; pushLayer(el);
};

/* ---------- kategoriyalar ---------- */
function catsListHtml() {
  const n = state.cats.length;
  return `<div class="grab"></div><h2>${t('cats_title')}</h2><div class="hint" style="margin:2px 0 12px">${t('cats_note')}</div>
    ${n ? state.cats.map((c, i) => `<div class="crow2" data-cid="${c.id}"><span class="ce">${esc(c.emoji || '🏷️')}</span><span class="cn"><b>${esc(c.name_uz)}</b><small>${esc(c.name_ru || '—')}</small></span>
      <button data-mv="-1" ${i === 0 ? 'disabled' : ''} aria-label="${t('up')}">${ic('up', 's18')}</button><button data-mv="1" ${i === n - 1 ? 'disabled' : ''} aria-label="${t('down')}">${ic('down', 's18')}</button>
      <button data-ce aria-label="${t('edit')}">${ic('edit', 's18')}</button><button class="del" data-cd aria-label="${t('remove')}">${ic('trash', 's18')}</button></div>`).join('') : `<div class="hint" style="text-align:center;padding:18px">${t('cats_none')}</div>`}
    <button class="cta" data-newcat style="width:100%;margin-top:10px">${ic('plus', 's20')} ${t('cat_new')}</button>`;
}
function catFormHtml(c) {
  return `<div class="grab"></div><h2>${c ? t('cat_edit') : t('cat_new')}</h2>
    <div class="field"><label>${t('emoji')} <span>${t('optional')}</span></label><input class="inp" id="c_emoji" maxlength="4" placeholder="🔑" value="${esc(c ? c.emoji : '')}"></div>
    <div class="field"><label>${t('cat_name_uz')}</label><input class="inp" id="c_uz" maxlength="40" value="${esc(c ? c.name_uz : '')}"></div>
    <div class="field"><label>${t('cat_name_ru')} <span>${t('optional')}</span></label><input class="inp" id="c_ru" maxlength="40" value="${esc(c ? c.name_ru : '')}"><div class="hint">${t('cat_name_ru_hint')}</div></div>
    <div class="err" id="cerr"></div>
    <div style="display:flex;gap:10px"><button class="cta ghost icon" data-cback>${ic('back', 's22')}</button><button class="cta" data-csave style="flex:1">${t('save')}</button></div>`;
}
window.openCatsManager = function () {
  openSheet(catsListHtml());
  const sheet = $('#sheet'); let editing = null;
  const showList = () => { sheet.innerHTML = catsListHtml(); };
  const refresh = async () => { await loadShop(true); showList(); };
  sheet.onclick = async e => {
    const row = e.target.closest('[data-cid]'), id = row && +row.dataset.cid;
    try {
      if (e.target.closest('[data-newcat]')) { editing = null; sheet.innerHTML = catFormHtml(null); }
      else if (e.target.closest('[data-ce]')) { editing = state.cats.find(c => c.id === id); sheet.innerHTML = catFormHtml(editing); }
      else if (e.target.closest('[data-cback]')) showList();
      else if (e.target.closest('[data-mv]')) { await api(`/api/admin/categories/${id}/move`, { method: 'POST', json: { dir: +e.target.closest('[data-mv]').dataset.mv } }); await refresh(); }
      else if (e.target.closest('[data-cd]')) { if (!await ask(t('cat_confirm_del'))) return; await api(`/api/admin/categories/${id}`, { method: 'DELETE' }); await refresh(); toast(t('deleted')); }
      else if (e.target.closest('[data-csave]')) {
        const uz = $('#c_uz').value.trim(); if (!uz) return $('#cerr').textContent = t('err_cat_name');
        e.target.closest('[data-csave]').disabled = true;
        await api(editing ? `/api/admin/categories/${editing.id}` : '/api/admin/categories', { method: editing ? 'PUT' : 'POST', json: { name_uz: uz, name_ru: $('#c_ru').value.trim(), emoji: $('#c_emoji').value.trim() } });
        await refresh(); toast(t('cat_saved'));
      }
    } catch (err) { toast(err.message, true); const sb = $('[data-csave]'); if (sb) sb.disabled = false; }
  };
};

/* ---------- aksiyalar ---------- */
function promoState(p) {
  if (!p.active) return ['end', 'ps_off'];
  if (p.live) return ['live', 'ps_live'];
  return [p.start && p.start > state.today ? 'soon' : 'end', p.start && p.start > state.today ? 'ps_soon' : 'ps_ended'];
}
function promoSummary(p) {
  const what = p.products.length ? t('promo_s_some', { n: p.products.length }) : t('promo_s_all');
  const per = p.start || p.end ? ` · ${p.start ? fmtDate(p.start) : '…'} – ${p.end ? fmtDate(p.end) : '…'}` : '';
  const core = p.type === 'bonus' ? t('promo_s_bonus', { n: p.min_qty, q: p.bonus_qty, name: L(p.bonus_name, p.bonus_name_ru) }) : p.type === 'bulk' ? t('promo_s_bulk', { n: p.min_qty, p: p.percent }) : `-${p.percent}%`;
  return core + ' · ' + what + per;
}
function openPromos() {
  const el = $('#editor2');
  const draw = () => {
    el.innerHTML = `<div class="page"><div class="ehead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><h2>${t('m_promos')}</h2></div><div class="ebody">
      ${state.promos.length ? state.promos.map(p => { const [cls, key] = promoState(p); return `<button class="pm" data-id="${p.id}"><span class="pi">${ic(p.type === 'bonus' ? 'gift' : 'tag', 's22')}</span><span class="pt2"><b>${esc(L(p.title_uz, p.title_ru) || (p.type === 'bonus' ? t('promo_t_bonus') : '-' + p.percent + '%'))}</b><small>${esc(promoSummary(p))}</small></span><span class="sb ${cls}">${t(key)}</span></button>`; }).join('')
        : `<div class="empty sm"><div class="ico">${ic('tag', 's44')}</div><b>${t('promos_none')}</b>${t('promos_none_sub')}</div>`}
      </div><div class="ebar"><button class="cta" data-new>${ic('plus', 's20')} ${t('promo_new')}</button></div></div>`;
  };
  el.onclick = e => {
    if (e.target.closest('[data-act=close]')) return popLayer();
    if (e.target.closest('[data-new]')) return openPromoEditor(null, draw);
    const b = e.target.closest('.pm'); if (b) openPromoEditor(state.promos.find(p => p.id === +b.dataset.id), draw);
  };
  el.onchange = null; draw(); el.scrollTop = 0; pushLayer(el);
}
function openPromoEditor(p, done) {
  const f = p ? { ...p, products: [...p.products] } : { type: 'percent', products: [], percent: 10, min_qty: 3, bonus_product: null, bonus_qty: 1, start: '', end: '', active: true, title_uz: '', title_ru: '' };
  const prods = state.products;
  const html = () => `<div class="grab"></div><h2>${p ? t('promo_edit') : t('promo_new')}</h2>
    <div class="lbl" style="margin-top:12px">${t('promo_type')}</div>
    <div class="seg" id="pType"><button data-ty="percent" class="${f.type === 'percent' ? 'on' : ''}">${t('ty_percent')}</button><button data-ty="bulk" class="${f.type === 'bulk' ? 'on' : ''}">${t('ty_bulk')}</button><button data-ty="bonus" class="${f.type === 'bonus' ? 'on' : ''}">${t('ty_bonus')}</button></div>
    <div class="hint">${t('ty_hint_' + f.type)}</div>
    <div class="field"><label>${t('promo_title_uz')} <span>${t('optional')}</span></label><input class="inp" id="pr_uz" maxlength="60" value="${esc(f.title_uz)}"></div>
    <div class="field"><label>${t('promo_title_ru')} <span>${t('optional')}</span></label><input class="inp" id="pr_ru" maxlength="60" value="${esc(f.title_ru)}"></div>
    <div class="field"><label>${t('promo_products')}</label><div class="chips" style="margin-bottom:8px"><button type="button" class="chip ${f.products.length ? '' : 'on'}" data-all>${t('all_products')}</button></div>
      <div class="pick">${prods.map(x => `<button type="button" class="chip ${f.products.includes(x.id) ? 'on' : ''}" data-pp="${x.id}">${esc(pname(x))}</button>`).join('')}</div></div>
    ${f.type !== 'bonus' ? `<div class="row2"><div class="field"><label>${t('percent')} (%)</label><input class="inp" id="pr_pct" inputmode="numeric" value="${f.percent || ''}"></div>
      ${f.type === 'bulk' ? `<div class="field"><label>${t('min_qty')}</label><input class="inp" id="pr_min" inputmode="numeric" value="${f.min_qty}"></div>` : ''}</div>`
      : `<div class="row2"><div class="field"><label>${t('min_qty')}</label><input class="inp" id="pr_min" inputmode="numeric" value="${f.min_qty}"></div><div class="field"><label>${t('bonus_qty')}</label><input class="inp" id="pr_bq" inputmode="numeric" value="${f.bonus_qty || 1}"></div></div>
      <div class="field"><label>${t('bonus_product')}</label><select class="inp" id="pr_bp"><option value="">—</option>${prods.map(x => `<option value="${x.id}" ${f.bonus_product === x.id ? 'selected' : ''}>${esc(pname(x))}</option>`).join('')}</select></div>`}
    <div class="row2"><div class="field"><label>${t('date_from')}</label><input class="inp" type="date" id="pr_s" value="${esc(f.start)}"></div><div class="field"><label>${t('date_to')}</label><input class="inp" type="date" id="pr_e" value="${esc(f.end)}"></div></div>
    <div class="hint">${t('dates_hint')}</div>
    ${toggleHtml('pr_act', f.active, t('promo_active'), '')}
    <div class="err" id="perr"></div>
    <div style="display:flex;gap:10px;margin-top:6px">${p ? `<button class="cta danger icon" data-del aria-label="${t('remove')}">${ic('trash', 's20')}</button>` : ''}<button class="cta" data-save style="flex:1">${t('save')}</button></div>`;
  const sync = () => { f.title_uz = $('#pr_uz').value; f.title_ru = $('#pr_ru').value; f.start = $('#pr_s').value; f.end = $('#pr_e').value;
    if ($('#pr_pct')) f.percent = parseInt($('#pr_pct').value, 10) || 0; if ($('#pr_min')) f.min_qty = parseInt($('#pr_min').value, 10) || 1;
    if ($('#pr_bq')) f.bonus_qty = parseInt($('#pr_bq').value, 10) || 0; if ($('#pr_bp')) f.bonus_product = +$('#pr_bp').value || null; };
  openSheet(html()); const sheet = $('#sheet');
  sheet.onclick = async e => {
    const ty = e.target.closest('[data-ty]'), pp = e.target.closest('[data-pp]');
    if (ty) { sync(); f.type = ty.dataset.ty; sheet.innerHTML = html(); }
    else if (pp) { sync(); const id = +pp.dataset.pp; f.products = f.products.includes(id) ? f.products.filter(x => x !== id) : [...f.products, id]; const sc = $('.pick').scrollTop; sheet.innerHTML = html(); $('.pick').scrollTop = sc; }
    else if (e.target.closest('[data-all]')) { sync(); f.products = []; sheet.innerHTML = html(); }
    else if (e.target.closest('#pr_act')) { f.active = !f.active; e.target.closest('#pr_act').classList.toggle('on', f.active); }
    else if (e.target.closest('[data-del]')) { if (!await ask(t('promo_confirm_del'))) return; try { await api('/api/admin/promos/' + p.id, { method: 'DELETE' }); await loadShop(true); popLayer(); done(); toast(t('deleted')); } catch (er) { toast(er.message, true); } }
    else if (e.target.closest('[data-save]')) {
      sync(); const err = $('#perr'); err.textContent = '';
      if (f.type !== 'bonus' && (f.percent < 1 || f.percent > 90)) return err.textContent = t('err_percent');
      if (f.type === 'bulk' && f.min_qty < 2) return err.textContent = t('err_minqty');
      if (f.type === 'bonus' && (!f.bonus_product || f.bonus_qty < 1)) return err.textContent = t('err_bonus');
      if (f.start && f.end && f.end < f.start) return err.textContent = t('err_dates');
      const body = { title_uz: f.title_uz.trim(), title_ru: f.title_ru.trim(), type: f.type, products: f.products, percent: f.type === 'bonus' ? 0 : f.percent, min_qty: f.min_qty, bonus_product: f.bonus_product, bonus_qty: f.bonus_qty, start: f.start, end: f.end, active: f.active };
      const btn = e.target.closest('[data-save]'); btn.disabled = true;
      try { await api(p ? '/api/admin/promos/' + p.id : '/api/admin/promos', { method: p ? 'PUT' : 'POST', json: body }); await loadShop(true); popLayer(); done(); toast(t('saved')); }
      catch (er) { err.textContent = er.message; btn.disabled = false; }
    }
  };
}

/* ---------- setlar ---------- */
function openSets() {
  const el = $('#editor2');
  const draw = () => {
    el.innerHTML = `<div class="page"><div class="ehead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><h2>${t('m_sets')}</h2></div><div class="ebody">
      ${state.sets.length ? state.sets.map(s => { const u = s.photos[0] || (s.items.find(i => i.photo) || {}).photo; return `<button class="pm" data-id="${s.id}"><span class="thumb">${u ? `<img src="${esc(thumb(u, 400))}" alt="">` : ic('gift', 's26')}</span><span class="pt2"><b>${esc(sname(s))}</b><small>${t('set_items', { n: s.items.reduce((a, i) => a + i.qty, 0) })} · ${money(s.price)}${s.save > 0 ? ' · ' + t('you_save', { p: money(s.save) }) : ''}</small></span><span class="sb ${s.active && !s.broken ? 'live' : 'end'}">${s.broken ? t('broken') : s.active ? t('ps_live') : t('ps_off')}</span></button>`; }).join('')
        : `<div class="empty sm"><div class="ico">${ic('gift', 's44')}</div><b>${t('sets_none')}</b>${t('sets_none_sub')}</div>`}
      </div><div class="ebar"><button class="cta" data-new>${ic('plus', 's20')} ${t('set_new')}</button></div></div>`;
  };
  el.onclick = e => {
    if (e.target.closest('[data-act=close]')) return popLayer();
    if (e.target.closest('[data-new]')) return window.openSetEditor(null, draw);
    const b = e.target.closest('.pm'); if (b) window.openSetEditor(state.sets.find(s => s.id === +b.dataset.id), draw);
  };
  el.onchange = null; draw(); el.scrollTop = 0; pushLayer(el);
}
window.openSetEditor = function (s, done) {
  const f = { active: s ? s.active : true, items: s ? s.items.map(i => ({ id: i.id, qty: i.qty })) : [{ id: state.products[0] ? state.products[0].id : 0, qty: 1 }], photos: s ? s.refs.map((r, i) => ({ ref: r, url: s.photos[i] })) : [] };
  const el = $('#editor');
  const hasRu = s && (s.name_ru || s.desc_ru);
  el.innerHTML = `<div class="page"><div class="ehead"><button class="round" data-act="close" aria-label="${t('back')}">${ic('back', 's22')}</button><h2>${s ? t('set_edit') : t('set_new')}</h2></div><div class="ebody">
    <div class="lbl" style="margin-top:6px">${t('photos')} <span style="text-transform:none;font-weight:600">${t('set_photos_hint')}</span></div><div id="ph"></div>
    <div class="field"><label>${t('p_name')}</label><input class="inp" id="s_name" maxlength="70" placeholder="${esc(t('set_name_ph'))}" value="${esc(s ? s.name : '')}"></div>
    <div class="field"><label>${t('p_desc')}</label><textarea class="inp" id="s_desc" rows="2" maxlength="400">${esc(s ? s.desc : '')}</textarea></div>
    <details class="ru-box" ${hasRu ? 'open' : ''}><summary>${t('ru_section')}</summary><div class="field"><label>${t('name_ru')}</label><input class="inp" id="s_name_ru" maxlength="70" value="${esc(s ? s.name_ru : '')}"></div>
      <div class="field"><label>${t('desc_ru')}</label><textarea class="inp" id="s_desc_ru" rows="2" maxlength="400">${esc(s ? s.desc_ru : '')}</textarea></div></details>
    <div class="lbl">${t('set_includes')}</div><div id="items"></div>
    <button class="cta ghost sm" id="addItem" type="button" style="margin-top:10px">${ic('plus', 's18')} ${t('add_item')}</button>
    <div class="calc" id="calc"></div>
    <div class="field"><label>${t('set_price')}</label><input class="inp" id="s_price" inputmode="numeric" value="${s ? num(s.price) : ''}"></div>
    ${toggleHtml('s_active', f.active, t('visible'), t('visible_sub'))}
    <div class="err" id="serr"></div>
    ${s ? `<button class="cta danger" id="sDel" style="width:100%;margin-top:6px">${t('set_delete')}</button>` : ''}
  </div><div class="ebar"><button class="cta" id="sSave">${t('save')}</button></div></div>`;
  photoUI($('#ph', el), f.photos, 4);
  const byId = new Map(state.products.map(p => [p.id, p]));
  const price = () => parseInt($('#s_price').value.replace(/\D/g, ''), 10) || 0;
  const calc = () => {
    const full = f.items.reduce((a, i) => a + (byId.get(i.id) ? byId.get(i.id).price * i.qty : 0), 0), pr = price(), save = full - pr;
    $('#calc').innerHTML = `<div><span>${t('sum_separate')}</span><span>${money(full)}</span></div><div><span>${t('set_price')}</span><span>${money(pr)}</span></div><div class="${save > 0 ? 'sv' : ''}"><span>${t('customer_saves')}</span><span>${save > 0 ? money(save) + ' (' + Math.round(save * 100 / (full || 1)) + '%)' : '—'}</span></div>`;
  };
  const drawItems = () => {
    $('#items').innerHTML = f.items.map((it, i) => `<div class="irow" data-i="${i}"><select class="inp">${state.products.map(p => `<option value="${p.id}" ${p.id === it.id ? 'selected' : ''}>${esc(pname(p))} — ${num(p.price)}</option>`).join('')}</select>
      <div class="qty sm"><button type="button" data-q="-1" aria-label="−">${ic('minus')}</button><span>${it.qty}</span><button type="button" data-q="1" aria-label="+">${ic('plus')}</button></div>
      <button class="rm" type="button" data-rm aria-label="${t('remove')}">${ic('x', 's18')}</button></div>`).join('');
    calc();
  };
  drawItems();
  $('#items').onclick = e => { const r = e.target.closest('[data-i]'); if (!r) return; const it = f.items[+r.dataset.i];
    const q = e.target.closest('[data-q]'); if (q) it.qty = Math.max(1, Math.min(50, it.qty + +q.dataset.q));
    else if (e.target.closest('[data-rm]')) { if (f.items.length > 1) f.items.splice(+r.dataset.i, 1); } else return; drawItems(); };
  $('#items').onchange = e => { const r = e.target.closest('[data-i]'); if (r && e.target.matches('select')) { f.items[+r.dataset.i].id = +e.target.value; calc(); } };
  $('#addItem').onclick = () => { if (f.items.length < 12) { f.items.push({ id: state.products[0].id, qty: 1 }); drawItems(); } };
  $('#s_price').oninput = e => { const d = e.target.value.replace(/\D/g, ''); e.target.value = d ? num(d) : ''; calc(); };
  $('#s_active').onclick = e => { f.active = !f.active; e.currentTarget.classList.toggle('on', f.active); };
  $('[data-act=close]', el).onclick = popLayer;
  $('#sSave').onclick = async () => {
    const err = $('#serr'); err.textContent = '';
    const name = $('#s_name').value.trim(); if (!name) return err.textContent = t('err_name');
    if (!price()) return err.textContent = t('err_price');
    if (f.photos.some(x => x.loading)) return err.textContent = t('err_wait_photos');
    const merged = {}; f.items.forEach(i => merged[i.id] = (merged[i.id] || 0) + i.qty);
    const body = { name_uz: name, name_ru: $('#s_name_ru').value.trim(), desc_uz: $('#s_desc').value.trim(), desc_ru: $('#s_desc_ru').value.trim(),
      items: Object.entries(merged).map(([id, qty]) => ({ id: +id, qty })), price: price(), photos: f.photos.map(x => x.ref), active: f.active };
    const btn = $('#sSave'); btn.disabled = true; btn.textContent = t('saving');
    try { await api(s ? '/api/admin/sets/' + s.id : '/api/admin/sets', { method: s ? 'PUT' : 'POST', json: body }); await loadShop(true); popLayer(); if (done) done(); toast(t('saved')); }
    catch (e) { err.textContent = e.message; btn.disabled = false; btn.textContent = t('save'); }
  };
  const del = $('#sDel');
  if (del) del.onclick = async () => { if (!await ask(t('set_confirm_del'))) return;
    try { await api('/api/admin/sets/' + s.id, { method: 'DELETE' }); await loadShop(true); closeAll(); if (done) { /* ro'yxat qayta chizilmaydi */ } toast(t('deleted')); } catch (e) { toast(e.message, true); } };
  el.scrollTop = 0; pushLayer(el);
};

window.adminRerender = () => {
  if (state.tab === 'orders') renderOrders(); else if (state.tab === 'stats') renderStats(); else if (state.tab === 'manage') renderManage();
};
loadOrders();
