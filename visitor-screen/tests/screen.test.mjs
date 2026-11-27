import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import AxeBuilder from '@axe-core/playwright';
import { displays, geometry, go, launchBrowser, observePage, serveDist } from './browser.mjs';

let server, browser;
before(async () => {
  server = await serveDist();
  browser = await launchBrowser();
  console.log(`Browser ${process.env.BROWSER_CHANNEL || 'chrome'} ${browser.version()} · Python HTTP · ${server.url}`);
});
after(async () => {
  await browser?.close();
  await server?.shutdown();
});

const text = {
  total: /57,2\s*milyon/u,
  mobile: /32,2\s*milyon.*Mobil abonesi/su,
  broadband: /15,4\s*milyon.*Sabit genişbant abonesi/su,
  'fast-internet': /14,4\s*milyon.*Fibernet ve Hipernet/su,
  'fixed-access': /17,3\s*milyon.*Sabit erişim hattı/su,
  tv: /2,9\s*milyon.*TV ve Tivibu Go/su,
  'fiber-length': /550\s*bin km/u,
  'fiber-homes': /34,4\s*milyon.*Fiber hane kapsaması/su,
  'fiber-international': /49,5\s*bin km.*Uluslararası fiber ağı.*Orta ve Doğu Avrupa, Türkiye, Orta Doğu ve Kafkaslar/su,
  'first-tv': /Türkiye’nin ilk\s*Web TV ve IP TV\s*uygulaması/su,
  'first-bundle': /Türkiye’de sabit telefon, mobil, TV ve genişbant ürünlerini\s*bir arada sunan ilk şirket/su,
  heritage: /180\s*yılı aşan kurumsal miras/su,
  workforce: /31\.076\s*81 ilde çalışan\s*Türkiye’nin en büyük işverenlerinden biri/su
};

test('13 KPI ve dört anlamsal bölüm, tüm yerel varlıklar ve dış ağ kapalıyken render', async () => {
  const page = await browser.newPage({ viewport: displays[0], reducedMotion: 'reduce' });
  try {
    const outbound = [];
    const loaded = new Map();
    await page.route('**/*', route => {
      const url = route.request().url();
      if (url.startsWith(server.url)) return route.continue();
      outbound.push(url);
      return route.abort();
    });
    page.on('response', response => loaded.set(new URL(response.url()).pathname, response.status()));
    const issues = observePage(page);
    await go(page, server.url);
    assert.match(await page.title(), /Türk Telekom/u);
    assert.equal(await page.locator('main section').count(), 4);
    assert.equal(await page.locator('[data-kpi]').count(), 13);
    for (const [id, expected] of Object.entries(text)) {
      const fact = page.locator(`[data-kpi="${id}"]`);
      assert.ok(await fact.isVisible(), id);
      assert.match(await fact.innerText(), expected, id);
    }
    assert.equal((await page.locator('[data-kpi="total"]').ariaSnapshot()).match(/57,2/gu)?.length, 1);
    const images = await page.locator('img').evaluateAll(items =>
      items.map(img => [img.complete, img.naturalWidth, img.naturalHeight]));
    assert.deepEqual(images, [[true, 130, 44], [true, 2172, 724]]);
    assert.equal(await page.evaluate(() => document.fonts.check('800 28px Manrope', 'İğşü')), true);
    for (const file of ['styles/tokens.css', 'styles/layout.css', 'styles/components.css', 'styles/animations.css',
      'motion.js', 'assets/logos/turk-telekom.svg', 'assets/images/fiber-panorama.webp',
      'assets/fonts/manrope-latin.woff2', 'assets/fonts/manrope-latin-ext.woff2']) {
      assert.equal(loaded.get(`/dist/${file}`), 200, file);
    }
    assert.deepEqual(outbound, []);
    assert.deepEqual(issues, []);
  } finally {
    await page.close();
  }
});

