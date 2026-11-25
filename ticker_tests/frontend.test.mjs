import assert from "node:assert/strict";
import {test} from "node:test";
import {COLUMNS, MarketFeed, formatNumber, parseCSV, parseSnapshot} from "../ticker/web/market-data.js";

const stamp = "20/11/2026 12:34";
const cells = [[stamp, "borsa", "altbar", "5", "BIST 100", "11000.00", "0", "stable"],
  [stamp, "doviz", "altbar", "1", "USD", "42.1250", "0.25", "up"]];
const encode = rows => "\uFEFF" + [COLUMNS, ...rows].map(row => row.map(v => /[",\r\n]/.test(v) ? '"' + v.replaceAll('"', '""') + '"' : v).join(",")).join("\r\n") + "\r\n";
const good = encode(cells);

test("SIRA sorting without CPI, dynamically add CPI, authoritative direction", () => {
  assert.deepEqual(parseSnapshot(good).rows.map(r => r.VERI1), ["USD", "BIST 100"]);
  const extra = [stamp, "ekonomi", "altbar", "9", "TÜFE Aylık", "-0.1", "-0.2", "UP"];
  assert.equal(parseSnapshot(encode([...cells, extra])).rows.at(-1).VERI4, "up");
});
test("CSV BOM, CRLF, commas, escaped quotes and text payload", () => {
  const row = [...cells[0]]; row[4] = 'TÜFE, "Aylık" <img src=x onerror=alert(1)>';
  assert.equal(parseSnapshot(encode([row])).rows[0].VERI1, row[4]);
  assert.deepEqual(parseCSV('a,"b,b","c""d"\n'), [["a", "b,b", 'c"d']]);
});
for (const [name, value] of Object.entries({truncated: good.slice(0, -4), badHeader: good.replace("VERI4", "WRONG"),
  nan: good.replace("42.1250", "NaN"), extraColumn: good.replace(",up", ",up,extra"),
  badDirection: good.replace(",up", ",no"), duplicateOrder: good.replace(",1,USD", ",5,USD"),
  badDate: good.replaceAll("20/11/2026", "31/02/2026"), mixedDate: good.replace("20/11/2026", "21/11/2026"),
  quote: good.replace("USD", 'U"SD'), empty: COLUMNS.join(",") + "\n"})) {
  test(`reject ${name}`, () => assert.throws(() => parseSnapshot(value)));
}
test("Turkish formatting is exact at 18 decimal places without invented units", () => {
  assert.equal(formatNumber("11000.00"), "11.000,00");
  assert.equal(formatNumber("0.123456789012345678"), "0,123456789012345678");
  assert.equal(formatNumber("-0.20"), "-0,20");
});
test("timestamp-only refresh retains content signature", () => {
  assert.equal(parseSnapshot(good).signature, parseSnapshot(good.replaceAll("12:34", "12:35")).signature);
});
test("HTTP and malformed responses preserve last valid dataset and cache bypass", async () => {
  const updates = [], errors = [], requests = [];
  let reply = new Response(good);
  const feed = new MarketFeed({url: "https://ticker.test.invalid/data/market.csv", onData: (s, c) => updates.push([s, c]),
    onError: (e, s) => errors.push([e, s]), fetcher: async (url, options) => { requests.push([url, options]); return reply.clone(); }});
  await feed.refresh();
  await feed.refresh();
  assert.deepEqual(updates.map(v => v[1]), [true, false]);
  const previous = feed.lastGood;
  reply = new Response("fail", {status: 503}); await feed.refresh();
  reply = new Response("broken CSV"); await feed.refresh();
  assert.equal(feed.lastGood, previous); assert.equal(errors.length, 2);
  assert.equal(requests[0][1].cache, "no-store"); assert.ok(requests[0][0].searchParams.has("_"));
});
test("network failure on initial load has no fabricated data", async () => {
  let last;
  const feed = new MarketFeed({url: "https://ticker.test.invalid/data/market.csv", onData: () => assert.fail("no data"),
    onError: (_e, snapshot) => { last = snapshot; }, fetcher: async () => { throw new Error("offline"); }});
  await feed.refresh(); assert.equal(last, null);
});
test("bounded timeout and overlapping refresh requests", async () => {
  let requests = 0, errors = 0;
  const feed = new MarketFeed({url: "https://ticker.test.invalid/data/market.csv", timeout: 10,
    onData: () => assert.fail("timeout"), onError: () => errors++, fetcher: async (_url, {signal}) => {
      requests++; await new Promise((resolve, reject) => signal.addEventListener("abort", () => reject(new Error("timeout"))));
    }});
  await Promise.all([feed.refresh(), feed.refresh()]); assert.equal(requests, 1); assert.equal(errors, 1);
});
