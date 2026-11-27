# Veri eşleme

`Yeni_KPIlar.csv`, depo kökündeki başlıksız 13 satırlık kaynak. Kayıtlar iki alandan oluşur. Ayraç noktalı virgül, kaynak kodlaması Windows-1254’tür. Derleyici önce UTF-8’i, ardından Windows-1254’ü dener ve ondalık virgülü metrik gösteriminde korur.

| CSV satırı | Kimlik | Kategori | Kaynak gösterimi | Normalize değer ve kapsam |
| ---: | --- | --- | --- | --- |
| 1 | `fast-internet` | Abonelik | 14,4 milyon | 14.400.000 yüksek hızlı Fibernet ve Hipernet abonesi |
| 2 | `broadband` | Abonelik | 15,4 milyon | 15.400.000 sabit genişbant abonesi |
| 3 | `fixed-access` | Abonelik | 17,3 milyon | 17.300.000 sabit erişim hattı |
| 4 | `tv` | Abonelik | 2,9 milyon | 2.900.000 TV ve Tivibu Go abonesi |
| 5 | `mobile` | Abonelik | 32,2 milyon | 32.200.000 mobil abonesi |
| 6 | `total` | Abonelik | 57,2 milyon | Kaynak toplamı, 57.200.000 abone |
| 7 | `fiber-homes` | Fiber | 34,4 milyon | Fiber hane kapsaması 34.400.000 |
| 8 | `fiber-international` | Fiber | ≈ 49,5 bin km | Yaklaşık 49.500 km. Orta ve Doğu Avrupa, Türkiye, Orta Doğu ve Kafkaslar |
| 9 | `fiber-length` | Fiber | 550 bin km | 550.000 km fiber altyapı |
| 10 | `first-tv` | Teknoloji | Metin | Türkiye’nin ilk Web TV ve IP TV uygulaması |
| 11 | `first-bundle` | Teknoloji | Metin | Türkiye’de sabit telefon, mobil, TV ve genişbant ürünlerini bir arada sunan ilk şirket |
| 12 | `heritage` | Kurumsal | 180 yılı aşan | Kurumsal miras için kaynaktaki eşik, 180 yıl |
| 13 | `workforce` | Kurumsal | 31.076 çalışan | 31.076 çalışan, 81 il, Türkiye’nin en büyük işverenlerinden biri |

Abonelik kapsamları birbiriyle örtüşebilir. Toplam abone ayrı kayıttan gelir. Fiber uzunluğu ve uluslararası ağ kendi kapsamlarında gösterilir. Yaklaşıklık görselde `≈`, erişilebilir metinde “Yaklaşık” olarak okunur.

## Model

`src/data/kpis.js`, içeriği kimlik anahtarlı bir nesneye çevirir. `dist/data/kpis.json` aynı nesnenin UTF-8 çıktısıdır.

| Alan | Anlam |
| --- | --- |
| `id`, `category` | Sabit kimlik ve kategori anahtarı. |
| `value` | Tam birim cinsinden sayı. Teknoloji kayıtlarında `null`. |
| `displayValue`, `unit` | Türkçe sayı metni ve ayrı birim. Teknoloji kayıtlarında `null`. |
| `title`, `description` | Ekran etiketi ve kaynağın tam açıklaması. |
| `details` | Bölge listesi, teknoloji ifadeleri veya il sayısı gibi tamamlayıcı alanlar. |
| `source.file`, `source.row` | Kaynak dosya adı ve bir tabanlı satır numarası. |
| `date` | Gelecekteki veri sağlayıcılarının ekleyebileceği opsiyonel ISO tarih alanı. Mevcut dosyada tarih bilgisi bulunmadığından çıktı bu alanı içermez. |

## Güncelleme

Kaynak değerleri güncellendiğinde `npm run build` komutuyla sayfaları ve JSON’u birlikte üretin. Farklı bir yerel dosyayı aynı şemayla denemek için `KPI_CSV` ortam değişkenine dosya yolunu verin. Tekrarlanan, eksik, yeni biçimli veya tanınmayan kayıtlar derlemeyi durdurur. Yeni iş anlamı taşıyan satırlarda önce eşleme kuralını ve beklenen testi güncelleyin.

İlk kaynak incelemesinde SHA-256 parmak izi `a8ff45fa93e9c9e5d75c0edafe15df40e45e46b2331189cffa6e0787276e82de` idi.
