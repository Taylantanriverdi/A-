"""
Tuş atama sihirbazı:  python -m robot_arm_sim.tus_ata   (veya TUS_ATA.bat)

Her eklem için sırayla "hangi çubuk / buton / tetik bu eklemi döndürsün?"
diye sorar. Kumandada istediğin şeyi oynatırsın, program algılar.
Sonuç robot_arm_sim/ayarlarim.py dosyasına yazılır (güncelleme bu dosyayı ezmez).
"""

import os
import sys
import time

from . import config

POLL_INTERVAL = 0.02      # kumanda okuma aralığı (saniye)
AXIS_THRESHOLD = 0.7      # çubuk bu kadar itilince "seçildi" sayılır
TRIGGER_THRESHOLD = 0.6   # tetik boştaki değerinden bu kadar uzaklaşınca seçilir
RELEASE_THRESHOLD = 0.3   # her şey bu kadar dinlenme noktasına dönünce "bırakıldı"
TRIGGER_REST_LIMIT = 0.5  # boştayken |değer| bundan büyükse eksen bir tetiktir

BEGIN_MARK = "# >>> TUS_ATA (bu blok TUS_ATA.bat tarafından yazılır)"
END_MARK = "# <<< TUS_ATA"

SETTINGS_PATH = os.path.join(os.path.dirname(__file__), "ayarlarim.py")


# ---------------------------------------------------------------------------
# Algılama (saf fonksiyonlar)
# ---------------------------------------------------------------------------

def is_trigger(rest_value: float) -> bool:
    return abs(rest_value) > TRIGGER_REST_LIMIT


def detect_input(state, rest, used, kinds=("axis", "button", "trigger")):
    """
    Kumanda durumunda yeni bir girdi var mı bakar.
    Dönüş: ("axis", index, sign) | ("button", index) | ("trigger", index) | None
    """
    if "button" in kinds:
        for i, pressed in enumerate(state.buttons):
            if pressed and ("button", i) not in used:
                return ("button", i)
    for i, value in enumerate(state.axes):
        r = rest[i] if i < len(rest) else 0.0
        if is_trigger(r):
            if "trigger" in kinds and ("trigger", i) not in used and abs(value - r) > TRIGGER_THRESHOLD:
                return ("trigger", i)
        elif "axis" in kinds and ("axis", i) not in used and abs(value) > AXIS_THRESHOLD:
            return ("axis", i, 1 if value > 0 else -1)
    return None


def all_released(state, rest) -> bool:
    if any(state.buttons):
        return False
    for i, value in enumerate(state.axes):
        r = rest[i] if i < len(rest) else 0.0
        if abs(value - r) > RELEASE_THRESHOLD:
            return False
    return True


# ---------------------------------------------------------------------------
# Kumanda ile etkileşim
# ---------------------------------------------------------------------------

def wait_for(controller, rest, used, kinds, timeout):
    """Bir girdi gelene kadar bekler; süre dolarsa None döner."""
    end = time.monotonic() + timeout
    last_shown = None
    while time.monotonic() < end:
        found = detect_input(controller.read(), rest, used, kinds)
        if found:
            return found
        remaining = int(end - time.monotonic()) + 1
        if remaining != last_shown:
            sys.stdout.write(f"\r   (atlamak için bekle: {remaining:2d} sn) ")
            sys.stdout.flush()
            last_shown = remaining
        time.sleep(POLL_INTERVAL)
    sys.stdout.write("\r" + " " * 40 + "\r")
    return None


def wait_release(controller, rest):
    while not all_released(controller.read(), rest):
        time.sleep(POLL_INTERVAL)
    time.sleep(0.2)


def name_of(found) -> str:
    kind, index = found[0], found[1]
    if kind == "button":
        return f"{config.BUTTON_NAMES.get(index, 'Buton')} (buton {index})"
    label = config.AXIS_NAMES.get(index, "Eksen")
    return f"{label} (eksen {index})"


# ---------------------------------------------------------------------------
# Ayar dosyası
# ---------------------------------------------------------------------------

def render_block(axis_map, button_map, trigger_map, home_button) -> str:
    lines = [BEGIN_MARK, "AXIS_TO_JOINT = {"]
    for axis, spec in sorted(axis_map.items()):
        lines.append(f"    {axis}: {spec!r},  # {config.AXIS_NAMES.get(axis, '')}")
    lines += ["}", "BUTTONS_TO_JOINT = {"]
    for joint, pair in sorted(button_map.items()):
        names = " / ".join(config.BUTTON_NAMES.get(b, str(b)) if b is not None else "-" for b in pair)
        lines.append(f"    {joint}: {pair!r},  # {names}")
    lines += ["}", "TRIGGERS_TO_JOINT = {"]
    for joint, pair in sorted(trigger_map.items()):
        names = " / ".join(config.AXIS_NAMES.get(a, str(a)) if a is not None else "-" for a in pair)
        lines.append(f"    {joint}: {pair!r},  # {names}")
    lines += ["}", f"HOME_BUTTON = {home_button!r}", END_MARK]
    return "\n".join(lines) + "\n"


