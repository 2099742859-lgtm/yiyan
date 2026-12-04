/*!
 * yiyan.js · 一言静态 API 的客户端 SDK
 * 数据托管在 GitHub Pages，取句/筛选/随机都在本地完成，无需任何服务端。
 *
 *   <script src="https://2099742859-lgtm.github.io/yiyan/api/v1/yiyan.js"></script>
 *   Yiyan.hitokoto({ c: 'i', min_length: 8, max_length: 20 }).then(d => console.log(d.hitokoto))
 *
 * 浏览器与 Node 18+（有全局 fetch）均可使用。
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Yiyan = factory();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var G = typeof globalThis !== 'undefined'
    ? globalThis
    : (typeof window !== 'undefined' ? window : {});

  var state = {
    base: null,
    index: null,
    indexPromise: null,
    pools: new Map()
  };

  function detectBase() {
    if (state.base) return state.base;
    if (typeof document !== 'undefined' && document.currentScript && document.currentScript.src) {
      state.base = document.currentScript.src.replace(/[^/]*$/, '');
    } else {
      state.base = './';
    }
    return state.base;
  }

  function configure(opts) {
    if (opts && opts.base) state.base = opts.base.replace(/\/?$/, '/');
    return api;
  }

  function getJSON(path) {
    return fetch(detectBase() + path, { cache: 'force-cache' }).then(function (r) {
      if (!r.ok) throw new Error('yiyan: HTTP ' + r.status + ' for ' + path);
      return r.json();
    });
  }

  function ensureIndex() {
    if (state.index) return Promise.resolve(state.index);
    if (!state.indexPromise) {
      state.indexPromise = getJSON('index.json').then(function (d) {
        state.index = d;
        return d;
      });
    }
    return state.indexPromise;
  }

  function normalizeCats(c) {
    if (!c || String(c).toLowerCase() === 'all' || c === '*') return null; // null = 全部
    var keys = String(c).split(/[|,]/).map(function (s) { return s.trim().toLowerCase(); })
      .filter(function (s) { return /^[a-l]$/.test(s); });
    return keys.length ? keys : null;
  }

  function hash(str) {
    var h = 2166136261;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function toItem(row, cat) {
    return {
      id: hash(row[0]),
      hitokoto: row[0],
      type: row[3] || cat,
      from: row[1] || '',
      from_who: row[2] || null,
      length: row[0].length
    };
  }

  function loadPool(keys) {
    if (keys === null) {
      if (state.pools.has('__all')) return Promise.resolve(state.pools.get('__all'));
      return getJSON('all.json').then(function (rows) {
        var pool = rows.map(function (r) { return toItem(r, r[3]); });
        state.pools.set('__all', pool);
        return pool;
      });
    }
    return Promise.all(keys.map(function (k) {
      if (state.pools.has(k)) return Promise.resolve(state.pools.get(k));
      return getJSON('sentences/' + k + '.json').then(function (rows) {
        var pool = rows.map(function (r) { return toItem(r, k); });
        state.pools.set(k, pool);
        return pool;
      });
    })).then(function (lists) {
      return lists.length === 1 ? lists[0] : [].concat.apply([], lists);
    });
  }

  function pickN(pool, n, mn, mx) {
    var cands = pool.filter(function (it) { return it.length >= mn && it.length <= mx; });
    if (!cands.length) return [];
    if (n >= cands.length) return cands.slice();
    var out = [];
    var used = new Set();
    while (out.length < n) {
      var i = Math.floor(Math.random() * cands.length);
      if (used.has(i)) continue;
      used.add(i);
      out.push(cands[i]);
    }
    return out;
  }

  /**
   * 取一言。参数与线上接口一致：
   *   c            分类 a–l，多个用 | 或 , 分隔；省略 = 全部
   *   n            条数，默认 1；>1 返回数组
   *   min_length   最短字数
   *   max_length   最长字数，0/省略 = 不限
   *   encode       'json'(默认) | 'text' | 'js'
   *   callback     encode='js' 时的回调名
   */
  function hitokoto(opts) {
    opts = opts || {};
    var n = Math.max(1, Math.min(50, parseInt(opts.n, 10) || 1));
    var mn = Math.max(0, parseInt(opts.min_length, 10) || 0);
    var mx = parseInt(opts.max_length, 10) || 0;
    var encode = opts.encode || 'json';

    return loadPool(normalizeCats(opts.c)).then(function (pool) {
      if (!mx || mx < mn) mx = Infinity;
      var items = pickN(pool, n, mn, mx);
      if (!items.length) {
        throw new Error('yiyan: 没有长度在 ' + mn + '–' + mx + ' 之间的句子');
      }
      var payload = n === 1 ? items[0] : items;

      if (encode === 'text') {
        var it = items[0];
        var s = it.hitokoto + (it.from ? ' ——《' + it.from + '》' : '');
        return n === 1 ? s : items.map(function (x) { return x.hitokoto; });
      }
      if (encode === 'js') {
        var cb = String(opts.callback || 'hitokoto').replace(/[^\w$.]/g, '') || 'hitokoto';
        if (typeof G[cb] === 'function') {
          G[cb](payload);
          return payload;
        }
        return cb + '(' + JSON.stringify(payload) + ')';
      }
      return payload;
    });
  }

  function categories() {
    return ensureIndex().then(function (d) {
      return { total: d.total, categories: d.categories };
    });
  }

  function stats() {
    return ensureIndex().then(function (d) {
      var s = {};
      for (var k in d.stats) s[k] = d.stats[k];
      s.avg_length = d.stats.avg_length != null ? d.stats.avg_length : d.stats.avg_len;
      s.data_version = d.data_version;
      return s;
    });
  }

  var api = {
    configure: configure,
    hitokoto: hitokoto,
    categories: categories,
    stats: stats
  };
  return api;
});
