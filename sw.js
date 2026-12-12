/* 家庭健康与安全守护站 - Service Worker（离线可用） */
// CacheStorage 由同源应用共享；不同安装路径也要隔离。
var CACHE_PREFIX = "hfs:" + self.registration.scope + ":";
var CACHE = CACHE_PREFIX + "v4";
var ASSETS = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./css/style.css",
  "./js/common.js",
  "./js/storage.js",
  "./js/app-home.js",
  "./js/links.js",
  "./js/search.js",
  "./js/data-firstaid.js",
  "./js/data-medicine.js",
  "./js/data-psych.js",
  "./js/app-jijiu.js",
  "./js/app-aidsearch.js",
  "./js/app-yixiang.js",
  "./js/app-xinli.js",
  "./js/app-qingxu.js",
  "./js/app-yjqd.js",
  "./pages/jijiu.html",
  "./pages/xinli.html",
  "./pages/yixiang.html",
  "./pages/yjqd.html",
  "./pages/qingxu-jijiu.html"
];

var SHELL = ASSETS.map(function (path) { return new URL(path, self.registration.scope).href; });

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(ASSETS); }).then(function () { return self.skipWaiting(); }));
});

function retireCache(key) {
  if (key.indexOf(CACHE_PREFIX) === 0 && key !== CACHE) return caches.delete(key);
  // 旧版缓存不含安装路径。仅在全部条目都属于本站时删除。
  if (!/^hfs-v[123]-cache$/.test(key)) return;
  return caches.open(key).then(function (cache) {
    return cache.keys().then(function (requests) {
      if (requests.every(function (r) { return r.url.indexOf(self.registration.scope) === 0; })) {
        return caches.delete(key);
      }
    });
  });
}

self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.map(retireCache));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener("fetch", function (e) {
  if (e.request.method !== "GET") return;
  var url = new URL(e.request.url);
  // 搜索参数由页面读取。离线时使用同一路径的静态页面，不缓存搜索词。
  url.search = "";
  if (SHELL.indexOf(url.href) === -1) return;

  var network = fetch(e.request);
  if (e.request.url === url.href) {
    e.waitUntil(network.then(function (res) {
      if (res.status !== 200 || res.redirected) return;
      var copy = res.clone();
      return caches.open(CACHE).then(function (cache) { return cache.put(e.request, copy); });
    }).catch(function () {}));
  }
  e.respondWith(network.catch(function (error) {
    return caches.open(CACHE).then(function (cache) {
      return cache.match(url.href).then(function (hit) {
        if (!hit) throw error;
        return hit;
      });
    });
  }));
});
