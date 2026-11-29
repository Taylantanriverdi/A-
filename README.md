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

**Haritalar:** Şehir (alacakaranlıkta ıslak asfalt, sokak lambaları, dükkânlı binalar; engeller konteyner, beton bariyer ve bariyer kolu) ve Doğa (fiziksel gökyüzü, 3B karlı dağlar, rüzgârda sallanan çimler, çam ve yapraklı ağaçlar, ahşap çitli toprak yol; engeller kütük, kaya ve yapraklı kiriş). Gerçek zamanlı gölgeler var.

**Akıcılık:** Vücut takibi ayrı bir iş parçacığında (Web Worker) çalışır, sahne nesneleri GPU'da kaydırılır, shader'lar açılışta derlenir ve çözünürlük kare hızına göre otomatik ayarlanır.

**Modlar:** Klasik (3 can, kalp +1 can verir, en fazla 5) ve Sınırsız can (oyun hiç bitmez; her çarpma −25 puan, kalp +5 altın verir; "Koşuyu bitir" düğmesi ya da kamerada iki eli 2 sn havada tutarak bitirilir).

Altın puan verir.

**Karakter:** Robot gövdeli, kafası fotoğraftan bir çocuk. Menüdeki "Yüz fotoğrafı seç" ile bir fotoğraf (tercihen arka planı silinmiş PNG kafa) yüklenirse robotun kafası olur; robot koşarken uygun anlarda kafasını kameraya çevirir ve her altın toplandığında ekranda belirir (fotoğraf yalnızca tarayıcıda saklanır, hiçbir yere gönderilmez). Oyun bitince iki elini başının üstüne kaldırıp 1 saniye tutarsan yeniden başlar.

### Nasıl açılır
Kamera izni yalnızca `https://` veya `localhost` üzerinde çalışır:

```bash
python3 -m http.server 8000
```

Sonra Chrome/Edge'de `http://localhost:8000/NeonKosu.html` adresini aç. Kameradan 2–3 adım uzakta, başından dizlerine kadar görünecek şekilde dur. Klavyeyle de oynanabilir: ← → şerit, ↑ zıpla, ↓ eğil, Boşluk kollar, P duraklat, M ses, C (kamera modunda) yeniden kalibrasyon.
