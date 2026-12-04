/* Legodingo13 — compteur v5. Pas de dépendance aux autres scripts. */
(() => {
  'use strict';
  const root = document.querySelector('.page-view-counter');
  if (!root || window.LegodingoViews) return;
  const backend = root.dataset.viewBackend || '';
  const legacy = 'https://page-views-api.ratneshc.com/api/v1';
  const base = backend || legacy;
  const site = root.dataset.viewSite;
  const path = root.dataset.viewPath;
  const mode = backend ? 'd1' : 'legacy';
  const number = root.querySelector('.page-view-number');
  const debug = new URLSearchParams(location.search).get('debugviews') === '1';
  const log = [];
  const fmt = new Intl.NumberFormat('fr-FR');
  const inflight = new Map();
  const state = new Map();
  let lastRead = 0;
  function record(event, details = {}) {
    const entry = {time: new Date().toISOString(), event, ...details};
    log.push(entry); if (log.length > 100) log.shift();
    if (debug) console.info('[Compteur v5]', entry);
  }
  function valid(raw) {
    if (typeof raw === 'string' && /^\d+$/.test(raw.trim())) raw = Number(raw);
    return typeof raw === 'number' && Number.isSafeInteger(raw) && raw >= 0 ? raw : null;
  }
  function key(p) { return `legodingo13:pageviews:v5:${base}:${site}:${p}`; }
  function backup(p) {
    let candidates = [];
    try {
      const built = JSON.parse(root.dataset.viewSnapshot || "{}")[p];
      if (built && valid(built.value)!==null && Number.isFinite(Date.parse(built.at))) candidates.push({value:valid(built.value),at:Date.parse(built.at),source:"build"});
    } catch (_) {}
    if (p === path) {
      const v = valid(root.dataset.viewFallback);
      const t = Date.parse(root.dataset.viewFallbackAt || '');
      if (v !== null && Number.isFinite(t)) candidates.push({value:v, at:t, source:'build'});
    }
    try {
      const cached = JSON.parse(localStorage.getItem(key(p)) || 'null');
      if (cached && valid(cached.value) !== null && Number.isFinite(cached.at)) {
        candidates.push({value:valid(cached.value), at:cached.at, source:'cache'});
      }
    } catch (_) {}
    if (state.has(p)) candidates.push({...state.get(p), source:'memoire'});
    candidates.sort((a,b) => b.at-a.at);
    return candidates[0] || null;
  }
  function save(p, v) {
    const item = {value:v, at:Date.now(), source:'network'};
    state.set(p, item);
    try { localStorage.setItem(key(p), JSON.stringify(item)); } catch (_) {}
    return item;
  }
  function show(item, error = '') {
    if (!number) return;
    number.textContent = item ? fmt.format(item.value) : '—';
    root.dataset.viewSource = item ? item.source : 'unavailable';
    root.dataset.viewStatus = error ? 'stale' : item?.source === 'network' ? 'live' : 'loading';
    root.title = item ? `${fmt.format(item.value)} visites de cette page${item.source === 'network' ? '' : ' — dernière valeur connue le '+new Date(item.at).toLocaleString('fr-FR')}` : 'Compteur temporairement indisponible';
    if (error) root.title += ' ; '+error;
  }
  function urlFor(action,p) {
    const u = new URL(`${base}/${action}`);
    if (!backend) u.searchParams.set('site', site);
    if (p) u.searchParams.set('path', p);
    return u;
  }
  async function request(action,p, eventId = null) {
    const url = urlFor(action,p);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6500);
    try {
      const response = await fetch(url, {method: backend && action==='track' ? 'POST' : 'GET', cache:'no-store', credentials:'omit', keepalive:action==='track', signal:controller.signal,
        ...(backend && action==='track' ? {headers:{'Content-Type':'text/plain;charset=UTF-8'},body:JSON.stringify({id:eventId,path:p})} : {})});
      const raw = await response.text();
      let data; try { data = JSON.parse(raw); } catch (_) { data = null; }
      record(action, {path:p, status:response.status, result:data && typeof data==='object' ? data : null});
      if (!response.ok) { const e = new Error(`HTTP ${response.status}`); e.status=response.status; throw e; }
      if (!data || typeof data !== 'object' || data.error || data.success===false) throw new Error('Réponse API invalide');
      if (backend || action==='views') {
        if (valid(data.views)===null) throw new Error('Nombre de visites invalide');
      }
      return data;
    } catch (e) { record(action+'-error',{path:p,error:String(e)}); throw e; }
    finally { clearTimeout(timeout); }
  }
  async function read(p) {
    if (inflight.has(p)) return inflight.get(p);
    const promise = (async () => {
      try { return save(p,valid((await request('views',p)).views)); }
      catch(e) { const previous=backup(p); if (previous) return {...previous, error:String(e)}; throw e; }
    })();
    inflight.set(p,promise);
    try {return await promise;} finally {inflight.delete(p);}
  }
  async function refresh() {
    if (inflight.has(path)) return;
    lastRead=Date.now();
    try { const r=await read(path); show(r,r.error || ''); }
    catch(e) {show(backup(path),String(e));}
  }
  async function track(p) {
    // Same ID for any retry; only D1 mode retries a write. No retry of legacy GET track.
    const id = typeof crypto.randomUUID==='function' ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)), x=>x.toString(16).padStart(2,'0')).join('');
    try {
      let data;
      try { data=await request('track',p,id); }
      catch(e) {
        if (!backend || (e.status && e.status<500)) throw e;
        await new Promise(resolve=>setTimeout(resolve,500));
        data=await request('track',p,id);
      }
      if (backend) return save(p,valid(data.views));
      return await read(p);
    } catch(e) {
      record('track-failed',{path:p,error:String(e)});
      const item=await read(p);
      return {...item, error:'Incrémentation non confirmée ; '+(item.error || String(e))};
    }
  }
  window.LegodingoViews = {read, track, refresh, diagnostics:()=>({version:5, mode, base, site, path, source:root.dataset.viewSource, status:root.dataset.viewStatus, logs:log.slice()})};
  show(backup(path));
  // Preview/file/localhost must never create production traffic.
  const production = location.origin === 'https://legodingo13.github.io' && location.pathname.startsWith('/site-internet-legodingo13/');
  if (!production) { record('preview-no-track'); return; }
  let initial = true;
  (async()=>{
    try { const item=await track(path); show(item,item.error || ''); }
    catch(e) {show(backup(path),String(e));}
    finally {lastRead=Date.now();initial=false;}
  })();
  function refreshIfNeeded() {if (!initial && document.visibilityState==='visible' && Date.now()-lastRead>60000) refresh();}
  document.addEventListener('visibilitychange',refreshIfNeeded);
  window.addEventListener('pageshow',refreshIfNeeded);
  setInterval(refreshIfNeeded,60000);
})();
