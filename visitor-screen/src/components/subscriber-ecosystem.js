import { escapeHtml, heading, icon, value } from './markup.js';

const services = [
  ['mobile', 'mobile'],
  ['broadband', 'router'],
  ['fast-internet', 'speed'],
  ['fixed-access', 'landline'],
  ['tv', 'screen']
];

export function subscriberEcosystem(kpis) {
  return `<section class="chapter subscriber" aria-labelledby="subscriber-title">
    <div class="subscriber-feature">
      ${heading('subscriber-title', 'Abonelik')}
      <div class="subscriber-hero" data-kpi="total">
        ${icon('people', 'icon subscriber-emblem')}
        <div class="subscriber-scale">
          ${value(kpis.total)}
          <p class="subscriber-caption">Toplam abone</p>
        </div>
      </div>
    </div>
    <ul class="service-list" role="list">
      ${services.map(([id, glyph]) => `<li class="service" data-kpi="${id}">
        ${icon(glyph)}
        <div class="service-copy">
          ${value(kpis[id])}
          <p class="service-name">${escapeHtml(kpis[id].title)}</p>
        </div>
      </li>`).join('\n')}
    </ul>
  </section>`;
}
