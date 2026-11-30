"""Makine ayarlarinin yuklenmesi."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

AXES = ("X", "Y", "Z", "A", "B")

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "machine.json"


@dataclass
class MachineConfig:
    axes: dict
    machine_offset: dict
    spindle: dict
    io: dict
    positions: dict
    vars: dict
    timing: dict
    simulation: dict = field(default_factory=dict)
    path: Path | None = None

    FIELDS = ("axes", "machine_offset", "spindle", "io", "positions", "vars", "timing", "simulation")

    @classmethod
    def load(cls, path: str | Path | None = None) -> "MachineConfig":
        p = Path(path or DEFAULT_CONFIG)
        data = json.loads(p.read_text(encoding="utf-8"))
        data = {k: v for k, v in data.items() if not k.startswith("_")}
        data["vars"] = {int(k): float(v) for k, v in data["vars"].items()}
        return cls(**data, path=p)

    def save(self, path: str | Path | None = None) -> Path:
        """Ayarlari JSON'a yazar; '_' ile baslayan aciklama anahtarlari korunur."""
        p = Path(path or self.path or DEFAULT_CONFIG)
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        for name in self.FIELDS:
            val = getattr(self, name)
            if name == "vars":
                val = {str(k): round(v, 4) for k, v in sorted(val.items())}
            raw[name] = val
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(p)
        self.path = p
        return p

    KINEMATICS = {"iso": "A ekseni X etrafında, B (diski çeviren) Y etrafında (ISO, Eding A dönme noktası Y/Z)",
                  "legacy": "A ekseni Y etrafında, B (diski çeviren) X etrafında"}

    @property
    def kinematics_mode(self) -> str:
        """'auto' (varsayilan: iki yuzlu iste ust/alt ortusmesine gore secilir), 'iso' ya da 'legacy'."""
        k = str(self.simulation.get("kinematics", "auto"))
        return k if k in ("auto", "iso", "legacy") else "auto"

    @property
    def kinematics(self) -> str:
        """Disk tutucunun eksen duzeni: 'iso' ya da 'legacy' (auto -> varsayilan iso). B=180'de alt
        yuz iso'da X yonunde, legacy'de Y yonunde aynalanir."""
        return "legacy" if self.kinematics_mode == "legacy" else "iso"

    def set_var(self, n: int, value: float) -> None:
        self.vars[int(n)] = float(value)

    def eding(self, axis: str, grbl_value: float) -> float:
        """grblHAL makine koordinatini Eding makine koordinatina cevirir."""
        return grbl_value - self.machine_offset.get(axis, 0.0)

    # Eding '#4xxx' kalici degiskeni (tanimsizsa 0, Eding gibi)
    def var(self, n: int) -> float:
        return self.vars.get(n, 0.0)

    def mach(self, axis: str, eding_value: float) -> float:
        """Eding makine koordinatini grblHAL makine koordinatina cevirir."""
        return eding_value + self.machine_offset.get(axis, 0.0)

    @property
    def safe_z(self) -> float:
        """Eding #5163: G28 Z konumu = guvenli Z."""
        return self.positions["g28"]["Z"]

    @property
    def manual_tool_change(self) -> bool:
        return int(self.var(4030)) == 1
