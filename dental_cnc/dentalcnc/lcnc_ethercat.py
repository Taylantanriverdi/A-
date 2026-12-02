"""GERCEK EtherCAT servo suruculu LinuxCNC yapilandirmasi (GMT SD1EC / CiA402, CSP modu).

Kullanim:
  python -m dentalcnc.lcnc_ethercat                 # ~/linuxcnc/configs/tmot_ecat
  python -m dentalcnc.lcnc_ethercat --tara          # 'ethercat slaves -v' ile surucu kimliklerini
                                                    # machine.json'a yaz, sonra yapilandirmayi uret
Uretilen dosyalar (simulasyondakilere ek olarak):
  ethercat-conf.xml   EtherCAT ag tanimi: 5 surucu, PDO eslemesi, DC senkron, CSP modu, elektronik disli
  tmot_ecat.hal       lcec (EtherCAT) + tmot_cia402 (durum makinesi, olcekleme) + motion baglantilari
Servo asamasi: sensorler/hava henuz bagli degil. Hava basinci sinyali 'var' kabul edilir, takim sensoru
yoktur (prob gerektiren isler 'prob temas etmedi' ile durur; hareket denemesi icin lcnc_render --havada).
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import quoteattr

from .config import AXES, MachineConfig
from .lcnc_config import (PANEL, POSTGUI, _f, filter_text, ini_text, panel_xml, tool_table,
                          var_text)

NAME = "tmot_ecat"

DEFAULT_ECAT = {
    "vendor_id": "",
    "product_code": "",
    "cycle_ns": 1000000,
    "pulses_per_rev": 10000,
    "order": list(AXES),
    "drives": {},
}

# GMT SD7EC/SD1EC kilavuzu: RxPDO1 (1600h) varsayilani 6040/607A/60B8; TxPDO1 (1A00h)'e tork (6077h) ve
# takip hatasi (60F4h) eklendi (en cok 10 nesne / 40 bayt: burada 9 nesne / 25 bayt).
RX_PDO = [  # (index, subindex, bit, hal pini, hal tipi)
    (0x6040, 0, 16, "controlword", "u32"),
    (0x607A, 0, 32, "target-position", "s32"),
    (0x60B8, 0, 16, "probe-control", "u32"),
]
TX_PDO = [
    (0x603F, 0, 16, "error-code", "u32"),
    (0x6041, 0, 16, "statusword", "u32"),
    (0x6061, 0, 8, "mode-display", "s32"),
    (0x6064, 0, 32, "actual-position", "s32"),
    (0x60B9, 0, 16, "probe-status", "u32"),
    (0x60BA, 0, 32, "probe-position", "s32"),
    (0x60FD, 0, 32, "digital-inputs", "u32"),
    (0x6077, 0, 16, "torque-actual", "s32"),
    (0x60F4, 0, 32, "following-error", "s32"),
]


def ecat_settings(cfg: MachineConfig) -> dict:
    e = dict(DEFAULT_ECAT)
    e.update(cfg.ethercat or {})
    drives = {}
    for a in AXES:
        d = dict((e.get("drives") or {}).get(a, {}))
        d.setdefault("scale", float(cfg.axes[a]["steps_per_unit"]))
        d.setdefault("abs_offset", 0.0)
        drives[a] = d
    e["drives"] = drives
    return e


def _hexid(v) -> str:
    if v in (None, ""):
        return "0x00000000"
    if isinstance(v, int):
        return f"0x{v:08X}"
    s = str(v).strip()
    return f"0x{int(s, 16 if s.lower().startswith('0x') else 10):08X}"


def _u32_le(v: int) -> str:
    return " ".join(f"{(int(v) >> (8 * i)) & 0xFF:02X}" for i in range(4))


def ethercat_xml(cfg: MachineConfig) -> str:
    e = ecat_settings(cfg)
    vid, pid = _hexid(e.get("vendor_id")), _hexid(e.get("product_code"))
    ppr = int(e["pulses_per_rev"])
    if ppr < 1049:
        raise ValueError("pulses_per_rev en az 1049 olmali (23 bit enkoder / 8000)")
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<!-- TMOT EtherCAT agi: GMT SD1EC servo suruculer, CiA402 CSP, DC senkron. -->",
        "<!-- 'python -m dentalcnc.lcnc_ethercat' ile machine.json'dan uretildi. -->",
    ]
    if vid == "0x00000000" or pid == "0x00000000":
        out.append("<!-- UYARI: surucu kimligi (vid/pid) bos. Suruculer bagliyken "
                   "masaustundeki TMOT EtherCAT Kur ile tarayin. -->")
    out.append("<masters>")
    out.append(f'  <master idx="0" appTimePeriod="{int(e["cycle_ns"])}" refClockSyncCycles="1000">')
    for idx, a in enumerate(e["order"]):
        out += [
            f'    <slave idx="{idx}" type="generic" vid="{vid}" pid="{pid}" configPdos="true" name="{a.lower()}">',
            '      <dcConf assignActivate="300" sync0Cycle="*1" sync0Shift="0"/>',
            '      <!-- 6060h = 8: Cyclic Synchronous Position (CSP) -->',
            '      <sdoConfig idx="6060" subIdx="0"><sdoDataRaw data="08"/></sdoConfig>',
            f'      <!-- 6092h-01 = {ppr}: motor turu basina komut darbesi (elektronik disli) -->',
            f'      <sdoConfig idx="6092" subIdx="1"><sdoDataRaw data="{_u32_le(ppr)}"/></sdoConfig>',
            '      <syncManager idx="2" dir="out">',
            '        <pdo idx="1600">',
        ]
        out += [f'          <pdoEntry idx="{i:04X}" subIdx="{s:02X}" bitLen="{b}" halPin={quoteattr(p)} halType="{t}"/>'
                for i, s, b, p, t in RX_PDO]
        out += [
            "        </pdo>",
            "      </syncManager>",
            '      <syncManager idx="3" dir="in">',
            '        <pdo idx="1A00">',
        ]
        out += [f'          <pdoEntry idx="{i:04X}" subIdx="{s:02X}" bitLen="{b}" halPin={quoteattr(p)} halType="{t}"/>'
                for i, s, b, p, t in TX_PDO]
        out += [
            "        </pdo>",
            "      </syncManager>",
            "    </slave>",
        ]
    out += ["  </master>", "</masters>", ""]
    return "\n".join(out)


def hal_text(cfg: MachineConfig) -> str:
    e = ecat_settings(cfg)
    order = [a for a in e["order"] if a in AXES]
    air = int(cfg.io.get("in_air_pressure", 0))
    names = ",".join(f"cia-{a.lower()}" for a in order)
    lines = [
        "# TMOT GERCEK EtherCAT HAL dosyasi (servo asamasi)",
        "loadrt [KINS]KINEMATICS",
        "loadrt [EMCMOT]EMCMOT servo_period_nsec=[EMCMOT]SERVO_PERIOD num_joints=[KINS]JOINTS num_dio=4",
        "loadusr -W lcec_conf ethercat-conf.xml",
        "loadrt lcec",
        f"loadrt tmot_cia402 names={names}",
        "",
        "# servo dongusu sirasi: EtherCAT oku -> surucu durumlari -> motion -> hedefler -> EtherCAT yaz",
        "addf lcec.read-all servo-thread",
    ]
    lines += [f"addf cia-{a.lower()}.read servo-thread" for a in order]
    lines += ["addf motion-command-handler servo-thread", "addf motion-controller servo-thread"]
    lines += [f"addf cia-{a.lower()}.write servo-thread" for a in order]
    lines += ["addf lcec.write-all servo-thread", ""]
    for a in order:
        j = AXES.index(a)
        x = a.lower()
        d = e["drives"][a]
        lc = f"lcec.0.{x}"
        lines += [
            f"# ---- {a} ekseni (EtherCAT surucu {order.index(a)})",
            f"setp cia-{x}.scale {_f(d['scale'])}",
            f"setp cia-{x}.offset {_f(d['abs_offset'])}",
            f"net {x}-statusword {lc}.statusword => cia-{x}.statusword",
            f"net {x}-controlword cia-{x}.controlword => {lc}.controlword",
            f"net {x}-actual {lc}.actual-position => cia-{x}.actual-counts",
            f"net {x}-target cia-{x}.target-counts => {lc}.target-position",
            f"net {x}-ferror-raw {lc}.following-error => cia-{x}.ferror-counts",
            f"net {x}-torque-raw {lc}.torque-actual => cia-{x}.torque-raw",
            f"net {x}-enable joint.{j}.amp-enable-out => cia-{x}.enable",
            f"net {x}-fault cia-{x}.fault => joint.{j}.amp-fault-in",
            f"net {x}-pos-cmd joint.{j}.motor-pos-cmd => cia-{x}.pos-cmd",
            f"net {x}-pos-fb cia-{x}.pos-fb => joint.{j}.motor-pos-fb",
            f"net {x}-ferror-um cia-{x}.ferror-um",
            f"net {x}-torque cia-{x}.torque-pct",
            f"net {x}-op cia-{x}.op-enabled",
            f"net {x}-error-code {lc}.error-code",
            "",
        ]
    for a in AXES:
        if a in order:
            continue
        j = AXES.index(a)
        x = a.lower()
        lines += [
            f"# ---- {a} ekseni: henuz surucu yok -> simulasyon (komut = geri besleme)",
            f"net {x}-pos joint.{j}.motor-pos-cmd => joint.{j}.motor-pos-fb",
            f"net {x}-op joint.{j}.amp-enable-out",
            "",
        ]
    lines += [
        "# acil stop: donanim zinciri (E-stop -> STO) suruculerin torkunu keser.",
        "# 24V giris modulu baglanana kadar yazilim zinciri kapali devre:",
        "net estop-loop iocontrol.0.user-enable-out => iocontrol.0.emc-enable-in",
        "",
        "# takim degisimi TMOT makrolariyla (M6 kullanilmiyor)",
        "net tool-change iocontrol.0.tool-change => iocontrol.0.tool-changed",
        "net tool-prep iocontrol.0.tool-prepare => iocontrol.0.tool-prepared",
        "",
        "# SERVO ASAMASI: spindle, takim sensoru ve hava henuz bagli degil",
        "setp spindle.0.at-speed 1",
        f"setp motion.digital-in-{air:02d} 1",
        "",
    ]
    return "\n".join(lines)


def ini_ecat(cfg: MachineConfig, tmot_dir: Path, cfg_dir: Path) -> str:
    t = ini_text(cfg, tmot_dir, cfg_dir, ecat=True)
    t = t.replace("tmot_ecat_sim", NAME).replace("TMOT-ECAT-SIM", "TMOT-ECAT")
    t = t.replace("LinuxCNC SIMULASYON yapilandirmasi", "LinuxCNC GERCEK EtherCAT yapilandirmasi")
    # mutlak enkoder: HOME hareketi yok, konum surucuden gelir (abs_offset ile makine koordinatina)
    t = t.replace("HOME_SEARCH_VEL = 0\n", "HOME_SEARCH_VEL = 0\nHOME_ABSOLUTE_ENCODER = 2\n")
    t = t.replace("MIN_FERROR = 0.25", "MIN_FERROR = 0.1")
    return t


def write_config(target: Path, cfg: MachineConfig, tmot_dir: Path) -> list[str]:
    target.mkdir(parents=True, exist_ok=True)
    written = []

    def w(name: str, text: str, keep: bool = False, exe: bool = False):
        p = target / name
        if keep and p.exists():
            return
        p.write_text(text, encoding="utf-8")
        if exe:
            p.chmod(p.stat().st_mode | 0o111)
        written.append(name)

    w(f"{NAME}.ini", ini_ecat(cfg, tmot_dir, target.resolve()))
    w(f"{NAME}.hal", hal_text(cfg))
    w("ethercat-conf.xml", ethercat_xml(cfg))
    w(PANEL, panel_xml().replace('"(simulasyon)"', '"(GMT SD1EC)"'))
    w(POSTGUI, _postgui(cfg))
    w("tool.tbl", tool_table(), keep=True)
    w(f"{NAME}.var", var_text(cfg), keep=True)
    w("tmot_filter.sh", filter_text(tmot_dir), exe=True)
    (Path.home() / "linuxcnc" / "nc_files").mkdir(parents=True, exist_ok=True)
    return written


def _postgui(cfg: MachineConfig) -> str:
    from .lcnc_config import postgui_text
    return postgui_text()


# ------------------------------------------------------------------ surucu tarama
_SLAVE_RE = re.compile(r"^===\s*Master\s+\d+,\s*Slave\s+(\d+)")


def parse_slaves(text: str) -> list[dict]:
    """'ethercat slaves -v' ciktisindan her surucunun vendor/product kimligi."""
    out: list[dict] = []
    cur: dict | None = None
    for ln in text.splitlines():
        m = _SLAVE_RE.match(ln.strip())
        if m:
            cur = {"pos": int(m.group(1))}
            out.append(cur)
            continue
        if cur is None:
            continue
        k, _, v = ln.partition(":")
        k = k.strip().lower()
        v = v.strip()
        if k == "vendor id":
            cur["vendor_id"] = v.split()[0]
        elif k == "product code":
            cur["product_code"] = v.split()[0]
        elif k in ("device name", "name") and "name" not in cur:
            cur["name"] = v
    return out


def scan_into_config(cfg: MachineConfig, text: str | None = None) -> list[dict]:
    if text is None:
        text = subprocess.run(["ethercat", "slaves", "-v"], capture_output=True, text=True,
                              timeout=10, check=True).stdout
    slaves = parse_slaves(text)
    if not slaves:
        raise RuntimeError("EtherCAT agi bos: kablo, surucu enerjisi ve 'ethercat' servisini kontrol edin")
    ids = {(s.get("vendor_id"), s.get("product_code")) for s in slaves}
    if len(ids) > 1:
        raise RuntimeError(f"aglarda farkli surucu tipleri var: {ids}. Bu surum ayni tip 5 surucu bekler.")
    vid, pid = ids.pop()
    e = dict(cfg.ethercat or {})
    e["vendor_id"], e["product_code"] = vid, pid
    cfg.ethercat = e
    return slaves


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="TMOT gercek EtherCAT LinuxCNC yapilandirmasi")
    ap.add_argument("hedef", nargs="?", default=str(Path.home() / "linuxcnc" / "configs" / NAME))
    ap.add_argument("--tara", action="store_true", help="bagli suruculeri tara, kimliklerini machine.json'a yaz")
    ap.add_argument("--config", default=None, help="machine.json yolu")
    a = ap.parse_args(argv)
    cfg = MachineConfig.load(a.config)
    if a.tara:
        slaves = scan_into_config(cfg)
        cfg.save()
        print(f"{len(slaves)} surucu bulundu: vendor {cfg.ethercat['vendor_id']} product {cfg.ethercat['product_code']}")
        if len(slaves) != len(ecat_settings(cfg)["order"]):
            print(f"UYARI: {len(ecat_settings(cfg)['order'])} surucu bekleniyordu, {len(slaves)} bulundu. "
                  "machine.json 'ethercat.order' listesini bagli surucu sirasina gore duzenleyin.")
    tmot_dir = Path(__file__).resolve().parent.parent
    written = write_config(Path(a.hedef).expanduser(), cfg, tmot_dir)
    print(f"EtherCAT yapilandirmasi: {a.hedef}")
    for n in written:
        print(f"  yazildi: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
