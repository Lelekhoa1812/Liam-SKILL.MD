(function () {
  'use strict';

  var root = document.documentElement;
  var slides = Array.prototype.slice.call(document.querySelectorAll('[data-slide]'));
  var animating = false;
  var lockUntil = 0;
  var ticking = false;

  // Scroll progress drives the parallax. Sky stays fixed; hills and boat move at their own speeds.
  function updateProgress() {
    ticking = false;
    var max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    var p = Math.min(1, Math.max(0, window.scrollY / max));
    root.style.setProperty('--p', p.toFixed(4));
  }

  function requestUpdate() {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(updateProgress);
    }
  }

  // Hook for a smooth-scroll library. If one sets window.harbourSmoothScroll = { to(y, done) },
  // it is used instead of the built-in tween below.
  function tweenTo(targetY, done) {
    var lib = window.harbourSmoothScroll;
    if (lib && typeof lib.to === 'function') {
      lib.to(targetY, done);
      return;
    }
    var start = window.scrollY;
    var dist = targetY - start;
    var dur = Math.min(1100, 500 + Math.abs(dist) * 0.6);
    var t0 = null;
    animating = true;
    function step(now) {
      if (t0 === null) t0 = now;
      var t = Math.min(1, (now - t0) / dur);
      var eased = 1 - Math.pow(1 - t, 4);
      window.scrollTo(0, start + dist * eased);
      if (t < 1) {
        window.requestAnimationFrame(step);
      } else {
        animating = false;
        if (done) done();
      }
    }
    window.requestAnimationFrame(step);
  }

  function nearestSlide() {
    var y = window.scrollY;
    var best = 0;
    var bestDist = Infinity;
    slides.forEach(function (s, i) {
      var d = Math.abs(s.offsetTop - y);
      if (d < bestDist) { bestDist = d; best = i; }
    });
    return best;
  }

  function goTo(index) {
    var target = Math.min(slides.length - 1, Math.max(0, index));
    tweenTo(slides[target].offsetTop, function () {
      lockUntil = performance.now() + 600;
    });
  }

  // Mouse wheel moves one slide per gesture. Trackpad inertia is ignored during the lock.
  window.addEventListener('wheel', function (e) {
    if (e.ctrlKey) return; // pinch zoom
    e.preventDefault();
    if (animating || performance.now() < lockUntil) return;
    if (Math.abs(e.deltaY) < 2) return;
    goTo(nearestSlide() + (e.deltaY > 0 ? 1 : -1));
  }, { passive: false });

  // In-page navigation uses the same tween.
  document.querySelectorAll('a[href^="#"]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var el = document.getElementById(a.getAttribute('href').slice(1));
      if (!el) return;
      e.preventDefault();
      tweenTo(el.offsetTop, function () {
        lockUntil = performance.now() + 300;
      });
    });
  });

  window.addEventListener('scroll', requestUpdate, { passive: true });
  window.addEventListener('resize', requestUpdate);
  updateProgress();
})();
