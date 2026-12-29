const $ = (id) => document.getElementById(id);
const EU = new Set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE'.split(' '));
const MARKETS = { EBAY_IT: 'Italia', EBAY_DE: 'Germania', EBAY_FR: 'Francia', EBAY_ES: 'Spagna', EBAY_GB: 'Regno Unito', EBAY_US: 'Stati Uniti' };
const DEFAULTS = { markets: ['EBAY_IT', 'EBAY_DE', 'EBAY_US'], country: 'CH', min_value: 200, min_discount: 20, min_price: 40, max_checks: 8, min_pct: 99, min_n: 100, fee: 13, import: 22 };
const STATUS = { verified: 'Seriale verificato su PSA', mismatch: 'Attenzione', missing: 'Seriale inesistente', unreadable: 'Non verificabile', unchecked: 'Non ancora controllato' };
const REPO = location.hostname.endsWith('.github.io')
  ? { owner: location.hostname.split('.')[0], name: location.pathname.split('/')[1] }
  : { owner: 'DaveRoox', name: 'poke-psa10-hunter' };
const API = `https://api.github.com/repos/${REPO.owner}/${REPO.name}`;
const KEY = 'psa10-hunter';

// ---------- stato locale ----------
const blank = () => ({ v: 2, chf: 0.93, targets: [], results: {}, pending: {}, closed: [], openCards: [], strict: false, confirmed: [], sets: {}, langs: {}, settings: { ...DEFAULTS }, token: '' });
let S = blank();
try {
  const saved = JSON.parse(localStorage.getItem(KEY) || '{}');
  S = { ...S, ...saved, settings: { ...DEFAULTS, ...saved.settings } };
  if (saved.settings && !saved.v) S.settings.country = 'CH'; // le prime versioni davano per scontata l'Italia
} catch { /* dati illeggibili: si riparte da zero */ }
const save = () => {
  try { localStorage.setItem(KEY, JSON.stringify(S)); } catch { toast('Il browser non riesce a salvare i dati'); }
};

// ---------- utilità ----------
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else if (k in n && k !== 'list') n[k] = v;
    else n.setAttribute(k, v);
  }
  n.append(...kids.flat().filter((x) => x != null && x !== false));
  return n;
}
const safeUrl = (u) => { try { const x = new URL(u); return x.protocol === 'https:' ? x.href : null; } catch { return null; } };
const link = (text, url, props = {}) => el('a', { href: safeUrl(url) || '#', target: '_blank', rel: 'noopener noreferrer', ...props }, text);
const eur = (v, sign) => new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR', useGrouping: 'always', maximumFractionDigits: Math.abs(v) < 100 ? 2 : 0, signDisplay: sign ? 'exceptZero' : 'auto' }).format(v);
const when = (d) => new Intl.DateTimeFormat('it-IT', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(d));
const day = (d) => new Intl.DateTimeFormat('it-IT', { day: 'numeric', month: 'short' }).format(new Date(d));
const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/♀/g, ' f').replace(/♂/g, ' m').replace(/[^a-z0-9]+/g, ' ').trim();
const sprite = (id) => el('img', { src: `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${id}.png`, alt: '', loading: 'lazy' });
let toastTimer;
function toast(t) {
  $('toast').textContent = t; $('toast').classList.add('on');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').classList.remove('on'), 4500);
}

