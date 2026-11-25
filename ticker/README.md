# Türk Telekom dinamik ticker

Framework ve ek API sunucusu kullanmayan statik IIS modülü. Ana CSV/log sözleşmesi korunur. Publisher ana dosyaları yalnızca okur; web köküne yalnızca doğrulanmış bir CSV kopyası yazar.

Kurulum: [Windows VM ve IIS kılavuzu](docs/WINDOWS_IIS.md). Doğrulama: [test ve teslim raporu](docs/TEST_REPORT.md).

## Mevcut projede doğrulananlar

- Çalışma kopyasında `output/` yalnızca `.gitkeep` içeriyordu. Gerçek `borsa_data_output.csv` ve `operation_log.csv` sağlanmamıştı; gerçek vendor verisi doğrulaması yapıldığı iddia edilmez.
- `tt_ceo_ticker_preview.html` incelendi. Saydam zemin, yan yana isim/değer, altta küçük değişim, üçgen oklar, yeşil/kırmızı/mavi yön renkleri, 35px aralık ve 60px/sn akış referans alındı. Yeşil okunabilirlik için koyulaştırıldı. Sabit haberler, sahte TÜFE anlamları ve Bağlı Ortaklık satırı aktarılmadı. Referans dosya değiştirilmedi.
- `processor.DATA_COLUMNS` sekiz kolonu tanımlar. `storage.write_snapshot` UTF-8 BOM, virgül, standart tırnaklama, CRLF, noktalı ondalık ve `Europe/Istanbul` için `GG/AA/YYYY SS:DD` zamanını yazar.
- Mevcut yönler `up/down/stable`; ticker ayrıca büyük harfi kabul eder. Üreticinin fiyatı pozitif, değişimi sonlu sayı olarak doğrulaması ve yuvarlama davranışı korunur.
- `main.run`, `output/.run.lock` kilidini veri toplama, CSV değiştirme, başarı logu ve hata geri dönüşü boyunca tutar. Operasyon logu ayrıca `operation_log.csv.lock` ile korunur. Kilit dosyasının bulunması aktif kilit anlamına gelmez.
- Başarı kaydı, `storage.write_snapshot` içindeki callback ile `flush/fsync` edilerek eklenir. Audit başarısızsa önceki CSV geri alınır. Başlangıç zamanı ve CSV zamanı farklı anlarda alınır; ikisi de dakika hassasiyetindedir.
- Çalışma kopyasında mevcut test dizini silinmişti. Git HEAD'deki eski RTF/test-mode testleri mevcut LIVE-only arayüzünden daha eskidir; ayrıntı test raporundadır. Kullanıcının önceki değişiklikleri ve silmeleri korunmuştur.

## Mimari ve başarı garantisi

```text
Matriks → mevcut main.run → ana CSV + fsync edilmiş başarı kaydı
                              ↓ aynı .run.lock altında on_committed
                    özel state/commit.json (run_id + SHA-256)
                              ↓
60 sn Publisher → kendi kilidi → üretici kilidi → operasyon kilidi
               → CSV + makbuz + başarı kaydını doğrula
               → web/data/.ticker-*.tmp → doğrula + fsync → os.replace
                              ↓
                     IIS HTTPS statik dosyalar
                              ↓
                 MSTR iframe → 60 sn CSV kontrolü
```

**Makbuz neden gerekli?** Yalnızca üretici kilidini almak, halen çalışan üreticiyi engeller. Süreç `os.replace` sonrasında, başarı logu öncesinde öldürülürse kilit işletim sistemi tarafından bırakılır ve diskte kesinleşmemiş CSV kalabilir. CSV'de `run_id/hash` yoktur; dakika zamanı ve satır sayısı özellikle aynı dakika içindeki iki çalışmayı güvenilir biçimde ayıramaz. Dosya değiştirilme zamanı da başarı kanıtı değildir.

Bu nedenle `main.py` içindeki tek ek, varsayılanı `None` olan `on_committed` gözlemcisidir. Başarı logu diske kesinleştikten ve `write_snapshot` döndükten sonra, `.run.lock` bırakılmadan çağrılır. Gözlemci hatası başarılı toplayıcı sonucunu veya ana CSV'yi geri almaz. Normal `main.py` ve `run.bat` gözlemcisiz çalışmaya devam eder.

Yeni `ticker.collect` başlatıcısı bu gözlemciyle atomik makbuz oluşturur. Publisher makbuzdaki **tam CSV baytlarının SHA-256** değeri, satır sayısı, CSV zamanı ve operasyon logundaki aynı `run_id` için tek `LIVE/success/OK` kaydını kontrol eder. Daha sonraki başarısız denemeler son sağlıklı snapshot'ın yayınlanmasını engellemez. Log tamamlanmamışsa yayın reddedilir. Güvenlik sınırı yerel NTFS ACL'leri ve mevcut üreticinin kilit protokolüdür; makbuz dijital imza değildir.

