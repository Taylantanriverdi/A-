#!/usr/bin/env python3
"""
Elegoo Centauri Carbon (CC1) - Wi-Fi kontrol aracı (SDCP v3 / WebSocket)

Ek kütüphane gerekmez (yalnızca Python 3.8+ standart kütüphanesi).

Kullanım örnekleri:
  python centauri_kontrol.py kesfet                      # ağdaki yazıcıyı bul (UDP 3000)
  python centauri_kontrol.py --ip 192.168.1.50 durum
  python centauri_kontrol.py --ip 192.168.1.50 home XYZ   # DENEYSEL (Cmd 402)
  python centauri_kontrol.py --ip 192.168.1.50 hareket X 10   # DENEYSEL (Cmd 401)
  python centauri_kontrol.py --ip 192.168.1.50 sicaklik --nozul 200 --tabla 60
  python centauri_kontrol.py --ip 192.168.1.50 fan --model 50
  python centauri_kontrol.py --ip 192.168.1.50 isik ac
  python centauri_kontrol.py --ip 192.168.1.50 duraklat | devam | durdur
  python centauri_kontrol.py --ip 192.168.1.50 jog       # etkileşimli mod

Protokol notları: github.com/bjan/pycentauri  docs/PROTOCOL.md
  - Onaylanmış komutlar: 0, 1, 129, 130, 131, 403, 512
  - 401 (eksen hareketi) ve 402 (home) Elegoo SDK'sında var ama CC
    firmware'inde DOĞRULANMAMIŞ. Tanınmayan komutlar yazıcının ana
    yazılımını çökertebilir ve aktif baskıyı öldürebilir. Bu yüzden bu
    araç 401/402'yi yalnızca yazıcı BOŞTA (PrintInfo.Status == 0/9/8/20/21)
    iken ve tek tek gönderir.
"""
import argparse
import base64
import json
import os
import socket
import struct
import sys
import time
import uuid

SDCP_PORT = 3030
DISCOVERY_PORT = 3000

# Eksen hareketine izin verilen "boşta" durum kodları
IDLE_STATES = {0, 8, 9, 20, 21, 22}
STATUS_NAMES = {
    0: "BOŞTA", 1: "HOME YAPIYOR", 5: "DURAKLATILIYOR", 6: "DURAKLATILDI",
    7: "DURDURULUYOR", 8: "DURDURULDU", 9: "TAMAMLANDI", 10: "DOSYA KONTROL",
    11: "YAZICI KONTROL", 12: "DEVAM EDİYOR", 13: "BASKIDA", 14: "HATA",
    15: "OTOMATİK SEVİYELEME", 16: "ÖN ISITMA", 17: "REZONANS TESTİ",
    18: "BASKI BAŞLIYOR", 19: "SEVİYELEME BİTTİ", 20: "ÖN ISITMA BİTTİ",
    21: "HOME BİTTİ", 22: "REZONANS TESTİ BİTTİ",
}

LIMITS = {"nozzle": 300, "bed": 110, "box": 60, "step": 100}


