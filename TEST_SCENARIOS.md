# Test Senaryoları ve Gerçek Sonuçlar

**Son çalıştırma:** 18 Kasım 2026 (Europe/Moscow). **Ortam:** Windows, Python 3.13.16, pytest 9.2.0. Komut: `.\.venv\Scripts\python.exe -m pytest -q`. Sonuç: **202 PASS, 0 FAIL, 1 SKIP** (27,07 saniye). TÜFE endeksi geliştirmesinden önce aynı ortamda **182 PASS, 1 SKIP** doğrulandı (26,46 saniye); bu 182 test ile 20 yeni endeks testi tam pakette geçti.

Bu belgedeki PASS, beklenen hata davranışının da doğrulandığı anlamına gelir; örneğin uygulamanın `fail / HTTP_ERROR` dönmesi bir arıza testinin beklenen başarılı sonucudur. Gerçek Matriks LIVE erişimi test edilmemiştir. Hiçbir üretim verisi veya gerçek `output/live` dosyası arıza denemesinde kullanılmamıştır.

## Ortak test koşulları

`workspace` fixture'ı her test için pytest `tmp_path` altında ayrı `conf.txt`, sentetik XML/RTF ve çıktı yolları oluşturur. Önceki 182 testi aynen doğrulamak için tarihsel dokuz göstergeli sentetik test kapsamı korunur; sentetik aylık/yıllık TÜFE bölümleri yalnızca geçici regresyon verisidir, gerçek konfigürasyona geri eklenmez. Yeni `index_workspace` bu iki sentetik bölümü kaldırıp gerçek dosyadaki endeks bölümünün kopyasını sentetik değerlerle test eder. `TEST_CPI_INDEX` ve `index_value` yalnızca test isimleridir; gerçek Matriks eşlemesi değildir. `fixtures.invalid` adresleri mock tarafından yanıtlanır. Varsayılan testlerde gerçek HTTP yasaktır; retry beklemesi geçici yapılandırmada sıfırdır. **Geçici LIVE**, proje `output/live` klasörü değildir.

Her senaryoda otomatik test adı verilmiştir. Tek testi çalıştırmak için tam dosya yoluyla seçebilirsiniz; örneğin:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_operational_handover.py::test_03_04_http_status_preserves_success
```

## TEST-01 — Normal başarılı LIVE (mock)

- **Amaç / ön koşul:** Dokuz göstergeyle normal akış; geçici çalışma alanı ve iki başarılı mock kaynak.
- **İşlem:** `test_pipeline.py::test_live_success_deduplicates_fetch_and_parse` LIVE çağrısını çalıştırır.
- **Beklenen:** `success`, `valid_count=9`, iki benzersiz kaynak, dokuz satırlı CSV.
- **Gerçek sonuç / durum:** Bu değerler ve kaynak/parse sayıları doğrulandı. **PASS**.
- **Operational etkisi:** Çalışma için bir başarı satırı eklenir; tek satır/audit şeması ayrıca append testinde doğrulanır.
- **Data Output etkisi:** Geçici LIVE'da dokuz satırlı set oluşturuldu.

## TEST-02 — Geçersiz XML URL'si

- **Amaç / ön koşul:** Hatalı adresin ağdan önce reddi; geçici yapılandırma ve HTTP çağrı sayacı.
- **İşlem:** `test_operational_handover.py::test_02_invalid_xml_url_is_audited_before_http`; `not-a-url`, `ftp://fixtures.invalid/feed`, `https://` denenir.
- **Beklenen:** `CONFIG_ERROR`, sıfır HTTP çağrısı, bir hata kaydı; veri yayımlanmaz.
- **Gerçek sonuç / durum:** Üç URL örneğinde beklenen kontroller geçti. **PASS**.
- **Operational etkisi:** Her örneğin kendi geçici dizininde bir `CONFIG_ERROR` satırı.
- **Data Output etkisi:** Oluşturulmadı.

## TEST-03 — HTTP 404

