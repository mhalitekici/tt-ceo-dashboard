# Strategy ONE uyarlama kılavuzu

Işığın Rotası’nın dört bölümü bağımsız HTML üreticileri olarak `src/components/` altında yer alır. Aynı bölümler statik `dist/statik.html` içinde çalışır. Dağıtım hedefindeki Strategy ONE sürümü, Workstation/Web istemcisi ve güvenlik ayarları bilinmiyor. Aşağıdaki eşleme bir uygulama yoludur.

## Bileşen eşlemesi

| Bölüm | Veri anahtarları | Yerleşik uygulama | Özel yaklaşım |
| --- | --- | --- | --- |
| Abonelik | `total`, `mobile`, `broadband`, `fast-internet`, `fixed-access`, `tv` | Birincil toplam için KPI görselleştirmesi, beş alt değer için metrik veya metin alanları | Tipografik ölçek, ikonlar ve diyagonal yüzey için HTML Container veya görselleştirme eklentisi |
| Fiber altyapı | `fiber-length`, `fiber-homes`, `fiber-international` | Üç KPI. Uluslararası kapsam ayrı açıklama alanı | Makro görseli, kapsam bandı ve optik SVG hareketi için HTML veya özel görselleştirme |
| Teknoloji öncülüğü | `first-tv`, `first-bundle` | İki ayrı metin alanı veya satır tabanlı metin görselleştirmesi | 24 × 24 ikonlar ve vurgulu satırlar için HTML |
| Kurumsal | `heritage`, `workforce`, `workforce.details.cities` | İki KPI ve il sayısı için ayrı açıklama | Kobalt blok ve iki tipografik ölçek için HTML veya özel görselleştirme |
| Marka ve alt bant | Logo, marka mesajı ve mevcut KPI’lar | Statik başlık ve metin | HTML içinde isteğe bağlı kayan bant ve hareket kontrolü |

Strategy’de metrikleri `id` ile bağlayın. Kaynaktaki tam sayıyı `value` alanından alın ve ayrı ölçekli etiketi `displayValue` ve `unit` ile sunun. 57,2 milyon doğrudan `total` kaydına bağlanır. İki fiber uzunluğu ayrı metrik olarak kalır. Kaynak ve alanlar için [veri eşleme](DATA_MAPPING.md), renk ve ölçekler için [tasarım sistemi](DESIGN_SYSTEM.md) kullanılır.

## Uygulama yolları

### Yerleşik dashboard

KPI görselleştirmelerini ve metin alanlarını düzen içinde yeniden kurun. Metrik biçimini ve Türkçe ondalık/binlik ayıracı hedef Workstation ortamında kontrol edin. Kurumsal logo ve ikonları kurumun onaylı varlık yönetimine aktarın. Bu yol tüm temel içerikleri ve statik gösterimi korur. [Strategy Iconic KPI biçim paneli](https://www2.strategy.com/producthelp/Current/Workstation/en-us/content/format_panel_iconic_kpi.htm)

### İç IIS üzerinde çalışan sayfayı iFrame ile gömme

Dashboard’un HTML Container bileşeninde iFrame’i seçip kurum içi HTTPS yolunu girin. Tam vitrin ölçüsü için 16:9’a yakın alan ayırın. Animasyonlu URL, `?motion=static` ve `statik.html` yollarını hedef tarayıcıda ayrı ayrı açın. IIS `frame-ancestors` ve Strategy’nin `frame-src`, izin listesi ve HTTPS politikaları bu kökene izin vermelidir. Dahili portalın kimlik doğrulaması varsa iframe oturum davranışını da sınayın. [Strategy HTML Container](https://www2.strategy.com/producthelp/current/workstation/en-us/Content/Adding_HTML_Containers.htm)

### Sürüm uyumlu özel görselleştirme

Filtre, veri güncellemesi veya Strategy veri kümeleri doğrudan bileşenleri besleyecekse görselleştirme SDK’sında bir veri adaptörü yazın. Bölümleri tekil `id` anahtarlarıyla besleyip veri eksik olduğunda mevcut statik çıktıyı yedek olarak kullanın. Özel HTML ve JavaScript izinlerini yönetici ile doğrulayın. Paket biçimi ve kayıt yöntemi, kullanılan sürüme göre Strategy belgeleriyle doğrulanır. [Özel görselleştirmeleri içe aktarma](https://www2.strategy.com/producthelp/Current/workstation/en-us/Content/Importing_custom_visualizations.htm) · [Özel HTML ve JavaScript güvenlik ayarı](https://www2.strategy.com/producthelp/current/SystemAdmin/WebHelp/Lang_1033/content/disallow_custom_html.htm)

## Varlıklar ve kabul

`tokens.css` merkezi renk, yazı, boşluk ve yarıçap değerlerini içerir. `assets/icons/icons.svg` simgeleri sembol kimliğine göre taşınabilir. `assets/icons/fiber-signal.svg` ayrı rota katmanıdır. `statik.html` dört bölümün animasyonsuz ve bağımsız uygulama referansıdır.

Hedef ortam kabulünde 13 içeriği [veri tablosuna](DATA_MAPPING.md) karşı doğrulayın. Aynı kontrolde Türkçe fontları, ekran ölçüsünü, iframe izinlerini, azaltılmış hareketi ve 10 dakikalık gösterimi ölçün. Bu teslimat yerel HTML uygulaması ve uyarlama referansıdır.
