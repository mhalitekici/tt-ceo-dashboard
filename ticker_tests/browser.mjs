// Optional QA: Playwright and an existing Chrome/Chromium installation.
// The server serves isolated synthetic data from memory; production CSVs are never opened.
import assert from "node:assert/strict";
import {createServer} from "node:http";
import {readFile, mkdir} from "node:fs/promises";
import {fileURLToPath, pathToFileURL} from "node:url";
import path from "node:path";

const {chromium} = await import(process.env.TICKER_PLAYWRIGHT_MODULE
  ? pathToFileURL(process.env.TICKER_PLAYWRIGHT_MODULE).href : "playwright");
const web = fileURLToPath(new URL("../ticker/web/", import.meta.url));
const header = "INSERT_TIMESTAMP,TIP,YERLESIM,SIRA,VERI1,VERI2,VERI3,VERI4\r\n";
const rows = [
  "20/11/2026 12:34,borsa,altbar,5,BIST 100,11000.00,0.00,stable",
  "20/11/2026 12:34,doviz,altbar,1,USD,42.1250,0.25,up",
  "20/11/2026 12:34,doviz,altbar,2,EUR,48.1250,-0.12,down",
  "20/11/2026 12:34,doviz,altbar,3,USD/EUR,0.8750,0.12,up",
  "20/11/2026 12:34,doviz,altbar,4,GR ALTIN,6000.50,0.00,stable",
  "20/11/2026 12:34,borsa,altbar,6,TTKOM,50.25,-0.74,down",
  "20/11/2026 12:34,borsa,altbar,7,TCELL,100.50,0.68,up"
];
let payload = header + rows.join("\r\n") + "\r\n", httpStatus = 200;
let parentOrigin;
const types = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"};
const allowed = new Set(["index.html", "ticker.css", "ticker.js", "market-data.js"]);
const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("Content-Security-Policy", `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors ${parentOrigin}`);
  if (url.pathname === "/blocked-parent.html") {
    res.setHeader("Content-Security-Policy", `default-src 'none'; frame-src ${origin}`);
    res.setHeader("Content-Type", "text/html");
    res.end(`<iframe title="Unapproved parent test" src="${origin}/index.html"></iframe>`);
    return;
  }
  if (url.pathname === "/data/market.csv") { res.writeHead(httpStatus, {"Content-Type": "text/csv; charset=utf-8"}); res.end(payload); return; }
  const name = url.pathname.slice(1) || "index.html";
  if (!allowed.has(name)) { res.writeHead(404); res.end(); return; }
  try { res.writeHead(200, {"Content-Type": types[path.extname(name)]}); res.end(await readFile(path.join(web, name))); }
  catch { res.writeHead(500); res.end(); }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const parent = createServer((_req, res) => { res.setHeader("Content-Type", "text/html"); res.end(`<iframe title="Piyasa" src="${origin}/index.html" width="100%" height="96" style="border:0"></iframe>`); });
