# EtherCAT servo aşaması (GMT SD1EC + LinuxCNC)

Bu aşamada yalnız servo motorlar devreye alınır. 24V sensörler, hava, pens ve spindle sonraki aşamada.

## Yazılımda hazır olanlar
| Parça | Dosya | Görevi |
|---|---|---|
| İş dosyası çevirici | `dentalcnc/lcnc_render.py` | hyperDENT/Eding işini LinuxCNC programına çevirir; `--havada MM` ile sensörsüz havada kesim |
| Simülasyon | `dentalcnc/lcnc_config.py` | TMOT LinuxCNC Sim / TMOT EtherCAT Sim |
| EtherCAT yapılandırma | `dentalcnc/lcnc_ethercat.py` | `ethercat-conf.xml` (CSP, DC, PDO, elektronik dişli) + HAL + INI |
| Sürücü durum makinesi | `linuxcnc/tmot_cia402.comp` | CiA402 (6040/6041), alarm silme, darbe ↔ mm/derece |
| Kurulum | `linux/ethercat_kur.sh` | EtherCAT master + linuxcnc-ethercat + port ayarı + derleme + sürücü tarama |

## machine.json › ethercat
| Alan | Anlamı |
|---|---|
| `vendor_id`, `product_code` | Sürücü kimliği; "TMOT EtherCAT Kur" sürücüler bağlıyken otomatik doldurur |
| `pulses_per_rev` | 6092h-01: motor turu başına komut darbesi (en az 1049) |
| `order` | EtherCAT zincir sırası; listede olmayan eksen simülasyonda kalır (ör. yalnız `["X"]`) |
| `drives.<eksen>.scale` | Darbe / birim (mm ya da derece) = `pulses_per_rev` × motor turu / birim. Yön ters ise eksi |
| `drives.<eksen>.abs_offset` | Mutlak enkoder sıfırı (birim); devreye almada ölçülür |

Ölçek örneği: 5 mm hatveli vida, doğrudan kaplin, `pulses_per_rev` 10000 → 10000 / 5 = **2000 darbe/mm**.
Varsayılan değerler (Eding adım değerleri) yalnız başlangıç içindir; vida hatvesi ve redüktör oranına göre düzeltilmelidir.

## Devreye alma sırası (servo)
1. **STO (güvenli tork kesme)**: E-stop butonu → güvenlik rölesi → her sürücünün CN6 STO girişi. STO enerjisizken sürücü motoru döndürmez. Köprülemeyin.
2. Sürücüleri bağlayın (Ethernet zinciri: PC → X IN, X OUT → Y IN …), enerji verin.
3. Masaüstünde **TMOT EtherCAT Kur**: kurulum + sürücü tarama.
4. Motion Studio ile her sürücü: P00.08 = 0 (elektronik dişli EtherCAT'ten), mutlak enkoder P00.15 = 1, pil takılı.
5. **TMOT EtherCAT** → F1 → F2: yan panelde LED'ler yeşil (Operation Enabled).
6. Jog ile her ekseni 1 mm / 1° oynatın; yönü ve mesafeyi komparatörle ölçün; `scale` düzeltin.
7. Mutlak sıfır: eksen bilinen konumdayken `abs_offset` ayarlanır.
8. Havada kesim: `python -m dentalcnc.lcnc_render --havada 30 is.nc is.ngc` → LinuxCNC'de aç → çalıştır.
