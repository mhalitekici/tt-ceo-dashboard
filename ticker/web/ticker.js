import {MarketFeed, formatNumber} from "./market-data.js";

const DIRECTIONS = {up: {symbol: "▲", label: "Yukarı"}, down: {symbol: "▼", label: "Aşağı"}, stable: {symbol: "→", label: "Sabit"}};
const SPEED = 60; // Reference speed in CSS pixels/second, independent of row count.

export class MarketTicker {
  constructor(root = document) {
    this.root = root;
    root.querySelector("#info").onclick = () => root.querySelector("#source-info").showModal();
    this.viewport = root.querySelector("#market-viewport");
    this.track = root.querySelector("#market-track");
    this.status = root.querySelector("#data-status");
    this.empty = root.querySelector("#empty-status");
    this.pauseButton = root.querySelector("#pause-button");
    this.previousButton = root.querySelector("#previous-button");
    this.nextButton = root.querySelector("#next-button");
    this.motion = matchMedia("(prefers-reduced-motion: reduce)");
    this.userPaused = false;
    this.focused = false;
    this.hovered = false;
    this.cycle = 0;
    this.animation = null;
    this.signature = null;
    this.pauseButton.addEventListener("click", () => { this.userPaused = !this.userPaused; this.syncMotion(); });
    this.previousButton.addEventListener("click", () => this.step(-1));
    this.nextButton.addEventListener("click", () => this.step(1));
    const shell = root.querySelector(".market-ticker");
    shell.addEventListener("focusin", () => { this.focused = true; this.syncMotion(); });
    shell.addEventListener("focusout", () => queueMicrotask(() => { this.focused = shell.contains(document.activeElement); this.syncMotion(); }));
    this.viewport.addEventListener("pointerenter", () => { this.hovered = true; this.syncMotion(); });
    this.viewport.addEventListener("pointerleave", () => { this.hovered = false; this.syncMotion(); });
    this.viewport.addEventListener("keydown", event => {
      if (!this.cycle) return;
      if (event.key === "ArrowRight" || event.key === "ArrowLeft") { event.preventDefault(); this.step(event.key === "ArrowRight" ? 1 : -1); }
      if (event.key === "Home" || event.key === "End") { event.preventDefault(); this.userPaused = true; this.seek(event.key === "Home" ? 0 : this.items().at(-1).offsetLeft); this.syncMotion(); }
      if (event.key === " ") { event.preventDefault(); this.userPaused = !this.userPaused; this.syncMotion(); }
    });
    this.motion.addEventListener("change", () => this.syncMotion());
    document.addEventListener("visibilitychange", () => this.syncMotion());
    this.resizeObserver = new ResizeObserver(() => this.animate(this.offset()));
    this.resizeObserver.observe(this.viewport);
    this.syncMotion();
  }
  items() { return [...(this.track.firstElementChild?.children ?? [])]; }
  offset() { return this.cycle && this.animation ? ((Number(this.animation.currentTime) || 0) * SPEED / 1000) % this.cycle : 0; }
  seek(offset) { if (this.animation && this.cycle) this.animation.currentTime = ((offset % this.cycle + this.cycle) % this.cycle) / SPEED * 1000; }
  animate(offset = 0) {
    const group = this.track.firstElementChild;
    if (!group) return;
    this.animation?.cancel();
    while (this.track.children.length > 1) this.track.lastElementChild.remove();
    this.cycle = group.getBoundingClientRect().width;
    if (!this.cycle) return;
    const copies = Math.ceil(this.viewport.clientWidth / this.cycle) + 1;
    const fragment = document.createDocumentFragment();
    for (let i = 0; i < copies; i++) {
      const clone = group.cloneNode(true);
      clone.setAttribute("aria-hidden", "true");
      fragment.append(clone);
    }
    this.track.append(fragment);
    this.animation = this.track.animate([{transform: "translateX(0px)"}, {transform: `translateX(-${this.cycle}px)`}],
      {duration: this.cycle / SPEED * 1000, iterations: Infinity, easing: "linear"});
    this.seek(offset);
    this.syncMotion();
  }
  syncMotion() {
    const paused = this.userPaused || this.motion.matches || this.focused || this.hovered || document.hidden;
    if (this.animation) paused ? this.animation.pause() : this.animation.play();
    this.pauseButton.disabled = !this.cycle || this.motion.matches;
    this.previousButton.disabled = this.nextButton.disabled = !this.cycle;
    this.pauseButton.setAttribute("aria-pressed", String(this.userPaused || this.motion.matches));
    const label = this.motion.matches ? "Hareket azaltma tercihi etkin" : this.userPaused ? "Akışı sürdür" : "Akışı duraklat";
    this.pauseButton.setAttribute("aria-label", label);
    this.pauseButton.title = label;
    this.root.querySelector("#pause-icon").hidden = this.userPaused || this.motion.matches;
    this.root.querySelector("#play-icon").hidden = !(this.userPaused || this.motion.matches);
  }
  step(direction) {
    this.userPaused = true;
    const offset = this.offset();
    const positions = this.items().map(item => item.offsetLeft);
    const target = direction > 0 ? positions.find(p => p > offset + 1) ?? 0 : positions.findLast(p => p < offset - 1) ?? positions.at(-1);
    this.seek(target);
    this.syncMotion();
  }
  render(snapshot, changed) {
    if (changed || this.signature === null) {
      const offset = this.offset();
      const anchor = this.items().findLast(item => item.offsetLeft <= offset);
      const anchorName = anchor?.dataset.name;
      const within = anchor ? offset - anchor.offsetLeft : offset;
      const group = document.createElement("ul");
      group.className = "market-group";
      group.setAttribute("aria-label", "Piyasa değerleri");
      for (const row of snapshot.rows) {
        const item = document.createElement("li");
        item.className = "market-item";
        item.dataset.name = row.VERI1;
        const name = document.createElement("span");
        name.className = "market-name";
        name.textContent = row.VERI1;
        const quote = document.createElement("span");
        quote.className = `market-quote direction-${row.VERI4}`;
        const value = document.createElement("span");
        value.className = "market-value";
        value.textContent = formatNumber(row.VERI2);
        const change = document.createElement("span");
        change.className = `market-change direction-${row.VERI4}`;
        const symbol = document.createElement("span");
        symbol.className = "direction-symbol";
        symbol.setAttribute("aria-hidden", "true");
        symbol.textContent = DIRECTIONS[row.VERI4].symbol;
        const spoken = document.createElement("span");
        spoken.className = "sr-only";
        spoken.textContent = `${DIRECTIONS[row.VERI4].label}, değişim: `;
        change.append(spoken, symbol, document.createTextNode(formatNumber(row.VERI3)));
        quote.append(value, change);
        item.append(name, quote);
        group.append(item);
      }
      this.track.replaceChildren(group);
      this.empty.hidden = true;
      const replacement = this.items().find(item => item.dataset.name === anchorName);
      this.animate(replacement ? replacement.offsetLeft + within : offset);
      this.signature = snapshot.signature;
    }
    this.setStatus(`Toplama: ${snapshot.timestamp}`);
    this.root.querySelector("#collection").textContent = this.status.textContent;
    const format = new Intl.DateTimeFormat("tr-TR", {timeZone: "Europe/Istanbul", dateStyle: "short", timeStyle: "medium"});
    this.root.querySelector("#source-times").replaceChildren(...snapshot.rows.map(row => {
      const entry = document.createElement("li");
      entry.textContent = `${row.VERI1} · ${format.format(snapshot.times.get(row.SIRA))}`;
      return entry;
    }));
  }
  setStatus(message) { if (this.status.textContent !== message) this.status.textContent = message; }
  error(_error, lastGood) {
    if (lastGood) this.setStatus(`Son geçerli veri: ${lastGood.timestamp}`);
    else { this.setStatus("Veri bekleniyor"); this.empty.textContent = "Piyasa verilerine henüz ulaşılamıyor. Yeniden denenecek."; }
  }
}

if (new URLSearchParams(location.search).get("theme") === "dark") document.documentElement.dataset.theme = "dark";
const ticker = new MarketTicker();
const feed = new MarketFeed({environment: document.documentElement.dataset.environment, url: new URL("data/market.csv", document.baseURI),
  onData: (snapshot, changed) => ticker.render(snapshot, changed),
  onError: (error, lastGood) => ticker.error(error, lastGood)});
feed.start();
addEventListener("pagehide", () => feed.stop());
addEventListener("pageshow", () => feed.start());
