const message = 'Türkiye’nin dijital geleceğini birbirine bağlıyoruz.';

export function brandTicker() {
  return `<footer class="brand-strip">
    <span class="brand-band-color" aria-hidden="true"></span>
    <span class="brand-rail" aria-hidden="true"><i></i></span>
    <p class="brand-message">${message}</p>
    <span class="brand-rail" aria-hidden="true"><i></i></span>
    <svg class="band-facets" viewBox="0 0 125 36" aria-hidden="true">
      <path fill="#43dbe9" d="M0 2V34L34 18Z"/>
      <path fill="#1186cf" d="M36 5V31L66 18Z"/>
      <path fill="#0c4aa4" d="M81 10V26L101 18Z"/>
    </svg>
  </footer>`;
}
