import { escapeHtml, heading, icon } from './markup.js';

const ports = [['phone', 41], ['mobile', 102], ['play-screen', 163], ['router', 224]];
const portX = 381;

function technologyFlow() {
  return `<svg class="technology-flow" viewBox="0 0 440 268" focusable="false">
    <defs>
      <linearGradient id="display-fade">
        <stop stop-color="#fff" stop-opacity="0"/><stop offset=".07" stop-color="#fff"/>
        <stop offset=".48" stop-color="#fff"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/>
      </linearGradient>
      <linearGradient id="display-floor" x2="0" y2="1">
        <stop offset=".83" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
      </linearGradient>
      <mask id="display-edge" mask-type="alpha"><rect width="440" height="268" fill="url(#display-fade)"/></mask>
      <mask id="display-base" mask-type="alpha"><rect width="440" height="268" fill="url(#display-floor)"/></mask>
      <linearGradient id="port-link">
        <stop stop-color="#25cbe5"/><stop offset="1" stop-color="#1379c7"/>
      </linearGradient>
      <clipPath id="monitor-screen"><path d="M20 26 208 51V171L20 181Z"/></clipPath>
      <linearGradient id="monitor-glass" x2="1" y2=".7">
        <stop stop-color="#071c58"/><stop offset=".72" stop-color="#0a4193"/><stop offset="1" stop-color="#117ace"/>
      </linearGradient>
      <linearGradient id="monitor-cyan" x2=".3" y2="1">
        <stop stop-color="#71f8ee"/><stop offset="1" stop-color="#08a0cf"/>
      </linearGradient>
      <linearGradient id="monitor-shine">
        <stop stop-color="#65eaff" stop-opacity="0"/>
        <stop offset=".52" stop-color="#8ff7ff" stop-opacity=".72"/>
        <stop offset="1" stop-color="#65eaff" stop-opacity="0"/>
      </linearGradient>
      <radialGradient id="monitor-output">
        <stop stop-color="#ecffff"/><stop offset=".22" stop-color="#64faff" stop-opacity=".95"/>
        <stop offset="1" stop-color="#35d7ff" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <g mask="url(#display-edge)">
      <image class="media-illustration" href="./assets/images/media-exhibit.webp" x="-22" y="-47" width="455" height="337" mask="url(#display-base)"/>
    </g>
    <g clip-path="url(#monitor-screen)">
      <path fill="url(#monitor-glass)" d="M16 20H212V184H16Z"/>
      <path fill="#064da750" d="M20 26 208 51V140Z"/>
      <path class="monitor-mark" fill="#169ff0" d="M103 55 198 110 104 165Z"/>
      <path class="monitor-mark" fill="url(#monitor-cyan)" d="M56 66 132 109 56 149Z"/>
      <path class="monitor-mark" fill="#7cf6ee" d="M105 91 139 110 105 131Z"/>
      <path class="monitor-sheen" d="M-106 16H-28L-88 191H-166Z" fill="url(#monitor-shine)"/>
    </g>
    ${ports.map(([, y]) => {
      const route = `M211 109C283 109 292 ${y} ${portX} ${y}`;
      return `<g class="tech-stream">
        <path class="tech-flow-track" d="${route}"/><path class="tech-flow-current" d="${route}"/>
        <circle class="tech-packet" r="4.4"/><circle class="tech-packet" r="3.3"/>
      </g>`;
    }).join('')}
    <circle class="monitor-source" cx="211" cy="109" r="17" fill="url(#monitor-output)"/>
    <g class="technology-ports">
      ${ports.map(([glyph, y]) => `<g transform="translate(${portX} ${y})">
        <circle class="port-halo" r="26"/>
        <image href="./assets/icons/channel-badge.svg" x="-26" y="-26" width="52" height="52"/>
        <g transform="translate(-15 -15)">${icon(glyph, 'icon', 30)}</g>
      </g>`).join('')}
    </g>
  </svg>`;
}

export function technologyLeadership(kpis) {
  const platforms = kpis['first-tv'].details.platforms;
  const services = kpis['first-bundle'].details.services.toLocaleLowerCase('tr-TR').replace(/\btv\b/u, 'TV');
  return `<section class="chapter technology" aria-labelledby="technology-title">
    ${heading('technology-title', 'Teknoloji')}
    <div class="technology-body">
      <div class="technology-art" aria-hidden="true">
        ${technologyFlow()}
      </div>
      <ul class="technology-list" role="list">
        <li class="technology-story" data-kpi="first-tv">
          <p>Türkiye’nin ilk <strong>${escapeHtml(platforms)}</strong> uygulaması</p>
        </li>
        <li class="technology-story" data-kpi="first-bundle">
          <p>Türkiye’de ${escapeHtml(services)} ürünlerini <strong>bir arada sunan ilk şirket</strong></p>
        </li>
      </ul>
    </div>
  </section>`;
}
