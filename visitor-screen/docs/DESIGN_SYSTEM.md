# Tasarım sistemi

Abonelik ve fiber altyapı aynı kobalt panoramayı paylaşır. İkincil rakamlar, sahnenin altında beyaz ve açık mavi veri şeridine yerleşir. Teknoloji öncülüğü turkuaz alanda, kurumsal miras lacivert alanda okunur. Optik cam liflerinden oluşan makro illüstrasyon sahnenin görsel merkezidir. Bölüm işaretleri Türk Telekom’un yönlü üçgen geometrisini taşır.

## Renk

| Token | Değer | Kullanım |
| --- | --- | --- |
| `--canvas`, `--paper` | `#EEF6FC`, `#FFFFFF` | Tabela zemini ve abonelik şeridi |
| `--logo-navy` | `#003051` | Resmî SVG’den alınan kelime işareti rengi, karşılama başlığı |
| `--ink`, `--muted` | `#0B2B56`, `#365470` | Veri ve destekleyici metin |
| `--brand-blue`, `--blue-deep` | `#1163AE`, `#0B397C` | İşaret, ikon ve alt bant |
| `--cyan-dark`, `--cyan-bright` | `#006E88`, `#5BD4FF` | Açık ve koyu yüzeyler için camgöbeği |
| `--fiber-dark`, `--corporate-blue` | `#0B2266`, `#063A70` | Fiber görseli yedeği ve kurumsal bölüm |
| `--blue-wash`, `--teal-wash` | `#DFEDFF`, `#ADF0EF` | Fiber veri şeridi ve teknoloji bölümü |
| `--line`, `--rule-on-blue`, `--white-soft` | `#C6D8E8`, `#76B7EB`, `#E0F3FF` | Ayraç ve koyu zeminde ikincil metin |

Paketlenen SVG’nin renkleri `#003051`, `#008FC9`, `#44BAC7`, `#D2DB2F` ve `#DC3E33`. Diğer renkler ekran için türetilen uygulama token’larıdır. Logo özgün `130 × 44` oranında gösterilir ve çevresindeki alan başlık ızgarasıyla ayrılır. [Türk Telekom Medya Merkezi](https://medya.turktelekom.com.tr/gorseller/logolar) · [Resmî site SVG’si](https://asset.turktelekom.com.tr/SiteAssets/images/logo.svg)

Logo Türk Telekom’a aittir. Bu teslimattaki kullanım kapsamı Türk Telekom Genel Merkezi ziyaretçi ekranıdır.

## Tipografi ve yerleşim

Manrope Variable, 200–800 aralığında yerel Latin ve Latin Extended WOFF2 alt kümeleriyle paketlenir. KPI’lar 800 ağırlıkta ve eş genişlikli rakam özelliğiyle dizilir. Gövde metni 500–670, bölüm başlıkları 800 ağırlıktadır. Segoe UI ve Arial sistem yedekleridir. [Manrope kaynağı ve lisansı](https://fontsource.org/fonts/manrope)

Manrope’un açık biçimleri ve sayı dizisi, tek ekranda hem büyük metrikleri hem Türkçe açıklamaları taşır. Sora’nın daha geniş metrik ritmi ve IBM Plex Sans’ın daha teknik karakteri, yazı seçimi sırasında alternatif olarak değerlendirildi.

| Kullanım | Ölçek, 1920 × 1080 |
| --- | --- |
| Hoş geldiniz | 3,1 rem, yaklaşık 50 px |
| Bölüm başlığı | 1,4 rem, yaklaşık 22 px |
| Toplam abone ve fiber omurga | 11,35 rem ve 8,1 rem, yaklaşık 182 px ve 130 px |
| Miras ve çalışan | 5,45 rem ve 3,85 rem, yaklaşık 87 px ve 62 px |
| İkincil açıklamalar | Çoğunlukla 1–1,22 rem, yaklaşık 16–20 px |
| Boşluk ve köşe | Yatay kenarda 3,25 rem, bölüm aralığında 1 rem, içeride 2,4 rem, panoramada .55 rem yarıçap |

Yatay ekranlarda kök yazı boyutu genişlik ve yükseklikle orantılanır. Beş TV çözünürlüğü tek viewport içinde kalır. Dar ve dik ekranlarda bölümler kaydırılabilir okuma sırasına geçer.

## İkon ve hareket

`assets/icons/icons.svg`, 24 × 24 koordinat sisteminde on bir özgün çizgi simgesi içerir. Çizgi kalınlığı 1,65 ve uçlar yuvarlaktır. `fiber-signal.svg` dekoratif ışık rotasıdır. Metinler, dekoratif ikonlar gizlendiğinde de aynı içeriği taşır.

Açılışta başlıkların hareketi 900 ms içinde biter. İki ana sayı kısa bir sayım yapar. Son değerler ekran okuyucuya ilk anda sunulur ve görsel sayım sabit genişliğe yerleştirilir. Marka bandı 2,4 saniye bekledikten sonra 72 saniyelik döngüye girer. Optik sinyal döngüsü 18 saniyedir. Duraklatma düğmesi, azaltılmış hareket tercihi ve statik adresler [README](../README.md) içinde açıklanır.

Ekran yanması değerlendirmesinde küçük alanlarda optik sinyal ve ticker hareketi tercih edildi. Ana KPI’ların yerleşimi, uzaktan okuma için sabittir. Fiziksel panelin bakım ayarları ayrı işletim kararlarıdır.

Fiber bitmap’i yerleşik ImageGen aracıyla üretildi. Promptlar ve taslaklar [araştırma klasöründe](../research/IMAGE_PROMPTS.md) yer alır.
