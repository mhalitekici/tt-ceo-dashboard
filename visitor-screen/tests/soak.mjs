import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { displays, geometry, launchBrowser, observePage, project, serveDist } from './browser.mjs';

const duration = Number(process.env.SOAK_SECONDS ?? 600);
if (!Number.isInteger(duration) || duration < 600) throw new Error('SOAK_SECONDS must be an integer of at least 600.');

const output = new URL('screenshots/timing/', project);
const evidence = new URL('test-results/', project);
const server = await serveDist();
let browser;

try {
  await mkdir(output, { recursive: true });
  await mkdir(evidence, { recursive: true });
  browser = await launchBrowser();
  const page = await browser.newPage({ viewport: displays[0], deviceScaleFactor: 1, reducedMotion: 'no-preference' });
  const issues = observePage(page);
  const external = [];
  page.on('request', request => {
    if (!request.url().startsWith(server.url)) external.push(request.url());
  });
  await page.addInitScript(() => {
    window.visitorVitals = { cls: 0, lcpMs: null };
    new PerformanceObserver(list => {
      for (const entry of list.getEntries()) {
        if (!entry.hadRecentInput) window.visitorVitals.cls += entry.value;
      }
    }).observe({ type: 'layout-shift', buffered: true });
    new PerformanceObserver(list => {
      window.visitorVitals.lcpMs = list.getEntries().at(-1).startTime;
    }).observe({ type: 'largest-contentful-paint', buffered: true });
  });
  const cdp = await page.context().newCDPSession(page);
  const startedAt = new Date().toISOString();
  await page.goto(server.url, { waitUntil: 'domcontentloaded' });
  const start = performance.now();
  const samples = [];
  const images = [0, 5, 15, 30, 60];
  const schedule = [...images, 120, 180, 300, 450, duration];
  console.log(`Started ${startedAt} · Chrome ${browser.version()} · ${duration}s`);

  for (const seconds of schedule) {
    const next = start + seconds * 1_000;
    while (performance.now() < next) await sleep(Math.min(next - performance.now(), 30_000));
    let captureAt = null;
    if (images.includes(seconds)) {
      const name = `${String(seconds).padStart(2, '0')}s-1920x1080.png`;
      captureAt = Math.round(performance.now() - start);
      await page.screenshot({ path: fileURLToPath(new URL(name, output)) });
    }
    if (seconds >= 5) await cdp.send('HeapProfiler.collectGarbage');
    const [dom, heap, state] = await Promise.all([
      cdp.send('Memory.getDOMCounters'),
      cdp.send('Runtime.getHeapUsage'),
      page.evaluate(() => ({
        tags: document.querySelectorAll('*').length,
        kpis: document.querySelectorAll('[data-kpi]').length,
        animations: document.getAnimations().map(animation => ({
          name: animation.animationName, time: Math.round(animation.currentTime), state: animation.playState
        })),
        hidden: document.hidden,
        vitals: window.visitorVitals
      }))
    ]);
    const sample = { seconds, elapsedMs: Math.round(performance.now() - start), captureAt,
      ...dom, heapBytes: heap.usedSize, ...state };
    if (seconds === 60 || seconds === duration) {
      sample.frames = await page.evaluate(() => new Promise(resolve => {
        let start, frames = 0;
        function measure(now) {
          start ??= now;
          const elapsed = now - start;
          if (elapsed >= 1000) { resolve(Number((frames * 1000 / elapsed).toFixed(1))); return; }
          frames++;
          requestAnimationFrame(measure);
        }
        requestAnimationFrame(measure);
      }));
    }
    samples.push(sample);
    console.log(JSON.stringify(sample));
  }

  const first = samples.find(sample => sample.seconds === 60);
  const last = samples.at(-1);
  const finalLayout = await geometry(page);
  const result = { startedAt, browser: browser.version(), duration, samples, finalLayout, external, issues };
  await writeFile(new URL('soak.json', evidence), JSON.stringify(result, null, 2) + '\n');
  assert.ok(last.elapsedMs >= duration * 1000);
  const steady = samples.filter(sample => sample.seconds >= first.seconds);
  for (const sample of steady) {
    assert.equal(sample.tags, first.tags);
    assert.equal(sample.kpis, 13);
    assert.equal(sample.documents, first.documents);
    assert.equal(sample.jsEventListeners, first.jsEventListeners);
    assert.ok(sample.nodes <= first.nodes + 4);
    assert.ok(sample.heapBytes <= first.heapBytes + 2 * 1024 * 1024);
    assert.deepEqual(sample.animations.map(item => item.name).sort(), ['light-along-fiber', 'marquee']);
    assert.ok(!sample.hidden && sample.animations.every(item => item.state === 'running'));
  }
  assert.ok(last.animations.every((item, index) => item.time > first.animations[index].time));
  assert.deepEqual(finalLayout, { ...displays[0], failures: [] });
  assert.deepEqual(external, []);
  assert.deepEqual(issues, []);
  console.log(`PASS ${last.elapsedMs}ms · 13 KPI · no layout, resource or stability errors`);
} finally {
  await browser?.close();
  await server.shutdown();
}
