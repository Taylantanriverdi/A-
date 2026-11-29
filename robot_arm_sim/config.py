"""
Tüm ayarlar bu dosyada. Kod içinde sabit değer YOKTUR; bir şeyi değiştirmek
istiyorsan buraya bak.

Eksen/buton numaraları kumandaya ve işletim sistemine göre değişebilir.
Kendi kumandanın numaralarını öğrenmek için:

    python -m robot_arm_sim.joy_test   (veya KUMANDA_TEST.bat)

ÖNEMLİ: BASLAT.bat her açılışta bu dosyayı GitHub'daki sürümle günceller.
Kendi değişikliklerinin kaybolmaması için onları bu klasörde
"ayarlarim.py" adlı bir dosyaya yaz. Örnek ayarlarim.py içeriği:

    DEADZONE = 0.10
    JOINT_SPEED = 0.6
    HOME_BUTTON = 9

ayarlarim.py'deki her değer buradaki değerin yerine geçer ve asla ezilmez.
"""

import math
import os

# ---------------------------------------------------------------------------
# Robot modeli
# ---------------------------------------------------------------------------

# Varsayılan: 3D baskı ile üretilecek kendi kolumuz (3d_parcalar klasöründeki
# STL'lerden 3d_parcalar/model_olustur.py ile üretildi).
# Eski KUKA koluna dönmek için:  URDF_PATH = "kuka_iiwa/model.urdf"
URDF_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model", "robot_kol.urdf")

# Robotun tabanı yere sabitlensin mi?
URDF_FIXED_BASE = True

# Robotun dünyadaki başlangıç konumu (x, y, z). 6 mm: elektronik plakanın üstü.
URDF_BASE_POSITION = (0.0, 0.0, 0.006)

# Kolun yanındaki devre: ESP32, PCA9685, güç kaynağı ve kablolar (gerçek görünümlü).
ELECTRONICS_URDF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model", "elektronik.urdf")
SHOW_ELECTRONICS = True

# URDF'te limiti olmayan (sürekli dönen) eklemler için kullanılacak sınır (radyan).
CONTINUOUS_JOINT_LIMIT = math.pi

# ---------------------------------------------------------------------------
# Başlangıç (home) pozisyonu — radyan, eklem sırasıyla.
# Eklem sayısından kısaysa eksik eklemler 0 kabul edilir, uzunsa fazlası yok sayılır.
# ---------------------------------------------------------------------------
# 0 = servo ortada (90°). Bizim kolda hepsi 0 iken kol dimdik yukarı bakar;
# gerçek kolda da hornlar servolar ortadayken takılır.
HOME_POSITION = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

# ---------------------------------------------------------------------------
# Kumanda girdisi
# ---------------------------------------------------------------------------

# Çubuğun ortasındaki ölü bölge (0.15 = %15). Bunun altındaki titremeler yok sayılır.
DEADZONE = 0.15

# Çubuk sonuna kadar itildiğinde eklemin dönme hızı (radyan/saniye).
JOINT_SPEED = 1.0

# Eksen -> eklem eşlemesi.
#   anahtar : pygame eksen numarası
#   joint   : kontrol edilecek eklem numarası (0'dan başlar)
#   invert  : True ise yön ters çevrilir (ör. çubuğu yukarı itmek = pozitif)
#   scale   : hız çarpanı (1.0 = JOINT_SPEED)
#
# Varsayılan numaralar pygame 2 / SDL2'nin DualShock 4 düzenidir
# (Windows, macOS ve çoğu Linux): 0=Sol X, 1=Sol Y, 2=Sağ X, 3=Sağ Y, 4=L2, 5=R2
AXIS_TO_JOINT = {
    1: {"joint": 0, "invert": True, "scale": 1.0},   # Sol çubuk Y  -> eklem 0
    0: {"joint": 1, "invert": False, "scale": 1.0},  # Sol çubuk X  -> eklem 1
    3: {"joint": 2, "invert": True, "scale": 1.0},   # Sağ çubuk Y  -> eklem 2
    2: {"joint": 3, "invert": False, "scale": 1.0},  # Sağ çubuk X  -> eklem 3
}

# Buton çifti -> eklem eşlemesi (çubuklar yetmediği için kalan eklemler).
#   anahtar : eklem numarası
#   değer   : (eksi yöne çeviren buton, artı yöne çeviren buton)
#
# Varsayılan SDL2 DualShock 4 buton numaraları:
#   0=Çarpı 1=Daire 2=Kare 3=Üçgen 4=Share 5=PS 6=Options
#   7=L3 8=R3 9=L1 10=R1 11=Yukarı 12=Aşağı 13=Sol 14=Sağ
BUTTONS_TO_JOINT = {
    4: (9, 10),   # L1 / R1           -> eklem 4
    5: (13, 14),  # Sol / Sağ ok      -> eklem 5
}

