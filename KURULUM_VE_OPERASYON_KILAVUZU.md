# Türk Telekom CEO Dashboard — Kurulum ve Operasyon Kılavuzu

Bu belge, henüz Python veya Git kurulu olmayan bir Windows VM üzerinde kurulumu ve günlük işletimi açıklar. Örnek kurulum klasörü `C:\tt_ceo_dashboard` olarak kullanılır; farklı bir klasör seçerseniz komutlarda ve zamanlayıcıda kendi yolunuzu kullanın. Komutları **PowerShell** içinde, gösterilen sırayla çalıştırın; `PS C:\...>` gibi ekran istemlerini yazmayın.

Uygulama her çağrıda bir kez veri aktarır ve kapanır. Matriks XML servislerinden `conf.txt` içinde tanımlı göstergeleri alır; `operational.csv` çalışma geçmişini, `data_output.csv` son başarılı veri setini tutar. Bunlar CSV dosyalarıdır; Excel çalışma kitabı veya XLSX değildir.

**Güncel durum — 18 Kasım 2026:** Gösterge listesi yalnızca `[INDICATOR:...]` bölümlerinden belirlenir. Matriks'in aylık/yıllık TÜFE sağlamadığı bilgisi üzerine bu iki bölüm kaldırılmış, yerine `[INDICATOR:TUFE_ENDEKSI]` eklenmiştir: mevcut kapsam sekiz göstergedir. PiyasaKod=28 denemesinde HTTP 200 ile XML yerine IP filtreleme mesajı gelmiş, iki yerel RTF'de TÜFE bulunamamıştır. Kullanıcının kararıyla gerçek `symbol` ve `value_field` eşlemesi daha sonra doldurulmak üzere boş bırakılmıştır. Şimdilik endeks `required=false` durumundadır; bu, kaynak isteğini veya HTTP/parse hatalarını kapatmaz. Gerçek LIVE veri aktarımı doğrulanmış değildir.

## İçindekiler

