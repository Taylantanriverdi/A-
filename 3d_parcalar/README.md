# 3D Baskı Parçaları — 6 Eksenli Robot Kol

![Montaj](montaj.png)

Bu tasarım ilk sürümdür ve gerçek parçalarla henüz denenmedi. Bilgisayarda
bütün parçaların birbirine sürtmeden ±100° döndüğü kontrol edildi.
Ama servoların, hornların ve rulmanların gerçek ölçüleri markadan markaya
biraz değişir. Bu yüzden **önce `00_uyum_testi`'ni bas** (yaklaşık 1 saat)
ve elindeki parçaları ona takıp dene.

Toplam erişim yaklaşık 35 cm. Masadan omuz eksenine yükseklik yaklaşık 12 cm.

---

## 1. Basılacak parçalar (`stl` klasörü)

| Dosya | Adet | Ne işe yarar | Doluluk |
|---|---|---|---|
| `00_uyum_testi.stl` | 1 | **İlk bunu bas.** Servo cebi, 608 rulman yuvası, horn yuvası, M8 somun yuvası ve insert deliği testi | %20 |
| `01a_taban_ust.stl` | 1 | Taban üst plakası. J1 servosu altına vidalanır, 6008 rulman üstüne oturur | %40 |
| `01b_taban_govde.stl` | 1 | Taban gövdesi. Masaya M4 vidalarla sabitlenir | %25 |
| `02a_doner_tabla.stl` | 1 | Döner tabla ve omuz çatalı (J2 servosu) | %50 |
| `02b_taban_gobek.stl` | 1 | 6008 rulmanın içine geçer, J1 hornuna bağlanır | %60 |
| `03_ust_kol.stl` | 1 | Üst kol (dirsekte J3 servosu) | %40 |
| `04_on_kol.stl` | 1 | Ön kol (ucunda J4 bilek döndürme servosu) | %35 |
| `05_bilek_dondurme.stl` | 1 | Bilek döndürme parçası (J5 servosu) | %40 |
| `06_bilek.stl` | 1 | Bilek (ucunda J6 servosu) | %35 |
| `07_uc_flans.stl` | 1 | Uç flanşı. İleride tutucu buraya takılacak | %40 |
| `08_ara_pul.stl` | 1 set | 1, 2 ve 3 mm ara pullar. Horn ile parça arasında boşluk kalırsa | %100 |

Bütün parçalar doğru baskı yönünde hazırlandı, dilimleyicide çevirmene gerek yok.

## 2. Baskı ayarları

| Ayar | Değer |
|---|---|
| Malzeme | **PETG** (olmazsa PLA+) |
| Katman yüksekliği | 0,2 mm |
| Duvar (perimeter) | **4** |
| Üst/alt katman | 5 |
| Doluluk | Tablodaki gibi, desen gyroid ya da cubic |
| Destek (support) | **Gerekmez** |

Servo ceplerinin üst kenarı 41 mm'lik köprüdür. Fan açıkken sorunsuz basılır.
Yatay deliklerin (rulman yuvası, horn yuvası) üstü hafif sarkarsa maket
bıçağıyla temizle.

---

## 3. Gerekli metal parçalar

| Parça | Adet | Nerede |
|---|---|---|
| 6008 rulman (40×68×15) | 1 | Taban |
| 608ZZ rulman (8×22×7) | 3 | Omuz, dirsek, bilek |
| M8×25 cıvata + M8 somun | 3 | Omuz, dirsek, bilek |
| 25T metal disk horn (Ø25) | 6 | Her servoya bir tane |
| M3×20 vida | 4 | Döner tabla → taban göbeği → J1 hornu |
| M3×16 vida | 12 | Üst kol, ön kol ve bilek göbeklerini hornlara bağlar |
| M3×8 vida | 8 | Bilek döndürme parçası ve uç flanşını hornlara bağlar |
| M3×10 havşa başlı vida | 4 | Taban üst plakasını gövdeye bağlar |
| M3 dişli insert (Ø4, 5–6 mm boy) | 8 | Taban gövdesine 4, uç flanşına 4 |
| M4 vida | 4 | Tabanı masaya bağlar |
| Servo vidaları | 24 | Servo kutusundan çıkar (servo başına 4) |