- **Amaç / ön koşul:** Kalıcı HTTP hatasında retry yapılmaması; önceden başarılı mock LIVE seti/audit.
- **İşlem:** `test_operational_handover.py::test_03_04_http_status_preserves_success[TEST-03]`; bir kaynak sürekli 404 döner.
- **Beklenen:** `fail / HTTP_ERROR`, ilgili kaynağa tek istek, `retry_count=0`; eski veri korunur.
- **Gerçek sonuç / durum:** Son HTTP kodu 404, istek sayısı ve dosya/audit kontrolleri doğrulandı. **PASS**.
- **Operational etkisi:** Eski baytlar korunarak ikinci hata satırı eklendi.
- **Data Output etkisi:** Önceki dosya baytları değişmedi.

## TEST-04 — HTTP 500

- **Amaç / ön koşul:** Geçici HTTP hatası ve retry sınırı; başarılı eski mock seti.
- **İşlem:** Aynı parametrik testin `[TEST-04]` örneği; bir kaynak sürekli 500 döner.
- **Beklenen:** İlk istek + üç retry, `fail / HTTP_ERROR`; eski set korunur.
- **Gerçek sonuç / durum:** Dört istek, üç retry ve kaynak sonucunda HTTP 500 doğrulandı. **PASS**.
- **Operational etkisi:** Geçmiş korunup bir hata satırı eklendi.
- **Data Output etkisi:** Önceki dosya baytları değişmedi.

## TEST-05 — Connection timeout

- **Amaç / ön koşul:** Zaman aşımının başarı sayılmaması; geçici LIVE ve mock HTTP.
- **İşlem:** `test_pipeline.py::test_http_failures_and_retry_limit`; doğrudan `TimeoutError` ve `URLError(TimeoutError)` örnekleri.
- **Beklenen:** `fail / TIMEOUT`, toplam dört deneme ve üç retry.
- **Gerçek sonuç / durum:** İki timeout biçimi, deneme sayısı ve hata kaydı doğrulandı. **PASS**.
- **Operational etkisi:** Her test örneğinde bir hata satırı eklendi.
- **Data Output etkisi:** İlk başarısız çekimde dosya yayımlanmaz.

## TEST-06 — Retry sınırına ulaşma

- **Amaç / ön koşul:** Sınırsız denemenin önlenmesi; `max_retries=3`.
- **İşlem:** `test_pipeline.py::test_http_failures_and_retry_limit`; 429, 503, bağlantı hatası ve timeout; TEST-04 ayrıca 500'ü doğrular.
- **Beklenen:** Retry edilebilir kaynakta en fazla dört istek, `retry_count=3` ve başarısız sonuç.
- **Gerçek sonuç / durum:** Her ilgili örnekte sınır ve kaynak bazlı çağrı sayısı geçti. **PASS**.
- **Operational etkisi:** Bir hata satırı; kaynak denemeleri ve retry sayısı kaydedilir.
- **Data Output etkisi:** Başarısız çekim set yayımlamaz.

## TEST-07 — Retry sonrası başarı

- **Amaç / ön koşul:** Geçici sorun düzelince yayının tamamlanması; iki mock kaynak.
- **İşlem:** `test_pipeline.py::test_retries_count_extra_attempts_and_only_retry_failed_source`; 503 → timeout → 200.
- **Beklenen:** `success`, iki retry; diğer kaynak yalnızca bir kez sorgulanır.
- **Gerçek sonuç / durum:** İlgili kaynak üç, sağlam kaynak bir kez sorgulandı; deneme geçmişi `[503, None, 200]`. **PASS**.
- **Operational etkisi:** Tek nihai başarı satırı; ara hatalar `source_results` içinde kalır.
- **Data Output etkisi:** Başarılı set yayımlanır.

## TEST-08 — XML parse hatası

- **Amaç / ön koşul:** HTTP 200'ün tek başına başarı olmaması; geçici LIVE/mock yanıt.
- **İşlem:** `test_pipeline.py::test_http_200_invalid_xml_is_not_success_or_retried`; XML yerine HTML gelir. Silme/kurtarma testleri ayrıca bozuk `<broken` XML'i kullanır.
- **Beklenen:** `XML_PARSE_ERROR`, parse başarısız; parse hatası için retry yok.
- **Gerçek sonuç / durum:** HTTP 200 ve parse başarısızlığı ayrıldı, `retry_count=0` doğrulandı. **PASS**.
- **Operational etkisi:** Bir hata satırı ve kaynak parse sonucu.
- **Data Output etkisi:** Oluşturulmadı; eski set varsa korunması diğer hata testlerinde doğrulandı.

