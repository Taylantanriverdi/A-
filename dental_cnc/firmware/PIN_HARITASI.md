# NUCLEO-H743ZI2 Pin Haritası ve Arayüz Kartı (Dental 5X)

> **Önemli:**
> - Konnektör ve pin etiketleri (CN7–CN12, Dxx) Nucleo-144 Zio düzenine göre yazıldı. Kablolamadan önce kartın kullanım kılavuzundaki (ST **UM2407**) pin tablosundan doğrulayın.
> - Bu pin haritası `boards/nucleo_h743zi2_dental_map.h` dosyasıyla birebir aynı. Biri değişirse diğeri de değişmeli.
> - grblHAL'de fonksiyona atanmayan yardımcı pinler tanım sırasına göre numaralanır: kart haritasında pens/üfleme/yedekler `AUXOUTPUT0..3` (M64/M65 P0..P3), hava basıncı ve motor alarmı `AUXINPUT0..1` (M66 P0..P1) olarak en başta tanımlıdır. Firmware'i yükledikten sonra `$pins` komutuyla doğrulayın.
> - Nucleo pinleri **3.3V**'tur (çoğu 5V toleranslı olsa da). Hiçbir pine doğrudan 24V verilmez. Tüm makine sinyalleri arayüz kartından geçer.

## 1. Blok şema

```
                    +--------------------- 24V DC (makine) ------------------------+
                    |                                                               |
 PC (DentalMill) ===Ethernet/USB===+                                               |
                                   |                                               |
                       +-----------v-----------+        +------------------------+  |
                       |   NUCLEO-H743ZI2      |        |   ARAYÜZ KARTI         |  |
                       |   grblHAL             | 3.3V   |                        |  |
                       |  STEP x5 (PE2..PE6) --+------->| 74HCT245 (5V tampon) --+--+--> GMT PUL+/DIR+ (5V)
                       |  DIR  x5 (PD0..PD5) --+------->|                        |     PUL-/DIR- = GND
                       |  ENA     (PD6) -------+------->| 74HCT245 -> E-STOP role kontağı --> GMT ENA
                       |  PWM     (PA8) -------+------->| PWM->0-10V modülü ------+--> VFD AVI / GND
                       |  SP_EN   (PD7) -------+------->| ULN2803 -> 24V röle ----+--> VFD FWD-COM
                       |  AUX0..3 (PC9..PC12) -+------->| ULN2803 -> 24V valf ----+--> Pens, Üfleme
                       |  MIST    (PG3) -------+------->| ULN2803 -> 24V valf ----+--> Kesim havası
                       |                       |        |                        |
                       |  LIMIT x5 (PF0..PF8) <+--------| PC817 opto <------------+--- NPN prox. (24V)
                       |  PROBE   (PE15) <-----+--------| PC817 opto <------------+--- Takım sensörü
                       |  RESET   (PF9)  <-----+--------| PC817 opto <------------+--- E-STOP izleme kontağı
                       |  HOLD/START (PF10/PE11)<-------| PC817 opto <------------+--- Panel butonları
                       |  AUXIN0 (PE14) <------+--------| PC817 opto <------------+--- Hava basınç şalteri
                       |  AUXIN1 (PF13) <------+--------| PC817 opto <------------+--- GMT ALM zinciri
                       +-----------------------+        +------------------------+

 DONANIM E-STOP ZİNCİRİ (yazılımdan bağımsız):
   E-STOP butonu (NC) -> Güvenlik rölesi/kontaktör:
     - GMT sürücülerin ENA hattını keser (motorlar durur)
     - VFD FWD (çalıştırma) hattını keser ve/veya VFD girişindeki kontaktörü düşürür
     - Valflerin 24V beslemesini keser (pens kapalı kalır: valf tipine dikkat)
     - Ayrı bir kontak Nucleo RESET girişine (PF9) gider (grblHAL alarma geçer)
```

## 2. Sinyal tablosu

