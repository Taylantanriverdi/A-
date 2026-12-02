#!/usr/bin/env bash
# TMOT EtherCAT kurulumu (Debian 13 + LinuxCNC 2.9 + PREEMPT_RT).
#  1. EtherCAT master (IgH) + linuxcnc-ethercat paketleri (linuxcnc-ethercat.github.io deposu)
#  2. Kablolu Ethernet portunu EtherCAT'e ayirir (/etc/ethercat.conf, NetworkManager disi)
#  3. tmot_cia402 surucu bilesenini derler (halcompile)
#  4. ~/linuxcnc/configs/tmot_ecat yapilandirmasini uretir; suruculer bagliysa kimliklerini tarar
# Kullanim: masaustundeki "TMOT EtherCAT Kur" ya da:  bash ~/TMOT/linux/ethercat_kur.sh [arayuz]
set -euo pipefail

HEDEF="${TMOT_HEDEF:-$HOME/TMOT}"
ARAYUZ="${1:-}"

yaz() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
hata() { printf '\n\033[1;31mHATA: %s\033[0m\n' "$*"; exit 1; }

echo "==== TMOT EtherCAT kurulumu ===="
[ -x "$HEDEF/.venv/bin/python" ] || hata "TMOT kurulu degil ($HEDEF). Once TMOT kurulumunu calistirin."
command -v linuxcnc >/dev/null 2>&1 || hata "LinuxCNC kurulu degil."
case "$(uname -r)" in
  *rt*) ;;
  *) hata "Gercek zamanli (-rt) cekirdek calismiyor: $(uname -r). GRUB'da rt cekirdegi secip tekrar deneyin." ;;
esac

# ------------------------------------------------------------- 1. paketler
. /etc/os-release
case "$VERSION_CODENAME" in bullseye|bookworm|trixie) ;; *) hata "Desteklenmeyen Debian: $VERSION_CODENAME";; esac
if ! dpkg -s ethercat-master >/dev/null 2>&1 || ! dpkg -s linuxcnc-ethercat >/dev/null 2>&1; then
  yaz "EtherCAT paket deposu ekleniyor (sifreniz sorulabilir)"
  sudo apt-get install -y curl ca-certificates
  sudo curl -fsSL https://linuxcnc-ethercat.github.io/apt/linuxcnc-ethercat-apt.gpg \
    -o /usr/share/keyrings/linuxcnc-ethercat-apt.gpg
  echo "deb [signed-by=/usr/share/keyrings/linuxcnc-ethercat-apt.gpg] https://linuxcnc-ethercat.github.io/apt/ $VERSION_CODENAME main" \
    | sudo tee /etc/apt/sources.list.d/linuxcnc-ethercat.list >/dev/null
  sudo apt-get update
fi
yaz "EtherCAT master, linuxcnc-ethercat ve derleme araclari kuruluyor"
sudo apt-get install -y "linux-headers-$(uname -r)" ethercat-master linuxcnc-ethercat linuxcnc-uspace-dev

# cekirdek modulu calisan cekirdek icin derlendi mi? (modinfo/dkms normal kullanicinin PATH'inde yok:
# dosyaya dogrudan bakilir, dkms sudo ile calisir)
modul_var() { find "/lib/modules/$(uname -r)" -name 'ec_master.ko*' 2>/dev/null | grep -q .; }
if ! modul_var; then
  yaz "EtherCAT cekirdek modulu calisan cekirdek icin derleniyor (DKMS)"
  sudo apt-get install -y ethercat-dkms || true
  sudo dkms autoinstall || true
  modul_var || hata "ec_master modulu derlenemedi. Cekirdek basliklari: linux-headers-$(uname -r)"
fi
echo "EtherCAT modulu: $(find "/lib/modules/$(uname -r)" -name 'ec_master.ko*' | head -n1)"

