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

    @classmethod
    def load(cls, path: str | Path | None = None) -> "MachineConfig":
        data = json.loads(Path(path or DEFAULT_CONFIG).read_text(encoding="utf-8"))
        data = {k: v for k, v in data.items() if not k.startswith("_")}
        data["vars"] = {int(k): float(v) for k, v in data["vars"].items()}
        return cls(**data)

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