| # | Sinyal | grblHAL | Nucleo pin | Konnektör (Zio) | Arayüz devresi | Makine tarafı |
|---|---|---|---|---|---|---|
| 1 | X STEP | X_STEP | **PE2** | CN9 D56 | 74HCT245 → 5V | GMT X PUL+ (PUL− = GND) |
| 2 | Y STEP | Y_STEP | **PE4** | CN9 D57 | 74HCT245 → 5V | GMT Y PUL+ |
| 3 | Z STEP | Z_STEP | **PE5** | CN9 D58 | 74HCT245 → 5V | GMT Z PUL+ |
| 4 | A STEP | M3_STEP | **PE6** | CN9 D59 | 74HCT245 → 5V | GMT A PUL+ |
| 5 | B STEP | M4_STEP | **PE3** | CN9 D60 | 74HCT245 → 5V | GMT B PUL+ |
| 6 | X DIR | X_DIRECTION | **PD0** | CN9 D67 | 74HCT245 → 5V | GMT X DIR+ |
| 7 | Y DIR | Y_DIRECTION | **PD1** | CN9 D66 | 74HCT245 → 5V | GMT Y DIR+ |
| 8 | Z DIR | Z_DIRECTION | **PD3** | CN9 D55 | 74HCT245 → 5V | GMT Z DIR+ |
| 9 | A DIR | M3_DIRECTION | **PD4** | CN9 D54 | 74HCT245 → 5V | GMT A DIR+ |
| 10 | B DIR | M4_DIRECTION | **PD5** | CN9 D53 | 74HCT245 → 5V | GMT B DIR+ |
| 11 | Motor ENABLE (ortak) | STEPPERS_ENABLE | **PD6** | CN9 D52 | 74HCT245 → E-stop rölesi NO kontağı | 5 GMT ENA+ (paralel) |
| 12 | Spindle PWM | SPINDLE_PWM (TIM1_CH1) | **PA8** | CN12 (morpho) pin 23 | PWM→0-10V modülü (5 kHz) | VFD AVI (+) / GND |
| 13 | Spindle ENABLE | SPINDLE_ENABLE | **PD7** | CN9 D51 | ULN2803 → 24V röle | VFD FWD ↔ COM |
| 14 | Spindle DIR (yedek) | SPINDLE_DIRECTION | **PG2** | CN8 D49 | ULN2803 → röle | VFD REV (kullanılmıyor) |
| 15 | Kesim havası (M7) | COOLANT_MIST | **PG3** | CN8 D50 | ULN2803 → 24V valf | Hava valfi |
| 16 | Yedek (M8) | COOLANT_FLOOD | **PC8** | CN8 D43 | ULN2803 | — |
| 17 | Pens aç (M64 P0) | AUXOUTPUT0 | **PC9** | CN8 D44 | ULN2803 → 24V valf | Pens pnömatik valfi (Eding AUX2 "OpenClamp2") |
| 18 | Koni üfleme (M64 P1) | AUXOUTPUT1 | **PC10** | CN8 D45 | ULN2803 → 24V valf | Üfleme valfi (Eding AUX4 "Blowing4") |
| 19 | Yedek çıkış (M64 P2) | AUXOUTPUT2 | **PC11** | CN8 D46 | ULN2803 | — |
| 20 | Yedek çıkış (M64 P3) | AUXOUTPUT3 | **PC12** | CN8 D47 | ULN2803 | — |
| 21 | X home | X_LIMIT | **PF0** | CN9 D68 | PC817 (24V) | NPN prox. X |
| 22 | Y home | Y_LIMIT | **PF1** | CN9 D69 | PC817 | NPN prox. Y |
| 23 | Z home | Z_LIMIT | **PF2** | CN9 D70 | PC817 | NPN prox. Z |
| 24 | A home | M3_LIMIT | **PF7** | CN9 D62 | PC817 | NPN prox. A |
| 25 | B home | M4_LIMIT | **PF8** | CN9 D61 | PC817 | NPN prox. B |
| 26 | E-STOP izleme | RESET | **PF9** | CN9 D63 | PC817 | E-stop rölesinin yardımcı kontağı |
| 27 | Feed hold | FEED_HOLD | **PF10** | CN9 A5 | PC817 | Panel butonu (opsiyonel) |
| 28 | Cycle start | CYCLE_START | **PE11** | CN10 D5 | PC817 | Panel butonu (opsiyonel) |
| 29 | Kapı (opsiyonel) | SAFETY_DOOR | **PE12** | CN10 D39 | PC817 | Kapı switchi (`SAFETY_DOOR_ENABLE 1` yapılırsa) |
| 30 | Takım sensörü | PROBE | **PE15** | CN10 D37 | PC817 (hızlı tepki için 6N137 tercih) | Takım boyu sensörü |
| 31 | Hava basıncı (M66 P0) | AUXINPUT0 | **PE14** | CN10 D38 | PC817 | Basınç şalteri (Eding AUX1 "ClampAir1") |
| 32 | Motor alarm (M66 P1) | AUXINPUT1 | **PF13** | CN10 D7 | PC817 | 5 GMT ALM çıkışı seri/paralel zincir |
| — | 5V / 3.3V / GND | — | — | CN8 (5V, 3V3, GND) | Arayüz kartı lojik besleme | — |

