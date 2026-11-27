import { basename } from 'node:path';
import { createHash } from 'node:crypto';
import { cp, mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { readKpis } from '../src/data/kpis.js';
import { motionFiles, screen } from '../src/components/screen.js';

const root = new URL('../', import.meta.url);
const dist = new URL('dist/', root);
const input = process.env.KPI_CSV || new URL('../Yeni_KPIlar.csv', root);
const inputName = basename(typeof input === 'string' ? input : fileURLToPath(input));
const readLocal = (path, encoding) => readFile(new URL(path, root), encoding);

const [csv, iconSprite, signal] = await Promise.all([
  readFile(input),
  readLocal('assets/icons/icons.svg', 'utf8'),
  readLocal('assets/icons/fiber-signal.svg', 'utf8')
]);
const kpis = readKpis(csv, inputName);
const symbols = iconSprite.trim().replace(/^<svg[^>]*>|<\/svg>$/gu, '');
const options = { symbols, signal: signal.trim() };
const html = screen(kpis, { ...options, staticPage: false });
const staticHtml = screen(kpis, { ...options, staticPage: true });
const localAssets = {
  'logos/turk-telekom.svg': 'image/svg+xml',
  'logos/favicon.svg': 'image/svg+xml',
  'images/fiber-exhibit.webp': 'image/webp',
  'images/media-exhibit.webp': 'image/webp',
  'icons/channel-badge.svg': 'image/svg+xml',
  'fonts/manrope-latin.woff2': 'font/woff2',
  'fonts/manrope-latin-ext.woff2': 'font/woff2'
};
const embedded = Object.fromEntries(await Promise.all(Object.entries(localAssets).map(async ([path, mime]) => [
  path, `data:${mime};base64,${(await readLocal(`assets/${path}`)).toString('base64')}`
])));
const normalize = text => text.replace(/\r\n?/gu, '\n');
const cssFiles = ['tokens', 'layout', 'components', 'animations'];
const css = normalize((await Promise.all(cssFiles.map(name => readLocal(`src/styles/${name}.css`, 'utf8')))).join('\n'))
  .replace(/\.\.\/assets\/([^"]+)/gu, (_, path) => embedded[path]);
const script = normalize((await Promise.all(motionFiles.map(file =>
  readLocal(file === './motion.js' ? 'src/motion.js' : file, 'utf8')
))).join('\n;\n')).replace(/^[ \t]*\/\/# sourceMappingURL=.*$/gmu, '');
const hash = content => `'sha256-${createHash('sha256').update(content).digest('base64')}'`;
const portable = html
  .replace(/  <link rel="preload"[^\n]+\n/gu, '')
  .replace(/(?:  <link rel="stylesheet"[^\n]+\n)+/u, () => `  <style>${css}</style>\n`)
  .replace(/  <script defer src="[^"]+"><\/script>\n/gu, '')
  .replace(/<\/body>/u, () => `  <script>${script}</script>\n</body>`)
  .replace(/\.\/assets\/([a-z0-9/._-]+)/giu, (_, path) => embedded[path])
  .replace("script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'",
    `script-src ${hash(script)}; style-src ${hash(css)}; img-src data:; font-src data:`);

await mkdir(new URL('data/', dist), { recursive: true });
await Promise.all([
  cp(new URL('assets/', root), new URL('assets/', dist), { recursive: true }),
  cp(new URL('src/styles/', root), new URL('styles/', dist), { recursive: true }),
  cp(new URL('src/motion.js', root), new URL('motion.js', dist)),
  cp(new URL('deploy/web.config', root), new URL('web.config', dist)),
  writeFile(new URL('data/kpis.json', dist), JSON.stringify(kpis, null, 2) + '\n')
]);
await Promise.all([
  writeFile(new URL('index.html', dist), html),
  writeFile(new URL('statik.html', dist), staticHtml),
  writeFile(new URL('ziyaretci-ekrani.html', root), portable)
]);
console.log(`${Object.keys(kpis).length} KPI · ${fileURLToPath(dist)}`);
