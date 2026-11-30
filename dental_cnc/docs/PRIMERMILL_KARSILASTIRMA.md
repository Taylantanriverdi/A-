# PrimerMill 2 (Eding) → DentalMill (grblHAL) karşılaştırması

Kaynak: `claude/exciting-allen-zzq037` dalı, `PrimerMill_Kod_Inceleme/` (özellik envanteri 235 madde, TASARIM.md, ekran görüntüleri).
Makinenin çalışma şekli (takım değişimi makroları, ölçüm, G92 ile boy, yuva koordinatları) değiştirilmedi.

## Arayüz (PrimerMill 2 düzeni)
| PrimerMill 2 | DentalMill |
|---|---|
| Üst şerit: ◆ PRIMER, büyük durum hapı, bağlantı çipi, DEMO, saat/tarih, yuvarlak ACİL STOP | ✔ aynı |
| Renkler: yeşil HAZIR, mavi ÇALIŞIYOR, kehribar DURAKLATILDI, kırmızı ALARM, mor HAZIRLIK | ✔ aynı (HOME gerekli = mor) |
| Sol menü: Üretim, Takımlar, Kalibrasyon, Ayarlar, Kayıtlar, Uzaktan | ✔ Üretim, Takımlar, Kalibrasyon, Ayarlar, **Bakım**, Kayıtlar (Uzaktan yok, aşağıya bakın) |
| Alt şerit: son mesaj, dokununca Kayıtlar; acil stopta KİLİDİ KALDIR | ✔ |
| Üretim: İş kartı (dosya, %, GEÇEN / KALAN / BİTİŞ / SATIR), Takım kartı, Simülasyon, Konum (İŞ/MAKİNE), İlerleme oranı −/%100/+ | ✔ |
| 6 büyük düğme: İŞ SEÇ, BAŞLAT/DEVAM, DURAKLAT, DURDUR, TAKIM, TEMİZLİK; pasifken altında nedeni | ✔ |
| Bakım şeridi: HOME, PARK, ALARMI TEMİZLE, YENİ BLOK | ✔ (+ KALDIĞI YERDEN, ANALİZ RAPORU, STL) |
| Takımlar: yuva kartları (HAZIR / İŞ MİLİNDE / AYARSIZ / BOŞ), SENSÖR, MANUEL | ✔ |
| Tn'i AL, FREZİ BIRAK, TAKIM BOYUNU ÖLÇ, AŞINMA KONTROLÜ (M100), İŞ MİLİ BOŞ MU?, YUVAYA GİT, YAKLAŞ, YUKARI, PENS AÇ/KAPAT | ✔ |
| Sekmeler: Takım değişimi, Yuva ayarı, Hareket (jog), İş mili ve hava, Frez ömrü | ✔ (Yuva ayarı = Kalibrasyon sekmesinde) |
| 1024×768 … 1920×1080 | ✔ en küçük pencere 888×757 |

## İşlevler
| PrimerMill 2 | DentalMill | Not |
|---|---|---|
| Yazılım ACİL STOP; Esc her pencerede; kilit kalıcı (kapanınca sürer); kilitliyken hareket yok | ✔ | grblHAL: feed hold + soft reset + M5/M9/üfleme kapalı |
| İlerleme oranı %10 adım, %120 üstü onay | ✔ | grblHAL 0x91/0x92/0x90, durum raporundaki `Ov` gösterilir |
| Açılışta otomatik bağlan + geri sayımlı HOME (İPTAL / ŞİMDİ BAŞLA) | ✔ | Ayarlar › Açılış ve iş akışı |
| Kaldığı yerden devam: KALDIĞI YERDEN / YAKIN NOKTADAN / BAŞTAN | ✔ KALDIĞI YERDEN / **Tn BAŞINDAN** / BAŞTAN | kayıt kalıcı (state.json), açılışta iş seçili gelir |
| TEMİZLİK → PARK | ✔ | Z üst + kol yatay (G54 A/B) → G30 |
| YAKLAŞ yalnız mil boşken ve son YUVAYA GİT bu yuvaysa | ✔ | |
| Pens iş mili dönerken açılmaz | ✔ | gerçek spindle durumu (|A: + işlenen M3/M5) |
| Tehlikeli işlem onayı: eski/yeni değerler, otomatik yedek, varsayılan VAZGEÇ | ✔ | yedek alınamazsa yazılmaz |
| YENİ BLOK: isim/numara kazıma, KAZI VE İŞE BAŞLA / SADECE İSMİ KAZI, bloklar.csv | ✔ | G-kod PrimerMill altın çıktılarıyla **birebir aynı** (7 test) |
| Frez ömrü, spindle saati | ✔ | |
| Analiz: takımlar, süre, hata varsa başlatma engeli | ✔ | + limit, desteklenmeyen kod, satır başına süre |
| Kayıtlar: mesaj geçmişi + MDI | ✔ | + alarm/hata kodlarının Türkçe açıklaması |
| Yedekle / yedekten yükle | ✔ | Bakım › Yedekleme |

## Bilerek farklı / taşınmayan
- **Eding'e özgü**: Eding penceresini gizleme, cncapi.dll, makro yamaları, Eding yeniden başlatma → grblHAL'de karşılığı yok.
- **Disk kalibrasyonu (kumpasla, 5 adım)** ve **Otomatik kalibrasyon (iletken temas, 18 nokta, Gauss-Newton)**: henüz taşınmadı. Prob verisinin grblHAL'den toplanması (G38 sonuçları) ile yapılabilir; ayrı iş olarak önerilir.
- **Uzaktan erişim (telefon portalı, PIN)**: taşınmadı. Canlı 3B sayfası yalnız bu bilgisayarda (127.0.0.1) açılır.
- **Kiosk / Windows başlangıç görevi**: taşınmadı.
