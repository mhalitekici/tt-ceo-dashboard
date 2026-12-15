# Türk Telekom CEO Dashboard

Matriks XML verilerini tek LIVE çalışmada doğrular. Tüm zorunlu göstergeler geçerliyse `output/borsa_data_output.csv` atomik olarak yenilenir. Hata durumunda son başarılı veri korunur; sonuç `output/operation_log.csv` dosyasına eklenir.

## Proje yapısı

- [matriks/](matriks/) XML verisini alır, gösterge doğrulamalarını yapar ve CSV dosyalarını üretir.
- [ticker/](ticker/) doğrulanmış CSV kopyasını yayımlar. Statik arayüz `ticker/web/` altında yer alır.
- [ticker_tests/](ticker_tests/) Matriks, yayınlama ve ticker arayüzü testlerini içerir.
- `run.bat` ve `main.py` Matriks toplayıcısını başlatır. `config.txt` ile `output/` proje kökündedir.

Ticker kurulumu ve başlatıcıları için [ticker kılavuzuna](ticker/README.md) bakın.

## Windows CMD ile kurulum ve çalıştırma

Python 3.13 veya üzeri ve Matriks tarafından yetkilendirilmiş çıkış IP adresi gerekir.

```bat
cd /d C:\Users\halit\Desktop\tt_ceo_dashboard
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
run.bat
echo %ERRORLEVEL%
```

Sanal ortam zaten kuruluysa oluşturma adımını atlayın. `run.bat` kendi klasörüne geçer ve projenin `.venv\Scripts\python.exe` yorumlayıcısını kullanır. Başka bir dizinden de tam yolu ile çağrılabilir. Çıkış kodları: başarı `0`, uygulama/veri hatası `1`, eksik sanal ortam `2`.

## Yapılandırma

`config.txt` her çalışmada yeniden okunur. Yollar bu dosyanın klasörüne göre çözülür. Yedi gösterge de `required=true` yapılandırılmıştır:

| Gösterge | PiyasaKod | Sembol |
| --- | --- | --- |
| USD | 3 | USDTRY |
| EUR | 3 | EURTRY |
| USD/EUR | 3 | EURUSD |
| GR ALTIN | 3 | GLDGR |
| BIST 100 | 27 | XU100 |
| TTKOM | 4 | TTKOM |
| TCELL | 4 | TCELL |

Bir göstergeyi kaldırmak için ilgili `[INDICATOR:...]` bölümünü tamamen silin. Yeni gösterge eklemek için bir bölümü kopyalayıp URL, sembol, alanlar, ad ve benzersiz sıra değerini düzenleyin. Sonraki başarılı CSV yeni listeyi içerir. Her benzersiz URL çalışma başına bir kez alınır; yeniden denemeler bu sayıya eklenir.

**`required=false` sorguyu kapatmaz.** V6 belgesinden farklı olan mevcut isteğe bağlı gösterge davranışı korunmuştur. İsteğe bağlı göstergenin sembolü/alanı eksikse satırı çıktıya alınmaz; NaN satırı yazılmaz. Hatalı sayı ve kaynak hataları çalışmayı başarısız yapmaya devam eder. Göstergeyi kapatmak için bölümünü silin.

Fiyat her zaman sonlu ve sıfırdan büyük olmalıdır. Günlük değişim sonlu olmalı; negatif, pozitif ve sıfır kabul edilir. Yön `up`, `down` veya `stable` olur. USD/EUR fiyatı EURUSD'nin tersidir; günlük yüzdesi de matematiksel olarak dönüştürülür.

### Gösterge doğrulama eşikleri

Yedi `[INDICATOR:...]` bölümünün her birinde aşağıdaki dört alan bulunur. Şirket tarafından onaylanmış limitler olmadığı için hepsi başlangıçta **boştur**. Boş veya hiç yazılmamış alan yalnızca ilgili isteğe bağlı kontrolü kapatır; sonlu sayı ve `value > 0` kuralları çalışmaya devam eder.

| Parametre | Kabul koşulu | Config değeri |
| --- | --- | --- |
| `min_value` | Yeni değer alt sınıra eşit veya büyük | Pozitif sayı |
| `max_value` | Yeni değer üst sınıra eşit veya küçük | Pozitif sayı |
| `max_daily_change_percent` | Günlük değişimin mutlak değeri sınırı aşmaz | Sıfır veya pozitif sayı |
| `max_jump_percent` | Önceki başarılı CSV fiyatına göre mutlak yüzde değişim sınırı aşmaz | Sıfır veya pozitif sayı |

İş birimi onayından sonra ilgili bölümdeki boş satırları doldurup `config.txt` dosyasını kaydedin; sonraki çalışmada uygulanır. **Aşağıdaki sayılar yalnızca kullanım örneğidir, piyasa önerisi veya onaylı limit değildir.** Örneğin mevcut `[INDICATOR:EUR]` bölümünde yalnızca eşik satırlarını şöyle düzenleyebilirsiniz (diğer alanları koruyun):

```ini
min_value = 10
max_value = 100
max_daily_change_percent = 10
max_jump_percent = 20
```

Bu örnekte `10` ve `100` fiyatları kabul edilir; `9` ve `101` reddedilir. Günlük değişim `+5`, `-5`, `0`, `+10` ve `-10` kabul edilir; `+15` ve `-15` reddedilir. Yüzde değerine `%` işareti eklemeyin. Ondalık için `10.5` yazın; `10,5` yazmayın. `min_value <= max_value` olmalıdır. Sayısal olmayan değerler, NaN/Infinity, geçersiz işaretler ve gösterge bölümündeki bilinmeyen/yanlış yazılmış parametreler `CONFIG_ERROR` üretir. Örneğin `max_daily_change_precent` sessizce yok sayılmaz.