## TEST-09 — Zorunlu veri eksikliği

- **Amaç / ön koşul:** Tek eksik zorunlu alanın reddi; mock LIVE.
- **İşlem:** `test_single_invalid_live_value_preserves_last_snapshot`, `test_no_live_output_is_created_for_missing_symbol`, `test_missing_live_change_does_not_become_zero` (`test_pipeline.py`); son değer/boş alan/sembol/değişim eksiltilir.
- **Beklenen:** `MISSING_REQUIRED_DATA`; eksik değişim sıfıra çevrilmez.
- **Gerçek sonuç / durum:** Hata kodu, `missing_fields`, veri koruma ve ilk çekimde dosya oluşmaması geçti. **PASS**.
- **Operational etkisi:** Çağrı başına bir hata satırı, önceki başarı kaydı korunur.
- **Data Output etkisi:** Eski set değişmez; eski set yoksa oluşturulmaz.

## TEST-10 — NaN / geçersiz sayısal değer

- **Amaç / ön koşul:** Geçersiz sayının LIVE'a geçmemesi; önceden başarılı mock seti.
- **İşlem:** `test_pipeline.py::test_single_invalid_live_value_preserves_last_snapshot`; `NaN`, `Infinity`, `None`, `null`, `bad`.
- **Beklenen:** `INVALID_VALUE`, `valid_count=8`, `data_output_updated=false`.
- **Gerçek sonuç / durum:** Tüm geçersiz sayı örnekleri ve eski setin bayt eşitliği geçti. **PASS**.
- **Operational etkisi:** Başarıdan sonra bir hata satırı.
- **Data Output etkisi:** Son başarılı set aynen korundu. TEST'te geçersiz sayı da ayrıca `test_test_invalid_numeric_is_not_tolerated_as_missing` ile reddedildi.

## TEST-11 — Data Output CSV'nin silinmesi

- **Amaç / ön koşul:** Dosyanın yalnızca başarılı veriyle yeniden oluşması; geçici dizinde önceden başarılı set.
- **İşlem:** `test_operational_handover.py::test_11_12_13_deleted_csv_recovery`; yalnızca geçici `data_output.csv` silinir, sonraki çekim başarılı ve başarısız olarak ayrı denenir.
- **Beklenen:** Başarıda dokuz satır yeniden oluşur; başarısızlıkta dosya yok kalır.
- **Gerçek sonuç / durum:** Her iki dal, sonuç kodu ve `data_output_updated` doğrulandı. **PASS**.
- **Operational etkisi:** Eski satır baytları korunarak ikinci başarı/hata satırı eklenir.
- **Data Output etkisi:** Başarıda yeniden oluşturuldu; hata dalında sahte veri oluşmadı.

## TEST-12 — Operational CSV'nin silinmesi

- **Amaç / ön koşul:** Yeni audit başlığı ve geçmiş kaybının açık davranışı; geçici eski set/audit.
- **İşlem:** Aynı kurtarma testinde yalnızca geçici `operational.csv` silinir; başarı/hata dalları denenir.
- **Beklenen:** Yeni başlık ve yalnızca yeni `run_id` içeren tek satır; silinen eski satır geri gelmez.
- **Gerçek sonuç / durum:** İki dalda satır sayısı ve yeni `run_id` doğrulandı. **PASS**.
- **Operational etkisi:** Yeni dosya/başlık/tek satır; eski audit geçmişi kurtarılmadı.
- **Data Output etkisi:** Başarıda güncellendi; başarısızlıkta eski set baytları korundu.

## TEST-13 — Her iki CSV'nin silinmesi

- **Amaç / ön koşul:** İki dosya kaybında sahte set oluşturulmaması; geçici başarılı çalışma.
- **İşlem:** Aynı kurtarma testinde iki geçici CSV silinir; başarı ve bozuk XML dalları denenir.
- **Beklenen:** Başarıda iki CSV; hatada yalnızca yeni hata audit'i, Data Output yok.
- **Gerçek sonuç / durum:** İki dalda dosya/satır/sonuç kontrolleri geçti. **PASS**.
- **Operational etkisi:** Başlık ve yalnızca yeni çağrı kaydı; silinen geçmiş dönmez.
- **Data Output etkisi:** Yalnızca başarı dalında dokuz satırla yeniden oluştu.

