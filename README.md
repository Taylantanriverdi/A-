# PS4 Kumandayla Robot Kol Simülasyonu (Faz 1)

PS4 (DualShock 4) kumandasıyla, bilgisayar ekranındaki sanal bir robot kolu
gerçek zamanlı olarak oynatırsın. Simülasyondaki kol, `3d_parcalar` klasöründeki
STL'lerle basılacak 6 eklemli kolun birebir aynısıdır.

İleride aynı kumanda mantığı ESP32 + servo + PCA9685 ile gerçek bir kola
taşınacak. Bu yüzden "kumandayı okuyan kısım" ile "kolu hareket ettiren kısım"
birbirinden ayrı tutuldu.

---

## En kolay yol (Windows): tek tık

**İlk kurulum (bir kere):** Komut penceresine (cmd) şunu yapıştırıp Enter'a bas:
```bat
powershell -NoProfile -Command "iwr https://raw.githubusercontent.com/taylantanriverdi/a-/claude/ps4-robot-arm-sim-y550vr/ROBOTKOL_KUR.bat -OutFile $env:USERPROFILE\Desktop\ROBOTKOL_KUR.bat -UseBasicParsing" && "%USERPROFILE%\Desktop\ROBOTKOL_KUR.bat"
```
Masaüstünde **`robotkol`** klasörü oluşur, içine sadece robot kol dosyaları iner
ve simülasyon açılır. Masaüstündeki `ROBOTKOL_KUR.bat` ile kurulumu istediğin zaman
tekrarlayabilirsin.

**Sonrası (`robotkol` klasöründe):**
- **`BASLAT.bat`**: güncellemeleri indirir, eksikleri kurar, simülasyonu açar.
- **`GUNCELLE.bat`**: sadece günceller, simülasyonu açmaz.

**`TUS_ATA.bat`**: hangi çubuk/buton/tetiğin hangi eklemi döndüreceğini seçersin.
Her eklem için sırayla soru sorar; kumandada istediğin şeyi oynatman yeterli.
Seçimler `robot_arm_sim\ayarlarim.py` dosyasına kaydedilir.

**`KUMANDA_TEST.bat`**: kumandanın hangi tuşunun hangi numara olduğunu gösterir.


> Kendi ayarlarını `config.py` yerine `robot_arm_sim\ayarlarim.py` dosyasına yaz,
> yoksa güncelleme onları siler. Ayrıntı için `config.py` dosyasının başına bak.

## 1. Kurulum (elle)

Gerekenler: **Python 3.10 veya üstü.**

