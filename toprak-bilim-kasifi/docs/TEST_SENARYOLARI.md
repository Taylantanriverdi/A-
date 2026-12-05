# Test Senaryoları — V1.2.0

## A. Otomatik testler
`python -m unittest discover -s tests -v` → 44 test: soru havuzu bütünlüğü (≥100 soru, benzersiz ID, seçenek/doğru cevap tutarlılığı), seçim (15 soru, 5-5-5 dağılım, tekrar yok, ebeveyn görevi sınırı, gezegen görevleri), puanlama (%100 / %0, ikinci deneme, ritim değerlendirme, karşılaştırma), ebeveyn (parola, çocuğun kendini değerlendirememesi, bekleyen görev raporu), kalıcılık (yeniden başlatma, yedek-geri yükleme, otomatik yedek), statik dosyalar/PWA.

Tarayıcı testi (Node + Playwright, sunucu açıkken): `node tests/e2e_playwright.js http://localhost:8765 iPad` ve `... Windows`
(iPad = 1024×768 dokunmatik, Windows = 1366×768). 15 soruyu tamamlar, sonuç ekranını ve ebeveyn panelini gezer; JS hatası olursa başarısız olur.

## B. Elle test — Windows
| # | Adım | Beklenen |
|---|------|----------|
| W1 | `BASLAT_WINDOWS.bat` çift tık | Siyah pencerede adresler görünür, tarayıcı açılır, çocuk ana ekranı gelir |
| W2 | Günlük Macera’ya bas | 15 soru, üstte ilerleme çubuğu, yıldız sayacı |
| W3 | Bir soruyu bilerek yanlış yap | “Bir kez daha dene” mesajı, ikinci hak; ikinci yanlışta doğru cevap + açıklama, ceza yok |
| W4 | Ses sorusunda 🔊 Dinle | Sesler çalar; melodi/ritim tekrar dinlenebilir |
| W5 | Piyano klavyesine tıkla | Tuş sesi çıkar, tuş renk değiştirir |
| W6 | Testi bitir | Toplam/doğru/yanlış/%, kategori çubukları, grafik, yanlışların açıklaması |
| W7 | Pencereyi kapat, tekrar başlat | Yıldızlar, geçmiş, grafik yerinde |
| W8 | 👪 → parola belirle → paneli gez | Özet, Testler, Sorular, Değerlendirme, Ayarlar çalışır |
| W9 | Ayarlar → Yedek indir; sonra Geri yükle | JSON iner; geri yükleme sonrası testler aynı |
| W10 | Yeni test başlat | Önceki testteki sorular tekrar gelmez; uygulamayı kapatıp açınca da farklı sorular gelir |
| W11 | 2-3 test çöz, ebeveyn paneli → Özet | Kategori başına “Seviye” sütunu doğrulara göre yükselir |

## C. Elle test — iPad (Safari)
| # | Adım | Beklenen |
|---|------|----------|
| I1 | Safari’de `http://<bilgisayar-ip>:8765` | Ana ekran açılır |
| I2 | Paylaş → Ana Ekrana Ekle | Simge oluşur, tam ekran açılır |
| I3 | Soru ekranında dokunma | Büyük butonlar, çift dokunmada yakınlaşma olmaz |
| I4 | Ses (🔊 Dinle, piyano, davul) | İlk dokunuştan sonra ses çalar (sessiz anahtarı kapalı olmalı) |
| I5 | Ritim sorusunda davula hızlı art arda dokun | Her dokunuş kaydedilir, “Bitti” aktif olur |
| I6 | Yatay/dikey döndür | Düzen bozulmaz |
| I7 | iPad’de test bitir; bilgisayarda ebeveyn panelini aç | Test panelde görünür |

> Not: V1 geliştirilirken uygulama bulut ortamında Chromium ile (iPad ve Windows ekran boyutları, dokunmatik emülasyon) otomatik test edildi. **Gerçek iPad Safari ve gerçek Windows kurulumu bu belgedeki adımlarla sizin tarafınızdan bir kez doğrulanmalıdır.**

## D. Müzik / ebeveyn senaryoları
| # | Adım | Beklenen |
|---|------|----------|
| M1 | Nota bulma: duyulan notayı bas, Cevapla | Doğruysa yıldız; yanlışsa doğru tuş yeşil + nota adı |
| M2 | Melodi tekrarı: notaları sırayla bas | Sayı tamamlanınca Cevapla aktif |
| M3 | “Ebeveyn cevabı gir” → parola → “Doğru” | Cevap test kaydına eklenir (yıldız verilir) |
| M4 | Ebeveyn görevinde “Sonra değerlendireceğim” | Panelde Değerlendirme sekmesinde rozetli bekleyen görev |
| M5 | Bekleyen görevi panelden Doğru/Yanlış yap | Test başarı yüzdesi güncellenir |
| M6 | Çocuk ekranından parolasız değerlendirme dene | Parola ister; yanlış parolada reddeder |