**Etkinleştirme koşulu:** Collector görevinin eylemi `ticker/run_collect_and_confirm.bat` üzerinden çalıştırılmalı ve ilk yeni başarılı çalışmanın makbuzu oluşmalıdır. Eski dosyaya zaman damgası tahminiyle makbuz üretilmez. Makbuzsuz veya sonradan değiştirilmiş yeni CSV yayınlanmaz. Makbuz aynı başarılı baytları gösteriyorsa içerik halen onaylıdır. Publisher ve toplayıcı aynı yerel NTFS disk protokolünü kullanmalıdır; SMB/NFS paylaşımı için bu garanti test edilmemiştir.

## Dosya düzeni

```text
main.py                         # isteğe bağlı başarı sonrası gözlemci
ticker/
  contract.py                   # bağımsız, gösterge adından bağımsız doğrulama
  publisher.py                  # tek seferlik salt okunur kaynak / atomik yayın
  collect.py                    # mevcut toplayıcı + makbuz başlatıcısı
  prepare_site.py               # statik dosya listesi ve origin CSP hazırlama
  publisher.example.json        # göreli yollar; gizli/domain bilgisi içermez
  run_publisher.bat
  run_collect_and_confirm.bat
  web/                          # IIS'e sunulabilecek TEK alt dizin
    index.html
    ticker.css
    market-data.js
    ticker.js
    web.config
    data/market.csv             # yalnızca publisher tarafından oluşturulur
  state/commit.json             # web dışında; çalışma sırasında oluşur
  state/publisher.lock
  logs/publisher.jsonl          # web dışında; rotasyonlu operasyon kayıtları
  docs/
ticker_tests/                   # izole Python, Node ve Chrome testleri
```

Üretimde `web_root` için proje dışındaki ayrı IIS fiziksel dizini önerilir. `state`, `logs`, `output`, Python kaynakları ve `config.txt/conf.txt` web köküne kopyalanmaz. `prepare_site` yalnızca beş statik dosyayı ve boş `data` dizinini hazırlar; veri, Python veya özel yapılandırma taşımaz. IIS/sistem ayarlarını değiştirmez.

## Çalıştırma

Mevcut proje kökünden, Python 3.13+ sanal ortamıyla çalıştırın. Publisher için yeni Python bağımlılığı yoktur; mevcut `requirements.txt` yeterlidir.

```powershell
Copy-Item -LiteralPath ticker/publisher.example.json -Destination ticker/publisher.json
# publisher.json içindeki dört dizini hedef ortama göre düzenleyin.
```

Yollar JSON dosyasının konumuna göre çözülür; mutlak yollar da kabul edilir. `publisher.json` Git tarafından dışlanır. Önce [VM kurulumundaki izinleri ve site kökünü](docs/WINDOWS_IIS.md) hazırlayın. Sonra yetkili VM'de normal veri toplama ve yayın sırası:

```powershell
# İlk komut gerçek Matriks veri toplamasıdır; otomatik test komutu değildir.
.venv/Scripts/python.exe -B -X utf8 -m ticker.collect --config config.txt --publisher-config ticker/publisher.json
.venv/Scripts/python.exe -B -X utf8 -m ticker.publisher --config ticker/publisher.json
```

Publisher `published`, `unchanged`, `skipped` veya `error` JSON sonucu verir. İlk üç durumun çıkışı `0`, hata `1`; BAT dosyalarında eksik sanal ortam `2` olur. `skipped/LOCKED` sonraki periyotta tekrar denenir. Değişmemiş CSV'nin yayındaki dosyası yeniden yazılmaz. Özel log her denemeyi UTC ISO zamanı ve sonuçla kaydeder; yaklaşık 1 MB × 6 dosyayla sınırlandırılır. Kaynak tarihleri İstanbul saatindedir.

Collector başlatıcısının çıkışı `0` için hem mevcut toplamanın hem makbuzun başarılı olması gerekir. Ticker yapılandırması veya makbuzu hatalı olduğunda **mevcut toplama yine yapılır**; çıktıdaki `collector.status` ile `ticker_receipt/receipt_error` ayrı değerlendirilir. Bu durumda başlatıcı `1` verir ve ticker eski sağlıklı yayında kalır.

Publisher kendi OS kilidi altında çalışır; üretici ve audit kilitlerini mevcut dosyalara **salt okunur** handle açarak alır. Kaynakta dosya veya kilit oluşturmaz. `os.replace` öncesindeki geçici dosya yayın CSV'siyle aynı dizindedir. Windows izin/paylaşım ihlallerinde en fazla dört deneme ve toplam 0,6 saniye bekleme uygulanır; kaynak okuma, geçici dosya okuma, değiştirme ve temizleme sınırlandırılmıştır. Kalıcı hata eski yayını korur. Dosya kilitlerini silerek çözmeye çalışmayın.

