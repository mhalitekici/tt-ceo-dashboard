# Beceri araştırması ve kurulum

## Panorama revizyonu

Denetimde `C:\Users\halit\.codex\skills` altında `frontend-design`, `ui-ux-pro-max`, `impeccable`, `playwright-cli` ve `antv-infographic` dizinleri bulundu. Frontend Design ile görsel sahne tek bir fiber panoramasına toplandı. UI/UX Pro Max sorgusundaki kontrast ve okunabilirlik koşulları doğrulandı. Impeccable’ın yerel tasarım denetleyicisi güncel CSS dosyalarında çalıştırıldı. Yerleşik ImageGen yeni fiber panoramasını üretti. Playwright ile ilk panorama ve son düzen karşılaştırıldı, ayrıca tek dosyalı HTML çevrimdışı açıldı.

## Ortam

Windows’ta Codex CLI `0.171.0-alpha.13.2`, Git `2.53.0.windows.1`, Node.js `24.13.1`, npm `11.8.0` ve Python `3.11.6` görüldü. Google Chrome `158.0.8127.88`, Microsoft Edge `158.0.4370.45` ve Playwright tarayıcı önbelleği hazırdı. Gerçek tarayıcı ve ekran görüntüleri için Playwright `1.65.1`, PDF görselleri için PyMuPDF `1.28.0` kullanıldı. Yerleşik ImageGen ile dört konsept ve bir üretim görseli oluşturuldu.

Kullanıcının yerel beceri dizinlerinde Frontend Design, UI/UX Pro Max, Web Design Guidelines, Web Perf, Find Skills, Security Audit, Vercel React Best Practices, Composition Patterns, Cloudflare, Wrangler, Workers Best Practices, Durable Objects, Agents SDK, Cloudflare Email Service, Turnstile Spin ve Sandbox SDK vardı. Sistem kataloğunda ImageGen ve Skill Installer yer aldı. Uygulama kataloğunda Sites, GitHub, Google Drive, Gmail, Calendar, Contacts, Lucid, Descript, ElevenLabs, Render, Vercel, Pages ve Work Pets bulundu. Bu turda özel Browser/IAB, Screenshot veya Playwright Interactive aracı listelenmedi. Tarayıcı işleri, yerel Chrome ve Edge üzerinde yürütüldü.

Proje kökünde ve üst dizinlerde `AGENTS.md` bulunmadı. Git başlangıçta temizdi. Sites’in yerel iş akışı, depoda ayrı statik modül ve kurumsal IIS teslimatı için uygulandı.

## Kurulan ek beceriler

Paket sahibi GitHub API’sinden, `SKILL.md` ve lisans dosyası sabit commit’teki kaynaklardan incelendi. Kurulum, Codex ile gelen `install-skill-from-github.py` üzerinden, seçili beceri dizinlerine yapıldı. Uygun olduğunda başlatıcı ve SHA-256 doğrulama akışı incelendi. Her becerinin `SKILL.md` dosyası kurulumdan sonra kullanıcı kataloğunda kontrol edildi.

