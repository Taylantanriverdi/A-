# Değişiklik Günlüğü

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