# --------------------------------------------------------------------------
# Keşif
# --------------------------------------------------------------------------
def discover(timeout=3.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(0.5)
    found = {}
    end = time.time() + timeout
    while time.time() < end:
        try:
            s.sendto(b"M99999", ("255.255.255.255", DISCOVERY_PORT))
        except OSError as e:
            print("Yayın gönderilemedi:", e)
            break
        t = time.time() + 0.8
        while time.time() < t:
            try:
                data, addr = s.recvfrom(65535)
            except socket.timeout:
                break
            try:
                info = json.loads(data.decode("utf-8", "ignore")).get("Data", {})
            except ValueError:
                continue
            found[addr[0]] = info
    s.close()
    return found


# --------------------------------------------------------------------------
# Minimal WebSocket istemcisi (RFC 6455, yalnızca standart kütüphane)
# --------------------------------------------------------------------------
class WS:
    def __init__(self, host, port=SDCP_PORT, path="/websocket", timeout=10):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("WebSocket el sıkışması başarısız")
            resp += chunk
        head, self.buf = resp.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise ConnectionError("Yazıcı reddetti: " + head.decode(errors="ignore")[:200])

    def _recv_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("Bağlantı kapandı")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send_text(self, text, opcode=0x1):
        payload = text.encode() if isinstance(text, str) else text
        hdr = bytearray([0x80 | opcode])
        n = len(payload)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr += struct.pack(">H", n)
        else:
            hdr.append(0x80 | 127)
            hdr += struct.pack(">Q", n)
        mask = os.urandom(4)
        hdr += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(hdr) + masked)

    def recv_text(self, timeout=None):
        self.sock.settimeout(timeout)
        msg = b""
        while True:
            b1, b2 = self._recv_exact(2)
            opcode, fin = b1 & 0x0F, b1 & 0x80
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._recv_exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._recv_exact(8))[0]
            if b2 & 0x80:
                mask = self._recv_exact(4)
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(self._recv_exact(n)))
            else:
                data = self._recv_exact(n)
            if opcode == 0x9:  # ping
                self.send_text(data, opcode=0xA)
                continue
            if opcode == 0x8:
                raise ConnectionError("Yazıcı bağlantıyı kapattı")
            if opcode in (0x1, 0x2, 0x0):
                msg += data
                if fin:
                    return msg.decode("utf-8", "ignore")

    def close(self):
        try:
            self.send_text(b"", opcode=0x8)
            self.sock.close()
        except OSError:
            pass


# --------------------------------------------------------------------------
# SDCP istemcisi
# --------------------------------------------------------------------------
def parse(raw):
    raw = raw.lstrip("0123456789")  # bazı firmware'ler başa uzunluk ekler
    try:
        return json.loads(raw)
    except ValueError:
        return None


class Centauri:
    def __init__(self, ip, mainboard_id=None, verbose=False):
        self.ip = ip
        self.verbose = verbose
        self.mainboard_id = mainboard_id
        self.last_status = None
        if not self.mainboard_id:
            info = discover(2.0).get(ip)
            if info:
                self.mainboard_id = info.get("MainboardID")
        self.ws = WS(ip)
        if not self.mainboard_id:
            # Boşta/baskıdayken yazıcı bağlanınca Attributes gönderir
            self._wait(lambda m: "attributes" in (m.get("Topic") or ""), 3)
        if not self.mainboard_id:
            raise RuntimeError(
                "MainboardID bulunamadı. 'kesfet' komutuyla öğrenip --id ile verin."
            )

    def _handle(self, m):
        topic = m.get("Topic") or ""
        if not self.mainboard_id and "/" in topic:
            self.mainboard_id = topic.rsplit("/", 1)[-1]
        st = (m.get("Data") or {}).get("Status") or m.get("Status")
        if st:
            self.last_status = st
        if self.verbose:
            print("<<", json.dumps(m, ensure_ascii=False)[:500])

    def _wait(self, pred, timeout):
        end = time.time() + timeout
        while time.time() < end:
            try:
                raw = self.ws.recv_text(timeout=max(0.1, end - time.time()))
            except socket.timeout:
                break
            m = parse(raw)
            if not m:
                continue
            self._handle(m)
            if pred(m):
                return m
        return None

    def send(self, cmd, data=None, wait=5.0):
        rid = uuid.uuid4().hex
        mid = self.mainboard_id
        msg = {
            "Id": mid,
            "Topic": f"sdcp/request/{mid}",
            "Data": {
                "Cmd": cmd, "Data": data or {}, "RequestID": rid,
                "MainboardID": mid, "TimeStamp": int(time.time() * 1000), "From": 1,
            },
        }
        if self.verbose:
            print(">>", json.dumps(msg))
        self.ws.send_text(json.dumps(msg))
        resp = self._wait(
            lambda m: (m.get("Data") or {}).get("RequestID") == rid, wait
        )
        if resp is None:
            return None
        return ((resp.get("Data") or {}).get("Data") or {}).get("Ack")

    def status(self):
        self.last_status = None
        self.send(0)
        if self.last_status is None:
            self._wait(lambda m: "status" in (m.get("Topic") or ""), 3)
        return self.last_status

    def print_state(self):
        st = self.status() or {}
        return (st.get("PrintInfo") or {}).get("Status")

    # --- Deneysel hareket komutları (yalnızca boştayken) ---
    def _require_idle(self):
        s = self.print_state()
        if s not in IDLE_STATES:
            raise RuntimeError(
                f"Yazıcı boşta değil (durum={s} {STATUS_NAMES.get(s, '?')}). "
                "Baskı sırasında motor komutu gönderilmez."
            )

    def home(self, axis="XYZ"):
        axis = axis.upper()
        if axis not in ("X", "Y", "Z", "XY", "XYZ"):
            raise ValueError("Eksen X, Y, Z, XY veya XYZ olmalı")
        self._require_idle()
        ack = self.send(402, {"Axis": axis}, wait=60)
        self._sanity()
        return ack

    def move(self, axis, step):
        axis = axis.upper()
        if axis not in ("X", "Y", "Z"):
            raise ValueError("Eksen X, Y veya Z olmalı")
        step = float(step)
        if abs(step) > LIMITS["step"]:
            raise ValueError(f"Adım en fazla ±{LIMITS['step']} mm")
        self._require_idle()
        ack = self.send(401, {"Axis": axis, "Step": step}, wait=15)
        self._sanity()
        return ack

    def _sanity(self):
        if self.status() is None:
            print("UYARI: Komut sonrası yazıcı cevap vermiyor. Bu firmware "
                  "401/402'yi desteklemiyor olabilir; yazıcıyı yeniden başlatın "
                  "ve bu komutları tekrar denemeyin.")

    # --- Onaylanmış komutlar ---
    def set_temps(self, nozzle=None, bed=None, box=None):
        d = {}
        if nozzle is not None:
            d["TempTargetNozzle"] = _clamp(nozzle, LIMITS["nozzle"])
        if bed is not None:
            d["TempTargetHotbed"] = _clamp(bed, LIMITS["bed"])
        if box is not None:
            d["TempTargetBox"] = _clamp(box, LIMITS["box"])
        return self.send(403, d)

    def set_fans(self, model=None, aux=None, box=None):
        f = {}
        for k, v in (("ModelFan", model), ("AuxiliaryFan", aux), ("BoxFan", box)):
            if v is not None:
                f[k] = _clamp(v, 100)
        return self.send(403, {"TargetFanSpeed": f})

    def set_light(self, on):
        return self.send(403, {"LightStatus": {"SecondLight": 1 if on else 0}})

    def set_speed(self, pct):
        return self.send(403, {"PrintSpeedPct": int(pct)})

    def close(self):
        self.ws.close()


