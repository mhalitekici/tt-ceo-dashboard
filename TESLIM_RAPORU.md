# Operasyonel Teslimat ve GitHub Hazırlık Raporu

## 18 Kasım 2026 — TÜFE endeksi geliştirmesi (güncel)

Matriks'in aylık/yıllık TÜFE sağlamadığı bilgisi üzerine gerçek `conf.txt` dosyasındaki `TUFE_YILLIK` ve `TUFE_AYLIK` kaldırıldı; `TUFE_ENDEKSI` eklendi. Yeni satır `TÜFE ENDEKSİ / ekonomi / altbar / sira=8` ve verilen PiyasaKod=28 URL'sini kullanır. Diğer yedi bölümün değerleri korunmuştur.

**Gerçek XML eşlemesi bekliyor:** Servise erişim denendi; HTTP 200 ile XML yerine IP filtreleme mesajı döndü. İki mevcut yerel RTF'de endeks bulunamadı. `symbol` ve `value_field` tahmin edilmeden boş bırakıldı; kullanıcı daha sonra dolduracağını belirtti. `test_file` de boştur. Eşleme beklerken `required=false` kullanılır; bu bayrak isteği veya kaynak/parse hatalarını kapatmaz. Kaynak erişimi ve eşleme tamamlanmadan gerçek endeks yayımlandığı söylenemez. Endeks zorunlu olacaksa eşleme sonrası `required=true` yapılabilir.

Mevcut `change_meaning` alanında `none` değeri desteklenir; bu durumda `change_field` boş, `transform=direct` olmalıdır. Kaynak endeks seviyesi VERI2'ye yazılır; VERI3 ve VERI4 NaN kalır. Aylık/yıllık oran, yüzde, 0 veya stabil yön üretilmez. Zorunlu endeks seviyesi yine doğrulanır; diğer göstergelerin değişim zorunluluğu aynıdır. CSV sekiz sütun, audit append-only, ortam ayrımı ve son başarılı set koruması değişmemiştir.

Değiştirilen dosyalar:

- `conf.txt`: İki eski TÜFE yerine tek endeks, doğrulanamayan eşlemeler açıkça boş.
- `config.py`, `processor.py`, `storage.py`: Yalnızca değer gösterimini açık ayarla destekleme ve CSV son kontrolü.
- `tests/conftest.py`: Önceki 182 testin dokuz göstergeli sentetik kapsamını gerçek yeni konfigürasyondan ayırma; eski gerçek TÜFE tanımı geri eklenmez.
- `tests/test_pipeline.py`: İsteğe bağlı vendor kontrolündeki satır sayısını dinamik kapsama uyarlama.
- `tests/test_cpi_index.py` (yeni): 20 sentetik test örneği.
- `KURULUM_VE_OPERASYON_KILAVUZU.md`, `TEST_SCENARIOS.md`, `TESLIM_RAPORU.md`: Kullanım ve sonuç güncellemesi.

**Test sonucu:** Değişiklik öncesi 182 PASS/1 SKIP; tam paket sonrası **202 PASS, 0 FAIL, 1 SKIP** (27,07 saniye). Tek SKIP isteğe bağlı gerçek vendor testidir. Endeksin oluşturulması, silinmesi/geri eklenmesi, diğer göstergelerin aynı kalması, zorunlu değer/CSV kontrolü, ortam izolasyonu ve başarısız LIVE'da son setin korunması test edildi. Gerçek başarılı uygulama LIVE çalışması yapılmadı. Kullanım adımları ana kılavuzun **5.6** bölümündedir.

`main.py`, HTTP/XML istemcileri, retry/timeout/log akışı, BAT'lar, bağımlılıklar ve mevcut gerçek CSV/loglar değiştirilmedi. Stage/commit/push yapılmadı. Yeni testle yayıma aday sayı 31'dir. Aşağıdaki eski teslimat ekleri tarihsel kayıttır; geçerli TÜFE kapsamı ve test sonucu için bu güncel ek esas alınmalıdır.

