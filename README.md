# A-

## Neon Koşu (`NeonKosu.html`)

Kameranın vücudunu tanıdığı 3B sonsuz koşu oyunu. Three.js ile neon şehir grafikleri, MediaPipe Pose ile vücut takibi.

| Hareket | Oyunda |
|---|---|
| Sağa / sola adım at | Şerit değiştir, duvarlardan kaç |
| Zıpla | Sarı-siyah alçak bariyerlerin üstünden geç |
| Eğil | Turuncu lazerin altından kay |
| Kollarını yana aç | Altın mıknatısı; altın kemerden geçince +10 altın |
| Kollarını kapat | Mavi dar geçitlerden geç (kollar açıksa çarparsın) |

**Haritalar:** Neon Şehir (gün batımında neon şehir) ve Doğa (karlı dağlar, çam ağaçları, çiçekli çayırlar, ahşap çitli toprak yol; engeller kütük, kaya ve yapraklı kiriş).

**Modlar:** Klasik (3 can, kalp +1 can verir, en fazla 5) ve Sınırsız can (oyun hiç bitmez; her çarpma −25 puan, kalp +5 altın verir; "Koşuyu bitir" düğmesi ya da kamerada iki eli 2 sn havada tutarak bitirilir).

Altın puan verir. Oyun bitince iki elini başının üstüne kaldırıp 1 saniye tutarsan yeniden başlar.

### Nasıl açılır
Kamera izni yalnızca `https://` veya `localhost` üzerinde çalışır:

```bash
python3 -m http.server 8000
```

Sonra Chrome/Edge'de `http://localhost:8000/NeonKosu.html` adresini aç. Kameradan 2–3 adım uzakta, başından dizlerine kadar görünecek şekilde dur. Klavyeyle de oynanabilir: ← → şerit, ↑ zıpla, ↓ eğil, Boşluk kollar, P duraklat, M ses, C (kamera modunda) yeniden kalibrasyon.
