# Türk Telekom CEO Dashboard

`run.bat` tek döngüde yedi göstergeyi Forinvest TEST servisinden toplar, CSV’yi doğrular, işlem kaydını ekler ve makbuzu doğrulayarak ticker’ı yayımlar. **Üretim onayı yok.** TEST çıktılarını kurumsal yayın sistemlerine bağlamayın.

## Windows kurulumu

Yeni kurulumda proje kökünde PowerShell ile çalıştırın.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

`.env` erişimini görev hesabı, dosya sahibi, SYSTEM ve yöneticilerle sınırlayın. `FORINVEST_USERNAME` ve `FORINVEST_PASSWORD` değerlerini yalnızca bu dosyaya güvenli bir düzenleyiciyle girin. Parolaları, tedarikçi belgelerini ve çıktıları Git’e eklemeyin.

Tek çalıştırma için `run.bat` dosyasına çift tıklayın veya `.\run.bat` çalıştırın. Sanal ortamı etkinleştirmek gerekmez.

## Otomatik çalışma

Yetkili kullanıcıyla proje kökünde `.\install-task.ps1` çalıştırın. Betik **TT CEO Dashboard - Forinvest** görevini kurar veya günceller. `config.txt` içindeki `[SCHEDULER] interval_minutes` değişirse betiği yeniden çalıştırın.

Görev oturum açıldığında ve 15 dakikada bir sınırlı yetkiyle çalışır. Pilde çalışabilir, kaçırılan çalışmayı telafi eder ve çakışan başlatmaları yok sayar. Son Snapshot üzerinden 60 saniye geçmediyse yakın zamanlı ikinci otomatik çağrı atlanır. Terminal açık kalmaz.

Yeniden başlattıktan sonra oturum açın. Elle çalıştırmadan önce son görev zamanını ve işlem kaydını karşılaştırın. Başarıda görev sonucu `0`, durum `success` ve geçerli gösterge sayısı `7` olmalıdır.

```powershell
Get-ScheduledTaskInfo -TaskName 'TT CEO Dashboard - Forinvest' | Select-Object LastRunTime,LastTaskResult,NextRunTime
Import-Csv .\output\operation_log.csv | Select-Object -Last 1 execution_timestamp,status,valid_count,output_code
```

Oturum öncesi çalışma kurulmadı. Gerekiyorsa BT aynı görevi yetkili hizmet hesabıyla, “Kullanıcı oturum açmış olsa da olmasa da çalıştır” seçeneği ve başlangıç tetikleyicisiyle yapılandırıp ayrıca doğrulamalıdır. Windows parolasını betiğe veya dosyaya yazmayın.

## İşletim ve güvenlik

`config.txt` servis adreslerini, başlıkları, zaman aşımını, denemeleri, alanları, gösterge eşiklerini, çıktı yollarını ve ticker ayarlarını içerir. Normalde tek Snapshot isteği yapılır. Bekleme 11 saniyedir, 10 saniyenin altına indirilemez. Tanımlar İstanbul saatiyle 09.00’dan sonra günde bir kez yenilenir. USD/EUR, EURUSD’nin tersinden hesaplanır.

- `output/borsa_data_output.csv` son başarılı veriyi tutar. `output/operation_log.csv` yalnızca yeni satır eklenen işlem kaydıdır.
- `output/.runtime` kilitleri, önbelleği, istek zamanını, makbuzu ve son yayın durumunu (`publisher.json`) içerir. Bu dosyaları silmeyin. Hata halinde önce görev sonucunu ve işlem kaydını kontrol edin.
- IIS veya HTTP kökü olarak yalnızca `output/web` kullanılabilir. Ticker bilgi paneli gerçek kaynak zamanlarını gösterir. IIS için HTTPS ve salt okuma erişimi gerekir.

| Çıkış | Anlam |
|---|---|
| 0 | Başarılı veya yakın zamanlı otomatik tetikleme atlandı |
| 1 | Toplama başarısız |
| 2 | Sanal ortam bulunamadı |
| 3 | Site hazırlığı veya makbuz başarısız |
| 4 | Ticker yayını başarısız veya kilitli |

Üretim için ayrı VM ve çıktı alanı, onaylı adres, üretim hesabı, IP ve lisans teyidi, GAUTRY ve eşik onayları, resmî BIST metni, izinli HTTPS üst adresleri, dağıtım izni ve IIS/MicroStrategy kabulü gerekir. TEST kimlik bilgilerini ve verilerini taşımayın. Üretim yetkisi verilmeden `production_approved` kapalı kalmalıdır.
