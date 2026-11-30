"""Canli 3B simulasyon: makinenin anlik durumunu tarayicidaki 3B sayfaya aktarir.

DentalMill 127.0.0.1 uzerinde kucuk bir HTTP sunucusu acar:
  /            3B sayfa (sim3d_assets/template.html, canli modda)
  /data.js     makine geometrisi (window.SIMLIVE = {...})
  /state       anlik durum (JSON): konum, spindle, takim, pens/ufleme/hava, prob, satir
Sayfa /state'i ~10 kez/sn sorar; demo kart da gercek kart da ayni sekilde gorunur.
Pens/ufleme gibi cikislar kart satiri isledigi anda ('ok') guncellenir; bu
komutlardan once G4 P0 gonderildigi icin o an hareketler bitmis olur.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import socket
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

from ..config import AXES, MachineConfig
from ..sim3d import ASSETS, geometry

_M = re.compile(r"M(\d+)")
_P = re.compile(r"P(\d+)")
_S = re.compile(r"S([\d.]+)")


class LiveState:
    def __init__(self, cfg: MachineConfig):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.port_clamp = cfg.io.get("out_clamp_open", 0)
        self.port_blow = cfg.io.get("out_blow", 1)
        self.m = {a: 0.0 for a in AXES}
        self.state = "Bağlı değil"
        self.connected = ""
        self.speed = 0.0          # programlanan devir (durum raporu / S)
        self.spin = False
        self.acc_spin = False
        self.clamp = 0
        self.blow = 0
        self.cool = 0
        self.probe = 0
        self.pins = ""
        self.tool = 0
        self.gline = ""
        self.line = 0
        self.total = 0
        self.job = ""
        self.msgs: deque[str] = deque(maxlen=30)
        self.seq = 0
        self.stock = None          # yuklu isin parca simulasyonu (StockResult)
        self.stock_id = 0
        self.ts = 0.0             # durum raporunun geldigi an (time.time)
        self.inst = f"{os.getpid()}-{secrets.token_hex(4)}"   # bu DentalMill oturumu
        self.last_poll = 0.0      # sayfanin /state'i en son sordugu an (izleyici var mi?)

    # ------------------------------------------------------- guncelleme
    def set_status(self, st) -> None:
        with self.lock:
            if st.mpos:
                self.m = dict(st.mpos)
            self.state = st.state
            if st.speed:
                self.speed = st.speed
            self.acc_spin = bool(st.acc and ("S" in st.acc or "C" in st.acc))
            if st.acc is not None:
                self.cool = int("M" in st.acc or "F" in st.acc)
            self.pins = st.pins or ""
            self.ts = st.time or time.time()
            self.seq += 1

    def on_sent(self, line: str) -> None:
        u = line.upper()
        if "G38.3" in u:
            with self.lock:
                self.probe = 3
        elif "G38.2" in u:
            with self.lock:
                self.probe = 1

    def on_executed(self, line: str) -> None:
        u = line.upper()
        with self.lock:
            self.gline = line
            ms = [int(x) for x in _M.findall(u)] if "M" in u else []
            for m in ms:
                if m in (64, 65):
                    pm = _P.search(u)
                    if pm:
                        port, on = int(pm.group(1)), int(m == 64)
                        if port == self.port_clamp:
                            self.clamp = on
                        elif port == self.port_blow:
                            self.blow = on
                elif m in (3, 4):
                    self.spin = True
                elif m in (5, 2, 30):
                    self.spin = False
                elif m in (7, 8):
                    self.cool = 1
                elif m == 9:
                    self.cool = 0
                elif m == 61:
                    q = re.search(r"Q(\d+)", u)
                    if q:
                        self.tool = int(q.group(1))
            s = _S.search(u)
            if s and not u.startswith("$"):
                self.speed = float(s.group(1))
            if "G38" in u:
                self.probe = 0

    def set_connected(self, desc: str) -> None:
        with self.lock:
            self.connected = desc
            if not desc:
                self.state = "Bağlı değil"
                self.spin = self.acc_spin = False
                self.clamp = self.blow = self.cool = self.probe = 0

    def on_reset(self) -> None:
        """Kart resetlendi / acildi: grblHAL spindle'i ve sogutmayi kapatir, prob biter."""
        with self.lock:
            self.spin = self.acc_spin = False
            self.cool = 0
            self.probe = 0
            self.speed = 0.0

    def set_tool(self, tool: int) -> None:
        with self.lock:
            self.tool = tool

    def set_stock(self, sr) -> None:
        with self.lock:
            self.stock = sr
            self.stock_id += 1

    def set_job(self, name: str, total: int) -> None:
        with self.lock:
            self.job, self.total, self.line = name, total, 0

    def set_line(self, line: int) -> None:
        with self.lock:
            self.line = line

    def message(self, level: str, text: str) -> None:
        with self.lock:
            self.msgs.append(f"{time.strftime('%H:%M:%S')}  {text}")

    def snapshot(self) -> dict:
        with self.lock:
            spinning = self.spin or self.acc_spin
            return {
                "m": [round(self.m.get(a, 0.0), 4) for a in AXES],
                "state": self.state, "conn": self.connected,
                "rpm": self.speed if spinning else 0, "tool": self.tool,
                "clamp": self.clamp, "blow": self.blow, "cool": self.cool,
                "probe": self.probe, "pin_probe": int("P" in self.pins),
                "gline": self.gline, "line": self.line, "total": self.total,
                "job": self.job, "msgs": list(self.msgs), "seq": self.seq, "ts": self.ts, "stock_id": self.stock_id,
                "inst": self.inst,
            }


