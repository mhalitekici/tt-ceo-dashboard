# Windows VM / IIS dağıtımı

Bu belge hedef VM yöneticisinin uygulayacağı adımları içerir. Geliştirme bilgisayarında IIS kurulmadı; sertifika, DNS, görev veya sistem ACL değişikliği yapılmadı. Aşağıdaki disk yolları yalnızca örnektir. Gerçek DNS, sertifika ve MicroStrategy origin'leri kurum tarafından belirlenmelidir.

## 1. Dağıtım öncesi

1. Mevcut toplayıcı görevini, görev hesabını, periyodunu, `config.txt` dosyasını, `main.py` dosyasını ve NTFS izinlerini yedekleyin. Kullanıcının mevcut kod değişikliklerini koruyun; bu modül için tüm depoyu eski Git HEAD'e döndürmeyin.
2. Mevcut Python 3.13+ sanal ortamını ve `requirements.txt` bağımlılıklarını kullanın. Publisher ilave sunucu süreci veya Python paketi gerektirmez.
3. Hedef Windows Server'da IIS Static Content ve Request Filtering bileşenlerinin bulunduğunu VM yöneticisi doğrulasın. App pool `No Managed Code` olabilir. Python CGI/Flask/FastAPI kurulmaz. Windows özelliklerini açma bu modül tarafından otomatik yapılmaz.
4. Site yalnızca kurumsal ağdan erişilsin. DNS ve sertifikadaki SAN adını, kullanıcı makinelerinin sertifika zinciri güvenini ve HTTPS binding'ini yöneticiler belirlesin. HTTP binding'i açmayın; `web.config` ayrıca SSL zorunluluğu içerir. [IIS SSL kurulumu](https://learn.microsoft.com/en-us/iis/manage/configuring-security/how-to-set-up-ssl-on-iis) HTTPS binding ve SSL gereksiniminin sunucuda ayrı yapılandırıldığını açıklar.
5. Paylaşımlı ağ diski yerine yerel NTFS yayın/state dizinleri kullanın. Publisher ve collector aynı kaynak kilit dosyalarını görmelidir. Sanal dizin, junction veya symlink ile özel kaynakları web köküne bağlamayın.

## 2. Ayrı dizinleri hazırlama

Örnek ayrım:

| Amaç | Örnek fiziksel yol |
| --- | --- |
| Mevcut özel proje | `D:\Apps\tt_ceo_dashboard` |
| IIS fiziksel kökü | `D:\Sites\tt-ticker` |
| Özel makbuz/kilit | `D:\TickerPrivate\state` |
| Özel yayın logları | `D:\TickerPrivate\logs` |

Proje kökünü IIS'e vermeyin. `output` klasörünü IIS sanal dizini yapmayın. `config.txt`, `conf.txt`, `operation_log.csv`, `.git`, `.venv`, `state`, `logs` ve Python dosyaları sunulmaz.

Mevcut proje kökünde `ticker/publisher.example.json` dosyasını `ticker/publisher.json` olarak kopyalayın ve örneğin şöyle düzenleyin:

```json
{
  "source_directory": "../output",
  "web_root": "D:/Sites/tt-ticker",
  "state_directory": "D:/TickerPrivate/state",
  "log_directory": "D:/TickerPrivate/logs"
}
```

Kurumca onaylanmış origin'i girerek statik dosyaları hazırlayın. Origin yalnızca `https://alanadi[:port]` biçimindedir; path, son `/`, wildcard veya kimlik bilgisi içermez:

```powershell
$projectRoot = 'D:\Apps\tt_ceo_dashboard' # gerçek proje yoluyla değiştirin
$webRoot = 'D:\Sites\tt-ticker'          # gerçek site yoluyla değiştirin
$mstrOrigin = Read-Host 'Onaylı MicroStrategy HTTPS origin adresi'
Set-Location -LiteralPath $projectRoot
& "$projectRoot\.venv\Scripts\python.exe" -B -X utf8 -m ticker.prepare_site --web-root $webRoot --frame-ancestor $mstrOrigin
```

İç içe iframe kullanan portal varsa her üst frame'in onaylı origin'ini ek bir `--frame-ancestor` argümanıyla verin. Araç yalnızca statik dosya listesi ve `web.config` yazar; var olan yayın CSV'sine dokunmaz. Güncelleme sırasında bunu yayın penceresinde çalıştırın; frontend dosyaları bir dağıtım paketi olarak birlikte değiştirilmelidir. [CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors) tüm üst frame zincirini kontrol eder.

Depodaki ham `web.config`, origin belirlenene kadar `frame-ancestors 'none'` kullanır ve iframe'e izin vermez. Hazırlanan dosyadaki başlıkta gerçek onaylı origin listesini kontrol edin. Hedef domain/sertifika bu araçla oluşturulmaz.

## 3. Minimum NTFS izinleri

Servis hesapları yönetici olmasın. Mevcut toplayıcı izinlerini kısıtlayarak çalışan sistemi bozmayın; yeni izinleri aşağıdaki ayrımla ekleyin. Devralınmış geniş `Users/Everyone/IIS_IUSRS` yazma izinlerini site yöneticisi inceleyip kaldırmalıdır.

| Hesap | İzin |
| --- | --- |
| IIS app pool identity | Yalnızca yayın web kökü ve alt dosyalarında Read & Execute / Read; yazma, proje/output/state/log erişimi yok |
| Publisher görev hesabı | Python ortamı, ticker kaynakları ve publisher.json için Read & Execute / Read |
| Publisher görev hesabı | Ana CSV, operation_log.csv ve **mevcut iki üretici kilit dosyasında Read**; ana output dizininde dosya oluşturma/değiştirme/silme yok |
| Publisher görev hesabı | Web kökünün kendisinde Read; sadece `web_root\data` içinde Modify (geçici dosya + atomik replace için oluşturma/silme gerekir) |
| Publisher görev hesabı | Özel log dizininde Modify; özel state dizininde Read/Traverse ve `publisher.lock` dosyasında Read/Write |
| Mevcut collector görev hesabı | Mevcut output izinleri korunur; ek olarak özel state dizininde Modify (makbuz + geçici dosya + replace) |
| Dağıtım yöneticisi | Statik HTML/CSS/JS/web.config ve özel publisher.json dosyalarını güncelleme yetkisi |

İlk kurulumda yönetici özel state/log/data dizinlerini oluşturur ve `state\publisher.lock` içine tek `0` baytı yazar; publisher hesabına bu dosyada Read/Write verir. Bu sayede publisher'ın state dizinine genel yazma hakkı gerekmez. Varsayılan geliştirme hesabında publisher bu kilidi kendisi de oluşturabilir. Kilit dosyaları işletim sistemi byte lock protokolü için kalıcıdır; işletim sırasında silinmez/yeniden oluşturulmaz.

İlk başarılı collector çalışması mevcut kaynak `.run.lock` ve `operation_log.csv.lock` dosyalarını hazırlar. Publisher bunları salt okunur açar; Windows'ta `LK_NBRLCK`, üreticinin `LK_NBLCK` kilidiyle çakışır. Gerçek Windows süreç testleri bu davranışı doğrulamıştır.

Anonim kimlik doğrulamada **Application Pool Identity** seçerek statik okumayı yukarıdaki hesapla yapın; farklı bir anonim hesap seçilmişse ACL değerlendirmesi o hesaba göre yapılmalıdır. Kurum Windows Authentication istiyorsa iframe oturumu/SPN ve tarayıcı politikaları ayrıca test edilmelidir. CSP bir kullanıcı yetkilendirme mekanizması değildir; ağ erişimi ve kurumun kimlik doğrulama politikası ayrıca uygulanır.

`data` içindeki yeni geçici dosyaların IIS okuma iznini devraldığını kontrol edin. Atomik replace sonrası dosya yeniden adlandırılmış geçici dosyanın ACL'lerini taşır.

## 4. IIS statik site veya uygulama

1. IIS Manager'da yeni site/app oluşturun. Fiziksel yol **yalnızca** `web_root` olsun. App pool'da Python handler/WebDAV çalıştırmayın.
2. Kurumun gerçek hostname'i, HTTPS portu ve doğru sertifikasıyla binding tanımlayın. HTTP binding kullanmayın.
3. Dizin listeleme kapalı kalır. `web.config` yalnızca GET/HEAD ve `.html/.css/.js/.csv` uzantılarını kabul eder; `.` yalnızca uzantısız dizin/default-document erişimi içindir. Bilinmeyen uzantılar reddedilir. [IIS uzantı allowlist'i](https://learn.microsoft.com/en-us/iis/configuration/system.webServer/security/requestFiltering/fileExtensions/) `allowUnlisted=false` davranışını tanımlar.
4. `.csv` MIME değeri `text/csv; charset=utf-8`; `nosniff` etkindir. `.js` ve `.css` için IIS'in normal statik MIME eşleştirmeleri bulunmalıdır.
5. `clientCache DisableCache` ve `Cache-Control: no-store, no-cache, must-revalidate` yapılandırılır. Kurumsal proxy/CDN/üst site ek cache dayatıyorsa gerçek yanıt başlıklarını kontrol edin. [IIS clientCache](https://learn.microsoft.com/en-us/iis/configuration/system.webserver/staticcontent/clientcache) sunucunun statik cache başlıklarını yönetir.
6. CSP yalnızca aynı kökten script/style/CSV erişimi verir. Harici kaynak veya CORS ayarı gerekmez: iframe'in kendi belgesi kendi CSV'sini okur. MSTR üst sayfası ticker origin'ini kendi `frame-src` politikasında kabul etmelidir. `web.config` üstten devralınan `X-Frame-Options` özel başlığını kaldırır; reverse proxy'nin ayrıca `DENY/SAMEORIGIN` veya ikinci kısıtlayıcı CSP eklemediğini gerçek HTTP yanıtında kontrol edin.
7. IIS `500.19` verirse ilgili `security/access`, `requestFiltering` veya diğer bölümün sunucu politikasıyla kilitli olup olmadığını kontrol edin. Yönetici bu **siteye** uygun delegasyon yapmalı veya aynı ayarı site düzeyinde `applicationHost.config` içine uygulamalıdır; sunucu genelinde gelişigüzel unlock yapmayın. XML testi tek başına IIS şema/delegasyon doğrulaması değildir.

## 5. İlk kesinleşmiş yayın

1. IIS, ACL ve publisher.json hazırlığını bitirin.
2. Mevcut collector görevinin yalnızca eylemini yeni `ticker\run_collect_and_confirm.bat` dosyasına yönlendirin. Konfigürasyon, kaynaklar ve normal veri toplama periyodu korunur. Hedef canlı periyot yaklaşık 15 dakika; mevcut DEV periyodunu istemeden değiştirmeyin.
3. Collector hesabıyla bu başlatıcıyı bir kez çalıştırın. Gerçek Matriks erişimi gerektirir. `collector.status=success`, `ticker_receipt=confirmed` ve özel `commit.json` oluşumunu kontrol edin.
4. Publisher hesabıyla `ticker\run_publisher.bat` çalıştırın. Sonuç `published`, web/data/market.csv içeriği ana CSV ile aynı ve özel JSONL logu yazılmış olmalıdır. Aynı komutu tekrar çalıştırınca `unchanged` ve değişmemiş yayın mtime beklenir.
5. Başarılı makbuz yoksa elle hash/zaman eşleştirerek geçiş yapmayın. Sonraki başarılı collector çalışmasını bekleyin veya ilgili hatayı giderin. Makbuz/log/source birbirini doğrulamadan yeni veri açılmaz.

Ticker makbuz hatası toplayıcının başarı logunu geri almaz. Yeni başlatıcı bu durumda çıkış `1` verir; JSON içindeki toplayıcı sonucu ayrı incelenmelidir. Eski `run.bat` geçerli kalır fakat yeni ticker makbuzu oluşturmaz.

## 6. Publisher Task Scheduler: yaklaşık 60 saniye

Görevi hedef VM'de yönetici/operatör kurar. Ayrı standart publisher servis hesabını kullanın; hesabın kurumun `Log on as a batch job` politikasına uygunluğu kontrol edilir. Parolayı dosya/komut satırına koymayın; görev arayüzü veya kurumun gMSA yöntemini kullanın.

Task Scheduler → Create Task:

- Name: kurumun seçeceği ticker publisher görevi.
- Run whether user is logged on or not; en yüksek yetki gerekmez.
- Trigger: Daily; Repeat task every **1 minute**, duration **Indefinitely**.
- Action Program: `C:\Windows\System32\cmd.exe`.
- Action Arguments, örnek proje yolu için: `/d /c ""D:\Apps\tt_ceo_dashboard\ticker\run_publisher.bat""`.
- Start in: `D:\Apps\tt_ceo_dashboard`.
- If task is already running: **Do not start a new instance**. Kod ayrıca OS kilidiyle korur.
- Start as soon as possible after a scheduled start is missed. Publisher çalışmasını örneğin 45 saniye ile sınırlandırın; normalde tek küçük dosya transferi yapar. Collector için mevcut uygun çalışma süresi korunur.

`schtasks` ile eşdeğer periyot `/SC MINUTE /MO 1`'dir; hesap ve parolayı kurumun güvenli kurulum yöntemiyle belirleyin. [Microsoft schtasks create](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create) dakika tabanlı görevi açıklar. Bu teslimatta görev kaydedilmedi/değiştirilmedi.

Üretici veya audit kilidi doluysa publisher `skipped/LOCKED` ve çıkış `0` verir; veri kaybolmaz ve sonraki dakika tekrar denenir. `PUBLISH_ERROR` durumunda özel log, izinler, makbuz eşleşmesi ve Windows paylaşım engellerini kontrol edin. Durdurma süresinde IIS son başarılı CSV'yi sunmaya devam eder; veri yaşı ve uzun süreli hata alarmı kurumun izleme sistemiyle belirlenmelidir.

## 7. MicroStrategy iframe

Kurumca onaylanmış gerçek HTTPS ticker URL'sinin `/index.html` yolunu MSTR HTML Container/iframe alanına verin. Genişlik `%100`, başlangıç yükseklik `96px`, kenarlık `0` seçin. Koyu dashboard'da `?theme=dark` kullanın. `title="Piyasa göstergeleri"` erişilebilir adını ekleyin.

MSTR sanitizer/sandbox, dış URL politikası, script çalıştırma ve kurum tarayıcı ayarlarını gerçek dashboard'da kontrol edin. Sandbox varsa modül scriptlerinin ve aynı origin CSV fetch'in çalışmasına uygun izin gerekir; opak origin oluşturan ayarlar CSV okumayı engelleyebilir. Kurumsal politika gerektirmedikçe ek sandbox parametresi uydurmayın.

## 8. Manuel kabul ve geri dönüş

Gerçek VM'de aşağıdaki adımlar bu teslimatta **henüz uygulanmadı**:

- [ ] Onaylı HTTPS URL'si güvenilir sertifikayla açılıyor; CSV `200`, doğru MIME ve no-store başlıkları dönüyor.
- [ ] MSTR içindeki gerçek üst frame zinciri CSP ile kabul ediliyor; izinsiz origin frame'i engelleniyor. Üst sayfanın `frame-src` ve proxy başlıkları uyumlu.
- [ ] `/conf.txt`, `/config.txt`, `/main.py`, `/operation_log.csv`, `/output/borsa_data_output.csv`, `/state/commit.json`, `/.git/config`, `/data/.ticker-test.tmp` ve `/web.config` istekleri 403/404 dönüyor. Gerçek gizli dosyayı siteye kopyalamadan yalnızca bu URL'leri kontrol edin.
- [ ] Ana output/state/log dizinleri site ağacında veya sanal dizinlerde görünmüyor; directory browsing kapalı.
- [ ] Publisher hesabı ana CSV/log oluşturamıyor/değiştiremiyor; IIS hesabı yayın veya özel dosyaya yazamıyor. Negatif izin kontrollerini kopya/staging dizinlerinde yapın.
- [ ] Normal toplayıcı başarılarından sonra makbuz ve yayın güncelleniyor; collector ve publisher görev geçmişi doğru hesap/çıkış kodunu gösteriyor.
- [ ] Bozuk CSV, paylaşım kilidi ve HTTP hata kabulünü **izole staging verisiyle** yapın; gerçek ana CSV/log dosyalarını bozmayın.
- [ ] Gerçek MSTR'de 80/96px ve dashboard genişliğinde scrollbar/taşma yok; 200% metin büyütmede gerekirse iframe yüksekliği artırılmış.
- [ ] Akış döngüsü, veri geçişi, pause, klavye, hareket azaltma ve koyu/açık zemin okunabilirliği kabul edildi.

Geri dönüş: Önce publisher görevini devre dışı bırakın. Gerekiyorsa collector görev eylemini önceden yedeklenmiş `run.bat` eylemine döndürün. Ana CSV/log dosyalarını veya kilitleri silmeyin. IIS son sağlıklı dosyayı göstermeye devam edebilir veya ticker iframe kaldırılabilir. Statik dosyaları eski yayın paketiyle geri alın; gözlemci varsayılanı boş olduğu için eski başlatıcı etkilenmez. Yeni `main.py` gözlemcisini kaldırmak istenirse yalnızca bu küçük ek geri alınır; çalışma kopyasındaki başka değişiklikler üzerine yazılmaz.