## TEST-14 — CSV yazma izni yok

- **Amaç / ön koşul:** Yazma engelinde başarı dönülmemesi; eski mock seti ve audit, `PermissionError` mock'u.
- **İşlem:** `test_operational_handover.py::test_14_snapshot_permission_denied_is_audited` yayın değişimini engeller; `test_14_audit_permission_denied_reports_stderr_and_keeps_history` hem audit ön kontrolünü hem append'i engeller.
- **Beklenen:** `fail / FILE_WRITE_ERROR`, eski set korunur. Audit yazılabiliyorsa hata satırı; audit de engelliyse stderr hatası, yeni satır garantisi yok.
- **Gerçek sonuç / durum:** İki durum, eski dosyalar, geçici dosya temizliği, stderr ve sıfır kaynak çağrısı kontrolleri geçti. **PASS**.
- **Operational etkisi:** Snapshot engelinde yeni hata satırı; audit engelinde dosya geçmişi değişmedi, hata terminalde bildirildi.
- **Data Output etkisi:** İki durumda eski set korundu. Gerçek VM ACL ve dosya tüketici kilitleri ayrıca kabul edilecek.

## TEST-15 — Son başarılı setin korunması

- **Amaç / ön koşul:** Başarısız yeni çekim/yayın önceki seti bozmamalı; başarıyla oluşmuş geçici snapshot.
- **İşlem:** Geçersiz alan, HTTP 404/500, yazma/atomik replace ve geçici CSV doğrulama hataları; `test_single_invalid_live_value_preserves_last_snapshot`, `test_atomic_replace_failure_preserves_snapshot`, `test_temp_validation_failure_preserves_snapshot` ve yeni HTTP testleri.
- **Beklenen:** Hata sonucu, `data_output_updated=false`, eski snapshot baytları aynı.
- **Gerçek sonuç / durum:** İlgili tüm parametreler ve koruma kontrolleri geçti. **PASS**.
- **Operational etkisi:** Yazma mümkünken her çağrıya bir satır; eski geçmiş korunur.
- **Data Output etkisi:** Başarısız yeni set eski başarılı seti değiştirmedi.

## TEST-16 — Aynı anda iki çalıştırma

- **Amaç / ön koşul:** İşletim sistemi kilidiyle ikinci çağrının yayınının engellenmesi; geçici kökte gerçek Windows kilidi.
- **İşlem:** `test_pipeline.py::test_overlapping_invocation_is_audited_and_does_not_publish`; kilit tutulurken ayrı Python süreci TEST çağrısı başlatır.
- **Beklenen:** İkinci süreç çıkışı `1`, `LOCKED`; yayın yok. Kilit bırakılınca yeni çağrı başarılı.
- **Gerçek sonuç / durum:** Gerçek süreçler arası kilit, audit ve eski kilit kalmaması doğrulandı. **PASS**.
- **Operational etkisi:** Engellenen çağrı bir hata satırı ekledi; sonraki çağrı ayrıca kaydedildi.
- **Data Output etkisi:** Kilitli çağrıda oluşturulmadı; kilit sonrası normal yayın mümkün.

## TEST-17 — TEST / LIVE izolasyonu

- **Amaç / ön koşul:** Karşı ortam dosyalarına dokunulmaması; karşı dizinde sentinel CSV baytları.
- **İşlem:** `test_pipeline.py::test_environment_files_are_isolated`; TEST ve mock LIVE ayrı parametrelerdir.
- **Beklenen:** Yalnızca seçilen ortam yazılır, karşı ortam baytları aynı kalır.
- **Gerçek sonuç / durum:** İki yönde dosya sözlüğü/bayt eşitliği geçti. **PASS**.
- **Operational etkisi:** Seçilen ortamda yeni kayıt; karşı ortamın audit'i değişmedi.
- **Data Output etkisi:** Seçilen ortam yayımlandı; karşı ortam snapshot'ı değişmedi.

## TEST-18 — URL'yi conf.txt üzerinden değiştirme