**Kullanılmayan (dokunulmayan) pinler:**
- Ethernet: PA1 PA2 PA7 PB13 PC1 PC4 PC5 PG11 PG13
- USB: PA9–PA12 PG6 PG7
- ST-LINK: PD8 PD9
- SWD: PA13 PA14 PB3
- LED: PB0 PE1 PB14
- Diğer: PC13 (buton), PC14 PC15 PH0 PH1

**EXTI kuralı:** STM32'de aynı pin numarasına sahip iki giriş aynı anda kesme kullanamaz. Kesmeli girişlerin numaraları 0, 1, 2, 7, 8, 9, 10, 11, 12, 13, 14, 15 olarak hepsi farklı seçildi. Bir pin değiştirilirse bu kurala dikkat edin.

## 3. Arayüz kartı devreleri

### 3.1 STEP / DIR / ENA → GMT IGSS sürücüleri
- GMT IGSS girişleri optokuplörlüdür. Ortak katot bağlantı kullanılır: PUL−, DIR− ve ENA− uçları GND'ye bağlanır, PUL+, DIR+ ve ENA+ uçları **5V** sürülür.
- **74HCT245** (veya 74AHCT125) 5V ile beslenir. 3.3V girişi HCT ailesi yüksek kabul eder. Çıkışlar 5V'tur ve kanal başına yaklaşık 15 mA sürer.
- Her çıkışa seri 100 Ω direnç konur (kablo yansımasını sönümler).
- Adım frekansı en çok yaklaşık 83 kHz'dir (A ekseni). GMT sürücüler 200 kHz'e kadar kabul eder. Kablolar kısa ve ekranlı olmalı.
- Sürücü girişleri 24V istiyorsa (bazı modellerde PUL 24V seçeneği vardır): 2.2 kΩ seri direnç ya da 24V tampon kullanılır. **Sürücünün etiketine bakın.**
- ENA hattı E-stop rölesinin NO kontağından geçer. E-stop basılınca motorlar donanımla durur.

### 3.2 24V girişler (proximity, sensör, buton, basınç, ALM)
- **NPN proximity (NO):**
  - Sensörün kahverengi ucu +24V'a, mavi ucu 0V'a bağlanır.
  - Sensörün siyah (çıkış) ucu, PC817 LED katoduna gider. LED anodu 2.2 kΩ (yaklaşık 10 mA) üzerinden +24V'a bağlanır.
  - PC817 transistör tarafında emiter GND'ye, kolektör Nucleo pinine gider. Pinde 4.7 kΩ pull-up (3.3V'a) ve 100 nF filtre olur.
  - Sensör algılayınca pin LOW olur. grblHAL normal mantığı budur (`$5=0`).
- **Takım sensörü:** Hızlı ve kararlı tepki için 6N137 (hızlı opto) önerilir. Bu girişe 100 nF yerine 10 nF filtre konur.
- **GMT ALM:** Sürücülerin alarm çıkışları (opto, açık kolektör) paralel bağlanıp tek PC817'ye girer. Böylece herhangi bir sürücü alarm verirse `M66 P1` HIGH/LOW olur. PC yazılımı bunu izler.
- **E-stop izleme:** E-stop rölesinin boş bir kontağı PC817 üzerinden PF9'a gider. grblHAL'de `ESTOP_ENABLE` açık olduğu için bu giriş alarm ve kilit üretir.

### 3.3 24V çıkışlar (valfler, VFD röle)
- **ULN2803** (8 kanal Darlington) girişleri 3.3V ile çalışır. Çıkışlar valf ya da röle bobininin eksi ucunu GND'ye çeker. Bobinlerin artı ucu +24V'tadır.
- ULN2803'ün COM pini (10) +24V'a bağlanır. Bu, dahili flyback diyotlarını devreye sokar.
- **VFD FWD girişine doğrudan transistör bağlanmaz.** Araya küçük bir 24V röle (kontak: FWD ↔ COM) konur. Böylece VFD tarafı yalıtılmış olur.
- **Pens valfi:** Elektrik kesilince pensin **kapalı** kalması (takımın düşmemesi) gerekir. Valf tipini buna göre seçin (normalde kapalı, yay dönüşlü 5/2 vb.).

