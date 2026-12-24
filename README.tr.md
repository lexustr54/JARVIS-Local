# JARVIS Local v3.0.2 — Windows
Kendi bilgisayarında çalışan, sesli, görsel ve agentic kişisel asistan. Yerel model: **qwen3.5:4b-64k**. İsteğe bağlı Gemini Hydrogen, Gemini Helium ve OpenAI uyumlu API. Türkçe arayüz. Harici bir web sunucusu ya da bulut hesabı zorunlu değil.

## v3.0.2 — API sohbet onayı
API onay penceresinde **Gönder ve bir daha sorma** seçeneği eklendi. Yalnızca seçili API hedefi ve model için sonraki yazılı ve sesli sohbetlerin otomatik gönderilmesine izin verir, yeniden açılışta da hatırlanır. Ayarlar > API sohbet onayları > API onaylarını sıfırla ile geri alınabilir. Ekran görüntüsü ve yerel araç sonucu paylaşımı ayrıca onaylanır.

## v3.0.1 düzeltmesi
SQLite işlemlerinde veritabanı bağlantıları artık işlem başarılı olsa da hata verse de kesin olarak kapatılır. Bu, Windows'ta kurulum testleri sonrasında geçici jarvis.sqlite3 dosyasının silinememesi (WinError 32) hatasının doğrudan nedenini giderir. Önceki v3 kurulumu bağımlılık ve ses hazırlığı aşamalarını tamamladıysa güncellenen dosyaları kopyaladıktan sonra CALISTIR.bat ile doğrudan başlatılabilir; yüklemeyi yeniden yapmak zorunlu değildir.

## Mevcut v2/v3 kurulumunu güncelle
1. JARVIS'i kapat (HUD ve uygulama da kapanmalı).
2. ZIP içindeki `JARVIS-Local` klasörünün **içeriğini** daha önceki JARVIS klasörüne kopyala; aynı adlı kaynak dosyalarının üzerine yaz.
3. Önceden var olan `data`, `models`, `workspace` ve `.venv` klasörlerini silme. ZIP bunları içermez. İstersen önce kendi yedeğini al.
4. `GUNCELLE.bat` dosyasını çift tıkla. Yeni Python bağımlılıklarını kurar, var olan Ollama modelini yeniden indirmez; hazır Whisper ve Piper dosyalarını kontrol eder; Python testlerini çalıştırır.
5. Sonraki çalıştırmalarda `CALISTIR.bat`.

İlk kurulum için Windows 10/11 64 bit, Python 3.12/3.13 x64, Microsoft Edge WebView2 Runtime ve Ollama gerekir; `KURULUM.bat` dosyasını çalıştır. İlk kurulum/güncelleme internet gerektirir. Kurulumdan sonra Qwen, Whisper, Piper, yerel dosya araçları, HUD ve ekran algılama internetsiz çalışır. Ollama'nın kendi yerel servisi 127.0.0.1:11434 üzerinde çalışır; ayrı bir uygulama web sunucusu yoktur. Bu paket bağımsız EXE değil, çalıştırılabilir kaynak kod ve kurulum betikleridir.

## Ses ve animasyon
- Mikrofon otomatik açılır, cümle sırasında Whisper'ın geçici transkriptleri ekranda belirir. Varsayılan 850 ms sessizlikten sonra son metin **Enter gerektirmeden** gönderilir. Art arda gelen kısa yerel transkripsiyonlar kullanılır; ilk yükleme ve CPU performansı gecikme yaratabilir.
- CPU INT8 Faster Whisper küçük çok dilli model; GPU ağırlıklı Qwen. Yerel Piper ses hızı varsayılan 1,25×; 0,70–1,80× ayarlanabilir.
- İsteğe bağlı **Hey JARVIS** uyanma sözü: Whisper'ın çözdüğü metinde uyanma sözü aranır; ayrı bir düşük güç wake-word motoru değildir. Varsayılan kapalı.
- İsteğe bağlı **JARVIS dur**: kendi sesini oynatırken yerel mikrofonla kısa durdurma komutunu dinler; kulaklık önerilir. Tam çift yönlü konuşma değildir, yankı/yanlış algılama olabilir.
- Yeni açıkça durum değiştiren 3B görünümlü nokta bulutu, dönen orbital halka, dalga göstergesi ve CPU, RAM, GPU, VRAM ile GPU sıcaklığı göstergeleri. GPU bilgisi için NVIDIA sürücüsünün `nvidia-smi` aracı gerekir.
- Masaüstü HUD ekran sağ üstünde daima üstte, odak almayan ve tıklamayı arkaya geçiren ayrı native pencere. **Ctrl + sağ tık** HUD'ı kapatır; ana penceredeki HUD düğmesi tekrar açar.
- **Ctrl + Alt + Esc** acil durdurma: sonraki agent işlemlerini, onayları, sesi ve terminal işlemini durdurmayı dener. Başlamış ağ isteğini anında iptal etmeyebilir, tamamlanmış işlemler geri alınmaz.