test('TV çözünürlükleri, yeniden boyutlandırma, logo oranı ve dar ekranda yatay taşma', async () => {
  const page = await browser.newPage({ viewport: displays[0], reducedMotion: 'reduce' });
  try {
    await go(page, server.url);
    for (const size of displays) {
      await page.setViewportSize(size);
      assert.deepEqual(await geometry(page), { ...size, failures: [] }, JSON.stringify(size));
      const ratio = await page.locator('.brand-logo').evaluate(img => img.width / img.height);
      assert.ok(Math.abs(ratio - 130 / 44) < .08, `Logo oranı ${ratio}`);
    }
    for (const width of [620, 390, 320]) {
      await page.setViewportSize({ width, height: 852 });
      const layout = await geometry(page);
      assert.equal(layout.width, width);
      assert.deepEqual(layout.failures, []);
    }
  } finally {
    await page.close();
  }
});

test('fiber görseli yüklenemediğinde KPI ve renk yedeği erişilebilir kalır', async () => {
  const page = await browser.newPage({ viewport: displays[0], reducedMotion: 'reduce' });
  try {
    await page.route('**/fiber-panorama.webp', route => route.abort('internetdisconnected'));
    await go(page, server.url);
    assert.equal(await page.locator('.fiber-art img').evaluate(img => img.naturalWidth), 0);
    assert.equal(await page.locator('.signal-stage').evaluate(el => getComputedStyle(el).backgroundColor), 'rgb(11, 34, 102)');
    assert.equal(await page.locator('[data-kpi]:visible').count(), 13);
    assert.match(await page.locator('[data-kpi="fiber-length"]').innerText(), /550\s*bin km/u);
    assert.deepEqual(await geometry(page), { ...displays[0], failures: [] });
  } finally {
    await page.close();
  }
});

test('tek dosyalı HTML çevrimdışı ve file adresinde doğrudan açılır', async () => {
  const context = await browser.newContext({ offline: true, viewport: displays[0], reducedMotion: 'no-preference' });
  try {
    const page = await context.newPage();
    const issues = observePage(page);
    await go(page, new URL('../ziyaretci-ekrani.html', import.meta.url).href);
    assert.equal(await page.locator('html').getAttribute('data-motion'), 'active');
    assert.equal(await page.locator('[data-kpi]:visible').count(), 13);
    assert.ok(await page.evaluate(() => [...document.fonts].every(font => font.status === 'loaded')));
    assert.ok(await page.locator('img').evaluateAll(images => images.every(img => img.naturalWidth > 0)));
    await page.waitForFunction(() => !document.documentElement.hasAttribute('data-intro'));
    assert.deepEqual(await geometry(page), { ...displays[0], failures: [] });
    assert.deepEqual(issues, []);
  } finally {
    await context.close();
  }
});