def _clamp(v, hi):
    v = int(v)
    if v < 0 or v > hi:
        raise ValueError(f"Değer 0..{hi} aralığında olmalı")
    return v


def show_status(st):
    if not st:
        print("Durum alınamadı.")
        return
    pi = st.get("PrintInfo") or {}
    s = pi.get("Status")
    print(f"Durum     : {s} {STATUS_NAMES.get(s, '')}")
    print(f"Nozül     : {st.get('TempOfNozzle')} / {st.get('TempTargetNozzle')} °C")
    print(f"Tabla     : {st.get('TempOfHotbed')} / {st.get('TempTargetHotbed')} °C")
    print(f"Kabin     : {st.get('TempOfBox')} °C")
    print(f"Konum XYZ : {st.get('CurrenCoord')}")
    print(f"Fanlar    : {st.get('CurrentFanSpeed')}")
    if pi.get("Filename"):
        print(f"Dosya     : {pi.get('Filename')}  %{pi.get('Progress')}  "
              f"katman {pi.get('CurrentLayer')}/{pi.get('TotalLayer')}")


def jog(p):
    print("Etkileşimli mod. Komutlar:\n"
          "  x+10  y-5  z+1   -> eksen hareketi (mm)\n"
          "  home / home xy   -> home\n"
          "  n200  b60        -> nozül/tabla sıcaklığı\n"
          "  f50              -> model fanı %\n"
          "  isik / karanlik  -> ışık aç/kapa\n"
          "  d                -> durum,   q -> çıkış")
    while True:
        try:
            c = input("centauri> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        try:
            if c in ("q", "quit", "cikis"):
                break
            elif c == "d":
                show_status(p.status())
            elif c.startswith("home"):
                ax = c[4:].strip().upper() or "XYZ"
                print("Ack:", p.home(ax))
            elif c[:1] in "xyz" and c[1:2] in "+-":
                print("Ack:", p.move(c[0], float(c[1:])))
            elif c[:1] == "n":
                print("Ack:", p.set_temps(nozzle=int(c[1:])))
            elif c[:1] == "b":
                print("Ack:", p.set_temps(bed=int(c[1:])))
            elif c[:1] == "f":
                print("Ack:", p.set_fans(model=int(c[1:])))
            elif c == "isik":
                print("Ack:", p.set_light(True))
            elif c == "karanlik":
                print("Ack:", p.set_light(False))
            elif c:
                print("Bilinmeyen komut")
        except (ValueError, RuntimeError) as e:
            print("Hata:", e)


def main():
    ap = argparse.ArgumentParser(description="Elegoo Centauri Carbon Wi-Fi kontrol")
    ap.add_argument("--ip", help="Yazıcının IP adresi")
    ap.add_argument("--id", help="MainboardID (bilinmiyorsa otomatik bulunur)")
    ap.add_argument("-v", "--verbose", action="store_true", help="Ham mesajları göster")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("kesfet", help="Ağdaki yazıcıları bul")
    sub.add_parser("durum", help="Sıcaklık/konum/baskı durumu")
    h = sub.add_parser("home", help="DENEYSEL: eksenleri sıfırla")
    h.add_argument("eksen", nargs="?", default="XYZ")
    m = sub.add_parser("hareket", help="DENEYSEL: ekseni göreli hareket ettir")
    m.add_argument("eksen")
    m.add_argument("mm", type=float)
    t = sub.add_parser("sicaklik", help="Hedef sıcaklık ayarla")
    t.add_argument("--nozul", type=int)
    t.add_argument("--tabla", type=int)
    t.add_argument("--kabin", type=int)
    f = sub.add_parser("fan", help="Fan hızı % (0-100)")
    f.add_argument("--model", type=int)
    f.add_argument("--yardimci", type=int)
    f.add_argument("--kabin", type=int)
    li = sub.add_parser("isik", help="Kabin ışığı")
    li.add_argument("durum", choices=["ac", "kapat"])
    sp = sub.add_parser("hiz", help="Baskı hızı % (baskı sırasında)")
    sp.add_argument("yuzde", type=int)
    sub.add_parser("duraklat")
    sub.add_parser("devam")
    sub.add_parser("durdur")
    sub.add_parser("jog", help="Etkileşimli kontrol")
    a = ap.parse_args()

    if a.cmd == "kesfet":
        res = discover()
        if not res:
            print("Yazıcı bulunamadı (aynı Wi-Fi ağında olduğunuzdan emin olun).")
        for ip, info in res.items():
            print(f"{ip}  {info.get('Name')}  FW {info.get('FirmwareVersion')}  "
                  f"MainboardID={info.get('MainboardID')}")
        return
    if not a.ip:
        ap.error("--ip gerekli (önce 'kesfet' çalıştırın)")

    try:
        p = Centauri(a.ip, a.id, a.verbose)
    except (OSError, RuntimeError) as e:
        print(f"Yazıcıya bağlanılamadı ({a.ip}:{SDCP_PORT}): {e}")
        sys.exit(1)
    try:
        if a.cmd == "durum":
            show_status(p.status())
        elif a.cmd == "home":
            print("Ack:", p.home(a.eksen))
        elif a.cmd == "hareket":
            print("Ack:", p.move(a.eksen, a.mm))
        elif a.cmd == "sicaklik":
            print("Ack:", p.set_temps(a.nozul, a.tabla, a.kabin))
        elif a.cmd == "fan":
            print("Ack:", p.set_fans(a.model, a.yardimci, a.kabin))
        elif a.cmd == "isik":
            print("Ack:", p.set_light(a.durum == "ac"))
        elif a.cmd == "hiz":
            print("Ack:", p.set_speed(a.yuzde))
        elif a.cmd == "duraklat":
            print("Ack:", p.send(129))
        elif a.cmd == "devam":
            print("Ack:", p.send(131))
        elif a.cmd == "durdur":
            print("Ack:", p.send(130))
        elif a.cmd == "jog":
            jog(p)
    except (ValueError, RuntimeError) as e:
        print("Hata:", e)
        sys.exit(1)
    finally:
        p.close()


if __name__ == "__main__":
    main()