## Ekran ve Computer Use
**Vizyon** sayfası veya sohbetin **Ekran** düğmesiyle tek seferlik görüntü al; sesle “Ekranımda ne var?” diyebilirsin. Qwen3.5:4b-64k'nin görsel yeteneğini kullanır. Aktif pencere (varsayılan) veya aktif monitör görüntüsü alınır. JARVIS hedef pencereyi görmek için kendi penceresini küçültebilir. Görüntü ve erişilebilirlik düğmeleri önizlemede gösterilir; COM/UI Automation her uygulamada tüm kontrolleri vermez.

“Ekrandaki arama kutusuna tıkla”, “Not Defteri'ne şunu yaz…”, “Biraz aşağı kaydır” gibi görevler: agent önce ekranı gözlemler, sonra fare tıklaması, metin girişi, desteklenen kısayollar veya kaydırma araçlarını seçer. Çok adımlı görevler 10 araç adımıyla sınırlıdır. Her fiziksel eylem için güncel gözlem kimliği gerekir; hedef pencere konumu/kimliği, tıklama noktası ve görüntü bölgesi yeniden kontrol edilir. Uyuşmazlık durumunda eylem yapılmaz. Sürekli ekran kaydı yoktur. Ekran görüntüsü RAM'de ve açık önizlemede kalır, geçmiş veritabanına ham JPEG yazılmaz; ekran hakkında üretilen metin cevaplar normal geçmişte bulunabilir. Görsel ve agent doğruluğu 4B modelin kapasitesi ve Windows uygulamalarına bağlıdır. Yönetici/UAC, güvenli masaüstü ve korumalı yüzeyler desteklenmez; güvenlik sınırlarını aşmaz.

## Üç onay seviyesi
Ayarlar > Dosya ve agent izinleri.
| Mod | Davranış |
| --- | --- |
| Her işlemde sor | Agent tarafından seçilen okuma, gözlem, gezinme ve eylemler için adım adım onay. |
| Yalnızca kritik işlemlerde sor (varsayılan) | Yerel okuma/listeleme, sistem bilgisi, gözlem ve sınırlı güvenli gezinme otomatik; dosya yazma gibi değişiklikler onaylı. |
| Rutin işlemlerde onay isteme | Yukarıdakilere ek olarak yeni klasör, yalnızca yeni güvenli metin dosyası, sınırlı ve bilinen etiketli gezinme ve doğrudan istenen Not Defteri metin girişi otomatik olabilir. |

Her modda keyfî PowerShell komutu, dosya silme/taşıma, mevcut dosya üzerine yazma, bilinmeyen tıklama hedefi, hassas tuş kombinasyonu, MCP çağrısı ve haricî veri aktarımı açık onay ister. Onay penceresinde tam parametre, komut veya ekran görüntüsü ve tıklama işareti gösterilir. Bu politika kesin bir güvenlik denetimi değildir; arayüz öğesi isimlerinden risk sınıflandırması sınırlıdır. Özellikle hassas uygulamalarda **Her işlemde sor** modunu kullan. Manuel terminal çalıştırma düğmesi kullanıcının doğrudan eylemidir. Reddedilen veya zaman aşımına uğrayan agent eylemi uygulanmaz. Model kendi onayını veremez.

PowerShell mevcut Windows hesabının normal yetkilerinde erişilebilen diskler ve uygulamalarla çalışabilir. Hızlı yerel dosya araçları seçtiğin çalışma klasöründe kalır; yalnız desteklenen türler. PowerShell ve Computer Use ayrı ayrı kapatılabilir. YouTube rastgele video komutu yalnızca açık metadata arar, videoyu varsayılan tarayıcıda açar, medya indirmez. Çevrimdışı web hizmetleri çalışmaz.