- **Amaç / ön koşul:** Kaynak taşınmasında Python değişmemesi; geçici config ve yeni mock yanıt.
- **İşlem:** `test_pipeline.py::test_new_indicator_url_and_fields_need_no_python_change`; TTKOM URL/sembol/alan/kök/kayıt yolu değiştirilir.
- **Beklenen:** Yeni URL sorgulanır; üç benzersiz kaynak, dokuz gösterge ve yeni TTKOM değeri.
- **Gerçek sonuç / durum:** Yeni kaynak kullanıldı; `source_count=3`, TTKOM `61.25`, `success`. **PASS**.
- **Operational etkisi:** Yeni kaynak bilgileriyle bir başarı kaydı.
- **Data Output etkisi:** Yeni yapılandırmadan gelen TTKOM ile tam set yayımlandı.

## TEST-19 — Aynı URL'yi bir kez sorgulama

- **Amaç / ön koşul:** Ortak kaynakların yinelenmemesi; dokuz gösterge iki başarılı URL paylaşır.
- **İşlem:** `test_pipeline.py::test_live_success_deduplicates_fetch_and_parse`; HTTP ve parse sayıları izlenir.
- **Beklenen:** Her benzersiz kaynak bir kez fetch ve bir kez parse edilir.
- **Gerçek sonuç / durum:** İki fetch, iki parse, iki benzersiz URL doğrulandı. **PASS**.
- **Operational etkisi:** Tek başarı satırı, `source_count=2`.
- **Data Output etkisi:** Dokuz gösterge yayımlanır. Retry gereken çalışmalarda aynı başarısız kaynağın tekrar istenmesi beklenir; bu senaryo hatasız çekimi ölçer.

## TEST-20 — Output dizini hiç yok

- **Amaç / ön koşul:** Temiz kurulumda klasörlerin oluşturulması; geçici kökte `output` yok.
- **İşlem:** `test_operational_handover.py::test_20_missing_output_directory_is_created`; başarılı mock LIVE.
- **Beklenen:** Seçilen ortam klasörü ve iki CSV oluşur, diğer ortam oluşturulmaz.
- **Gerçek sonuç / durum:** Bir audit satırı, dokuz veri satırı ve TEST klasörünün oluşmaması doğrulandı. **PASS**.
- **Operational etkisi:** Klasör/başlık ve ilk başarı satırı oluştu.
- **Data Output etkisi:** İlk başarılı set oluştu.

## TEST-21 — Bozuk veya eksik konfigürasyon

- **Amaç / ön koşul:** Güvensiz/eksik yapılandırmada ağ/yayın yapılmaması; geçici dosyalar.
- **İşlem:** `test_21_malformed_or_incomplete_config_has_safe_audit` (`test_operational_handover.py`), ayrıca `test_missing_config_uses_separate_failure_audit`, `test_live_bad_config_is_audited_before_http` (`test_pipeline.py`) ve `test_missing_required_flag_is_still_a_configuration_error` (`test_dynamic_indicators.py`). Gösterge bölümünü tamamen silmek artık geçerli bir kapsam değişikliğidir; konfigürasyon hatası değildir.
- **Beklenen:** `CONFIG_ERROR`, HTTP yok; OUTPUT okunamıyorsa `logs/live/operational.csv`, güvenilir OUTPUT varsa normal audit.
- **Gerçek sonuç / durum:** Bozuk/eksik INI, bulunmayan dosya/bölüm, boş LIVE eşlemesi ve güvenlik ayarları kontrolleri geçti. **PASS**.
- **Operational etkisi:** Uygun normal veya güvenli alternatif konumda tek hata satırı.
- **Data Output etkisi:** Yeni set oluşmaz; mevcut setli örneklerde baytlar korunur.

## TEST-22 — Operational geçmişinin korunması

- **Amaç / ön koşul:** Başarı/hata karışımında append-only ve çağrı başına tek satır; geçici LIVE/mock.
- **İşlem:** `test_operational_handover.py::test_22_live_history_survives_success_failure_success`; başarı → XML hatası → başarı. TEST akışı ayrıca `test_audit_is_one_append_per_run_and_snapshot_replaces` ile kontrol edilir.
- **Beklenen:** Üç farklı run_id, sıralı `success/fail/success`; her eklemede eski baytlar önek olarak korunur.
- **Gerçek sonuç / durum:** Satır sırası, run_id eşleşmesi, önceki baytlar ve son dokuz satırlı set geçti. **PASS**.
- **Operational etkisi:** Üç çağrı için tam üç satır; geçmiş yeniden yazılmadı.
- **Data Output etkisi:** Yalnızca başarılı çağrılar yayımladı; hata ara set oluşturmadı.

