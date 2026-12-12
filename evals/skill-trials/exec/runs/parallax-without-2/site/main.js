(function () {
  "use strict";

  // Parallax: hills and boat move at different speeds from the sky.
  // The sky layer is fixed in CSS and is never transformed here.
  var layers = Array.prototype.slice.call(document.querySelectorAll("[data-depth]"));
  var ticking = false;

  function render() {
    ticking = false;
    var y = window.scrollY || window.pageYOffset || 0;
    layers.forEach(function (el) {
      var depth = parseFloat(el.getAttribute("data-depth")) || 0;
      if (el.classList.contains("layer-boat")) {
        // The boat slides sideways across the sky as the page scrolls.
        el.style.transform = "translate3d(" + (-y * depth) + "px, 0, 0)";
      } else {
        // The hills drift upwards more slowly than the page.
        el.style.transform = "translate3d(0, " + (-y * depth) + "px, 0)";
      }
    });
  }

  function requestRender() {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(render);
    }
  }

  window.addEventListener("scroll", requestRender, { passive: true });
  window.addEventListener("resize", requestRender);
  render();

  // Hook for a smooth-scroll library added later. No library is loaded yet,
  // so the browser's native wheel and touch scrolling is used.
  // A library can set window.DawnScroll.attach(scrollEl) to take over wheel input.
  window.DawnScroll = window.DawnScroll || {
    attach: null,
    enabled: false
  };
})();
