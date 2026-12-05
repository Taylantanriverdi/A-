# Değişiklik Günlüğü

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
