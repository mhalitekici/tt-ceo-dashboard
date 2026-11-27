# Test raporu

## Panorama revizyonu

Panoramik sürümde Chrome ve Edge dokuzar testten geçti. Beş hedef tabela çözünürlüğünde yerleşim ve 13 KPI, 620/390/320 px’de yatay taşma, statik ve azaltılmış hareket ile fiber varlığı hata yedeği yeniden doğrulandı. Tek dosyalı `ziyaretci-ekrani.html`, her iki tarayıcıda da çevrimdışı `file://` adresinden açıldı. Gömülü Manrope, resmî logo, panorama ve hareket denetimi yüklenirken konsol hatası oluşmadı.

Panorama üzerindeki başlık, metrik, birim ve açıklamaların arka planı gerçek tarayıcı pikselleriyle ölçüldü. En düşük oran Full HD ve 1366 × 768’de 7,75:1, 1598 × 960’ta 7,84:1, 390 px’de 5,35:1 ve 320 px’de 4,72:1 idi. axe her iki tarayıcıda sıfır ihlal bildirdi. Yenilenen IIS ZIP’i 18 dosya içeriyor ve `dist/` ile bayt düzeyinde eşleşiyor.

## İlk teslimatın kayıtları

27 Kasım 2026. Windows 11 Pro yapı 26300, Node.js 24.13.1, Python 3.11.6, Playwright 1.65.1 ve axe 4.14.0. Tarayıcılar headless Google Chrome 158.0.8127.88 ve Microsoft Edge 158.0.4370.45. Testler `dist/` çıktısını Python HTTP sunucusuyla hem yayın kökü hem de alt dizin üzerinden açtı.

## Otomatik kontroller

| Kontrol | Chrome | Edge |
| --- | --- | --- |
| CSV kodlaması, 13 kayıt, veri eşlemesi ve geçersiz kaynak reddi | Geçti | Geçti |
| Tarayıcıda 13 KPI, Türkçe metinler ve dört anlamsal bölüm | Geçti | Geçti |
| Beş tabela çözünürlüğü, yeniden boyutlandırma, logo oranı ve metin kutuları | Geçti | Geçti |
| 620, 390 ve 320 px okuma düzeninde yatay taşma | Geçti | Geçti |
| Yerel varlıklar, dış isteklerin engellenmesi ve görsel hata yedeği | Geçti | Geçti |
| Klavye ile duraklatma, döngü birleşimi ve girişte sabit KPI geometrisi | Geçti | Geçti |
| Azaltılmış hareket, statik sayfa, JS kapalı, geliştirme duraklatması ve üç yeniden yükleme | Geçti | Geçti |
| axe WCAG A/AA ve temel uygulamalar | 0 ihlal, 35 geçen kural | 0 ihlal, 35 geçen kural |

Her tarayıcıda sekiz otomatik test geçti. Beş tabela çözünürlüğünün tamamında yatay ve dikey taşma sıfır, 13 kayıtta değer hatası sıfırdı. Normal çalışma sırasında başarısız zorunlu istek, JavaScript console error ve dış köken isteği sıfırdı. Fiber varlığı isteği ayrıca kontrollü olarak engellendiğinde lacivert yedek üzerinde 13 KPI okunabilir kaldı.

## Görsel ve erişilebilirlik incelemesi

Üç tarayıcı iterasyonu karşılaştırıldı. Son kareler 1920 × 1080, 3840 × 2160, 2560 × 1440, 1366 × 768 ve 1598 × 960 pikselde incelendi. İlk bakış sırası, metin kesilmesi, bölüm ve simge hizası, logo oranı ve fiber etiketlerinin kapsamı kontrol edildi. [Görüntüler ve iterasyonlar](CREATIVE_DIRECTION.md)

axe, dekoratif diyagonal ve fiber görseli nedeniyle bazı kontrast hedeflerini elle incelemeye bıraktı. Renk token’ları ve metin alanlarının arkasında tarayıcıdan alınan pikseller ölçüldü. Beyaz ile kurumsal mavi arasında 8,53:1, camgöbeği metin ile beyaz arasında 5,86:1, uluslararası kapsam işareti ile fiber bandı arasında 5,25:1 bulundu. Fiber metin kutularında ölçülen en düşük oran Full HD’de 12,99:1 ve 320 px’de 8,96:1 idi. İlk dar ekran ölçümünde etiketler arka planın parlak kısmına geldi. Mobil zemin karartıldı ve ölçüm beş genişlikte tekrarlandı.

## Gerçek süreli çalışma testi

Son paket, 27 Kasım 2026’da Moskova saatiyle 16.57–17.07 arasında Chrome’da 1920 × 1080 ve hareket açık durumda **600,043 saniye** kesintisiz çalıştı. Test süresince sayfa yenilenmedi. 60, 120, 180, 300, 450 ve 600. saniyelerde tarayıcı ölçümleri alındı.

| Ölçüm | 60. saniye | 600. saniye |
| --- | ---: | ---: |
| HTML elemanı | 190 | 190 |
| CDP DOM düğümü | 533 | 533 |
| JavaScript olay dinleyicisi | 3 | 3 |
| GC sonrası JS heap | 1.221.412 bayt | 1.221.280 bayt |
| Çalışan sürekli animasyon | 2 | 2 |
| Bir saniyelik rAF örneği | 144 kare/sn | 144 kare/sn |
| CLS | 0 | 0 |

Yerel LCP 464 ms ölçüldü. Çalışma boyunca 13 KPI erişilebilir kaldı, dış istek ve tarayıcı hatası oluşmadı. rAF, DOM ve heap gözlemleri test tarayıcısına aittir. Fiziksel TV performansı ve 24 saatlik çalışma bu ölçümün kapsamı dışındadır.

[Açılış](../screenshots/timing/00s-1920x1080.png) · [5 saniye](../screenshots/timing/05s-1920x1080.png) · [15 saniye](../screenshots/timing/15s-1920x1080.png) · [30 saniye](../screenshots/timing/30s-1920x1080.png) · [60 saniye](../screenshots/timing/60s-1920x1080.png)

## Paket ve sunucu

17 dosyalı ZIP geçici klasöre açıldı. Çıkarılan paketin hareketli ve statik sayfaları Chrome ile Python üzerinden test edildi. İki girişte 13 kayıt görünür, console error ve başarısız istek sıfırdı. Python 3.11 yerel sunucusu WebP ve WOFF2’yi `application/octet-stream` ile sundu ve Chrome yükledi. IIS MIME eşlemeleri `web.config` içinde açıkça tanımlıdır.

ZIP’teki 17 dosya `dist/` ile bayt düzeyinde eşleşti. `npm run dev` kendi önizleme adresinde HTTP 200 döndürdü. `npm audit`, kilitli geliştirme bağımlılıkları için sıfır bulgu bildirdi.

`file://` kontrolünde Chrome yerel WOFF2 yüklemesini CORS nedeniyle engelledi. HTTP(S) desteklenen gösterim yoludur. Yerel IIS servisi çalışıyor fakat mevcut oturum `redirection.config` yönetim dosyasına erişemedi. Hedef IIS VM’si ve fiziksel TV kabulü bekliyor. Strategy doğrulaması için [uyarlama kılavuzu](MSTR_IMPLEMENTATION_GUIDE.md) hazırlandı.

## Yeniden çalıştırma

```powershell
npm test
$env:BROWSER_CHANNEL = 'msedge'
node --test tests/data.test.mjs tests/screen.test.mjs
Remove-Item Env:BROWSER_CHANNEL
npm run screenshots
npm run test:soak
```
