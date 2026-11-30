# DentalMill — Dental 5 Eksen CNC (Nucleo-H743ZI2 + grblHAL)

![DentalMill](docs/screenshot.png)

## Arayüz

PrimerMill 2 düzeni: üstte durum hapı ve **ACİL STOP** (klavye: **Esc**, her pencerede), solda menü (Üretim, Takımlar, Kalibrasyon, Ayarlar, Bakım, Kayıtlar), altta son mesaj. Ayrıntılı karşılaştırma: `docs/PRIMERMILL_KARSILASTIRMA.md`.

## Hızlı başlangıç (Windows)
1. `KURULUM.bat` dosyasına çift tıklayın. Python, gereken paketler ve masaüstü kısayolu otomatik kurulur. Dosyalar `Masaüstü\nucleo` klasörüne kopyalanır.
2. Masaüstündeki **DentalMill** kısayolunu açın. Kart yokken "Sahte kart (demo)" ile her şeyi deneyebilirsiniz.
3. Firmware: Hazır derlenmiş dosya `firmware\prebuilt\dental5x_grblhal_nucleo_h743zi2.bin` (Nucleo'nun NOD_H743ZI sürücüsüne sürükleyip bırakın). Kendiniz derlemek için: `firmware\build_firmware.bat` dosyasına çift tıklayın. grblHAL indirilir, derlenir ve Nucleo'ya yüklenir. Ayrıntılar `firmware/README.md` ve `firmware/PIN_HARITASI.md` dosyalarında.
5. **Canlı 3B simülasyon (eş zamanlı):** DentalMill açılınca tarayıcıda canlı 3B sayfa da açılır (İş sekmesindeki kutucukla kapatılabilir, **Canli 3B simulasyon** düğmesiyle tekrar açılır). Makinenin (demo veya gerçek kart) anlık konumu, A/B disk hareketi, spindle devri, takım, pens/üfleme/kesim havası ve prob durumu DentalMill ile aynı anda görünür; spindle dönerken takım ucunun geçtiği yol iz olarak çizilir.
6. **Dosya simülasyonu:** İş sekmesinde dosyayı açtıktan sonra **3B simulasyonu ac** düğmesine basın. Makinenin işi nasıl yapacağı (eksenler, spindle, takım değişimi, prob, A/B disk hareketi) tarayıcıda 3B açılır; hız ×1 (gerçek zaman), ×5, ×10 … ×250. Dosyalar `simulasyon` klasörüne yazılır, internet gerekmez.
7. **Demo hızı:** Bağlantı "Sahte kart (demo)" iken **Demo hizi** listesinden işin hızını seçin: *x1 gercek zaman*, x5, x10 … *Anlik* (test).
4. Güncelleme: `GUNCELLE.bat` dosyasını masaüstüne kopyalayın; her çift tıklamada en son sürüm GitHub'dan indirilir, `Masaüstü\nucleo` klasörüne kurulur (`machine.json` korunur), testler çalışır ve isteğe bağlı firmware derlenir.

---

## Proje: Eding CPU5B → Nucleo-H743ZI2 + grblHAL

Bu projenin amacı, Eding CNC CPU5B kartıyla çalışan 5 eksenli dental freze makinesini (eksenler XYZAB) **Nucleo-H743ZI2 + grblHAL** ile çalıştırmak ve bunun için yeni bir PC yazılımı (Python + Qt) yazmaktır.

hyperDENT post-processor'ü **değiştirilmiyor**. hyperDENT'in ürettiği mevcut dosyalar olduğu gibi okunur. Eding'e özel satırları bu yazılım çevirir.

## Mimari

```
[PC yazılımı - Python/Qt]                     [Nucleo-H743ZI2 + grblHAL]
 hyperDENT .nc  →  çevirici  →  gönderici  ──►  5 eksen hareket, homing, prob
                    (GOSUB, M6, M100)    ◄──   spindle, pens, hava, girişler
```

## Şu anki durum: 1. adım (çevirici + simülatör) ve 2. adım (gönderici) tamam

| Modül | Görevi |
|---|---|
| `dentalcnc/translator.py` | `GOSUB CHECK_EMPTY_TOOL / Z_SAFE / AZXY_SAFE`, `Tn M6`, `M100`, `M101`, `G30` satırlarını `macro.cnc` davranışının karşılığına açar. Manuel ve otomatik (6 yuvalı magazin) takım değişimini destekler. |
| `dentalcnc/render.py` | Çevrilen akışı düz grblHAL G-code'una dönüştürür (`M64/M65`, `M66`, `G38.2`, `G92`, `M61`). |
| `dentalcnc/simulator.py` | Akışı donanım olmadan yürütür. Makine limitlerini, desteklenmeyen kodları ve takım değişimlerini kontrol eder, süre tahmini yapar. |
| `dentalcnc/transport.py` | USB seri veya Ethernet (telnet, port 23) bağlantısı. |
| `dentalcnc/grbl.py` | grblHAL istemcisi. Cevapları (`ok`, `error`, `ALARM`, `<durum>`, `[PRB]`) ayrıştırır. Karakter sayma ile hızlı ve kayıpsız akış sağlar. |
| `dentalcnc/sender.py` | İş gönderici. Prob sonucu, boy kontrolü (`M100`), boş mil kontrolü ve operatör onaylarını iş sırasında yürütür. Hata veya alarmda durur ve kaynak satır numarasını bildirir. Mildeki takımı `state.json` dosyasında saklar (Eding'deki `#5008` gibi). |
| `dentalcnc/fakegrbl.py` | Sahte grblHAL. Donanım yokken gönderici ve arayüz bununla test edilir. |
| `dentalcnc/grbl_settings.py` | grblHAL `$` ayar taslağını üretir. |
| `machine.json` | Eding `cnc.ini` dosyasından alınan eksen ayarları, konumlar ve kalıcı değişkenler (`#4000–#4033`). |

## Kullanım

```bash
python3 -m dentalcnc check dosya.nc                 # çevir + simüle et + rapor ver
python3 -m dentalcnc translate dosya.nc -o cikti.gcode
python3 -m dentalcnc settings                       # grblHAL $ ayar taslağı
python3 -m dentalcnc run dosya.nc --fake            # sahte kartla dene
python3 -m dentalcnc run dosya.nc --port COM3       # USB ile Nucleo
python3 -m dentalcnc run dosya.nc --host 192.168.1.50   # Ethernet ile Nucleo
python3 -m pytest -q
```

## Gerçek dosyalarla sonuç (hyperDENT, 3 iş)

| Dosya | grblHAL satırı | 5 eksen eş zamanlı | Takımlar | Tahmini süre* | Sonuç |
|---|---|---|---|---|---|
| A1 | 67.562 | 17.122 | T1→T2→T3→T0 | 0:09:10 | UYGUN |
| A3 | 870.252 | 84.227 | T1→T2→T3→T0 | 1:59:11 | UYGUN |
| B1 | 224.268 | 0 (3+2) | T1→T2→T3→T0 | 0:30:28 | UYGUN |

\* İvme hesaba katılmadan bulunan alt sınır. Gerçek süre daha uzun olur.

## I/O eşlemesi (taslak, bağlantı aşamasında kesinleşecek)

| Eding | İşlev | grblHAL |
|---|---|---|
| AUX2 OUT (`M54/M55 P2`) | Pens aç/kapa | `M64/M65 P0` |
| AUX4 OUT (`M54/M55 P4`) | Koni üfleme | `M64/M65 P1` |
| AUX1 IN (`M56 P1`) | Hava basıncı | `M66 P0 L3` |
| Prob girişi | Takım sensörü | grblHAL probe |
| PWM1 | Spindle (RHZ-0.75 invertör) | spindle PWM |

## Açık konular
- `machine_offset`: grblHAL'in homing sonrası makine koordinatı, özellikle A ekseninde, Eding'den farklı olabilir. Devreye alma sırasında ölçülecek.
- 5 eksen hareketlerde ilerleme hızının hangi eksenlere uygulandığı Eding ile grblHAL arasında farklı olabilir. Bu fark gerçek makinede ölçülecek (iki süre tahmini bunun etkisini gösteriyor).
- Boy kontrolü (`M100`) ve boş mil kontrolü düz G-code'da karar veremez. `run` komutu (`sender.py`) bu kontrolleri yürütür. `translate` çıktısını başka bir programla gönderirseniz bu kontroller yapılmaz.
- `M66` (hava bekleme) zaman aşımında grblHAL'in vereceği cevap ve `G4 P0`'ın planlayıcıyı boşaltması gerçek kartta doğrulanacak.

## Arayüz (`dentalcnc/gui`)
Bağlantı (USB / Ethernet / demo), konum göstergesi, home/kilit/reset/hold/STOP, jog, spindle/pens/hava, iş yükleme + analiz + 3D önizleme + çalıştırma, takım değiştirme/ölçme/M100, yuva-sensör-G54 kalibrasyonu, grblHAL ayarları, konsol/MDI.

```bash
python3 -m dentalcnc gui --demo
```

## Sonraki adımlar
1. Firmware'i kullanıcının bilgisayarında derlemek (`build_log.txt` geri bildirimi)
2. Nucleo-H743ZI2 pin haritası ve grblHAL derlemesi
3. Arayüz kartı (3.3V ↔ 5/24V), bağlantılar, devreye alma
