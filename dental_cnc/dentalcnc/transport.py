"""grblHAL baglanti katmani: USB seri veya Ethernet (telnet, port 23)."""
from __future__ import annotations

import socket
import threading


class Transport:
    """Satir tabanli, iki yonlu bayt kanali."""

    def write(self, data: bytes) -> None:
        raise NotImplementedError

    def read(self, timeout: float = 0.1) -> bytes:
        """Gelen baytlari dondurur; veri yoksa b''."""
        raise NotImplementedError

    def close(self) -> None:
        pass


class SerialTransport(Transport):
    def __init__(self, port: str, baud: int = 115200):
        import serial  # pyserial
        self.ser = serial.Serial(port, baud, timeout=0.1)
        self._lock = threading.Lock()

    def write(self, data: bytes) -> None:
        with self._lock:
            self.ser.write(data)

    def read(self, timeout: float = 0.1) -> bytes:
        self.ser.timeout = timeout
        first = self.ser.read(1)
        if not first:
            return b""
        return first + self.ser.read(self.ser.in_waiting or 0)

    def close(self) -> None:
        self.ser.close()


class TcpTransport(Transport):
    def __init__(self, host: str, port: int = 23, connect_timeout: float = 5.0):
        self.sock = socket.create_connection((host, port), timeout=connect_timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._lock = threading.Lock()

    def write(self, data: bytes) -> None:
        with self._lock:
            self.sock.sendall(data)

    def read(self, timeout: float = 0.1) -> bytes:
        self.sock.settimeout(timeout)
        try:
            data = self.sock.recv(4096)
        except socket.timeout:
            return b""
        if not data:
            raise ConnectionError("baglanti kapandi")
        return data

    def close(self) -> None:
        self.sock.close()