> **Horn delikleri:** Tasarımda horn vida delikleri 16 mm çaplı bir daire
> üzerinde. Hornundaki delikler farklıysa uyum testinde hemen görürsün.
> Bana ölçüyü söyle, bütün dosyaları ona göre yeniden üreteyim.

---

## 4. Montaj sırası

**Başlamadan önce:** Bütün servoları elektronik devreye bağla ve **orta
konuma (90°) getir.** Hornları ancak bundan sonra tak. Böylece kol, programın
"başlangıç" dediği duruşta toplanmış olur.

1. **Taban:** `01b`'nin üstteki 4 deliğine M3 insertleri havyayla göm.
   J1 servosunu `01a`'nın altından cebe sok, servo vidalarıyla bağla.
   6008 rulmanı `01a`'nın üstteki yuvasına bastırarak yerleştir.
   `01a`'yı `01b`'nin üstüne M3×10 havşa vidalarla bağla.
2. **Taban göbeği:** J1'e hornu tak. `02b`'yi rulmanın içine bastır ve
   hornun üstüne oturt.
3. **Döner tabla:** `02a`'yı göbeğin üstüne koy. Üstten 4× M3×20 vidayla
   tabla, göbek ve horn birlikte sıkılır.
4. **Omuz:** J2 servosunu tablanın sol duvarındaki cebe dışarıdan sok ve vidala.
   `03 üst kol`'un göbeğine 608 rulmanı bastır. Hornu üst kola 4× M3×16 ile bağla.
   Üst kolu çatalın arasına yerleştirip hornu servonun miline geçir.
   Karşı taraftan M8×25 cıvatayı sok: cıvata duvardaki somunla sıkılır,
   ucu rulmanın içine girer.
5. **Dirsek:** Aynı yöntemle J3 servosunu üst kola, `04 ön kol`'u da dirseğe takarsın.
6. **Bilek döndürme:** J4 servosunu ön kolun ucundaki cebe içeriden sok.
   `05`'i 4× M3×8 ile hornuna bağla.
7. **Bilek:** J5 servosu `05`'e, `06 bilek` de çatala (4. adım gibi).
8. **Uç:** J6 servosunu `06`'nın ucuna sok. `07 uç flanşı`nı hornuna bağla.

**Horn ile parça arasında boşluk kalırsa** (kol eksen boyunca oynuyorsa)
`08_ara_pul`'dan uygun kalınlıkta olanı araya koy.

---

## 5. Simülasyon

Simülasyondaki kol bu parçalardan üretilir, yani ekranda gördüğün kol
basacağın kolun aynısıdır. Eklemler ±90° ile sınırlı, tıpkı gerçek servolar gibi.
Bütün eklemler 0'dayken (servolar ortada) kol dimdik yukarı bakar.

## 6. Ölçüleri değiştirmek

Bütün parçalar tek bir dosyadan üretiliyor: `robot_kol.scad`. En üstteki
"AYARLAR" bölümünde servo ölçüleri, horn çapı, rulman ölçüleri ve kol uzunlukları
(`L1`, `L2`, `L3`) var. Değişiklik gerekirse ölçüyü bana söylemen yeterli,
dosyaları ve simülasyon modelini yeniden üretip güncellemeye eklerim
(`python 3d_parcalar/model_olustur.py`).

Kendin değiştirmek istersen ücretsiz [OpenSCAD](https://openscad.org) ile
dosyayı aç, `part = "ust_kol";` gibi istediğin parçayı seç, F6 (Render),
sonra F7 (STL olarak kaydet).
