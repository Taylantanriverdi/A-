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

## Düğmeler (PrimerMill 2 ile birebir davranış)
| Düğme | PrimerMill 2 | DentalMill (önce → şimdi) |
|---|---|---|
| HOME | Onaylı; acil stop/bağlantı/çalışıyor kontrolü; önce CncReset sonra home_all; home yoksa altın kenar | Önce: yalnız `$H`. Şimdi: onay, hareket sürüyorsa reddeder, tutuk/duraklatılmış durumdan önce yavaşlayıp reset, sonra `$H`; HOME yoksa altın kenarlı **HOME GEREKLİ**; **İŞLEMİ DURDUR** ile iptal |
| RESET (ALARMI TEMİZLE) | CncReset; çalışırken onay; acil stopta KİLİDİ KALDIR olur; panel durumunu sıfırlar | Önce: yalnız `$X`. Şimdi: süren iş/işlemi keser, yavaşlayarak durup kartı sıfırlar, alarmı açar; alarmda kırmızı **RESET · ALARM**; ACİL STOP'ta **KİLİDİ KALDIR** |
| DURDUR | Onaylı (KU-02); yalnız iş | Önce: onaysız, yalnız iş. Şimdi: işte onaylı; iş yokken HOME / takım değişimi / park sürerken **İŞLEMİ DURDUR** olur ve hemen keser |
| TEMİZLİK / PARK | TEMİZLİK ve ayrı PARK düğmesi, ikisi de onaylı | Önce: tek düğme (1. basış temizlik, 2. park), onaysız. Şimdi: ayrı **PARK** düğmesi, ikisi onaylı |
| TAKIM | T1–T6 + BOŞALT (T0) seçimi, onaylı değişim | Önce: Takımlar sayfasına gidiyordu. Şimdi: seçim penceresi (milde olan / magazinde olmayan pasif) + onay; TAKIMLAR SAYFASI kısayolu |
| İŞ SEÇ | Dokunmatik liste (İŞLER), GÖZAT… | Önce: Windows dosya penceresi. Şimdi: en yeni üstte dokunmatik liste + GÖZAT… |
| İlerleme oranı | %30–%150, yüzdeye dokun = %100 | Şimdi aynı (art arda hızlı basışta da sınır korunur) |
| Pasif düğme | Altında neden, ipucu, dokununca alt şeritte | Büyük düğmeler + bakım şeridi + Kapat: neden ipucunda, dokununca alt şeritte |
| Takımlar düğmeleri | AL/ÖLÇ/AŞINMA/BOŞ MU/YUKARI normal onay; YUVAYA GİT/YAKLAŞ tehlikeli onay | Önce: yalnız PENS AÇ ve FREZİ BIRAK onaylıydı. Şimdi hepsi onaylı |
| Kapat (sol menü altı) | PROGRAM / BİLGİSAYAR KAPAT / YENİDEN BAŞLAT; iş sürerken pasif | Eklendi (demo'da bilgisayar kapatılmaz) |

## Uçtan uca simülasyon ile bulunan ve düzeltilen hatalar
Demo kartla gerçek pencere üzerinde 18 senaryo + tüm sayfalardaki ~100 düğmeye tek tek basan tarama.
| Hata | Sonuç (önce) | Düzeltme |
|---|---|---|
| Alarmda `$X`/`$H` sırasında gelen "Alarm" durum raporu komutu hata sayıyordu | HOME / RESET rastgele başarısız | `$` komutları durum raporundaki alarmı yok sayar (kartın ALARM:n bildirimi hâlâ hata) |
| Bağlantı kopması algılanmıyordu (özellikle ağ kablosu) | İş "çalışıyor" görünür, ekran HAZIR | USB anında, ağ 4 sn cevapsızlıkta: iş durur, devam kaydı, HOME gerekli |
| Makine dururken (onay beklerken) DURAKLAT | Ekran DURAKLATILDI, makine devam ediyordu | Gönderici de bekler |
| Devam satırı kartın *aldığı* satırdı | Devamda tampondaki satırlar atlanabilirdi | Kartın *işlediği* satır (Bf + pay); `$10=511` |
| Reset/durdur sonrası spindle "dönüyor" sanılıyordu | Pens aç engelli, 3B'de mil dönüyor | Kart resetlenince spindle/soğutma kapalı sayılır |
| Alarmda BAŞLAT ve hareket düğmeleri etkindi | Kart reddediyordu | Alarmda yalnız HOME / RESET |
| ACİL STOP / DURDUR ile kesilen HOME | "HOME yapıldı" sayılabiliyordu | Reset sayacı + durum kontrolü |
| Analiz sürerken başka dosya seçmek | Eski dosyanın raporu yenisinin yerine geçebilirdi | Eski analiz sonucu yok sayılır |
| KALAN süre | Duraklatma/onay beklemeleri hızı düşürüyordu | Beklemeler hesaba katılmaz |
| Hareket sekmesi Soft reset / STOP | Hareketteyken konum kaybı (ALARM:3) | Güvenli RESET / durdurma |
| İş sonu SATIR göstergesi | Son satırlar görünmeyebiliyordu | Bitişte toplam satır |
| Durdurma mesajları | Bağlantı kopması "operatör durdurdu" yazıyordu | Gerçek neden yazılır |