def save_settings(block: str, path: str | None = None) -> None:
    """ayarlarim.py içindeki eski TUS_ATA bloğunu yenisiyle değiştirir, diğer satırlara dokunmaz."""
    path = path or SETTINGS_PATH
    existing = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            existing = f.read()
    if BEGIN_MARK in existing and END_MARK in existing:
        before = existing[: existing.index(BEGIN_MARK)]
        after = existing[existing.index(END_MARK) + len(END_MARK):].lstrip("\n")
        content = before + block + after
    else:
        header = "" if existing else "# Kişisel ayarlar. config.py'deki değerlerin yerine geçer.\n\n"
        content = header + existing + ("\n" if existing and not existing.endswith("\n") else "") + block
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


# ---------------------------------------------------------------------------
# Sihirbaz
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    from .controller import GamepadController, NoGamepadError

    try:
        controller = GamepadController(config.JOYSTICK_INDEX)
    except NoGamepadError as exc:
        print(f"HATA: {exc}")
        return 1

    timeout = config.WIZARD_TIMEOUT
    num_joints = len(config.HOME_POSITION)

    print("=" * 60)
    print(" TUŞ ATAMA")
    print("=" * 60)
    print(f"Kumanda: {controller.name}\n")
    print("Kumandaya DOKUNMA, dinlenme konumu ölçülüyor...")
    time.sleep(1.0)
    rest = controller.read().axes
    print("Tamam.\n")
    print("Her eklem için bir çubuğu istediğin yöne it, ya da bir butona/tetiğe bas.")
    print(f"Bir eklemi kullanmayacaksan {int(timeout)} saniye hiçbir şeye dokunma.\n")

    used = set()
    axis_map, button_map, trigger_map = {}, {}, {}
    summary = []

    try:
        for joint in range(num_joints):
            print(f"--- Eklem {joint} ---  Bu eklemi ne döndürsün?")
            found = wait_for(controller, rest, used, ("axis", "button", "trigger"), timeout)
            if found is None:
                print("   Atlandı (bu eklem kumandayla dönmeyecek).\n")
                summary.append((joint, "-"))
                continue

            print(f"\r   Seçildi: {name_of(found)}" + " " * 10)
            wait_release(controller, rest)

            if found[0] == "axis":
                _, axis, sign = found
                used.add(("axis", axis))
                axis_map[axis] = {"joint": joint, "invert": sign < 0, "scale": 1.0}
                summary.append((joint, name_of(found)))
            else:
                kind, first = found
                used.add((kind, first))
                print("   Şimdi TERS yön için ikinci bir " + ("butona" if kind == "button" else "tetiğe") + " bas.")
                second = wait_for(controller, rest, used, (kind,), timeout)
                if second is not None:
                    used.add((kind, second[1]))
                    print(f"\r   Ters yön: {name_of(second)}" + " " * 10)
                    wait_release(controller, rest)
                else:
                    print("   Ters yön atlandı (eklem tek yöne döner).")
                pair = (second[1] if second else None, first)  # (eksi, artı)
                (button_map if kind == "button" else trigger_map)[joint] = pair
                label = name_of(found) + (f" / {name_of(second)}" if second else "")
                summary.append((joint, label))
            print()

        print("--- Başlangıç pozisyonu ---  Kolu başlangıca döndürecek butona bas.")
        found = wait_for(controller, rest, used, ("button",), timeout)
        home = found[1] if found else config.HOME_BUTTON
        print(f"\r   Seçildi: {config.BUTTON_NAMES.get(home, home)} (buton {home})" + " " * 10)
    except KeyboardInterrupt:
        print("\nİptal edildi, hiçbir şey kaydedilmedi.")
        controller.close()
        return 1

    controller.close()
    save_settings(render_block(axis_map, button_map, trigger_map, home))

    print("\n" + "=" * 60)
    print(" ÖZET")
    print("=" * 60)
    for joint, label in summary:
        print(f"  Eklem {joint}: {label}")
    print(f"  Başlangıca dön: {config.BUTTON_NAMES.get(home, home)}")
    print(f"\nKaydedildi: {SETTINGS_PATH}")
    print("Şimdi BASLAT.bat ile simülasyonu aç. Bir eklem ters dönerse TUS_ATA.bat'ı")
    print("tekrar çalıştırıp çubuğu bu sefer diğer yöne it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
