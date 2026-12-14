// Runs synchronously in <head> so the saved theme is applied before first paint (no flash).
(function () {
  try { var t = localStorage.getItem('rl_theme'); if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t); } catch (e) { /* ignore */ }
})();
