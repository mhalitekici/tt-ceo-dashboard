# Windows IIS ve kiosk yayını

Kullanıma hazır dosyalar `dist/` klasöründe ve `tt-visitor-screen-iis.zip` paketinde bulunur. IIS statik içeriği doğrudan sunar. Node.js yalnızca kaynak yeniden derlenirken kullanılır.

## IIS kurulumu

1. Windows Server’da Web Server (IIS) rolünün Static Content özelliğini etkinleştirin.
2. Paketi açıp içeriğini IIS’in okuyabildiği bir klasöre yerleştirin. `index.html`, `web.config`, `assets/` ve `styles/` aynı site kökünde bulunmalıdır.
3. IIS Manager’da fiziksel yolu bu klasör olan bir site veya sanal dizin tanımlayın. Kurumun iç DNS ve TLS ayarlarını kullanın.
4. Kök adresi ve `statik.html` adresini açın. Dört bölümün geldiğini, font ve resimlerin yüklenebildiğini, 13 KPI’ın göründüğünü doğrulayın.

Tüm referanslar göreli olduğundan `/ziyaretci/` gibi bir sanal dizin yeterlidir. Adrese dizin adıyla erişirken sonunda `/` kullanın veya doğrudan `index.html` dosyasına gidin.

## Statik içerik türleri

| Uzantı | MIME |
| --- | --- |
| `.html` | `text/html` |
| `.css` | `text/css` |
| `.js` | `text/javascript` veya `application/javascript` |
| `.svg` | `image/svg+xml` |
| `.webp` | `image/webp` |
| `.woff2` | `font/woff2` |
| `.json` | `application/json` |

Paketin `web.config` dosyası SVG, WebP, WOFF2 ve JSON eşlemelerini, varsayılan belgeyi ve güvenlik başlıklarını tanımlar. Sunucu bu bölümleri site seviyesinde kilitliyorsa IIS yöneticisi eşdeğer ayarı yetkili seviyede uygular. Site çalışma sırasında yalnızca kendi kökeninden statik dosya yükler. [Microsoft IIS staticContent ve mimeMap](https://learn.microsoft.com/en-us/iis/configuration/system.webserver/staticcontent/mimemap)

Paketin CSP başlığı aynı kökenli iframe’lere izin verir. Ayrı bir Strategy kökenine gömme kararı verilirse, IIS yöneticisi bu başlığın `frame-ancestors` yönergesine onaylanan HTTPS kökenini ekler. Normal kiosk sayfası aynı kurulumla açılır.

## Ekran istemcisi

Microsoft Edge’de tam ekran dijital tabela modu aşağıdaki şekilde başlatılabilir. URL’yi VM’de yayımlanan adresle değiştirin.

```powershell
& "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe" --kiosk "https://ekran.kurum.example/ziyaretci/" --edge-kiosk-type=fullscreen --no-first-run
```

Atanmış erişim, kullanıcı oturumu, açılışta başlatma ve ekran güç ayarları kurumun Windows VM yapılandırmasından yönetilir. Hareketsiz gösterim için URL olarak `/ziyaretci/statik.html` kullanılabilir. [Microsoft Edge kiosk mode](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-configure-kiosk-mode)

Dağıtım klasörünün yerel doğrulaması `python -m http.server 4173 --bind 127.0.0.1 --directory dist` ile yapıldı. Çift tıklayarak sunucusuz önizleme için fontları içinde taşıyan [ziyaretci-ekrani.html](../ziyaretci-ekrani.html) dosyasını kullanın. Yerel IIS çalışıyordu ve mevcut oturum yönetim yapılandırmasına erişemedi. Hedef IIS VM’sinde ve kurumsal kiosk oturumunda kabul testi bekliyor.
