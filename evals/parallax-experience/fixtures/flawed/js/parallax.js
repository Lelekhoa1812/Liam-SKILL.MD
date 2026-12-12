window.addEventListener('wheel', function (event) {
  event.preventDefault();
  window.scrollTo(0, window.scrollY + event.deltaY * 0.3);
}, { passive: false });

function onScroll() {
  const layers = document.querySelectorAll('.layer');
  layers.forEach(function (layer, index) {
    const rect = layer.getBoundingClientRect();
    layer.style.top = (rect.top * (index + 1) * 0.1) + 'px';
  });
}
window.addEventListener('scroll', onScroll);