// ---------- autocompletamento ----------
let DEX = [], hits = [], active = -1;
const label = (id) => { const p = DEX.find((d) => d[0] === id); return p ? p[2] || p[1] : `#${id}`; };
function search(q) {
  const s = plain(q), num = /^\d+$/.test(s) ? Number(s) : null;
  if (!s) return [];
  const score = (p) => {
    if (num === p[0]) return 0;
    const names = p.slice(1).map(plain);
    if (names.includes(s)) return 0;
    if (names.some((n) => n.startsWith(s))) return 1;
    if (names.some((n) => n.split(' ').some((w) => w.startsWith(s)))) return 2;
    return names.some((n) => n.replace(/ /g, '').includes(s.replace(/ /g, ''))) ? 3 : 9;
  };
  return DEX.map((p) => [score(p), p]).filter((x) => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1][0] - b[1][0]).slice(0, 12).map((x) => x[1]);
}
function drawSuggest() {
  const q = $('q').value;
  hits = search(q); active = hits.length ? 0 : -1;
  const show = Boolean(plain(q));
  $('suggest').hidden = !show; $('q').setAttribute('aria-expanded', show);
  $('suggest').replaceChildren(...(hits.length ? hits.map((p, i) => el('li', { id: `s${i}`, role: 'option', onmousedown: (e) => e.preventDefault(), onclick: () => addTarget(p[0]) },
    sprite(p[0]), el('span', {}, p[2] ? `${p[2]} (${p[1]})` : p[1]),
    el('small', {}, S.targets.includes(p[0]) ? 'in lista' : `#${String(p[0]).padStart(4, '0')}`)))
    : [el('li', { className: 'none' }, 'Nessun Pokémon con questo nome')]));
  mark();
}
function mark() {
  [...$('suggest').children].forEach((n, i) => n.role === 'option' || n.getAttribute('role') === 'option' ? n.setAttribute('aria-selected', i === active) : 0);
  if (active >= 0) { $('q').setAttribute('aria-activedescendant', `s${active}`); $(`s${active}`)?.scrollIntoView({ block: 'nearest' }); } else $('q').removeAttribute('aria-activedescendant');
}
const closeSuggest = () => { $('suggest').hidden = true; $('q').setAttribute('aria-expanded', 'false'); };
$('q').addEventListener('input', drawSuggest);
$('q').addEventListener('focus', () => $('q').value && drawSuggest());
$('q').addEventListener('blur', () => setTimeout(closeSuggest, 120));
$('q').addEventListener('keydown', (e) => {
  if (e.key === 'Escape') return closeSuggest();
  if (!hits.length || $('suggest').hidden) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); active = (active + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length; mark(); }
  if (e.key === 'Enter') { e.preventDefault(); addTarget(hits[active][0]); }
});

async function addTarget(id) {
  $('q').value = ''; closeSuggest();
  if (S.targets.includes(id)) return toast(`${label(id)} è già nella lista`);
  S.targets.unshift(id); S.closed = S.closed.filter((x) => x !== id); save(); render();
  if (S.token) scan([id]);
  else { const r = await fetchResult(id).catch(() => null); if (r && S.targets.includes(id)) { if (r.chf) S.chf = r.chf; S.results[id] = r; save(); render(); } }
}

// ---------- GitHub ----------
const gh = (path, opt = {}) => fetch(API + path, { cache: 'no-store', ...opt, headers: { Accept: 'application/vnd.github+json', ...(S.token ? { Authorization: `Bearer ${S.token}` } : {}), ...opt.headers } });
async function fetchResult(id) {
  const r = await gh(`/contents/results/${id}.json?ref=data`, { headers: { Accept: 'application/vnd.github.raw+json' } });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}
