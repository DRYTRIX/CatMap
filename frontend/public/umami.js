// Umami: self-hosted, cookieless visit counting (no personal data, so no
// consent banner). Set up at container start through env-config.js
// (UMAMI_WEBSITE_ID, UMAMI_SCRIPT_URL, UMAMI_DOMAINS); without an id it does
// nothing, as in development and the native apps. Events sent before the
// script has loaded wait in window.__umamiQueue (see src/analytics.js).
(function () {
  var env = window.__CATMAP_ENV__ || {};
  var id = String(env.umamiWebsiteId || "").trim();
  var src = String(env.umamiScriptUrl || "").trim();
  if (!id || !src || document.querySelector("script[data-website-id]")) return;
  window.__umamiQueue = window.__umamiQueue || [];
  var s = document.createElement("script");
  s.defer = true;
  s.src = src;
  s.setAttribute("data-website-id", id);
  s.setAttribute("data-do-not-track", "true");
  if (env.umamiDomains) s.setAttribute("data-domains", String(env.umamiDomains));
  s.onload = function () {
    var queue = window.__umamiQueue || [];
    window.__umamiQueue = null;
    if (!window.umami || typeof window.umami.track !== "function") return;
    for (var i = 0; i < queue.length; i++) {
      try {
        window.umami.track(queue[i][0], queue[i][1]);
      } catch (e) {
        /* ignore */
      }
    }
  };
  document.head.appendChild(s);
})();
