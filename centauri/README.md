# Elegoo Centauri Carbon – Wi-Fi Kumanda

Yazıcıyla yerel ağ üzerinden, Elegoo'nun **SDCP v3** protokolüyle konuşur
(`ws://<ip>:3030/websocket`, keşif için UDP 3000 portuna `M99999`).

| Dosya | Ne işe yarar |
|---|---|
| `CentauriKumanda.html` | Tarayıcı paneli: çift tıklayıp açın, IP girin, Bağlan. Kurulum gerektirmez; telefonda da çalışır. |
| `centauri_kontrol.py` | Komut satırı aracı (Python 3.8+, ek kütüphane yok). Yazıcıyı ağda otomatik bulur. |

## Hızlı başlangıç
```
python centauri_kontrol.py kesfet
python centauri_kontrol.py --ip 192.168.1.50 durum
python centauri_kontrol.py --ip 192.168.1.50 jog
```

## Komut durumu
| Özellik | SDCP | Durum |
|---|---|---|
| Durum / sıcaklık / konum | Cmd 0 | doğrulanmış |
| Nozül / tabla / kabin sıcaklığı | Cmd 403 | doğrulanmış |
| Fanlar, kabin ışığı, baskı hızı | Cmd 403 | doğrulanmış |
| Duraklat / devam / durdur | 129 / 131 / 130 | doğrulanmış |
| **Eksen hareketi (X/Y/Z)** | Cmd 401 | **deneysel**: Elegoo SDK'sında var, CC firmware'inde doğrulanmadı |
| **Home** | Cmd 402 | **deneysel** |

Desteklenmeyen bir komut yazıcının ana yazılımını çökertip aktif baskıyı
öldürebilir. Bu yüzden iki araç da 401/402'yi yalnızca yazıcı boştayken ve
tek tek gönderir. Her komuttan sonra yazıcının hâlâ cevap verip vermediğini
kontrol eder. İlk denemeyi yazıcının başındayken yapın.

## USB / Bluetooth
- **USB:** Yazıcıdaki USB portu yalnızca flash bellek içindir. Dışarıya
  seri G-code bağlantısı açmaz, bu yüzden bilgisayardan USB ile motor sürülemez.
- **Bluetooth:** Yazıcıda Bluetooth yok.
- **Wi-Fi:** Desteklenen tek yol bu.

Centauri Carbon 2 farklı bir protokol kullanır (MQTT 1883 + erişim kodu).
Bu araç CC1 içindir.

Protokol kaynağı: https://github.com/bjan/pycentauri (docs/PROTOCOL.md)
