"""Komut satiri.

  python -m dentalcnc translate IS.nc [-o CIKTI.gcode]
  python -m dentalcnc check IS.nc [IS2.nc ...]
  python -m dentalcnc settings
  python -m dentalcnc run IS.nc (--port COM3 | --host 192.168.1.50 | --fake)
  python -m dentalcnc gui [--demo] [IS.nc]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .config import AXES, MachineConfig
from .grbl_settings import grbl_settings
from .render import render
from .simulator import Simulator
from .translator import TranslationError, Translator


def _lines(path: Path):
    with open(path, encoding="latin-1", newline=None) as fh:
        yield from fh


def hms(s: float) -> str:
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def cmd_translate(args, cfg):
    src = Path(args.input)
    out = Path(args.output) if args.output else src.with_suffix(".grbl.gcode")
    tr = Translator(cfg)
    n = 0
    with open(out, "w", encoding="ascii", newline="\n") as fh:
        for line in render(tr.translate(_lines(src))):
            fh.write(line + "\n")
            n += 1
    print(f"{src.name} -> {out}  ({n} satir, {len(tr.tool_changes)} takim degisimi)")


def cmd_check(args, cfg):
    ok_all = True
    for p in args.inputs:
        src = Path(p)
        t0 = time.time()
        try:
            r = Simulator(cfg).run(Translator(cfg).translate(_lines(src)))
        except TranslationError as e:
            print(f"\n=== {src.name}\n  CEVIRI HATASI: {e}")
            ok_all = False
            continue
        print(f"\n=== {src.name}   ({time.time() - t0:.1f} sn'de analiz edildi)")
        print(f"  grblHAL satiri : {r.gcode_lines}  (G0 {r.g0_moves}, G1 {r.g1_moves}, "
              f"5 eksen es zamanli {r.five_axis_moves})")
        print("  Takim degisimi : " + ", ".join(f"T{a}->T{b}" for _, a, b in r.tool_changes))
        print(f"  Prob {r.probes} | Cikis {r.outputs} | Hava bekleme {r.waits} | "
              f"Duraklama (M0) {len(r.pauses)} | Spindle {sorted(r.spindle_speeds)}")
        print(f"  Tahmini sure   : {hms(r.total_s)}  (ivmesiz alt sinir; F sadece XYZ'ye "
              f"uygulanirsa {hms(r.time_feed_xyz_s + r.time_rapid_s + r.dwell_s)})")
        print("  Makine araligi : " + "  ".join(
            f"{a}[{r.mrange[a][0]:.2f}, {r.mrange[a][1]:.2f}]" for a in AXES if a in r.mrange))
        for title, lst in (("LIMIT ASIMI", r.limit_violations),
                           ("DESTEKLENMEYEN", r.unsupported), ("HATA", r.errors)):
            for item in lst:
                print(f"  {title}: {item}")
        print("  SONUC: " + ("UYGUN" if r.ok else "SORUN VAR"))
        ok_all &= r.ok
    return 0 if ok_all else 1


def connect(args, cfg):
    from .grbl import GrblClient
    from .transport import SerialTransport, TcpTransport
    if args.fake:
        from .fakegrbl import FakeGrbl
        t = FakeGrbl(cfg)
    elif args.host:
        t = TcpTransport(args.host, args.tcp_port)
    elif args.port:
        t = SerialTransport(args.port, args.baud)
    else:
        raise SystemExit("--port, --host veya --fake verin")
    g = GrblClient(t, rx_buffer=args.rx_buffer)
    if not g.wait_welcome(3.0):
        g.reset()
        g.wait_welcome(3.0)
    return g


def cmd_run(args, cfg):
    from .sender import JobError, JobRunner, MachineState
    src = Path(args.input)
    total = sum(1 for _ in _lines(src))
    state = MachineState.load(Path(args.state))
    g = connect(args, cfg)
    st = g.query_status()
    print(f"Baglandi. Durum: {st.state}, mildeki takim: T{state.tool}")
    if args.fake:
        g.command(f"M61 Q{state.tool}")

    def on_message(level, text):
        print(f"[{level.upper()}] {text}")

    def on_pause(text, code):
        ans = input(f"\n>>> {text}\n    DEVAM icin Enter, iptal icin 'q': ")
        return ans.strip().lower() != "q"

    last = [0.0]

    def on_progress(line):
        pct = 100.0 * line / total
        if pct - last[0] >= 5 or line == total:
            last[0] = pct
            print(f"  ilerleme %{pct:.0f} (satir {line}/{total})")

    runner = JobRunner(g, cfg, state, on_message, on_pause, on_progress)
    t0 = time.time()
    try:
        runner.run(Translator(cfg, start_tool=state.tool).translate(_lines(src)))
    except (JobError, TranslationError) as e:
        print(f"\nIS DURDU: {e}")
        return 1
    except KeyboardInterrupt:
        runner.abort()
        g.reset()
        print("\nIS IPTAL EDILDI (soft reset)")
        return 1
    finally:
        g.close()
    print(f"Bitti: {hms(time.time() - t0)}")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "gui":
        from .gui.app import main as gui_main
        return gui_main(argv[1:])
    ap = argparse.ArgumentParser(prog="dentalcnc")
    ap.add_argument("--config", help="machine.json yolu")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("translate", help="hyperDENT dosyasini grblHAL G-code'a cevir")
    t.add_argument("input")
    t.add_argument("-o", "--output")
    c = sub.add_parser("check", help="cevir + simule et + rapor ver")
    c.add_argument("inputs", nargs="+")
    sub.add_parser("settings", help="grblHAL $ ayar taslagini yazdir")
    sub.add_parser("gui", help="DentalMill arayuzunu ac")
    r = sub.add_parser("run", help="isi grblHAL'e gonder")
    r.add_argument("input")
    r.add_argument("--port", help="seri port (orn. COM3, /dev/ttyACM0)")
    r.add_argument("--baud", type=int, default=115200)
    r.add_argument("--host", help="Nucleo IP adresi (Ethernet/telnet)")
    r.add_argument("--tcp-port", type=int, default=23)
    r.add_argument("--fake", action="store_true", help="sahte grblHAL ile dene")
    r.add_argument("--rx-buffer", type=int, default=1024)
    r.add_argument("--state", default=str(Path(__file__).resolve().parent.parent / "state.json"))
    args = ap.parse_args(argv)
    cfg = MachineConfig.load(args.config)
    if args.cmd == "translate":
        cmd_translate(args, cfg)
    elif args.cmd == "check":
        return cmd_check(args, cfg)
    elif args.cmd == "run":
        return cmd_run(args, cfg)
    else:
        print("\n".join(grbl_settings(cfg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