1. [Yeni Windows VM ve programlar](#1-yeni-windows-vm-ve-programlar)
2. [Yöntem A: Git ile ilk kurulum](#2-yöntem-a-git-ile-ilk-kurulum)
3. [Yöntem B: Git olmadan ZIP](#3-yöntem-b-git-olmadan-zip)
4. [Ortak kurulum: Sanal ortam ve paketler](#4-ortak-kurulum-sanal-ortam-ve-paketler)
5. [conf.txt ve göstergeler](#5-conftxt-ve-göstergeler)
6. [TEST ve ilk LIVE çalıştırma](#6-test-ve-ilk-live-çalıştırma)
7. [CSV dosyaları ve loglar](#7-csv-dosyaları-ve-loglar)
8. [Her 15 dakikada bir Task Scheduler](#8-her-15-dakikada-bir-task-scheduler)
9. [Otomatik testler](#9-otomatik-testler)
10. [Sorun giderme](#10-sorun-giderme)
11. [Güncelleme ve geri dönüş](#11-güncelleme-ve-geri-dönüş)
12. [GitHub yayın hazırlığı](#12-github-yayın-hazırlığı)
13. [VM kabul ve devir kontrolü](#13-vm-kabul-ve-devir-kontrolü)

## 1. Yeni Windows VM ve programlar

### 1.1. Ön koşullar

Windows yöneticinizle şunları doğrulayın:

- Kurumun desteklediği Windows/Windows Server ve çalışan **Task Scheduler / Görev Zamanlayıcı** hizmeti.
- **Python 3.13.x**, Python standart kütüphanesi ve `requirements.txt` bağımlılıkları.
- Matriks XML adreslerine DNS ve HTTPS/443 erişimi, gerekiyorsa kurum proxy ayarı ve Matriks çıkış IP/lisans yetkisi. Kurulum için GitHub ve paket indirme kaynaklarına veya onaylı paket aynasına erişim.
- Kalıcı yerel diskte `C:\tt_ceo_dashboard` klasörünü oluşturma ve çıktı yazma izni; yeterli disk alanı. Yerel NTFS önerilir. Ağ paylaşımında dosya kilidi ve atomik değiştirme ayrıca doğrulanmalıdır.
- Zamanlanmış işi çalıştıracak Windows hesabı: Python/kaynak kodlarını okuma ve çalıştırma; proje kökündeki `.run.lock`, `output` ve `logs` alanlarına yazma yetkisi. Yapılandırma düzenleme yetkisi yetkili operasyon personeliyle sınırlanmalıdır.
- **Git yalnızca Yöntem A için gerekir. ZIP yönteminde Git kurulması zorunlu değildir.**

VS Code, Anaconda, Docker veya veritabanı gerekmez. VM'nin tarihini ve saatini doğrulayın. CSV zamanları `Europe/Istanbul` ile üretilir; Task Scheduler Windows'ta ayarlı saati kullanır.

### 1.2. PowerShell'i açın, Python'u kontrol edin

Başlat menüsünde **PowerShell** arayıp **Windows PowerShell** uygulamasını açın. Normal aktarım için yönetici terminali gerekmez; program kurulumunda veya `C:\` klasör izinlerinde BT desteği gerekebilir.

```powershell
python --version
```

Beklenen çıktı `Python 3.13.x` biçimindedir. Bulunamazsa veya başka sürüm gösterirse Launcher ile deneyin:

```powershell
py -3.13 --version
```

Bu komut 3.13.x gösteriyorsa kurulumda `py -3.13` kullanın. İki komut da çalışmıyorsa veya Microsoft Store açılıyorsa Python'u aşağıdaki gibi kurun.

### 1.3. Python 3.13.x kurulumu

1. Tarayıcıda [resmî Python Windows indirme sayfasını](https://www.python.org/downloads/windows/) açın.
2. **Python 3.13.x** sürümünü bulun; sayfanın en üstündeki farklı ana sürümü otomatik seçmeyin. VM mimarisine uygun **Windows installer (64-bit)** veya BT'nin belirttiği installer dosyasını indirin. Embeddable paket bu kurulum için uygun değildir.
3. Installer'ı çalıştırın. **Add python.exe to PATH** seçeneğini işaretleyin; **pip** ve **Python Launcher / py launcher** bileşenlerini kurun.
4. İş farklı bir servis hesabıyla çalışacaksa BT ile **Customize installation → Install for all users** ve tüm ilgili hesapların erişebildiği kurulum yeri seçin. Kendi profilinize kurulan Python'a servis hesabı erişemeyebilir. Ayrıntı: [Python 3.13 Windows kurulum belgesi](https://docs.python.org/3.13/using/windows.html#the-full-installer).
5. Kurulum bitince PowerShell'i kapatıp yeniden açın. `py -3.13 --version` komutunu tekrar çalıştırın.

`py` bulunmuyor ama `python` çalışıyorsa `python --version` sonucunun 3.13.x olduğunu doğrulayın; aşağıdaki alternatifler kullanılabilir. Komutlar hâlâ bulunamıyorsa installer **Modify** üzerinden PATH/Launcher ayarlarını kontrol edin ve terminali yeniden açın.

### 1.4. Git kurulumu — yalnızca Yöntem A

```powershell
git --version
```

`git version ...` görünüyorsa hazırdır. Bulunamazsa [resmî Git for Windows indirme sayfasından](https://git-scm.com/downloads/win) uygun installer'ı indirip çalıştırın. Kurulumda Git'in komut satırından kullanılmasına izin veren PATH seçeneğini koruyun; diğer ayarlarda kurum standardı veya varsayılanlar kullanılabilir. PowerShell'i yeniden açıp sürüm komutunu tekrarlayın.

`winget` varsa alternatif komut `winget install --id Git.Git -e --source winget` olabilir. Windows Server'da bulunmayabilir; resmî installer ile devam edin. **ZIP seçecekseniz Git kurulumunu atlayıp 3. bölüme geçin.**

## 2. Yöntem A: Git ile ilk kurulum

Bu bölüm ilk indirme içindir; güncelleme 11. bölümdedir. Hedef klasör doluysa üzerine klonlamayın. PowerShell'de sürücü köküne geçin:

```powershell
cd C:\
```

Projeyi hedef klasöre indirin:

```powershell
git clone https://github.com/mhalitekici/tt-ceo-dashboard.git C:\tt_ceo_dashboard
```

Dosyalar indirilip komut hatasız bitmelidir. Erişim reddinde hedef klasör iznini; bağlantı hatasında GitHub/proxy erişimini kontrol edin. `empty repository` uyarısı kaynakların henüz yayımlanmadığını gösterebilir; depo sahibinden teslimatın `main` dalında yayımlandığını doğrulatın.

```powershell
cd C:\tt_ceo_dashboard
Get-ChildItem
git branch --show-current
git remote -v
```

Dal `main`, uzak adres `https://github.com/mhalitekici/tt-ceo-dashboard.git` olmalıdır. En az `main.py`, `conf.txt`, `requirements.txt`, `run_live.bat`, `run_test.bat`, `KURULUM_VE_OPERASYON_KILAVUZU.md` ve `tests` klasörü bulunmalıdır; diğer Python modülleri de gereklidir.

Eksik dosyada `Get-Location` ile doğru klasörde olduğunuzu kontrol edin; GitHub `main` dosya listesini karşılaştırın. Yanlış dal/uzak adres veya eksik yayın varsa sorumlu geliştiriciye bildirin. Sonra **4. bölüme** geçin.

## 3. Yöntem B: Git olmadan ZIP

**Bu yöntemde Git gerekmez.**

1. Tarayıcıda [GitHub proje sayfasını](https://github.com/mhalitekici/tt-ceo-dashboard) açın; dalın `main` olduğunu kontrol edin.
2. **Code → Download ZIP** seçin ve indirin. Kaynaklar veya bu seçenek görünmüyorsa depo sahibinden yayın durumunu doğrulatın.
3. Dosya Gezgini'nde ZIP'e sağ tıklayıp **Tümünü Ayıkla / Extract All** seçin. Programı ZIP içinden çalıştırmayın.
4. Ayıklanan klasörler içinde **`main.py` dosyasının bulunduğu klasörü** açın. ZIP adını veya iç klasör adını sabit varsaymayın.
5. Dosya Gezgini ile `C:\tt_ceo_dashboard` oluşturun. `main.py` ile aynı düzeydeki bütün proje dosya ve klasörlerini buraya kopyalayın. Mevcut kurulum varsa üzerine yazmayın; 11. bölümü kullanın.
6. Doğru yapı `C:\tt_ceo_dashboard\main.py` olmalıdır. `C:\tt_ceo_dashboard\tt-ceo-dashboard-main\main.py` gibi fazladan klasör düzeyi olmamalıdır.

PowerShell ile ayıklamak isterseniz aşağıdaki örnek ZIP yolunu indirdiğiniz **gerçek dosyanın yolu** ile değiştirin. Hedef inceleme klasörü boş/yeni olmalıdır:

```powershell
Expand-Archive -LiteralPath 'C:\Indirmeler\indirdiginiz-gercek-dosya.zip' -DestinationPath 'C:\TT_ZIP_INCELEME'
Get-ChildItem -LiteralPath 'C:\TT_ZIP_INCELEME' -Recurse -Filter main.py
```

Bulunan `main.py` klasörünü Gezginde açıp 5. adımdaki kopyalamayı yapın. Bulunamazsa doğru proje ZIP'ini ve indirmenin tamamlandığını kontrol edin. Son kontrol:

```powershell
cd C:\tt_ceo_dashboard
Test-Path .\main.py
Test-Path .\conf.txt
Test-Path .\requirements.txt
Test-Path .\run_live.bat
Test-Path .\run_test.bat
Test-Path .\KURULUM_VE_OPERASYON_KILAVUZU.md
Test-Path .\tests
```

Hepsi `True` olmalıdır. `False` varsa doğru klasörden tam kopyalama yapıldığını kontrol edin. Git olmadan ortak kuruluma devam edin.

## 4. Ortak kurulum: Sanal ortam ve paketler

Git ve ZIP yolları burada birleşir. Sanal ortam uygulamanın Python paketlerini bilgisayardaki diğer uygulamalardan ayrı tutar. Başka makineden `.venv` kopyalamayın; VM'de yeniden oluşturun ([Python venv belgesi](https://docs.python.org/3.13/library/venv.html)).

Önce klasöre geçin:

```powershell
cd C:\tt_ceo_dashboard
```

Python 3.13 ile ortamı oluşturun:

```powershell
py -3.13 -m venv .venv
```

Launcher yoksa ve `python --version` 3.13.x gösteriyorsa yalnızca şu alternatifi kullanın:

```powershell
python -m venv .venv
```

Sessiz bitmesi normaldir. Ortamı kontrol edin:

```powershell
.\.venv\Scripts\python.exe --version
Test-Path .\.venv\Scripts\python.exe
```

Python 3.13.x ve `True` beklenir. Yanlış sürümde ortam oluştuysa görevi durdurup `.venv` klasörünü farklı adla saklayın; doğru Python ile yeniden oluşturun. Paketleri yükleyin:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`Successfully installed ...` veya `Requirement already satisfied ...` beklenir. Sabitlenmiş paketler `defusedxml` (güvenli XML), `striprtf` (RTF), `tzdata` (saat dilimi), `pytest` (testler) paketleridir; diğer işlemler standart kütüphaneyi kullanır.

`No module named pip` hatası varsa önce yerleşik kurucuyu kullanıp kurulumu tekrarlayın:

```powershell
.\.venv\Scripts\python.exe -m ensurepip --upgrade
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Kurulum kontrolü:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import defusedxml, striprtf, tzdata, pytest; print('Bagimliliklar hazir')"
```

`No broken requirements found.` ve `Bagimliliklar hazir` görünmelidir. İnternet/proxy/paket hatasında 10. bölüme bakın; BT'den onaylı paket aynası veya erişim isteyin. Sürümleri rastgele değiştirmeyin, TLS doğrulamasını kapatmayın.

**`Activate.ps1` ve PowerShell çalıştırma politikası değişikliği gerekmez.** Python dosyası doğrudan çalıştırılır.

## 5. conf.txt ve göstergeler

### 5.1. Açma ve kaydetme

Dosya `C:\tt_ceo_dashboard\conf.txt` konumundadır. Görevi devre dışı bırakıp çalışan aktarımın bitmesini bekleyin. Mevcut değerleri koruyun; önce yedek alın:

```powershell
cd C:\tt_ceo_dashboard
$configBackup = Join-Path $env:TEMP ('tt-conf-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.txt')
Copy-Item -LiteralPath .\conf.txt -Destination $configBackup
$configBackup
notepad .\conf.txt
```

Yedek yolu ekranda görünür; kaydedin ve kalıcı kopyayı kurumun güvenli alanında saklayın. Not Defteri'nde **Ctrl+F** ile gösterge bölümünü bulun; URL veya sembol değerini değiştirin. **Farklı Kaydet → UTF-8 → Dosya türü: Tüm Dosyalar** seçerek aynı `conf.txt` adına kaydedin; `conf.txt.txt` oluşturmayın. Değerleri tırnak içine almayın, açıklamaları ayrı `;` satırlarına yazın. Yeni yapılandırma sonraki çağrıda okunur.

Göreli yollar **kullanılan `conf.txt` dosyasının bulunduğu klasöre** göredir. Alternatif yapılandırma geliştiriciyle koordine edilerek `--config 'D:\TT\conf.txt'` ile seçilebilir; göreli çıktı, girdi ve log konumları da o klasöre göre değişir.

### 5.2. Mevcut kapsam ve eksikler

| Gösterge / bölüm | Korunan eşleme veya yapılacak iş |
| --- | --- |
| USD / `INDICATOR:USD` | `USDTRY`, `son`, `gunlukyuzde`, `direct` |
| EUR / `INDICATOR:EUR` | `EURTRY`, `son`, `gunlukyuzde`, `direct` |
| USD/EUR / `INDICATOR:USD_EUR` | `EURUSD`, `son`, `gunlukyuzde`, `reciprocal` |
| GR ALTIN / `INDICATOR:GR_ALTIN` | `GLDGR`, `son`, `gunlukyuzde`, `direct` |
| BIST 100 / `INDICATOR:BIST_100` | Mevcut dosyada `XU100`, `son`, `gunlukyuzde`, `direct`; URL'de `PiyasaKod=27`. |
| TTKOM / `INDICATOR:TTKOM` | `TTKOM`, `son`, `gunlukyuzde`, `direct` |
| TCELL / `INDICATOR:TCELL` | `TCELL`, `son`, `gunlukyuzde`, `direct` |
| TÜFE ENDEKSİ / `INDICATOR:TUFE_ENDEKSI` | PiyasaKod=28; `symbol` ve `value_field` doğrulanmadığı için boş. `change_field` boş, `change_meaning=none`, `transform=direct`, `sira=8`. |

Bu tablo mevcut dosyanın içeriğidir; sabit uygulama listesi değildir. Bir göstergeyi kaldırmak için bölüm başlığından sonraki bölüm başlığına kadar bütün `[INDICATOR:...]` bölümünü silin. Yeni göstergeyi aynı alan yapısıyla ve benzersiz `sira` değeriyle ekleyin. Bilinmeyen sembol/alanları tahmin etmeyin. Bağlı Ortaklık ve haberler mevcut yapılandırmada tanımlı değildir.

PARİTELER için korunan adres:

```text
https://web.matriksdata.com/FinanceDataCenter/DataXML/OnlineDBMatriks.aspx?PiyasaKod=3
```

BIST için korunan adres (TTKOM ve TCELL):

```text
https://web.matriksdata.com/FinanceDataCenter/DataXML/DelayDBMatriks.aspx?PiyasaKod=4
```

Mevcut dosyada BIST 100, yukarıdaki TTKOM/TCELL adresinden farklı olarak `DelayDBMatriks.aspx?PiyasaKod=27` adresini kullanır. Yapılandırmada tuttuğunuz zorunlu göstergelerin URL, tam sembol, değer/değişim alanı ve değişim anlamını yetkili kaynakla doğrulayın. TÜFE değişimini kaynaksız sıfır kabul etmeyin; yüzde ve yüzde puan ayrımını kaynak/dashboard sorumlusuyla netleştirin.

TÜFE endeksi adresi:

```text
https://web.matriksdata.com/FinanceDataCenter/DataXML/OnlineDBMatriks.aspx?PiyasaKod=28
```

Bu gösterge yalnızca endeks seviyesini gösterir; aylık veya yıllık enflasyon hesaplamaz. Gerçek XML'deki sembolü `symbol`, endeks seviyesinin alan adını `value_field` satırına yazın; **ikisi de doğrulanmalıdır**. Endeks zorunlu olacaksa eşleme tamamlanınca `required=true` yapın. Değişim bilinçli kullanılmadığı için `change_field` boş ve `change_meaning=none` kalır. Geçerli endeks değeri `VERI2` olur, `VERI3` ve `VERI4` her zaman `NaN` yazılır; `0` veya `stabil` üretilmez. `test_file` da uygun izinli RTF sağlanana kadar boştur. XML eşlemesi tamamlanmadan bu satırın gerçek veri içerdiğini varsaymayın.

### 5.3. Ayar tablosu

| Ayar | İşlev |
| --- | --- |
| Gösterge `url` | Yalnızca o göstergenin HTTP(S) XML adresi; LIVE kullanır. |
| `symbol` | XML'deki tam sembol; otomatik tahmin yoktur. |
| `value_field` | Son değerin alanı/yolu; doğrulanmış örneklerde `son`. |
| `change_field` | Değişimin alanı/yolu; doğrulanmış örneklerde `gunlukyuzde`. Yalnızca değer gösteriminde boş bırakılır ve `change_meaning=none` ile belirtilir. |
| `change_meaning` | Kaynak değişiminin gerçek anlamı; ters kur için `daily_percent`. `none`, `transform=direct` ile yalnızca değer gösterir; değişim/yön üretmez. |
| `transform` | `direct`: doğrudan değer; `reciprocal`: ters kur fiyatı ve yüzdesi. |
| `tip` | CSV kategorisi: mevcut `doviz`, `borsa`, `ekonomi`. |
| `yerlesim` | CSV yerleşimi; mevcut `altbar`. |
| `sira` | Benzersiz sıralama; mevcut 1–9. |
| `veri1` | Görünen gösterge adı. |
| `decimal_places` | `VERI2` ondalık basamak sayısı, 0–18. |
| `change_decimal_places` | `VERI3` ondalık basamak sayısı, 0–18. |
| `required` | `true`: mevcut gösterge zorunludur; LIVE'da eksik verisi yayını engeller. `false`: gösterge yine işlenir/yazılır, eksik alanları `NaN` olabilir. Bölümü silmekten farklıdır. |
| `test_file` | TEST'in okuduğu yerel RTF yolu; LIVE kullanmaz. |
| `[GENERAL] timeout_seconds` | HTTP soket işlemi zaman aşımı, varsayılan 30 saniye; tüm çalışmanın toplam süre sınırı değildir. |
| `[GENERAL] max_retries` | İlk istek dışındaki ek denemeler; 3 ise toplam en fazla 4 deneme. |
| `[GENERAL] retry_delay_seconds` | Ek denemeler arasındaki bekleme, varsayılan 5 saniye. |
| `[GENERAL] max_source_bytes` | Kaynak başına sınır; mevcut 10.000.000 bayt. |
| `[GENERAL] interval_minutes` | Aralık bilgisi; 15 değerini değiştirmek Windows görevini değiştirmez. |
| `[GENERAL] timezone` | CSV sözleşmesi için `Europe/Istanbul`. |
| `[OUTPUT] test_directory`, `live_directory` | Ayrı çıktı klasörleri; `output/test`, `output/live`. Aynı/iç içe olamaz. |
| `[OUTPUT] operational_filename`, `data_filename` | Birbirinden farklı CSV dosya adları. |
| `[VALIDATION] test_allow_nan` | TEST'te beklenen eksik alanlara izin; mevcut `true`. |
| `[VALIDATION] live_allow_nan` | Her zaman `false`; zorunlu LIVE verisinin kontrolünü gevşetmez. İsteğe bağlı alanların eksikliği `required=false` ile belirlenir. |
| `[VALIDATION] preserve_last_success` | Her zaman `true`; son başarılı set korunur. |
| `[XML] root_tag`, `record_path`, `symbol_field`, `source_date_field` | Varsayılan kök/kayıt/sembol/tarih yolları: `dataveri`, `./data`, `sembol`, `tarih`. Gösterge bölümünde ezilebilir. |

Farklı XML yapısında yolları kaynak sorumlusuyla doğrulayın. Namespace varsa ElementTree `{namespace-URI}alan` yolu kullanılır. Aynı URL'yi kullanan göstergelerde XML kökü aynı olmalıdır.

### 5.4. Örnek: TTKOM başka XML servisine taşınırsa

1. Yeni servisin gerçek, yetkili URL'sini ve XML alanlarını sağlayıcıdan alın. Görev kapalı ve mevcut aktarım bitmişken yapılandırmayı yedekleyin.
2. Not Defteri'nde `[INDICATOR:TTKOM]` bölümündeki `url = ...` satırını yeni adresle değiştirin. TCELL taşınmadıysa onun ayarını koruyun.
3. Yeni kaynakta tam sembol hâlâ `TTKOM`, değer `son`, değişim `gunlukyuzde` ise bunları koruyun. Yapı farklıysa aynı bölümde `symbol`, `value_field`, `change_field`, `change_meaning` ve gerektiğinde XML yollarını doğrulanmış değerlerle değiştirin.
4. UTF-8 kaydedip 6. bölümdeki LIVE komutunu çalıştırın. Beklenen sonuç `success / data_output_updated=true` ve yapılandırmaya uygun satır/değer sayısıdır. Dokuz gösterge de eksiksizse `valid_count=9` olur. Hata varsa eski set korunur; yedeği geri alın ve adres/alanları doğrulatın.

Python kodu değişmez. Aynı URL, hatasız çalışmada bir kez indirilip parse edilir; geçici hatada yalnızca hatalı kaynak tekrar denenir.

Mevcut dosyada parola/token bulunmamış, açık URL ve doğrulanmış eşlemeler korunmuştur. İleride URL gizli anahtar/JWT veya kurum içi gizli adres içerirse public depoya koymayın; geliştiriciyle environment variable veya Git dışı yapılandırma çözümünü hazırlayın. Mevcut okuyucu environment variable ifadelerini kendiliğinden çözmez. `.env` bu teslimat için gerekli değildir ve oluşturulmamıştır.

### 5.5. Gösterge silme, geri ekleme ve required

Örneğin `[INDICATOR:EUR]` bölümünü bütünüyle silip kaydederseniz EUR işlenmez, EUR için alan doğrulanmaz ve yalnızca ona ait bir URL varsa artık istenmez. Aynı URL'yi USD gibi başka göstergeler de kullanıyorsa ortak kaynak bir kez istenmeye devam eder. Sonraki başarılı çalışmada eski CSV yerini EUR satırı olmayan tam sete bırakır. Başarısız LIVE çalışmasında ise eski başarılı CSV, önceki EUR satırı dahil, aynen korunur. EUR bölümünü geri eklemek sonraki başarılı çalışmada satırı da geri getirir; diğer `sira` değerleri kendiliğinden değiştirilmez.

`required=false` satırı silmez ve isteği kapatmaz. Sağlam kaynakta eksik sembol/değer/değişim için satırdaki ilgili sayısal alanlar `NaN` olabilir; geçersiz sayı, HTTP, dosya okuma ve XML parse hataları yine başarısızlıktır. `required=true` gösterge eksikliği LIVE yayını engeller; TEST'teki `test_allow_nan` davranışı korunur. Yeni `enabled` ayarı yoktur. Hiç gösterge bölümü kalmazsa `CONFIG_ERROR` verilir ve önceki set korunur.

Operational `required_count` yüklenen yapılandırmadaki `required=true` sayısı, `valid_count` ise eksiksiz tüm göstergelerin sayısıdır; isteğe bağlı geçerli göstergeler nedeniyle ikisi farklı olabilir. Yapılandırma yüklenememişse zorunlu sayı henüz belirlenemediği için `required_count=0` kalır.

### 5.6. Kısa kullanım: Kaldırma ve yeni gösterge ekleme

Önce zamanlanmış görevi durdurup mevcut çağrının bitmesini bekleyin, `conf.txt` yedeği alın. PowerShell'de `notepad C:\tt_ceo_dashboard\conf.txt` ile dosyayı açın.

**A. EUR'yu tamamen kaldırma:** `[INDICATOR:EUR]` satırını bulun. Bu başlık dahil, `[INDICATOR:USD_EUR]` başlığından **önceki** son `change_decimal_places = 4` satırına kadar silin. `[INDICATOR:USD_EUR]` başlığını silmeyin; bu ayrı bir göstergedir. Bölümlerin sırasını değiştirdiyseniz genel sınır bir sonraki bölüm başlığıdır. Sadece `required=false` yapmak EUR'yu kaldırmaz; satır yine işlenir ve istek yapabilir.

**B. TÜFE endeksini kaldırma:** `[INDICATOR:TUFE_ENDEKSI]` başlığı, açıklamaları ve bütün ayarları silin. Mevcut dosyada son bölüm olduğu için bu başlıktan dosyanın sonuna kadar kaldırılır. Daha sonra başka bölüm eklerseniz o yeni başlığa dokunmayın. Silinecek bölümün başlangıcı ve sonu:

```ini
[INDICATOR:TUFE_ENDEKSI]
; Aradaki açıklamalar ve bütün ayarlar bu bölüme dahildir.
; ...
veri1 = TÜFE ENDEKSİ
decimal_places = 2
change_decimal_places = 4
```

Dosyayı UTF-8 kaydedin ve çalıştırın:

```powershell
cd C:\tt_ceo_dashboard
.\run_live.bat
$LASTEXITCODE
```

Sonraki **başarılı** çağrı silinen satır olmadan CSV'yi yeniler; başarısız LIVE'da önceki başarılı CSV aynen kalır. EUR veya TÜFE bölümü silinse de `required=false` yapılsa da diğer bölümlerin hesaplaması değişmez. Bölümü yedekten geri koymak sonraki başarılı çağrıda göstergeyi geri getirir.

**C. Yeni gösterge ekleme:** Aşağıdaki bölüm yalnızca şablondur; `<...>` yerlerini yetkili XML'den doğrulanmış bilgilerle değiştirin. `sira=9` mevcut 1–8 kapsamı için boştur; kendi dosyanızdaki diğer sıralarla çakışmadığını kontrol edin. Günlük yüzde alanı gerçekten varsa `daily_percent` kullanın; farklı değişimde gerçek anlamını yazın.

```ini
[INDICATOR:YENI_GOSTERGE]
required = true
url = <dogrulanmis-XML-URL>
test_file =
symbol = <XMLdeki-tam-sembol>
value_field = <deger-alani>
change_field = <degisim-alani>
change_meaning = daily_percent
transform = direct
tip = ekonomi
yerlesim = altbar
sira = 9
veri1 = YENİ GÖSTERGE
decimal_places = 2
change_decimal_places = 4
```

Değişim kullanılmayan bir endeks için yalnızca `change_field` satırını boş, `change_meaning` değerini `none` yapın ve `transform=direct` bırakın. Böylece zorunlu göstergeyse endeks seviyesi hâlâ zorunludur; değişim/yön bilinçli olarak `NaN` olur. Kaydedip BAT'ı çalıştırın; Python veya BAT değişikliği gerekmez. TEST de yapılacaksa `test_file` için gerçek ve izinli RTF yolunu girin.

## 6. TEST ve ilk LIVE çalıştırma

### 6.1. TEST çalıştırma

TEST HTTP kullanmaz; `test_file` alanlarındaki RTF'leri okur. Dağıtım izni doğrulanmamış gerçek RTF/XML dosyaları public Git/ZIP paketinde yoktur. İzinli örnekleri kurumun yetkili kaynağından temin ederek şu konumlara koyun:

```text
C:\tt_ceo_dashboard\input\test\parite(1).rtf
C:\tt_ceo_dashboard\input\test\bist(1).rtf
```

Gerçek RTF gerekir; XML'e `.rtf` uzantısı vermek yeterli değildir. İkili `\bin` içerikli RTF kabul edilmez. Dosyalar yoksa `FILE_READ_ERROR` alınır; sahte kaynak üretilmez. **RTF olmadan otomatik mock testleri çalışabilir; LIVE için RTF gerekmez.**

Gezginde `run_test.bat` dosyasına çift tıklayabilirsiniz. Bitişte pencere kapanabileceği için hata incelemesinde PowerShell kullanın:

```powershell
cd C:\tt_ceo_dashboard
.\run_test.bat
$LASTEXITCODE
```

BAT kendi klasörüne geçer, `.venv\Scripts\python.exe main.py --mode test` çalıştırır. Başarı `0`, uygulama hatası `1`, Python ortamı yoksa `2` döner; Python'un diğer hata kodları da aynen aktarılır. BAT'ta bekleten `pause` yoktur.

Sağlam kaynakta sembol/alan eksikliği veya açıkça boş TEST eşlemesi `NaN` olabilir; tanımlı göstergelerin satırları korunur. Örneğin dokuz zorunlu gösterge tanımlı ve yalnızca altısı eksiksizse `success`, `valid_count=6`, `required_count=9` görülebilir; bu LIVE hazırlığının tamamlandığını göstermez. Dosya okuma/RTF/XML hatası veya geçersiz sayı TEST'i de başarısız yapar ve eski TEST setini korur. Kaynaktan gelen geçersiz `NaN`, eksik alanla aynı değildir.

### 6.2. İlk LIVE çalıştırma

**Önce yapılandırmada tuttuğunuz zorunlu göstergelerin URL, sembol ve değer alanı hazır olmalıdır.** Değişim kullananlarda değişim alanı/anlamı da doğrulanmalıdır; yalnızca değer için `change_field` boş ve `change_meaning=none` kullanılır. TÜFE endeksinin bekleyen iki eşlemesini gerçek XML ile tamamlayın. Kullanılmayacak göstergenin bölümünü bütünüyle kaldırabilirsiniz. Servis hesabının Matriks ağ/IP/lisans erişimini doğrulatın; eksikleri sıfırla veya `live_allow_nan=true` ile atlatmayın.

Gezginde `run_live.bat` dosyasına çift tıklanabilir. İlk kabul ve hata incelemesi için:

```powershell
cd C:\tt_ceo_dashboard
.\run_live.bat
$LASTEXITCODE
```

BAT, kendi `.venv` ortamında `main.py --mode live` çalıştırır. Başarılı terminal JSON'unda `status: success`, `output_code: OK`, `data_output_updated: true` ve çıkış `0` beklenir. Dokuz gösterge de zorunlu ve eksiksizse `valid_count: 9`, `required_count: 9` görülür; bölüm silme/ekleme ve `required` değerlerine göre sayılar değişir. Bazı değerler JSON'da tırnaklı metindir.

CSV'leri kontrol edin:

```powershell
Import-Csv .\output\live\operational.csv -Encoding UTF8 | Select-Object -Last 1 | Format-List
$liveRows = @(Import-Csv .\output\live\data_output.csv -Encoding UTF8)
$liveRows.Count
$liveRows | Format-Table INSERT_TIMESTAMP,SIRA,VERI1,VERI2,VERI3,VERI4
```

Satır sayısı yapılandırmadaki gösterge bölümü sayısıyla aynı olmalıdır: mevcut sekiz bölüm için 8, yalnızca EUR silinirse 7. Zorunlu LIVE son değerleri eksiksiz olmalıdır. `change_meaning=none` satırlarında `VERI3` ve `VERI4` beklenen `NaN` değerleridir; değişim kullanan zorunlu göstergelerde değişim eksikliği yine hatadır. `required=false` satırlarda diğer eksik alanlar da `NaN` olabilir. Kaynak XML ile karşılaştırın. Bir zorunlu veri bile eksik/geçersizse yeni set yayımlanmaz; önceki set korunur. Henüz başarılı set yoksa `data_output.csv` oluşmaz. Hata kodu için 10. bölüme bakın. **Tanımlı kapsamın gerçek LIVE kabulü tamamlanmadan zamanlanmış görevi açmayın.**

## 7. CSV dosyaları ve loglar

### 7.1. Varsayılan yollar

| Ortam | Operational CSV | Data Output CSV | Teknik log |
| --- | --- | --- | --- |
| TEST | `C:\tt_ceo_dashboard\output\test\operational.csv` | `C:\tt_ceo_dashboard\output\test\data_output.csv` | `C:\tt_ceo_dashboard\logs\test\application.log` |
| LIVE | `C:\tt_ceo_dashboard\output\live\operational.csv` | `C:\tt_ceo_dashboard\output\live\data_output.csv` | `C:\tt_ceo_dashboard\logs\live\application.log` |

OUTPUT değiştirilirse yollar `conf.txt` konumuna göre çözülür. Eksik çıktı klasörleri uygun ilk çağrıda oluşturulur. TEST ve LIVE birbirinin dosyalarını değiştirmez.

### 7.2. Operational: Her çalıştırma için bir satır

Başarılı/başarısız her çağrının kaydı dosyanın **sonuna eklenir**; geçmiş satırlar silinmez. Yapılandırma okunamıyorsa veya OUTPUT güvenli değilse kayıt `C:\tt_ceo_dashboard\logs\live\operational.csv` (TEST için `logs\test\operational.csv`) alternatifine yazılmaya çalışılır. Erken hatada `application.log` henüz oluşmamış olabilir.

```text
execution_timestamp,run_id,mode,status,source_results,source_count,retry_count,duration_ms,required_count,valid_count,missing_fields,output_code,error_message,data_output_updated
```

İlk olarak son satırdaki `status`, `output_code`, `error_message`, `missing_fields`, `data_output_updated` ve `run_id` alanlarına bakın. `source_results` kaynak başına HTTP durumu/denemeler/parse sonucunu içerir. Aynı `run_id` teknik logdaki ayrıntıları buldurur. `valid_count` tek başına başarı değildir; yazma da tamamlanmalıdır.

Disk dolu, CSV kilitli veya yazma izni yoksa Operational satırı da yazılamayabilir. Uygulama başarı dönmez; terminalde ve erişilebilen teknik logda `FILE_WRITE_ERROR` bildirir. Yazılamayan diske audit garantisi yoktur; Task Scheduler sonucu ve terminal hatası da incelenmelidir.

### 7.3. Data Output: Son başarılı set

Sekiz sütunlu şema:

```text
INSERT_TIMESTAMP,TIP,YERLESIM,SIRA,VERI1,VERI2,VERI3,VERI4
```

| Sütun | Anlam |
| --- | --- |
| `INSERT_TIMESTAMP` | İstanbul saatiyle `DD/MM/YYYY HH:mm`; bütün gösterge satırlarında aynı. |
| `TIP`, `YERLESIM`, `SIRA`, `VERI1` | Kategori, yerleşim, sıra, görünen gösterge adı. |
| `VERI2` | Son değer; noktalı ondalık, binlik ayırıcı yok. |
| `VERI3` | Kaynaktaki değişim, `%` işareti eklenmez; anlamı `change_meaning` ile doğrulanır. `change_meaning=none` ise `NaN`. |
| `VERI4` | Değişim pozitifse `up`, negatifse `down`, sıfırsa `stabil`; değişim kullanılmıyorsa veya izinli eksiklik varsa `NaN`. |

Yeni başarılı set geçici dosyada doğrulandıktan sonra eski dosyanın yerini atomik alır; önce eski dosyayı silme adımı yoktur. LIVE'da bir zorunlu değer/değişim bile eksikse dosya güncellenmez. Dosyanın mevcut olması son çalışmanın başarılı olduğunu göstermez; son Operational satırı ve tarih birlikte izlenir. Sabit fiyat/eski kaynak tarihi tek başına hata sayılmaz; kaynak tarihleri teknik logdadır.

Sayılar `Decimal`, yuvarlama `ROUND_HALF_UP` ile işlenir. `49,9691` → `49.9691`, `11.000,00` → `11000.00`. Ters kur fiyatı `1 / x`, günlük değişimi `-100 * p / (100 + p)` olur; yalnızca işaret çevrilmez. Ters kur fiyatı pozitif ve kaynak değişimi `-100` değerinden büyük olmalıdır. Doğrudan değerde gerçek sıfır geçerlidir. Yazılan değişim sıfıra yuvarlanırsa yön `stabil` olur.

CSV'ler virgül ayrımlı; yeni dosyalar UTF-8 BOM içerir. Geçmişi korumak için eski BOM'suz Operational yeniden yazılmaz. Excel'de karakter sorunu varsa **Veri → Metin/CSV'den → UTF-8** ile içeri alın; inceleme bitince dosyayı kapatın.

İki CSV arasında veritabanı transaction garantisi yoktur. Yayından sonra disk/yetki sorunu Operational eklemeyi engellerse başarısız sonuç ile `data_output_updated=true` görülebilir. Audit yazılamadıysa teknik log/terminal ve dosya zamanı birlikte değerlendirilir.

### 7.4. CSV silinirse

| Silinen dosya | Sonraki başarılı LIVE | Sonraki başarısız LIVE |
| --- | --- | --- |
| Yalnızca `data_output.csv` | Tanımlı göstergelerle dosya yeniden oluşur; audit satırı eklenir. | Sahte/boş başarı seti oluşmaz; Data Output yok kalır, hata audit'e yazılır. |
| Yalnızca `operational.csv` | Yeni başlık ve yeni çalışma satırı oluşur; Data Output güncellenir. | Yazma mümkünse yeni başlık/hata satırı oluşur; mevcut Data Output korunur. |
| İki CSV | İkisi yeniden oluşturulur. | Yalnızca hata Operational kaydı oluşabilir; Data Output oluşmaz. |

**Silinen Operational geçmişi kendiliğinden geri gelmez; yalnızca kurum yedeğinden kurtarılabilir.** Arıza denemesinde gerçek `output/live` dosyalarını silmeyin; testler geçici dizindedir. Görev durmuşken düzenli güvenli yedek alın; Operational'ı günlük bakımda temizlemeyin.

### 7.5. Log, retry ve kilit

Teknik log `logs\<ortam>\application.log`; 2 MB'ta döndürülür, üç eski teknik log tutulur. **Operational geçmişi bu rotasyona dahil değildir.** XML gövdeleri loglanmaz.

```powershell
Get-Content .\logs\live\application.log -Tail 60 -Encoding UTF8
```

HTTP 408/425/429/500/502/503/504, timeout ve geçici bağlantı hataları tekrar denenir. 403/404, TLS sertifika doğrulama hatası, XML parse ve veri hataları tekrar edilmez. Varsayılan 3 retry, kaynak başına ilk istekle birlikte en fazla 4 denemedir. Hata sürerse eski başarılı set korunur.

Proje kökündeki `.run.lock` TEST/LIVE için ortak işletim sistemi kilididir. Eşzamanlı ikinci çağrı `LOCKED` ile biter, audit satırı eklemeye çalışır ve veri yayımlamaz. Kilit dosyasının varlığı çalışan iş kanıtı değildir; süreç bitince kilit bırakılır. Çalışan süreç varken dosyayı silmeyin.

## 8. Her 15 dakikada bir Task Scheduler

**Önce ilk başarılı LIVE ve kaynak karşılaştırmasını tamamlayın.** Uygulama döngü içermez; `interval_minutes=15` Windows görevini kurmaz. Bu teslimatta otomatik görev oluşturulmamıştır.

### 8.1. Görev ve servis hesabı

1. Başlat'ta **Görev Zamanlayıcı / Task Scheduler** arayın veya **Win+R → `taskschd.msc` → Enter** kullanın.
2. Solda **Görev Zamanlayıcı Kitaplığı / Task Scheduler Library**, sağda **Görev Oluştur / Create Task** seçin.
3. **Genel / General** sekmesinde adı `TT_CEO_DASHBOARD_LIVE`, açıklamayı Matriks CSV aktarımı ve sorumlu ekip olarak yazın.
4. **Kullanıcı veya Grubu Değiştir / Change User or Group** ile onaylı servis hesabını seçin. Kendi oturumunuzdaki başarı, farklı hesabın yetkisini doğrulamaz.
5. **Kullanıcı oturum açmış olsa da olmasa da çalıştır / Run whether user is logged on or not** seçin. Kaydederken istenen hesap parolasını yalnızca Windows penceresine girin; dosyalara/komut geçmişine yazmayın.
6. Ağ kimliği gerekiyorsa **Parolayı saklama / Do not store password; task will only have access to local computer resources** seçeneğini işaretlemeyin. Servis hesabının ağ/proxy erişimini BT ile doğrulayın. Hesabın **Log on as a batch job / Toplu iş olarak oturum aç** hakkı bulunmalıdır ([Microsoft görev güvenlik bağlamı](https://learn.microsoft.com/en-us/windows/win32/taskschd/security-contexts-for-running-tasks)).
7. **En yüksek ayrıcalıklarla çalıştır** yalnızca kurum politikası/somut izin ihtiyacı gerektiriyorsa seçilmelidir; normal aktarımda doğru klasör izinleri yeterlidir.

Servis hesabı, başka kullanıcının profilindeki Python'a erişemiyorsa BT ile tüm ilgili hesaplara açık temel Python kurulumu ve buna bağlı `.venv` hazırlayın. Proje klasöründe **Sağ tık → Özellikler → Güvenlik** bölümünden izinleri kontrol ettirin; herkese tam yetki vermeyin.

### 8.2. Günlük tetikleyici ve süresiz tekrar

1. **Tetikleyiciler / Triggers → Yeni / New** seçin.
2. **Görevi başlat / Begin the task: Zamanlamaya göre / On a schedule** seçin.
3. **Günlük / Daily**, **Her 1 günde / Recur every 1 day** seçin.
4. Başlangıç tarihini devreye alma günü, saati uygun çeyrek saat yapın: örneğin `09:00`, `09:15`, `09:30`, `09:45`. Windows saat dilimini kontrol edin.
5. **Gelişmiş ayarlar / Advanced settings → Görevi yinele / Repeat task every: 15 minutes / 15 dakika** seçin.
6. **Süre / For a duration of: Indefinitely / Süresiz** seçin. Bitiş tarihi veya tekrarlama süresi sonunda işi durdurmayı etkinleştirmeyin.
7. **Etkin / Enabled** işaretli olsun. **Tamam / OK** ile kaydedip tetikleyici özetinde günlük başlangıcı/15 dakika tekrarını doğrulayın.

### 8.3. LIVE BAT eylemi

**Eylemler / Actions → Yeni / New → Program başlat / Start a program** seçin:

| Alan | Değer |
| --- | --- |
| Program/script | `C:\Windows\System32\cmd.exe` |
| Add arguments / Bağımsız değişkenler ekle | `/c ""C:\tt_ceo_dashboard\run_live.bat""` |
| Start in / Başlangıç konumu | `C:\tt_ceo_dashboard` |

Argümandaki çift açılış/kapanış tırnaklarını koruyun; Markdown işaretlerini kopyalamayın. **Start in** alanında tırnak veya BAT adı olmamalıdır. Farklı kurulumda BAT yolu ve başlangıç klasörünü birlikte değiştirin; `cmd.exe` dosyasının VM'de gerçekten var olduğunu doğrulayın. Mutlak program yolu önemlidir ([Microsoft görev komutu belgesi](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create)).

### 8.4. Koşullar ve eşzamanlı çalışma

1. **Koşullar / Conditions** sekmesinde bu VM için gereksiz boşta kalma şartını kaldırın; güç/ağ koşullarını gerçek çalışma koşullarıyla uyumlu ayarlayın.
2. **Ayarlar / Settings** sekmesinde **Görevin isteğe bağlı çalıştırılmasına izin ver / Allow task to be run on demand** seçin.
3. Kurum politikasına uygunsa **Zamanlanan başlangıç kaçırıldıktan sonra en kısa sürede çalıştır / Run task as soon as possible after a scheduled start is missed** seçin. VM kapalıyken veri çekilmez; kaçırılan her aralık için geçmiş veri üretilmez.
4. **Görev zaten çalışıyorsa / If the task is already running: Yeni bir örnek başlatma / Do not start a new instance** seçin. Bu `IgnoreNew` politikasıdır ([Microsoft çoklu örnek politikası](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-multipleinstancespolicy-settingstype-element)). Uygulama kilidi ek korumadır.
5. Başlangıçta ek zamanlayıcı hata tekrarı açmayın; HTTP retry uygulamadadır. Kısa zorla durdurma süresi koymayın. Kurum süre sınırı istiyorsa gerçek kaynak sayısı/timeout/retry sürelerini ölçerek belirleyin; zorla kapatma audit satırını engelleyebilir.
6. **Tamam** ile kaydedin, gerekirse servis hesabı parolasını girin. Hak/parola hatasında BT'ye başvurun.

### 8.5. Manuel görev testi ve sonuç

1. Kitaplıkta göreve sağ tıklayıp **Çalıştır / Run** deyin.
2. **Yenile / Refresh** ile izleyin; iş bitip **Hazır / Ready** olmalı, **Last Run Time / Son Çalıştırma Zamanı** değişmelidir.
3. **Last Run Result / Son Çalıştırma Sonucu** başarıda `0x0` olmalıdır. `0x1` uygulama hatası, `0x2` eksik ortam gibi bir başlangıç sorunu olabilir; Windows başlatma hataları da mümkün olduğundan görev geçmişiyle birlikte değerlendirin. `0x41301` hâlâ çalışıyor demektir; bitmiş başarı değildir.
4. 6. bölümdeki CSV kontrollerini uygulayın. **Yeni** Operational satırı `success / OK / data_output_updated=true` olmalı; yapılandırmaya uygun satır ve geçerli gösterge sayısı ile yeni `run_id` değerini kontrol edin.
5. **Geçmiş / History** sekmesinde başlangıç/tamamlanmayı inceleyin. Kapalıysa **Tüm Görev Geçmişini Etkinleştir / Enable All Tasks History** seçeneğini BT ile açın. Gerekirse Olay Görüntüleyicisi'nde **Applications and Services Logs → Microsoft → Windows → TaskScheduler → Operational** kanalına bakın.
6. Sonraki 15 dakika tetiklemesinde yeni audit satırını doğrulayın. Sonra kullanıcı oturumunu kapatıp aynı hesabın gözetimsiz çalışmasını doğrulayın; VM'yi kapatmayın.

PowerShell'de isteğe bağlı kontrol:

```powershell
Get-ScheduledTask -TaskName 'TT_CEO_DASHBOARD_LIVE' | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName 'TT_CEO_DASHBOARD_LIVE' | Format-List LastRunTime,LastTaskResult,NextRunTime
```

Görev bulunamazsa GUI'de adı/klasörü, erişim hatasında hesap yetkisini kontrol edin.

**VM açık ancak VS Code kapalıysa program çalışır mı?** Evet. VM açık, Task Scheduler hizmeti çalışıyor, görev etkin ve hesap/ağ/dosya koşulları sağlanıyorsa VS Code veya terminalin açık olması gerekmez. Kullanıcı oturumu kapalıyken çalışma yukarıdaki ayarla desteklenir; VM'nin kapalı olması farklıdır.

## 9. Otomatik testler

```powershell
cd C:\tt_ceo_dashboard
.\.venv\Scripts\python.exe -m pytest -q
```

Testler sentetik XML/RTF ve mock HTTP kullanır; silme/bozuk dosya/kilit denemeleri yalnızca pytest geçici dizinindedir. Gerçek `output/live` silinmez veya değiştirilmez; varsayılan testlerde uygulamanın gerçek HTTP erişimi engellenmiştir. Windows BAT testleri geçici klasörde zararsız Python programıyla doğru ortamı/modu/çıkış kodunu doğrular.

18 Kasım 2026 Windows/Python 3.13.16 sonucu: **202 passed, 1 skipped**; önceki 182 regresyon testi ve 20 yeni endeks testi dahildir. Atlanan `test_real_vendor_fixtures_if_supplied`, gerçek RTF'leri açık talep olmadan okumamak için isteğe bağlıdır. İzinli yerel dosyalarla ayrıca talep edilirse `--vendor-fixtures` seçeneği eklenebilir; bu teslimatta çalıştırılmamıştır. Windows dışında BAT testleri de atlanır.

`FAIL`/`ERROR` varsa zamanlanmış LIVE'a geçmeyin; test adını/hata çıktısını geliştiriciye iletin. Arıza ve dinamik gösterge senaryoları [TEST_SCENARIOS.md](TEST_SCENARIOS.md) içindedir. Gerçek ağ, tanımlı gösterge eşlemeleri, dashboard tüketimi ve Task Scheduler ayrıca VM'de kabul edilir.

## 10. Sorun giderme

Önce doğru ortamı seçin; TEST sorunu için aşağıdaki `live` yollarını `test` olarak değiştirin. Normalde ilk kayıt `output\live\operational.csv` son satırıdır; aynı `run_id` ile `logs\live\application.log` incelenir. Erken konfigürasyon hatasında `logs\live\operational.csv` alternatifine de bakın. Dosyaları silmeden/değiştirmeden yedek alın.

| Sorun | İlk bakılacak dosya/log | İşlem ve beklenen sonuç |
| --- | --- | --- |
| `python is not recognized` / Store | PowerShell hatası; uygulama başlamadığı için CSV/log oluşmaz. | 1. bölümden 3.13 kurun; PATH/Launcher'ı kontrol edip terminali yeniden açın. `py -3.13 --version` veya `python --version` 3.13.x göstermeli. |
| `git is not recognized` | Terminal; uygulama logu oluşmaz. | Installer/PATH'i kontrol edip terminali açın; `git --version` çalışmalı. ZIP yönteminde Git gerekmez. |
| Python sürümü uyumsuz | `.venv\Scripts\python.exe --version`; test/pip çıktısı. | Doğru 3.13 ile ortamı VM'de yeniden oluşturun; başka VM'nin `.venv` ortamını kullanmayın. |
| Requirements kurulamadı | Pip'in ilk hata satırı ve `requirements.txt`; uygulama logu olmayabilir. | Doğru klasör/sürümü kontrol edin. Pip yoksa 4. bölümdeki ensurepip'i kullanın. DNS/proxy/sertifika/paket bulunamama hatasında BT'den onaylı ayna/erişim isteyin; aynı kurulum ve pip check komutlarını tekrarlayın. |
| Matriks'e erişilemiyor | Operational `source_results`, teknik log. | `conf.txt` URL'sini kontrol edin. `Test-NetConnection web.matriksdata.com -Port 443` TCP kontrolüdür, XML yetkisini kanıtlamaz. DNS/proxy/çıkış IP/lisansı servis hesabı için BT/Matriks'e doğrulatın. |
| HTTP 403 / 404 / 500 | Operational `http_status`/denemeler, teknik log. | 403: IP/yetki/proxy; 404: adres/yol/piyasa kodu; 500: sağlayıcı durumu. 403/404 retry edilmez, 500 sınıra kadar edilir. Yetkili URL'yi düzeltin veya servis düzelince tekrar çalıştırın; eski set korunur. |
| Connection timeout / `TIMEOUT` | Operational `retry_count`/kaynak sonucu, teknik log. | Ağ/servisi kontrol edin. `timeout_seconds`, `max_retries`, `retry_delay_seconds` değerlerini inceleyin; körlemesine artırmayın. Sınır sonunda hata sürerse eski set kalır; ağ düzeldikten sonra yeni çağrıyı kontrol edin. |
| `XML_PARSE_ERROR` | Operational parse/kaynak sonucu, teknik log; URL/TEST RTF. | XML yerine HTML engel sayfası gelmiş olabilir. Kaynak biçimi ve kök yollarını doğrulatın; vendor yanıtını public issue'ya yüklemeyin. Parse hatası tekrar edilmez. |
| `RTF_PARSE_ERROR` / `FILE_READ_ERROR` | TEST Operational/log, `conf.txt` test_file. | Yerel izinli dosyanın varlığı, adı/yolu ve gerçek RTF biçimini kontrol edin; sahte dosya oluşturmayın. |
| `MISSING_REQUIRED_DATA` | Operational `missing_fields`, teknik log. | Tanımlı zorunlu gösterge/alanın sembolünü, `value_field`/`change_field` yollarını gerçek yetkili XML ile karşılaştırın. Zorunlu veriyi NaN/sıfırla geçmeyin. |
| `INVALID_VALUE` | Operational `error_message`, teknik log/kaynak. | NaN, sonsuz, metin, belirsiz sayı veya ters kur sınırı olabilir. Kaynak değerini doğrulatın; eksik ile gerçek sıfırı karıştırmayın. |
| `CONFIG_ERROR` | `conf.txt`, normal veya alternatif `logs\live\operational.csv`, terminal. | UTF-8/INI, bölüm adları, mevcut zorunlu göstergelerin boş alanları/URL'leri ve OUTPUT'u kontrol edin. En az bir gösterge tanımlı olmalı; silinen bölümü geri eklemek zorunlu değildir. Gerekirse doğrulanmış yedeğe dönün. |
| `FILE_WRITE_ERROR` | Terminal, teknik log; yazılabiliyorsa Operational. | Disk alanı, hesap izinleri, CSV'yi tutan programı kontrol edin. Bozuk audit başlığını silerek düzeltmeyin; yedekle geliştiriciye iletin. Sonraki çalışmada audit ve snapshot'ı birlikte doğrulayın. |
| Operational oluşmuyor | Terminal/Task sonucu, application.log, alternatif logs\live\operational.csv. | Yanlış OUTPUT/config konumu, hesap ve izinleri kontrol edin. Uygulama başlamadıysa BAT/venv/Task sorununu çözün. Silinmişse yeni kayıt oluşabilir, geçmiş geri gelmez. |
| Data Output oluşmuyor | Son Operational `output_code`, `missing_fields`, `data_output_updated`. | İlk LIVE henüz başarılı olmayabilir. Tanımlı kapsamın eşleme/ağ/izin sorununu çözün. Başarısız çekimde dosyanın oluşmaması beklenir; boş CSV ile başarı izlenimi vermeyin. |
| Task Scheduler çalışmıyor | Last Run Time/Result/History, Windows TaskScheduler/Operational olayları. | Görev/tetikleyici/hizmet etkin mi, saat doğru mu kontrol edin. Hesap/parola/batch hakkı, koşullar ve üç action alanını doğrulayın; manuel Run deneyin. |
| Görev çalışıyor, dosyalar güncellenmiyor | Last Run Result, yeni Operational satırı, teknik log. | `0x41301` sürüyor demektir. Doğru kurulum/OUTPUT'a baktığınızı, hesap erişimini ve hata kodunu kontrol edin. Eski Data Output başarı kanıtı değildir; yeni `run_id` ve audit sonucu gerekir. |
| CSV başka programca kilitlenmiş | `FILE_WRITE_ERROR` terminal/Operational, teknik log. | Excel/dosyayı tutan programı kapatın; dashboard tüketimini sorumlusuyla kontrol edin. Eski seti silmeden tekrar çalıştırın. |
| `conf.txt` yanlış değiştirildi | CONFIG_ERROR, dosya ve son yedek. | Görevi devre dışı bırakın, bozuk dosyayı inceleme için saklayın, 11. bölümdeki yedeği geri yükleyin. Test/manuel LIVE kabulünden sonra açın. |
| `LOCKED` | Operational, görev durumu, teknik log. | Diğer aktarımın bitmesini bekleyin; Yeni örnek başlatma seçin. Çalışan süreç varken `.run.lock` silmeyin; sürekli tekrarında Python işlerini BT ile inceleyin. |

Çözülemeyen durumda ortam, saat, `run_id`, çıkış kodu ve hata metnini sorumluya iletin. Gizli URL/kimlik bilgisi veya vendor içerikli kayıtları public issue/commit'e yapıştırmayın.

## 11. Güncelleme ve geri dönüş

### 11.1. Her iki yöntemden önce

1. Task Scheduler'da göreve sağ tıklayıp **Devre Dışı Bırak / Disable** seçin. Bu, o anda çalışan işi durdurmaz; bitmesini ve durumun Running olmamasını bekleyin. Zorla sonlandırmayı normal güncelleme adımı yapmayın.
2. Başka personelin manuel BAT veya güncelleme başlatmadığını doğrulayın; değişiklik kaydı açın.
3. `conf.txt`, mevcut Operational/Data Output ve kaynak sürümünü kurumun güvenli yedek alanına alın. Aşağıdaki `D:\TT_Yedekler` örneğini BT'nin onayladığı gerçek yedek köküyle değiştirin:

```powershell
cd C:\tt_ceo_dashboard
$backupDirectory = Join-Path 'D:\TT_Yedekler' ('tt-ceo-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backupDirectory -ErrorAction Stop
Copy-Item -LiteralPath .\conf.txt -Destination $backupDirectory -ErrorAction Stop
if (Test-Path .\output) { Copy-Item -LiteralPath .\output -Destination $backupDirectory -Recurse -ErrorAction Stop }
```

Yedekte `conf.txt` ve mevcut çıktıların bulunduğunu doğrulayın. Hata varsa güncellemeye geçmeyin; yedekleri public repoya koymayın. Kaynak sürümünü ayrıca güvenli arşiv/Git commit kimliğiyle kaydedin.

### 11.2. Git ile güncelleme

```powershell
git status --short --branch
git branch --show-current
git remote -v
git diff -- conf.txt
```

Dal `main` ve uzak adres doğru olmalıdır. **Yerel değişiklik varsa önce inceleyin; `git pull` yerel yapılandırmayı her durumda korur varsayımı yapmayın.** Tamamlanan LIVE eşlemeleri `conf.txt` değişikliği olarak görünür. Görevi kapalı tutup yedeği doğrulayın; yeni sürüme nasıl uygulanacağını geliştiriciyle belirleyin. Geliştirici gerekirse yedek sonrası `git stash push -m "VM configuration before update" -- conf.txt` kullanabilir; geri uygulama çakışırsa elle birleştirme gerekir. İncelemeden `reset --hard`, `clean`, zorla checkout/force-push kullanmayın.

Yerel değişiklikler güvenle ele alınıp ağaç uygun olduğunda:

```powershell
git pull --ff-only
```

`Already up to date.` veya hızlı ileri güncelleme özeti beklenir. `Not possible to fast-forward`, yerel değişiklik veya ağ hatasında durup geliştiriciye bildirin. Yapılandırmayı silerek çözmeyin; doğrulanmış VM ayarlarını yeni dosyayla karşılaştırıp geri uygulayın, yeni alanları kaybetmeyin.

### 11.3. ZIP ile güncelleme

Git gerekmez. Yeni ZIP'i **farklı, boş bir inceleme klasörüne** ayıklayın. Görev kapalıyken eski kaynakları yedekleyin; dosya listelerini karşılaştırarak kod/BAT/requirements/belge/testleri güncelleyin. Yeni `conf.txt` ile VM yedeğini bilinçli birleştirin. `.venv`, `input`, `output`, `logs` veya `.run.lock` dosyasını paketle ezmeyin. Yeni sürümde kaldırılan kod dosyalarını geliştiriciyle ele alın; körlemesine klasör silmeyin.

### 11.4. Kontrol ve geri dönüş

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

Ardından manuel `run_live.bat` ile yapılandırmadaki kapsamın kabulünü tekrarlayın; izinli RTF'ler varsa TEST'i de kontrol edin. Doğru yeni audit ve çıktı görüldükten sonra görevi **Etkinleştir / Enable** yapıp bir tetiklemeyi izleyin.

Sorun varsa görevi kapalı tutun; doğrulanmış eski kod ve bağımlılık setine kontrollü dönün. Yapılandırma geri yükleme:

```powershell
Copy-Item -LiteralPath (Join-Path $backupDirectory 'conf.txt') -Destination .\conf.txt -ErrorAction Stop
```

Aynı PowerShell oturumundaki doğru `$backupDirectory` gerekir; yeni pencerede önce gerçek yedek yolunu bu değişkene atayın. Yalnızca yapılandırma bozulduysa 5. bölümde yazdırılan yedeği kaynak olarak kullanın. **Operational'ı eski yedekle ezmeyin**; yeni hata kayıtları da geçmişin parçasıdır. Silinmiş/bozuk audit kurtarmasını BT ile kontrollü yapın. Manuel kabul sağlanmadan görevi açmayın.

## 12. GitHub yayın hazırlığı

Bu bölüm depo sahibinin son incelemesi içindir; VM operatörünün commit/push yapması gerekmez. Public paylaşım için **kurumsal izin** ve vendor dağıtım hakları doğrulanmalıdır. Teknik gizli bilgi taraması paylaşım izni vermez.

### 12.1. Gerçek Git durumu

Başlangıçta yerelde `.git` yoktu; uzak depo public, varsayılan dalı `main` ve `git ls-remote` çıktısına göre boştu. Yerelde yalnızca `main` deposu ve `origin=https://github.com/mhalitekici/tt-ceo-dashboard.git` hazırlandı. **Stage, commit veya push yapılmadı.** Önceki commit olmadığı için `git status` mevcut kaynakları da yeni/izlenmeyen (`??`) gösterir; eski sürüme göre Git diff yoktur.

`.gitignore` gerçek CSV, log, kilit, `.venv`, cache, RTF/XML, `.env`, anahtar ve arşivleri hariç tutar. Girdi/çıktı klasörleri için yalnızca `.gitkeep` adaydır. `.gitignore`, önceden izlenen dosyayı kendiliğinden kaldırmaz; ilk teslimatta henüz izlenen dosya yoktur.

### 12.2. Dosya kontrolü

```powershell
cd C:\tt_ceo_dashboard
git status --short --branch
git remote -v
git ls-files --others --exclude-standard
git status --short --ignored
```

Gönderilecek dosyaların listesi [TESLIM_RAPORU.md](TESLIM_RAPORU.md) içindedir; dinamik gösterge değişikliğiyle `tests/test_dynamic_indicators.py` de eklenmiştir. Python kaynakları, tam `conf.txt`, requirements/pytest ayarları, iki BAT, belgeler, testler, Git ayarları ve üç `.gitkeep` yayıma adaydır. Liste dışı dosyayı inceleyin. Gerçek RTF'ler, Operational/Data Output ve loglar yerelde korunur, yayımlanmaz. Yeni sır eklenirse yayın öncesi güvenli ayrılmalıdır.

### 12.3. Yalnızca son onaydan sonra yayın

Uzakta başka biri dal oluşturmuş mu kontrol edin:

```powershell
git ls-remote --heads origin
```

Bu teslimatta sonuç boştu. Artık bir dal/commit görünürse **ilk yayın akışını durdurun**; geliştiriciyle uzak geçmişi birleştirin. Dal/uzak adres uyuşmazlığında devam etmeyin; `--force` kullanmayın.

Dosyalar ve kurumsal izin incelendikten sonra depo sahibi:

```powershell
git status
git add .
git diff --cached --stat
git diff --cached --check
git diff --cached
git ls-files
```

Stage içeriğini rapordaki adaylarla karşılaştırın; sır, büyük veri veya izinsiz vendor dosyası olmamalıdır. İlk commit öncesi yanlış eklenen dosyayı geliştirici `git rm --cached -- dosya-yolu` ile yalnızca index'ten çıkarabilir; yerel dosyayı silmeyin. Git kimliği eksikse kendi onaylı ad/e-postanızı yerel depo için ayarlayın.

İnceleme tamamlanınca yerel commit:

```powershell
git commit -m "Prepare operational handover and installation guide"
```

**Kullanıcının son açık push onayından sonra**:

```powershell
git push -u origin main
```

Kimlik doğrulamada kurumun onaylı yöntemini kullanın; token'ı dosya/komut geçmişine yazmayın. Bu teslimatta yayın komutları çalıştırılmamıştır. Push sonrası GitHub `main` listesi, temiz Git klonu ve yeni ZIP kurulumu kontrol edilmelidir; uzaktaki paketler onaylı yayından önce doğrulanmış sayılmaz.

## 13. VM kabul ve devir kontrolü

Operasyon sorumlusu tarih/VM/hesap bilgisini devir kaydına ekleyerek işaretlemelidir:

- [ ] Python 3.13.x ve hedef VM'de oluşturulmuş `.venv`, servis hesabıyla erişilebilir.
- [ ] Git/ZIP dosyaları doğru düzeyde; `C:\tt_ceo_dashboard\main.py` doğrudan mevcut.
- [ ] Paket kurulumu, pip check ve pytest başarılı; beklenen vendor SKIP kaydedildi.
- [ ] `conf.txt` yedeklendi; kullanılacak gösterge bölümleri ve zorunlulukları belirlendi, tutulan zorunlu eşlemeler yetkili kaynakla doğrulandı.
- [ ] Servis hesabının DNS/proxy/HTTPS, Matriks çıkış IP/lisans yetkisi ve yazma izinleri doğrulandı.
- [ ] Manuel LIVE `success / OK / data_output_updated=true`, çıkış `0` verdi; gösterge ve zorunluluk sayıları yapılandırmayla uyumlu.
- [ ] Tanımlı bölüm sayısında satır/sekiz sütun, İstanbul zaman damgası ve değerler kaynakla karşılaştırıldı; dashboard tüketimi doğrulandı.
- [ ] Task Scheduler günlük/süresiz 15 dakika tekrar ve Yeni örnek başlatma ayarıyla kuruldu.
- [ ] Manuel görev çalışması, sonraki tetikleme ve kullanıcı oturumu kapalıyken çalışma yeni audit satırlarıyla doğrulandı.
- [ ] Log/CSV konumları, eski setin korunması, silinen geçmişin geri gelmeyeceği, disk/yedek takibi ekibe aktarıldı.
- [ ] Public paylaşım ve vendor izinleri son sorumlu tarafından değerlendirildi; onaysız push yapılmadı.

Yerel testler gerçek VM/ağ/veri kabulünün yerine geçmez. Test ayrıntıları `TEST_SCENARIOS.md`, dosya ve açık iş listesi `TESLIM_RAPORU.md` içindedir.
