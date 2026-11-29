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

Altın puan verir, kırmızı kalp +1 can verir (en fazla 5). Oyun bitince iki elini başının üstüne kaldırıp 1 saniye tutarsan yeniden başlar.

### Nasıl açılır
Kamera izni yalnızca `https://` veya `localhost` üzerinde çalışır:

```bash
python3 -m http.server 8000
```

Sonra Chrome/Edge'de `http://localhost:8000/NeonKosu.html` adresini aç. Kameradan 2–3 adım uzakta, başından dizlerine kadar görünecek şekilde dur. Klavyeyle de oynanabilir: ← → şerit, ↑ zıpla, ↓ eğil, Boşluk kollar, P duraklat, M ses, C (kamera modunda) yeniden kalibrasyon.
