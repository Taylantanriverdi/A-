# 3D Baskı Parçaları — 6 Eksenli Robot Kol

![Montaj](montaj.png)

## Çift taraflı yataklama

Kol hiçbir eklemde sadece servo milinin üzerinde durmaz:

- **Omuz, dirsek, bilek:** Kol iki rulman arasında döner. Servo tarafında,
  servo milini çevreleyen büyük ve ince bir **6807 rulman**, karşı tarafta
  M8 cıvata üzerinde bir **608 rulman** var.
- **Bilek döndürme ve uç döndürme:** Dönen parça servonun önündeki **6807
  rulmana** oturur.
- **Taban:** Döner tabla **6008 rulmanın** üzerinde döner.

Kolun ağırlığını ve darbeleri rulmanlar taşır, servo sadece döndürür.
Böylece servoların dişlileri ve milleri korunur.

Bu tasarım ilk sürümdür ve gerçek parçalarla henüz denenmedi. Bilgisayarda
bütün parçaların her eklem ±90° dönerken birbirine sürtmediği kontrol edildi.
Ama servoların, hornların ve rulmanların gerçek ölçüleri markadan markaya biraz
değişir. Bu yüzden **önce `00_uyum_testi`'ni bas** ve elindeki parçaları takıp dene.

Toplam erişim yaklaşık 35 cm.

## Servolar ve yük hesabı

| Eklem | Servo | Kol yatay uzanmışken kullanılan güç |
|---|---|---|
| Taban (J1) | DS3218 (20 kg·cm) | ~%0 (taşıma yükü rulmanda) |
| **Omuz (J2)** | **DS3235 (35 kg·cm)** | **%47** |
| Dirsek (J3) | DS3218 (20 kg·cm) | %37 |
| Bilek döndürme (J4) | MG996R (11 kg·cm) | %2 |
| Bilek eğme (J5) | MG996R (11 kg·cm) | %8 |
| Uç döndürme (J6) | MG996R (11 kg·cm) | %0 |

Kütleler tasarımdan hesaplandı: plastik parçalar, servolar, rulmanlar ve cıvatalar
dahil. Kural şu: bir servo sürekli olarak gücünün %50'sinden fazlasını
kullanmamalı. Omuz servosu bu yüzden **DS3235**. Gövdesi DS3218 ile birebir
aynı ölçüde, aynı cebe takılır.

Hesabı kendin tekrarlamak istersen (örneğin ileride tutucu ekleyince):
`python -m robot_arm_sim.tork`

---

## 1. Basılacak parçalar (`stl` klasörü)

| Dosya | Ne işe yarar | Doluluk |
|---|---|---|
| `00_uyum_testi.stl` | **İlk bunu bas.** Servo cebi, 608 ve 6807 rulman yuvaları, 6807 göbek pimi, horn yuvası, M8 somun yuvası, insert deliği | %20 |
| `01a_taban_ust.stl` | Taban üst plakası (J1 servosu ve 6008 rulman) | %40 |
| `01b_taban_govde.stl` | Taban gövdesi (masaya vidalanır, kablo deliği devre tarafında) | %25 |
| `02a_doner_tabla.stl` | Döner tabla ve omuz çatalı (J2 servosu ve 6807 rulman) | %50 |
| `02b_taban_gobek.stl` | 6008 rulmanın içine geçer, J1 hornuna bağlanır | %60 |
| `03_ust_kol.stl` | Üst kol (dirsekte J3 servosu ve 6807 rulman) | %30 |
| `04_on_kol.stl` | Ön kol (ucunda J4 servosu ve 6807 rulman) | %25 |
| `05a_bilek_gobek.stl` | J4 hornuna ve 6807 rulmana oturur | %60 |
| `05b_bilek_dondurme.stl` | Bilek çatalı (J5 servosu ve 6807 rulman) | **%15, 3 duvar** |
| `06_bilek.stl` | Bilek (ucunda J6 servosu ve 6807 rulman) | **%15, 3 duvar** |
| `07_uc_flans.stl` | Uç flanşı (J6 hornuna ve 6807 rulmana oturur, ileride tutucu buraya takılır) | **%15, 3 duvar** |
| `08_ara_pul.stl` | 1, 2 ve 3 mm ara pullar. Horn ile parça arasında boşluk kalırsa | %100 |

Bütün parçalar doğru baskı yönünde hazırlandı. Kollardaki pencereler ve
göbeklerdeki halka şeklindeki oyuklar ağırlığı azaltmak için var. Bilek
parçalarındaki düşük doluluk da bilerek seçildi: kolun ucu hafif olursa omuz
servosu daha az zorlanır.

## 2. Baskı ayarları

| Ayar | Değer |
|---|---|
| Malzeme | **PETG** (olmazsa PLA+) |
| Katman yüksekliği | 0,2 mm |
| Duvar (perimeter) | **4** |
| Üst/alt katman | 5 |
| Doluluk | Tablodaki gibi, desen gyroid ya da cubic |
| Duvar (bilek parçaları) | 3 |
| Destek (support) | Gerekmez* |

\* `03`, `04` ve `06`'nın göbeğinde yana doğru 8 mm çıkan yuvarlak bir pim var.
Bu pimin altı biraz sarkabilir. Sarkarsa zımparayla düzelt, ya da dilimleyicide
sadece o bölgeye destek ekle. Servo ceplerinin üst kenarı 41 mm'lik köprüdür,
fan açıkken sorunsuz basılır.

---

## 3. Gerekli metal parçalar

