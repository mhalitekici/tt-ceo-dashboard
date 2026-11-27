# Türk Telekom ziyaretçi ekranı

Bu yönergeler `visitor-screen/` için geçerlidir. Kullanıcı bir tasarım veya arayüz değişikliği istediğinde, aşağıdaki ilgili `SKILL.md` dosyalarını işe başlamadan önce aç ve görevle ilgili yönergelerini uygula. Codex’in keşfettiği yolu esas al. Bu Windows kurulumunda beceriler `%USERPROFILE%\.codex\skills` ve sistem becerileri `.system` altındadır. Kısmi bir değişiklikte yalnızca ilgili becerileri yükle.

| İş | Okunacak beceri ve beklenen uygulama |
| --- | --- |
| Görsel yön, marka, tipografi, sayfa düzeni | `frontend-design` ve `ui-ux-pro-max`. Türk Telekom’un onaylı varlıklarıyla renk, tipografi ve hiyerarşi belirle. UI/UX Pro Max kılavuzundan hedef ekran ve erişilebilirlik için ilgili sorguyu çalıştır. |
| Yeni konsept veya kapsamlı yeniden tasarım | `frontend-app-builder`. `imagegen` ile görsel konsept veya kaynak görsel gerektiğinde yerleşik aracın varlığını doğrula. Uygulamayı seçilen konseptle tarayıcı görüntüsü üzerinden karşılaştır. |
| İnfografik ve veri görselleştirme | `antv-infographic`. Kaynak veri uygun olduğunda ve G2 gerektiğinde `antv-g2-chart`. Verinin anlamına göre görsel biçim seç. Üretimde kullanılan varlıkları yerel tut. |
| Hareket ve SVG | `impeccable` içindeki `reference/animate.md`. Önce mevcut CSS ve SVG yaklaşımını değerlendir. GSAP gerektiğinde `gsap-core` ve SVG eklentileri için `gsap-plugins` belgelerini aç. Azaltılmış hareket, duraklatma ve statik görünümü koru. |
| Tasarım eleştirisi ve son düzenleme | `impeccable` içindeki eleştiri, kontrast, tipografi veya polish kılavuzunu göreve göre aç. Erişilebilirlik ve arayüz denetiminde `web-design-guidelines` kullan. |
| Tarayıcı ve ekran görüntüsü | `playwright-cli`. Gerçek Chrome veya Edge görüntüsünde 16:9 görünümü, taşmayı, uzun Türkçe etiketleri ve hareket kontrollerini doğrula. |

13 KPI’ın kaynağı depo kökündeki `Yeni_KPIlar.csv` dosyasıdır. Abonelik kategorilerinin örtüşebileceğini ve fiber uzunluklarının farklı kapsamları temsil ettiğini gözet. Statik HTML, çevrimdışı çalışma ve IIS dağıtımı proje kısıtlarıdır. Haricî servis sorgularında yalnızca kamuya açık teknik anahtar kelimeler kullan. Kullanıcı verilerini veya proje içeriğini bu servislere gönderme. Görev sonunda uygulanan becerileri ve yapılan tarayıcı doğrulamasını somut olarak belirt.
