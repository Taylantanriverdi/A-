# DentalMill iş akışı analizi

Makinenin günlük kullanımında karşılaşılan adımlar ve yazılımın karşılığı.

| Aşama | Adım | Yazılımda | Nerede |
|---|---|---|---|
| Devreye alma | Bağlantı (USB / Ethernet / demo) | ✔ | Üst çubuk |
| | grblHAL ayarlarını karta yükleme / okuma | ✔ | Ayarlar |
| | Eding ↔ grblHAL koordinat ofseti | ✔ (yeni) | Ayarlar → Koordinat ofseti |
| | Magazin, sensör, değişim noktası, G54 kalibrasyonu | ✔ | Kalibrasyon |
| | Tehlikeli ölçüm parametrelerinin engellenmesi | ✔ | Kalibrasyon, çevirici |
| | Ayar yedekleme / geri yükleme | ✔ (yeni) | Bakım → Yedekleme |
| Her açılış | HOME, Kilit aç, alarm | ✔ | Makine paneli |
| | HOME yapıldı mı takibi | ✔ (yeni) | İş öncesi kontrol |
| | Alarm/hata kodlarının Türkçe açıklaması | ✔ (yeni) | Konum paneli, Konsol, hata pencereleri |
| | Spindle ısıtma | ✔ (yeni) | Bakım → Spindle ısıtma |
| Takımlar | Takım değiştir / ölç / boy kontrolü / T0 | ✔ | Takımlar |
| | Magazinde hangi takım var | ✔ (yeni) | Takımlar → Magazin ve frez ömrü |
| | Frez ömrü (dk), kalan %, yeni frez | ✔ (yeni) | Takımlar → Magazin ve frez ömrü |
| | Toplam spindle çalışma saati | ✔ (yeni) | Takımlar, Bakım |
| İş öncesi | Dosya açma, analiz, 3B önizleme, STL | ✔ | İş |
| | Kontrol listesi (makine, HOME, analiz, takım, ömür, operatör onayları) | ✔ (yeni) | İş → BAŞLAT |
| | Dosya simülasyonu ×1…×250 | ✔ | İş → Dosya simülasyonu |
| İş sırasında | Duraklat / devam / durdur | ✔ | İş, Makine paneli |
| | Canlı 3B, eş zamanlı | ✔ | İş → Canlı 3B |
| | Zamana dayalı ilerleme, kalan süre, bitiş saati | ✔ | İş → Çalıştır |
| Kesinti sonrası | Kaldığı yerden devam | ✔ (yeni) | İş → Kaldığı yerden devam… |
| İş sonrası | İş geçmişi (CSV + tablo) | ✔ (yeni) | Bakım → İş geçmişi |

## Kaldığı yerden devam nasıl çalışır
1. Dosya seçilen satıra kadar makineye gönderilmeden çevrilir: o noktada gereken takım, F, S, soğutma, G0/G1, G90/G91 ve takım ucunun son iş koordinatı bulunur.
2. Güvenli Z; takım farklıysa takım değişimi, aynıysa boy yeniden ölçülür (G92 kaybolmuş olabilir).
3. Spindle açılır, devrin oturması beklenir, soğutma açılır.
4. Güvenli Z → A/B → X/Y → son Z + 3 mm → yavaş G1 (en fazla 300 mm/dk) ile son Z.
5. Program o satırdan devam eder.

En güvenli devam noktaları takım değişiminden hemen sonraki satırlardır (listede önerilir). Ortadan devamda takım son konuma **üstten** iner; 5 eksen alt kesimlerde (undercut) bu yolda malzeme olabilir.

## Bilinen sınırlar
- Süre tahminleri ivmesizdir; gerçek süre farkı iş sırasında ölçülüp kalan süreye yansıtılır.
- Gerçek kartla (NUCLEO-H743ZI2) henüz deneme yapılmadı: `$I`, `$pins` ile doğrulanacak.
- Frezelenmiş parçanın (malzeme kaldırma) modeli yok; STL takım ucu yolunun zarfıdır.