Eşikler dönüşümden sonra, CSV ondalık yuvarlamasından önce uygulanır. USD/EUR için fiyat `1 / EURUSD`, günlük yüzde `-100 * gunlukyuzde / (100 + gunlukyuzde)` olarak hesaplanır; günlük sınır bu dönüşmüş yüzdeye uygulanır. Örneğin kaynak değişim `-10` ise USD/EUR değişimi yaklaşık `+11.1111` olur ve `max_daily_change_percent=10` sınırını aşar.

Sıçrama kontrolü günlük değişimden ayrıdır: `abs(yeni - önceki) / önceki * 100`. Önceki değer, aynı `VERI1` adına ait son başarılı `output/borsa_data_output.csv` dosyasının `VERI2` alanından okunur. Önceki fiyat `100`, yeni fiyat `120` ve sınır `20` ise kabul edilir; `121` reddedilir. Önceki CSV veya o gösterge yoksa yalnızca sıçrama kıyası atlanır ve `source_results` alanına yazılır; diğer kontroller sürer. Mevcut CSV bozuksa ve herhangi bir sıçrama eşiği etkinse çalışma `PREVIOUS_DATA_ERROR` ile başarısız olur.

Yüzde eşiğinin `0` olması kontrolü kapatmaz: günlük sınır `0` yalnızca sıfır değişime, sıçrama sınırı `0` yalnızca önceki fiyatla aynı değere izin verir. Kontrolü kapatmak için değeri boş bırakın.

Zorunlu göstergelerden biri eşiği geçemezse çalışma `failed` olur, önceki dashboard CSV'si korunur ve operasyon kaydına yeni satır eklenir. `error_message` ve `source_results` göstergeyi, reddedilen değeri ve sınırı açıklar. Mevcut `required=false` davranışı eşik hatalarında da korunur: yalnızca eksik sembol/alan atlanır; eşik ihlali çalışmayı başarısız yapar.

HTTP ayarları korunmuştur: istek başına `30` saniye timeout, ilk isteğe ek en fazla `3` yeniden deneme, arada `5` saniye bekleme. 408/425/429/500/502/503/504 ve geçici bağlantı hataları yeniden denenir. Kalıcı HTTP hataları ve TLS sertifika hataları tekrar edilmez. `retry_count` gerçekten yapılan ek denemelerin toplamıdır. XML ve veri doğrulama hataları HTTP retry başlatmaz.

## CSV dosyaları

UTF-8 BOM, virgül ayırıcı, standart CSV tırnaklama ve noktalı ondalık kullanılır. Tarihler `Europe/Istanbul` saat diliminde `GG/AA/YYYY SS:DD` biçimindedir.

Dashboard dosyasının sekiz kolonu:

```csv
INSERT_TIMESTAMP,TIP,YERLESIM,SIRA,VERI1,VERI2,VERI3,VERI4
```

Operasyon dosyasının on bir kolonu:

```csv
execution_timestamp,run_id,mode,status,source_results,retry_count,duration_ms,required_count,valid_count,output_code,error_message
```

`mode=LIVE`; durum `success` veya `failed` olur. `source_results` her piyasa, HTTP/XML sonucu ve sembolün okunabilir açıklamasını tek hücrede tutar. `error_message` gösterge adı ve reddetme sebebini içerir. Geçmiş operasyon satırları değiştirilmez. Tanınmayan veya tamamlanmamış mevcut log dosyasına veri eklenmez; dosya korunur ve hata bildirilir.

İlk başarılı LIVE çalışmaya kadar dashboard CSV'si oluşmaz. `output/.run.lock` ve `output/operation_log.csv.lock` OS kilit dosyalarıdır; içeriklerindeki tek bayt bir hata veya eski kilit anlamına gelmez. Kilit süreç bitince işletim sistemi tarafından bırakılır.

## Windows Task Scheduler

Mevcut görevin eylemi yeni `C:\Users\halit\Desktop\tt_ceo_dashboard\run.bat` yolunu çağırmalıdır. Örnek eylem alanları:

- Program/script: `C:\Windows\System32\cmd.exe`
- Add arguments: `/d /c ""C:\Users\halit\Desktop\tt_ceo_dashboard\run.bat""`
- Start in: `C:\Users\halit\Desktop\tt_ceo_dashboard`

Mevcut DEV periyodu 5 dakikadır; hedef canlı ortam periyodu 15 dakikadır. Zamanlamayı Task Scheduler yönetir. Bu düzenlemede mevcut görev değiştirilmedi. Görev hesabının Matriks erişimi ve output yazma izni olmalıdır; MSTR hesabı CSV'leri okuyabilmelidir.

## Operasyon

Başarı/hata sonucunu `output/operation_log.csv` son satırından ve CMD çıkış kodundan inceleyin. Veri hatasında dashboard CSV'si son başarılı veride kalır. HTTP 200 tek başına başarı değildir: Matriks IP filtreleme metni XML olarak kabul edilmez.

MicroStrategy e-posta alarmı veya kurumsal e-posta/SMS sistemi haricen yapılandırılmalıdır. Son satırdaki `status=failed` ve son `execution_timestamp` üzerinden 30 dakika boyunca yeni kayıt olmaması kuralları dış sistemde denetlenir. Python içinde alarm gönderimi bulunmaz.
