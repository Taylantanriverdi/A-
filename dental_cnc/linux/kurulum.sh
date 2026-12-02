#!/usr/bin/env bash
# TMOT Linux kurulum / guncelleme betigi (Debian 13 / LinuxCNC ISO).
# Tek komutla calistirilir:
#   wget -qO- https://raw.githubusercontent.com/taylantanriverdi/a-/claude/serene-cerf-3uksza/dental_cnc/linux/kurulum.sh | bash
# Tekrar calistirmak = guncelleme. machine.json (makine ayarlari) korunur.
set -euo pipefail

DAL="claude/serene-cerf-3uksza"
ZIPURL="https://codeload.github.com/taylantanriverdi/a-/zip/refs/heads/${DAL}"
BETIK="https://raw.githubusercontent.com/taylantanriverdi/a-/${DAL}/dental_cnc/linux/kurulum.sh"
HEDEF="${TMOT_HEDEF:-$HOME/TMOT}"

yaz() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
hata() { printf '\n\033[1;31mHATA: %s\033[0m\n' "$*"; exit 1; }

echo "==== TMOT Linux kurulumu ===="
echo "Hedef klasor: $HEDEF"

# ------------------------------------------------------------- 1. sistem paketleri
PAKETLER="python3-venv python3-pip libxcb-cursor0 unzip wget"
EKSIK=""
for p in $PAKETLER; do
  dpkg -s "$p" >/dev/null 2>&1 || EKSIK="$EKSIK $p"
done
if [ -n "$EKSIK" ] && [ -z "${TMOT_PAKET_ATLA:-}" ]; then
  yaz "Sistem paketleri kuruluyor:$EKSIK (sifreniz sorulabilir)"
  sudo apt-get update -qq || true
  sudo apt-get install -y $EKSIK || hata "paketler kurulamadi"
fi

# seri port izni (Nucleo USB). Gecerli olmasi icin bir kez oturumu kapatip acin.
if [ -z "${TMOT_PAKET_ATLA:-}" ] && ! id -nG "$USER" | grep -qw dialout; then
  yaz "Seri port izni veriliyor (dialout)"
  sudo usermod -aG dialout "$USER" || true
  DIALOUT_YENI=1
fi

# ------------------------------------------------------------- 2. indir
yaz "En son surum indiriliyor"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
wget -q -O "$TMP/src.zip" "$ZIPURL" || hata "indirme basarisiz (internet baglantisini kontrol edin)"
unzip -q "$TMP/src.zip" -d "$TMP/src"
SRC="$(ls -d "$TMP"/src/*/dental_cnc 2>/dev/null | head -n1)"
[ -n "$SRC" ] || hata "indirilen dosyada dental_cnc klasoru yok"

# ------------------------------------------------------------- 3. kopyala (machine.json korunur)
yaz "Dosyalar kuruluyor"
mkdir -p "$HEDEF"
if [ -f "$HEDEF/machine.json" ]; then
  cp "$HEDEF/machine.json" "$TMP/machine.json.bak"
fi
# eski kodu temizle (.venv ve kullanici dosyalari kalir)
rm -rf "$HEDEF/dentalcnc" "$HEDEF/tests" "$HEDEF/docs" "$HEDEF/firmware" "$HEDEF/linux" "$HEDEF/linuxcnc"
cp -a "$SRC"/. "$HEDEF"/
if [ -f "$TMP/machine.json.bak" ]; then
  cp "$TMP/machine.json.bak" "$HEDEF/machine.json"
  echo "machine.json korundu."
fi
chmod +x "$HEDEF/linux/"*.sh 2>/dev/null || true

# ------------------------------------------------------------- 4. python ortami
cd "$HEDEF"
# LinuxCNC kuruluysa onun python modulu (import linuxcnc) TMOT'tan da gorunmeli
LCNC_PY=""
if /usr/bin/python3 -c "import linuxcnc" >/dev/null 2>&1; then LCNC_PY=1; fi
if [ -x .venv/bin/python ] && [ -n "$LCNC_PY" ] && ! .venv/bin/python -c "import linuxcnc" >/dev/null 2>&1; then
  yaz "Python ortami LinuxCNC'yi gorecek sekilde yeniden olusturuluyor"
  rm -rf .venv
fi
if [ ! -x .venv/bin/python ]; then
  yaz "Python ortami olusturuluyor"
  if [ -n "$LCNC_PY" ]; then
    python3 -m venv --system-site-packages .venv
  else
    python3 -m venv .venv
  fi
fi
yaz "Kutuphaneler kuruluyor (ilk seferde birkac dakika surer)"
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements.txt -q || hata "kutuphaneler kurulamadi"

# ------------------------------------------------------------- 5. kisayollar
yaz "Masaustu kisayollari olusturuluyor"
UYG="$HOME/.local/share/applications"
MASA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$UYG" "$MASA"

