# 🦊 Toprak Bilim Kaşifi — V1.2.0

2. sınıf öğrencisi Toprak için BİLSEM hazırlığı ve yetenek gelişimi amaçlı, oyunlaştırılmış Türkçe eğitim yazılımı.
Zekâ, müzik ve hafıza dünyalarında günlük 15 soruluk maceralar; ebeveyn için gelişim takibi.

> ⚠️ Bu uygulama **resmî BİLSEM sınavı değildir.** Tüm sorular özgündür; gerçek sınav sorularını taklit etmez ve sınav başarısı garantisi vermez. Eğitim ve gözlem amaçlıdır.

## 0. Telefonda tek dosya (kurulumsuz)

`dist/ToprakBilimKasifi_tek_dosya.html` sunucu, Python ve zip gerektirmez; dosyaya dokununca tarayıcıda açılır. Veriler yalnızca o cihazdaki o tarayıcıda (localStorage) saklanır; ebeveyn panelindeki yedek/geri yükle ile taşınır. Sürekli kullanım için bir web adresinde barındırıp (ör. GitHub Pages) “Ana Ekrana Ekle” yapmak, dosyayı her seferinde Dosyalar uygulamasından açmaktan daha sağlamdır. Yeniden üretmek için: `python tools/build_standalone.py`.

## 1. Kurulum (Windows)

1. **Python 3.10 veya üstünü** kurun: <https://www.python.org/downloads/> — kurulumda **“Add python.exe to PATH”** kutusunu işaretleyin.
2. ZIP dosyasını bir klasöre çıkarın (ör. `C:\ToprakBilimKasifi`).
3. **`BASLAT_WINDOWS.bat`** dosyasına çift tıklayın.
   - İlk çalıştırmada gerekli paket (Flask) otomatik kurulur (**yalnızca bu seferlik internet gerekir**).
   - Tarayıcı otomatik açılır: `http://localhost:8765`
   - Siyah pencereyi **kapatmayın**; uygulamayı kapatmak için pencereyi kapatın. Veriler her cevapta diske yazıldığı için kapanışta kayıp olmaz.
4. Windows Güvenlik Duvarı sorarsa **“Özel ağlar”**a izin verin (iPad’in bağlanabilmesi için).

Sonraki kullanımlarda internet gerekmez; yalnızca `BASLAT_WINDOWS.bat` yeterlidir. (İsterseniz masaüstüne kısayol oluşturun.)

macOS/Linux: `./baslat_mac_linux.sh`

## 2. iPad erişimi

1. Bilgisayar ve iPad **aynı Wi-Fi** ağında olsun. Bilgisayarda uygulama (siyah pencere) açık olsun.
2. Siyah pencerede **“iPad / telefon : http://192.168.x.x:8765”** satırını bulun (veya Ebeveyn paneli → Ayarlar → *iPad / telefon erişimi*).
3. iPad’de **Safari**’yi açıp o adresi yazın.
4. **Paylaş ⬆️ → “Ana Ekrana Ekle”** ile simge oluşturun; uygulama tam ekran açılır.
5. Ses için iPad’in sessiz tuşunun/ses seviyesinin açık olduğundan emin olun. Safari ilk dokunuştan sonra sesi açar.

Sorun giderme: adres açılmıyorsa → aynı Wi-Fi mi? Güvenlik duvarı “Özel ağlar”a izin veriyor mu? VPN kapalı mı? Misafir (guest) Wi-Fi ağları cihazları birbirinden ayırabilir; ana ağı kullanın.
Veriler **bilgisayardaki** veritabanında tutulur; iPad’den yapılan testler de oraya kaydolur (bilgisayar kapalıyken iPad kullanılamaz).

## 3. Kullanım

**Çocuk ekranı** (uygulama açılınca doğrudan gelir): *Günlük Macera* (15 soru: 5 mantık/örüntü, 5 görsel-mantıksal, 5 müzik ve hafıza) veya bir gezegene dokunarak 5 soruluk mini görev. Yanlış cevapta ikinci deneme hakkı vardır; sonuçta cezalandırma değil açıklama gösterilir. Hedef: günde ~30 dakika (bir günlük macera ≈ 8–12 dk).

**Ebeveyn paneli** (ana ekranın altında 👪): İlk açılışta parola belirlersiniz. İçerik: özet ve kategori analizi, güçlü/gelişime açık alanlar, süre ve ikinci deneme takibi, günlük/haftalık kullanım, test ve soru geçmişi, gelişim grafiği, bekleyen değerlendirmeler, ayarlar.

