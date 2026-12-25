// Theme toggle — persists to localStorage.
// Uses its own key: Django admin (same site) stores "light"/"dark"/"auto" under
// "theme", and "auto" used to leave this site with no colors at all.
const THEME_KEY = 'hlu-theme';
function savedTheme() {
  let t = null;
  try { t = localStorage.getItem(THEME_KEY) || localStorage.getItem('theme'); } catch (e) {}
  return (t === 'light' || t === 'dark') ? t : 'dark';
}
(function () {
  const html = document.documentElement;
  const toggle = document.getElementById('themeToggle');
  const stored = savedTheme();

  html.setAttribute('data-theme', stored);
  if (toggle) toggle.checked = (stored === 'dark');

  if (toggle) {
    toggle.addEventListener('change', () => {
      const next = toggle.checked ? 'dark' : 'light';
      html.setAttribute('data-theme', next);
      try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
    });
  }
})();

// Mobile nav — hamburger opens/closes the dropdown of links
(function () {
  const btn = document.getElementById('navToggle');
  const links = document.getElementById('navLinks');
  if (!btn || !links) return;

  const close = () => {
    links.classList.remove('open');
    btn.setAttribute('aria-expanded', 'false');
  };

  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    const open = links.classList.toggle('open');
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });

  // Tapping a link, clicking outside, or pressing Escape closes the menu.
  links.querySelectorAll('a').forEach((a) => a.addEventListener('click', close));
  document.addEventListener('click', (e) => {
    if (!links.contains(e.target) && !btn.contains(e.target)) close();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') close();
  });
})();