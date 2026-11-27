const categories = Object.freeze({
  'ABONELİK': 'abonelik',
  'FİBER ALTYAPI': 'fiber',
  'TEKNOLOJİ': 'teknoloji',
  'KURUMSAL': 'kurumsal'
});

const number = /(?<display>\d+(?:,\d+)?)/u.source;
const specs = [
  { id: 'total', category: 'abonelik', pattern: /^Toplam (?<display>\d+(?:,\d+)?) Milyon aboneye hizmet ediyoruz$/u,
    unit: 'milyon', title: 'Hizmet verdiğimiz toplam abone' },
  { id: 'mobile', category: 'abonelik', pattern: new RegExp(`^${number} M Mobil Abonesi$`, 'u'),
    unit: 'milyon', title: 'Mobil abonesi' },
  { id: 'broadband', category: 'abonelik', pattern: new RegExp(`^${number} M Sabit Genişbant Abonesi$`, 'u'),
    unit: 'milyon', title: 'Sabit genişbant abonesi' },
  { id: 'fast-internet', category: 'abonelik', pattern: new RegExp(`^${number} M Yüksek Hızlı Fibernet ve Hipernet Abonesi$`, 'u'),
    unit: 'milyon', title: 'Yüksek hızlı Fibernet ve Hipernet abonesi' },
  { id: 'fixed-access', category: 'abonelik', pattern: new RegExp(`^${number} M Sabit Erişim Hattı$`, 'u'),
    unit: 'milyon', title: 'Sabit erişim hattı' },
  { id: 'tv', category: 'abonelik', pattern: new RegExp(`^${number} M TV ve Tivibu Go Abonesi$`, 'u'),
    unit: 'milyon', title: 'TV ve Tivibu Go abonesi' },
  { id: 'fiber-length', category: 'fiber', pattern: new RegExp(`^${number} bin km Fiber Altyapısına Sahip$`, 'u'),
    unit: 'bin km', title: 'Fiber altyapı uzunluğu' },
  { id: 'fiber-homes', category: 'fiber', pattern: new RegExp(`^${number} M Fiber Hane Kapsaması$`, 'u'),
    unit: 'milyon', title: 'Fiber hane kapsaması' },
  { id: 'fiber-international', category: 'fiber',
    pattern: /^TT'nin (?<regions>.+) bölgelerinde yaklaşık (?<display>\d+(?:,\d+)?) bin km Fiber Ağ$/u,
    unit: 'bin km', title: 'Uluslararası fiber ağı' },
  { id: 'first-tv', category: 'teknoloji', pattern: /^Türkiye'nin ilk (?<platforms>Web TV ve IP TV) Uygulaması$/u,
    title: 'Web TV ve IP TV öncülüğü' },
  { id: 'first-bundle', category: 'teknoloji',
    pattern: /^Türkiye'nin (?<services>Sabit Telefon, Mobil, TV ve Genişbant) Ürünlerini Bir Arada Sunan İlk Şirketi$/u,
    title: 'Bir arada sunulan hizmetler' },
  { id: 'heritage', category: 'kurumsal', pattern: /^(?<display>\d+) yılı Aşan Kurumsal Miras$/u,
    unit: 'yıl', title: 'Yılı aşan kurumsal miras' },
  { id: 'workforce', category: 'kurumsal',
    pattern: /^(?<cities>\d+) İlde (?<display>\d{1,3}(?:\.\d{3})*) Çalışan Sayısı ile Türkiye'nin En Büyük İş verenlerinden Biri$/u,
    unit: 'çalışan', title: 'Türkiye’nin en büyük işverenlerinden biri' }
];

const multipliers = { milyon: 1_000_000, 'bin km': 1_000 };

function decodeCsv(bytes) {
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder('windows-1254', { fatal: true }).decode(bytes);
  }
}

function parseValue(display, unit) {
  if (display === undefined) return null;
  const number = Number(display.replaceAll('.', '').replace(',', '.'));
  return Math.round(number * (multipliers[unit] ?? 1));
}

export function readKpis(bytes, file = 'Yeni_KPIlar.csv') {
  const rows = decodeCsv(bytes).trim().split(/\r\n|\r|\n/u);
  const records = new Map();
  for (const [index, row] of rows.entries()) {
    const [description, rawCategory, ...unexpected] = row.split(';').map(field => field.trim());
    const category = categories[rawCategory];
    const spec = specs.find(item => item.category === category && item.pattern.test(description));
    if (!spec || unexpected.length > 0 || records.has(spec.id)) {
      throw new Error(`${file} dosyasındaki ${index + 1}. satır beklenen KPI biçimine uymuyor.`);
    }
    const { display, ...details } = description.match(spec.pattern).groups;
    records.set(spec.id, {
      id: spec.id,
      category,
      value: parseValue(display, spec.unit),
      displayValue: display ?? null,
      unit: spec.unit ?? null,
      title: spec.title,
      description,
      details,
      source: { file, row: index + 1 }
    });
  }
  const missing = specs.filter(spec => !records.has(spec.id));
  if (missing.length) throw new Error(`Eksik KPI: ${missing.map(spec => spec.id).join(', ')}`);
  return Object.fromEntries(records);
}