# ------------------------------------------------------------- 2. Ethernet portu
if [ -z "$ARAYUZ" ]; then
  ADAYLAR=""
  for d in /sys/class/net/*; do
    n="$(basename "$d")"
    [ "$n" = "lo" ] && continue
    [ -d "$d/wireless" ] && continue          # Wi-Fi internete kalir
    [ -e "$d/device" ] || continue            # sanal arayuzler (docker, bridge) disi
    ADAYLAR="$ADAYLAR $n"
  done
  set -- $ADAYLAR
  [ $# -ge 1 ] || hata "Kablolu Ethernet portu bulunamadi."
  if [ $# -gt 1 ]; then
    echo "Birden fazla kablolu port var:$ADAYLAR"
    echo "EtherCAT icin kullanilacak portu yazin (ornek: bash $0 $1)"
    exit 1
  fi
  ARAYUZ="$1"
fi
MAC="$(cat "/sys/class/net/$ARAYUZ/address")"
yaz "EtherCAT portu: $ARAYUZ ($MAC). Bu port artik internet icin kullanilmaz."
sudo sed -i -E "s/^#?\s*MASTER0_DEVICE=.*/MASTER0_DEVICE=\"$MAC\"/" /etc/ethercat.conf
sudo sed -i -E 's/^#?\s*DEVICE_MODULES=.*/DEVICE_MODULES="generic"/' /etc/ethercat.conf
grep -q '^MASTER0_DEVICE=' /etc/ethercat.conf || echo "MASTER0_DEVICE=\"$MAC\"" | sudo tee -a /etc/ethercat.conf >/dev/null
grep -q '^DEVICE_MODULES=' /etc/ethercat.conf || echo 'DEVICE_MODULES="generic"' | sudo tee -a /etc/ethercat.conf >/dev/null
if command -v nmcli >/dev/null 2>&1; then
  sudo nmcli device set "$ARAYUZ" managed no 2>/dev/null || true
fi
sudo ip link set "$ARAYUZ" up

# /dev/EtherCAT0 erisimi (LinuxCNC kullanici olarak calisir)
echo 'KERNEL=="EtherCAT[0-9]*", MODE="0666"' | sudo tee /etc/udev/rules.d/99-ethercat.rules >/dev/null
sudo udevadm control --reload-rules || true

yaz "EtherCAT servisi baslatiliyor"
sudo systemctl enable ethercat >/dev/null 2>&1 || true
sudo systemctl restart ethercat
sleep 2
sudo udevadm trigger --subsystem-match=EtherCAT 2>/dev/null || true
ethercat master 2>/dev/null | sed -n 1,12p || echo "UYARI: 'ethercat master' cevap vermedi"

# ------------------------------------------------------------- 3. surucu bileseni
yaz "tmot_cia402 surucu bileseni derleniyor"
sudo halcompile --install "$HEDEF/linuxcnc/tmot_cia402.comp"

# ------------------------------------------------------------- 4. yapilandirma
cd "$HEDEF"
SAY="$(ethercat slaves 2>/dev/null | grep -c . || true)"
if [ "${SAY:-0}" -gt 0 ]; then
  yaz "$SAY EtherCAT cihazi bulundu, kimlikler taraniyor"
  ethercat slaves || true
  .venv/bin/python -m dentalcnc.lcnc_ethercat --tara
else
  yaz "EtherCAT aginda cihaz yok (suruculer bagli degil ya da enerjisiz). Yapilandirma kimliksiz uretiliyor."
  echo "Suruculer baglaninca bu betigi tekrar calistirin."
  .venv/bin/python -m dentalcnc.lcnc_ethercat
fi

UYG="$HOME/.local/share/applications"
MASA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$UYG" "$MASA"
cat > "$UYG/tmot-ethercat.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TMOT EtherCAT
Comment=TMOT makinesi, gercek EtherCAT servo suruculer
Exec=linuxcnc "$HOME/linuxcnc/configs/tmot_ecat/tmot_ecat.ini"
Icon=$HEDEF/dentalcnc/gui/icon.png
Terminal=false
Categories=Utility;
EOF
cp "$UYG/tmot-ethercat.desktop" "$MASA/"
chmod +x "$UYG/tmot-ethercat.desktop" "$MASA/tmot-ethercat.desktop"
command -v gio >/dev/null 2>&1 && gio set "$MASA/tmot-ethercat.desktop" metadata::trusted true 2>/dev/null || true

printf '\n\033[1;32m==== EtherCAT kurulumu tamamlandi ====\033[0m\n'
echo "Masaustunde: TMOT EtherCAT. Suruculer bagli degilse once onlari baglayip bu betigi tekrar calistirin."
