import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readKpis } from '../src/data/kpis.js';

const csv = await readFile(new URL('../../Yeni_KPIlar.csv', import.meta.url));
const text = new TextDecoder('windows-1254', { fatal: true }).decode(csv);
const expected = {
  total: [57_200_000, '57,2', 'milyon'],
  mobile: [32_200_000, '32,2', 'milyon'],
  broadband: [15_400_000, '15,4', 'milyon'],
  'fast-internet': [14_400_000, '14,4', 'milyon'],
  'fixed-access': [17_300_000, '17,3', 'milyon'],
  tv: [2_900_000, '2,9', 'milyon'],
  'fiber-length': [550_000, '550', 'bin km'],
  'fiber-homes': [34_400_000, '34,4', 'milyon'],
  'fiber-international': [49_500, '49,5', 'bin km'],
  'first-tv': [null, null, null],
  'first-bundle': [null, null, null],
  heritage: [180, '180', 'yıl'],
  workforce: [31_076, '31.076', 'çalışan']
};

test('Windows-1254 ve UTF-8, başlıksız 13 kayıt ve kaynak sırası', async () => {
  assert.equal(text.trim().split(/\r?\n/u).length, 13);
  const kpis = readKpis(csv);
  assert.deepEqual(readKpis(new TextEncoder().encode('\ufeff' + text)), kpis);
  assert.equal(Object.keys(kpis).length, 13);
  assert.deepEqual(JSON.parse(await readFile(new URL('../dist/data/kpis.json', import.meta.url), 'utf8')), kpis);
  for (const [id, [value, displayValue, unit]] of Object.entries(expected)) {
    assert.deepEqual([kpis[id].value, kpis[id].displayValue, kpis[id].unit], [value, displayValue, unit], id);
  }
  assert.equal(kpis.workforce.details.cities, '81');
  assert.equal(kpis['fiber-international'].details.regions, 'Orta ve Doğu Avrupa, Türkiye, Orta Doğu ve Kafkaslar');
  assert.equal(kpis['first-tv'].details.platforms, 'Web TV ve IP TV');
  assert.equal(kpis['first-bundle'].details.services, 'Sabit Telefon, Mobil, TV ve Genişbant');
  assert.deepEqual(Object.values(kpis).map(kpi => kpi.source.row), Array.from({ length: 13 }, (_, i) => i + 1));
  assert.ok(Object.values(kpis).every(kpi => kpi.date === undefined));
});

test('değer değişiklikleri yeniden derlenir ve geçersiz kaynak yayımlanamaz', () => {
  assert.equal(readKpis(Buffer.from(text.replace('57,2', '60,3'))).total.value, 60_300_000);
  const lines = text.trim().split(/\r?\n/u);
  assert.throws(() => readKpis(Buffer.from(lines.slice(1).join('\n'))), /Eksik KPI/u);
  assert.throws(() => readKpis(Buffer.from([...lines, lines[0]].join('\n'))), /14\. satır/u);
  assert.throws(() => readKpis(Buffer.from(text.replace('14,4 M', '14;4 M'))), /1\. satır/u);
});
