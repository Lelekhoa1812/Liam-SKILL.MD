(function () {
  var root = document.documentElement;
  var button = document.getElementById('motion-toggle');
  var KEY = 'harbour-motion';
  var query = window.matchMedia('(prefers-reduced-motion: reduce)');

  function apply(on) {
    root.setAttribute('data-motion', on ? 'on' : 'off');
    button.setAttribute('aria-pressed', on ? 'true' : 'false');
    button.textContent = on ? 'Motion on' : 'Motion off';
  }

  // Start from the saved choice, otherwise follow the system setting.
  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) { /* storage blocked: use the system setting */ }
  apply(saved !== null ? saved === 'on' : !query.matches);

  button.addEventListener('click', function () {
    var on = root.getAttribute('data-motion') !== 'on';
    apply(on);
    try { localStorage.setItem(KEY, on ? 'on' : 'off'); } catch (e) { /* ignore */ }
  });
})();