## Ek BAT doğrulaması

`tests/test_bat_launchers.py`: İki BAT için başarı `0`, özel hata `7`, Python istisnası `1`, eksik `.venv` `2` olmak üzere **8 test örneği PASS**. Gerçek BAT dosyaları, boşluk ve `!` içeren geçici klasörde başka çalışma dizininden `cmd.exe` ile çağrıldı. Uygulama yerine zararsız geçici bir Python programı kullanıldı; kendi `.venv` yorumlayıcısı, `--mode live/test`, doğru çalışma klasörü ve çıkış kodu doğrulandı. Gerçek LIVE ağına gidilmedi.

## Dinamik gösterge senaryoları — 18 Kasım 2026

`tests/test_dynamic_indicators.py` içindeki **28 test örneğinin tamamı PASS**. İşlemler geçici konfigürasyon ve CSV'lerle, mock kaynaklarla gerçekleştirildi; gerçek `conf.txt`, output ve vendor dosyaları değiştirilmedi.

| Senaryo / otomatik test | İşlem ve beklenen sonuç | Gerçek sonuç | Operational etkisi | Data Output etkisi |
| --- | --- | --- | --- | --- |
| Mevcut dosyanın kapsamı / `test_current_configuration_selects_only_its_declared_indicators` | Mevcut gerçek konfigürasyonu TEST ayarları olarak yükle; seçilen bölümler dosyadakilerle birebir olsun. | **PASS**; ağ/dosya girdisi okunmadan kapsam eşitliği doğrulandı. | Bu ayar testi run çağırmaz; kayıt yazmaz. | Bu ayar testi dosya yazmaz. Mevcut kapsamla dokuz satırlı mock akış diğer mevcut testlerde geçti. |
| EUR silme ve geri ekleme / `test_remove_and_restore_eur_replaces_snapshot_and_keeps_other_environment` | Başarılı setten sonra bölümü sil: 8 satır; geri ekle: 9 satır. TEST/LIVE ayrı ayrı. | **PASS**, iki modda satır/ad/sıra/sekiz kolon doğrulandı. | Mod başına üç başarı satırı; eski baytlar ve karşı ortam audit'i korundu. | EUR yalnızca silindiği başarılı sette yok; diğer ortam değişmedi. |
| Silinen EUR'nun isteği/işlenmesi / `test_removed_eur_is_not_fetched_processed_or_validated` | EUR'ya özel URL tanımla, ilk başarıdan sonra bölümü sil; ortak yanıtta geçersiz EUR değeri bulunsa bile okunmasın. | **PASS**; EUR URL'si çağrılmadı, `EURTRY` işlenmedi, iki ortak URL birer kez istendi. | Sonuç başarılı, eksik alan yok. | Sekiz satır, EUR yok. |
| Çoklu silme / `test_multiple_removed_indicators_leave_remaining_rows` | EUR, TTKOM, yıllık TÜFE'yi sil; TEST/LIVE kalan altı satırı aynı sıra değerleriyle yayımlasın. | **PASS**, iki mod. | Bir başarı satırı/çağrı, required/valid sayısı 6. | Altı doğru gösterge, sıra numaraları değiştirilmedi. |
| URL'nin son kullanıcısını silme / `test_url_is_not_requested_when_all_its_indicators_are_removed` | Ortak BIST test URL'sinin üç göstergesini sil. | **PASS**; yalnızca parite URL'sine tek istek. | Bir başarı satırı, `source_count=1`. | Kalan altı satır. |
| Yeni gösterge / `test_new_indicator_is_included_regardless_of_required_flag` | Yeni bölüm ekle; iki mod ve iki required değeriyle otomatik işle. | **PASS**, dört örnek; yeni değer/yön ve ortak kaynak tekilleştirmesi doğrulandı. | Required sayısı true için 10, false için 9; valid sayısı 10. | İki required değerinde de 10 satır ve aynı sekiz kolon. |
| Eski adlara bağımlılık yok / `test_only_arbitrary_indicator_name_is_supported` | Eski bütün bölümleri kaldırıp yalnızca başka adla tek geçerli bölüm ekle. | **PASS**, iki mod; `sira=42` korundu. | Required/valid 1. | Yalnızca yeni bölümün tek satırı. |
| Silme sonrası LIVE hatası / `test_failed_live_after_removal_preserves_old_set_until_next_success` | EUR'yu sil; kalan zorunlu USD alanını eksik veya geçersiz yap, sonra düzelt. | **PASS**, iki arıza türü. | `success/fail/success`; üç satır, geçmiş korundu. | Hatada önceki dokuz satır baytlarıyla aynı kaldı; sonraki başarıda EUR'suz sekiz satır. |
| İsteğe bağlı gösterge işlenir / `test_required_false_does_not_disable_existing_live_indicator` | Mevcut USD'yi false yap; geçerli değeri yine yayımlansın. | **PASS**; valid 9, required 8. | Bir başarı satırı. | USD dahil dokuz satır. |
| İsteğe bağlı eksik veri / `test_optional_missing_data_is_not_required_but_row_is_retained` | Sembol/değer/değişim/eşlemeyi eksilt; iki modda ve `test_allow_nan=false` ile işle. | **PASS**, sekiz örnek; false bayrağı satırı devre dışı bırakmadı. | Başarı, eksikler kayıtlı; required/valid 8. | Dokuz satır; yalnızca ilgili eksik alanlar NaN. |
| Mevcut sayı hata yönetimi / `test_optional_invalid_number_still_uses_existing_error_handling` | İsteğe bağlı göstergenin değerini sayısal olmayan metin yap. | **PASS**, iki modda `INVALID_VALUE`. | Başarıdan sonra hata kaydı. | Eski set baytları korundu. |
| Hiç bölüm yok / `test_no_indicator_sections_is_a_config_error_and_preserves_snapshot` | Bütün gösterge bölümlerini sil. | **PASS**; `CONFIG_ERROR`, HTTP yok. | Bir hata satırı daha eklenir. | Önceki başarılı set korunur. |
| required alanı eksik / `test_missing_required_flag_is_still_a_configuration_error` | Mevcut bölümde yalnızca required anahtarını sil. | **PASS**; `CONFIG_ERROR`, HTTP yok. | Bir hata satırı. | Yeni set oluşmaz. |

