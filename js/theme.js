// Runs before the first paint, so a saved theme never flashes. An external file because the CSP forbids inline scripts.
(function () {
  var root = document.documentElement;
  root.classList.add('js'); // the theme button only shows when it can work
  var colours = { light: '#ffffff', dark: '#0f1419' };
  window.setTheme = function (theme) {
    root.dataset.theme = theme;
    document.querySelectorAll('meta[name="theme-color"]').forEach(function (meta) { meta.content = colours[theme]; });
  };
  try {
    var saved = localStorage.getItem('theme');
    if (saved === 'light' || saved === 'dark') window.setTheme(saved);
  } catch (e) { /* storage is blocked: follow the system */ }
})();