### 3.4 Spindle hızı: PWM → 0-10V
- Hazır "PWM to 0-10V" modülü kullanılır (yaygın tipler 1–3 kHz veya 5 kHz girişlidir, 12–24V beslemelidir).
- PA8 sinyali önce 74HCT245 ile 5V'a yükseltilip modüle verilir. Modülün çıkışı VFD'nin **AVI (veya VI/FIV)** ucuna, GND'si VFD'nin **GND/ACM** ucuna bağlanır.
- `S42000` gönderilince %100 PWM ve 10V elde edilmeli. Bu durumda VFD, ayarlı maksimum frekansı (700 Hz) vermelidir.
- Hız ters çalışıyorsa (S yükselince devir düşüyorsa) `$16=4` ile PWM terslenir.

## 4. RHZ-0.75 VFD ayar ipuçları

> Parametre numaraları modele göre değişir. **Mutlaka cihazın kılavuzunu kontrol edin** ("kılavuzu kontrol et" olarak işaretlenenler).

| Ayar | Değer | Açıklama |
|---|---|---|
| Çalıştırma komutu kaynağı | Dış terminal (FWD/REV) | Örn. P0.01 / F0.02 = 1 *(kılavuzu kontrol et)* |
| Frekans kaynağı | Analog AVI (0–10V) | Örn. P0.02 / F0.03 = AVI *(kılavuzu kontrol et)* |
| Maksimum frekans | **700 Hz** | 2 kutuplu spindle: 42000 rpm / 60 = 700 Hz |
| Üst sınır frekansı | 700 Hz | — |
| Taban (base) frekans | Spindle etiketine göre (DC-38/0.75DF için genelde 700 Hz) | V/F eğrisi |
| Nominal gerilim | Spindle etiketi (genelde 220V) | — |
| Alt sınır frekans | ~100–150 Hz | Yüksek hız spindle'ları düşük devirde ısınır (6000–9000 rpm altına inmeyin) |
| Hızlanma süresi | 5–8 s | Eding'de spindleRampUpTime = 1 s idi; VFD rampası daha uzunsa yazılımdaki bekleme süresi uzatılır |
| Yavaşlama süresi | 5–8 s | Fren direnci yoksa çok kısa tutmayın (aşırı gerilim hatası verir) |
| AVI 0V ↔ frekans | 0 Hz | — |
| AVI 10V ↔ frekans | 700 Hz | — |
| Motor akımı | Spindle etiketi | Aşırı akım koruması |

## 5. Malzeme listesi (BOM, arayüz kartı)

| Adet | Malzeme | Not |
|---|---|---|
| 2 | 74HCT245 (DIP-20 veya SOIC) | 10 STEP/DIR + ENA + PWM tamponu |
| 12 | PC817 optokuplör | Limit ×5, E-stop, hold, start, kapı, hava, ALM, yedek |
| 1 | 6N137 hızlı opto | Takım sensörü |
| 1 | ULN2803A | Valfler, VFD rölesi, kesim havası |
| 2 | 24V röle (SPDT, 5 A) | VFD FWD, yedek |
| 1 | E-stop güvenlik rölesi (ör. PNOZ benzeri) veya 24V kontaktör + 2 NO/1 NC yardımcı kontak | Donanım acil stop |
| 1 | PWM → 0-10V modülü (5 kHz uyumlu) | VFD hız referansı |
| 1 | 24V → 5V DC-DC (1 A) | Arayüz kartı ve Nucleo beslemesi (Nucleo'yu 5V_EXT ile besleyecekseniz JP ayarına bakın) |
| 15 | 2.2 kΩ 0.5 W | Opto LED dirençleri (24V) |
| 15 | 4.7 kΩ | Pull-up (3.3V) |
| 15 | 100 nF + 2× 10 nF | Giriş filtreleri |
| 12 | 100 Ω | STEP/DIR seri dirençleri |
| — | Klemensler (5.08 mm), pin header (Nucleo konnektörlerine), ekranlı kablo, ferrit | — |

## 6. Doğrulama sırası (ilk enerji)
1. Motorların güç kablosu takılı değilken arayüz kartını besleyin. `?` ile durum raporuna bakın:
   - Home sensörüne metal yaklaştırınca `Pn:X`, `Pn:Y`, ... görünmeli.
   - Takım sensörüne dokununca `Pn:P` görünmeli.
2. E-stop'a basın: grblHAL alarm vermeli (`ALARM` veya `Pn:R`), ENA hattı düşmeli.
3. `M64 P0` / `M65 P0` ile pens valfinin, `M64 P1` ile üflemenin, `M7` / `M9` ile kesim havasının çalıştığını duyun.
4. `S20000 M3` gönderin: VFD yaklaşık 333 Hz göstermeli. Ardından `M5`.
5. Motor gücünü verin. Jog ile her ekseni küçük adımlarla hareket ettirin, yönleri doğrulayın (`$3` maskesi). Son olarak `$H` ile home edin.