Dinamik gösterge testleri sentetik eski kapsamı sınar. Güncel gerçek dosyada yıllık/aylık TÜFE bölümleri kaldırılmış ve tek TÜFE ENDEKSİ eklenmiştir. Endeksin `symbol` ve `value_field` alanları kullanıcının daha sonra doldurması için boştur. Gerçek LIVE başarısı bu testlerle iddia edilmez.

## TÜFE endeksi — 20 yeni test örneği

`tests/test_cpi_index.py` içindeki testlerin tamamı **PASS**. Kaynak isimleri/değerleri açıkça sentetiktir; gerçek kaynak eşlemesi doğrulanmış gibi kullanılmaz.

| Senaryo / test | Uygulanan işlem | Gerçek sonuç ve CSV etkisi |
| --- | --- | --- |
| Konfigürasyon / `test_actual_config_has_one_cpi_index_and_no_unsupported_monthly_or_annual_cpi` | Gerçek konfigürasyonu TEST/LIVE ayarları olarak yükle. | **PASS**; tek endeks, PiyasaKod=28, ekonomi/altbar, benzersiz sıra ve sekiz bölüm; eski iki TÜFE yok. Ayar testi dosya yazmaz/HTTP yapmaz. |
| Değer gösterimi / `test_index_value_publishes_without_percentage_or_direction` | TEST/LIVE ve required true/false kombinasyonları; `test_allow_nan=false`. | **4 PASS**; sekiz kolon/satır, endeks VERI2=sentetik 1234.56; VERI3/VERI4=NaN; geçerli endeks eksik sayılmaz. Çağrı başına bir audit satırı. |
| Silme/geri ekleme / `test_index_remove_restore_preserves_other_indicators_and_environment` | İki modda başarılı setten sonra endeksi sil, sonra geri ekle. | **2 PASS**; 8→7→8 satır. Endeks silinince URL istenmez; yedi finansal gösterge ve karşı ortamın iki CSV'si aynı kalır. Audit geçmişi korunarak üç başarı satırı. |
| Hatalı endeks / `test_failed_live_index_preserves_last_success` | Sembol/değer yok, NaN/geçersiz sayı veya HTTP 200 metin engel yanıtı ver. | **5 PASS**; MISSING_REQUIRED_DATA, INVALID_VALUE veya XML_PARSE_ERROR; önceki CSV baytları korunur, bir hata audit satırı eklenir. |
| Diğer gösterge zorunluluğu / `test_other_required_indicator_still_requires_its_change` | USD değişim alanını eksilt. | **PASS**; MISSING_REQUIRED_DATA devam eder, son başarılı set korunur. Endeks desteği diğer göstergeleri gevşetmez. |
| Sahte değişim/yön yok / `test_value_only_index_never_uses_market_change_or_icon` | Sentetik endeks yanıtına yüzde/ikon alanları ekle. | **2 PASS**; `change_meaning=none` ile alanlar kullanılmaz; VERI3/VERI4 yalnızca NaN olur, aylık/yıllık oran hesaplanmaz. |
| Tutarsız ayar / `test_inconsistent_value_only_configuration_is_rejected` | none ile change_field veya reciprocal kullan. | **2 PASS**; HTTP öncesi CONFIG_ERROR, Data Output oluşmaz. |
| CSV son kontrolü / `test_snapshot_validation_cannot_publish_fabricated_change_or_missing_index` | Zorunlu endeksin CSV'sine sahte 0/stabil veya eksik VERI2 koy. | **3 PASS**; yayın reddedilir, eski set korunur. None yalnızca VERI3/VERI4 eksikliğini destekler. |