### Windows
PyBullet'in Windows için hazır paketi yok; kurulurken bilgisayarında derlenir.
Bunun için önce **bir kereliğine** Microsoft C++ derleyicisini kur
(yönetici olarak açılmış komut penceresinde):
```bat
winget install Microsoft.VisualStudio.2022.BuildTools --override "--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
```
(winget yoksa: [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
indir, "C++ ile masaüstü geliştirme" kutusunu işaretleyip kur.)

Kurulum bitince komut penceresini kapatıp yeniden aç, proje klasöründe:
```bat
pip install -r requirements.txt
```
PyBullet'in derlenmesi 5-15 dakika sürebilir, normaldir.
Alternatif: `conda install -c conda-forge pybullet`.

### Linux (Ubuntu/Debian)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Kumanda görünmüyorsa kullanıcını `input` grubuna ekle ve oturumu yeniden aç:
`sudo usermod -aG input $USER`

### macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Apple Silicon'da PyBullet derlenemezse: `conda install -c conda-forge pybullet`.

---

## 2. Kumandayı bağlama

**Kabloyla (en kolayı):** Kumandayı USB kabloyla bilgisayara tak. Bu kadar.

**Bluetooth ile:**
1. Kumandada **Share** ve **PS** tuşlarına aynı anda ~3 saniye basılı tut.
   Işık çubuğu hızlı hızlı yanıp sönmeye başlar (eşleştirme modu).
2. Bilgisayarın Bluetooth ayarlarını aç, "Wireless Controller" cihazını seç.
3. Işık sabit yanınca bağlantı tamam.

**DS4Windows hakkında (sadece Windows):**
- Bu program için DS4Windows **gerekmez**; pygame kumandayı doğrudan tanır.
- DS4Windows açıksa kumandayı "Xbox 360 kumandası" gibi gösterebilir. Bu
  durumda tuş ve eksen numaraları değişir, ayrıca aynı kumanda iki kez
  görünebilir. Ya DS4Windows'u kapat, ya da "Hide DS4 Controller" seçeneğini
  açıp aşağıdaki test aracıyla numaraları yeniden kontrol et.

---

## 3. Çalıştırma

```bash
python -m robot_arm_sim
```

Bir pencere açılır ve robot kol görünür. Konsolda kumandanın adı, eksen
sayısı ve eklem sayısı yazar. Kapatmak için konsolda **Ctrl+C**'ye bas ya da
pencereyi kapat.

Kumanda bağlı değilse simülasyon yine açılır ve kolu **klavyeyle** oynatırsın
(önce simülasyon penceresine bir kere tıkla):

| Tuş | Ne döner |
|---|---|
| Q / A | Taban |
| W / S | Omuz |
| E / D | Dirsek |
| R / F | Bilek döndürme |
| T / G | Bilek eğme |
| Y / H | Uç döndürme |
| Boşluk | Başlangıç duruşu |

### Ek seçenekler
| Komut | Ne yapar |
|---|---|
| `python -m robot_arm_sim --joystick-index 1` | Birden fazla kumanda varsa 2. kumandayı kullanır |
| `python -m robot_arm_sim --urdf yol/robotum.urdf` | Başka bir robot modeli yükler |
| `python -m robot_arm_sim --headless` | Pencere açmaz, sadece konsola yazar |
| `python -m robot_arm_sim --duration 10` | 10 saniye sonra kendiliğinden kapanır |
| `python -m robot_arm_sim --help` | Tüm seçenekleri gösterir |

---

## 4. Tuşlar (varsayılan)

| Kumanda | Robot kol |
|---|---|
| Sol çubuk yukarı/aşağı | Eklem 0 (taban dönüşü) |
| Sol çubuk sağa/sola | Eklem 1 (omuz) |
| Sağ çubuk yukarı/aşağı | Eklem 2 (dirsek) |
| Sağ çubuk sağa/sola | Eklem 3 (bilek döndürme) |
| L1 / R1 | Eklem 4 (bilek eğme) |
| Yön tuşu sol / sağ | Eklem 5 (uç döndürme) |
| **Options** | Kolu başlangıç pozisyonuna döndürür |

Çubuğu ne kadar çok iterseniz eklem o kadar hızlı döner; bıraktığında olduğu
yerde durur. Çubuğun ortasındaki küçük titremeler (%15) yok sayılır. Eklemler
robotun izin verdiği açıların dışına çıkmaz.

---

## 5. Tuşları kendi kumandana göre ayarlama

Eksen ve buton numaraları işletim sistemine göre farklı olabilir (özellikle
Linux'ta). Kontrol etmek için:

```bash
python -m robot_arm_sim.joy_test
```

Çubukları oynatıp butonlara bastıkça ekranda hangi numaranın değiştiğini
görürsün, örneğin `A1:-1.00` (eksen 1) veya `Basılı butonlar: 6`.

Sonra `robot_arm_sim/config.py` dosyasını aç ve şunları düzenle:
- `AXIS_TO_JOINT`: hangi çubuk ekseninin hangi eklemi oynatacağı (`invert: True` yönü ters çevirir)
- `BUTTONS_TO_JOINT`: hangi buton çiftinin hangi eklemi oynatacağı
- `HOME_BUTTON`: başlangıca dönme butonu
- `DEADZONE`, `JOINT_SPEED`, `MAX_SLEW_RATE`: ölü bölge, hız ve yumuşaklık
- `HOME_POSITION`: başlangıç duruşu
- `URDF_PATH`: robot modeli

> Not: Bazı Linux sürücülerinde yön tuşları buton değil "hat" olarak görünür
> (`joy_test` çıktısında `H0:(0, 1)` gibi). Bu durumda eklem 5 ve 6 için
> `BUTTONS_TO_JOINT`'te başka butonlar (Kare/Daire, Çarpı/Üçgen gibi) kullan.

---

## 6. Dosyalar

```
robot_arm_sim/
├── __main__.py    # Program buradan başlar (komut satırı seçenekleri)
├── config.py      # TÜM ayarlar burada
├── controller.py  # Kumandayı okur (pygame). Robottan habersiz.
├── mapping.py     # Çubuk hareketini eklem açısına çevirir (saf Python)
├── app.py         # Ana döngü: kumanda -> eşleme -> robot
├── sink.py        # RobotSink arayüzü: "eklemlere şu açıları uygula"
├── simulator.py   # PyBullet simülasyonu (RobotSink'i uygular). Kumandadan habersiz.
├── joy_test.py    # Kumanda test aracı
├── keyboard_input.py  # Kumanda yoksa klavye ile kontrol
├── tus_ata.py     # Tuş atama sihirbazı (TUS_ATA.bat)
├── tork.py        # Servo yük hesabı: python -m robot_arm_sim.tork
└── utils.py       # clamp, deadzone, slew, log yardımcıları
tests/             # Testler: python -m unittest discover tests
3d_parcalar/       # Gerçek kolun 3D baskı parçaları (STL) ve montaj kılavuzu
robot_arm_sim/model/  # Simülasyon modeli (3d_parcalar/model_olustur.py ile üretilir)
```

### Gerçek kola geçiş (sonraki fazlar için not)
Gerçek kol için `RobotSink`'i uygulayan yeni bir sınıf yazmak yeterli
(ör. `SerialSink`: `apply_joint_targets()` içinde açıları seri port üzerinden
ESP32'ye gönderir). `controller.py`, `mapping.py` ve `app.py` değişmeden kalır.

Bu fazda **olmayanlar:** tutucu, ters kinematik, pozisyon kaydetme/oynatma,
servo kalibrasyonu ve ESP32 haberleşmesi.