| Parça | Adet | Nerede |
|---|---|---|
| **6807 rulman** (35×47×7) | **5** | Her servonun önünde: omuz, dirsek, bilek döndürme, bilek, uç |
| 608ZZ rulman (8×22×7) | 3 | Omuz, dirsek, bilek (karşı taraf) |
| 6008 rulman (40×68×15) | 1 | Taban |
| **Servolar** | 1× **DS3235**, 2× DS3218, 3× MG996R | Omuz DS3235; taban ve dirsek DS3218; bilek MG996R |
| M8×25 cıvata + M8 somun | 3 | Omuz, dirsek, bilek |
| 25T metal disk horn (Ø25) | 6 | Her servoya bir tane |
| M3×20 vida | 4 | Döner tabla → taban göbeği → J1 hornu |
| M3×16 vida | 16 | Göbekleri hornlara bağlar (üst kol, ön kol, bilek, bilek döndürme) |
| M3×10 vida | 4 | Uç flanşı → J6 hornu |
| M3×10 havşa başlı vida | 4 | Taban üst plakası → taban gövdesi |
| M3 dişli insert (Ø4, 5–6 mm boy) | 8 | Taban gövdesine 4, uç flanşına 4 |
| M4 vida | 4 | Tabanı masaya bağlar |
| Servo vidaları | 24 | Servo kutusundan çıkar |

> **Horn delikleri:** Tasarımda horn vida delikleri 16 mm çaplı bir daire
> üzerinde. Hornundaki delikler farklıysa uyum testinde hemen görürsün.
> Bana ölçüyü söyle, bütün dosyaları ona göre yeniden üreteyim.

---

## 4. Montaj

**Başlamadan önce:** Bütün servoları devreye bağla ve **orta konuma (90°)
getir.** Hornları ancak bundan sonra tak. Kol bu durumda dimdik yukarı bakar;
simülasyondaki başlangıç duruşu da budur.

### Omuz, dirsek ve bilek (aynı yöntem)
1. **6807 rulmanı** çatalın servo tarafındaki yuvarlak halkaya, içeriden bastırarak oturt.
2. **Servoyu** aynı duvardaki cebe dışarıdan sok ve servo vidalarıyla bağla.
3. Kolun **göbeğine** hornu 4× M3×16 ile bağla (vidalar göbeğin karşı tarafından girer).
4. Göbeğin karşı tarafına **608 rulmanı** bastır.
5. Göbeğin yuvarlak pimini 6807'nin içine it. Aynı anda horn servonun miline geçer.
6. Karşı duvardan **M8×25 cıvatayı** sok. Cıvata duvardaki somuna vidalanır, ucu 608'in içine girer.
7. **Servo vidalarını en son sık.** Servo cebinde biraz boşluk ve oval delikler var.
   Göbek rulmana oturunca servo kendini milin ekseniyle hizalar, ancak ondan sonra vidaları sık.
   Önce sıkarsan servo mili ile rulman birbirine ters kuvvet uygular ve eklem sıkışır.

### Bilek döndürme ve uç döndürme
1. 6807 rulmanı uç plakasının dışındaki halkaya bastır.
2. Servoyu uç plakasındaki cebe içeriden sok ve vidala.
3. Hornu servoya tak. `05a` göbeğini (ya da `07` flanşı) rulmanın içine ve hornun üstüne oturt.
4. `05b`'yi `05a`'nın üstüne koy. Üstten 4× M3×16 vida `05b`'den ve `05a`'dan geçip horna girer.
   (Flanşta: 4× M3×10.)

### Taban
1. `01b`'nin üstteki 4 deliğine M3 insertleri havyayla göm.
2. J1 servosunu `01a`'nın altından cebe sok ve vidala. 6008'i üstteki yuvaya bastır.
3. `01a`'yı `01b`'nin üstüne M3×10 havşa vidalarla bağla.
4. J1'e hornu tak. `02b`'yi rulmanın içine bastır (gevşekse bir damla rulman
   sabitleyici, ör. Loctite 603, sür). Üstüne `02a`'yı koy ve 4× M3×20 ile sık.

**Horn ile parça arasında boşluk kalırsa** (kol eksen boyunca oynuyorsa)
`08_ara_pul`'dan uygun kalınlıkta olanı araya koy.

---

## 5. Simülasyon

Simülasyondaki kol bu dosyalardan üretilir, yani ekranda gördüğün kol basacağın
kolun aynısıdır: aynı plastik parçalar, gerçek görünümlü servolar, rulmanlar
ve cıvatalar. Kolun yanında kontrplak bir plaka üzerinde devre de görünür:

- ESP32 (breadboard üstünde)
- PCA9685 servo sürücü
- 6V 10A güç kaynağı, 10A sigorta, açma-kapama anahtarı ve 1000µF kondansatör
- Güç kaynağının toprak hattı (sarı-yeşil). **Metal kasalı güç kaynağında
  toprak bağlantısı şarttır.** 220V tarafını bilmiyorsan hazır, kapalı kasalı
  bir 6V adaptör kullan ya da bir elektrikçiye bağlat.
- Bütün kablolar, renkleriyle
- Her parçanın adı ve hangi pinin nereye gittiği plakanın üstünde yazıyor

Eklemler ±90° ile sınırlı, tıpkı gerçek servolar gibi. Simülasyondaki motorlar
da gerçek servoların gücüyle sınırlı ve parçalar gerçek ağırlıklarında. Yani kol
gerçekte zorlanacaksa simülasyonda da zorlanır ve sarkar.

## 6. Ölçüleri değiştirmek

Bütün parçalar `robot_kol.scad`'dan, devre `elektronik.scad`'dan üretiliyor.
Değişiklik gerekirse ölçüyü bana söylemen yeterli. Dosyaları ve simülasyon
modelini yeniden üretip güncellemeye eklerim (`python 3d_parcalar/model_olustur.py`).
