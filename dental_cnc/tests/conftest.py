"""Testler kullanicinin kalibrasyonundan (machine.json) bagimsiz, sabit bir
test ayariyla calisir; boylece makinedeki ayar degisse de sonuc degismez."""
from pathlib import Path

TEST_CONFIG = Path(__file__).resolve().parent / "machine_test.json"
