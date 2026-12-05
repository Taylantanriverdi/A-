# Değişiklik Günlüğü

## V1.2.0 — 2026-12-05 (daha zor, kademeli ve her açılışta farklı sorular)

**Soru havuzu (200 → 1.360)**
- 5 parametrik üreteç (`gen_*.py`) 1.160 yeni soru ekler: mantık-örüntü 250, görsel algı 220, hafıza-dikkat 175, problem çözme 220, müzik-ritim 165, işitsel hafıza 130. Cevaplar kodla hesaplanır; çoğu tür bağımsız kontrolden geçer (sıralama bulmacaları, doğruluk tablosu, BFS, simülasyon).
- Zorluk ölçeği 1–3 yerine 1–5. Yeni sorular zorluk 2–5 (kolay %15, orta %30, zor %35, çok zor %20). Eski ID'ler değişmedi, geçmiş korunur.
- Yeni içerik: kalanlı paylaştırma, para üstü, zaman, ölçme, kesir hazırlığı, kombinasyon, terazi/emoji denklemleri, mantık bulmacaları, kod çözme, Stroop ve gürültülü ızgarada dikkat, ters/sıralı hafıza, çift görev, simetri/katlama/küp yığını, uzamsal yol bulma, tempo, aralık, transpoze ve melodi kalıpları.

**Kademeli zorluk (sıkmadan)**
- Her kategori için 1–5 seviye (1,5'ten başlar): doğruda yavaş yükselir, yanlışta düşer, üst üste yanlışta ekstra düşer.
- Test içi eğri: kolay ısınma → seviyede orta → sonda hafif zorlayıcı.
- Çok zor sorular yanlış yapıldığında hemen geri getirilmez; seviye düşükken zor tekrar yığılmaz.
- Seviyeler ebeveyn panelinde (Seviye sütunu) görünür ve yedeğe dahildir.

**Her açılışta farklı sorular**
- Yenilik, tekrar zamanı ve zorluk uyumu birlikte tartılır; rastgele sapma eklenir. Simülasyonda 60 günde 800+ farklı soru, ardışık testlerde ortak soru ≈ 0.
- Çoktan seçmeli seçeneklerin sırası her gösterimde karışır (Aynı/Farklı, 1./2. ses gibi sabit sıralılar hariç).

**Diğer**
- Ritim kliplerinde `beat` (tempo) desteği.
- `tools/simulate.py` simülasyon aracı, 6 yeni test (toplam 44).

## V1.1.0 — 2026-12-05 (alt ajan denetimi ve simülasyonu sonrası iyileştirmeler)

**Soru havuzu (170 → 200)**
- Tüm sorular tek tek denetlendi: bozuk karakter ("i̇nce"), sayı ekleri (16'nın, 24'ün), belirsiz analoji ve kafa karıştıran açıklamalar düzeltildi; nota adları Türkçeleştirildi.
- Zorluk ve alt beceri etiketleri düzeltildi; 30 yeni soru (2B örüntü, uzamsal, sıra hafızası, üç sesli karşılaştırma, yaratıcılık vb.).

**Oyun deneyimi (çocuk simülasyonu bulguları)**
- Ritim toleransı çocuğa uygun hale getirildi ve ritme de ikinci deneme hakkı verildi; ses çalarken davula dokunuşlar sayılmıyor.
- Ebeveyn görevlerinde parolasız "Sonra değerlendirilsin"; test sırasında çocuk ebeveyn parolası kuramaz.
- Siyah tuşa basınca yönlendirme, konfeti temizliği, "Devam" çift dokunma kilidi, 44 px dokunma hedefleri, iOS arka plan düzeltmesi.
- Hiç cevap verilmeden çıkılan boş oturumlar silinir.

**Veri ve güvenlik (denetim bulguları)**
- Her testte 15 soru garanti (yanlış-kota nedeniyle 14'e düşme giderildi).
- Değerlendirme bekleyen ebeveyn görevleri 7 gün tekrar seçilmez; yanlışlar ertesi güne gün bazlı döner.
- Yedek geri yükleme doğrulaması (Python ve tek dosya sürümü): bozuk yedek uygulamayı bozmaz.
- Cevaplanmamış sorunun cevabı sonuç ekranında sızmaz; XSS (nota/melodi cevabı) kapatıldı.
- Ebeveyn girişi: 5 hatalı denemeden sonra 30 sn kilit, tip kontrolleri, JSON hata yanıtları.
- Raporlar: ortalama başarı birleşik doğruluk; son/en iyi test yalnızca günlük testlerden; oturum özeti her cevapta güncel.
- 38 otomatik test (12 yeni regresyon testi).

**Bilinen sınırlar:** soru ortasında sayfa yenilenirse oturum devam ettirilemez; tek dosya sürümünde ebeveyn paneli kozmetik korumadır; kullanım süresi cevap sürelerinden hesaplanır (hafıza gösterimi ve gezinme dahil değil).

## V1.0.0 — 2026-12-05 (ilk çalışan sürüm)

**Yeni**
- Çocuk ana ekranı: 4 oyun dünyası (Zekâ, Müzik, Hafıza, Keşif), günlük 15 soruluk macera, 30 dk hedef çubuğu, yıldız ve rozetler.
- SQLite veritabanı (sorular, test oturumları, cevaplar, ilerleme, ebeveyn değerlendirmeleri).
- 170 özgün başlangıç sorusu (6 kategori, 3 zorluk seviyesi), açıklamalı çözümlerle.
- Akıllı soru seçimi: yeni veya tekrar zamanı gelmiş sorular; kategori dengesi; zorluk uyumu; aynı test içinde tekrar yok; ebeveyn görevi sınırı.
- Aralıklı tekrar: doğru → 1/3/7/14/30 gün; yanlış → ertesi gün.
- Cevaplama: ikinci deneme hakkı, cezasız ve olumlu geri bildirim, adım adım açıklamalar.
- Müzik: WebAudio ile piyano/ritim sesi (dosya gerekmez), ekranda piyano klavyesi, nota bulma, melodi tekrarı, ritim tekrarı (dokunarak), kalın-ince, melodi/ritim karşılaştırma.
- Mikrofonsuz ebeveyn destekli cevap sistemi; otomatik değerlendirilemeyenler ayrı raporlanır ve sonradan değerlendirilebilir.
- Test sonu raporu: toplam/doğru/yanlış/yüzde, kategori başarısı, önceki testlerle karşılaştırma, gelişim grafiği, yanlışların açıklaması.
- Parola korumalı ebeveyn paneli: özet, kategori/alt beceri/soru türü analizi, süre ve ikinci deneme takibi, günlük/haftalık kullanım, test ve soru geçmişi, gelişim grafiği.
- JSON yedekleme ve geri yükleme + her test sonunda otomatik yedek (`data/backups`).
- PWA (ana ekrana ekleme, çevrimdışı kabuk), responsive tasarım, Windows başlatma dosyası.
- 26 otomatik test + uçtan uca tarayıcı testi.