function explain(status) {
  if (status === 401) return 'Token GitHub non valido o scaduto';
  if (status === 403) return 'Il token non ha il permesso Actions: Read and write';
  if (status === 404) return 'Il token non ha accesso a questo repository';
  if (status === 422) return 'GitHub ha rifiutato la richiesta';
  return `GitHub ha risposto con errore ${status}`;
}
async function scan(ids) {
  ids = ids.filter((id) => !S.pending[id]);
  if (!ids.length) return;
  if (!S.token) { openSettings(true); return; }
  const req = `r${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
  const { fee, import: imp, ...options } = S.settings;
  const started = Date.now();
  ids.forEach((i) => { S.pending[i] = { req, started }; }); save(); render();
  try {
    const r = await gh('/actions/workflows/scan.yml/dispatches', { method: 'POST', body: JSON.stringify({ ref: 'main', inputs: { request_id: req, pokemon: ids.join(','), options: JSON.stringify(options) } }) });
    if (!r.ok) throw Object.assign(new Error(explain(r.status)), { status: r.status });
    poll();
  } catch (e) {
    ids.forEach((i) => delete S.pending[i]); save(); render();
    toast(e instanceof TypeError ? 'Connessione a GitHub non riuscita' : e.message);
    if (e.status === 401) { openSettings(true); tokenMsg('GitHub non riconosce il token salvato. Creane uno nuovo e incollalo qui.'); }
  }
}
let polling = false;
async function poll() {
  if (polling) return;
  polling = true;
  while (Object.keys(S.pending).length) {
    await new Promise((r) => setTimeout(r, 8000));
    const groups = {};
    for (const [id, p] of Object.entries(S.pending)) (groups[p.req] ||= { ids: [], started: p.started }).ids.push(Number(id));
    for (const [req, g] of Object.entries(groups)) {
      try {
        const q = await gh('/actions/workflows/scan.yml/runs?per_page=30');
        if (q.status === 401 || q.status === 403) throw Object.assign(new Error(explain(q.status)), { stop: q.status === 401 });
        const run = (await q.json()).workflow_runs?.find((x) => x.display_title === `scan ${req}`);
        const ended = run?.status === 'completed';
        for (const id of g.ids) {
          const res = await fetchResult(id);
          if (res?.request_id === req) finish(id, res);
          else if (ended || (!run && Date.now() - g.started > 6e5)) finish(id, { ...(S.results[id] || {}), error: 'La ricerca non è riuscita', log: run?.html_url });
        }
      } catch (e) {
        if (e.stop) { g.ids.forEach((i) => delete S.pending[i]); save(); render(); toast(e.message); }
      }
    }
  }
  polling = false;
}
function finish(id, res) {
  delete S.pending[id];
  if (res.chf) S.chf = res.chf;
  if (S.targets.includes(id)) {
    const old = S.results[id];
    S.results[id] = res.error && old?.cards ? { ...old, error: res.error, log: res.log } : res;
  }
  save(); render();
}

// ---------- calcoli ----------
// Svizzera: ogni invio dall'estero paga IVA 8,1% e lo sdoganamento della Posta (tariffe di dicembre 2026, IVA esclusa).
const abroad = (l) => (S.settings.country === 'CH' ? l.country !== 'CH' : Boolean(l.country) && !EU.has(l.country));
function landed(l) {
  const base = l.price_eur + (l.ship_eur || 0);
  if (!abroad(l)) return base;
  if (S.settings.country !== 'CH') return base * (1 + S.settings.import / 100);
  const chf = base * S.chf, vat = chf * 0.081;
  const fee = Math.min(70, (!l.country || EU.has(l.country) ? 13 : 16) + chf * 0.03) * 1.081;
  return (chf + (vat > 5 ? vat + fee : 0)) / S.chf;
}
const net = (c, l) => (c.value ? c.value.median_eur * (1 - S.settings.fee / 100) - landed(l) : null);
const cardsOf = (id) => (S.results[id]?.cards || []).map((c) => ({ ...c, listings: c.listings.filter((l) => !l.manual) })).filter((c) => c.lead || c.listings.length);
const ref = (l) => `${l.url}|${l.cert}`;
const discount = (c, l) => (c.value ? 1 - landed(l) / c.value.median_eur : null);
const deal = (c, l) => !c.value || (c.value.median_eur >= S.settings.min_value && discount(c, l) >= S.settings.min_discount / 100);
function view(id) {
  return cardsOf(id).map((c) => {
    const ls = c.listings.map((l) => (l.status === 'unchecked' && S.confirmed.includes(ref(l)) ? { ...l, status: 'verified', byMe: true } : l))
      .filter((l) => deal(c, l) && !['mismatch', 'missing'].includes(l.status) && (!S.strict || l.status === 'verified')).map((l) => ({ ...l, net: net(c, l) })).sort((a, b) => (b.status === 'verified') - (a.status === 'verified') || (b.net ?? -1e9) - (a.net ?? -1e9));
    const ok = ls.filter((l) => !['mismatch', 'missing'].includes(l.status) && l.net != null).sort((a, b) => b.net - a.net);
    return { ...c, ls, best: ok.length ? ok[0].net : null };
  }).filter((c) => c.ls.length || c.lead).sort((a, b) => (b.best ?? -1e9) - (a.best ?? -1e9) || (b.value?.median_eur ?? 0) - (a.value?.median_eur ?? 0));
}

// ---------- pagina ----------
const toggle = (list, id, on) => { S[list] = S[list].filter((x) => x !== id); if (on) S[list].push(id); save(); };
function listing(id, c, l) {
  const extra = abroad(l);
  const pct = c.value ? landed(l) / c.value.median_eur : 1;
  return el('div', { className: 'listing' },
    safeUrl(l.image) ? el('img', { src: safeUrl(l.image), alt: `Foto dell’annuncio di ${l.seller || 'venditore'}`, loading: 'lazy' }) : el('div', { className: 'noimg' }, 'Foto nel link'),
    el('div', { className: 'top' }, link(l.seller ? `${l.platform}: ${l.seller}` : `Offerta su ${l.platform}`, l.url), el('span', { className: 'price' }, eur(l.price_eur))),
    el('div', {},
      el('p', {}, l.trust ? `${l.trust[0].toUpperCase()}${l.trust.slice(1)}, controlla feedback e foto sul sito` : l.tip ? 'Venditore e foto da controllare nell’annuncio' : `${l.feedback_pct.toLocaleString('it-IT')}% positivi su ${l.feedback_n.toLocaleString('it-IT')} feedback`, l.country ? `, da ${l.country}` : ''),
      el('p', {}, `Costo totale stimato ${eur(landed(l))}`, l.ship_eur == null ? ', spedizione da verificare' : '', extra ? ', import incluso' : '', l.net != null ? `. Margine ${eur(l.net, true)}` : ''),
      c.value ? el('p', {}, `${Math.abs(Math.round(discount(c, l) * 100))}% ${discount(c, l) >= 0 ? 'sotto' : 'sopra'} il valore di mercato`) : null,
      el('p', { className: `st ${l.status}` }, l.byMe ? 'Seriale confermato da te' : STATUS[l.status] || l.status, l.note ? `: ${l.note}` : ''),
      pct < 0.5 ? el('p', { className: 'st mismatch' }, 'Prezzo molto sotto il mercato: controlla con cura prima di comprare') : null,
      l.cert ? el('p', {}, link(`Seriale ${l.cert} su PSA`, `https://www.psacard.com/cert/${encodeURIComponent(l.cert)}`)) : null,
      l.cert && (l.byMe || l.status === 'unchecked') ? el('label', { className: 'check' }, el('input', { type: 'checkbox', checked: Boolean(l.byMe), onchange: (e) => { toggle('confirmed', ref(l), e.target.checked); render(); } }), 'Su PSA è questa carta, voto 10, come in foto') : null));
}
const noPicture = () => el('span', { className: 'thumb none' }, 'Senza immagine');
// Tutte le fonti del progetto, anche quando non concordano, ognuna con la sua pagina.
// PokeInvest dà il valore, i mercati il prezzo più basso richiesto. PSA non fornisce prezzi alle app: si apre la sua pagina.
function sources(id, c, q) {
  const on = S.results[id]?.sources || [];
  const ask = (name) => {
    if (!c.asks) return 'premi Aggiorna';
    if (!(name in c.asks)) return on.includes(name) ? 'non controllato' : 'non collegato';
    if (name === 'CardTrader' && !c.links?.CardTrader) return 'carta non in catalogo';
    return c.asks[name] == null ? 'nessuna PSA 10' : `in vendita da ${eur(c.asks[name])}`;
  };
  const item = (name, url, text) => [safeUrl(url) ? link(name, url) : name, `: ${text}`];
  return [' (', item('PokeInvest', c.page, eur(c.value.median_eur)), '; ',
    item('CardTrader', c.links?.CardTrader, ask('CardTrader')), '; ',
    item('eBay', `https://www.ebay.com/sch/i.html?_nkw=${q}%20PSA%2010`, ask('eBay')), '; ',
    item('PSA', `https://www.psacard.com/auctionprices/search?q=${q}`, 'prezzo sul sito'), ')'].flat();
}
function cardView(id, c) {
  const key = `${id}/${c.id}`, name = c.name.replace(/\s*#\S+$/, ''), num = c.name.match(/#(\S+)$/)?.[1];
  const v = c.value, q = encodeURIComponent(`${name.replace(/\[.*?\]/g, '').trim()} ${num || ''} ${CODES[lang(c)]}`.replace(/\s+/g, ' ').trim());
  const thumb = safeUrl(c.image) || safeUrl(c.ls.find((l) => l.image)?.image);
  const fact = (a, b) => el('div', {}, el('dt', {}, a), el('dd', {}, ...[b].flat()));
  return el('details', { className: c.ls.length ? 'card deal' : 'card', open: S.openCards.includes(key), ontoggle: (e) => toggle('openCards', key, e.target.open) },
    el('summary', {}, el('span', { className: 'chev' }), thumb ? el('img', { className: 'thumb', src: thumb, alt: `Carta ${name}`, loading: 'lazy', onerror: (e) => e.target.replaceWith(noPicture()) }) : noPicture(),
      el('div', { className: 'who' }, el('h3', {}, name, num ? ` #${num}` : ''), el('p', {}, [c.set, c.ls.length ? `${c.ls.length} ${c.ls.length === 1 ? 'offerta' : 'offerte'}` : 'nessuna offerta conveniente'].filter(Boolean).join(' · '))),
      el('div', { className: 'gain' }, !c.ls.length ? [el('b', {}, eur(c.value.median_eur)), el('small', {}, 'valore')] : [el('b', { className: c.best > 0 ? 'pos' : 'neg' }, c.best == null ? '–' : eur(c.best, true)), el('small', {}, 'margine')])),
    el('dl', { className: 'facts' },
      v ? fact('Valore PSA 10', [el('b', {}, eur(v.median_eur)), ...sources(id, c, q)]) : fact('Valore PSA 10', 'nessuna vendita recente'),
      v ? fact('Intervallo', `${eur(v.low_eur)} – ${eur(v.high_eur)}`) : null,
      v ? fact('Vendite', v.from ? `${v.n}, ${day(v.from)} – ${day(v.to)}` : `${v.n}${v.days ? ` in ${v.days} giorni` : ''}`) : null,
      v?.sources?.length ? fact('Dove', v.sources.map(([k, n]) => `${k} ${n}`).join(', ')) : null,
      c.pop10 != null ? fact('Popolazione PSA', c.pop10.toLocaleString('it-IT')) : null),
    v?.old || v?.days > 90 ? el('p', { className: 'msg warn' }, 'Nessuna vendita negli ultimi 90 giorni: il valore si basa su vendite più vecchie.') : null,
    v && v.n < 5 ? el('p', { className: 'msg warn' }, 'Poche vendite: il valore è poco affidabile.') : null,
    v && c.listings.some((l) => !l.sure) ? el('p', { className: 'msg warn' }, 'Abbinamento incerto: controlla set e variante.') : null,
    c.ls.map((l) => listing(id, c, l)),
    el('p', { className: 'msg' }, 'Cerca anche su ', link('Cardmarket', `https://www.cardmarket.com/it/Pokemon/Products/Search?searchString=${q}`), ', ', link('Vinted', `https://www.vinted.it/catalog?search_text=${q}%20PSA%2010`),
      c.page ? [' o apri lo ', link('storico vendite', c.page)] : null, '.'));
}
function ctWhy(s) {
  const w = ['altra lingua', 'altra variante', 'venditore senza garanzie', 'prezzo non conveniente'].filter((k) => s[k]).map((k) => `${k} ${s[k]}`);
  return w.length ? ` Scartate: ${w.join(', ')}.` : '';
}
// La lingua si ricava dal nome dell'espansione: senza indicazione la carta è inglese.
const LANGS = { japanese: 'Giapponese', chinese: 'Cinese', korean: 'Coreano', german: 'Tedesco', french: 'Francese', italian: 'Italiano', spanish: 'Spagnolo' };
// Codice aggiunto alle ricerche sui siti.
const CODES = { Inglese: 'en', Giapponese: 'jap', Coreano: 'kr', Cinese: 'cn', Tedesco: 'de', Francese: 'fr', Italiano: 'ita', Spagnolo: 'es' };
const lang = (c) => LANGS[(c.set || '').toLowerCase().split(' ').find((w) => LANGS[w])] || 'Inglese';
function sourceText(on) {
  const last = Object.values(S.results).filter((r) => r.sources && r.scanned_at).sort((a, b) => b.scanned_at.localeCompare(a.scanned_at))[0]?.sources || [];
  const off = ['CardTrader', 'eBay'].filter((x) => !on.includes(x)), old = off.filter((x) => last.includes(x)), no = off.filter((x) => !last.includes(x));
  return [on.length ? `Cercato in automatico su ${on.join(' e ')}.` : '', old.length ? `Premi Aggiorna per cercare anche su ${old.join(' e ')}.` : '',
    no.length ? `Non ancora collegato: ${no.join(' e ')}.` : '', 'Cardmarket non permette la ricerca automatica.'].filter(Boolean).join(' ');
}
function targetView(id) {
  const r = S.results[id], p = S.pending[id], every = view(id).filter((c) => c.ls.length || c.value?.median_eur >= S.settings.min_value);
  const langs = [...new Set(every.map(lang))].sort(), only = langs.includes(S.langs[id]) ? S.langs[id] : '';
  const inLang = every.filter((c) => !only || lang(c) === only), count = {};
  for (const c of inLang) if (c.set) count[c.set] = (count[c.set] || 0) + 1;
  const sets = Object.keys(count).sort((a, b) => a.localeCompare(b, 'it')), set = count[S.sets[id]] ? S.sets[id] : '';
  const all = inLang.filter((c) => !set || c.set === set), cards = all.filter((c) => c.ls.length), rest = all.filter((c) => !c.ls.length), deals = every.filter((c) => c.ls.length);
  const hidden = cardsOf(id).flatMap((c) => c.listings).filter((l) => ['mismatch', 'missing'].includes(l.status)).length;
  const sub = p ? 'Ricerca in corso, di solito qualche minuto' : r?.scanned_at ? `${deals.length} ${deals.length === 1 ? 'occasione' : 'occasioni'} · ${when(r.scanned_at)}` : 'Mai cercato';
  const best = deals[0]?.best;
  return el('details', { className: 'target', open: !S.closed.includes(id), ontoggle: (e) => { if (e.target.classList.contains('target')) { toggle('closed', id, !e.target.open); drawToggle(); } } },
    el('summary', {}, sprite(id), el('div', { className: 'who' }, el('h2', {}, label(id)), el('p', {}, sub)),
      best > 0 ? el('div', { className: 'gain' }, el('b', { className: 'pos' }, eur(best, true)), el('small', {}, 'migliore')) : null, el('span', { className: 'chev' })),
    el('div', { className: 'body' },
      el('div', { className: 'row' },
        el('button', { className: 'primary', disabled: Boolean(p), onclick: () => scan([id]) }, p ? 'Ricerca in corso…' : 'Aggiorna'),
        el('button', { className: 'link', onclick: () => removeTarget(id) }, 'Rimuovi')),
      langs.length > 1 ? el('label', { className: 'setpick' }, 'Lingua', el('select', { onchange: (e) => { S.langs[id] = e.target.value; save(); render(); $('targets').querySelector(`[data-lang="${id}"]`)?.focus(); }, 'data-lang': String(id) },
        el('option', { value: '' }, `Tutte (${every.length})`), langs.map((x) => el('option', { value: x, selected: x === only }, `${x} (${every.filter((c) => lang(c) === x).length})`)))) : null,
      sets.length > 1 ? el('label', { className: 'setpick' }, 'Espansione', el('select', { onchange: (e) => { S.sets[id] = e.target.value; save(); render(); $('targets').querySelector(`[data-set="${id}"]`)?.focus(); }, 'data-set': String(id) },
        el('option', { value: '' }, `Tutte (${inLang.length})`), sets.map((x) => el('option', { value: x, selected: x === set }, `${x} (${count[x]})`)))) : null,
      r?.error ? el('p', { className: 'msg bad' }, r.error, '. ', r.log ? link('Apri il log', r.log) : null) : null,
      (r?.warnings || []).map((w) => el('p', { className: 'msg warn' }, w)),
      r?.scanned_at ? el('p', { className: 'msg' }, sourceText(r.sources || [])) : null,
      cards.map((c) => cardView(id, c)),
      r?.cards && !cards.length ? el('p', { className: 'msg' }, (set || only) && deals.length ? `Nessuna occasione con questi filtri. In tutto il Pokémon: ${deals.length}.` : `Nessuna occasione ora: servono offerte almeno il ${S.settings.min_discount}% sotto il valore, su carte da ${eur(S.settings.min_value)} in su.${r.sources?.includes('eBay') ? ` Annunci eBay trovati: ${r.stats.found}, con venditore affidabile: ${r.stats.passed}, abbinati a una carta: ${r.stats.matched}.` : ''}${r.stats?.ct ? ` Su CardTrader: ${r.stats.ct.gradate} carte gradate in vendita, di cui ${r.stats.ct.psa10} PSA 10.${ctWhy(r.stats.ct)}` : ''}`) : null,
      rest.length ? el('details', { className: 'card', open: S.openCards.includes(`${id}/rest`), ontoggle: (e) => { if (e.target === e.currentTarget) toggle('openCards', `${id}/rest`, e.target.open); } },
        el('summary', {}, el('span', { className: 'chev' }), el('div', { className: 'who' }, el('h3', {}, 'Altre carte controllate'), el('p', {}, `${rest.length}, nessuna offerta conveniente ora`))),
        rest.map((c) => cardView(id, c))) : null,
      hidden ? el('p', { className: 'msg' }, `${hidden} ${hidden === 1 ? 'offerta scartata' : 'offerte scartate'} perché il seriale non torna.`) : null));
}
function drawToggle() { $('toggle-all').textContent = S.targets.every((i) => S.closed.includes(i)) ? 'Apri tutti' : 'Chiudi tutti'; }
function render() {
  $('targets').replaceChildren(...S.targets.map(targetView));
  $('empty').hidden = $('tools').hidden = false;
  $('empty').hidden = S.targets.length > 0; $('tools').hidden = !S.targets.length;
  $('setup').hidden = Boolean(S.token); $('only-ok').checked = S.strict;
  $('refresh-all').disabled = !S.targets.length || S.targets.every((i) => S.pending[i]);
  drawToggle();
}
function removeTarget(id) {
  if (!confirm(`Rimuovere ${label(id)} e i suoi risultati?`)) return;
  S.targets = S.targets.filter((x) => x !== id);
  delete S.results[id]; delete S.sets[id]; delete S.langs[id]; delete S.pending[id]; save(); render();
}

// ---------- finestre ----------
const NUMS = ['min_value', 'min_discount', 'min_price', 'max_checks', 'min_pct', 'min_n', 'fee', 'import'];
$('s-markets').append(...Object.entries(MARKETS).map(([k, v]) => el('label', {}, el('input', { type: 'checkbox', value: k }), v)));
$('secrets-link').href = `https://github.com/${REPO.owner}/${REPO.name}/settings/secrets/actions`;
const tokenMsg = (t) => { $('token-msg').textContent = t || ''; $('token-msg').hidden = !t; if (t) $('token-msg').scrollIntoView({ block: 'center' }); };
// Dice perché un token non va, senza mai mostrarlo. null = valido.
async function tokenProblem(t) {
  if (!t) return null;
  if (!/^(github_pat_|gh[pousr]_)/.test(t)) return 'Questo non è un token GitHub: deve iniziare con github_pat_. Le chiavi PSA e PokeInvest vanno invece nei secrets del repository.';
  if (t.startsWith('github_pat_') && t.length < 90) return `Il token sembra incompleto: ha ${t.length} caratteri, di solito sono 93. Copialo con il pulsante accanto al token su GitHub.`;
  try {
    const r = await fetch(API, { cache: 'no-store', headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${t}` } });
    if (r.status === 401) return 'GitHub non riconosce questo token: è scaduto, è stato eliminato o è stato copiato male. Creane uno nuovo e incollalo qui.';
    if (!r.ok) return explain(r.status);
  } catch { return 'Connessione a GitHub non riuscita: riprova tra poco.'; }
  return null;
}
function openSettings(setup) {
  tokenMsg('');
  $('s-token').value = S.token; $('s-country').value = S.settings.country;
  document.querySelectorAll('#s-markets input').forEach((i) => { i.checked = S.settings.markets.includes(i.value); });
  NUMS.forEach((k) => { $(`s-${k}`).value = S.settings[k]; });
  $('keys').open = Boolean(setup) || !S.token;
  $('settings').showModal();
}
$('settings-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const markets = [...document.querySelectorAll('#s-markets input:checked')].map((i) => i.value);
  if (!markets.length) return toast('Scegli almeno un mercato eBay');
  const token = $('s-token').value.replace(/^\s*bearer\s+/i, '').replace(/[\s"'\u200b-\u200d\ufeff]/g, '');
  $('s-save').disabled = true; $('s-save').textContent = 'Controllo il token…';
  const problem = await tokenProblem(token);
  $('s-save').disabled = false; $('s-save').textContent = 'Salva';
  if (problem) return tokenMsg(problem);
  S.token = token; S.settings.markets = markets; S.settings.country = $('s-country').value;
  NUMS.forEach((k) => { S.settings[k] = Number($(`s-${k}`).value); });
  save(); $('settings').close(); render(); toast('Impostazioni salvate');
});
document.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => b.closest('dialog').close()));
$('open-settings').addEventListener('click', () => openSettings());
$('setup-open').addEventListener('click', () => openSettings(true));
$('refresh-all').addEventListener('click', () => scan([...S.targets]));
$('only-ok').addEventListener('change', (e) => { S.strict = e.target.checked; save(); render(); });
$('toggle-all').addEventListener('click', () => { S.closed = S.targets.every((i) => S.closed.includes(i)) ? [] : [...S.targets]; save(); render(); });

try { DEX = await (await fetch('pokemon.json')).json(); } catch { toast('Elenco Pokémon non caricato: ricarica la pagina'); }
render();
poll();
