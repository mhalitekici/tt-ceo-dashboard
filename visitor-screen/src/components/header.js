export function header() {
  return `<header class="masthead">
    <div class="brand">
      <img src="./assets/logos/turk-telekom.svg" class="brand-logo" alt="Türk Telekom" width="130" height="44" fetchpriority="high">
    </div>
    <div class="welcome">
      <h1>Hoş geldiniz</h1>
    </div>
    <svg class="masthead-facets" viewBox="0 0 850 132" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <clipPath id="header-edge"><path d="M0 132 244 0H850V132Z"/></clipPath>
        <linearGradient id="header-ice">
          <stop stop-color="#ecfbff"/><stop offset="1" stop-color="#93e6f3"/>
        </linearGradient>
        <linearGradient id="header-cobalt">
          <stop stop-color="#0786e3"/><stop offset="1" stop-color="#0844b6"/>
        </linearGradient>
        <linearGradient id="header-glass">
          <stop stop-color="#70f2f2"/><stop offset="1" stop-color="#04acd9"/>
        </linearGradient>
      </defs>
      <path fill="url(#header-ice)" d="M0 132 244 0H488L244 132Z"/>
      <path fill="#83dcee" d="M244 0H488L366 66Z"/>
      <path fill="url(#header-glass)" d="M0 132 244 132 122 66Z"/>
      <path fill="#04b9dc" d="M122 66 244 132 366 66 244 0Z"/>
      <path fill="#1584d4" d="M244 132 488 132 366 66Z"/>
      <path fill="url(#header-cobalt)" d="M366 66 488 132H608L850 0H488Z"/>
      <path fill="#073782" d="M608 132H850V0Z"/>
      <path fill="#0b59c2" d="M850 0V132H728L668 99Z"/>
      <path fill="#08c5dd" d="M850 66V132H728Z"/>
      <g clip-path="url(#header-edge)">
        <path class="masthead-plane masthead-plane-ice" fill="url(#header-glass)" d="M84 146 432-31 608-34 269 147Z"/>
        <path class="masthead-plane masthead-plane-blue" fill="url(#header-cobalt)" d="M431 151 734-9 1013-21 732 156Z"/>
        <path class="masthead-plane masthead-plane-cyan" fill="#04d5e1" d="M590 146 818 20 963 43 798 144Z"/>
      </g>
      <path class="masthead-glint" d="M244 132 488 0 M488 132 732 0" fill="none" stroke="#d2faff" stroke-width=".8"/>
    </svg>
  </header>`;
}
