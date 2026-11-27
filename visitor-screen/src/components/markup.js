export function escapeHtml(text) {
  const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  return String(text).replace(/[&<>"']/gu, character => entities[character]);
}

const iconEffects = {
  mobile: ['M8.2 5.7h7.6', 'M19.55 6.15q2.4 2 .2 4.05', 'M21 4.6q4.1 3.65 .45 7'],
  router: ['M9.8 11a3.2 3.2 0 0 1 4.4 0', 'M7.6 8.8a6.75 6.75 0 0 1 8.8 0', 'M5.7 6a9.8 9.8 0 0 1 12.6 0'],
  speed: ['M3.02 15.05a9.3 9.3 0 0 1 17.96 0'],
  landline: ['M10 8.7h8.9', 'M10 11.85h.9', 'M14.1 11.85h.9', 'M18.05 11.85h.9', 'M10 15h.9', 'M14.1 15h.9', 'M18.05 15h.9'],
  screen: ['M3.5 4.5h17a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5h-17', 'm10.1 8.1 4.6 2.65-4.6 2.65Z'],
  phone: ['M14.8 4.3a6.2 6.2 0 0 1 5 5.05', 'M14.8 7.2a3.1 3.1 0 0 1 2.05 2.05'],
  'play-screen': ['m10 8.1 5 3.15-5 3.15z'],
  'fiber-terminal': ['m10.3 12.1 4.4-7.25', 'm12.05 13.32 8-8.1', 'm13.75 14.82 7.43-3.65'],
  'connected-home': ['M11.99 18.25h.02', 'M10.3 15.9a2.55 2.55 0 0 1 3.4 0', 'M8.5 13.9a5.2 5.2 0 0 1 7 0'],
  globe: ['M3.5 12h17', 'M12 3.5a4 8.5 0 1 1 0 17', 'M12 3.5a6 8.5 0 1 0 0 17'],
  archive: ['m2.3 7 9.7-4 9.7 4', 'M4.6 10.9v6.6', 'M9.5 10.9v6.6', 'M14.5 10.9v6.6', 'M19.4 10.9v6.6']
};

const people = `
  <g class="person-piece"><circle cx="5.7" cy="9.65" r="2.2"/><path d="M1.8 19.4v-2.2a3.9 3.9 0 0 1 4-3.9h.55"/></g>
  <g class="person-piece"><circle cx="12" cy="7.5" r="2.95"/><path d="M7.3 19.4v-2.9a4 4 0 0 1 4-4h1.4a4 4 0 0 1 4 4v2.9"/></g>
  <g class="person-piece"><circle cx="18.3" cy="9.65" r="2.2"/><path d="M17.65 13.3h.55a3.9 3.9 0 0 1 4 3.9v2.2"/></g>`;

export function icon(name, className = 'icon', size = 24) {
  const symbol = name === 'people' ? people : `<use href="#icon-${name}" width="24" height="24"></use>`;
  const accents = (iconEffects[name] ?? []).map(path => `<path class="icon-effect" d="${path}"/>`).join('');
  const detail = {
    speed: '<path class="speed-needle" d="M12 16l4.25-4.8"/>',
    screen: '<path class="tv-play" d="m10.1 8.1 4.6 2.65-4.6 2.65Z"/>',
    'fiber-terminal': '<circle class="icon-packet" r="1"/><circle class="icon-packet" r="1"/><circle class="icon-packet" r="1"/>'
  }[name] ?? '';
  return `<svg class="${className}" data-glyph="${name}" aria-hidden="true" focusable="false" width="${size}" height="${size}" viewBox="0 0 24 24">${symbol}${accents}${detail}</svg>`;
}

export function heading(id, title) {
  return `<h2 class="chapter-title" id="${id}">${title}</h2>`;
}

export function figure(value) {
  const number = escapeHtml(value);
  return `<span class="metric-number" data-count-to="${number}"><span class="metric-measure">${number}</span><span class="metric-display" aria-hidden="true">${number}</span></span>`;
}

export function value(kpi, { approximate = false, unit = kpi.unit } = {}) {
  const prefix = approximate
    ? '<span class="visually-hidden">Yaklaşık </span><span class="metric-prefix" aria-hidden="true">≈</span>'
    : '';
  return `<span class="metric-value">${prefix}${figure(kpi.displayValue)}${unit ? `<span class="metric-unit">${escapeHtml(unit)}</span>` : ''}</span>`;
}
