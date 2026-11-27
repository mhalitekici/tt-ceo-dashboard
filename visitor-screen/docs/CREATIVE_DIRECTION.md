# Yaratıcı yön

## Dört konsept

| Konsept | Kompozisyon ve tipografi | Veri anlatımı ve hareket | Taslak |
| --- | --- | --- | --- |
| A · Işığın Rotası | Sol tarafta beyaz tipografik alan, sağda geniş fiber makrosu, altta kaydırılmış iki bölüm | Toplam abone ve altyapı iki ilk odak. Tek yönlü ışık izi ve sakin alt bant. | [A](../research/concepts/a-isigin-rotasi.webp) |
| B · Mirasın İzinde | Geniş kâğıt dokusu, gravür etkili kablo çizimi, modern renk dilimlerine açılan editoryal sayfa | En büyük sayı miras eşiği. Eski ve yeni malzeme tek sahnede, geçişler yavaş. | [B](../research/concepts/b-mirasin-izinde.webp) |
| C · Sinyal Katmanları | Boydan boya uzanan izler, yatay şeritler ve ortak bir tipografik eksen | Veriler sinyal katmanları boyunca dizilir. Hassas aralıklı kısa ışık hareketleri. | [C](../research/concepts/c-sinyal-katmanlari.webp) |
| D · Bağlantı Atlası | Merkezden açılan yarı saydam mavi düzlemler, çevresinde serbest duran dört içerik grubu | Kavramsal tek merkez, bağımsız veri kümeleri. Hafif paralaks ve bağlantı izi. | [D](../research/concepts/d-baglanti-atlasi.webp) |

## Tasarım değerlendirmesi

Puanlar 10 üzerinden tasarım değerlendirmesidir. Ağırlıklar brief’ten gelir.

| Kriter | Ağırlık | A | B | C | D |
| --- | ---: | ---: | ---: | ---: | ---: |
| Özgünlük | %25 | 9,5 | 8,8 | 8,8 | 9,4 |
| Marka uyumu | %20 | 9,5 | 9,0 | 8,7 | 9,2 |
| Büyük ekranda okunabilirlik | %15 | 9,4 | 8,4 | 8,1 | 7,9 |
| Görsel etki | %15 | 9,3 | 8,8 | 9,0 | 9,5 |
| Veri doğruluğu | %10 | 10,0 | 9,2 | 9,2 | 8,4 |
| Hareket | %5 | 9,0 | 7,5 | 9,5 | 8,6 |
| Strategy uyarlaması | %5 | 9,5 | 9,0 | 8,0 | 7,3 |
| Performans | %5 | 9,5 | 9,6 | 8,2 | 8,4 |
| **Ağırlıklı toplam** | **%100** | **9,48** | **8,81** | **8,71** | **8,86** |

A, iki farklı ölçek ölçüsünü dengeler ve dört kategoriyi tek bakışta erişilebilir kılar. B’nin miras vurgusu alt bölümde 180 sayısına taşındı. C’nin optik hareket fikri sağ panelde tek bir çizgiyle uygulandı. D’nin merkezi geometri çalışması, abonelik panelindeki tek diyagonal yüzeye dönüştü. Tasarım kararı dört yeni taslak ve [halka açık araştırma](DESIGN_RESEARCH.md) üzerinden verildi.

## Tarayıcıda üç iterasyon

1. [İlk çalışan sürüm](../screenshots/iterations/01-initial-1920x1080.png). Ana rakamlar, optik makro, dört içerik alanı ve marka bandı aynı sahnede çalıştı. İki sıranın ortak bölünmesi, alt sırayı fazla simetrik gösteriyordu.
2. [Kompozisyon](../screenshots/iterations/02-composition-1920x1080.png). Teknoloji alanı sağa doğru genişledi, kurumsal panel daha canlı bir maviye geçti. Abonelik bölümüne geniş, açık renkli bir diyagonal ve daha büyük sözlü etiketler eklendi.
3. İlk teslimatta diyagonal ve sayı birimi aralıkları dengelendi. İkon ve metin ilişkisi, bandın başlangıç beklemesi ve 320–620 px okuma düzeni iyileştirildi.

## Kullanıcı geri bildirimi sonrası panorama

İlk teslimatta açık yüzeylerin ağırlığı ve ayrı paneller, lobi ekranı için beklenen görsel etkiyi zayıflattı. Yeni kompozisyon, cam liflerinden oluşan tek bir kobalt panorama kuruyor. En büyük iki KPI bu sahnenin iki yanında, kategori detayları bir yatay veri şeridinde okunuyor. Alt bölüm, teknoloji öncülüğü için turkuaz ve kurumsal miras için lacivert kullanıyor. Yaklaşım, Impeccable’ın yüzeyi tek odak etrafında toplama ve Frontend Design’ın tekrar eden panel dilinden çıkma ilkeleriyle değerlendirildi. Tarayıcıdaki ilk panorama görüntüsünden sonra veri şeridine pay eklendi ve hane ile uluslararası ağ için çizgi ikonları işlendi. [İlk panorama](../screenshots/iterations/04-panorama-1920x1080.png) · [Güncel Full HD](../screenshots/1920x1080.png)

Görsel eleştiride ilk odak sırası, resmî logo oranı, tipografinin okuma uzaklığına göre ölçeği, fiber kapsamlarının ayrımı, ikonların optik hizası ve bölüm hiyerarşisi değerlendirildi. Fiziksel salon mesafesindeki okunabilirlik, yayımlanacağı ekran üzerinde kabul sırasında ölçülebilir.