## 18 Kasım 2026 — Dinamik gösterge güncellemesi

Gösterge listesi artık yalnızca `conf.txt` içindeki `[INDICATOR:...]` bölümlerinden okunur. Silinen gösterge istenmez/işlenmez/doğrulanmaz ve sonraki başarılı CSV'den çıkar; yeni bölüm kod değişmeden eklenir. Başarısız LIVE'da eski başarılı set korunur. Ortak URL tekilleştirmesi devam eder. Kullanıcının açıklaması doğrultusunda `required=false` yalnızca zorunluluğu belirler; gösterge yine işlenir ve eksik alanları NaN olabilir. HTTP/parse/geçersiz sayı hatalarının mevcut davranışı korunur.

Uygulamada `config.py`, `main.py`, `processor.py`, `storage.py`; testlerde `tests/conftest.py`, `tests/test_pipeline.py`, `tests/test_storage_safety.py` değiştirildi ve `tests/test_dynamic_indicators.py` eklendi. Bu rapor, ana kılavuz ve test senaryoları yeni davranışa uyarlandı. `conf.txt`, BAT dosyaları, HTTP istemcisi, retry, XML okuyucusu ve mevcut gerçek çıktılar değiştirilmedi. Yeni konfigürasyon parametresi veya CSV sütunu eklenmedi.

Tam test sonucu: **182 passed, 1 skipped, 0 failed** (11,81 saniye). Başlangıç paketi 154 PASS/1 SKIP idi; 28 yeni dinamik gösterge örneği geçti. Tek SKIP isteğe bağlı gerçek vendor dosyası testidir. Gerçek LIVE çalıştırılmadı; mevcut iki zorunlu TÜFE eşlemesi hâlâ boştur. Yeni testler yalnızca mock/geçici dosyaları kullanır.

Yayın listesi aşağıdaki 12 Kasım tarihli 29 dosyaya ek olarak `tests/test_dynamic_indicators.py` içerir: toplam **30 dosya**. Bu güncellemede stage, commit veya push yapılmadı. Aşağıdaki ilk teslimat bölümü tarihsel kayıttır; sabit dokuz gösterge kapsamı, BIST eksikliği ve eski test sayısı için güncel kılavuz ve bu ek esas alınmalıdır.

## 12 Kasım 2026 — İlk teslimat kaydı

**Tarih:** 12 Kasım 2026. **Durum:** Yerel teslimat hazır; gerçek LIVE/VM kabulü ve kullanıcının son incelemesi bekleniyor. **Push yapılmadı.**

## Yapılan değişiklikler

| Dosya / alan | Değişiklik |
| --- | --- |
| `README.md` | Üç cümleye indirildi; uygulama, iki CSV ve ana kılavuz bağlantısı verildi. |
| `.gitignore` | RTF/XML vendor dosyaları, bütün CSV'ler, loglar, kilitler, cache, sanal ortam, olası sır/anahtar ve arşivler hariç tutuldu. Yerel dosyalar silinmedi. |
| `tests/conftest.py` | Varsayılan testlerde gerçek HTTP engellendi; isteğe bağlı `--vendor-fixtures` seçeneği eklendi. |
| `tests/test_pipeline.py` | Mevcut gerçek vendor testi korundu; yalnızca açık seçenekle çalışacak şekilde düzenlendi. |
| `KURULUM_VE_OPERASYON_KILAVUZU.md` — yeni | Sıfır Windows VM, Python/Git, Git/ZIP, venv/pip, conf, BAT, CSV/log, ayrıntılı Task Scheduler, sorun giderme, güncelleme ve onay sonrası yayın adımları. |
| `TEST_SCENARIOS.md` — yeni | 22 senaryonun amacı, ön koşulu, işlemi, beklenen/gerçek sonucu, PASS/FAIL/SKIP durumu ve iki CSV'ye etkisi. |
| `TESLIM_RAPORU.md` — yeni | Bu teslimat raporu ve tam yayın dosya listesi. |
| `run_live.bat`, `run_test.bat` — yeni | Kendi klasörünü ve `.venv` yorumlayıcısını bulur; doğru modu ve Python çıkış kodunu aktarır. Python yoksa hata döner. Sabit kullanıcı/Masaüstü yolu yoktur. |
| `tests/test_operational_handover.py` — yeni | URL, 404/500, CSV silme/kurtarma, yazma engeli, eksik çıktı klasörü, bozuk INI ve audit geçmişi için 17 test örneği. |
| `tests/test_bat_launchers.py` — yeni | İki BAT için doğru ortam/mod/klasör, başarı ve hata kodları: 8 Windows test örneği. |
| `.gitattributes` — yeni | Metin dosyaları ve BAT için uygun satır sonları; BAT Windows CRLF kullanır. |
| `input/test/.gitkeep` — yeni | Vendor dosyalarını yayımlamadan boş girdi klasörünü korur. Mevcut iki output `.gitkeep` korundu. |
| Yerel `.git` | Önceden Git deposu olmayan klasörde `main` ve doğru `origin` oluşturuldu; stage/commit/push yok. |