| Beceri | Sürüm veya commit | Lisans | Projedeki kullanım |
| --- | --- | --- | --- |
| Playwright CLI | `dc5f4d5616ab5a28ded12fd7101a4d49bd59a820` | Apache-2.0 | Ekran görüntüsü, oturum, istek engelleme ve yeniden boyutlandırma yönergeleri. Test kodu Playwright Node API’sini kullanır. [Microsoft deposu](https://github.com/microsoft/playwright-cli/tree/dc5f4d5616ab5a28ded12fd7101a4d49bd59a820/skills/playwright-cli) |
| Impeccable | `4.11.1`, `2fc5e1459efbbf06d92c7306517c286bf12490cf` | Apache-2.0 | Marka duvarı, hiyerarşi, hareket ve üç görsel iterasyonun değerlendirmesi. Yerel tasarım denetleyicisi kaynak CSS üzerinde çalıştı. [Impeccable deposu](https://github.com/pbakaus/impeccable/tree/2fc5e1459efbbf06d92c7306517c286bf12490cf) |
| AntV Infographic | `a105fa12a9fa41fccccc2eba7f4b34973628f5d3` | MIT | Bağımsız sayı grupları, içerik kompozisyonu, SVG ve başlık düzeni için referans. [AntV becerileri](https://github.com/antvis/chart-visualization-skills/tree/a105fa12a9fa41fccccc2eba7f4b34973628f5d3/skills/antv-infographic) |

## Mevcut becerilerin kullanımı

| Beceri | Aşama | Kaynak |
| --- | --- | --- |
| Frontend Design | Aydınlık marka duvarı, tek güçlü görsel, tipografik hiyerarşi ve özgün kompozisyon | [Anthropic Skills](https://github.com/anthropics/skills/tree/main/skills/frontend-design) · [Claude Plugins Official](https://github.com/anthropics/claude-plugins-official) |
| UI/UX Pro Max | Tasarım sistemi sorgusu ve dar kapsamlı azaltılmış hareket, font yükleme, yerleşim kayması sorgusu | [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) |
| Web Design Guidelines 1.0.0 | Semantik, klavye, hareket, tipografi ve taşma kontrolü | [Vercel Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines) |
| ImageGen | Dört moodboard ve optik fiber makrosu | [OpenAI Skills](https://github.com/openai/skills) · [Üretim promptları](../research/IMAGE_PROMPTS.md) |
| Find Skills ve Skill Installer | Kaynak araştırması ve sabit commit’li Codex kurulumu | [Skills CLI](https://github.com/vercel-labs/skills) · [Skill kataloğu](https://skills.sh/) · [Codex becerileri](https://developers.openai.com/codex/skills) |
| Security Audit ve Web Perf | Statik sunum güvenliği ve tarayıcı performansı kontrol başlıkları | [CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP) · [Chrome DevTools Protocol](https://chromedevtools.github.io/devtools-protocol/) |

UI/UX Pro Max’ın genel önerisi kaydırmalı ve cam yüzeyli bir tasarımdı. Tabela brief’i tek viewport ve açık, okunabilir yüzeyler tarif ettiği için sorgunun tipografi, erişilebilirlik ve hareket koşulları uygulandı.

## İncelenen diğer seçenekler

- OpenAI Build Web Apps’in `frontend-app-builder` ve `frontend-testing-debugging` yönergeleri `981b02c0c44058b595f3b4180002c3ae3c806d40` commit’inde okundu. Konsept görselleri, tarayıcı görüntüsüyle karşılaştırma ve Playwright seçimi uygulandı. Bu oturumda paket veya ayrı Browser/IAB aracının kurulu bir eşdeğeri görünmedi. [OpenAI Plugins](https://github.com/openai/plugins/tree/main/plugins/build-web-apps)
- `playwright-interactive`, `screenshot` ve eski beceri adları katalog ve repository yollarında arandı. Bu turda aranılan adlarla çalıştırılabilir bağımsız araç bulunmadı. Playwright ve ImageGen mevcut işi karşıladı.
- AntV’nin Chart Visualization becerisi uzak grafik API’sine veri gönderir. Bu ekranın bağımsız sayısal grupları HTML ve SVG ile yerel üretildi. [AntV Infographic](https://github.com/antvis/Infographic) · [Chart Visualization](https://github.com/antvis/chart-visualization-skills)
- Vercel Agent Skills, Skills CLI, Open Agents ve React repertuvarı incelendi. Yerleşik tarayıcı API’leri ve küçük statik derleyici için ek React veya agent paketi gerekmiyordu. [Vercel Agent Skills](https://github.com/vercel-labs/agent-skills) · [Open Agents](https://github.com/vercel-labs/open-agents)
- Lucide, Tabler ve Phosphor çizgi simge yaklaşımları incelendi. Tabeladaki dokuz simge aynı koordinat, uç ve çizgi sistemiyle projeye özel çizildi. [Lucide](https://lucide.dev/license) · [Tabler Icons](https://github.com/tabler/tabler-icons) · [Phosphor](https://github.com/phosphor-icons/core)
- Hareket ve performans için CSS, SVG, Web Animations API, WCAG ve tarayıcı ölçümleri karşılaştırıldı. Sürekli hareket CSS ile, iki kısa sayaç tarayıcının kare döngüsüyle yönetilir. [CSS animasyonları](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Animations) · [WCAG hareket kontrolü](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)
