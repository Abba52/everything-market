// Tiny client-side router (History API)
let onRoute = () => {};
let scrollMode = 'top';

export function registerRoute(fn) {
  onRoute = fn;
}

export function navigate(url, { replace = false, keepScroll = false } = {}) {
  const target = new URL(url, location.origin);
  const dest = target.pathname + target.search + target.hash;
  if (replace) history.replaceState({}, '', dest);
  else history.pushState({}, '', dest);
  scrollMode = keepScroll ? 'keep' : 'top';
  onRoute();
}

export function takeScrollMode() {
  const m = scrollMode;
  scrollMode = 'top';
  return m;
}