class _Handler(BaseHTTPRequestHandler):
    server_version = "DentalMillLive/1"

    def log_message(self, *a):  # konsolu kirletme
        pass

    def _send(self, body: bytes, ctype: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        live: "LiveSimServer" = self.server.live  # type: ignore[attr-defined]
        path = self.path.split("?", 1)[0]
        try:
            if path in ("/", "/index.html"):
                self._send((ASSETS / "template.html").read_bytes(), "text/html; charset=utf-8")
            elif path in ("/three.min.js", "/OrbitControls.js"):
                self._send((ASSETS / path[1:]).read_bytes(), "application/javascript")
            elif path == "/data.js":
                cfg = dict(geometry(live.state.cfg), title="Canlı")
                self._send(("window.SIMLIVE=" + json.dumps(cfg) + ";\n").encode(),
                           "application/javascript")
            elif path == "/stock.json":
                sr = getattr(live.state, "stock", None)
                from ..stock import payload
                body = json.dumps(payload(sr) if sr is not None else None)
                self._send(body.encode(), "application/json")
            elif path == "/state":
                live.state.last_poll = time.time()
                self._send(json.dumps(live.state.snapshot()).encode(), "application/json")
            else:
                self.send_error(404)
        except (BrokenPipeError, ConnectionResetError):
            pass


class _Server(ThreadingHTTPServer):
    # Windows'ta SO_REUSEADDR ayni portu IKI programa birden actirir: tarayici eski (arka planda
    # kalmis) DentalMill'i gosterir. Port ozel alinir; doluysa siradaki port denenir.
    allow_reuse_address = sys.platform != "win32"

    def server_bind(self):
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class LiveSimServer:
    def __init__(self, state: LiveState, ports=range(8765, 8776)):
        self.state = state
        self.httpd: Optional[ThreadingHTTPServer] = None
        for port in list(ports) + [0]:
            try:
                self.httpd = _Server(("127.0.0.1", port), _Handler)
                break
            except OSError:
                continue
        self.httpd.daemon_threads = True
        self.httpd.live = self  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def has_viewer(self, within: float = 3.0) -> bool:
        """3B sayfa açık ve bu programı izliyor mu?"""
        return time.time() - self.state.last_poll < within

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/"

    def stop(self) -> None:
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None
