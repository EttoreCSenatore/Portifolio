(function () {
  var root = document.documentElement;
  document.getElementById('year').textContent = new Date().getFullYear();

  document.getElementById('theme').addEventListener('click', function () {
    var dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    var next = dark ? 'light' : 'dark';
    window.setTheme(next);
    try { localStorage.setItem('theme', next); } catch (e) { /* storage is blocked: the choice lasts for this page */ }
  });

  // Mark the menu item of the section on screen. The last one counts as soon as the page can't scroll further.
  var sections = Array.prototype.slice.call(document.querySelectorAll('main > section[id]'));
  if (sections.length) {
    var items = Array.prototype.slice.call(document.querySelectorAll('#menu a'));
    var mark = function () {
      var end = window.scrollY + window.innerHeight >= root.scrollHeight - 4;
      var here = sections.filter(function (s, i) {
        return s.getBoundingClientRect().top <= window.innerHeight * 0.4 || (end && i === sections.length - 1);
      }).pop();
      items.forEach(function (a) {
        if (here && a.hash === '#' + here.id) a.setAttribute('aria-current', 'true');
        else a.removeAttribute('aria-current');
      });
    };
    window.addEventListener('scroll', mark, { passive: true });
    window.addEventListener('resize', mark);
    mark();
  }

  // Draw the map when it comes into view
  var map = document.getElementById('map');
  if (map && 'IntersectionObserver' in window && matchMedia('(prefers-reduced-motion: no-preference)').matches) {
    map.classList.add('wait');
    new IntersectionObserver(function (entries, seen) {
      if (!entries[0].isIntersecting) return;
      map.classList.replace('wait', 'draw');
      seen.disconnect();
    }, { threshold: 0.2 }).observe(map);
  }

  // Lines as filters. Without this script the legend stays a plain key to the map and every project is listed.
  var legend = document.getElementById('legend');
  if (!legend) return;
  var cards = Array.prototype.slice.call(document.querySelectorAll('.card'));
  var list = document.getElementById('cards');
  var drawn = document.querySelectorAll('#map [data-line], #map [data-lines]');
  var shown = document.getElementById('shown');
  var buttons = Object.create(null); // no inherited names, so ?line=constructor is not a line

  function on(el, line) { return (el.dataset.lines || el.dataset.line).split(' ').indexOf(line) >= 0; }

  function show(line) {
    var count = 0;
    cards.forEach(function (card) {
      card.hidden = !!line && !on(card, line);
      if (!card.hidden) count += 1;
    });
    drawn.forEach(function (el) { el.classList.toggle('off', !!line && !on(el, line)); });
    list.classList.toggle('filtered', !!line);
    Object.keys(buttons).forEach(function (key) { buttons[key].setAttribute('aria-pressed', String(key === line)); });
    all.parentNode.hidden = !line;
    shown.textContent = 'Showing ' + count + ' of ' + cards.length + ' projects';
    var url = new URL(location.href);
    if (line) url.searchParams.set('line', line); else url.searchParams.delete('line');
    history.replaceState(null, '', url);
  }

  legend.querySelectorAll('[data-line]').forEach(function (item) {
    var line = item.dataset.line;
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'pick';
    button.setAttribute('aria-pressed', 'false');
    button.append.apply(button, item.firstElementChild.childNodes);
    button.addEventListener('click', function () { show(button.getAttribute('aria-pressed') === 'true' ? null : line); });
    item.replaceChildren(button);
    buttons[line] = button;
  });
  var all = document.createElement('button');
  all.type = 'button';
  all.className = 'pick all';
  all.textContent = 'Show all ' + cards.length;
  all.addEventListener('click', function () { show(null); buttons[Object.keys(buttons)[0]].focus(); });
  legend.appendChild(document.createElement('li')).appendChild(all);
  all.parentNode.hidden = true;

  var asked = new URLSearchParams(location.search).get('line');
  if (asked in buttons) show(asked);
})();
