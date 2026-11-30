"""grblHAL alarm ve hata kodlarinin Turkce aciklamalari (operator icin)."""
from __future__ import annotations

import re

ALARMS = {
    1: "Donanım limit anahtarı tetiklendi. Eksen stroğun sonuna çarptı; konum kayboldu → HOME yapın.",
    2: "Yazılım limiti: hedef, makinenin hareket alanı dışında. Programı/iş sıfırını kontrol edin.",
    3: "Hareket sırasında reset (STOP). Konum kaybolmuş olabilir → HOME yapın.",
    4: "Prob başlangıçta zaten temas halinde (sensör kirli, takım sensöre değiyor veya kablo arızası).",
    5: "Prob temas etmedi: milde takım yok, takım çok kısa veya sensör arızalı.",
    6: "Home iptal edildi (reset/STOP).",
    7: "Home sırasında kapı açıldı.",
    8: "Home: limit anahtarından geri çekilemedi. Proximity sensörünü / $27 ayarını kontrol edin.",
    9: "Home: limit anahtarı bulunamadı. Sensör, kablo veya $24/$25 hızlarını kontrol edin.",
    10: "Acil stop (E-STOP) devrede. Butonu açın, sonra Kilit aç / HOME.",
    11: "HOME gerekli: makine açıldıktan sonra önce HOME yapın.",
    12: "Limit anahtarı ayarı hatalı (ör. aynı anda birden fazla anahtar).",
    13: "Spindle hızı ulaşılamadı / spindle arızası.",
    14: "Home: eksen hizalama (squaring) başarısız.",
    15: "Motor sürücü alarmı (GMT ALM). Sürücüleri ve motor kablolarını kontrol edin.",
    16: "Güç kaybı.",
    17: "Motor sürücü uyarısı.",
    18: "Home sırasında beklenmeyen hata.",
}

ERRORS = {
    1: "G-code komut harfi eksik.",
    2: "Sayı biçimi hatalı.",
    3: "$ komutu anlaşılmadı.",
    4: "Negatif değer kabul edilmiyor.",
    5: "Homing bu makinede kapalı ($22).",
    7: "Ayarlar okunamadı (EEPROM/flash).",
    8: "Makine boşta değilken $ komutu gönderildi.",
    9: "Alarm veya kilit durumunda G-code çalışmaz → Kilit aç ($X) veya HOME.",
    10: "Yazılım limiti için önce homing açık olmalı.",
    11: "Satır çok uzun.",
    14: "Satır/değer sınırı aşıldı.",
    15: "Jog hedefi makine stroğu dışında.",
    16: "Jog komutu hatalı.",
    17: "Lazer modu için PWM gerekli.",
    20: "Desteklenmeyen G-code komutu.",
    21: "Aynı modal gruptan iki komut aynı satırda.",
    22: "İlerleme hızı (F) tanımlı değil.",
    23: "Tam sayı olması gereken değer ondalıklı.",
    24: "Aynı satırda eksen kullanan iki komut.",
    25: "Aynı kelime satırda iki kez geçiyor.",
    26: "Eksen kelimesi gerekli ama yok.",
    27: "Satır numarası geçersiz.",
    28: "Gerekli bir değer eksik.",
    29: "G59.x iş koordinatları desteklenmiyor.",
    30: "G53 yalnızca G0/G1 ile kullanılabilir.",
    31: "Bu komutta eksen kelimesi kullanılamaz.",
    32: "Yay (G2/G3) için eksen kelimesi yok.",
    33: "Hareket hedefi geçersiz.",
    34: "Yay yarıçapı hatalı.",
    35: "Yay için I/J/K eksik.",
    36: "Kullanılmayan kelime var.",
    37: "Takım boyu ofseti yalnızca Z ekseninde.",
    38: "Takım numarası izin verilenden büyük.",
    39: "Değer aralık dışında.",
    40: "Bu komut çalışırken izin verilmez.",
    41: "Parametre/değişken hatası.",
    60: "SD kart yok veya hata.",
    79: "Bu işlem için izin yok.",
    80: "Bekleme zaman aşımı (M66): hava basıncı gelmedi. Kompresörü açın.",
}

_ALARM_RE = re.compile(r"ALARM:(\d+)", re.I)
_ERROR_RE = re.compile(r"error:(\d+)", re.I)


def explain(text: str) -> str:
    """'ALARM:1' veya 'error:20' iceren metne aciklama ekler."""
    if not text:
        return text
    m = _ALARM_RE.search(text)
    if m:
        d = ALARMS.get(int(m.group(1)))
        return f"{text} — {d}" if d else text
    m = _ERROR_RE.search(text)
    if m:
        d = ERRORS.get(int(m.group(1)))
        return f"{text} — {d}" if d else text
    return text