test('erişilebilir hareket kontrolü, sabit KPI geometrisi ve kesintisiz ticker', async () => {
  const page = await browser.newPage({ viewport: displays[0], reducedMotion: 'no-preference' });
  try {
    await page.addInitScript(() => {
      window.measuredShift = 0;
      new PerformanceObserver(list => {
        for (const item of list.getEntries()) {
          if (!item.hadRecentInput) window.measuredShift += item.value;
        }
      }).observe({ type: 'layout-shift', buffered: true });
    });
    await go(page, server.url);
    const root = page.locator('html');
    assert.equal(await root.getAttribute('data-motion'), 'active');
    const stable = page.locator('.subscriber-hero .metric-value');
    const firstGeometry = await stable.boundingBox();
    await page.waitForFunction(() => !document.documentElement.hasAttribute('data-intro'));
    assert.equal(await page.locator('[data-count-to="57,2"]').innerText(), '57,2');
    assert.equal(await page.locator('[data-count-to="550"]').innerText(), '550');
    assert.deepEqual(await stable.boundingBox(), firstGeometry);
    assert.ok(await page.evaluate(() => window.measuredShift) < .002, 'layout shift during entrance');
    await page.waitForFunction(() => {
      const [loop] = document.querySelector('.ticker-track').getAnimations();
      return loop.currentTime > loop.effect.getTiming().delay + 150;
    });

    await page.keyboard.press('Tab');
    const control = page.getByRole('button', { name: 'Hareketi duraklat' });
    assert.ok(await control.evaluate(el => el === document.activeElement));
    await page.keyboard.press('Space');
    assert.equal(await root.getAttribute('data-motion'), 'paused');
    const track = page.locator('.ticker-track');
    const transform = () => track.evaluate(el => getComputedStyle(el).transform);
    const frozen = await transform();
    await page.waitForTimeout(160);
    assert.equal(await transform(), frozen);
    assert.equal(await page.getByRole('button', { name: 'Hareketi sürdür' }).count(), 1);

    const seam = await track.evaluate(el => {
      const [first, second] = el.children;
      const [loop] = el.getAnimations();
      const { delay, duration } = loop.effect.getTiming();
      loop.currentTime = delay;
      const start = first.getBoundingClientRect().left;
      const width = first.getBoundingClientRect().width;
      loop.currentTime = delay + duration - .05;
      return {
        delta: Math.abs(start - second.getBoundingClientRect().left),
        coverage: width >= el.parentElement.clientWidth,
        copyEqual: first.textContent === second.textContent,
        decorative: el.parentElement.getAttribute('aria-hidden')
      };
    });
    assert.ok(seam.delta < 1, JSON.stringify(seam));
    assert.ok(seam.coverage && seam.copyEqual);
    assert.equal(seam.decorative, 'true');

    await page.keyboard.press('Space');
    assert.equal(await root.getAttribute('data-motion'), 'active');
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.waitForFunction(() => document.documentElement.dataset.motion === 'static');
    assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
    assert.equal(await page.getByRole('button').count(), 0);
  } finally {
    await page.close();
  }
});

test('statik adres, JavaScript olmadan eşdeğer, geliştirme duraklatması ve yeniden yükleme', async () => {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: displays[0] });
  const page = await context.newPage();
  try {
    for (const path of ['', 'statik.html']) {
      await go(page, server.url + path);
      assert.equal(await page.locator('html').getAttribute('data-motion'), 'static');
      assert.equal(await page.locator('[data-kpi]:visible').count(), 13);
      assert.equal(await page.getByRole('button').count(), 0);
    }
  } finally {
    await context.close();
  }

  const active = await browser.newPage({ viewport: displays[0], reducedMotion: 'no-preference' });
  try {
    const issues = observePage(active);
    await go(active, server.url + '?motion=static');
    assert.equal(await active.evaluate(() => document.getAnimations().length), 0);
    await go(active, server.url + '?motion=paused');
    assert.equal(await active.locator('html').getAttribute('data-motion'), 'paused');
    assert.ok((await active.evaluate(() => document.getAnimations().map(a => a.playState))).every(state => state === 'paused'));
    await go(active, server.url);
    for (let i = 0; i < 3; i++) {
      await active.reload({ waitUntil: 'load' });
      assert.equal(await active.locator('[data-kpi]:visible').count(), 13);
      await active.waitForFunction(() => !document.documentElement.hasAttribute('data-intro'));
      assert.equal(await active.evaluate(() => document.getAnimations().length), 2);
    }
    assert.deepEqual(issues, []);
  } finally {
    await active.close();
  }
});

test('axe WCAG 2.2 A/AA ve landmark yapısı', async () => {
  const context = await browser.newContext({ viewport: displays[0], reducedMotion: 'reduce' });
  const page = await context.newPage();
  try {
    await go(page, server.url);
    const audit = await new AxeBuilder({ page }).withTags([
      'wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'
    ]).analyze();
    assert.equal(await page.getByRole('heading', { level: 1 }).count(), 1);
    assert.deepEqual(audit.violations.map(({ id, nodes }) => ({ id, nodes: nodes.map(node => node.target) })), []);
    console.log('axe', JSON.stringify({
      passed: audit.passes.length,
      needsManualReview: audit.incomplete.map(item => item.id)
    }));
  } finally {
    await context.close();
  }
});