cat > "$UYG/tmot.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TMOT
Comment=TMOT 5 Eksen Dental Freze
Exec=bash -c 'cd "$HEDEF" && exec .venv/bin/python -m dentalcnc.gui'
Icon=$HEDEF/dentalcnc/gui/icon.png
Terminal=false
Categories=Utility;
EOF

cat > "$UYG/tmot-guncelle.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TMOT Guncelle
Comment=TMOT'u en son surume gunceller
Exec=bash -c 'wget -qO- "$BETIK" | bash; echo; read -p "Kapatmak icin Enter..." x'
Icon=system-software-update
Terminal=true
Categories=Utility;
EOF

KISAYOLLAR="tmot.desktop tmot-guncelle.desktop"

# ------------------------------------------------------------- 5b. LinuxCNC simulasyonu
if command -v linuxcnc >/dev/null 2>&1; then
  yaz "LinuxCNC simulasyon yapilandirmasi hazirlaniyor"
  LCFG="$HOME/linuxcnc/configs/tmot_sim"
  .venv/bin/python -m dentalcnc.lcnc_config "$LCFG" || echo "UYARI: LinuxCNC yapilandirmasi olusturulamadi"
  cat > "$UYG/tmot-linuxcnc-sim.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TMOT LinuxCNC Sim
Comment=TMOT makinesinin LinuxCNC simulasyonu
Exec=linuxcnc "$LCFG/tmot_sim.ini"
Icon=$HEDEF/dentalcnc/gui/icon.png
Terminal=false
Categories=Utility;
EOF
  KISAYOLLAR="$KISAYOLLAR tmot-linuxcnc-sim.desktop"
  # EtherCAT servo surucu simulasyonu (yan panelde tork / takip hatasi)
  ECFG="$HOME/linuxcnc/configs/tmot_ecat_sim"
  .venv/bin/python -m dentalcnc.lcnc_config --ecat "$ECFG" || echo "UYARI: EtherCAT simulasyon yapilandirmasi olusturulamadi"
  cat > "$UYG/tmot-ethercat-sim.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TMOT EtherCAT Sim
Comment=TMOT makinesi, EtherCAT servo surucu simulasyonu
Exec=linuxcnc "$ECFG/tmot_ecat_sim.ini"
Icon=$HEDEF/dentalcnc/gui/icon.png
Terminal=false
Categories=Utility;
EOF
  KISAYOLLAR="$KISAYOLLAR tmot-ethercat-sim.desktop"
  # gercek EtherCAT kurulumu (bir kez; suruculer baglaninca tekrar)
  cat > "$UYG/tmot-ethercat-kur.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TMOT EtherCAT Kur
Comment=EtherCAT master ve servo surucu yapilandirmasini kurar
Exec=bash -c 'bash "$HEDEF/linux/ethercat_kur.sh"; echo; read -p "Kapatmak icin Enter..." x'
Icon=system-software-install
Terminal=true
Categories=Utility;
EOF
  KISAYOLLAR="$KISAYOLLAR tmot-ethercat-kur.desktop"
  # gercek EtherCAT yapilandirmasi kuruluysa guncelle (machine.json degismis olabilir)
  if [ -d "$HOME/linuxcnc/configs/tmot_ecat" ]; then
    .venv/bin/python -m dentalcnc.lcnc_ethercat >/dev/null || true
  fi
fi

for f in $KISAYOLLAR; do
  cp "$UYG/$f" "$MASA/$f"
  chmod +x "$MASA/$f" "$UYG/$f"
  # Xfce: kisayolu "guvenilir" isaretle (ilk tiklamada uyari cikmasin)
  if command -v gio >/dev/null 2>&1; then
    gio set "$MASA/$f" metadata::trusted true 2>/dev/null || true
    gio set -t string "$MASA/$f" metadata::xfce-exe-checksum \
      "$(sha256sum "$MASA/$f" | cut -d' ' -f1)" 2>/dev/null || true
  fi
done

# ------------------------------------------------------------- bitti
printf '\n\033[1;32m==== TMOT kurulumu tamamlandi ====\033[0m\n'
echo "Masaustunde: TMOT (programi acar) ve TMOT Guncelle (gunceller)."
if [ -n "${DIALOUT_YENI:-}" ]; then
  echo "Not: Nucleo'ya USB ile baglanmak icin bir kez oturumu kapatip acin (ya da yeniden baslatin)."
fi
if [ -z "${TMOT_ACMA:-}" ] && [ -n "${DISPLAY:-}" ]; then
  echo "TMOT aciliyor..."
  (cd "$HEDEF" && nohup .venv/bin/python -m dentalcnc.gui >/dev/null 2>&1 &)
fi
