# Türk Telekom misafir karşılama ekranı

Türk Telekom Genel Merkezi için tasarlanan ekranda abonelik, fiber altyapı, teknoloji ve kurumsal miras dört ayrı bölümde yer alır. 13 içerik depo kökündeki `Yeni_KPIlar.csv` dosyasından derlenir. Uygulama [seçilen ImageGen konseptini](research/final-concepts/a-secilen-referans.png) temel alır.

**Doğrudan açmak için [ziyaretci-ekrani.html](ziyaretci-ekrani.html) dosyasına çift tıklayın.** Tek dosyalı sürüm, fontları, görselleri ve animasyonu kendi içinde taşır. İnternet bağlantısı veya yerel sunucu gerektirmez.

## Çalıştırma

Kaynakları derlemek ve yerel HTTP önizlemesini açmak için Node.js 22+ ve Python 3 kullanılır. Tarayıcı testleri varsayılan olarak yerel Google Chrome’u açar.

```powershell
cd visitor-screen
npm.cmd run dev
```

Ekran `http://127.0.0.1:4173/` adresinde açılır. `dev`, başlatırken üretim dosyalarını oluşturur. Kaynak dosyalarını düzenledikten sonra `npm run build` çalıştırıp tarayıcıyı yenileyin.

| Komut | Sonuç |
| --- | --- |
| `npm run build` | Kaynak CSV’yi doğrular ve `dist/` paketini ve tek dosyalı HTML’yi üretir. |
| `npm run preview` | Üretilen klasörü Python HTTP sunucusunda açar. |
| `npm test` | Veri, yerleşim, hareket, erişilebilirlik ve çevrimdışı çalışma kontrollerini çalıştırır. |
| `npm run screenshots` | Beş hedef çözünürlükte PNG üretir. |
| `npm run test:soak` | Gerçek zamanlı 600 saniyelik çalışma testi ve zamanlı kareleri üretir. |

## Gösterim

| Adres veya ayar | Davranış |
| --- | --- |
| `/` | KPI’lar açılışta gerçek değerlerine kadar sayar. Marka renkleri, fiber haritası, teknoloji akışı ve alt bant döngüde hareket eder. |
| `/?motion=static` veya `/statik.html` | Tamamen statik sahne. `statik.html` JavaScript yüklemez. |
| `/?motion=paused` | Geliştirme sırasında sürekli animasyonları başlangıçta duraklatır. |
| İşletim sisteminde azaltılmış hareket | Başlıklar ve KPI’lar doğrudan sabit durumda gösterilir. |

Sayfa arka plana alındığında animasyonlar duraklar. Harita sınırları sadeleştirilerek kullanıldı. Işık yolları temsili. [OpenStreetMap katkıcıları](https://www.openstreetmap.org/copyright) · [geoBoundaries TUR ADM1](https://www.geoboundaries.org/api/current/gbOpen/TUR/ADM1/) · [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/)

Üretim dağıtımı için [statik klasörü](dist/) veya [ZIP paketini](tt-visitor-screen-iis.zip) kullanın. Kiosk ve IIS ayarları [yayın kılavuzunda](docs/WINDOWS_IIS_DEPLOYMENT.md) yer alır.

## Dosyalar

- `src/components/` dört bağımsız içerik bileşenini ve ekran kabuğunu içerir.
- `src/data/kpis.js` CSV kayıtlarını kimlik, kategori, değer ve açıklama alanlarına eşler.
- `src/styles/` tasarım token’larını, yerleşimi, bileşenleri ve hareketi tanımlar.
- `assets/` logo, fontlar, SVG ikonlar, fiber ve teknoloji görselleri ile yerel GSAP dosyalarını içerir.
- `dist/` HTML, uygulama varlıkları, veri modelinin JSON çıktısı ve IIS ayarlarını içerir.
- [Araştırma](docs/DESIGN_RESEARCH.md), [konseptler](docs/CREATIVE_DIRECTION.md), [tasarım sistemi](docs/DESIGN_SYSTEM.md), [veri eşleme](docs/DATA_MAPPING.md), [test raporu](docs/TEST_REPORT.md), [Strategy uyarlaması](docs/MSTR_IMPLEMENTATION_GUIDE.md) ve [beceri raporu](docs/SKILLS_REPORT.md) uygulama kararlarını kaydeder.

## Ekran görüntüleri

[Chrome · 1920 × 1080](screenshots/1920x1080.png)