# Tetik çifti -> eklem eşlemesi (L2/R2 gibi basınca -1'den +1'e giden eksenler).
#   anahtar : eklem numarası
#   değer   : (eksi yöne çeviren tetik ekseni, artı yöne çeviren tetik ekseni)
# Örnek: {4: (4, 5)}  -> L2 / R2 ile eklem 4
TRIGGERS_TO_JOINT = {}

# Kolu başlangıç pozisyonuna döndüren buton (SDL2'de DS4 "Options" = 6).
HOME_BUTTON = 6

# Kumanda bulunamazsa klavye ile kontrol (simülasyon penceresine tıklayıp kullan).
#   anahtar : eklem numarası,  değer : (eksi yön tuşu, artı yön tuşu)
KEYBOARD_TO_JOINT = {
    0: ("a", "q"),   # taban
    1: ("s", "w"),   # omuz
    2: ("d", "e"),   # dirsek
    3: ("f", "r"),   # bilek döndürme
    4: ("g", "t"),   # bilek eğme
    5: ("h", "y"),   # uç döndürme
}
KEYBOARD_HOME = " "  # boşluk tuşu: başlangıç pozisyonu
KEYBOARD_JOINT_NAMES = ["taban", "omuz", "dirsek", "bilek döndürme", "bilek eğme", "uç döndürme"]

# Tuş atama aracında (TUS_ATA.bat) gösterilecek isimler — SDL2 DualShock 4 düzeni.
AXIS_NAMES = {0: "Sol çubuk X", 1: "Sol çubuk Y", 2: "Sağ çubuk X",
              3: "Sağ çubuk Y", 4: "L2", 5: "R2"}
BUTTON_NAMES = {0: "Çarpı", 1: "Daire", 2: "Kare", 3: "Üçgen", 4: "Share",
                5: "PS", 6: "Options", 7: "L3", 8: "R3", 9: "L1", 10: "R1",
                11: "Yön Yukarı", 12: "Yön Aşağı", 13: "Yön Sol", 14: "Yön Sağ",
                15: "Touchpad"}

# Tuş atama aracında bir girdi beklerken kaç saniye sonra "atla" sayılacağı.
WIZARD_TIMEOUT = 10.0

# Programı kapatan buton (None = kapalı). Örn. PS tuşu için 5.
QUIT_BUTTON = None

# ---------------------------------------------------------------------------
# Yumuşak hareket
# ---------------------------------------------------------------------------

# Komut edilen açının hedefe yaklaşabileceği en yüksek hız (radyan/saniye).
# Home'a dönüş gibi ani hedef değişimlerinde kolun fırlamasını engeller.
MAX_SLEW_RATE = 1.5

# Her eklemdeki servo ve servoların durma torku (N·m, 6 V).
# Simülasyonda motorlar bu torktan fazlasını veremez; kol ağırsa gerçekteki gibi sarkar.
SERVOS = ["DS3218", "DS3235", "DS3218", "MG996R", "MG996R", "MG996R"]
SERVO_STALL_TORQUE = {"DS3218": 1.9, "DS3235": 3.1, "MG996R": 1.08}
JOINT_MAX_TORQUE = [SERVO_STALL_TORQUE[s] for s in SERVOS]

# PyBullet motor ayarları (POSITION_CONTROL).
MOTOR_FORCE = 300.0
MOTOR_POSITION_GAIN = 0.05
MOTOR_MAX_VELOCITY = 2.0

# ---------------------------------------------------------------------------
# Zamanlama
# ---------------------------------------------------------------------------

# Kontrol döngüsü frekansı (kumanda okuma + hedef güncelleme), Hz.
CONTROL_HZ = 60

# Her kontrol adımında kaç fizik adımı atılacağı. 60 Hz * 4 = 240 Hz fizik.
PHYSICS_STEPS_PER_CONTROL = 4

# Konsola eklem açılarının yazdırılma aralığı (saniye). 0 = kapalı.
STATUS_LOG_INTERVAL = 2.0

# Varsayılan kumanda sırası (birden fazla kumanda varsa --joystick-index ile değişir).
JOYSTICK_INDEX = 0

# ---------------------------------------------------------------------------
# Görünüm (sadece GUI modunda)
# ---------------------------------------------------------------------------
CAMERA_DISTANCE = 0.85
CAMERA_YAW = 25.0
CAMERA_PITCH = -32.0
CAMERA_TARGET = (0.10, -0.02, 0.12)
GRAVITY = -9.81


# ---------------------------------------------------------------------------
# Kişisel ayarlar (varsa) yukarıdaki varsayılanların üzerine yazılır.
# ---------------------------------------------------------------------------
try:
    from .ayarlarim import *  # noqa: F401,F403
except ImportError:
    pass