**Gerçek kaynak kontrolü:** Verilen PiyasaKod=28 adresine GET denendi. HTTP 200 yanıtının içerik türü HTML idi ve XML yerine Matriks IP filtreleme mesajı içeriyordu. Mevcut `bist(1).rtf` içindeki 8.684 ve `parite(1).rtf` içindeki 256 kayıt okuma amacıyla incelendi; TÜFE/endeks eşlemesi bulunamadı. Sembol/değer alanı uydurulmadı. Kullanıcı eşlemeyi daha sonra `conf.txt` üzerinden dolduracağını belirtti. Bu kaynak incelemesi pytest vendor testini çalıştırmak veya gerçek uygulama LIVE akışını başarıyla doğrulamak değildir; gerçek çıktı dosyaları değiştirilmedi.

## Atlanan ve VM'de bekleyen kontroller

| Kontrol | Gerçek sonuç | Durum | CSV etkisi |
| --- | --- | --- | --- |
| `test_real_vendor_fixtures_if_supplied` | `--vendor-fixtures` verilmediği için pytest tarafından atlandı; yerelde RTF bulunması otomatik izin sayılmadı. | **SKIP (1)** | Gerçek veya geçici vendor çalışması yapılmadı. |
| Yetkili VM'de gerçek LIVE | PiyasaKod=28 erişim denemesi IP filtresine takıldı. Endeks sembolü/değer alanı ve başarılı uçtan uca LIVE doğrulanmadı; eski aylık/yıllık bölümler kaldırıldı. | **SKIP — manuel kabul bekliyor** | Gerçek LIVE CSV'sine yazılmadı. |
| Sıfır VM'de Git ve ZIP kurulumu | Kılavuz/dosya uyumu incelendi; henüz yayımlanmamış uzak içerikten kurulum yapılamadı. | **SKIP — yayın/VM kabulü bekliyor** | Gerçek CSV'lere dokunulmadı. |
| Task Scheduler ve servis hesabı | Görev oluşturulmadı; 15 dakika tetikleme, oturum kapalı çalışma, ACL ve tüketici kilidi hedef VM'de doğrulanacak. | **SKIP — manuel kabul bekliyor** | Gerçek CSV'lere dokunulmadı. |

Manuel SKIP satırları pytest'in **1 SKIP** sayısına dahil değildir. Başarısız otomatik test yoktur. Gerçek veri/VM adımları çalıştırılmış veya başarılı kabul edilmiş gibi raporlanmamıştır.