Yedi uygulama Python dosyası ve `conf.txt` değiştirilmedi; SHA-256 karşılaştırmasıyla kontrol edildi. Mevcut TEST CSV'leri ve çıktı kilidi de aynı baytlarda korundu; gerçek LIVE verisi üretilmedi/silinmedi. Dokuz gösterge, sekiz sütun, timestamp, append-only geçmiş, son başarılı set, LIVE eksiksizliği ve TEST NaN davranışı korunmuştur. `.env` veya XLSX oluşturulmadı.

Mevcut yerel `.venv` içinde pip bulunmadığından standart `ensurepip --upgrade` ile tamamlandı. `pip check` temizdir; kurulu `defusedxml==0.7.1`, `striprtf==0.0.35`, `tzdata==2026.6`, `pytest==9.2.0` değerleri requirements ile birebir eşleşir. Sanal ortam Git'e dahil değildir.

## Doğrulama sonuçları

- Başlangıç: `python -m pytest -q -k 'not real_vendor_fixtures'` → **129 passed, 1 deselected**.
- Tam test: `.\.venv\Scripts\python.exe -m pytest -q` → **154 passed, 1 skipped**, **0 failed** (15,83 saniye).
- SKIP: `test_real_vendor_fixtures_if_supplied`; gerçek RTF okuma bu görevde istenmediği için `--vendor-fixtures` verilmedi. Dosyanın yerelde bulunması otomatik test izni olarak kullanılmadı.
- Testler mock/sentetik kaynak ve geçici dizin kullandı. BAT'lar gerçek Windows `cmd.exe` ile zararsız geçici program üzerinden doğrulandı; gerçek LIVE isteği yapılmadı.
- Gereksinim sürümleri ve `pip check` temiz; 33 PowerShell komut bloğunun sözdizimi, yerel Markdown bağlantıları/başlık bağlantıları, 13 hassas/çalışma dosyası yolu için ignore kuralları ve 29 yayın adayının boyut/gizli bilgi örüntüsü kontrolleri doğrulandı. Kaynak/yapılandırma/çıktılar için 13 başlangıç SHA-256 değeri aynı kaldı.
- Gerçek Matriks erişimi, üretici verisi karşılaştırması, Task Scheduler kurulumu ve sıfır VM kurulumu **çalıştırılmış veya başarılı kabul edilmiş değildir**. Ayrıntılı manuel SKIP listesi `TEST_SCENARIOS.md` içindedir.

## GitHub ön kontrolü ve gönderilecek dosyalar