## Frontend sözleşmesi

- CSV sekiz kolonuyla ayrıştırılır; BOM, LF/CRLF, virgüllü ve çift tırnaklı metinler desteklenir. Boş veri, eksik kolon, geçersiz tarih/sayı/yön, farklı snapshot zamanları ve yinelenmiş ad/sıra reddedilir.
- Gösterge adı, kategori ve adet listesi sabit değildir. `SIRA` sayısal sıralanır. TÜFE yokken ek işlem yapılmaz; gelecekte sözleşmeye uyan TÜFE veya başka satırlar kendiliğinden görünür.
- `VERI4` ok ve renk için tek kaynaktır. `VERI3` Türkçe biçimlenir; otomatik `%`, günlük/aylık etiketi veya ekonomik olumlu/olumsuz yorumu eklenmez. Aynı CSV şeması bu anlamları açıklayacak birim/dönem alanı taşımıyor. Mevcut üretici ise halen yalnızca `daily_percent` ve `doviz/borsa` yapılandırmasını kabul eder; gerçek TÜFE **üretimi** bu işin kapsamında değiştirilmemiştir.
- Sayı biçimleme metin üzerinden yapılır; 18 ondalık hane JavaScript kayan noktasında kaybolmaz. Tüm veri `textContent/createTextNode` ile eklenir; `innerHTML/eval` yoktur.
- Her yanıt tamamen doğrulanmadan mevcut veri değiştirilmez. HTTP/ayrıştırma hatasında bellekteki son geçerli görünüm korunur. İlk açılışta veri yoksa sade bekleme mesajı gösterilir. Sayfa yeniden yüklenince yeni HTTP okuması gerekir; tarayıcıya kalıcı piyasa verisi yazılmaz.
- 60 saniyelik periyot, `cache: no-store`, cache-busting sorgusu ve 15 saniye zaman aşımı vardır; üst üste istek açılmaz. IIS de cache'i kapatır. Tarayıcıların arka plan sekmesi zamanlayıcılarını geciktirebileceğini dikkate alın.
- Aynı değerlerde DOM/animasyon yeniden oluşturulmaz. Yalnızca `INSERT_TIMESTAMP` değişirse durum zamanı güncellenir. Yeni değerlerde görünür gösterge ve içindeki piksel konumu korunur; gösterge kaldırılırsa mevcut faza yakın devam edilir. Kısa liste/geniş ekran için gerektiği kadar dekoratif kopya oluşturulur; kopyalar ekran okuyucudan gizlenir.
- Durdurma düğmesi, klavye odağı/hover sırasında durma, oklar/Home/End/boşluk ile gezinme ve hareket azaltma tercihinde durağan görünüm bulunur. Önceki/sonraki düğmeleri durağan görünümde bütün göstergelere eriştirir. Gizli sekmede hareket durur.
- Varsayılan saydam yüzey açık renkli dashboard için koyu metin kullanır. Koyu dashboard için URL'ye `?theme=dark` ekleyin. Harici font/CDN yoktur. Başlangıç iframe yüksekliği 96 px; 80 px kompakt boyut da test edilmiştir. Metin büyütmede iframe yüksekliğini artırın.
- Haber kaynağı, sabit haber veya Bağlı Ortaklık satırı eklenmedi. `market-data.js` finans sözleşmesini ve HTTP okumayı kapsar; gelecekte haberler kendi kaynağı/modülü ile eklenebilir.

## İzole testler

```powershell
# pytest mevcut değilse yalnızca geliştirme ortamına kurun:
.venv/Scripts/python.exe -m pip install pytest==9.2.0
.venv/Scripts/python.exe -B -X utf8 -m pytest ticker_tests -q -p no:cacheprovider
node --test ticker_tests/frontend.test.mjs
```

Chrome testleri isteğe bağlı Playwright kullanır; üretimde Node/Playwright gerekmez. Kurulu Playwright varsa `node ticker_tests/browser.mjs` çalışır. Ayrı geçici QA kurulumu örneği:

```powershell
$qaDirectory = Join-Path $env:TEMP 'tt-ticker-playwright'
npm.cmd install --prefix $qaDirectory --no-save --package-lock=false playwright
$env:TICKER_PLAYWRIGHT_MODULE = Join-Path $qaDirectory 'node_modules/playwright/index.mjs'
$env:TICKER_BROWSER_PATH = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
node ticker_tests/browser.mjs
```

Bu test kendi geçici localhost HTTP sunucularını kapatır; verisi bellekte sentetiktir. IIS/TLS testi yerine geçmez. Silinmiş eski testler için isteğe bağlı tanılama: `.venv/Scripts/python.exe -B -X utf8 ticker_tests/check_legacy.py`. Testler Git'ten yalnızca geçici kopyaya çıkarılır; bu çalışma ağacındaki silmeler geri alınmaz.
