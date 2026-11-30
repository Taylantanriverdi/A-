# Dental 5X grblHAL Firmware (NUCLEO-H743ZI2)

Bu klasör, Eding CPU5B kartının yerine geçecek **NUCLEO-H743ZI2** kartı için grblHAL yazılımını (firmware) otomatik olarak derler ve karta yükler.

> **Durum:** Dosyalar bulutta, grblHAL'in yapısı bilgisiyle yazıldı ve **henüz derlenmedi**. İlk derleme sizin bilgisayarınızda yapılacak. Bir hata çıkarsa `build_log.txt` dosyasını gönderin, düzeltilir.

## İçindekiler

| Dosya | Görevi |
|---|---|
| `build_firmware.bat` | **Çift tıklayın.** Her şeyi otomatik yapar. |
| `build_firmware.ps1` | Asıl derleme betiği (bat dosyası bunu çağırır). |
| `boards/nucleo_h743zi2_dental_map.h` | Hangi sinyalin hangi pine bağlı olduğunu tanımlar (kart haritası). |
| `my_machine.h` | grblHAL seçenekleri: 5 eksen, Ethernet, telnet, prob vb. |
| `platformio_dental.ini` | Yedek derleme ortamı tanımı. |
| `grbl_settings_dental.txt` | Karta yüklenecek ilk `$` ayarları (Eding `cnc.ini` değerlerinden). |
| `PIN_HARITASI.md` | Bağlantı tablosu, arayüz kartı devreleri, malzeme listesi, VFD ayarları. |

## 1. Derleme ve yükleme (tek adım)

1. Nucleo kartını **ST-LINK USB** konnektöründen (kartın kısa kenarındaki, CN1) bilgisayara takın. Bilgisayarda `NOD_H743ZI` adlı bir sürücü görünür.
2. `build_firmware.bat` dosyasına **çift tıklayın**.
3. Betik sırasıyla şunları yapar:
   - Python yoksa kurar (`winget` ile).
   - PlatformIO'yu kurar.
   - Git yoksa kurar.
   - grblHAL STM32H7xx kaynak kodunu `_build\STM32H7xx` klasörüne indirir.
   - Bu klasördeki kart haritasını ve ayarları kaynak koda yerleştirir.
   - Derler. İlk derleme 5–15 dakika sürer, sonrakiler daha kısa.
   - `out\dental5x_grblhal_latest.bin` dosyasını üretir.
   - Bu dosyayı `NOD_H743ZI` sürücüsüne kopyalar. Kartın LED'i yanıp söner, yükleme biter.
4. Pencerede **"YUKLEME TAMAM"** yazısını görmelisiniz. Tüm adımlar `build_log.txt` dosyasına yazılır.