## Gemini veya başka API
Ayarlar > Model sağlayıcısı > Gemini. Gemini API anahtarını Google AI Studio'da oluşturup **yalnızca JARVIS'in Ayarlar ekranına** gir, kaydet. Anahtar oturum belleğindedir; yeniden açınca yeniden girilir. `gemini-4-hydrogen` ve `gemini-helium` saniyeler içinde üst menüden seçilebilir. Bu model kimliklerinin hesabında gerçekten erişilebilir olup olmadığını **Modelleri getir** ile öğren. Farklı Gemini kimliği yazılabilir. API hesabı/bölge/deneme erişimi, kota ve ücret sağlayıcıya bağlıdır; anahtar olmadan gerçek çağrı test edilmemiştir. 
- Otomatik mod yerel/gizli/ekran taleplerini Qwen'e yönlendirir, belirli karmaşık metin isteklerine Gemini önerir. Bu anahtar yokken yerel kalır. Heuristik yönlendirmedir.
- Varsayılan olarak uzak modele yeni kullanıcı mesajından önce onay; 'Gönder ve bir daha sorma' ile seçilen hedef/model izni hatırlanabilir. Yerel Qwen ile devam etme seçeneği. Sohbet geçmişi ve hafıza kendiliğinden uzak modele aktarılmaz. Gemini ekran görüntüsü ve metadata için ayrıca görüntülü paylaşım onayı ister. Yerel araç sonuçları da ayrı onaylıdır.
- Gemini agent yeteneği ayrı ayardan kapatılabilir. Özel OpenAI uyumlu API, endpoint/model/anahtar ile sohbet ve model destekliyorsa görsel analiz sunar; harici özel API agent araçlarına bağlanmaz.

## Ek işlevler
- Uzman profilleri: Genel, Araştırmacı, Yazılımcı, Operatör. İsteğe bağlı uzman gözden geçirme aynı yerel modelle ikinci sıralı çağrıdır, bağımsız çoklu agent değildir.
- Belgelerde arama: çalışma klasöründeki desteklenen metin/PDF dosyalarından ilgili bölümleri bulur. Kelime eşlemeli yerel retrieval, vektör veritabanı veya OCR değildir; tarama/dosya boyutu sınırları vardır.
- Hatırlatmalar: tek seferlik/günlük, SQLite'da kalıcı; JARVIS açıkken bildirim gelir. Windows Task Scheduler değildir.
- MCP: kullanıcının eklediği güvenilir stdio programlarının JSON `command` ve `args` yapılandırmasıyla bağlanabilir. Araç keşfini elle onayla; çağrılar da ayrı onay ister. MCP yalnız yerel Qwen için etkindir. Örnek: `{"my-tool":{"command":"C:/Tools/my-mcp.exe","args":[]}}`. Programı kendin güvenilir kaynaktan kurmalısın; yerel MCP programı kendi kullanıcı yetkilerinle çalışır ve internete erişebilir. Anahtarları MCP args içine yazma.

## Donanım ve veriler
12. nesil i5, RTX 4060 Ti 8 GB, 32 GB RAM için mevcut Qwen 4B 64K modeli kullanılır. Aktif bağlam varsayılan 8192 token (VRAM/latans dengesi); ayarlardan 65.536'ya kadar artırılabilir. Modelin eğitim/servis bağlam kapasitesiyle çalışma bağlamı ayrı ayarlardır. 64K aktif bağlamda CPU/RAM offload ve büyük gecikme oluşabilir.
Sohbetler, hafıza, ayarlar ve hatırlatmalar `data` altında saklanır. API anahtarları diske yazılmaz; ses kayıtları ve ekran görüntüsü dosyaya yazılmaz. Qwen normal Ollama yerel servisini kullanır. 
Kaynaklar: https://docs.ollama.com/api/chat — https://ai.google.dev/gemini-api/docs — https://pywebview.flowrl.com/ — https://github.com/SYSTRAN/faster-whisper — https://github.com/OHF-Voice/piper1-gpl — https://modelcontextprotocol.io/

## Test ve sınırlar
TEST_REPORT.txt içindeki otomatik test sonuçlarına bak. Canlı Windows mikrofonu, Win32 ekran yakalama/fare/klavye, native HUD tıklama geçirgenliği, gerçek model çalıştırma, Gemini hesap erişimi ve UI görsel render bu bulut geliştirme ortamında uçtan uca doğrulanmadı. İlk açılışta Not Defteri gibi düşük riskli bir hedefle test et. 
