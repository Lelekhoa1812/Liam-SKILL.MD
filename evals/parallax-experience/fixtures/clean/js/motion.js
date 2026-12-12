// Native CSS timelines do the work. This script only records the user's motion choice.
const query = window.matchMedia('(prefers-reduced-motion: reduce)');
function apply() {
  document.documentElement.dataset.motion = query.matches ? 'reduced' : 'full';
}
query.addEventListener('change', apply);
apply();
