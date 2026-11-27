import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

export const project = new URL('../', import.meta.url);
export const displays = Object.freeze([
  { width: 1920, height: 1080 },
  { width: 3840, height: 2160 },
  { width: 2560, height: 1440 },
  { width: 1366, height: 768 },
  { width: 1598, height: 960 }
]);

export async function serveDist() {
  const child = spawn(process.env.PYTHON || 'python', [
    '-u', '-m', 'http.server', '0', '--bind', '127.0.0.1',
    '--directory', fileURLToPath(project)
  ], { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
  const shutdown = async () => {
    if (!child.pid || child.exitCode !== null || child.signalCode !== null) return;
    const closed = once(child, 'exit');
    child.kill();
    await closed;
  };

  try {
    const port = await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('Python HTTP server did not start')), 10_000);
      let output = '';
      child.stdout.on('data', data => {
        output += data;
        const match = output.match(/port (\d+)/u);
        if (match) { clearTimeout(timer); resolve(match[1]); }
      });
      child.once('error', error => { clearTimeout(timer); reject(error); });
      child.once('exit', code => { clearTimeout(timer); reject(new Error(`HTTP server exited (${code})`)); });
      child.stderr.on('data', () => {});
    });
    return { url: `http://127.0.0.1:${port}/dist/`, shutdown };
  } catch (error) {
    await shutdown();
    throw error;
  }
}

export function launchBrowser() {
  return chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome', headless: true });
}

export function observePage(page) {
  const issues = [];
  page.on('pageerror', error => issues.push(error.message));
  page.on('console', item => { if (item.type() === 'error') issues.push(item.text()); });
  page.on('requestfailed', request => issues.push(`${request.failure()?.errorText} ${request.url()}`));
  page.on('response', response => {
    if (response.status() >= 400) issues.push(`HTTP ${response.status()} ${response.url()}`);
  });
  return issues;
}

export async function go(page, url) {
  await page.goto(url, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
}

export async function geometry(page) {
  return page.evaluate(() => {
    const root = document.documentElement;
    const failures = [];
    const tolerance = 1.1;
    const bounds = (element, container, label) => {
      if (element.left < container.left - tolerance || element.right > container.right + tolerance
        || element.top < container.top - tolerance || element.bottom > container.bottom + tolerance) {
        failures.push(label);
      }
    };
    const chapters = [...document.querySelectorAll('.chapter')];
    for (const [index, chapter] of chapters.entries()) {
      const panel = chapter.getBoundingClientRect();
      for (const other of chapters.slice(index + 1)) {
        const area = other.getBoundingClientRect();
        if (panel.left < area.right - tolerance && panel.right > area.left + tolerance
          && panel.top < area.bottom - tolerance && panel.bottom > area.top + tolerance) {
          failures.push(`Bölümler çakışıyor: ${chapter.className}, ${other.className}`);
        }
      }
      for (const item of chapter.querySelectorAll('[data-kpi]')) {
        const rect = item.getBoundingClientRect();
        bounds(rect, panel, item.dataset.kpi);
        for (const text of item.querySelectorAll('p, .metric-value, .icon')) {
          bounds(text.getBoundingClientRect(), rect, `${item.dataset.kpi}/${text.className}`);
          if (text.matches('p')) {
            const range = document.createRange();
            range.selectNodeContents(text);
            bounds(range.getBoundingClientRect(), panel, `${item.dataset.kpi}/text`);
          }
        }
      }
    }
    return { width: root.scrollWidth, height: root.scrollHeight, failures };
  });
}