await new Promise(resolve => parent.listen(0, "127.0.0.1", resolve));
parentOrigin = `http://127.0.0.1:${parent.address().port}`;
const browser = await chromium.launch({headless: true, ...(process.env.TICKER_BROWSER_PATH ? {executablePath: process.env.TICKER_BROWSER_PATH} : {channel: "chrome"})});
const context = await browser.newContext({viewport: {width: 1440, height: 96}, reducedMotion: "no-preference"});
await context.addInitScript(() => {
  const nativeTimeout = window.setTimeout.bind(window);
  window.__polls = [];
  window.setTimeout = (fn, ms, ...args) => ms === 60_000 ? (window.__polls.push(fn), 987654321) : nativeTimeout(fn, ms, ...args);
  window.__poll = async () => { const tick = window.__polls.shift(); if (!tick) throw new Error("No pending 60s poll"); await tick(); };
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", error => errors.push(error.message));
page.on("console", msg => { if (msg.type() === "error" && !msg.text().includes("Failed to load resource")) errors.push(msg.text()); });
let passed = 0;
const check = (name, fn) => Promise.resolve().then(fn).then(() => { passed++; console.log(`PASS ${name}`); });
try {
  await page.goto(origin + "/index.html");
  await page.waitForSelector(".market-group");
  const primary = ".market-group:first-child .market-item";
  await check("actual DOM sorted, no CPI required, transparent iframe surface", async () => {
    assert.deepEqual(await page.locator(primary + " .market-name").allTextContents(), ["USD", "EUR", "USD/EUR", "GR ALTIN", "BIST 100", "TTKOM", "TCELL"]);
    assert.equal(await page.locator("body").evaluate(el => getComputedStyle(el).backgroundColor), "rgba(0, 0, 0, 0)");
  });
  await check("continuous movement and clone coverage across the loop boundary", async () => {
    const positions = await page.evaluate(async () => {
      const track = document.querySelector("#market-track"), a = track.getAnimations()[0];
      const width = track.firstElementChild.getBoundingClientRect().width;
      const duration = a.effect.getTiming().duration;
      a.pause(); a.currentTime = duration - 10;
      await new Promise(requestAnimationFrame);
      const before = track.children[1].getBoundingClientRect().left;
      a.currentTime = duration + 10;
      await new Promise(requestAnimationFrame);
      const after = track.children[0].getBoundingClientRect().left;
      a.play();
      return {before, after, width, viewport: document.querySelector("#market-viewport").clientWidth, track: track.getBoundingClientRect().width};
    });
    assert.ok(Math.abs(positions.before - positions.after) < 2);
    assert.ok(positions.track >= positions.width + positions.viewport);
  });
  await check("unchanged response preserves DOM and animation", async () => {
    await page.evaluate(() => { window.__oldNode = document.querySelector(".market-group"); window.__oldAnimation = document.querySelector("#market-track").getAnimations()[0]; });
    await page.evaluate(() => window.__poll());
    assert.equal(await page.evaluate(() => window.__oldNode === document.querySelector(".market-group") && window.__oldAnimation === document.querySelector("#market-track").getAnimations()[0]), true);
  });
  await check("new values preserve visible anchor position", async () => {
    await page.locator("#market-viewport").focus();
    await page.evaluate(() => { const a = document.querySelector("#market-track").getAnimations()[0]; a.pause(); a.currentTime = 2500; });
    const before = await page.locator(primary).first().evaluate(el => el.getBoundingClientRect().left);
    payload = payload.replace("42.1250", "43.1250");
    await page.evaluate(() => window.__poll());
    await page.evaluate(() => document.querySelector("#market-track").getAnimations()[0].pause());
    const after = await page.locator(primary).first().evaluate(el => el.getBoundingClientRect().left);
    assert.ok(Math.abs(before - after) < 3, `${before} -> ${after}`);
  });
  await check("future CPI and CSV HTML payload rendered safely as text", async () => {
    payload += "20/11/2026 12:34,ekonomi,altbar,9,TÜFE Aylık <img src=x onerror=alert(1)>,-0.100,-0.20,UP\r\n";
    await page.evaluate(() => window.__poll());
    assert.equal(await page.locator(primary).count(), 8);
    assert.ok((await page.locator(primary).last().textContent()).includes("TÜFE Aylık <img"));
    assert.equal(await page.locator("img").count(), 0);
    assert.ok(await page.locator(primary).last().locator(".direction-up").count());
  });
  await check("HTTP and malformed data keep the visible last good DOM", async () => {
    const content = await page.locator(".market-group").first().textContent();
    httpStatus = 503; await page.evaluate(() => window.__poll());
    assert.equal(await page.locator(".market-group").first().textContent(), content);
    httpStatus = 200; const original = payload; payload = "broken CSV";
    await page.evaluate(() => window.__poll());
    assert.equal(await page.locator(".market-group").first().textContent(), content);
    assert.ok((await page.locator("#data-status").textContent()).includes("Son geçerli"));
    payload = original;
  });
  await check("keyboard focus pauses; ArrowRight steps; reduced motion stays static", async () => {
    await page.locator("#market-viewport").focus();
    await page.waitForTimeout(50);
    assert.equal(await page.evaluate(() => document.querySelector("#market-track").getAnimations()[0].playState), "paused");
    await page.keyboard.press("ArrowRight");
    const t = await page.evaluate(() => document.querySelector("#market-track").getAnimations()[0].currentTime);
    assert.ok(t > 0);
    await page.emulateMedia({reducedMotion: "reduce"});
    await page.waitForTimeout(50);
    assert.equal(await page.locator("#pause-button").isDisabled(), true);
    assert.equal(await page.evaluate(() => document.querySelector("#market-track").getAnimations()[0].playState), "paused");
  });
  await check("375/768/1440 px at 80/96 px iframe sizes have no scrollbars", async () => {
    for (const width of [375, 768, 1440]) for (const height of [80, 96]) {
      await page.setViewportSize({width, height});
      const sizes = await page.evaluate(() => ({x: document.documentElement.scrollWidth, y: document.documentElement.scrollHeight, w: innerWidth, h: innerHeight}));
      assert.ok(sizes.x <= sizes.w && sizes.y <= sizes.h, JSON.stringify(sizes));
    }
  });
  await check("permitted cross-origin parent iframe loads", async () => {
    await page.goto(parentOrigin);
    const frame = page.frameLocator("iframe");
    await frame.locator(".market-group").first().waitFor();
    assert.equal(await frame.locator(primary).count(), 8);
  });
  await check("unapproved parent origin is blocked by frame-ancestors", async () => {
    const blocked = await context.newPage();
    const violation = blocked.waitForEvent("console", {predicate: msg => msg.text().includes("frame-ancestors"), timeout: 5000});
    await blocked.goto(origin + "/blocked-parent.html");
    await violation;
    assert.equal(await blocked.frameLocator("iframe").locator(".market-group").count(), 0);
    await blocked.close();
  });
  await check("initial HTTP failure shows a plain status without quotes", async () => {
    httpStatus = 503;
    const initial = await context.newPage();
    await initial.goto(origin + "/index.html");
    await initial.waitForFunction(() => document.querySelector("#data-status").textContent === "Veri bekleniyor");
    assert.equal(await initial.locator(".market-item").count(), 0);
    await initial.close(); httpStatus = 200;
  });
  assert.deepEqual(errors, []);
  if (process.env.TICKER_SCREENSHOT_DIRECTORY) {
    await page.goto(origin + "/index.html");
    await page.waitForSelector(".market-group");
    const dir = path.resolve(process.env.TICKER_SCREENSHOT_DIRECTORY);
    await mkdir(dir, {recursive: true});
    await page.screenshot({path: path.join(dir, "ticker.png")});
  }
  console.log(`${passed} browser scenarios passed (synthetic data; local HTTP, not IIS).`);
} finally {
  await browser.close();
  await Promise.all([new Promise(resolve => server.close(resolve)), new Promise(resolve => parent.close(resolve))]);
}
