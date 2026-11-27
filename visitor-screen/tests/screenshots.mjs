import { mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { displays, go, launchBrowser, project, serveDist } from './browser.mjs';

const out = new URL('screenshots/', project);
const iteration = process.env.VISITOR_ITERATION;
const server = await serveDist();
let browser;
try {
  browser = await launchBrowser();
  await mkdir(new URL('iterations/', out), { recursive: true });
  for (const size of iteration ? [displays[0]] : displays) {
    const page = await browser.newPage({ viewport: size, deviceScaleFactor: 1, reducedMotion: 'no-preference' });
    try {
      await go(page, server.url);
      await page.waitForFunction(() => !document.documentElement.hasAttribute('data-intro'));
      await page.waitForTimeout(800);
      const name = `${size.width}x${size.height}.png`;
      const target = iteration ? `iterations/${iteration}-${name}` : name;
      await page.screenshot({ path: fileURLToPath(new URL(target, out)) });
      console.log(target);
    } finally {
      await page.close();
    }
  }
} finally {
  await browser?.close();
  await server.shutdown();
}
