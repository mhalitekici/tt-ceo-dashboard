# Ticker teslim ve test raporu

Tarih: **20 Kasım 2026**, kullanıcı saat dilimi Europe/Moscow. Doğrulama ortamı yerel Windows, proje Python 3.13 sanal ortamı, Node v24.13.1 ve gerçek Chrome headless. Testler sentetik veriler ve geçici dizinlerle çalıştırıldı; gerçek Matriks isteği yapılmadı, ana output dosyaları değiştirilmedi.

## Sonuçlar

| Kontrol | Sonuç |
| --- | --- |
| Python publisher/contract/IIS hazırlama + mevcut collector regresyonu | **50 geçti** |
| Node CSV/formatlama/HTTP/polling | **17 geçti** |
| Gerçek Chrome frontend senaryoları | **11 geçti** |
| Git HEAD'deki eski testler, gözlemci eklenmeden önceki geçici kopya | **2 collection/import hatası** |
| Aynı eski testler, gözlemci eklendikten sonraki geçici kopya | **Aynı 2 collection/import hatası** |
| Gerçek IIS, kurumsal TLS ve MicroStrategy ortamı | **Uygulanmadı; VM kabulü gerekli** |

Komutlar proje kökünden:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pytest ticker_tests -q -p no:cacheprovider
node --test ticker_tests/frontend.test.mjs
node ticker_tests/browser.mjs # Playwright modülü ve Chrome yolu README'deki gibi sağlanır
.venv/Scripts/python.exe -B -X utf8 ticker_tests/check_legacy.py
```

`check_legacy.py` başarısız eski testlerin durumunu sıfır çıkışla gizlemez. Çalışma kopyasında silinmiş `tests/` dosyalarını geri yüklemek yerine Git HEAD'den geçici dizinlere çıkarır. İki karşılaştırmada da `tests/test_parser_processor.py` ve `tests/test_rtf_ampersand_regression.py`, mevcut `xml_parser.py` içinde artık bulunmayan `extract_xml_from_rtf` importunda durur. Bu eski paket için **regresyon yoktur/başarılıdır iddiası kurulamaz**. Güncel LIVE akışı yeni izole regresyon testleriyle ayrıca doğrulanmıştır.

## Kabul kriterleri karşılığı

| İstenen senaryo | Kanıt / kalan iş |
| --- | --- |
| Geçerli CSV yayınlanır | Üreticinin gerçek `main.run → write_snapshot → success audit` akışı mock HTTP ile üretilip makbuz/publisher sonuna kadar doğrulandı; örnek dosya baytları birebir korundu |
| SIRA sırası | Python, Node ve gerçek DOM kontrolü |
| HTML değiştirmeden yeni gösterge | Dinamik TÜFE satırı, gerçek Chrome dahil |
| TÜFE olmaması | Mevcut yedi göstergeli collector ve sentetik frontend |
| Bozuk/eksik veri reddi | Başlık, satır sonu, eksik alan, NaN/Infinity, tarih, karışık zaman, yinelenmiş sıra ve yön doğrulaması |
| Okunamayan kaynak | Sınırlı retry ve yayın baytlarının korunması |
| Eşzamanlı publisher/collector/audit | Windows'ta üç ayrı süreç kilit çakışma testi; kilit bırakılınca başarılı yayın |
| Windows dosya paylaşımı | Hem enjekte edilmiş geçici/kalıcı paylaşım hataları hem gerçek `CreateFileW` ile delete paylaşımını kapatan okuyucu; sınırlı deneme ve son sağlıklı dosyanın korunması |
| Audit kesinleşmeden yayın yok | Aynı dakika içinde CSV değişip makbuz değişmeyen çöküş penceresi reddedildi; makbuzsuz, hatalı audit ve tamamlanmamış log reddedildi |
| HTTP/CSV hatasında frontend korunur | Node lastGood ve Chrome mevcut DOM korunumu; ilk açılış hata mesajı |
| Animasyon devamlılığı | Gerçek Chrome döngü sınırında konum farkı <2px; güncellemede görünür konum farkı <3px; değişmeyen veride aynı DOM ve animasyon nesnesi |
| Gizli dosyalar IIS'ten erişilemez | Hazırlanan statik dosya listesi, uzantı allowlist'i ve CSP/MIME/SSL/cache XML otomatik kontrolü; gerçek IIS 403/404 testi VM'de yapılacak |
| MSTR iframe görünümü | Yerel farklı origin parent iframe, izinsiz origin CSP engeli ve 375/768/1440px genişlik × 80/96px yükseklik Chrome testi; gerçek MSTR kabulü VM'de yapılacak |
| Erişilebilirlik ve güvenli DOM | Klavye odağı/oklarla gezinme ve reduced-motion Chrome testi; CSV içindeki `<img onerror>` metin olarak gösterildi, element oluşmadı; dekoratif kopyalar aria-hidden |
| Sayı hassasiyeti | Türkçe gruplama ve 18 basamaklı ondalığın kayıpsız metin biçimlemesi |
| Toplayıcı korunur | Varsayılan gözlemcisiz akış, audit hatasında rollback, XML hatasında son CSV, makbuz hatasında başarılı collector korunumu, ticker config hatasında toplamanın sürmesi |
| Windows başlatıcıları | İki BAT dosyası boşluk içeren izole yoldan ve başka çalışma dizininden gerçek CMD ile çalıştırıldı; eksik venv çıkışı `2`, veri toplama başlatılmadı |

## Değiştirilen / eklenen dosyalar

Mevcut dosyalardan bu görev kapsamında yalnızca **`main.py`** değiştirildi: `Callable` importu, keyword-only isteğe bağlı `on_committed` parametresi ve başarıdan sonra mevcut kilit altında hata yalıtılmış çağrı. Veri toplama/dönüşüm/doğrulama, ana CSV/operasyon log kolonları ve mevcut `run.bat` değişmedi.

Eklenenler:

```text
ticker/__init__.py
ticker/.gitignore
ticker/README.md
ticker/contract.py
ticker/publisher.py
ticker/collect.py
ticker/prepare_site.py
ticker/publisher.example.json
ticker/run_publisher.bat
ticker/run_collect_and_confirm.bat
ticker/web/index.html
ticker/web/ticker.css
ticker/web/market-data.js
ticker/web/ticker.js
ticker/web/web.config
ticker/web/data/.gitkeep
ticker/docs/WINDOWS_IIS.md
ticker/docs/TEST_REPORT.md
ticker_tests/conftest.py
ticker_tests/test_publisher.py
ticker_tests/test_collector_regression.py
ticker_tests/test_iis.py
ticker_tests/test_launchers.py
ticker_tests/frontend.test.mjs
ticker_tests/browser.mjs
ticker_tests/check_legacy.py
```

Önceden mevcut Git değişiklikleri/silmeleri kullanıcıya aittir; bu teslimat bunları geri almadı. `ticker/publisher.json`, gerçek makbuz, log ve yayın CSV'si Git'e eklenmez. `tt_ceo_ticker_preview.html` görsel referans olarak incelendi ve değiştirilmedi. Gerçek kaynak CSV bulunmadığından doğrulama üreticinin sözleşmesi ve sentetik verilerle yapıldı; haber veya sahte üretim verisi eklenmedi.

## Açık riskler ve işletim koşulları

1. İlk yayın için yeni collector başlatıcısıyla üretilmiş makbuz gerekir. Makbuz/audit/hash protokolünü atlayan zaman damgası kestirimi yoktur. Gerçek collector görev eylemi bu teslimatta değiştirilmedi.
2. Domain, sertifika, MSTR origin listesi, IIS bölüm delegasyonu, app pool hesabı ve minimum NTFS izinleri hedef VM'de tamamlanmalıdır. Kaynak makbuz/log dizinleri web dışında kalmalıdır.
3. Mevcut producer yapılandırması `daily_percent`, `doviz/borsa` ile sınırlıdır. Frontend/publisher gelecekteki sözleşmeye uyan TÜFE satırlarını kabul eder; gerçek TÜFE kaynağını üreticiye ekleme bu işin kapsamında değildir.
4. Bir gösterge güncelleme sırasında kaldırılır veya çok farklı uzunlukta yeni adlar eklenirse tam piksel devamlılığı korunamayabilir. Mevcut gösterge korunuyorsa konumu eşleştirilir; genel akış sürer.
5. OS byte lock ve `os.replace` yerel Windows dosya sisteminde test edildi. Ağ dosya sistemi ve kurumsal antivirüsün kalıcı engeli ayrıca kabul gerektirir; kilitli dosya durumunda eski veri tutulur.
6. Statik arayüz son veri zamanını gösterir. Veri yaşı alarmı, veri toplama SLA'sı ve tatil/piyasa kapanış politikası eklenmedi. Publisher ve tarayıcının ayrı 60sn periyotları yeni üretici snapshot'ını normal koşullarda yaklaşık iki periyot içinde görünür kılabilir.
7. Eski test paketi mevcut LIVE-only kodla uyumsuzdur. Mevcut çalışma ağacını yeniden yapılandırmadan tam eski regresyon güvencesi verilemez; güncel akış için yeni izole testler geçmiştir.

Hedef VM dağıtımı ve gerçek MSTR kabul listesi [Windows IIS kılavuzunda](WINDOWS_IIS.md) bulunmaktadır.
