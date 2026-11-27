import { header } from './header.js';
import { subscriberEcosystem } from './subscriber-ecosystem.js';
import { fiberInfrastructure } from './fiber-infrastructure.js';
import { technologyLeadership } from './technology-leadership.js';
import { corporateHeritage } from './corporate-heritage.js';
import { brandTicker } from './brand-ticker.js';

export const motionFiles = [
  './assets/vendor/gsap.min.js',
  './assets/vendor/DrawSVGPlugin.min.js',
  './assets/vendor/MotionPathPlugin.min.js',
  './motion.js'
];

export function screen(kpis, { symbols, signal, staticPage }) {
  return `<!doctype html>
<html lang="tr" data-motion="static">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Türk Telekom Genel Merkez misafir karşılama ekranı.">
  <meta name="theme-color" content="#f7fbff">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'">
  <title>Türk Telekom · Genel Merkez</title>
  <link rel="icon" href="./assets/logos/favicon.svg" type="image/svg+xml">
  <link rel="preload" href="./assets/fonts/manrope-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="./assets/fonts/manrope-latin-ext.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="./styles/tokens.css">
  <link rel="stylesheet" href="./styles/layout.css">
  <link rel="stylesheet" href="./styles/components.css">
  <link rel="stylesheet" href="./styles/animations.css">
${staticPage ? '' : motionFiles.map(file => `  <script defer src="${file}"></script>\n`).join('')}
</head>
<body>
  <svg class="icon-library" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">${symbols}</svg>
  <div class="screen">
    <div class="brand-field" aria-hidden="true">
      <div class="field-blue"></div>
      <div class="field-lagoon"></div>
      <div class="field-ice"></div>
    </div>
    ${header()}
    <main class="story-wall">
      <div class="signal-stage">
        <div class="fiber-art" aria-hidden="true">
          <img src="./assets/images/fiber-exhibit.webp" width="1846" height="852" alt="" fetchpriority="high">
          <div class="fiber-color"></div>
          ${signal}
        </div>
        ${subscriberEcosystem(kpis)}
        ${fiberInfrastructure(kpis)}
      </div>
      <div class="scene-notes">
        ${technologyLeadership(kpis)}
        ${corporateHeritage(kpis)}
      </div>
    </main>
    ${brandTicker()}
  </div>
</body>
</html>
`;
}
