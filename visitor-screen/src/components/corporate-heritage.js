import { escapeHtml, heading, icon, figure, value } from './markup.js';

export function corporateHeritage(kpis) {
  return `<section class="chapter corporate" aria-labelledby="corporate-title">
    <div class="archive-color" aria-hidden="true"></div>
    <svg class="archive-facets" viewBox="0 0 900 330" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <linearGradient id="facet-gold" x1="0" x2="1" y1="0" y2=".8" gradientUnits="objectBoundingBox">
          <stop stop-color="#FFF0BF"/><stop offset=".52" stop-color="#E6BB53"/><stop offset="1" stop-color="#805419"/>
        </linearGradient>
        <linearGradient id="facet-turquoise" x1="0" x2="1" y1="1" y2="0" gradientUnits="objectBoundingBox">
          <stop stop-color="#007D9C"/><stop offset="1" stop-color="#48E4DE"/>
        </linearGradient>
      </defs>
      <path fill="url(#facet-gold)" d="M15 114 53 65 53 147 25 163Z M0 330 54 254 91 330Z"/>
      <path fill="url(#facet-turquoise)" d="M0 221 54 254 0 295Z"/>
      <path fill="#155098" d="M0 295 54 254 0 330Z"/>
      <g class="archive-edge-blue">
        <path fill="#155098" d="M828 102 935 141 852 176Z"/>
        <path fill="url(#facet-turquoise)" d="M828 102 940 32 940 161Z M852 176 940 249 852 266Z"/>
      </g>
      <path class="archive-edge-gold" fill="url(#facet-gold)" d="M858 169 941 119 941 250Z M861-10 940-14 940 48 828 102Z"/>
    </svg>
    ${heading('corporate-title', 'Kurumsal')}
    <div class="corporate-facts">
      <div class="heritage corporate-fact" data-kpi="heritage">
        ${icon('archive')}
        <div class="heritage-copy">
          ${value(kpis.heritage, { unit: null })}
          <p>yılı aşan<br>kurumsal miras</p>
        </div>
      </div>
      <div class="workforce corporate-fact" data-kpi="workforce">
        ${icon('people')}
        <div class="workforce-copy">
          <p class="workforce-line"><span>${figure(kpis.workforce.details.cities)} ilde</span>
            ${value(kpis.workforce)}</p>
          <p class="workforce-context">${escapeHtml(kpis.workforce.title)}</p>
        </div>
      </div>
    </div>
  </section>`;
}
