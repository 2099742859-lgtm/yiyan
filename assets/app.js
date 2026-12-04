/* 一言 · yiyan
   纯静态：本地句子库优先，按分类懒加载；可选在线接口补充。 */

(() => {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* 首屏种子：不依赖任何请求，打开即有内容 */
  const SEED = [
    ['我们终此一生，就是要摆脱他人的期待，找到真正的自己。', '无声告白', '伍绮诗'],
    ['人生如逆旅，我亦是行人。', '临江仙·送钱穆父', '苏轼'],
    ['所谓无底深渊，下去，也是前程万里。', '素履之往', '木心'],
    ['在这个世界上，不是所有合理的和美好的都能按照自己的愿望存在或实现。', '平凡的世界', '路遥'],
    ['所有的告别，都是对过去的自己说再见。', '朝花夕拾', ''],
    ['愿你一生努力，一生被爱，想要的都拥有，得不到的都释怀。', '网络', ''],
    ['心之所向，素履以往；生如逆旅，一苇以航。', '尘曲', '七堇年'],
    ['山川是不卷收的文章，日月为你掌灯伴读。', '万水千山走遍', '简媜']
  ].map(([t, f, w]) => ({ t, f, w, k: 'seed' }));

  const KEY = 'yiyan:prefs';
  const state = {
    cat: 'all',          // 当前分类；all 或不存在的 key 视为全部
    pool: SEED,          // 当前可抽取的句子池
    all: null,           // 全部句子（懒加载）
    cache: new Map(),    // key -> 句子池
    last: [],            // 最近出现的，避免连续重复
    index: 0,            // 展示序号（本地累计）
    cats: [],
    stats: null,
    online: false
  };

  const els = {
    text: $('#quoteText'),
    from: $('#quoteFrom'),
    body: $('#quoteBody'),
    counter: $('#counter'),
    chips: $('#chips'),
    toast: $('#toast'),
    stats: $('#stats')
  };

  /* ── 偏好 ─────────────────────────────────────────── */
  function prefs(read) {
    try {
      if (read) return JSON.parse(localStorage.getItem(KEY) || '{}');
      return null;
    } catch { return read ? {} : null; }
  }
  function savePrefs(patch) {
    try { localStorage.setItem(KEY, JSON.stringify({ ...(prefs(true) || {}), ...patch })); } catch {}
  }

  /* ── 主题 ─────────────────────────────────────────── */
  function applyTheme(t) {
    document.documentElement.dataset.theme = t;
    $('#themeBtn').setAttribute('aria-label', t === 'dark' ? '切换到浅色' : '切换到深色');
    $('#themeBtn').textContent = t === 'dark' ? '◐' : '◑';
  }
  function initTheme() {
    const qp = new URLSearchParams(location.search).get('theme');
    if (qp === 'dark' || qp === 'light') { applyTheme(qp); return; }
    const saved = (prefs(true) || {}).theme;
    const sys = matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    applyTheme(saved || sys);
  }

  /* ── Toast ───────────────────────────────────────── */
  let toastTimer;
  function toast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => els.toast.classList.remove('show'), 1900);
  }

  /* ── 渲染一句 ─────────────────────────────────────── */
  function pick() {
    const p = state.pool;
    if (!p || !p.length) return null;
    if (p.length === 1) return p[0];
    for (let i = 0; i < 24; i++) {
      const q = p[(Math.random() * p.length) | 0];
      if (!state.last.includes(q.t)) return q;
    }
    return p[(Math.random() * p.length) | 0];
  }

  function render(q, animate = true) {
    if (!q) return;
    els.text.textContent = q.t;
    els.text.classList.toggle('long', q.t.length > 48);

    const from = (q.f || '').trim();
    const who = (q.w || '').trim();
    let tail = '';
    if (from && who) tail = `<em>——</em> 《${esc(from)}》 · ${esc(who)}`;
    else if (from) tail = `<em>——</em> 《${esc(from)}》`;
    else if (who) tail = `<em>——</em> ${esc(who)}`;
    els.from.innerHTML = tail;
    els.from.style.display = tail ? '' : 'none';

    state.last.push(q.t);
    if (state.last.length > 24) state.last.shift();

    state.index++;
    if (els.counter) {
      els.counter.innerHTML = `第 <b>${state.index}</b> 次 · 池中 <b>${state.pool.length.toLocaleString()}</b> 句`;
    }

    if (animate) {
      for (const el of [els.text, els.from]) {
        el.classList.remove('fade-in');
        void el.offsetWidth;
        el.classList.add('fade-in');
      }
    }
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  /* ── 数据加载 ─────────────────────────────────────── */
  const rowToQuote = (r, k) => ({ t: r[0], f: r[1] || '', w: r[2] || '', k: r[3] || k });

  async function loadIndex() {
    try {
      const res = await fetch('api/v1/index.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(res.status);
      const data = await res.json();
      state.stats = data.stats;
      state.cats = data.categories || [];
      renderChips();
      renderStats();
    } catch (e) {
      console.warn('索引加载失败', e);
      renderChips(true);
    }
  }

  async function loadPool(key) {
    if (key === 'all') {
      if (state.all) return state.all;
      setLoading(true);
      const res = await fetch('api/v1/all.json');
      if (!res.ok) throw new Error(res.status);
      const rows = await res.json();
      state.all = rows.map(r => rowToQuote(r, r[3]));
      setLoading(false);
      return state.all;
    }
    if (state.cache.has(key)) return state.cache.get(key);
    const res = await fetch(`api/v1/sentences/${key}.json`);
    if (!res.ok) throw new Error(res.status);
    const rows = await res.json();
    const pool = rows.map(r => rowToQuote(r, key));
    state.cache.set(key, pool);
    return pool;
  }

  function setLoading(on) {
    els.body.classList.toggle('loading', on);
    if (on) els.from.textContent = '载入中…';
  }

  async function switchCat(key) {
    state.cat = key;
    $$('.chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.key === key)));
    savePrefs({ cat: key });

    if (key === 'seed') {
      state.pool = SEED;
      render(pick());
      return;
    }

    setLoading(true);
    try {
      const pool = await loadPool(key);
      state.pool = pool;
      render(pick());
    } catch (e) {
      console.warn(e);
      state.pool = SEED;
      render(pick());
      toast('本地数据加载失败，已退回内置句子');
    } finally {
      setLoading(false);
    }
  }

  function renderChips(fallback = false) {
    const list = fallback || !state.cats.length
      ? [{ key: 'seed', name: '精选', count: SEED.length }]
      : [{ key: 'seed', name: '精选', count: SEED.length },
         { key: 'all', name: '全部', count: state.stats?.total },
         ...state.cats];

    els.chips.innerHTML = list.map(c => {
      const n = Number.isFinite(c.count) ? `<small>${c.count.toLocaleString()}</small>` : '';
      return `<button class="chip" data-key="${c.key}" aria-pressed="false">${c.name}${n}</button>`;
    }).join('');

    els.chips.onclick = e => {
      const b = e.target.closest('.chip');
      if (b) switchCat(b.dataset.key);
    };
  }

  function renderStats() {
    if (!state.stats || !els.stats) return;
    const s = state.stats;
    els.stats.innerHTML = `
      <div class="stat"><b>${s.total.toLocaleString()}</b><span>句子总数</span></div>
      <div class="stat"><b>${s.categories}</b><span>分类</span></div>
      <div class="stat"><b>${s.avg_len}</b><span>平均字数</span></div>
      <div class="stat"><b>${s.bundle_version}</b><span>数据版本</span></div>`;
  }

  /* ── 在线补充 ─────────────────────────────────────── */
  async function fetchOnline() {
    setLoading(true);
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 6000);
      const res = await fetch('https://v1.hitokoto.cn/?encode=json&charset=utf-8', { signal: ctrl.signal });
      clearTimeout(timer);
      if (!res.ok) throw new Error(res.status);
      const d = await res.json();
      state.pool = [{ t: d.hitokoto, f: d.from || '', w: d.from_who || '', k: 'online' }];
      render(state.pool[0]);
      state.pool = SEED;
      state.cat = 'seed';
      $$('.chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.key === 'seed')));
      toast('已取一句在线一言');
    } catch (e) {
      toast('在线接口不可达，继续用本地库');
    } finally {
      setLoading(false);
    }
  }

  /* ── 复制 ─────────────────────────────────────────── */
  async function copy() {
    const text = els.text.textContent.trim();
    const from = els.from.textContent.trim();
    const payload = from ? `${text}\n${from}` : text;
    try {
      await navigator.clipboard.writeText(payload);
      toast('已复制到剪贴板');
    } catch {
      const ta = document.createElement('textarea');
      ta.value = payload;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); toast('已复制到剪贴板'); }
      catch { toast('复制失败，请手动选择'); }
      ta.remove();
    }
  }

  /* ── 事件 ─────────────────────────────────────────── */
  function bind() {
    $('#nextBtn').onclick = () => render(pick());
    $('#copyBtn').onclick = copy;
    $('#onlineBtn').onclick = fetchOnline;
    els.body.onclick = () => render(pick());
    $('#themeBtn').onclick = () => {
      const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      applyTheme(t);
      savePrefs({ theme: t });
    };

    addEventListener('keydown', e => {
      if (e.target.matches('input, textarea')) return;
      const k = e.key.toLowerCase();
      if (k === ' ' || k === 'arrowright' || k === 'j') { e.preventDefault(); render(pick()); }
      else if (k === 'c') copy();
      else if (k === 'o') fetchOnline();
      else if (k === 't') $('#themeBtn').click();
    });
  }

  /* ── 启动 ─────────────────────────────────────────── */
  initTheme();
  bind();
  render(SEED[0], false);

  const savedCat = (prefs(true) || {}).cat || 'seed';
  loadIndex().then(() => {
    if (savedCat === 'seed') {
      // 首屏已渲染种子，无需再来一次
      $$('.chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.key === 'seed')));
    } else {
      switchCat(savedCat);
    }
  });
})();
