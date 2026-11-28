"""
Çıktı katmanı arayüzü.

Kumandadan gelen eklem hedefleri bir "RobotSink"e gönderilir. Faz 1'de tek
uygulama PyBullet simülasyonudur (simulator.PyBulletSink). İleride aynı
arayüzü uygulayan bir seri gönderici (ör. ESP32 + PCA9685) yazmak yeterli
olacak; kumanda ve eşleme kodu değişmeyecek.
"""

from abc import ABC, abstractmethod


class RobotSink(ABC):
    """Eklem açısı komutlarını alan herhangi bir hedef (simülasyon veya donanım)."""

    @abstractmethod
    def joint_count(self) -> int:
        """Kontrol edilebilen eklem sayısı."""

    @abstractmethod
    def joint_limits(self) -> list[tuple[float, float]]:
        """Her eklem için (alt, üst) limit, radyan."""

    @abstractmethod
    def joint_names(self) -> list[str]:
        """Eklem isimleri (log için)."""

    @abstractmethod
    def apply_joint_targets(self, targets: list[float]) -> None:
        """Eklemlere hedef açıları (radyan) gönderir."""

    def step(self) -> None:
        """Bir zaman adımı ilerlet. Simülasyon dışı hedeflerde boş kalabilir."""

    def is_alive(self) -> bool:
        """Hedef hâlâ çalışıyor mu? (ör. simülasyon penceresi kapatıldı mı)"""
        return True

    def close(self) -> None:
        """Bağlantıyı temizce kapatır."""
