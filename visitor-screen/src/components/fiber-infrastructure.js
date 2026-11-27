import { escapeHtml, heading, icon, value } from './markup.js';

export function fiberInfrastructure(kpis) {
  const length = kpis['fiber-length'];
  const homes = kpis['fiber-homes'];
  const international = kpis['fiber-international'];
  return `<section class="chapter fiber" aria-labelledby="fiber-title">
    <div class="fiber-copy">
      ${heading('fiber-title', 'Fiber altyapı')}
      <div class="fiber-scale">
        <div class="fiber-stat" data-kpi="${length.id}">
          ${icon('fiber-terminal')}
          <div class="fiber-stat-copy">
            ${value(length)}
            <p>Fiber altyapısı</p>
          </div>
        </div>
        <div class="fiber-stat" data-kpi="${homes.id}">
          ${icon('connected-home')}
          <div class="fiber-stat-copy">
            ${value(homes)}
            <p>${escapeHtml(homes.title)}</p>
          </div>
        </div>
        <div class="fiber-stat" data-kpi="${international.id}">
          ${icon('globe')}
          <div class="fiber-stat-copy">
            ${value(international, { approximate: true })}
            <p>${escapeHtml(international.title)}</p>
            <p class="fiber-regions">${escapeHtml(international.details.regions)}</p>
          </div>
        </div>
      </div>
    </div>
  </section>`;
}