**Müzik ve ebeveyn destekli cevap:** Mikrofon kullanılmaz. Ritim ekrandaki davula dokunarak, nota ve melodi ekran klavyesiyle verilir; bunlar otomatik değerlendirilir. Şarkı söyleme, piyanoda çalma, yaratıcılık gibi görevlerde (veya müzik sorularında “👪 Ebeveyn cevabı gir” bağlantısıyla) ebeveyn parolasını girip Toprak’ın sözlü cevabını yazar ve doğru/yanlış/“sonra değerlendireceğim” seçer. Bekleyen görevler panelde **Değerlendirme** sekmesinde ayrıca raporlanır ve başarı yüzdesine ancak değerlendirilince dahil edilir.

## 4. Yedekleme

- **Elle:** Ebeveyn paneli → Ayarlar → *Yedek indir* (JSON). *Yedekten geri yükle* ile başka bilgisayara taşıyabilirsiniz.
- **Otomatik:** Her test sonunda `data/backups/otomatik_GG.json` yazılır (son 14 gün tutulur).
- Veritabanı dosyası: `data/toprak.db` (SQLite). Kapatmadan kopyalamak yerine yedek indirmeyi tercih edin.

## 5. Proje yapısı

```
app.py              Flask sunucusu ve API
engine.py           Soru seçimi, değerlendirme, rozetler, raporlar
db.py               SQLite şeması ve soru yükleme
questions_seed.py   Soru havuzu (200 elle yazılmış + 1.160 üretilmiş = 1.360 soru)
gen_*.py            Parametrik soru üreteçleri (deterministik, zorluk 2–5)
static/             Arayüz (index.html, app.js, style.css, PWA dosyaları)
data/toprak.db      Hazır SQLite veritabanı (sorular yüklü, geçmiş boş)
tests/              Otomatik testler (unittest) + tarayıcı testi (Playwright)
docs/               Test senaryoları
tools/build_zip.py  ZIP paketi üretir
```

Geliştirici komutları: `python -m unittest discover -s tests -v` · `python tools/build_zip.py`
Port değiştirmek için: `TOPRAK_PORT=9000` ortam değişkeni.

## 6. Soru modeli

Her soru: ID, kategori, alt beceri, sınıf seviyesi, zorluk (1–5), soru metni, görsel/ses bilgisi (`media`), seçenekler, doğru cevap, açıklamalı çözüm, soru türü, kullanım ve çözülme geçmişi (gösterim, doğru/yanlış sayısı, son gösterim, sonraki tekrar). Yeni soruları `questions_seed.py` dosyasının sonuna ekleyip uygulamayı yeniden başlatmak yeterlidir; geçmiş korunur.

Mevcut havuz: Mantık-Örüntü 300 · Görsel Algı 255 · Problem Çözme 255 · Müzik-Ritim 198 · Hafıza-Dikkat 201 · İşitsel Hafıza 151 = **1.360** soru, zorluk 1–5.

**Kademeli zorluk:** Her kategorinin 1–5 arası bir seviyesi vardır (1,5’ten başlar). Doğru cevapta yavaş yükselir, yanlışta düşer; üst üste yanlışta ekstra düşer. Her test kolay bir ısınmayla başlar, ortada seviyede ilerler, sonda hafif zorlar. Seçenek sırası her gösterimde karışır; her açılışta farklı sorular gelir (simülasyonda 60 günde 800+ farklı soru, ardışık testlerde neredeyse hiç ortak soru yok). Seviyeler ebeveyn panelinde ve yedekte yer alır. Simülasyon: `python tools/simulate.py 60 2.6`.

## 7. Bilinen sınırlar (V1)

- Ses dosyası yerine tarayıcıda üretilen sentetik piyano/davul sesi kullanılır; gerçek piyano kaydı V2’de.
- Soru görselleri emoji/metin tabanlıdır; görsel soru editörü V2’de.
- iPad’de çevrimdışı kabuk (service worker) yalnızca güvenli bağlantıda (HTTPS/localhost) çalışır; yerel ağda `http://` ile açılan iPad bilgisayardaki sunucuya ihtiyaç duyar. Bu beklenen çalışma biçimidir.
- Akıllı zorluk ayarı basittir (kategori başına 1–5 seviye). Haftalık rapor, yapay zekâ önerileri V2/V3 kapsamındadır.
