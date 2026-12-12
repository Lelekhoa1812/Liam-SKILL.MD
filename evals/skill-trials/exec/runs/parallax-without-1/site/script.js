(function () {
  'use strict';

  var hills = document.querySelector('.layer-hills');
  var boat = document.querySelector('.layer-boat');
  var ticking = false;

  // Depth: sky is fixed (no movement). Hills move slowly, the boat (nearest) moves fastest.
  var HILLS_SPEED = 10; // vw of travel across the whole page
  var BOAT_SPEED = 34;  // vw of travel across the whole page

  function progress() {
    var max = document.documentElement.scrollHeight - window.innerHeight;
    var y = window.scrollY || window.pageYOffset || 0;
    return max > 0 ? Math.min(Math.max(y / max, 0), 1) : 0;
  }

  function render() {
    ticking = false;
    var p = progress();
    if (hills) hills.style.transform = 'translate3d(' + (-p * HILLS_SPEED) + 'vw, 0, 0)';
    if (boat) boat.style.transform = 'translate3d(' + (-p * BOAT_SPEED) + 'vw, 0, 0)';
  }

  function requestRender() {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(render);
    }
  }

  // Smooth scrolling: wire for a smooth-scroll library (for example Lenis) if one is loaded.
  // Without it, the browser's native scrolling and scroll-snap are used.
  if (window.Lenis) {
    var lenis = new window.Lenis({ duration: 1.2, smoothWheel: true });
    lenis.on('scroll', requestRender);
    var raf = function (time) {
      lenis.raf(time);
      window.requestAnimationFrame(raf);
    };
    window.requestAnimationFrame(raf);
  } else {
    window.addEventListener('scroll', requestRender, { passive: true });
  }

  window.addEventListener('resize', requestRender);
  requestRender();
})();
