# Yazılım hata raporu: madde madde yanıt ve kabul testleri

Kaynak: "Yazılım Hata Raporu" (ChatGPT ilk teknik tarama). Her madde kodda doğrulandı.
**Durum:** ✔ yazılımda düzeltildi · ◐ yazılım tarafı hazır, makinede doğrulanmalı · ✖ iddia geçersiz (gerekçe yazılı).

## 1. Bulgular

| Öncelik | Bulgu | Durum | Ne yapıldı / gerekçe |
|---|---|---|---|
| Yüksek | Gerçek iş dosyalarında G-code çeviri hatası | ✔ **Doğru tespit** | `N544 (RETRACT TO SAFE HEIGHT)` (satır no + açıklama), `M100 (açıklama)` (komut sonrası açıklama), `#4100 = 0` (Eding değişken ataması) hata veriyordu. Düzeltildi. 39 gerçek dosya denendi: 34'ü hatasız; kalan 5'i doğru şekilde reddediliyor (ZY2_45_eding.nc'nin alt yüzü A180 ister, makinede A −6…+46°: **limit ihlali**; 4 PrimerMill oto-kalibrasyon programı G38.2 kullanır, bu özellik taşınmadı). |
| Yüksek | Satır numarası / yorum ayrıştırma | ✔ | Yukarıdaki ile aynı düzeltme; yalnız satır numarası olan satır işlem üretmez, açılmış ama kapanmamış parantez anlaşılır hata verir. |
| Yüksek | Kaldığı yerden devam: makro hareketleri modellenmiyor | ✔ **Doğru tespit** | Devam konumu artık simülatörle hesaplanır: GOSUB (AZXY_SAFE vb.), G53, G28/G30 hareketleri dahil. Son Z bir makrodan geldiyse eski Z'ye inilmez. Devam, kartın *işlediği* satırdan (tampon payı) başlar. |
| Yüksek | Devamda gerçek konum ≠ program konumu | ✔ | HOME yapılmadan iş/devam **başlatılamaz** (PrimerMill 2 gibi; önceden yalnız uyarıydı). Devamda takım boyu yeniden ölçülür (G92 yeniden kurulur), güvenli Z'den A/B → X/Y → Z+3 → yavaş G1 ile inilir. |
| Orta | İşin bitmesi ile kartın gerçek hareketi | ✔ **Doğru tespit** | "İş tamamlandı" kart son satırı aldığında değil, makine gerçekten durduğunda (Idle) bildirilir. |
| Kritik | Yazılım acil stopu fiziksel kesmenin yerine geçemez | ◐ | Doğru ilke; tasarımda zaten böyle: `firmware/PIN_HARITASI.md` → E-stop butonu (NC) → güvenlik rölesi: motor ENABLE hattını ve VFD'yi **donanımla** keser; karta yalnız izleme kontağı gider. Yazılım: donanım butonu basılınca ekranda **ACİL STOP (BUTON)**, buton açılana kadar RESET pasif (`$10=1535` alarm alt kodu). **Makinede test edilmeli (Kabul 1).** |
| Yüksek | `$21=0` donanım limitleri kapalı | ◐ | Bilerek: proximity sensörleri yalnız home tarafında; B ekseni sonsuz döner, home sensörü her turda tetiklenir → `$21=1` normal çalışmada sahte alarm üretir. Koruma: `$20=1` yazılım limitleri (HOME sonrası, strok `$130–$134`) + analizde limit kontrolü + HOME zorunlu. X/Y/Z için donanım limiti açılabilir mi **makinede denenmeli (Kabul 3)**. |
| Yüksek | Firmware kaynağı sabitlenmemiş | ✔ **Doğru tespit** | `build_firmware.ps1` varsayılan olarak doğrulanmış commit `a6077e2`'den derler (hazır .bin ile aynı); en son kaynak yalnız `-Latest` ile. |
| Yüksek | 5 eksen kinematiği kanıtlanmamış | ◐ | Parça simülasyonunda eksen düzeni (A→X/B→Y veya tersi) iki yüzlü işte üst/alt örtüşmesinden **otomatik** seçilir, raporda oran yazar; Ayarlar'dan sabitlenebilir. Makine hareketi G-code'u değiştirmez (hyperDENT çıktısı aynen gider). **Kabul 6.** |
| — | B ekseni adım değeri | ✔ **Yeni bulgu** | `277.7778` yazılmıştı; Eding `cnc.ini` değeri `277.737800`. Düzeltildi (eski machine.json açılışta otomatik düzeltilir ve bildirilir); karta göndermek için Ayarlar › grblHAL ayarlarını karta yükle. |
| Orta | A/B 3600 °/dk hız | ✖ | Eding `maxVelocityA/B = 60` (birim/s) = 3600 °/dk; ivme 800. Değerler eski çalışan makinenin ayarlarıyla birebir. |
| Orta | Şifresiz Telnet | ◐ | grblHAL telnet'te kimlik doğrulama yok. Öneri: makine–PC **doğrudan kablo** ya da ayrı switch (internete/ofis ağına bağlamayın). Kullanılmayan WebSocket (81) firmware'de kapatılabilir (yeniden derleme gerekir). |
| Orta | Kalibrasyon ölçüm kaydı yok | ◐ | Değerler Eding'den alındı; Kalibrasyon yazımları otomatik yedek + eski/yeni tablo ile. Ölçüm kaydı makinede alınmalı (Kabul 4). |
| Orta | Prob/sensör senaryoları | ◐ | Yazılım: temas yoksa iş durur ("prob temas etmedi"), boş mil kontrolünde temas = "milde takım var". Fiziksel test: Kabul 5. |

Ayrıca önceki uçtan uca simülasyonla bulunanlar (bağlantı kopması, alarmda HOME/RESET yarışı, duraklatma, devam satırı, RESET/DURDUR sonrası yeni işlemin kesilmesi) düzeltildi: `docs/PRIMERMILL_KARSILASTIRMA.md` sonu.

## 2. Makine başında kabul testleri (sırayla)

Her test için sonucu (✔/✖, not) yazın. ✖ olan madde düzeltilmeden üretime geçilmez.

1. **Donanım acil stop:** Spindle 10.000 dev/dk dönerken ve X ekseni hareket ederken E-stop butonuna basın. Beklenen: motorlar anında enerjisiz (ENA düşer), spindle durur (VFD), ekranda ACİL STOP (BUTON), RESET pasif. Butonu açın → RESET → HOME.
2. **Yazılım ACİL STOP / DURDUR / RESET:** iş sırasında her biri; DURDUR ve RESET sonrası ALARM olmamalı, konum korunmalı; ACİL STOP sonrası HOME gerekli.
3. **Limitler:** HOME sonrası her eksende strok dışına jog → yazılım limiti reddetmeli. (İsteğe bağlı) `$21=1` ile X/Y/Z home sensörüne elle yaklaşın → alarm; B dönerken sahte alarm olup olmadığını izleyin.
4. **Adım doğruluğu:** komparatörle X/Y/Z 50 mm, A 30°, B 360° ve 10×180° hareket; sapma kaydı. Ters yönde boşluk (backlash).
5. **Prob ve takım değişimi:** mil boşken "İş mili boş mu?" → temas yok; takımla → temas var. T1–T6 al/bırak, boy ölç, aşınma kontrolü (M100), hava kapalıyken takım değişimi → iş durmalı, pens açılmamalı.
6. **5 eksen hizası:** iki yüzlü deneme işi (ör. disk merkezinde üstten ve alttan Ø10 cep) → alt ve üst cebin aynı eksende olduğu kumpasla; DentalMill raporundaki "Alt/üst yüz örtüşme" oranı.
7. **Kesinti testleri:** iş sırasında USB/Ethernet kablosu çek → 4 sn içinde "BAĞLANTI KOPTU", iş durur; yeniden bağlan → HOME → KALDIĞI YERDEN → işin tamamlandığını ve devam noktasında iz/basamak olmadığını kontrol.
8. **Elektrik kesintisi:** iş sırasında makine gücünü kes → PC'de bağlantı koptu; güç gelince HOME → devam. PC kapanırsa yeniden açılışta yarım iş seçili gelmeli.
9. **Gerçek hyperDENT dosyaları:** zirkonya ve titanyum işlerinden en az 5'er dosya: analiz UYGUN, simülasyon, gerçek kesim, ölçü kontrolü.
10. **Kurulum:** temiz bir PC'de GUNCELLE.bat → yedekten geri yükle → bağlan → HOME → kısa iş.