İsteğe bağlı parametreler (PowerShell'den):
```bash
powershell -ExecutionPolicy Bypass -File build_firmware.ps1 -NoFlash
```
Sadece derler, karta yüklemez.
```bash
powershell -ExecutionPolicy Bypass -File build_firmware.ps1 -Clean
```
Kaynak kodu silip baştan indirir.

## 2. Çalıştığını kontrol etme

1. Kartın **kullanıcı USB** konnektörünü (CN13, ST-LINK'in karşı tarafı) veya **Ethernet** kablosunu takın.
2. DentalMill programını açın. Bağlantı olarak seri port (COMx) veya IP `192.168.1.50` seçip **Bağlan** deyin.
3. Konsola `$I` yazın. Aşağıdakine benzer bir cevap gelmeli:
   ```
   [VER:1.1f.2025xxxx:]
   [OPT:...]
   [BOARD:Nucleo-H743ZI2 Dental 5X]
   [NEWOPT:ENUMS,RT+,ETH,TELNET,WS,...]
   ok
   ```
   `BOARD` satırında **Nucleo-H743ZI2 Dental 5X** yazıyorsa doğru yazılım yüklenmiştir.
4. İlk kurulumda `grbl_settings_dental.txt` içindeki ayarları gönderin. DentalMill'de: **Ayarlar → grblHAL ayarlarını yükle**. Elle göndermek isterseniz her satırı tek tek konsola yazabilirsiniz.

## 3. Ethernet IP ayarı

Varsayılan IP `192.168.1.50` (sabit). Farklı bir ağ kullanıyorsanız USB ile bağlanıp şu komutları gönderin:

```
$301=0               (0 = sabit IP, 1 = DHCP)
$302=192.168.1.50    (kartın IP adresi)
$303=192.168.1.1     (ağ geçidi / modem)
$304=255.255.255.0   (ağ maskesi)
$305=23              (telnet portu)
```

Ardından kartı resetleyin (karttaki siyah RESET butonu ya da USB'yi çıkarıp takma).

Bilgisayarı karta doğrudan kabloyla bağlıyorsanız bilgisayarın Ethernet kartına `192.168.1.10 / 255.255.255.0` sabit IP verin. Bağlantıyı denemek için:
```bash
ping 192.168.1.50
```

## 4. Sorun giderme

| Belirti | Çözüm |
|---|---|
| Derleme hatası | `build_log.txt` dosyasının son 50 satırını gönderin. Pin, makro veya ortam adı düzeltilir. |
| `unsupported spindle PWM pin` benzeri hata | Kart haritasında `SPINDLE_PWM_PIN` için alternatif olarak PE9 (TIM1_CH1) kullanılır. Hata mesajını gönderin. |
| `git clone` başarısız | İnternet bağlantısını veya kurum güvenlik duvarını kontrol edin. Sonra `-Clean` ile tekrar deneyin. |
| `winget` yok | Windows 10/11'de Microsoft Store'dan "App Installer" uygulamasını kurun, ya da Python'u python.org'dan "Add to PATH" seçeneği işaretli kurun. |
| NOD_H743ZI sürücüsü görünmüyor | ST-LINK USB'sini (CN1) kullandığınızdan emin olun. `out\dental5x_grblhal_latest.bin` dosyasını sürücüye elle sürükleyip bırakabilirsiniz. |
| Sürücüde FAIL.TXT oluştu | ST-LINK yazılımını güncelleyin (STM32CubeProgrammer veya ST-LINK Upgrade aracıyla), sonra tekrar deneyin. |
| Ethernet bağlanmıyor | `ping 192.168.1.50` deneyin. Kablonun ışıkları yanıyor mu? IP ayarlarını USB üzerinden `$302` vb. ile kontrol edin. |
| Home sırasında eksen ters gidiyor | `$3` (yön tersleme) maskesinde ilgili ekseni değiştirin. Maske değerleri: X=1, Y=2, Z=4, A=8, B=16. |
| Home sensörü algılamıyor | `?` raporunda `Pn:` harflerine bakın. Gerekirse `$5` ile girişleri tersleyin. |
| Spindle devri ters (S büyüdükçe yavaşlıyor) | `$16=4` gönderin. |

## 5. Bilinen varsayımlar (ilk derlemede doğrulanacak)
- grblHAL STM32H7xx deposunda board seçimi `BOARD_MY_MACHINE` → `boards/my_machine_map.h` ile yapılıyor. Değilse betik `driver.h`'ye kendisi ekliyor.
- `platformio.ini` içinde `nucleo_h743zi` kartlı ve Ethernet'li bir ortam bulunup kopyalanıyor. Bulunamazsa `platformio_dental.ini` kullanılıyor (bölüm adları `common` ve `eth_networking` varsayıldı).
- Spindle PWM için PA8 (TIM1_CH1) seçildi. Sürücünün desteklediği PWM pinleri listesinde yoksa PE9 kullanılacak.
- 5. motor makroları `M3_*` (A) ve `M4_*` (B) olarak tanımlandı.
- AUX giriş ve çıkış makroları `AUXINPUTn_*` / `AUXOUTPUTn_*`. Eski sürücü sürümlerinde adlar farklı olabilir.
