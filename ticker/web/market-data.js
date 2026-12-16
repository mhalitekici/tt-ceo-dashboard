// Financial data only. A future news module should use its own data contract.
export const COLUMNS = ["INSERT_TIMESTAMP", "TIP", "YERLESIM", "SIRA", "VERI1", "VERI2", "VERI3", "VERI4"];
const MAX_BYTES = 2_000_000;
const NUMBER = /^[+-]?[0-9]+(?:\.[0-9]+)?$/;

export function parseCSV(text) {
  text = text.replace(/^\uFEFF/, "");
  if (!text || text.length > MAX_BYTES || !text.endsWith("\n")) throw new Error("CSV tamamlanmamış veya boyutu geçersiz");
  const rows = [];
  let row = [], cell = "", state = "start";
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (state === "quoted") {
      if (c === '"') {
        if (text[i + 1] === '"') { cell += '"'; i++; }
        else state = "closed";
      } else cell += c;
      continue;
    }
    if (c === '"' && state === "start") { state = "quoted"; continue; }
    if (c === "," || c === "\n" || c === "\r") {
      if (c === "\r" && text[++i] !== "\n") throw new Error("CSV satır sonu geçersiz");
      row.push(cell); cell = ""; state = "start";
      if (c !== ",") { rows.push(row); row = []; }
    } else {
      if (state === "closed" || c === '"') throw new Error("CSV tırnaklama geçersiz");
      cell += c; state = "plain";
    }
  }
  if (state !== "start" || row.length || cell) throw new Error("CSV kaydı tamamlanmamış");
  return rows;
}

function validTimestamp(value) {
  const match = /^(\d{2})\/(\d{2})\/(\d{4}) (\d{2}):(\d{2})$/.exec(value);
  if (!match) return false;
  const [, day, month, year, hour, minute] = match.map(Number);
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day);
  date.setUTCHours(hour, minute, 0, 0);
  return year >= 1 && date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day && date.getUTCHours() === hour && date.getUTCMinutes() === minute;
}

export function parseSnapshot(text) {
  const table = parseCSV(text);
  if (JSON.stringify(table.shift()) !== JSON.stringify(COLUMNS) || !table.length) throw new Error("CSV şeması veya satır sayısı geçersiz");
  const names = new Set(), orders = new Set(), stamps = new Set();
  const rows = table.map(cells => {
    if (cells.length !== COLUMNS.length || cells.some(v => !v.trim() || v !== v.trim() || v.length > 512 || /[\x00-\x1F]/.test(v))) throw new Error("CSV alanı geçersiz");
    const row = Object.fromEntries(COLUMNS.map((key, i) => [key, cells[i]]));
    if (!validTimestamp(row.INSERT_TIMESTAMP) || !/^[1-9][0-9]{0,14}$/.test(row.SIRA)) throw new Error("CSV zaman veya sıra alanı geçersiz");
    if (names.has(row.VERI1) || orders.has(Number(row.SIRA))) throw new Error("CSV adı veya sırası yinelenmiş");
    for (const key of ["VERI2", "VERI3"]) {
      if (!NUMBER.test(row[key]) || row[key].replace(/[^0-9]/g, "").length > 100) throw new Error("CSV sayı alanı geçersiz");
    }
    row.VERI4 = row.VERI4.toLowerCase();
    if (!["up", "down", "stable"].includes(row.VERI4)) throw new Error("CSV yönü geçersiz");
    names.add(row.VERI1); orders.add(Number(row.SIRA)); stamps.add(row.INSERT_TIMESTAMP);
    return row;
  }).sort((a, b) => Number(a.SIRA) - Number(b.SIRA));
  if (stamps.size !== 1) throw new Error("CSV farklı snapshot zamanları içeriyor");
  // A timestamp-only refresh updates freshness without rebuilding the DOM.
  const signature = JSON.stringify(rows.map(({INSERT_TIMESTAMP, ...content}) => content));
  return {rows, timestamp: rows[0].INSERT_TIMESTAMP, signature};
}

// Format decimal strings exactly, including the producer's 18 decimal places.
// No binary floating-point conversion, implicit % unit, rounding or sign inference.
export function formatNumber(value) {
  if (!NUMBER.test(value)) throw new Error("Geçersiz sayı");
  const sign = /^[+-]/.test(value) ? value[0] : "";
  const [integer, fraction] = value.replace(/^[+-]/, "").split(".");
  const grouped = integer.replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return sign + grouped + (fraction === undefined ? "" : "," + fraction);
}

export async function sourceTimes(bytes, snapshot, text, environment) {
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const digest = Array.from(hash, b => b.toString(16).padStart(2, "0")).join("");
  const table = parseCSV(text), times = new Map();
  if (table.shift()?.join(",") !== "sha256,environment,SIRA,epoch_ms") throw new Error("Zaman başlığı");
  for (const [key, env, order, ms, ...rest] of table) {
    if (key !== digest) continue;
    if (env !== environment || times.has(order) || rest.length || !/^[1-9]\d{12}$/.test(ms)) throw new Error("Kaynak zamanı");
    times.set(order, Number(ms));
  }
  if (snapshot.rows.length !== times.size || snapshot.rows.some(r => !times.has(r.SIRA))) throw new Error("Yayın eşleşmedi");
  return times;
}

export class MarketFeed {
  constructor({url, environment, onData, onError, fetcher = globalThis.fetch.bind(globalThis), interval = 60_000, timeout = 15_000}) {
    Object.assign(this, {url, environment, onData, onError, fetcher, interval, timeout});
    this.lastGood = null;
    this.timer = null;
    this.running = false;
    this.inflight = false;
    this.generation = 0;
  }
  async refresh() {
    if (this.inflight) return;
    this.inflight = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeout);
    try {
      const url = new URL(this.url);
      url.searchParams.set("_", Date.now().toString());
      const response = await this.fetcher(url, {cache: "no-store", signal: controller.signal, credentials: "same-origin"});
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      if (Number(response.headers?.get("Content-Length")) > MAX_BYTES) throw new Error("CSV çok büyük");
      const bytes = await response.arrayBuffer();
      if (bytes.byteLength > MAX_BYTES) throw new Error("CSV çok büyük");
      const snapshot = parseSnapshot(new TextDecoder("utf-8", {fatal: true}).decode(bytes));
      if (this.environment) {
        const timesURL = new URL("market-times.csv", url);
        timesURL.search = url.search;
        const info = await this.fetcher(timesURL, {cache: "no-store", signal: controller.signal, credentials: "same-origin"});
        if (!info.ok) throw new Error("Kaynak zamanları alınamadı");
        snapshot.times = await sourceTimes(bytes, snapshot, await info.text(), this.environment);
      }
      const changed = snapshot.signature !== this.lastGood?.signature;
      this.onData(snapshot, changed);
      this.lastGood = snapshot;
    } catch (error) {
      this.onError(error, this.lastGood);
    } finally {
      clearTimeout(timer);
      this.inflight = false;
    }
  }
  start() {
    if (this.running) return;
    this.running = true;
    const generation = ++this.generation;
    const tick = async () => {
      await this.refresh();
      if (this.running && generation === this.generation) this.timer = setTimeout(tick, this.interval);
    };
    void tick();
  }
  stop() { this.running = false; ++this.generation; clearTimeout(this.timer); }
}
