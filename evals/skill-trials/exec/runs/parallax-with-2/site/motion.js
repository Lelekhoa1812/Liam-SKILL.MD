// Motion switch only. It never takes the scroll: no wheel, touch or key handlers.
// It can reduce motion further than the system setting; it cannot turn motion on against it.
(function () {
  var root = document.documentElement;
  var btn = document.getElementById('motion-toggle');
  var key = 'harbour-motion';

  function render() {
    var reduced = root.getAttribute('data-motion') === 'reduced';
    btn.textContent = reduced ? 'Motion off' : 'Reduce motion';
    btn.setAttribute('aria-pressed', String(reduced));
  }

  var saved = null;
  try { saved = localStorage.getItem(key); } catch (e) {}
  if (saved === 'reduced') root.setAttribute('data-motion', 'reduced');

  btn.addEventListener('click', function () {
    var next = root.getAttribute('data-motion') === 'reduced' ? 'system' : 'reduced';
    if (next === 'system') root.removeAttribute('data-motion'); else root.setAttribute('data-motion', next);
    try { localStorage.setItem(key, next); } catch (e) {}
    render();
  });

  render();
})();
