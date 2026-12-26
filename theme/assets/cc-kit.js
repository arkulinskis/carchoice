/* cc-kit.js: browser helpers for the buying pages (Python reaches them through window.CC).

   CC.offline.save()             keeps a copy of the app in this browser, so an opened checklist works at the kerb without signal
   CC.photos.add/list/remove     photos of an inspection: kept in this browser only (IndexedDB), never sent anywhere
   CC.pickPhoto(done)            opens the camera or the photo list; done(dataUrl)
   CC.copy(text)                 true when it reached the clipboard
   CC.byId(json, ids)            the full spec sets of some cars, out of the catalogue text, as JSON */
(function () {
  'use strict';
  var CC = window.CC = window.CC || {};

  // Anvil's own service worker answers from the Cache Storage box "v0" when the network doesn't. On a first visit it isn't in
  // charge yet, so this copies the page, Anvil's runtime and our own files into that box. Nothing about the visitor goes in.
  try { performance.setResourceTimingBufferSize(900); } catch (e) { /* old browser */ }
  var KEEP = /^\/_\/(static|theme|client|runtime|asset|service-worker|manifest|icon|app)|\.(js|css|woff2?|png|svg|webp|json|wasm|zip)$/i, NEVER = /\/_\/(ws|api\/(?!manifest)|rpc|logout|login|session|lm|media|beacon|log)|yt-cover|og-image|nd-three/i;
  function build() { return [].map.call(document.querySelectorAll('script[src*="_/theme/"], link[href*="_/theme/app.css"]'), function (e) { return (e.src || e.href).split('v=')[1] || ''; }).join('.'); }
  function kept() { try { return JSON.parse(localStorage.getItem('cc.offline') || 'null'); } catch (e) { return null; } }
  CC.offline = {
    able: function () { return !!(window.caches && navigator.serviceWorker && window.isSecureContext); },
    ready: function () { var s = kept(); return !!(s && s.build === build()); },
    save: function (done) {
      function end(ok) { if (done) done(ok); return ok; }
      if (!CC.offline.able()) return void end(false);
      if (CC.offline.ready()) return void end(true);
      var base = document.baseURI, urls = {}, pages = {};
      function add(u) { try { var x = new URL(u, base); if (x.origin === location.origin && !NEVER.test(x.pathname) && KEEP.test(x.pathname)) { x.hash = ''; urls[x.href] = 1; } } catch (e) { /* not an address */ } }
      performance.getEntriesByType('resource').forEach(function (r) { add(r.name); });
      document.querySelectorAll('script[src], link[href], img[src]').forEach(function (e) { add(e.src || e.href); });
      add('_/theme/icon.svg');
      pages[location.origin + '/'] = 1; pages[location.origin + location.pathname + location.search] = 1;
      caches.open('v0').then(function (box) {
        var list = Object.keys(urls), missed = 0, i = 0;
        function one() {
          var u = list[i++]; if (!u) return Promise.resolve();
          return box.match(u).then(function (have) { return have ? null : fetch(u, { credentials: 'same-origin' }).then(function (r) { if (r.ok) return box.put(u, r); missed++; }, function () { missed++; }); }).then(one);
        }
        return Promise.all([one(), one(), one()].concat(Object.keys(pages).map(function (u) {   // the page itself, asked for without cookies: nobody's session is kept
          return fetch(u, { credentials: 'omit', headers: { Accept: 'text/html' } }).then(function (r) { if (r.ok) return box.put(u, r); missed++; }, function () { missed++; });
        }))).then(function () { return box.keys(); }).then(function (keys) {   // older copies of our own files go
          return Promise.all(keys.map(function (k) { var x = new URL(k.url); return x.pathname.indexOf('/_/theme/') >= 0 && x.search && !urls[k.url] && list.some(function (u) { return new URL(u).pathname === x.pathname; }) ? box.delete(k) : null; }));
        }).then(function () { if (!missed) localStorage.setItem('cc.offline', JSON.stringify({ build: build(), at: Date.now() })); end(!missed); });
      }).catch(function (e) { console.log('offline copy: ' + e); end(false); });
    }
  };

  function db(mode, work, done) {   // work(store) may return a request; done(its result, or null when storage is blocked)
    var open;
    try { open = indexedDB.open('carchoice', 1); } catch (e) { done(null); return; }
    open.onupgradeneeded = function () { open.result.createObjectStore('photos', { keyPath: 'id', autoIncrement: true }).createIndex('key', 'key'); };
    open.onerror = function () { done(null); };
    open.onsuccess = function () {
      var d = open.result, tx = d.transaction('photos', mode), rq = work(tx.objectStore('photos'));
      tx.oncomplete = function () { d.close(); done(rq ? rq.result : true); };
      tx.onerror = tx.onabort = function () { d.close(); done(null); };
    };
  }
  CC.photos = {
    add: function (key, point, data, done) { db('readwrite', function (s) { return s.add({ key: key, point: point, data: data, at: Date.now() }); }, function (id) { done(id === null ? 0 : id); }); },
    list: function (key, done) { db('readonly', function (s) { return s.index('key').getAll(key); }, function (rows) { done(JSON.stringify(rows || [])); }); },
    remove: function (id, done) { db('readwrite', function (s) { s.delete(id); }, function () { done(true); }); },
    clear: function (key, done) { db('readwrite', function (s) { s.index('key').openCursor(key).onsuccess = function (e) { var c = e.target.result; if (c) { c.delete(); c.continue(); } }; }, function () { done(true); }); }
  };
  CC.pickPhoto = function (done) {   // made smaller (1280 px) before it is kept, so a whole inspection fits on a phone
    var i = document.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.style.display = 'none'; document.body.appendChild(i);
    i.addEventListener('cancel', function () { i.remove(); });
    i.addEventListener('change', function () {
      var f = i.files && i.files[0]; i.remove(); if (!f) return;
      var u = URL.createObjectURL(f), im = new Image();
      im.onload = function () {
        var k = Math.min(1, 1280 / Math.max(im.naturalWidth, im.naturalHeight)), c = document.createElement('canvas');
        c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
        URL.revokeObjectURL(u); done(c.toDataURL('image/jpeg', .8));
      };
      im.onerror = function () { URL.revokeObjectURL(u); done(''); };
      im.src = u;
    });
    i.click();
  };
  CC.copy = function (text) {
    var t = document.createElement('textarea'), was = document.activeElement, ok = false;
    if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(text).catch(function () {}); return true; }
    t.value = text; t.style.cssText = 'position:fixed;top:0;opacity:0'; document.body.appendChild(t); t.select();
    try { ok = document.execCommand('copy'); } catch (e) { /* the page then shows the text to copy by hand */ }
    t.remove(); if (was && was.focus) was.focus();
    return ok;
  };
  CC.byId = function (json, ids) {
    var want = JSON.parse(ids), all = JSON.parse(json).cars;
    return JSON.stringify(want.map(function (i) { return all.filter(function (c) { return c.id === i; })[0]; }).filter(Boolean));
  };
})();