Bağlı GitHub üzerinden uzak deponun public ve varsayılan dalının `main` olduğu doğrulandı. `git ls-remote` uzak dal/HEAD döndürmedi; depo ilk yayın öncesinde boştur. Yerel dal `main`, `origin` adresi `https://github.com/mhalitekici/tt-ceo-dashboard.git` olarak hazırdır. Önceki yerel commit olmadığından aşağıdakilerin tamamı Git açısından izlenmeyen yeni adaydır; değiştirilen mevcut dosyalar yukarıda ayrıca belirtilmiştir.

Yayıma aday **29 dosya**:

```text
.gitattributes
.gitignore
README.md
KURULUM_VE_OPERASYON_KILAVUZU.md
TEST_SCENARIOS.md
TESLIM_RAPORU.md
conf.txt
config.py
errors.py
main.py
matriks_client.py
processor.py
storage.py
xml_parser.py
requirements.txt
pytest.ini
run_live.bat
run_test.bat
input/test/.gitkeep
output/test/.gitkeep
output/live/.gitkeep
tests/conftest.py
tests/test_bat_launchers.py
tests/test_csv_encoding.py
tests/test_operational_handover.py
tests/test_parser_processor.py
tests/test_pipeline.py
tests/test_rtf_ampersand_regression.py
tests/test_storage_safety.py
```

`.venv/`, `__pycache__/`, `tests/__pycache__/`, `.pytest_cache/`, `.run.lock`, `logs/`, gerçek CSV'ler ve `input/test/parite(1).rtf`, `input/test/bist(1).rtf` Git dışında tutulur. Yaklaşık 5,35 MB'lık BIST RTF'si dahil gerçek vendor dosyaları yerelde korundu; public yayın listesine alınmadı. Yayıma aday içeriklerde parola, API token, JWT, özel anahtar veya büyük veri dosyası bulunmadı; mevcut açık XML URL'leri korunmuştur. Bu kontrol kurumsal paylaşım/lisans izninin yerine geçmez.

Kullanıcı son inceleme ve public paylaşım iznini tamamladıktan sonra ana kılavuzun 12. bölümündeki uzak-dal kontrolü, `git add .`, staged diff incelemesi, commit ve **ayrı açık onay sonrası** `git push -u origin main` akışını kullanabilir. Bu komutlar teslimat sırasında çalıştırılmadı. Uzakta sonradan commit oluşursa ilk yayın akışı yeniden değerlendirilmelidir; force-push yapılmamalıdır.

## VM'de kalan kabul işleri

1. BIST 100, TÜFE Yıllık ve TÜFE Aylık için yetkili URL/sembol/değer/değişim alanı ve değişim anlamını doğrulayarak `conf.txt` dosyasını tamamlamak. Bu bilgiler olmadan mevcut LIVE `CONFIG_ERROR` verir.
2. Hedef VM'de Python 3.13 kurulumu, servis hesabının temel Python/.venv erişimi, paket kurulumu, DNS/proxy/HTTPS, Matriks IP/lisans ve klasör yazma izinlerini doğrulamak.
3. İlk gerçek LIVE'da 9/9 başarı, yeni audit satırı, sekiz sütunlu dokuz veri satırı, kaynak karşılaştırması ve dashboard tüketimini kabul etmek.
4. `TT_CEO_DASHBOARD_LIVE` görevini günlük/süresiz 15 dakika tekrar, doğru BAT/klasör ve Yeni örnek başlatma ayarıyla kurmak; manuel Run, sonraki tetikleme ve kullanıcı oturumu kapalıyken çalışmayı doğrulamak.
5. Onaylı push sonrasında GitHub'dan temiz Git klonu ve ZIP indirmesiyle sıfır VM adımlarını doğrulamak; yedekleme ve hata eskalasyonu sorumlusunu kaydetmek.

Operasyon ekibinin izleyeceği tek ana belge `KURULUM_VE_OPERASYON_KILAVUZU.md` dosyasıdır; gerekli komutlar, başarı ölçütleri, hata adımları ve güncelleme süreci bu belge içinde yer alır.
